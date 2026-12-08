# Symmetric Encryption, Nonces, IVs, and Authenticated Encryption

An application sending data over a network or storing sensitive information on disk must prevent unauthorized parties from reading the content. Yet hiding the content alone is not enough: an attacker can tamper with ciphertext, reorder messages, replay an old request, or alter metadata without the application noticing. A secure cryptographic design must clearly specify which data needs confidentiality, which data needs integrity protection, how keys are generated and managed, and how nonces or IVs are properly used for each algorithm.

**Symmetric encryption** uses the same secret key (or keys derived from the same secret) for both encryption and decryption. It is generally fast, suited for encrypting large volumes of data, and serves as a core building block in secure storage, network protocols, and backup systems. However, a block cipher like AES does not by itself define how to process long messages, generate IVs/nonces, or authenticate data. Those depend on the **mode of operation** and the protocol used.

This lesson focuses on symmetric encryption, distinguishing IVs and nonces, how modes like CBC, CTR, and GCM operate, and why **AEAD (Authenticated Encryption with Associated Data)** is typically the default choice for new applications. Illustrative examples use AES-GCM in Python with a vetted cryptographic library; never build cryptographic algorithms or protocols from scratch out of primitive operations.

## Learning Objectives

After this lesson, you will be able to:

1. Explain symmetric encryption and distinguish algorithms, modes, keys, plaintext, and ciphertext.
2. Describe AES and why a mode of operation is needed to encrypt messages longer than one block.
3. Distinguish IVs and nonces according to the requirements of CBC, CTR, and GCM.
4. Explain the consequences of reusing nonces/IVs improperly.
5. Describe AEAD, AAD, authentication tags, and the workflow of verifying before using plaintext.
6. Compare AES-GCM, ChaCha20-Poly1305, CBC, and CTR at the application selection level.
7. Identify padding oracle, nonce collision, replay, and key management risks.
8. Write authenticated encryption/decryption examples using a standard library while handling authentication errors properly.

## 1. What Is Symmetric Encryption?

### 1.1. Plaintext, Ciphertext, and Key

Encryption transforms readable data into data that cannot be understood without the proper key:

- **Plaintext:** the original data, such as file contents or a message.
- **Ciphertext:** the output after encryption.
- **Key:** the secret used by the algorithm to encrypt/decrypt.
- **Encryption:** the transformation of plaintext into ciphertext.
- **Decryption:** the transformation of ciphertext back into plaintext.

With a symmetric algorithm, this can be expressed generally as:

\[
C = E_K(P), \qquad P = D_K(C)
\]

Where \(P\) is plaintext, \(C\) is ciphertext, \(K\) is the key, \(E\) is the encryption algorithm, and \(D\) is the decryption algorithm.

~~~text
                 Secret key K
                 /          \
                ▼            ▼
Plaintext ──> Encrypt      Decrypt <── Ciphertext
                │            ▲
                └─ Ciphertext┘
~~~

Both parties must possess the same secret key or a way to derive the corresponding key. Securely exchanging that key is a separate problem: if an attacker obtains the key, no matter how strong the cipher is, the data is no longer protected.

### 1.2. Why Use Symmetric Encryption?

Advantages:

- High performance, suited for large data volumes and continuous data streams.
- Computational cost is typically lower than public-key operations for the same bulk data encryption purpose.
- Applicable to disk encryption, databases, files, backups, and network channels.

Challenges:

- Both parties must share the secret key securely.
- Keys must be stored, access-controlled, rotated, and revoked.
- Misusing a mode or nonce/IV can render even a strong algorithm vulnerable.
- Plain encryption generally does not detect whether ciphertext has been tampered with.

### 1.3. An Algorithm Is Not a Mode

Three layers must be distinguished:

| Component | Question Answered | Examples |
| --- | --- | --- |
| **Cipher / algorithm** | What is the core cryptographic transformation? | AES, ChaCha20 |
| **Mode / mode of operation** | How is the cipher used to process long messages and multiple blocks? | CBC, CTR, GCM |
| **Protocol / message format** | How are keys, nonces, tags, versions, and data packaged? | TLS record, application-defined encrypted file format |

AES is a block cipher; it processes fixed-size blocks one at a time. To encrypt a long file, an appropriate mode or encryption construction is needed. Never treat AES as if a single-block encryption call handles arbitrary-length messages on its own.

## 2. AES and Block Ciphers

### 2.1. What Is AES?

**AES (Advanced Encryption Standard)** is a widely used symmetric block cipher. AES has a fixed block size of 128 bits (16 bytes), with standard key sizes:

- AES-128: 128-bit key.
- AES-192: 192-bit key.
- AES-256: 256-bit key.

Key size does not change the block size. AES-256 still processes 128-bit blocks; the number of internal transformation rounds differs from AES-128 and AES-192.

AES is a standardized and extensively analyzed algorithm. In applications, use a maintained cryptographic library with platform-appropriate implementations and high-level APIs. Avoid writing your own AES, implementing modes yourself, or inventing custom padding schemes.

### 2.2. Why Are Modes of Operation Needed?

If a message is longer than 16 bytes, it consists of multiple blocks. How each block is processed affects:

- Whether two identical plaintext blocks produce identical ciphertext blocks.
- Whether a bit error in one block affects other blocks.
- Whether an IV/nonce is required.
- Whether encryption/decryption can be parallelized.
- Whether authentication is provided to detect ciphertext tampering.

An unsuitable mode can leak data structure or allow undetected ciphertext modification.

### 2.3. ECB Is Unsuitable for General Data Encryption

**ECB (Electronic Codebook)** encrypts each block independently under the same key. Two identical plaintext blocks produce two identical ciphertext blocks. Consequently, repeated patterns in data can leak through the ciphertext structure.

~~~text
Plaintext blocks:     [A] [B] [A] [C] [B]
                         │   │   │   │   │
ECB with same key:    [X] [Y] [X] [Z] [Y]

Repeated block patterns remain visible in ciphertext.
~~~

ECB may be useful in a few highly specialized scenarios with specifically structured and analyzed data, yet **never use ECB to encrypt files, images, or general messages**. The following sections focus on modes with IVs/nonces and/or authentication.

## 3. IV and Nonce: Similarities and Differences

### 3.1. IV (Initialization Vector)

An **IV** is an initialization value used alongside a key in an encryption mode. It generally does not need to be secret and can be sent alongside ciphertext, yet it must satisfy the specific requirements of the mode.

An IV prevents the same key and plaintext from always producing the same output, or initializes the mode's chaining state. An IV is not a key and does not replace a secret key.

### 3.2. Nonce (Number Used Once)

A **nonce** is a value used once according to a protocol/algorithm's rules. In modes like CTR and GCM, it is critical never to repeat a nonce under the same key. A nonce generally does not need to be secret; it must satisfy uniqueness or specific conditions dictated by the mode.

The terms IV and nonce are sometimes used interchangeably in documentation or APIs. What matters is that **security requirements depend on the mode**, not merely on the label “IV” or “nonce”.

### 3.3. Key Rules Table

| Mode | Initialization Value | Core Requirement |
| --- | --- | --- |
| **CBC** | IV of exact block length (AES: 16 bytes) | IV must be unpredictable before plaintext/ciphertext creation under CBC's security model; typically generated randomly via CSPRNG and never reused |
| **CTR** | Counter block/nonce and counter | Must never reuse the same counter block stream under the same key; counter blocks must not collide |
| **GCM** | Nonce | Must be unique under the same key; a 96-bit nonce is the common recommended choice |
| **ChaCha20-Poly1305** | 96-bit nonce | Never reuse a nonce under the same key |

IVs/nonces are typically stored or transmitted with the ciphertext. An attacker knowing the IV/nonce does not learn the key. However, if this value is repeated or generated improperly, security can degrade severely.

### 3.4. Using a Cryptographically Secure Random Number Generator

When a mode requires a random IV or an application chooses a random nonce, it must use a **cryptographically secure random number generator (CSPRNG)** provided by the OS/cryptographic library.

Do not use:

- Simple pseudo-random generators intended for simulations.
- Timestamps as nonces.
- PIDs or predictable sequence numbers without a design guaranteeing uniqueness.
- Fixed bytes or constant strings for every message.

In Python, `secrets.token_bytes()` or `os.urandom()` are options backed by appropriate system randomness sources. For nonces requiring strict per-key uniqueness, a persistently managed counter may be preferable to randomness; however, it must guard against reuse after restarts, rollbacks, concurrent writers, and backup restores.

## 4. CBC: Random IVs and Integrity Must Be Added Separately

### 4.1. How CBC Works at a High Level

**CBC (Cipher Block Chaining)** combines each plaintext block with the previous ciphertext block before encrypting. The first block uses the IV:

\[
C_0 = IV
\]

\[
C_i = E_K(P_i \oplus C_{i-1})
\]

Decryption:

\[
P_i = D_K(C_i)\oplus C_{i-1}
\]

Where \(\oplus\) denotes XOR, \(P_i\) is the \(i\)-th plaintext block, and \(C_i\) is the corresponding ciphertext block.

~~~text
                 IV
                  │
P1 ────────────── XOR ──> AES Encrypt ──> C1
                                      │
P2 ─────────────────────── XOR <──────┘
                            │
                         AES Encrypt ──> C2
                                      │
P3 ─────────────────────── XOR <──────┘
                            │
                         AES Encrypt ──> C3
~~~

CBC requires data to be divided into 16-byte blocks for AES. If the plaintext length is not divisible by the block size, systems typically use padding such as PKCS#7. Padding is a formatting convention; it does not provide authentication on its own.

### 4.2. Why Must CBC IVs Be Unpredictable?

With CBC, the IV must be unpredictable before the plaintext is chosen under the corresponding attack model. In practice, a fresh random IV is typically generated via CSPRNG for every encryption under the same key. The IV need not be secret, yet must be transmitted/stored with the ciphertext for decryption.

If a fixed IV is used, two messages sharing the same first block under the same key will have identical first ciphertext blocks, leaking whether they share a common prefix. If the IV can be predicted in advance under certain attack models, CBC's intended confidentiality guarantees can be broken.

### 4.3. CBC Does Not Authenticate Ciphertext

CBC provides confidentiality according to the mode, yet does not verify whether ciphertext has been altered. An attacker can flip bits in ciphertext and modify decrypted data in structured ways.

Combining CBC with padding also introduces **padding oracle** risks if the application leaks differences between padding errors and authentication errors or processes plaintext before verifying authenticity. Such an oracle can allow an attacker to recover plaintext.

If maintaining legacy CBC systems:

- Use a random IV of the exact block size.
- Use a strong MAC to authenticate ciphertext and metadata.
- Prefer **Encrypt-then-MAC** with separate encryption and MAC keys.
- Verify the MAC before decrypting and checking padding.
- Never expose distinct padding error details to the sender.
- Never design a custom protocol when vetted libraries/protocols exist.

For new applications, AEAD should generally be chosen to perform encryption and authentication in a unified interface.

## 5. CTR: Turning a Block Cipher Into a Stream Cipher

### 5.1. How It Works

**CTR (Counter mode)** encrypts counter values to generate a keystream, then XORs the keystream with plaintext:

\[
S_i = E_K(\text{Nonce}\,\|\,\text{Counter}_i)
\]

\[
C_i = P_i \oplus S_i
\]

Decryption likewise XORs ciphertext with the same keystream:

\[
P_i = C_i \oplus S_i
\]

~~~text
Nonce || Counter 0 ──> AES Encrypt ──> Keystream 0 ──┐
                                                     XOR <── P0
                                                      │
                                                      ▼
                                                     C0

Nonce || Counter 1 ──> AES Encrypt ──> Keystream 1 ──┐
                                                     XOR <── P1
                                                      │
                                                      ▼
                                                     C1
~~~

CTR can process blocks in parallel because each counter block is generated independently. It does not require padding the way CBC does, as the final partial block can simply use part of the keystream.

### 5.2. CTR Nonce/Counter Rules

Critically, **never generate the same AES input block twice under the same key**. If a nonce and counter repeat, the keystream repeats.

Suppose two messages use the same keystream \(S\):

\[
C_1=P_1\oplus S,\qquad C_2=P_2\oplus S
\]

XORing the two ciphertexts:

\[
C_1\oplus C_2=P_1\oplus P_2
\]

The keystream cancels out, exposing the relationship between the two plaintexts. If one plaintext is guessed or partially known, information about the other plaintext can be deduced.

CTR also **does not authenticate** ciphertext. An attacker can flip a ciphertext bit to flip the corresponding plaintext bit upon decryption. Therefore, CTR must be properly paired with a MAC if not using an AEAD mode.

## 6. GCM: Authenticated Encryption

### 6.1. What Is GCM?

**GCM (Galois/Counter Mode)** combines counter-mode encryption with an authentication mechanism based on finite-field arithmetic. When used with AES, it is called AES-GCM.

GCM provides two properties:

- **Confidentiality:** someone without the key cannot read plaintext.
- **Authentication/integrity:** the recipient detects if ciphertext or associated data was modified without the key.

GCM belongs to the **AEAD** family. It takes plaintext, key, nonce, and optionally AAD; the output consists of ciphertext and an authentication tag.

### 6.2. GCM Nonces

For AES-GCM, a 96-bit (12-byte) nonce is the standard and recommended choice in most cases. The critical rule:

> **Never reuse the same nonce under the same AES-GCM key.**

If the same key and nonce are reused, counter-mode encryption can produce a repeating keystream while authentication relationships are also compromised. Consequences can be severe: exposing relationships between plaintexts and weakening resistance against tag forgery.

The nonce does not need to be secret. A nonce can be stored directly alongside the ciphertext. What must be guaranteed is uniqueness under each key.

### 6.3. Random Nonce or Counter?

Two common strategies exist:

- **96-bit random nonce:** simple to implement for moderate message volumes using a CSPRNG. Because values are random, collision probability remains non-zero and grows with the number of encryptions under the same key (birthday bound).
- **Counter-based nonce:** can guarantee zero collisions if the counter is managed properly. Requires durable state storage and handling multiple processes/machines, restarts, backup restores, and key rotation.

With independent 96-bit random nonces, the probability of at least one collision after \(q\) uses is approximately:

\[
P_{\text{collision}}\approx \frac{q(q-1)}{2^{97}}
\]

This is the birthday bound approximation when probability is small. Do not interpret it as a license for unlimited random nonce usage. High-traffic systems must adhere to standard/library usage limits, key policies, and well-engineered nonce generation schemes.

### 6.4. Authentication Tag

An **authentication tag** is an authentication value computed from the key, nonce, ciphertext, and AAD. The recipient computes/verifies the tag using the matching key. If the tag is invalid, data was altered, nonce/AAD mismatches, or the key is wrong, decryption must fail.

A tag is not an ordinary checksum. CRC can detect accidental transmission errors yet cannot withstand an active adversary; an authentication tag is constructed to resist forgery when using the right algorithm and key.

The standard AES-GCM tag length is 128 bits (16 bytes). Some protocols permit shorter tags, yet truncating tags reduces the security margin and must follow specific standards/policies. New applications should generally use the full tag provided by the library.

## 7. AEAD and AAD

### 7.1. What Does AEAD Solve?

**AEAD (Authenticated Encryption with Associated Data)** is an encryption interface that both protects plaintext confidentiality and authenticates ciphertext plus auxiliary data.

A conceptual AEAD operation:

\[
(C, Tag)=Encrypt(K, Nonce, P, AAD)
\]

\[
P=Decrypt(K, Nonce, C, AAD, Tag)
\]

If authentication fails, the decryption function returns an error instead of valid plaintext.

~~~text
                     Key K + Nonce
                           │
Plaintext ───────────────> AEAD Encrypt ─────> Ciphertext
                              ▲                    │
                              │                    ├──> Authentication Tag
AAD (metadata) ───────────────┘                    │
                                                   ▼
Recipient: AEAD Decrypt(K, Nonce, Ciphertext, AAD, Tag)
                         │
                  ┌──────┴──────┐
                  │             │
             Valid tag     Invalid tag
                  │             │
                  ▼             ▼
            Plaintext       Report auth error
            accepted        Do not use data
~~~

AEAD generally reduces design mistakes compared to manually combining an encryption mode with a MAC, provided nonces, keys, AAD, and APIs are used properly.

### 7.2. What Is AAD?

**AAD (Associated Authenticated Data)** is data that is not encrypted yet is included in authentication. An observer can read AAD, yet cannot alter AAD without causing tag verification to fail.

Examples of AAD may include:

- File format version.
- Record ID or object ID.
- Message type.
- Sender/destination ID or protocol context.
- Headers requiring integrity protection yet needing to remain visible for routing.

AAD is not secret. Never put passwords, keys, or content that must remain hidden into AAD if confidentiality is required for that information.

### 7.3. Why Authenticate Metadata Too?

Suppose an application stores record ciphertext alongside a user ID in the header. If only the content is encrypted without authenticating the ID, an attacker could swap ciphertexts between two records. The application could decrypt valid content yet bind it to the wrong user or wrong object.

Including the record ID in AAD makes the tag depend on that ID. If the ciphertext is moved to a different record, decryption with the new AAD fails.

AAD must be reconstructed identically on the decryption side. Even a single byte difference, encoding mismatch, or field order change causes authentication failure. Therefore, use a standardized, versioned header format with unambiguous serialization rules.

### 7.4. Verify Before Using Plaintext

With AEAD, plaintext must only be accepted after the tag is valid. Never:

- Write unauthenticated partial plaintext to a destination file.
- Parse or execute data before verifying the tag.
- Return unauthenticated content to another application.
- Ignore tag errors to “salvage” data.

Some streaming APIs may output partial plaintext before verifying the final tag. Applications must buffer such data temporarily and refrain from using it until finalization/verification succeeds.

## 8. AES-GCM and ChaCha20-Poly1305

Two common AEAD choices in modern software:

| Feature | AES-GCM | ChaCha20-Poly1305 |
| --- | --- | --- |
| Encryption component | AES in counter mode | ChaCha20 stream cipher |
| Authentication | GHASH in GCM | Poly1305 |
| Typical nonce | 96 bits | 96 bits |
| Nonce requirement | Unique under the same key | Unique under the same key |
| Performance | Very fast on CPUs with AES acceleration; platform-dependent | Often fast on devices lacking dedicated AES acceleration |
| Usage | TLS, storage, and many protocols | TLS, mobile apps, and many modern libraries |

Both are strong choices when using proper libraries, nonces, and key management practices. Avoid choosing based solely on a single benchmark; performance depends on CPU, library, message size, and API usage.

### 8.1. Choosing a Mode by Need

| Need | Selection Guidance |
| --- | --- |
| Encrypting new application data | AEAD such as AES-GCM or ChaCha20-Poly1305 |
| CPU with AES acceleration and strong library support | AES-GCM is often a suitable choice |
| Devices without AES acceleration or ChaCha-suited environments | ChaCha20-Poly1305 may be suitable |
| Compatibility with legacy systems only supporting CBC | Maintain CBC with Encrypt-then-MAC, proper IVs, and verification prior to decryption |
| CTR/CBC encryption currently lacking authentication | Add a vetted MAC protocol or migrate to AEAD |
| Sector/file disk encryption | Use specialized modes per storage design; do not arbitrarily substitute message encryption APIs |

Specialized storage modes such as XTS-AES are designed for random-access sector/block encryption. XTS provides confidentiality for stored data yet **does not provide integrity authentication**. If tamper detection is required, the system must have a separate integrity mechanism.

## 9. Python Example: AES-GCM with AAD

The following example uses the Python `cryptography` package. The key is generated via the library API; the 12-byte nonce is generated from the OS CSPRNG. AAD is a record ID that needs authentication while remaining visible.

Install the library in a learning environment:

~~~sh
python -m pip install cryptography
~~~

Save as `aes_gcm_example.py`:

~~~python
import os
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


# In real applications, keys must be stored/managed securely—
# never generate a new key on every run if old data must be decrypted.
key = AESGCM.generate_key(bit_length=256)
aesgcm = AESGCM(key)

# Every encryption under the same key must use a never-before-used nonce.
nonce = os.urandom(12)

plaintext = b"Thong tin don hang: order-2048, total=1250000"
aad = b"record-id=order-2048;format-version=1"

# encrypt returns ciphertext concatenated with the authentication tag.
ciphertext_and_tag = aesgcm.encrypt(nonce, plaintext, aad)

# Store/transmit the key separately via a key management channel.
# Nonce and ciphertext/tag can be stored alongside the record.
stored_record = {
    "nonce": nonce,
    "ciphertext_and_tag": ciphertext_and_tag,
    "aad": aad,
}

try:
    recovered = aesgcm.decrypt(
        stored_record["nonce"],
        stored_record["ciphertext_and_tag"],
        stored_record["aad"],
    )
    print("Decrypted:", recovered.decode("utf-8"))
except InvalidTag:
    print("Authentication failed; do not use plaintext.")
~~~

Expected output:

~~~text
Decrypted: Thong tin don hang: order-2048, total=1250000
~~~

Explanation:

1. `AESGCM.generate_key` generates a valid AES key of the selected length.
2. `os.urandom(12)` creates a 96-bit nonce; this example illustrates a single encryption. When encrypting multiple messages under the same key, you must guarantee nonce uniqueness and obey GCM limits.
3. AAD is not encrypted, yet is authenticated alongside the ciphertext.
4. `cryptography` appends the tag to the ciphertext output; the `decrypt` API knows how to split and verify it.
5. If ciphertext, tag, nonce, key, or AAD is incorrect, the library raises `InvalidTag`. The application must reject the message.

In real production systems, do not generate a new key and discard the old key as in this short example. Keys must come from KMS/HSM or controlled secret stores; nonces and ciphertexts must be stored in a versioned format. AAD must be reconstructed from defined metadata rather than an arbitrary value at decryption time.

### 9.1. Testing Ciphertext Tampering

You can flip one byte of the ciphertext/tag to observe the authentication error. The snippet below is for test data only:

~~~python
tampered = bytearray(ciphertext_and_tag)
tampered[0] ^= 0x01

try:
    aesgcm.decrypt(nonce, bytes(tampered), aad)
    raise RuntimeError("Unexpected: modified data was accepted")
except InvalidTag:
    print("Tampering detected")
~~~

When even one bit is flipped, authentication fails with overwhelming probability. Never inspect whether “part of the plaintext looks readable” and continue using it; invalid data must be discarded completely.

## 10. Nonce Reuse: A Mistake That Breaks Security

### 10.1. Why Must Nonces Be Unique?

For CTR and counter-based modes like GCM, the nonce participates in generating inputs for the keystream generator. If two messages under the same key reuse the same nonce and starting counter, they can reuse the same keystream.

\[
C_1=P_1\oplus S,\qquad C_2=P_2\oplus S
\]

\[
C_1\oplus C_2=P_1\oplus P_2
\]

Once one plaintext is known or guessed, an attacker can deduce the corresponding portion of the other plaintext. With GCM, nonce reuse also weakens the authentication structure and can enable tag forgery under certain attack conditions.

### 10.2. Common Implementation Mistakes

- Using a fixed nonce for all messages assuming nonces need not be secret.
- Using millisecond timestamps; multiple messages can be created within the same millisecond, or clocks can step backward.
- Using a counter that resets to 0 after application restarts while keeping the same key.
- Sharing a key/nonce namespace across multiple machines without partitioning identifiers.
- Restoring an old backup that rolls a nonce counter back to previously used values.
- Cloning VMs or containers with identical counter state and the same key.
- Using the same key across multiple protocols without separating nonce domains.

### 10.3. Counter-Based Nonce Management Strategy

A design can split a 96-bit nonce into a writer identifier field and a counter:

~~~text
96-bit nonce (example application-defined layout)
┌────────────────────────────┬────────────────────────────┐
│ Writer / epoch identifier  │ Monotonic counter          │
│ 32 bits                    │ 64 bits                    │
└────────────────────────────┴────────────────────────────┘
~~~

This is merely a design example, not a universal nonce structure. Making it work requires ensuring:

- Writer ID/epoch does not collide within the scope of the same key.
- The counter increases monotonically and never wraps around.
- Counter state is persisted durably before issuing a nonce.
- Multiple processes never allocate the same value.
- After restore/clone, an instance receives a new epoch or new key.
- When nearing counter space exhaustion, rotate keys or switch to a new nonce domain.

If uniqueness cannot be proven, do not invent a nonce scheme. Use APIs/protocols with clear guidance or let vetted libraries/key managers handle it.

## 11. Encryption Does Not Automatically Prevent Replay

AEAD detects modified data, yet a valid ciphertext can be replayed verbatim. If the server receives the exact same authenticated money transfer request again, the tag remains valid because the message was not altered.

A **replay attack** occurs when an attacker records a valid message and replays it to make the system repeat an action or reuse old state.

Mitigations depend on the protocol:

- Use per-session incrementing sequence numbers and reject already-processed numbers.
- Use unique business request IDs/nonces and store used state.
- Use timestamps with a validity window and properly managed clocks, though timestamps alone are insufficient without duplicate checks.
- Bind messages to a specific session, channel, or epoch via AAD.
- Design idempotent operations or transactions so retries do not produce duplicate side effects.

AEAD nonces protect cryptographic security for each encryption; they do not automatically replace sequence numbers or application anti-replay policies.

## 12. Key Management: An Indispensable Part of Encryption

### 12.1. Strong Keys Stored Improperly Still Fail

The key is the core secret. Common mistakes:

- Hardcoding keys in source code or repositories.
- Using the same key across dev, test, and production environments.
- Sending keys in logs, URLs, or error messages.
- Storing keys alongside ciphertext without separate protection.
- Using user passwords directly as AES keys.
- Lacking rotation, backup, revocation, and recovery procedures.

Use KMS/HSM, a secret manager, or a properly controlled keystore. Key read access must be minimal; access must be audited, and an incident plan must exist in case a key leaks.

### 12.2. Passwords Are Not AES Keys

User passwords typically have low entropy and are far easier to guess than random 128/256-bit keys. Never feed raw password strings directly into AES keys.

If password-based encryption is needed, use a **password-based key derivation function (KDF)** such as Argon2id, scrypt, or PBKDF2 with a random salt and appropriate cost parameters. The salt need not be secret; it ensures each derivation yields distinct outputs and hinders precomputed lookup tables. A KDF does not turn a weak password into a strong secret, yet it makes guessing substantially more expensive.

For example, a storage format can contain salt, KDF parameters, nonce, ciphertext, and tag; never the original password. Parameters should be versioned so they can be upgraded later.

### 12.3. Key Rotation and Separation

During rotation, the system needs to know which key version encrypted a given ciphertext. A message format can store a key ID or key version in the header; this field should be included in AAD to prevent swapping.

Keys should be separated by purpose: data encryption keys, separate authentication keys (when using Encrypt-then-MAC), key-derivation keys, and keys for other protocols. Use a KDF with context/domain separation to derive subkeys from a root key when appropriate.

### 12.4. Encryption at Rest and in Transit

- **At rest:** encrypting files, volumes, database fields, or backups. Requires managing nonces/IVs per data unit and authenticating metadata.
- **In transit:** protocols like TLS use a handshake to establish traffic keys, then encrypt each record with AEAD using session nonces/sequences per protocol rules.
- **In use:** data decrypted by an application in RAM can still be read by privileged processes or malware. Storage encryption does not automatically protect plaintext in memory after decryption.

TLS does not simply use a single AES key for all connections. It negotiates session keys, separates send/receive directions, and uses sequences/nonces according to the cipher suite and protocol version. Applications should use maintained TLS libraries rather than implementing the record protocol themselves.

## 13. Design Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using ECB for files/images | Leaks repeated block patterns | Use appropriate AEAD |
| Using CBC without authentication | Ciphertext can be altered undetected | Use AEAD or standard Encrypt-then-MAC |
| Fixed/predictable CBC IV | Leaks relationships between initial blocks | Generate fresh, unpredictable IVs via CSPRNG |
| Reusing CTR/GCM nonces | Repeating keystream, breaks confidentiality/authentication | Guarantee unique nonces under each key |
| Ignoring tag errors | Accepts untrusted data | Reject the entire message when authentication fails |
| Leaving protected metadata out of AAD | Can be swapped or altered undetected | Include appropriate headers in AAD |
| Using timestamps as nonces | Can collide, step backward, or be predicted | CSPRNG or durably managed counter |
| Using passwords as AES keys | Weak keys, easy to crack | Dedicated KDF with salt and suitable parameters |
| No replay protection | Valid messages can be replayed | Sequence, request ID, session binding, and processed state |
| Storing keys next to ciphertext | Anyone grabbing the file gets the key too | KMS/HSM/secret store and access control |
| Streaming decryption before tag verification | Application may act on forged data | Buffer temporarily until verification completes |

## 14. Designing an Encrypted Data Format

When building an encrypted file or message format, explicitly define all fields and rules:

1. **Format version:** to evolve algorithms or parameters while staying compatible with legacy data.
2. **Key ID/version:** to select the right key when decrypting; never store secret keys in the header.
3. **Algorithm and mode:** fixed by policy or restricted to an allowlist; avoid letting senders pick arbitrary weak algorithms.
4. **Nonce:** stored with ciphertext; clearly define generation and uniqueness scope under the key.
5. **AAD:** specify which fields are authenticated yet unencrypted, serialization format, and byte ordering.
6. **Ciphertext and tag:** length formatting, tag length, and handling truncated messages.
7. **Replay protection:** if the message triggers side effects, define sequence/request IDs and duplicate-rejection policy.
8. **Key management:** provisioning source, rotation, revocation, backup, and recovery.
9. **Error handling:** do not leak sensitive internal details and never use plaintext if the tag fails.
10. **Testing:** test standard vectors, empty data, large data, wrong nonce/AAD, tampered ciphertext, truncated tags, and old key versions.

Conceptual layout example:

~~~text
EncryptedRecord
┌─────────────────────────────────────────┐
│ version                                 │
│ algorithm_id                            │
│ key_id                                  │
│ nonce                                   │
│ authenticated_header (AAD)              │
│ ciphertext                              │
│ authentication_tag                      │
└─────────────────────────────────────────┘
~~~

The header needs unambiguous encoding. If two sides serialize the same metadata differently, AAD will differ and authentication will fail. Including version and key ID in AAD detects undetected header tampering.

## 15. Self-Check Exercises

### Exercise 1: Distinguish Cipher and Mode

Is AES an algorithm or a mode? Is GCM a block cipher or a mode?

**Hint:** AES is a block cipher; GCM is a mode of operation combining encryption and authentication, commonly paired with AES.

### Exercise 2: Must a Nonce Be Secret?

An application stores the nonce right next to the ciphertext. Does that leak the key?

**Hint:** No. Nonces generally do not need to be secret. What matters is meeting the mode's rules, especially uniqueness under the same key for GCM/CTR.

### Exercise 3: Calculate Block Size

AES has a 128-bit block size. How many bytes does each block hold?

**Hint:**

\[
128/8=16\ \text{bytes}
\]

Block size does not change whether using AES-128 or AES-256.

### Exercise 4: Why Must GCM Nonces Not Repeat?

Two AES-GCM messages under the same key reuse the same nonce. What are the main risks?

**Hint:** The counter keystream can repeat, exposing the XOR of the two plaintexts; GCM's authentication mechanism is also weakened and can open the door to tag forgery.

### Exercise 5: Is AAD Confidential?

A message has AAD `record-id=42`. An observer sees this value. Does this violate confidentiality?

**Hint:** No. AAD is exposed yet authenticated. If the record ID is modified, the tag becomes invalid when decrypting with the new AAD.

### Exercise 6: Does AEAD Prevent Replay?

An attacker replays a valid AES-GCM message verbatim. Will the tag fail?

**Hint:** Not necessarily. The message remains cryptographically valid. The application needs sequence numbers, request IDs, session/epoch binding, or processed state to prevent replay.

### Exercise 7: Is CBC Sufficiently Secure Alone?

A system uses AES-CBC with a random IV but no MAC. Can ciphertext tampering be detected?

**Hint:** No. CBC does not provide authentication on its own. AEAD or properly designed Encrypt-then-MAC is needed.

### Exercise 8: Key Management Across Restarts

An application uses a counter as a GCM nonce. After a restart, the counter resets to 0 while the key stays the same. What bug can occur?

**Hint:** Nonces can be reused under the same key, violating GCM's requirement. Persist counters durably, allocate a new epoch/namespace, or rotate keys per a uniqueness-preserving procedure.

## 16. Core Terminology

| Term | Meaning |
| --- | --- |
| **Symmetric encryption** | Encryption using the same secret key or derived corresponding keys for encryption/decryption |
| **Plaintext / ciphertext** | Original readable data / encrypted data |
| **Block cipher** | Algorithm encrypting data in fixed-size blocks |
| **AES** | Block cipher with 128-bit blocks and 128/192/256-bit keys |
| **Mode of operation** | How a cipher is applied to process long messages |
| **IV** | Initialization value used according to mode requirements |
| **Nonce** | Value used once per algorithm/protocol rules |
| **CSPRNG** | Random number generator suitable for cryptographic use |
| **CBC** | Chaining mode requiring unpredictable IVs and padding when data is not block-aligned |
| **CTR** | Mode generating keystream from nonce/counter; counter blocks must never repeat under the same key |
| **GCM** | Authenticated encryption mode based on counter mode and GHASH |
| **AEAD** | Authenticated encryption with associated data |
| **AAD** | Unencrypted yet authenticated data |
| **Authentication tag** | Authentication value used to detect tampering/forgery |
| **Padding oracle** | Information leak channel via padding error responses |
| **Replay attack** | Resending a previously recorded valid message |
| **Key rotation** | Replacing keys systematically with version management |
| **KDF** | Function deriving keys from an input secret such as a password or root key |
| **KMS / HSM** | Service/hardware managing and protecting keys |

When choosing an encryption solution, verify four things: **is the algorithm standardized and the library maintained, is the mode authenticated, do nonces/IVs obey the mode's rules, and how are keys managed**. Strong AES cannot rescue a repeated nonce; proper nonces cannot rescue a leaked key; and AEAD does not prevent replay on its own. Using a tested library, verifying before using plaintext, and designing explicit key/nonce lifecycles form the foundation for protecting data in computer systems.
