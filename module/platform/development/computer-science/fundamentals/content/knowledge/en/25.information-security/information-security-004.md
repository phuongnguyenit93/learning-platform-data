# Symmetric Encryption, Asymmetric Encryption, and Key Exchange

## 1. Why Does Cryptography Appear in an Everyday Program?

Suppose a learning platform handles logins, grades, exam results, and personal profiles. When students connect from phones over Wi-Fi, data crosses numerous network devices and intermediary services. If an app transmits sensitive content in directly readable form, anyone accessing the wire or storage path can read it.

**Encryption** transforms an intelligible message into data from which anyone lacking the required secret cannot easily recover the original content, within the security assumptions of the algorithm and implementation.

Yet encryption alone does not solve every problem:

- An **encrypted** message can still be altered or substituted if using an unauthenticated encryption mode.
- The recipient may decrypt successfully yet **still not know for certain who sent it**.
- Keys can be stolen off a server, nullifying even a very strong cipher.
- HTTPS protects transport within defined bounds; it does not stop someone with database read access from reading decrypted rows.
- A key-exchange scheme may derive a shared secret yet still fall to **man-in-the-middle** attacks unless peer identities are authenticated.

This lesson belongs to the **Information Security** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. We apply bits, algorithms, probability, discrete math, operating systems, networks, and databases to understand **symmetric encryption**, **public-key/asymmetric cryptography**, and **key exchange or key agreement**.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **plaintext**, **ciphertext**, **key**, **nonce/IV**, **authentication tag**, and **associated data**.
2. Explain the shared-symmetric-key model and why key distribution is a core problem.
3. Understand the roles of **AES-GCM** and **ChaCha20-Poly1305** in authenticated encryption.
4. Distinguish public keys from private keys; avoid confusing **encryption**, **digital signatures**, and **key agreement**.
5. Describe the intuition of **Diffie–Hellman (DH)** and **ECDH**, including a small arithmetic example unsafe for real use.
6. Explain why unauthenticated DH is vulnerable to interception and how public keys bind to identities via **certificates/signatures**.
7. Understand the roles of **KDF/HKDF**, session keys, hybrid encryption, and forward secrecy.
8. Read a conceptual TLS handshake without mistaking TLS for a single cipher algorithm.
9. State critical rules for **nonces**, secret keys, key lifecycles, access rights, and key storage.
10. Distinguish **password hashing**, reversible data encryption, and digital signatures.
11. Analyze scenarios involving key leakage, ciphertext tampering, replay, key loss, and key rotation.
12. Design protections for student records under a **security contract** with proper verification tests.

### 1.2. Scope and Limitations of Examples

This introductory material teaches how to **understand and apply vetted cryptographic primitives**, not invent ciphers or build production crypto libraries from scratch. Python snippets illustrate `cryptography` library APIs educationally and have not been executed in the current environment. Exact TLS settings, OS facilities, HSM/KMS behaviors, and post-quantum support vary across versions and platforms.

Small arithmetic examples in the DH section are **deliberately insecure** to show mathematical principles; never use toy parameters to protect real data.

## 2. Three Protection Goals: Confidentiality, Integrity, and Authenticity

Cryptography targets specific security properties under explicit assumptions about **what an adversary can do**.

| Goal | Question | Commonly Related Mechanisms |
| --- | --- | --- |
| **Confidentiality** | Can someone lacking the key read the data? | Encryption |
| **Integrity** | Can data be modified undetected? | MAC, AEAD, digital signatures |
| **Authenticity** | Does the recipient have grounds to believe the message came from a valid principal/key? | MAC among key-holders, digital signatures, auth protocols |
| **Freshness** | Is this an old request being replayed? | Protocol nonces, sequence numbers, timestamp windows, replay caches |
| **Availability** | Does the service function under faults or attacks? | Not solved by encryption alone; requires operational architecture |
| **Authorization** | Is an authenticated principal permitted to perform this action? | Application/OS/DB rules, not cryptography alone |

### 2.1. Confidentiality Does Not Imply Integrity

An encryption scheme targeting secrecy alone can allow attackers to flip ciphertext bits to induce predictable changes or malformed plaintexts upon decryption. Modern schemes therefore demand **integrity/authenticity verification before using plaintext**.

### 2.2. MACs and Digital Signatures Differ in Who Can Verify

A **MAC (message authentication code)** uses a shared secret key. Any key-holder can generate or verify a MAC, so a valid MAC **cannot prove to a third party** which member among shared-key holders produced the message.

A **digital signature** is created with a private signing key and verified with a public verification key. It supports attribution tied to **key control and verification rules**, while legal "non-repudiation" also hinges on key governance, identity proofing, timestamps, processes, and law.

### 2.3. Security Always Has Scope Boundaries

HTTPS protects bytes traveling between a browser and a verified TLS endpoint, yet:

- Compromised browsers or servers expose plaintext at the endpoints.
- A reverse proxy terminating TLS sees decrypted payloads.
- Logging sensitive request bodies exposes plaintext.
- A database storing plaintext remains readable to authorized DB accounts.

Always map **who can read data at each hop** before selecting tools.

## 3. Threat Model: What Needs Protection?

Compare three distinct threats:

1. **Network eavesdropping:** adversary inspects packets in transit.
2. **Message tampering or replay:** adversary alters bytes, injects packets, or resends past requests.
3. **Endpoint compromise:** adversary executes code on a device holding keys or decrypted plaintext.

Each threat demands distinct defenses. Transport encryption largely mitigates scenario 1 when configured right, yet does not fix scenario 3.

### 3.1. Asset and Trust Boundary Map

~~~text
[Student Browser]
      |
      | TLS: protects transit up to the TLS endpoint
      v
[Gateway / TLS terminator]
      |
      | Internal hop may be protected further via TLS/mTLS
      v
[Progress API] -----> [Database]
      |
      +--------------> [Event queue] -----> [Worker]
~~~

Questions to ask:

- Where do keys live, and who may invoke them?
- Does TLS terminate at the gateway or extend to the target service?
- Does the database hold ciphertext or plaintext?
- Does the worker actually need access to sensitive fields?
- Do logs, caches, backups, queues, and test environments contain copies?
- Must data be protected **in transit**, **at rest**, or during processing too?

### 3.2. No Algorithm Replaces Access Design

An attacker abusing an authorization flaw to invoke "read another student's grade" still retrieves grades cleanly over HTTPS. **Transport encryption never fixes broken authorization.**

## 4. Core Components of an Encryption Operation

Consider a conceptual flow:

~~~text
Plaintext P -----------+
                       |
Key K -----------------+--> Encrypt --> Ciphertext C
                       |
Nonce N (if required) -+

Ciphertext C ----------+
Key K -----------------+--> Decrypt/Verify --> Plaintext P or ERROR
Nonce N ---------------+
Authentication tag ----+
~~~

| Term | Meaning |
| --- | --- |
| **Plaintext** | Meaningful input data prior to encryption |
| **Ciphertext** | Encrypted output revealing no original content under security assumptions |
| **Secret key** | Secret input governing encryption/decryption or MAC operations |
| **Public key** | Publishable component of an asymmetric scheme for designed operations |
| **Private key** | Secret counterpart to a public key; must be safeguarded |
| **Nonce** | "Number used once" per algorithm/protocol rules; normally **never repeated under the same key** |
| **IV** | Initialization vector starting a cipher mode; rules depend on the mode |
| **Authentication tag** | Tag detecting modification or wrong key in AEAD/MAC |
| **AAD** | Additional Authenticated Data: integrity-protected yet unencrypted data in AEAD |
| **KDF** | Key derivation function deriving subkeys from secret material and context |
| **Key agreement** | Two parties derive a shared secret from private/public shares per protocol |
| **Key transport/wrapping** | One party generates a key and encrypts/delivers it to another |

### 4.1. Public Algorithm, Secret Key

Strong cryptography never relies on "nobody knows our algorithm." Following **Kerckhoffs's principle**, design systems so algorithms and specs can be public while security rests on **the key and explicit assumptions**.

Renaming an algorithm or applying a secret XOR loop never yields real cryptographic strength.

### 4.2. Randomness Is Not Arbitrary Key Derivation

Generate random keys from a **cryptographically secure random number generator**. Never seed keys from wall-clock time, usernames, or non-cryptographic PRNGs like Python's `random.random()`.

### 4.3. Encryption Differs from Encoding

Base64, hex, UTF-8, and compression **are not security encryption**. Base64 merely represents raw bytes in printable text; anyone can decode Base64 without a key.

## 5. Symmetric Encryption: One Shared Secret Protects and Unlocks Data

In **symmetric encryption**, communicating parties share a secret key—or protocol-derived related keys—to encrypt and decrypt.

~~~text
                 K (shared secret)
                 /              \
             Sender           Receiver
          Encrypt(K,P)       Decrypt(K,C)
              |                   ^
              +--- ciphertext C --+
~~~

In a simplified mathematical sketch:

\[
C = Enc_K(P)
\]

and:

\[
Dec_K(C)=P
\]

whenever all inputs, parameters, and checks hold.

Real modern schemes additionally include nonces/IVs, authentication tags, and optionally AAD; the simplified notation above is insufficient to implement directly.

### 5.1. Benefits

- High throughput for large payloads.
- Hardware and software optimization available broadly.
- Suited to TLS traffic, disk/object encryption, DB fields, and message payloads.
- Fresh data keys can be generated per file, object, or session.

### 5.2. Major Challenge: Key Distribution and Management

If two parties **lack a pre-existing secret channel**, how do both obtain the same key without eavesdroppers learning it? Sending a symmetric key over an unprotected wire leaks the secret.

This motivates **asymmetric cryptography** and **key agreement**.

### 5.3. Sharing One Key Across Too Many Consumers

If 100 services share one AES key, compromising any single service exposes the whole group's data. Attributing who forged a valid MAC also becomes impossible.

Separating keys by **purpose, tenant, object, and permission scope** shrinks breach blast radius at the cost of extra key lifecycle management.

## 6. AES and ChaCha20: Two Major Symmetric Families

### 6.1. AES — Advanced Encryption Standard

**AES** is a **block cipher** operating on 128-bit blocks with 128-, 192-, or 256-bit keys. A raw block cipher is only a building block; encrypting multi-block messages securely requires a sound **mode of operation** and authentication.

Never read "AES-256" and assume integrity, sender verification, anti-replay, or key management automatically follow.

### 6.2. ChaCha20

**ChaCha20** is a stream cipher producing a pseudorandom keystream from a key, nonce, and state to combine with data. In application security it commonly pairs with Poly1305 as **ChaCha20-Poly1305**, where Poly1305 supplies message authentication.

### 6.3. AES-GCM and ChaCha20-Poly1305

Two mainstream **AEAD (Authenticated Encryption with Associated Data)** schemes:

| Scheme | Encryption | Authentication | Notes |
| --- | --- | --- | --- |
| **AES-GCM** | AES in GCM mode | GCM tag | Widely used in modern protocols; strict nonce discipline required |
| **ChaCha20-Poly1305** | ChaCha20 | Poly1305 tag | Strong across platforms, especially without AES hardware acceleration |

Both impose strict rules on **key sizes, nonce lengths, tag sizes, and per-key data limits**. In production, use vetted library AEAD APIs rather than manually wiring a stream cipher to an ad-hoc MAC.

### 6.4. "Stronger" Is Not Just Name Bit Length

Comparing AES-GCM and ChaCha20-Poly1305 means examining security assumptions, constant-time/side-channel resistance, hardware support, per-key byte caps, nonce policies, platform support, and validated protocol suites—not just counting bits in names.

## 7. AEAD: Protecting Confidentiality and Detecting Modification

An AEAD operation encrypts plaintext and authenticates associated fields together.

Conceptually:

\[
(C,T) = AEAD.Encrypt(K,N,P,A)
\]

where:

- `K`: secret key.
- `N`: mechanism-compliant nonce.
- `P`: plaintext.
- `A`: associated data (AAD).
- `C`: ciphertext.
- `T`: authentication tag.

Decryption:

\[
AEAD.Decrypt(K,N,C,A,T)=
\begin{cases}
P & \text{if authentication succeeds},\\
ERROR & \text{if authentication fails}.
\end{cases}
\]

### 7.1. Never Use Plaintext When the Tag Fails

When verification fails, reject the message completely. Never "decrypt a few partial bytes and continue" or swallow tag verification errors.

A well-designed AEAD API returns plaintext only after tag verification passes.

### 7.2. What Is AAD?

Suppose a message contains:

~~~text
header:
  tenant_id = "school-A"
  record_type = "grade"
  schema_version = 2

encrypted payload:
  {"student_id":101,"score":8.5}
~~~

If the header must be bound to the ciphertext without hiding header fields, pass its deterministic byte encoding as **AAD**. If the receiver supplies a mismatched AAD, decryption fails tag verification.

**AAD is not encrypted**: observers in transit still read the header. If `tenant_id` requires secrecy, never place it solely in AAD assuming it is hidden.

### 7.3. Canonical Encoding Is Mandatory

`A=b"tenant=A|v=2"` and `A=b"v=2|tenant=A"` are distinct byte sequences. If sender and receiver serialize AAD differently, decryption fails despite matching logical meaning.

Avoid delimiter-ambiguous concatenation where distinct field tuples collide; use versioned, deterministic serialization.

### 7.4. AEAD Does Not Prevent Replay Automatically

An attacker capturing `(N,A,C,T)` and re-sending it identically supplies **a still-valid ciphertext**. AEAD detects tampering, **not whether a message was already processed**.

Anti-replay requires **sequence numbers, protocol nonces, bounded timestamp windows, request IDs, replay caches, idempotency keys, or state machines**.

## 8. Nonces / IVs: Publishable Values That Must Never Be Abused

A **nonce** normally need not stay secret, yet must satisfy strict algorithm rules. In standard AES-GCM and ChaCha20-Poly1305, **reusing the same (key, nonce) pair** across distinct messages severely compromises confidentiality and/or integrity.

### 8.1. Why Never Use a Fixed Nonce?

Dangerous anti-pattern:

~~~python
# ANTI-PATTERN -- DO NOT USE:
nonce = b"\x00" * 12
# Every encryption under this key reuses the identical nonce.
~~~

That is a serious flaw, not a "convenient debug constant." Each mode has distinct IV/nonce properties; never assume CBC rules apply to GCM or vice versa.

### 8.2. Two Common Nonce Strategies

- **Counter/sequence:** guarantees uniqueness under a key across multiple writers, restarts, and failovers.
- **Random nonce:** drawn via CSPRNG within strict message-count bounds set by collision math and library/protocol limits.

AES-GCM commonly takes a **96-bit (12-byte)** nonce; never mistake that to mean **unlimited** random 96-bit nonces under one key are safe. Collision probability grows with message count and GCM limits.

### 8.3. Nonces Are Not Password Salts

- **Nonces** satisfy algorithm/protocol uniqueness rules.
- **Salts** in password hashing/KDFs separate derived outputs and thwart precomputed guessing attacks under different rules.
- **IV** is a broader cipher-mode parameter; some modes demand unpredictability beyond mere uniqueness.

Do not treat these terms as interchangeable.

### 8.4. Multiple Instances Sharing One Key

If two workers share one AES-GCM key and both initialize counters at 0, they emit **colliding nonces across instances**. Partition nonce namespaces, centralize allocation, give each writer distinct keys, or use a vetted rotation/keying scheme.

### 8.5. Key Rotation Must Address Existing Ciphertexts

Rotating to a new key does not rewrite old stored ciphertexts. Retain legacy decryption keys or re-encrypt per policy, storing **key ID/version** metadata alongside each record.

## 9. Cipher Modes and Common Missteps

AES operates on single blocks. Securing variable-length data and integrity requires picking the right mode.

| Mode | Key Characteristics | Introductory Recommendation |
| --- | --- | --- |
| **ECB** | Identical plaintext blocks under one key yield identical ciphertext blocks, leaking patterns | **Avoid** for general data |
| **CBC** | Special IV/padding constraints; unauthenticated | Do not hand-roll CBC + padding/MAC in new apps |
| **CTR** | Generates counter keystream; unauthenticated | Use only inside properly authenticated constructions |
| **GCM** | AES-based AEAD providing tag and AAD | Widely recommended when nonce rules are enforced |
| **ChaCha20-Poly1305** | Stream cipher + authenticator AEAD | Widely recommended across platforms |

### 9.1. Why Does ECB Leak Patterns?

Encrypting two identical 128-bit plaintext blocks under AES-ECB with the same key outputs two identical ciphertext blocks, exposing structural repetition even without knowing plaintext values.

### 9.2. CBC and CTR Lack Built-In Integrity

Decrypting and trusting AES-CBC or AES-CTR outputs **without proper authentication** exposes applications to bit-flipping or padding-related attacks under certain conditions.

For new designs, choose **standard AEAD** via supported libraries. When integrating legacy formats, audit MAC ordering, error handling, and integrity strictly.

### 9.3. Padding Is Not Security

Block padding merely aligns input lengths to block multiples. It provides no tamper detection, sender authentication, or replay resistance.

### 9.4. Preserve Tags Alongside Ciphertext

If tags, nonces, AAD inputs, and key versions are persisted separately, ensure none are lost or mismatched—losing any element breaks authentication/decryption.

## 10. Key Sizes, Search Spaces, and Practical Security

An `n`-bit key chosen uniformly at random spans:

\[
2^n
\]

possible values. Under pure **ideal brute force**, a `128`-bit key gives `2^{128}` possibilities; adding one bit doubles the space.

### 10.1. Entropy Matters More Than String Length

A 32-character key consisting of `'A'` repeats holds nowhere near 256 bits of entropy. Even long human passwords have vastly lower entropy than 256 random bits.

- **Key length:** nominal bit width of representation.
- **Entropy:** unpredictability of the key generation source.
- **Security level:** estimated work against best known attacks under assumptions—not necessarily equal to bit width.

### 10.2. Longer Bits Alone Do Not Guarantee Safety

A 256-bit key committed to Git or printed to terminal logs falls instantly with zero brute force. A homegrown cipher with huge keys still collapses to logic flaws.

Assess algorithm choice, API correctness, randomness quality, key protection, nonce hygiene, endpoint security, protocol flow, and threat model together.

### 10.3. Asymmetric Key Sizes Do Not Compare Linearly to AES Bits

A multi-thousand-bit RSA modulus does not mean "many times stronger than AES-256." RSA, elliptic curves, and AES rest on **different mathematical problems and attack algorithms**, so bit widths aren't directly comparable units.

### 10.4. "128-Bit Security" Does Not Mean Real-World Failure Odds Equal \(2^{-128}\)

Cryptographic security bounds measure effort against mathematical attacks in an idealized model—excluding reused nonces, leaked keys, injection bugs, missing authorization, or compromised hosts.

## 11. Asymmetric Cryptography: Public and Private Key Pairs

In **asymmetric / public-key cryptography**, a principal holds a mathematically linked pair:

- **Public key:** shareable openly with counterparties.
- **Private key:** kept strictly secret by its owner or authorized key manager.

Intuitive public-key encryption:

~~~text
Bob generates key pair: public_B, private_B

Alice:
  knows public_B
  Encrypt(public_B, plaintext) -> ciphertext
             |
             v
     send ciphertext over network
             |
             v
Bob:
  Decrypt(private_B, ciphertext) -> plaintext
~~~

### 11.1. What Improves Over Symmetric Encryption?

Alice needs no copy of **private_B** to encrypt for Bob. This solves pre-shared symmetric secret distribution while raising a vital question:

**How does Alice know the public key actually belongs to Bob?**

If an attacker swaps `public_B` for `public_M`, Alice encrypts directly **for the attacker** instead of Bob. Therefore, systems must verify **identity ↔ public key** bindings.

### 11.2. Not Every Key Pair Performs Every Operation

Distinct primitives serve distinct goals:

| Purpose | Example Primitives / Families | Role |
| --- | --- | --- |
| Public-key encryption | RSA-OAEP, structured ECIES | Encrypt message/key under recipient public key |
| Digital signature | Ed25519, ECDSA, RSA-PSS | Private key signs; public key verifies |
| Key agreement | X25519/ECDH, finite-field DH | Both sides contribute secrets to derive shared secret |
| Key encapsulation (KEM) | Classical / post-quantum standard KEMs | Encapsulate/decapsulate shared secret per protocol |

**X25519 is not a general "encrypt payloads with public key" API**, and **Ed25519 is not key agreement**. Mixing roles causes subtle API errors or unauthenticated protocols.

### 11.3. Public-Key Verification Still Needs Identity Origin

A signature verifying cleanly under public key X proves only that someone holding X's private key signed it under algorithm assumptions. Without knowing who owns X, **the signer remains unidentified**.

## 12. RSA: From Modular Arithmetic to Safe Usage

**RSA** is an algorithm family grounded in modular arithmetic and mathematical assumptions over properly chosen large integers.

### 12.1. Key Pair Intuition

Conceptually, RSA involves:

- Public key parameters `(n, e)`.
- Private key parameters including secret exponent `d` and auxiliary values enabling inversion.

Modular exponentiation forms the core operation:

\[
c = m^e\bmod n.
\]

However, **never encrypt real data with raw/textbook RSA**. Real RSA encryption must use a vetted **encoding/padding scheme** such as RSA-OAEP via trusted libraries.

### 12.2. Why Never Use Textbook RSA?

Raw RSA is deterministic and exhibits algebraic structure exploitable in chosen-ciphertext and other attacks. Ad-hoc tweaks like prepending random bytes never substitute for analyzed OAEP padding.

### 12.3. RSA-OAEP and RSA-PSS Serve Different Purposes

- **RSA-OAEP:** scheme for **public-key encryption**.
- **RSA-PSS:** scheme for **digital signatures**.

Never conflate them or claim "signing is just encrypting with the private key" in modern protocol engineering. Signatures carry distinct definitions, encodings, and security models.

### 12.4. Why Does RSA Rarely Encrypt Whole Large Files?

Public-key encryption is generally:

- Far slower than symmetric encryption on bulk data.
- Bounded in input size by modulus and padding overhead.
- Lacking framing, chunk integrity, and streaming structure.

Practical systems use **hybrid encryption**: generate a random symmetric key, AEAD-encrypt the payload, and protect that symmetric key with an asymmetric mechanism.

### 12.5. Never Pick Parameters by Intuition

Key sizes, OAEP/PSS hashes, padding, key usage flags, and lifecycles must follow current standards and library policy. **Never use toy small-digit RSA examples** for real data; small moduli factor almost instantly.

## 13. Digital Signatures: Origin and Integrity Without Secrecy

Digital signatures use dedicated **signing/verifying** key pairs.

~~~text
Signer                              Verifier
  private_signing_key                  public_verify_key
          |                                   |
  Sign(private, message) -> signature       |
          |                                   |
          +------ message + signature ------>|
                                              |
                                   Verify(public, message, signature)
                                              |
                                        VALID / INVALID
~~~

### 13.1. Signatures Do Not Make Messages Secret

Signed messages often travel as readable plaintext. Signatures detect alteration and bind messages to signing keys; **confidentiality still requires encryption**.

### 13.2. Signatures Do Not Automatically Stop Replay

A valid signature over `"mark submission completed"` remains valid if replayed later with **the identical message and signature**. Add replay context: sequence numbers, request IDs, expirations, bounded windows, or one-time state transitions.

### 13.3. Trusting Signing Keys Needs an Authoritative Binding

If anyone can claim `public_key_owner="School"`, attackers can mint fresh keys, sign payloads, and attach that label. Verify **key ownership** through certificates, trusted key registries, or authenticated distribution channels.

### 13.4. Role Examples

- Publishers sign software update metadata verified by updaters.
- Credential services sign student certificates after eligibility checks.
- APIs sign structured tokens per protocol—while still verifying issuer, audience, expiry, and key rotation; valid signatures never grant unbounded privileges.

## 14. Elliptic Curves and Roles of ECDH, ECDSA, Ed25519

Elliptic curve cryptography computes over point groups on carefully specified curves. At an introductory level, focus on matching **the right primitive to the right goal**.

### 14.1. ECDH and X25519

**Elliptic Curve Diffie–Hellman (ECDH)** lets two sides derive a **shared secret** from each party's private key and the peer's public key. **X25519** is a widely favored modern key-agreement construction.

### 14.2. ECDSA and Ed25519

**ECDSA** and **Ed25519** are **digital signature** algorithms—never direct grade-encryption algorithms or ECDH key-agreement APIs.

### 14.3. Can One Key Pair Serve Every Purpose?

Never reuse one key pair interchangeably across signing and key exchange. Libraries enforce distinct key types for X25519 vs. Ed25519, and protocols specify dedicated **key usage**. Separating keys avoids cross-protocol interaction flaws and tightens governance.

### 14.4. Elliptic Curves Are Not Self-Authenticating

Receiving an ECDH public key over a network **does not bind it to an identity**. Absent peer authentication, you may derive a shared secret with an active interceptor.

## 15. Diffie–Hellman: Deriving a Shared Secret Without Transmitting It

**Diffie–Hellman (DH)** lets two parties establish a shared secret across a potentially eavesdropped channel under standard hardness assumptions.

### 15.1. Exchange Diagram

~~~text
Alice                                   Bob
Secret a                               Secret b
Public params p, g                     p, g
    |                                     |
Compute A = g^a mod p                 Compute B = g^b mod p
    |                                     |
    +-------------- A ------------------>|
    |<------------- B -------------------+
    |                                     |
Compute S_A = B^a mod p               Compute S_B = A^b mod p

                 S_A = S_B
~~~

Mathematically:

\[
(g^b)^a \bmod p = (g^a)^b \bmod p = g^{ab}\bmod p.
\]

**Neither side transmits `a`, `b`, or `S` directly.** Observers see `p, g, A, B` yet cannot feasibly recover `S` when parameters and groups meet security requirements.

### 15.2. Toy Arithmetic Example

**Intentionally insecure educational example**:

\[
p=23,\quad g=5.
\]

Alice picks `a=6` and computes:

\[
A=5^6\bmod23=8.
\]

Bob picks `b=15` and computes:

\[
B=5^{15}\bmod23=19.
\]

Alice receives `B=19` and computes:

\[
S_A=19^6\bmod23=2.
\]

Bob receives `A=8` and computes:

\[
S_B=8^{15}\bmod23=2.
\]

Both obtain `S=2` without transmitting `a=6` or `b=15`.

### 15.3. Why Is This Only a Toy?

With `p=23`, observers trivially exhaust every exponent to recover secrets. Real DH demands vetted large parameters/curves, peer public-key validation, and proper key derivation. **Never use `2` directly as an AES key.**

### 15.4. Diffie–Hellman Is Not "Alice Encrypts Data to Bob"

DH performs **key agreement**; once session keys derive from the shared secret, symmetric algorithms like AEAD encrypt messages. DH alone supplies neither message authentication tags, anti-replay, nor authorization.

## 16. Why Is Unauthenticated DH Vulnerable to Man-in-the-Middle?

Adversary Mallory can intercept and swap public shares between Alice and Bob:

~~~text
Alice                      Mallory                         Bob
  |--- Alice's A ----------->|                              |
  |                          |--- Mallory's M1 ------------>|
  |                          |<-- Bob's B ------------------|
  |<-- Mallory's M2 ---------|                              |

Alice establishes a secret with Mallory.
Bob establishes a separate secret with Mallory.
Mallory can decrypt, inspect, modify, and forward across both legs.
~~~

Alice and Bob both compute shared secrets without error, yet **never share the secret solely with each other**.

### 16.1. Public Key Authentication Problem

If Alice lacks proof tying the received ECDH/DH share to Bob, successfully deriving a shared secret proves nothing about speaking to Bob.

Standard solutions use **authenticated key exchange**: binding public shares and handshake transcripts to signatures or verified identity credentials before accepting session keys.

### 16.2. Role of Certificates and Signatures

In modern TLS, the server proves possession of a certificate-bound identity key and signs handshake transcript hashes per protocol, preventing interceptors from swapping key shares unnoticed.

### 16.3. "Matching Key Confirmation" Alone Is Not Identity Authentication

Checking only key agreement without peer identity tells Alice only that the counterparty holds the private share sent—**not that the counterparty is Bob**. Authentication must be integral to the handshake, never tacked on afterward via an unauthenticated `username`.

## 17. Key Agreement, Key Transport, and KEMs: Three Related Approaches

These terms frequently appear around establishing session keys yet differ in mechanism.

### 17.1. Key Agreement

Both parties contribute secret inputs to derive a shared secret—e.g., `X25519` or finite-field DH.

### 17.2. Key Transport

One party generates a random symmetric key and **transports it encrypted** to the peer using public-key encryption or wrapping. Key transport does not inherently yield ephemeral forward secrecy.

### 17.3. Key Encapsulation Mechanism (KEM)

A KEM exposes conceptual operations:

- `Encapsulate(public_key) -> (encapsulation_ciphertext, shared_secret)`.
- `Decapsulate(private_key, encapsulation_ciphertext) -> shared_secret`.

KEMs span both classical and post-quantum designs. Standalone KEMs still **require peer authentication**, transcript binding, and protocol key schedules.

### 17.4. Shared Secrets Still Need KDFs and Purpose Separation

Never feed raw `exchange/decapsulate` outputs directly as keys across **multiple ciphers, directions, and purposes**. Modern protocols run a **key schedule / KDF** matching byte lengths, separating traffic keys, and binding transcripts.

## 18. KDF/HKDF: From One Shared Secret to Dedicated Usage Keys

A **key derivation function (KDF)** takes high-entropy secret material plus context to derive purpose-specific subkeys.

Example:

~~~text
X25519 shared secret
         |
         v
 HKDF with context/salt
         |
         +--> client_to_server_key
         |
         +--> server_to_client_key
         |
         +--> exporter/application_key (if protocol defines)
~~~

### 18.1. Why Key Separation Matters

Reusing one raw secret across ciphers, protocols, or traffic directions creates hard-to-analyze interactions around nonces and message framing.

Key separation gives:

- Independent read/write directional keys.
- Dedicated keys per data class.
- Isolated keys per environment or protocol version.
- Clean rotation and immunity to cross-protocol confusion.

### 18.2. Conceptual HKDF

**HKDF (HMAC-based Extract-and-Expand KDF)** splits into two phases:

1. **Extract:** combines input keying material and salt into a uniform pseudorandom key.
2. **Expand:** uses the intermediate key and contextual `info` to produce keys of requested length.

Always use standard implementations. `salt` may be public, and `info` is typically public yet must match protocol state consistently.

### 18.3. HKDF Is Not for Weak Passwords

Human passwords have low entropy and need **slow, memory-hard password hashing / KDFs** like Argon2id or scrypt—never piping a password straight through HKDF to mint a 256-bit key.

KDFs cannot **invent new secret entropy** from guessable inputs. Long output bytes do not make weak inputs strong.

### 18.4. Never Reuse One Shared Secret Indefinitely

Protocols enforce **key updates / rekeying**, per-key message/nonce caps, and session lifetimes. Overrunning limits invalidates security bounds.

## 19. Hybrid Encryption: Public Keys Protecting Symmetric Data Keys

For multi-megabyte exam submissions, public-key encryption over the full payload is inefficient. Instead:

1. Generate a random symmetric **data encryption key (`DEK`)** via CSPRNG.
2. AEAD-encrypt the payload using `DEK` and a valid nonce.
3. Protect `DEK` using **public-key encryption / KEM + KDF / wrapping**.
4. Store/send ciphertext, nonce, tag, wrapped `DEK`, and format/version metadata.
5. Recipients use private keys to recover `DEK`, then verify tag and decrypt via AEAD.

~~~text
                            Plaintext file
                                  |
                          Random DEK (AES key)
                                  |
                             AES-GCM AEAD
                                  |
                         C, nonce, tag, AAD
                                  |
Recipient's public key -----------+---> Wrap / encapsulate DEK
                                        |
                                        v
                               protected_DEK
                                        |
                         +--------------+--------------+
                         | C, N, tag, protected_DEK,   |
                         | key_id, algorithm_version   |
                         +--------------+--------------+
                                        |
                                    Recipient
                                        |
                    private key -> unwrap / recover DEK
                                        |
                               AEAD verify/decrypt
                                        |
                                  Plaintext
~~~

### 19.1. Complementary Roles

- **Asymmetric:** protects/establishes keys without sharing recipient private keys.
- **Symmetric:** fast bulk processing with AEAD confidentiality and integrity.
- **Metadata/protocol:** fixes algorithm suite, key ID, nonces, tags, AAD, and canonical encoding.

### 19.2. Multi-Recipient Access Caveats

If five authorized readers share one encrypted file, you need not encrypt **the entire payload** five times. One `DEK` can encrypt the content alongside five recipient-wrapped `DEK` blobs per threat model.

However, revoking one user later **never erases prior `DEK` or plaintext copies they already downloaded**. Preventing access to future updates requires rotating `DEK`/re-encrypting while accepting previously read copies cannot be un-seen.

### 19.3. Metadata Needs Integrity Protection Too

If attackers tamper with `key_id`, `tenant_id`, or algorithm tags without protocol binding, **key confusion or downgrade** flaws arise. Bind canonical metadata via AAD, strict versioning, and algorithm allowlists.

## 20. TLS/HTTPS: A Protocol Combining Primitives to Secure Channels

**TLS (Transport Layer Security)** is not a single cipher like AES or RSA. It is a **protocol** coordinating:

- Suite and protocol-version negotiation.
- Endpoint authentication.
- Shared-secret agreement.
- Session traffic-key derivation.
- Record encryption and authentication.
- Transcript hashes, sequence numbers, nonces, and key updates per standard.

### 20.1. Conceptual TLS 1.3 Handshake

Illustrative sketch of a typical handshake (**not capturing every TLS 1.3 extension or mode**):

~~~text
Browser                                      Server
    |                                         |
    |------ ClientHello, supported suites,    |
    |       key share ----------------------->|
    |                                         |
    |<----- ServerHello, chosen suite, -------|
    |       server key share -----------------|
    |                                         |
    |     Both derive shared secret and       |
    |        handshake traffic keys           |
    |                                         |
    |<----- Certificate, CertificateVerify, --|
    |       Finished (TLS-protected) ---------|
    |                                         |
    |--- Client Finished -------------------->|
    |                                         |
    |<====== Protected application data =====>|
~~~

In standard TLS 1.3, handshake messages after `ServerHello` are encrypted with handshake keys; resumption/PSK, client certs, and extensions vary details.

### 20.2. Why TLS Uses Both Asymmetric and Symmetric Crypto

- **Public keys / auth:** verify the server controls an identity key valid for the requested hostname.
- **Ephemeral (EC)DHE or vetted key establishment:** yields per-session secret material.
- **HKDF / key schedule:** derives directional stage-specific keys.
- **AEAD:** encrypts and authenticates HTTP application traffic efficiently.

Never say HTTPS "encrypts HTTP bytes using RSA"; bulk traffic runs under **symmetric AEAD** post-handshake.

### 20.3. Does TLS Authenticate Both Sides?

In typical web HTTPS, browsers **authenticate the server** via certificates/hostnames. Clients authenticate at the application tier using sessions, tokens, or passkeys.

**Mutual TLS (mTLS)** authenticates clients via certificates when configured, yet mTLS still never replaces **business authorization** over which student grades a client may read.

### 20.4. TLS Termination and Internal Networks

A load balancer may **terminate TLS** and forward requests over internal links. Whether internal hops encrypt depends strictly on configuration. Thus a browser padlock icon never guarantees end-to-end encryption straight into DBs or workers.

### 20.5. 0-RTT and Replay

TLS 1.3 **early data (0-RTT)** during session resumption carries replay risks and strict application requirements. Never permit non-idempotent state-changing actions over 0-RTT merely to shave milliseconds; enforce server/protocol policy strictly.

## 21. Certificates, PKI, and Public-Key Authentication

Suppose Alice downloads a public key online. If an attacker substitutes their own key, Alice executes a mathematically sound key exchange **with the wrong party**.

**PKI (Public Key Infrastructure)** distributes, verifies, and governs **identity ↔ public key** bindings under a trust model.

### 21.1. What Does a Certificate Contain?

Web TLS X.509 certificates typically carry:

- Subject's public key.
- Certified identities (hostnames checked via SAN).
- Validity window (`notBefore` / `notAfter`).
- Issuer name and CA signature.
- Key usage, extended key usage, and policy extensions.

### 21.2. Chain of Trust

~~~text
Trusted Root CA
     |
     v
Intermediate CA
     |
     v
Server certificate
     |
     v
Public key bound to hostname under validation rules
~~~

Clients verify signature chains and usage constraints back to configured **trust anchors**. "The certificate has a signature" means nothing without checking whether **the signer is trusted and authorized for that purpose**.

### 21.3. Hostname Validation

Connecting to `grades.example.edu` must reject a valid certificate issued only for `other.example.edu`. Matching SAN/wildcard rules precisely is critical.

### 21.4. Expiration, Revocation, and Edge Cases

Certificates expire, get revoked, or violate usage fields. Revocation checks (OCSP, CRLs, stapling) and offline failure handling differ across clients and platforms; never assume identical behavior when revocation servers are unreachable.

### 21.5. Never Disable Verification to "Fix Connection Errors"

Dangerous anti-pattern:

~~~python
# ANTI-PATTERN -- NEVER SHIP IN PRODUCTION:
# requests.get("https://grades.example.edu", verify=False)
~~~

Disabling certificate verification accepts forged endpoints—breaking server authentication even though traffic remains encrypted.

Fix certificate errors by repairing chains, SANs, trust stores, or device clocks—**never turn off verification**.

### 21.6. Trade-Offs of Pinning and Private PKIs

Certificate/public-key pinning tightens trust assumptions yet risks breaking connectivity during key rotations without backup pins and update paths. Private internal PKIs likewise require lifecycle issuance, distribution, renewal, revocation, and auditing.

## 22. Forward Secrecy: Can Leaked Long-Term Keys Decrypt Past Traffic?

**Forward secrecy** (historically called perfect forward secrecy) ensures past session keys remain safe even if **long-term identity private keys** leak later, under specific protocol conditions.

### 22.1. Distinguish Two Designs

If session keys were **encrypted/transported directly under a long-term RSA private key** in legacy key transport:

~~~text
Attacker records past handshake ciphertext.
Years later, attacker steals the long-term private key.
Protocol permits recovering historical session keys and decrypting traffic.
~~~

With authenticated **ephemeral (EC)DHE**:

~~~text
Each session generates fresh ephemeral DH secrets.
Ephemeral secrets are erased right after handshake per policy.
Long-term private keys only authenticate the handshake.
Later leakage of the long-term key does not reveal old ephemeral secrets.
~~~

### 22.2. Conditions for Forward Secrecy

Never claim forward secrecy if:

- Ephemeral private keys are logged/retained and leaked.
- Session traffic keys stay cached long-term and leak.
- Endpoints are compromised **during the live session**.
- RNGs or protocol state machines fail.
- Resumption/PSK modes alter the guarantee.

Forward secrecy is a **conditional property of the full protocol and secret hygiene**, not magic baked into the letters "ECDH."

### 22.3. Ephemeral Does Not Mean "Skip Authentication"

Unauthenticated DHE resists passive eavesdroppers yet fails completely against active interceptors unless identities and handshake transcripts are authenticated.

## 23. Encryption in Transit, at Rest, and End-to-End

### 23.1. Encryption in Transit

TLS between browser and API protects bytes **across the wire between authenticated TLS endpoints**. It does not protect plaintext once stored or processed on the server.

### 23.2. Encryption at Rest

Databases, disks, and object stores offer storage encryption. Distinguish three scopes:

- **Full-disk / volume encryption:** protects physical media theft when locked/unmounted.
- **Database / storage-managed encryption:** engine-managed protection governed by storage key access.
- **Application / field-level encryption:** app encrypts chosen fields before DB writes, narrowing who can read plaintext.

Encryption at rest never stops an authorized DB account from querying rows decrypted transparently by the DB engine.

### 23.3. End-to-End Encryption (E2EE)

In **E2EE**, only designated communicating endpoints hold keys to decrypt payloads; intermediary servers handle only ciphertext.

Yet real E2EE demands:

- Authenticating peer endpoint public keys.
- Key rotation, multi-device sync, and lost-device recovery.
- Group membership and metadata protection.
- Backup and device-key governance.
- Handling compromised endpoints.

Calling server-side DB encryption "E2EE" is false whenever the server itself can unwrap keys and read every row.

### 23.4. An Essential Operational Reality

Data must eventually be processed somewhere, leaving **plaintext or equivalent state in memory on authorized endpoints**. Full protection pairs OS isolation, least privilege, log redaction, backup controls, and KMS governance—not merely picking "AES-256."

## 24. Passwords: Do Not Use Reversible Encryption When Plaintext Recovery Is Unneeded

Login checks only **verify whether a candidate matches**—they should never recover original passwords.

### 24.1. Why Never Store Plaintext?

DB leaks immediately expose accounts across your app and any external service where users reused the password.

### 24.2. Why Not Encrypt Passwords with AES?

If the server holds an AES key able to decrypt every password, an attacker breaching both DB and key recovers all passwords cleanly. Since logins only verify equality, use **purpose-built salted password hashing** resisting offline guessing.

### 24.3. Salted Password Hashing

Typical flow:

~~~text
User password
       |
       +-- unique random per-user salt
       |
       v
Argon2id / scrypt / tuned password KDF
       |
       v
Stored verifier + salt + cost parameters
~~~

During login, run the algorithm library's constant-time verification API against stored parameters.

**Argon2id** is widely preferred in modern designs for tunable memory and CPU cost; tune parameters per target environment and keep them upgradable. **scrypt** and **PBKDF2** also serve specific ecosystems/compliance rules. Never run a single plain SHA-256 pass and expect offline resistance.

### 24.4. Hashing vs. Encryption Serve Distinct Goals

| Requirement | Appropriate Mechanism |
| --- | --- |
| Verify user entered the right password | Password hashing + per-record salt & cost params |
| Recover customer phone/email for business workflows | Managed encryption beyond access control if warranted |
| Verify who signed a document | Digital signature |
| Establish session keys over public links | Authenticated key exchange |
| Detect altered ciphertext bytes | AEAD authentication tag |

### 24.5. Never Use Password Hashing to "Encrypt Files"

Password hashing is one-way, not reversible file encryption. Encrypting files under a user passphrase requires a proper password-based KDF feeding AEAD with explicit file framing and key-recovery planning.

## 25. Key Lifecycle Management: Generate, Store, Use, Rotate, and Destroy

Even strong cryptography fails if keys leak or are misused.

### 25.1. Lifecycle

~~~text
Generate key
     |
     v
Store securely and assign identity/version
     |
     v
Authorize use
     |
     v
Encrypt / Decrypt / Sign / Agree
     |
     +---- Rotate / Rewrap / Rekey ----+
     |                                 |
     v                                 v
Retire old key                    New active key
     |
     v
Archive if needed / Destroy subject to retention
~~~

### 25.2. Key Generation

Use OS/library CSPRNGs. Never:

- Seed keys from timestamps.
- Use `random.randint` for secret keys.
- Derive "keys" by encoding predictable strings lacking entropy.
- Hard-code keys in source repos.
- Reuse production keys in dev/test for convenience.

### 25.3. Key Storage

Options matched to threat models:

- Managed KMS/HSM backed by strict IAM and auditing.
- Dedicated secret managers delivering scoped runtime secrets.
- Hardware keystores / secure enclaves on client devices.
- Key wrapping paired with separated storage permissions.

No storage tier defends against an already-compromised application **currently authorized to call decrypt**. Bound scopes, operation rates, and blast radius.

### 25.4. Key Versions and Key IDs

Ciphertext records should record metadata:

~~~text
format_version = 1
algorithm = "AES-256-GCM"
key_id = "data-key-2026-11"
nonce = ...
ciphertext_and_tag = ...
aad_binding = ...
~~~

`key_id` is non-secret yet must resist context tampering. Never trust caller-supplied `algorithm` or `key_id` headers blindly to trigger weak modes or cross-purpose keys.

### 25.5. Rotation vs. Rewrap vs. Re-Encryption

- **Key rotation:** switching writes/active authority to a new key.
- **Rewrap:** keeping the underlying DEK intact while re-encrypting it under a new KEK.
- **Re-encryption:** decrypting payloads and encrypting anew under a fresh DEK.

Each carries distinct cost and residual risk. If a **DEK leaked**, merely rewrapping that DEK under a new KEK does not restore secrecy for data encrypted with it.

### 25.6. When Keys Are Lost

With zero surviving key copies, strong encryption renders **ciphertext permanently unrecoverable**. Design key backups, recovery quorums, retention, and destruction alongside confidentiality.

### 25.7. Accountability and Auditing

Who can invoke `decrypt`? Create keys? Edit key policies? Are grants and decrypt calls audited? Is duty separation enforced between DB ops and KMS admins? **Key usage privileges rival raw ciphertext access in impact.**

## 26. Envelope Encryption: Managing Many Data Keys with One Root Key

**Envelope encryption** encrypts each object under a unique data key without exposing master keys directly to bulk processing paths.

~~~text
                     KMS / HSM
                        |
                    KEK (Key Encryption Key)
                        |
                   Wrap / Unwrap
                        |
             wrapped DEK (per object)
                        |
                        v
Object plaintext -- AEAD with DEK --> ciphertext
                        |
               Store encrypted object,
               nonce, tag, wrapped DEK, metadata
~~~

### 26.1. DEK vs. KEK

- **DEK (Data Encryption Key):** encrypts actual payload bytes.
- **KEK (Key Encryption Key):** protects DEKs, typically locked inside KMS/HSM.

### 26.2. Write Path

1. App obtains/generates a fresh DEK per contract.
2. App AEAD-encrypts payload using that DEK.
3. DEK is wrapped/encrypted under managed KEK.
4. App stores ciphertext, wrapped DEK, version, nonce/tag, and AAD context.
5. App minimizes memory lifetime of plaintext and raw DEKs.

### 26.3. Read Path

1. Verify caller identity and **data authorization**.
2. Fetch ciphertext, wrapped DEK, and metadata.
3. Authorized app calls KMS to unwrap DEK.
4. Run AEAD verification and decryption with matching nonce/AAD/tag.
5. Return plaintext solely to authorized callers.

### 26.4. Envelope Encryption Is Not E2EE

If the backend can unwrap DEKs and return plaintext to users, the server remains a trusted plaintext endpoint. True E2EE keeps unwrap authority solely on end devices.

### 26.5. DEK Compromise vs. KEK Compromise Blast Radius

Leaking one per-object DEK limits exposure to that single object under sound boundaries. Compromising a KEK alongside wrapped DEKs threatens millions of objects—demanding **least privilege, audits, and rotation/revocation** at the KMS tier.

## 27. Don't Rely on Encryption Alone: Replay, Context Swaps, and Key Confusion

### 27.1. Replay

An authenticated ciphertext captured intact can be replayed identically. If the server runs "increment attempt count" per valid decryption, replaying one ciphertext triggers **multiple side effects**.

Defend at the application layer with unique `request_id` values, transactional dedup, state machines, and deadlines.

### 27.2. Cross-Tenant Confusion

Encrypted scores for Tenant A must never migrate into Tenant B simply because storage shares one physical key. Bind `tenant_id`, `record_id`, `purpose`, and `format_version` into AAD/identifiers and **enforce independent authorization**.

### 27.3. Key and Algorithm Confusion

Self-declared `alg="none"` or arbitrary `key_id` fields break verification when apps trust headers blindly. Enforce strict algorithm allowlists, usage-bound keys, and versioned parsers.

### 27.4. Avoid Leaky Decryption Errors

Never log plaintext, raw keys, or sensitive snippets on error. Across network boundaries, emit consistent verification failures rather than timing/error "oracles" leaking secret info.

### 27.5. Valid Key, Wrong Recipient

A properly encrypted file still leaks if broken API authorization serves it to an unauthorized account. Enforce all four together:

- **Authentication:** who is calling?
- **Authorization:** what are they permitted to access?
- **Cryptographic verification:** do key, tag, and context match?
- **Audit/monitoring:** who accessed what?

## 28. Multi-Layered Security Model for a Grade Record

Consider a grade record:

~~~json
{
  "student_id": 101,
  "lesson_id": 12,
  "score": 8.5,
  "graded_at": "2026-11-29T09:00:00Z"
}
~~~

Trace every hop:

| Stage | Goal | Controls |
| --- | --- | --- |
| Browser → API | Prevent wire eavesdropping/tampering | TLS + certificate/hostname validation |
| API request | Stop unauthorized edits/reads | Authentication + authorization + input validation |
| API → DB | Protect internal connections and DB rights | Internal TLS where appropriate, scoped DB roles, parameterized SQL |
| Data in DB | Reduce storage theft exposure | Encryption at rest / field encryption where needed, access controls |
| Queue event | Prevent unnecessary grade proliferation | Minimal payload schema, topic ACLs, encryption, retention |
| Backups | Prevent leaking full historical grades | Backup encryption + key governance + restore drills |
| Logs | Keep plaintext/tokens/keys out | Redaction, restricted log access, retention bounds |
| Key management | Prevent blanket decryption rights everywhere | KMS/HSM IAM, rotation, audits |

### 28.1. Not Every Field Encrypts Identically

`student_id` supports joins and indices; encrypting it naively breaks lookups. Field-level encryption requires weighing query needs, indexing, migrations, and business rules.

**Never invent deterministic encryption** purely to keep fields searchable: deterministic ciphertexts leak equality and frequency patterns. Encrypted search requires specialized, rigorously analyzed constructions.

### 28.2. Encryption Does Not Hide Metadata

Even with encrypted grade payloads, observers may see:

- Client IPs and timestamps.
- Message sizes.
- Request counts.
- Headers/routes at TLS termination points.
- Unencrypted record IDs or query patterns.

Include metadata exposure explicitly in threat models when sensitive.

## 29. Choosing Primitives by Requirement

| Requirement | Typical Appropriate Mechanism | What Remains Unsolved Automatically |
| --- | --- | --- |
| Encrypt a large file | AEAD with random symmetric key | Key distribution/storage, anti-replay |
| Send secret without pre-shared key | Hybrid public-key encryption/KEM per protocol | Public-key authentication, access control |
| Derive mutual session keys | Authenticated (EC)DHE + KDF | Peer authentication and full protocol rules |
| Verify document signature | Digital signature + trusted public keys | Does not hide content |
| Secure HTTP transport | Properly verified HTTPS/TLS | Server endpoint authorization |
| Store login passwords | Policy-compliant Argon2id/scrypt/PBKDF2 | MFA, rate limits, anti-phishing |
| Protect DB/object storage | At-rest / field encryption + KMS | DB query rights and endpoint plaintext leaks |
| Multi-reader shared objects | DEK + per-recipient wrapped DEKs | Revoking previously downloaded plaintext |
| Detect tampered ciphertext | AEAD tag / MAC | Replays of intact valid messages |
| Attribute message to signing key | Digital signature + identity binding | Signer's business authorization |
| Prevent duplicate retries | Idempotency + transaction constraints | Not solved by encryption |
| Limit key theft on endpoints | Least privilege, HSM/KMS, isolation, audit | No single control makes endpoints immune |

## 30. Python Example: AES-GCM Encryption and Tamper Detection

To avoid hand-rolling primitives, this illustrative snippet uses `AESGCM` from **cryptography**. Install the library before testing locally; this educational snippet has not been run here.

~~~python
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# DEMO: keep key strictly in memory here.
# Never hard-code keys in source or print them to logs.
key = AESGCM.generate_key(bit_length=256)

aesgcm = AESGCM(key)

# Standard AES-GCM example using a 12-byte nonce.
# Every encryption under the same key must use a distinct nonce.
nonce = os.urandom(12)

plaintext = "Student score: 8.5".encode("utf-8")

# AAD is authenticated yet unencrypted.
aad = b"tenant=school-A|record=grades|format=v1"

# Returns ciphertext concatenated with authentication tag.
ciphertext_and_tag = aesgcm.encrypt(
    nonce,
    plaintext,
    aad,
)

recovered = aesgcm.decrypt(
    nonce,
    ciphertext_and_tag,
    aad,
)

assert recovered == plaintext

# Flip one byte in ciphertext: authentication fails.
modified = bytearray(ciphertext_and_tag)
modified[0] ^= 1

try:
    aesgcm.decrypt(nonce, bytes(modified), aad)
except InvalidTag:
    print("Rejected: ciphertext, tag, or AAD failed authentication.")
else:
    raise AssertionError("Tampered data was erroneously accepted")
~~~

### 30.1. Step-by-Step Explanation

1. `generate_key(bit_length=256)` draws a random AES key from the library's secure generator.
2. `os.urandom(12)` generates a 96-bit nonce for this single encryption.
3. `encode("utf-8")` converts text to bytes; **UTF-8 encoding is not security encryption**.
4. `aesgcm.encrypt` consumes nonce, plaintext, and AAD.
5. `aesgcm.decrypt` expects identical nonce, ciphertext+tag, and AAD.
6. Flipping one byte causes tag verification to throw `InvalidTag`.
7. The app rejects the result completely instead of reading unverified bytes.

### 30.2. What If AAD Changes?

~~~python
wrong_aad = b"tenant=school-B|record=grades|format=v1"

try:
    aesgcm.decrypt(nonce, ciphertext_and_tag, wrong_aad)
except InvalidTag:
    print("AAD context mismatch")
~~~

This demonstrates **AAD is integrity-authenticated** even though its bytes remain readable.

### 30.3. Toy Nonces Do Not Scale to Every Workload Automatically

`os.urandom(12)` fits brief demos. Encrypting **huge message counts under one key**, multi-writer concurrency, or strict collision tolerances requires protocol-endorsed nonce coordination or frequent key rotation.

Never set `nonce = b"\x00"*12` repeatedly under one key. Never invent timestamps as nonces casually. Never treat keys, nonces, and ciphertexts as ad-hoc reusable parameters.

### 30.4. Storing Ciphertext for Later Retrieval

Define explicit record framing:

~~~text
version
allowlisted algorithm identifier
key_id or wrapped DEK
nonce
reconstructible deterministic AAD bytes
ciphertext_and_tag
~~~

Protect bindings across **key ID, tenant, record, and version**, storing keys safely. Losing the key or failing to reconstruct exact AAD makes records unreadable.

### 30.5. Applications Still Need Authorization

Valid decryption and tags never imply Student 102 may view Student 101's grades. Pair decryption with **authentication and authorization** per request.

## 31. Python Example: X25519 + HKDF Shared Key Derivation

This snippet simulates **Alice and Bob inside one process** purely to show matching derived bytes—not real network communication.

~~~python
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


# Both parties generate X25519 key pairs.
alice_private = x25519.X25519PrivateKey.generate()
alice_public = alice_private.public_key()

bob_private = x25519.X25519PrivateKey.generate()
bob_public = bob_private.public_key()

# Over real networks, authenticate peer public keys/key shares.
alice_shared = alice_private.exchange(bob_public)
bob_shared = bob_private.exchange(alice_public)

assert alice_shared == bob_shared

# Both sides must agree on salt and info via protocol rules.
salt = os.urandom(16)
info = b"learning-platform/x25519-demo/v1"


def derive_session_key(shared_secret: bytes) -> bytes:
    kdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        info=info,
    )
    return kdf.derive(shared_secret)


alice_key = derive_session_key(alice_shared)
bob_key = derive_session_key(bob_shared)

assert alice_key == bob_key
print("Both sides derived the same 32-byte key.")
~~~

### 31.1. What This Snippet Actually Proves

- Two independent X25519 key pairs agree on identical secret bytes.
- `alice_private.exchange(bob_public)` equals `bob_private.exchange(alice_public)`.
- Identical HKDF `salt` and `info` emit matching 32-byte keys.
- Output key bytes can feed a cipher layer when embedded in a complete protocol.

### 31.2. What It Does Not Prove

- **No authentication of Alice or Bob.** On real networks, interceptors can swap key shares.
- **No certificates, signatures, or identity binding** across a handshake.
- **No full transcript binding**, key confirmation, or downgrade protection.
- **No client→server vs. server→client key separation**.
- **No traffic nonce, rekeying, or sequence policy**.
- **No anti-replay or session state machine**.
- **No secret-handling guarantees if a process crashes or gets compromised**.

Thus this illustrates **mathematical primitives**, not a blueprint for inventing custom TLS. Real systems should rely on **maintained TLS stacks** rather than building custom authenticated key exchanges.

### 31.3. Never Print Private Keys, Shared Secrets, or Derived Keys

Notice `print` reports only agreement status. Never print or log `alice_private`, `bob_private`, `alice_shared`, or `alice_key`.

### 31.4. A Public Key Alone Is Not a Certificate

Even if `bob_public` travels uncorrupted across bytes, Alice still needs proof **that key belongs to Bob**. Authentication is a protocol requirement never proven by in-process `alice_key == bob_key`.

## 32. End-to-End Case Study: Protecting Grades Across Web, DB, and Workers

Suppose a learning platform supports three workflows:

1. Students submit assignments via the web.
2. A grading worker saves results and completion states.
3. Authorized staff/students view grade reports via API and dashboard.

### 32.1. Assets to Protect

- Login credentials and session tokens.
- Submissions and grades.
- Student profiles.
- Data-encryption keys and service signing keys.
- Grade-change audit trails.
- Backups and sensitive documents.

### 32.2. Illustrative Architecture

~~~text
               [ Student Browser ]
                         |
                        TLS
                         |
                   [ API Gateway ]
                         |
                  AuthN + AuthZ
                         |
                  [ Learning API ]
                    /          \
             Internal TLS    Event / job queue
                |                 |
             [ Database ]   [ Grading worker ]
                |                 |
           DB/storage         Key management
           encryption         & audit
                |
             [ Backups ]
                |
        Backup keys / restore policy
~~~

Diagrams do not auto-enforce security: **"Internal TLS" is a deployment requirement to configure and verify**, and queue/worker/KMS hops equally belong in the threat model.

### 32.3. When a Student Submits Work

1. Browser validates HTTPS server certificate/hostname and completes TLS.
2. Request bytes encrypt across the hop to the TLS terminator.
3. API authenticates the student, verifies submission authorization, and validates inputs.
4. API writes through a least-privilege DB connection inside a transaction.
5. For field-level encryption, the app draws DEK/nonce per policy, AEAD-encrypts sensitive payloads, and wraps DEKs via KMS.
6. API logs **request ID, status, and timestamps**, omitting passwords, tokens, private keys, and sensitive plaintext.
7. Return success only at the contract-defined commit/accepted point.

### 32.4. When Grading Workers Process Jobs

Workers need permissions **to read assigned submissions and write corresponding scores**—never organization-wide private keys or unrestricted DB decryption rights.

- Authenticate worker/service identity.
- Enforce narrow IAM/DB roles.
- Unwrap DEKs strictly when authorized and scoped.
- Minimize secret residency in memory.
- Emit audit records on grade updates and sensitive unwrap calls.

### 32.5. When Instructors View Reports

TLS deters network eavesdroppers, yet **authorization** governs which classes an instructor may view. DB encryption lowers storage risk without stopping an API bug from returning the wrong class's grades.

### 32.6. When Keys Must Rotate

To phase out an old KEK:

- Map which DEKs rely on that KEK.
- Provision and scope the replacement KEK.
- Rewrap DEKs or re-encrypt records based on risk assessment.
- Update version metadata and verify decryption tests.
- Keep legacy key access constrained strictly to unmigrated records per policy.
- Decommission old key permissions cleanly with audit logs.

Account for **backups, replicas, archives, and in-flight jobs**, not only primary tables.

### 32.7. When Data or Keys Leak

Distinguish two incidents:

- **Ciphertext/backup leaked without keys:** exposure depends on algorithm, nonces, key governance, and unencrypted metadata; investigate carefully rather than assuming "zero risk."
- **Both keys and related ciphertext leaked:** treat covered records' confidentiality as compromised; rotating keys for new writes never erases previously exposed copies.

Incident playbooks require scope mapping, containment, rotation/re-encryption, audit forensics, and policy/legal notifications.

## 33. Failure Testing: What Must Always Be Rejected?

Cryptographic features need thorough **negative tests** alongside happy-path checks:

| Condition | Expected Outcome |
| --- | --- |
| Valid key, nonce, AAD, intact ciphertext/tag | Decrypts cleanly |
| Wrong key | Fails verification / rejects |
| Single-byte ciphertext flip | Fails tag verification |
| Modified or truncated tag | Fails verification |
| Swapped AAD (`tenant A` → `tenant B`) | Fails verification |
| Missing nonce or metadata | Rejects instead of guessing defaults |
| Non-allowlisted `key_id` or `alg` | Rejects cleanly per strict parser policy |
| Certificate hostname mismatch | Refuses connection for target host |
| Untrusted certificate chain | Rejects per trust anchor policy |
| Validly signed doc with altered body | Signature verification fails |
| Valid signature from unauthorized grader | Authorization layer denies update |
| Replayed intact encrypted request | Deduplicated without duplicate side effects |
| Lost DEK | Fails decryption cleanly per recovery policy |
| KMS outage | Refuses falling back silently to forbidden plaintext writes |
| Concurrent writers generating nonces | Zero `(key, nonce)` collisions by design |
| Legacy v1 ciphertext | Migrated per explicit policy or rejected cleanly—no silent downgrade |

### 33.1. Never "Fix" Failed Tests by Disabling Checks

If cert tests fail, never flip `verify=False` to pass builds. If AEAD tags fail, never catch-and-ignore `InvalidTag`. Security tests exist to verify **bad inputs are rejected**.

### 33.2. Unit vs. Integration vs. Operational Tests Answer Different Questions

- **Unit tests:** verify encrypt/decrypt, framing, AAD, key versions, and tamper rejections.
- **Integration tests:** verify KMS IAM, TLS configs, cert validation, DB roles, and backup restores.
- **Operational drills:** rehearse key rotations, cert expirations, KMS outages, and incident audits.
- **Reviews:** confirm maintained libraries, patched dependencies, and zero secret leaks.

### 33.3. Passing Functional Tests Never Proves a Custom Cipher Safe

A few hundred tests cannot prove a custom cipher resists cryptanalysis, side channels, or chosen-ciphertext exploits. Always adopt **vetted, standardized primitives and maintained libraries**.

## 34. Crypto Agility and Shifting Threat Landscapes

**Crypto agility** is the ability to upgrade algorithms, formats, and keys **cleanly and safely** as standards, libraries, threats, or policies evolve.

### 34.1. Why Versioning Matters

Encrypted data outlives software releases. Without format and key-version metadata, algorithm upgrades risk stranding millions of records unreadable.

Recommended record envelope:

~~~text
magic / format version
allowlisted algorithm suite
key identifier
nonce / IV
AAD context
ciphertext + tag
wrapped DEK / KEM ciphertext (if hybrid)
~~~

Serialize deterministically and verify against protocol rules so attackers cannot force weak suites by editing headers.

### 34.2. Safe Migrations Preserve Compatibility

Migration sequence:

1. Specify legacy and target algorithm/key policies.
2. Define versioned data formats.
3. Allow controlled decryption of legacy formats within scope.
4. Write all new records under target formats.
5. Re-encrypt or rewrap legacy records per rollout plan.
6. Track progress, monitor errors, and verify backup/restores.
7. Retire and block legacy algorithms once migration completes.

Never brute-try "every algorithm until something decrypts," which invites downgrade/confusion bugs and runaway latency.

### 34.3. Post-Quantum Cryptography (Introductory View)

Widely deployed public-key schemes relying on integer factorization or discrete logarithms could become vulnerable if **sufficiently powerful fault-tolerant quantum computers** are realized. **Post-quantum KEM and signature families** (e.g., lattice-based constructions) address that threat model.

This does **not** imply throwing out AES-GCM immediately or ad-hoc concatenating classical and post-quantum bytes on your own. Adopt standardized hybrid/post-quantum protocols and maintained libraries while evaluating key/message sizes, latency, compatibility, and rollout constraints.

### 34.4. Harvest Now, Decrypt Later

Adversaries intercepting encrypted traffic today might archive ciphertexts until future cryptanalytic or quantum advances break classical key exchange. Sensitive secrets needing multi-year or multi-decade secrecy therefore require **early migration roadmaps** factoring confidentiality lifetimes alongside present standards.

### 34.5. Swappability Alone Is Not Security

Crypto agility helps only when backed by **strict algorithm approval, compatibility testing, and controlled rollback**. Letting callers freely request any algorithm expands attack surface instead of improving readiness.

## 35. Seven-Step Cryptographic Design Method

### Step 1 — Define Protected Data and Secrecy Lifetime

What must stay secret—student grades, phone numbers, tokens, passwords? For minutes or decades? Must fields remain searchable, aggregatable, or shared?

### Step 2 — Define Adversaries and Boundaries

Can adversaries sniff networks, steal backups, alter ciphertexts, spoof endpoints, or breach API hosts? Each capability drives distinct requirements.

### Step 3 — Select Specific Security Goals

Do you need confidentiality, integrity, sender authenticity, peer identity, anti-replay, auditability, availability, or authorization? Never lump them under one vague word: "encrypt."

### Step 4 — Choose Maintained Primitives and Protocols

Examples:

- HTTPS channels: vetted platform/library TLS.
- Application data: supported AEAD with strict nonce hygiene.
- No pre-shared secret: standardized authenticated key exchange / hybrid encryption.
- Passwords: salted memory-hard password hashing.
- Signed records: digital signatures + identity binding.

### Step 5 — Map Key Custody and Scope

Single party or multi-party? Server, client, HSM, or KMS? Separated key usage and key IDs? If one worker compromises, can it decrypt the whole DB or only scoped items?

### Step 6 — Design Failure and Recovery Modes

Specify exact behavior on bad tags, lost keys, KMS downtime, expired certs, nonce counter resets, replays, and mid-rotation reads. Never fall back silently to plaintext against contract.

### Step 7 — Test, Audit, and Govern Evolution

Automate positive and negative tests, monitor key usage and rotations, omit secrets from logs, plan format/protocol upgrades, and rehearse incidents.

**Key takeaway:** picking an algorithm is only one piece; real safety comes from **matching goals, primitives, protocols, key custody/availability, and safe failure modes** to your threat model.

## 36. Practice Exercises with Solutions

Solve each problem under stated assumptions before checking answers. Small DH numbers remain strictly **toy educational arithmetic**, never safe for real applications.

### Exercise 1. Plaintext, Ciphertext, and Encoding

**Prompt:** `"score=8.5"` is converted to Base64. Is it encrypted securely?

**Solution:** **No.** Base64 is public, keyless reversible encoding. Anyone can decode it effortlessly; use proper encryption if confidentiality is needed.

### Exercise 2. Confidentiality vs. Integrity

**Prompt:** Two parties encrypt messages without checking integrity. Can they claim attackers cannot alter contents?

**Solution:** No. Confidentiality-only encryption modes remain vulnerable to **malleability** or predictable plaintext corruption. Use AEAD or standard encrypt-then-authenticate designs.

### Exercise 3. Authentication vs. Authorization

**Prompt:** A server verifies Student A's account over valid HTTPS. Does that entitle Student A to view Student B's grades?

**Solution:** No. Authentication verifies identity; **authorization** decides whether A can access B's records. TLS never enforces record permissions.

### Exercise 4. Shared Symmetric Keys

**Prompt:** In basic symmetric encryption, who must possess key `K` to decrypt ciphertext?

**Solution:** The recipient must hold `K` or a protocol-derived decryption key. Holding ciphertext alone prevents recovery under cryptographic assumptions.

### Exercise 5. Symmetric Key Distribution

**Prompt:** Alice and Bob share no secure channel, so Alice sends an AES key in plaintext first before encrypting subsequent messages. What goes wrong?

**Solution:** Any eavesdropper capturing the plaintext message steals **the AES key**, decrypting all later traffic. Establish keys over authenticated key exchange or hybrid public-key encryption.

### Exercise 6. Key Length vs. Entropy

**Prompt:** Two 32-byte keys exist: Key A holds 32 uniformly random bytes; Key B holds 32 `'A'` characters. Do they resist guessing equally?

**Solution:** No. Key B is trivial to guess; **byte length does not equal entropy**. Generate secret keys solely with CSPRNGs.

### Exercise 7. Key Search Space Size

**Prompt:** How many values exist for a uniform `n`-bit key? How does adding 1 bit change the space?

**Solution:**

\[
|\mathcal{K}|=2^n,\qquad 2^{n+1}=2\cdot2^n.
\]

One extra bit **doubles the ideal brute-force search space**—ignoring implementation bugs, key leaks, or cryptanalysis.

### Exercise 8. AES Block Cipher vs. Modes

**Prompt:** What block size does raw AES process? Does "using AES-256" prove integrity protection?

**Solution:** AES uses **128-bit blocks** regardless of 128/192/256-bit key lengths. "AES-256" specifies key length only; integrity requires modes like AES-GCM AEAD.

### Exercise 9. ECB

**Prompt:** Encrypting two identical plaintext blocks under AES-ECB with the same key yields identical ciphertext blocks. True? Why risky?

**Solution:** **Yes.** ECB exposes repeated structural patterns in plaintext. Never use ECB for general application payloads.

### Exercise 10. AEAD

**Prompt:** What key guarantee does AEAD add over confidentiality-only encryption?

**Solution:** AEAD provides joint **confidentiality and integrity/authentication over ciphertext and AAD**. Applications must reject plaintext if verification fails.

### Exercise 11. Modified Authentication Tag

**Prompt:** An attacker flips 1 byte in an AES-GCM tag. What must the app do?

**Solution:** **Reject verification/decryption** immediately, ignoring any partial bytes. Standard AEAD APIs raise errors like `InvalidTag`.

### Exercise 12. AAD

**Prompt:** Header `tenant_id=school-A` is passed as AAD. Is it encrypted secretly?

**Solution:** **No.** AAD is **authenticated, not encrypted**. Hide sensitive headers inside ciphertext or via dedicated metadata protections.

### Exercise 13. Altered AAD

**Prompt:** Given intact ciphertext/key/nonce/tag, the receiver supplies `tenant_id=school-B` instead of `school-A` as AAD. Expected outcome?

**Solution:** AEAD tag check **fails**, aborting decryption. This lets AAD cryptographically bind ciphertext to tenant/context.

### Exercise 14. Static Nonces

**Prompt:** A service uses AES-GCM with 12 zero bytes as nonce for every message under one key. Is this safe?

**Solution:** **No.** Reusing `(key, nonce)` in GCM breaks security catastrophically. Guarantee nonce uniqueness per key.

### Exercise 15. Multi-Instance Nonces

**Prompt:** Two workers share one key and both start counter nonces at 0. What risk occurs?

**Solution:** Both instances emit colliding `(key, nonce)` pairs. Partition nonce spaces, use distinct keys, or coordinate sequences cleanly.

### Exercise 16. Unlimited Random Nonces?

**Prompt:** Does generating 96-bit CSPRNG nonces let you encrypt infinite messages under one AES-GCM key safely?

**Solution:** **No.** Collision odds and protocol bounds rise with message counts; obey library limits and rotate keys regularly.

### Exercise 17. Publishing Public Keys

**Prompt:** Bob publishes his public key online. Does this reveal his private key under standard asymmetric security?

**Solution:** **Public keys are meant to be published**—private keys remain infeasible to compute under sound parameters. Still, key distribution channels must be **authenticated** so recipients don't fetch an impostor's key.

### Exercise 18. Do Signatures Hide Messages?

**Prompt:** Alice signs a plaintext notice with Ed25519 and sends message + signature. Can outsiders read the notice?

**Solution:** **Yes**—signatures don't encrypt. Encrypt separately if secrecy is required.

### Exercise 19. Valid Signature vs. Permission

**Prompt:** A request signature verifies cleanly against an instructor's key, yet that instructor lacks rights to change grades in that class. Update the grade?

**Solution:** **No.** Signatures prove key origin and integrity; **authorization** checks whether that principal is allowed to mutate the target object.

### Exercise 20. RSA-OAEP vs. RSA-PSS

**Prompt:** Do both serve the same function?

**Solution:** No. **RSA-OAEP** encrypts; **RSA-PSS** signs. Never confuse "private-key encryption" with modern signature schemes.

### Exercise 21. Why Hybrid Encryption?

**Prompt:** A 1 GiB file needs encrypting for Bob. Why not encrypt every byte directly with raw public-key encryption?

**Solution:** Public-key ciphers limit block/input sizes and carry high cost. **Hybrid encryption** AEAD-encrypts the file with a fresh symmetric DEK, then protects/encapsulates that DEK for Bob asymmetrically.

### Exercise 22. DEK and KEK

**Prompt:** In envelope encryption, which key encrypts data and which protects the data key?

**Solution:** **DEK** encrypts data; **KEK** wraps/encrypts DEKs inside KMS/HSM.

### Exercise 23. Rotation and Rewrap

**Prompt:** KEK rotates and DEKs get rewrapped under the new KEK without changing DEKs. Was data re-encrypted under a new DEK?

**Solution:** **No.** Rewrapping swaps only the outer DEK protection layer; payloads remain under the old DEK. If the DEK leaked, rewrap does not repair exposure.

### Exercise 24. Toy Diffie–Hellman

**Prompt:** With `p=23`, `g=5`, Alice picks `a=6` and Bob picks `b=15`. Compute public shares and shared secret.

**Solution:**

\[
A=5^6\bmod23=8,\quad B=5^{15}\bmod23=19.
\]

\[
S_A=19^6\bmod23=2,\quad S_B=8^{15}\bmod23=2.
\]

Both derive **2**. Parameters are far too tiny and **unsafe for real systems**.

### Exercise 25. Unauthenticated DH

**Prompt:** Alice and Bob derive a DH shared secret over a channel interceptors can modify. Are they guaranteed to share the secret solely with each other?

**Solution:** **No.** A man-in-the-middle swaps shares to hold separate secrets with both parties. Use authenticated key exchange verifying peer identities and handshake transcripts.

### Exercise 26. Is X25519 File Encryption?

**Prompt:** Should code call `X25519PrivateKey.exchange` to "decrypt AES ciphertext" directly?

**Solution:** No. X25519 runs **key agreement**, outputting a shared secret fed through a KDF into AES-GCM/ChaCha20-Poly1305 AEAD.

### Exercise 27. Can HKDF Add Entropy to Weak Passwords?

**Prompt:** User sets password `"123456"`. Does running it through HKDF to produce 32 bytes yield an unguessable 256-bit secret?

**Solution:** **No.** Long KDF outputs add zero entropy to weak inputs. Passwords demand slow salted password hashing/KDFs like Argon2id/scrypt per policy.

### Exercise 28. Key Separation

**Prompt:** Why separate client→server and server→client session keys?

**Solution:** Separates directional nonce spaces and message framing, preventing reflection or cross-direction cryptographic collisions via standard key schedules.

### Exercise 29. Hostname Mismatch

**Prompt:** Client calls `https://grades.example.edu` and gets a cert valid only for `other.example.edu`. Bypass hostname checks to proceed?

**Solution:** **No.** Reject identity mismatches and fix certificate config; skipping checks allows endpoint impersonation.

### Exercise 30. Root CAs and Trust Chains

**Prompt:** Does a certificate signed by any arbitrary key justify trusting a server?

**Solution:** **No.** Validate the signature chain up to trusted anchors alongside hostname, validity dates, and policy extensions; attackers can sign arbitrary certs under self-generated keys.

### Exercise 31. Where Does TLS Use AES?

**Prompt:** After a modern TLS handshake completes, are HTTP bytes typically encrypted with asymmetric RSA or symmetric AEAD?

**Solution:** **Symmetric AEAD** using derived session traffic keys. Asymmetric crypto authenticates endpoints and establishes keys during the handshake—not per-byte HTTP encryption.

### Exercise 32. Does TLS Authenticate Users Automatically?

**Prompt:** A browser loads a site cleanly over HTTPS. Does the server automatically know the visitor is Student ST001?

**Solution:** **No.** Standard HTTPS authenticates the server to the browser; user identity requires separate login/session/auth layers (and even mTLS requires mapping client certs to business permissions).

### Exercise 33. Forward Secrecy

**Prompt:** A server uses authenticated ephemeral (EC)DHE and erases old ephemeral secrets properly. Years later, its long-term signing private key leaks. Does that decrypt recorded historical sessions automatically?

**Solution:** Under proper forward-secrecy guarantees, **no**—leaking only the long-term identity key does not recover deleted ephemeral secrets. However, leaked session keys or live endpoint compromises during the session negate this protection.

### Exercise 34. Replaying Valid Ciphertext

**Prompt:** A valid AES-GCM request with intact tag arrives twice identically. Does AEAD stop the server from applying the write twice?

**Solution:** **No.** AEAD verifies payload/AAD integrity, not uniqueness over time. Use replay caches or transactional idempotency keys.

### Exercise 35. Password Storage

**Prompt:** An API only checks login passwords. Store plaintext, AES-encrypted passwords, or salted memory-hard password hashes?

**Solution:** Use **salted password hashing** (e.g., Argon2id/scrypt per policy) rather than recoverable AES encryption, paired with rate limits, MFA, and threat-appropriate defenses.

### Exercise 36. Encryption at Rest

**Prompt:** DB enables full-disk encryption, yet a SQL user holds `SELECT` on the grades table. Can that account read decrypted scores?

**Solution:** **Yes**—disk encryption protects physical media at rest, not authorized queries served transparently by the DB engine. Enforce DB permissions and field-level protection when warranted.

### Exercise 37. Lost Data Keys

**Prompt:** An object is AEAD-encrypted properly, yet every copy of the DEK is lost. Can plaintext be recovered from the tag and nonce alone?

**Solution:** **No** under strong cryptographic assumptions. Maintain recoverable key backups/policies; tags and nonces carry no key material.

### Exercise 38. KMS Outage

**Prompt:** KMS temporarily fails unwrap calls. Should the app silently write new records as plaintext to keep uptime?

**Solution:** **No**, if security policy mandates encryption. Fail closed, queue safely, or follow an **explicitly approved** degraded policy—never drop encryption silently.

### Exercise 39. Metadata and AAD

**Prompt:** An encrypted grade record for `school-A` gets swapped into `school-B` under a shared storage key. How can tampering be caught?

**Solution:** Bind `tenant_id`, record context, purpose, and version into **AAD** (or isolate keys per tenant) verified on decryption, plus independent app authorization.

### Exercise 40. Post-Quantum Planning

**Prompt:** Sensitive data needs 20-year secrecy. Should teams ignore key-agreement upgrades completely just because current TLS works today?

**Solution:** **No.** Assess "harvest now, decrypt later" exposure against confidentiality lifetimes, adopt standardized KEM/protocol roadmaps, and test **crypto agility** without ad-hoc primitive hacks.

## 37. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Base64 is encryption." | Base64 is keyless public encoding. |
| "Encrypted data cannot be modified." | Unauthenticated encryption permits manipulation; use AEAD/tags properly. |
| "AES-256 prevents replays automatically." | Encryption carries no replay state; anti-replay requires separate mechanisms. |
| "Longer keys eliminate every flaw." | Entropy, nonces, implementation bugs, permissions, and key leaks still apply. |
| "32 `'A'` bytes match 32 random bytes in strength." | Byte count is not entropy. |
| "Raw AES encrypts full files safely without modes." | AES is a block cipher needing modes/AEAD and framing. |
| "ECB equals GCM as another fine choice." | ECB leaks structural patterns and lacks authentication. |
| "CTR/CBC provide built-in integrity." | Neither detects modification alone; proper authentication is mandatory. |
| "Ignore bad tags and use decrypted output." | Reject all unverified plaintext immediately. |
| "AAD is hidden secretly like ciphertext." | AAD is integrity-authenticated **only, never encrypted**. |
| "Nonces must stay secret like keys." | Nonces are normally public yet must obey uniqueness rules per key. |
| "Fixed zero nonces in GCM are harmless for debugging." | Reusing `(key, nonce)` in GCM breaks security catastrophically. |
| "CSPRNG random nonces work endlessly under one key." | Collisions and byte/message caps demand rotation or coordination. |
| "Independent workers counting from 0 avoid collisions." | Shared keys across workers collide; partition nonces or split keys. |
| "Public keys must be hidden." | Public keys are publishable; **binding identity authentically** is what matters. |
| "Send private keys along for faster verification." | Private keys stay strictly private; share public keys only. |
| "Holding any public key identifies the owner." | Requires trust bindings/PKI. |
| "Private-key RSA encryption equals modern signatures." | Signatures use dedicated schemes/encodings distinct from raw decryption. |
| "Digital signatures hide message contents." | Signatures authenticate origin/integrity without encrypting. |
| "Valid signatures grant authorization everywhere." | Always enforce identity and permission checks separately. |
| "Ed25519 works anywhere X25519 is called." | Ed25519 signs; X25519 agrees keys. |
| "X25519 outputs encrypted files directly." | X25519 produces shared secrets requiring KDF + AEAD. |
| "Public DH values reveal the shared secret too." | Sound parameters keep deriving shared secrets infeasible publicly. |
| "Plain DH resists MITM attacks." | Requires authenticated key exchange. |
| "Toy DH `p=23` works in production." | Tiny parameters break instantly; strictly educational. |
| "KDFs generate entropy out of weak passwords." | KDFs preserve/expand entropy, never invent it from `'123456'`. |
| "HKDF and Argon2id swap freely for passwords." | HKDF fits high-entropy keys; passwords need memory-hard salted KDFs. |
| "Hybrid encryption encrypts entire files with RSA." | Uses AEAD for bulk payloads and public-key/KEM for wrapping the DEK. |
| "RSA-OAEP and RSA-PSS both sign data." | OAEP encrypts; PSS signs. |
| "HTTPS is pure AES so certificates aren't needed." | TLS binds handshake auth, key agreement, schedules, and AEAD. |
| "HTTPS login proves the end user authenticated." | Web TLS usually authenticates the server; user login is separate. |
| "Any signed certificate suffices." | Verify trust chain, hostname, validity window, and usage extensions. |
| "Disabling cert validation keeps connections safe via encryption." | Breaks server authentication, exposing connections to MITM. |
| "TLS to the gateway encrypts every backend hop." | Check internal links past TLS termination points. |
| "Forward secrecy stops live session endpoint breaches." | Protects past sessions under key-hygiene bounds, not live host compromise. |
| "Full-disk encryption blocks DB accounts running SELECT." | DB decrypts transparently for authorized SQL readers. |
| "Server-side DB encryption is E2EE." | When servers unwrap keys to view plaintext, they remain trusted plaintext hosts. |
| "AES password storage beats hashing." | Password verification warrants salted one-way password KDFs. |
| "Lost keys recover via tags and nonces." | Impossible; key backups and governance are mandatory. |
| "Rotating keys automatically re-encrypts old rows." | Existing records require rewrap/re-encryption or old key retention. |
| "Rewrapping KEKs fixes leaked DEKs." | Previously exposed DEKs still decrypt past blobs; re-encrypt data. |
| "Write plaintext harmlessly during KMS outages." | Breaks confidentiality contract; fail closed or follow approved policy. |
| "Valid AEAD guarantees one-time processing." | Replay intact requests unless checked with anti-replay/idempotency. |
| "Share one giant key across all tenants safely." | Blast radius stays large; isolate keys/AAD and enforce authz. |
| "Passing unit tests proves a custom cipher secure." | Cryptanalysis and side-channel attacks defeat amateur ciphers. |
| "Post-quantum means ad-hoc mixing into TLS yourself." | Adopt vetted standards, maintained libraries, and crypto agility. |
| "Encryption hides payload sizes and timing too." | Metadata and traffic patterns still leak without separate defenses. |

## 38. Design, Implementation, and Review Checklist

Before shipping cryptography-backed features, verify:

1. **Which fields demand secrecy?** For how long?
2. **Can adversaries sniff links, alter messages, or breach endpoints?**
3. **Do goals cover confidentiality, integrity, and authenticity?**
4. **How are users, services, and public keys authenticated?**
5. **Where does per-object / per-action authorization execute?**
6. **Are only vetted, maintained primitives and protocols used (zero custom crypto)?**
7. **Was AEAD selected over unauthenticated encryption?**
8. **Does your library enforce exact primitives, modes, and sizes?**
9. **Are keys generated via CSPRNGs?**
10. **Does true key entropy match the threat model?**
11. **Are keys kept out of source code, git history, and logs?**
12. **Are signing, key-agreement, and data-encryption keys strictly separated?**
13. **Are public keys bound to identities via trusted chains or registries?**
14. **Does key agreement prevent man-in-the-middle swaps?**
15. **Do KDFs / key schedules bind context and enforce key separation?**
16. **Do nonces/IVs obey every algorithm invariant?**
17. **Can multi-writer concurrency, restarts, or failovers collide nonces?**
18. **Are per-key message/byte caps tracked?**
19. **Does invalid tag verification fail completely with zero partial plaintext use?**
20. **Does AAD bind tenant, record ID, and format metadata cleanly?**
21. **Is AAD serialized deterministically without delimiter collisions?**
22. **Does everyone remember AAD is unencrypted?**
23. **Do side-effect endpoints prevent replays / ensure idempotency?**
24. **Are sequence numbers, versions, or deadlines enforced where ordering/freshness matter?**
25. **Does ciphertext framing preserve version, key ID, nonce, and tag?**
26. **Are algorithm/key confusion and downgrade paths blocked?**
27. **Are rotation, rewrap, and re-encryption procedures planned?**
28. **Is blast radius known for DEK vs. KEK compromise?**
29. **Are key backup and recovery processes matched to durability needs?**
30. **Are KMS/HSM and secret managers configured with least privilege?**
31. **Who can decrypt/sign/unwrap, and are usages audited?**
32. **Are plaintext and secrets minimized in memory?**
33. **Do logs, metrics, and traces omit private keys, passwords, and plaintext?**
34. **Does TLS enforce cert chains, hostnames, and validity windows?**
35. **Are internal hops past TLS termination properly evaluated/secured?**
36. **Is server TLS auth kept strictly separate from user/resource authorization?**
37. **Does storage need disk encryption, field encryption, or both?**
38. **Are login passwords hashed rather than reversibly encrypted?**
39. **Do passphrase-encrypted files use password-based KDFs properly?**
40. **Do teams accept that revoked readers might keep past decrypted downloads?**
41. **Are rotations, cert expirations, and KMS outages tested?**
42. **Do negative tests verify bad tags, AAD, keys, and altered bytes fail?**
43. **Are replays, multi-writer concurrency, and nonce limits tested?**
44. **Are schema/key migrations tested so historical records decrypt cleanly?**
45. **Is there a deprecation schedule for weak legacy suites?**
46. **Are long-lived confidentiality needs mapped to crypto-agility/post-quantum plans?**
47. **Are metadata and traffic-pattern leaks assessed?**
48. **Do incident runbooks cover key compromise, data leaks, and audit gaps?**
49. **Do DB/API access controls remain solid even if AES-GCM runs flawlessly?**
50. **Are absolute claims avoided outside documented threat-model scope?**

## 39. Glossary

| Term | Brief Definition |
| --- | --- |
| **Cryptography** | Mathematical and engineering discipline securing data via primitives and protocols |
| **Cryptosystem** | Algorithms, keys, rules, and state realizing cryptographic goals |
| **Plaintext** | Unencrypted input data |
| **Ciphertext** | Encrypted output data |
| **Encryption** | Protecting content secrecy via keying mechanisms |
| **Decryption** | Recovering plaintext when key, metadata, and checks pass |
| **Confidentiality** | Preventing unauthorized disclosure |
| **Integrity** | Detecting unauthorized modification within mechanism guarantees |
| **Authentication** | Verifying identity or message origin per contract |
| **Authorization** | Determining allowed actions for authenticated principals |
| **Freshness** | Protocol guarantee against replayed old messages |
| **Threat model** | Explicit model of adversaries, assets, capabilities, and trust boundaries |
| **Secret key** | Shared secret driving encryption/authentication or derivation |
| **Public key** | Shareable key of an asymmetric pair |
| **Private key** | Secret counterpart in an asymmetric pair |
| **Symmetric encryption** | Encryption sharing a secret across communicating endpoints |
| **Asymmetric cryptography** | Schemes built around public/private key pairs |
| **Block cipher** | Primitive transforming fixed-size blocks under a key |
| **Stream cipher** | Primitive generating a pseudorandom keystream combined with plaintext |
| **AES** | Advanced Encryption Standard, 128-bit block cipher |
| **AES-GCM** | AEAD combining AES with Galois/Counter Mode |
| **ChaCha20-Poly1305** | AEAD pairing ChaCha20 with Poly1305 authentication |
| **AEAD** | Authenticated Encryption with Associated Data |
| **AAD** | Associated data authenticated without encryption in AEAD |
| **Authentication tag** | Tag verifying ciphertext/AAD authenticity |
| **MAC** | Message Authentication Code keyed with a shared secret |
| **Nonce** | Protocol value normally never repeated under one key |
| **IV** | Initialization vector starting a cipher mode |
| **Salt** | Auxiliary value in KDFs / password hashing |
| **CSPRNG** | Cryptographically Secure Pseudorandom Number Generator |
| **Entropy** | Unpredictability of secret generation |
| **ECB/CBC/CTR** | Block cipher modes with distinct security properties |
| **Public-key encryption** | Encrypting under a public key; decrypting with its private key |
| **RSA-OAEP** | RSA public-key encryption padding scheme |
| **RSA-PSS** | RSA probabilistic digital signature scheme |
| **Digital signature** | Private-key signature verified via matching public key |
| **Ed25519** | Edwards-curve digital signature scheme |
| **ECDSA** | Elliptic Curve Digital Signature Algorithm |
| **Diffie–Hellman** | Secret-agreement protocol over discrete-log hardness |
| **ECDH** | Elliptic Curve Diffie–Hellman key agreement |
| **X25519** | Diffie–Hellman key agreement over Curve25519 |
| **Key agreement** | Protocol where both sides co-derive a shared secret |
| **Key transport** | Encrypting and sending a generated key to a peer |
| **KEM** | Key Encapsulation Mechanism |
| **Shared secret** | Common secret established via protocol exchange |
| **KDF** | Key Derivation Function |
| **HKDF** | HMAC-based Extract-and-Expand KDF |
| **Key separation** | Deriving isolated subkeys per direction and purpose |
| **Session key** | Ephemeral key scoped to one session/connection |
| **Ephemeral key** | Temporary per-handshake/session key |
| **Forward secrecy** | Protecting past session secrets despite future long-term key leaks |
| **MITM** | Man-in-the-middle active interception |
| **Authenticated key exchange** | Key agreement verifying peer identities and handshake transcripts |
| **Hybrid encryption** | Combining public-key/KEM wrapping with symmetric AEAD bulk encryption |
| **DEK** | Data Encryption Key encrypting payloads |
| **KEK** | Key Encryption Key wrapping DEKs |
| **Key wrapping** | Encrypting a cryptographic key under another key |
| **Envelope encryption** | Per-object DEKs protected under managed KEKs |
| **TLS** | Transport Layer Security protocol |
| **HTTPS** | HTTP running over TLS |
| **Handshake** | Protocol phase negotiating suites, authenticating peers, and deriving keys |
| **TLS termination** | Network endpoint decrypting TLS traffic |
| **mTLS** | Mutual TLS authenticating both endpoints |
| **PKI** | Public Key Infrastructure |
| **X.509 certificate** | Standardized identity/public-key certificate format |
| **CA** | Certificate Authority issuing trusted bindings |
| **Trust anchor** | Root authority configured as trusted by clients |
| **Certificate chain** | Signature path linking leaf certs to trust anchors |
| **Hostname validation** | Verifying cert identities match target endpoints |
| **ECDHE** | Ephemeral Elliptic Curve Diffie–Hellman |
| **Encryption in transit** | Protecting bytes moving across network hops |
| **Encryption at rest** | Protecting persisted bytes on storage media |
| **E2EE** | End-to-End Encryption readable solely by communicating endpoints |
| **Password hashing** | Salted, high-cost one-way password verifier generation |
| **Argon2id** | Memory-hard password hashing algorithm |
| **scrypt/PBKDF2** | Policy-tunable password KDF schemes |
| **KMS** | Key Management Service |
| **HSM** | Hardware Security Module |
| **Key rotation** | Controlled lifecycle swap to fresh active keys |
| **Rewrap** | Re-encrypting DEKs under a new KEK without touching bulk ciphertext |
| **Re-encryption** | Decrypting payloads and re-encrypting with a new DEK |
| **Key ID** | Identifier/version selecting the decryption key |
| **Replay attack** | Resending captured valid messages to repeat effects |
| **Idempotency** | Ensuring repeated requests create at most one contracted side effect |
| **Downgrade attack** | Coercing peers onto weaker protocols/algorithms |
| **Crypto agility** | Controlled readiness to upgrade primitives, keys, and formats |
| **Post-quantum cryptography** | Algorithms designed against fault-tolerant quantum attacks |
| **Harvest now, decrypt later** | Archiving current ciphertexts for future cryptanalysis |
| **Key compromise** | Unauthorized access or disclosure of secret keys |
| **Negative test** | Verification proving invalid keys/tags/certs are rejected |
| **Fail closed** | Denying access safely instead of dropping security on errors |

## 40. Summary: Three Complementary Cryptographic Roles

**Symmetric encryption** protects data efficiently via shared secrets. In modern software, **AEAD** schemes like AES-GCM and ChaCha20-Poly1305 deliver confidentiality and tamper detection when keys, nonces, tags, and AAD follow protocol rules. When peers lack a shared secret, solve key distribution cleanly.

**Asymmetric cryptography** deploys public/private key pairs for specialized jobs: public-key encryption protects keys/messages for recipients, digital signatures verify origin tied to signing keys, and **(EC)DH/X25519** enable key agreement. **Never mix these primitives carelessly**, and bind public keys to verified identities to thwart man-in-the-middle interception.

**Key exchange** sits inside a broader **protocol**. From shared secrets, KDFs mint scoped session keys; protocols like TLS combine peer auth, transcript checks, key schedules, AEAD, and sequence guards. Forward secrecy shields historical sessions under proper assumptions, yet never replaces access control or endpoint hardening.

Applying this to the learning platform:

- Enforce HTTPS/TLS with strict **certificate validation** in transit.
- Pair **authentication + authorization** around every grade read or edit.
- Where app/storage encryption applies, rely on **AEAD, KMS, key scoping, and rotation**—never custom ciphers.
- Protect passwords with **dedicated salted password hashing**, never plaintext or reversible encryption for login checks.
- Specify crisp **nonce, key ID, AAD, retry/idempotency, logging, and backup/restore** policies.
- Test wrong keys, altered tags, invalid certs, replays, lost keys, and KMS outages rigorously.

Keep four questions ready whenever introducing cryptography:

1. **What are we protecting, and against whom?**
2. **Which primitive/protocol guarantees that property, under what prerequisites?**
3. **Who holds each key, and how do we verify public keys authentically?**
4. **How does the system behave when bytes tamper, messages replay, or keys leak or vanish?**

**Closing principle:** Symmetric ciphers protect payloads, asymmetric primitives verify identity or wrap secrets, and key exchange supplies fresh session material. **Practical security arises only when all three unite inside a sound protocol backed by disciplined key governance and threat-aligned authorization.**
