# Cryptographic Hash Functions, MAC, HMAC, and Scope of Guarantees

## 1. Why Do Systems Need Hash Functions and Authentication Codes?

When downloading a file, receiving a message over a network, or storing a record, a system must know whether the data has been altered. In an adversarial environment, simply comparing sizes or using ordinary checksums is insufficient: an attacker can alter the data and recompute the checksum.

Cryptography provides tools to check data:

- **Cryptographic hash function:** maps arbitrary-length data to a fixed-length hash value. Hash functions help detect changes and serve as building blocks for many cryptographic protocols.
- **Message Authentication Code (MAC):** generates an authentication tag based on a message and a shared secret key. A recipient with the matching key can verify integrity and origin under the key model.
- **HMAC (Hash-based Message Authentication Code):** a standardized MAC construction built from a cryptographic hash function such as SHA-256.

These three concepts are related yet not interchangeable. A plain hash does not prove who created the data; a MAC requires a secret key; and HMAC is a specific MAC construction using a hash function.

In **Computer Science System Foundations**, these primitives connect data representation, network protocols, key management, secure storage, and transport channel design. Understanding their exact scope of guarantees prevents mistakes such as using hashes instead of MACs, using HMAC as encryption, or overlooking replay attacks.

## 2. What Is a Cryptographic Hash Function?

A cryptographic hash function accepts input of arbitrary length and produces a fixed-length digest (hash value).

\[
h = H(m)
\]

Where:

- \(m\) is the input message or data.
- \(H\) is the hash algorithm.
- \(h\) is the digest.

For example, SHA-256 always outputs a 256-bit (32-byte) digest, regardless of whether the input is a single character or a multi-gigabyte file.

~~~text
Message:  "hello"
        |
        v
     SHA-256
        |
        v
Digest: 2cf24dba... (256 bits)
~~~

Cryptographic hash functions are designed to be efficient to compute forward while making certain inverse problems hard. With a suitable algorithm, a tiny change in input typically alters the digest dramatically; this property is commonly called the avalanche effect.

A hash function is deterministic: the same input and algorithm always yield the same digest. This allows two parties to compute and compare data fingerprints.

## 3. Three Core Security Properties of Hash Functions

A cryptographic hash function is generally evaluated across three properties.

### 3.1. Preimage Resistance

Given a digest \(h\), finding any message \(m\) such that:

\[
H(m)=h
\]

must be computationally hard.

This prevents an adversary from easily inverting a digest back to its input data. However, if the input belongs to a small, predictable set, an adversary can still try every candidate and hash them to compare. Therefore, hashing does not hide content the way encryption does.

### 3.2. Second-Preimage Resistance

Given a message \(m_1\), finding a different message \(m_2\) such that:

\[
m_2 \ne m_1,\quad H(m_2)=H(m_1)
\]

must be hard.

This property matters when a digest serves as the fingerprint of a specific object. An adversary cannot easily replace the original object with another object that produces the same digest.

### 3.3. Collision Resistance

Finding any two distinct messages \(m_1, m_2\) satisfying:

\[
m_1 \ne m_2,\quad H(m_1)=H(m_2)
\]

must be hard.

Unlike second-preimage resistance, the adversary freely chooses both messages. For an \(n\)-bit digest, generic collision search costs roughly \(2^{n/2}\) trials due to the birthday bound; generic preimage search costs roughly \(2^n\).

For SHA-256, these theoretical reference bounds are roughly \(2^{128}\) and \(2^{256}\) operations, respectively. These are high-level models, not guarantees that every implementation or protocol achieves those exact bounds.

## 4. How Do Hash, Checksum, Encryption, and MAC Differ?

These tools serve different goals:

| Mechanism | Needs Secret Key? | Can Recover Original Data? | Primary Guarantee |
|---|---:|---:|---|
| Checksum (e.g., CRC) | No | No | Detects accidental transmission/storage errors |
| Cryptographic hash | No | No | Fingerprint; aids tamper detection when digest is trusted |
| Encryption | Keyed | Yes, with proper decryption | Confidentiality |
| MAC/HMAC | Shared key | No | Integrity and key-based authentication |
| Digital signature | Private key to sign, public key to verify | No | Integrity, authentication of private key holder, and public verifiability |

CRC is useful for detecting hardware or random transmission errors, yet an adversary can alter data and recompute the CRC. Cryptographic hashes resist deliberate collisions far better, yet if a hash travels alongside data over an untrusted channel, an adversary can replace both.

Encryption does not automatically guarantee integrity. When both confidentiality and authentication are required, systems typically use Authenticated Encryption with Associated Data (AEAD), such as AES-GCM or ChaCha20-Poly1305.

MAC/HMAC does not encrypt content. An observer can still read the message unless a separate encryption layer is present.

## 5. Hashes Do Not Authenticate Data Origin on Their Own

Suppose a server provides a file and its SHA-256 digest. A downloader recomputes the digest and compares:

- If both digests match, the received file matches the provided digest.
- If they differ, the file may be corrupted or modified.

However, if an adversary can replace both the file and the digest on the same channel, the check will not detect the attack. The recipient must obtain the digest from an authenticated source, such as a digital signature, a trusted channel, or MAC-protected metadata.

Thus, the accurate statement is: **hashes verify consistency against a trusted digest**. A standalone hash proves neither authorship nor which server sent the data, nor does it create confidentiality.

For example, in a software release, a developer can sign a manifest containing digests of individual packages. Users verify the manifest's signature with a trusted public key before using the digests inside the manifest to verify downloaded files.

## 6. Common Hash Algorithms

Several modern algorithm families:

| Algorithm | Output | Notes |
|---|---:|---|
| SHA-256 | 256 bits | SHA-2 family, widely used |
| SHA-384 | 384 bits | SHA-2 variant |
| SHA-512 | 512 bits | SHA-2 variant |
| SHA3-256 | 256 bits | SHA-3 family, sponge construction |
| BLAKE2 | Configurable | High-performance hash family, supports keyed mode |

MD5 and SHA-1 have published collision weaknesses; do not use them for new purposes requiring cryptographic collision resistance. When selecting an algorithm, follow protocol standards and policies instead of arbitrarily changing algorithm names or digest sizes.

Do not assume faster speed is always better. General-purpose hashes like SHA-256 are designed for efficient bulk data processing. Password hashing must deliberately be slow and memory-intensive to resist brute-force guessing; that is a separate problem.

## 7. What Is a MAC?

A MAC is an authentication value computed from a message and a shared secret key:

\[
t = \operatorname{MAC}_K(m)
\]

Where:

- \(K\) is the secret key.
- \(m\) is the message.
- \(t\) is the tag.

The sender transmits the message along with the tag. The recipient, holding the same key, recomputes the tag and compares it against the received tag. If verification succeeds, the recipient has cryptographic evidence that the message matches a tag created by a party knowing the key, assuming the algorithm and key are secure.

~~~mermaid
sequenceDiagram
    participant A as Sender
    participant B as Recipient
    A->>A: Compute tag = MAC(K, message)
    A->>B: Send message and tag
    B->>B: Recompute tag with K
    B->>B: Compare tags securely
    B-->>A: Accept if tag is valid
~~~

MACs are used in network protocols, internal APIs, service-to-service message authentication, record verification, and many storage systems.

## 8. What Does a MAC Guarantee and Not Guarantee?

A secure MAC can provide:

- **Integrity:** modifying the message without the key invalidates the tag, barring negligible forgery probability.
- **Key-based data origin authentication:** a valid message was produced by an entity knowing the shared key, under the system's trust model.
- **Tamper detection:** the recipient rejects the message if the tag mismatches.

A MAC does not automatically provide:

- **Confidentiality:** content remains readable without encryption.
- **Replay protection:** an old valid message can be resent verbatim.
- **Non-repudiation:** any party holding the same key can produce a valid tag, so it cannot uniquely prove which party created the message.
- **Identity management:** a MAC only proves the creator knows the key; the system must manage key provisioning and bind keys to identities.
- **Business correctness:** a valid tag does not mean a transfer request, permission update, or application operation is valid.

If multiple services share a single MAC key, any service in that group can forge messages accepted by the others. To distinguish senders, use per-peer keys or a more suitable authentication mechanism.

## 9. HMAC: Hash-Based MAC

HMAC is a MAC construction built from a cryptographic hash function. It uses a secret key and two structured hashing passes rather than simply concatenating the key to the message and hashing once.

General formula:

\[
\operatorname{HMAC}_K(m)
=
H\left((K' \oplus opad)\ \|\ 
H((K' \oplus ipad)\ \|\ m)\right)
\]

Where:

- \(H\) is the chosen hash function.
- \(K'\) is the key normalized to the hash function's block size.
- \(ipad\) is byte `0x36` repeated to the block length.
- \(opad\) is byte `0x5c` repeated to the block length.
- \(\oplus\) is XOR.
- \(\|\) is byte concatenation.

The key normalization steps are typically:

1. If the key is longer than block size \(B\), hash the key first.
2. If the key is shorter than \(B\), pad with zero bytes up to \(B\).
3. XOR the normalized key with `ipad` and `opad` to form two internal subkeys.
4. Hash the inner padded key with the message, then hash the outer padded key with that inner digest.

HMAC is designed to operate safely with hash functions of appropriate block structure. Never alter the formula or omit either hashing layer.

## 10. Why Not Use H(key || message)?

A seemingly simple approach is:

\[
H(K \| m)
\]

This key-prepended hash is not a secure general-purpose MAC. For Merkle–Damgård hashes such as MD5, SHA-1, and SHA-256, this construction can be vulnerable to length extension attacks in certain designs: given the digest of `K || m`, an adversary can compute the digest of an extended string without knowing `K`.

HMAC uses an inner/outer structure where the key is mixed in two separate passes. This standard construction prevents the direct length extension flaw of key-then-message hashing.

That does not mean HMAC is immune to every bug. Systems can still be compromised if:

- Keys are weak, leaked, or reused out of scope.
- Important message fields are omitted from the tag.
- Canonicalization or encoding bugs exist.
- Tags are truncated too aggressively.
- Tag comparison leaks timing information.
- The protocol lacks freshness and replay checks.

Use standard cryptographic libraries instead of building a MAC yourself.

## 11. HMAC-SHA-256 in Python

The following example creates and verifies an HMAC using standard library modules `hmac`, `hashlib`, and `secrets`.

~~~python
import hashlib
import hmac
import secrets

# In real applications, the key is generated once and stored in a secret store.
key = secrets.token_bytes(32)

message = b"POST\n/v1/payments\namount=250000"

# Sender creates the tag.
tag = hmac.new(key, message, hashlib.sha256).digest()

# Recipient recomputes and compares against the received tag.
received_tag = tag  # Illustrative: in practice retrieved from request.
expected_tag = hmac.new(key, message, hashlib.sha256).digest()

if hmac.compare_digest(expected_tag, received_tag):
    print("Valid message")
else:
    print("Reject message")
~~~

Key points:

- `secrets.token_bytes(32)` generates 32 random bytes suitable as a key for this HMAC-SHA-256 example.
- `digest()` returns the tag as bytes; `hexdigest()` returns a hex string for display or transmission in text formats.
- `hmac.compare_digest()` is designed to compare tags in a manner that reduces timing leaks compared to ordinary string comparison.
- Sender and recipient must agree precisely on message bytes, algorithm, encoding, and tag format.
- The secret key must never be transmitted alongside the message or written to logs.

## 12. Streaming File Hashing

For large files, you do not need to load the entire file into RAM. You can update the hash chunk by chunk:

~~~python
import hashlib

def sha256_file(path):
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        while True:
            chunk = file.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)

    return digest.hexdigest()

print(sha256_file("release.tar"))
~~~

This approach uses nearly constant memory determined by chunk size. The result is identical to hashing all bytes of the file in a single call.

If the expected digest comes from an untrusted manifest, the comparison only confirms consistency with that manifest. Verify the manifest's signature or publishing source first.

## 13. Message Authentication in APIs and Protocols

An API can use HMAC to authenticate requests between client and server. The sender computes a tag over a consistent byte representation of critical fields.

For example, bound data may include:

- Protocol version.
- HTTP method.
- Resource path.
- Timestamp.
- Nonce or sequence number.
- Body digest or the body itself.
- Client ID or key identifier.

If the tag covers only the body while omitting path or method, an attacker may redirect a valid request to another endpoint in certain designs. Without binding a timestamp or nonce, old messages can be replayed.

### 13.1. Canonicalization and Encoding

Both sides must produce the exact same byte sequence from the same request. Differences such as field order, whitespace, Unicode encoding, number formatting, or URL normalization can cause tag mismatches.

Do not join arbitrary fields using delimiters that might appear inside the data itself without explicit escaping rules. Safer approaches include:

- Using a specified canonical format.
- Length-prefixing each field.
- Structured encoding with strict canonicalization rules.
- Versioning the format so it can evolve unambiguously.

Illustrative example of length-prefixed fields:

~~~python
def encode_field(value: bytes) -> bytes:
    if len(value) > 0xFFFFFFFF:
        raise ValueError("field too long")
    return len(value).to_bytes(4, "big") + value

def canonical_request(method, path, timestamp, nonce, body):
    fields = [
        b"api-mac-v1",
        method.encode("ascii"),
        path.encode("utf-8"),
        timestamp.encode("ascii"),
        nonce,
        body,
    ]
    return b"".join(encode_field(field) for field in fields)
~~~

This example only illustrates avoiding ambiguity when concatenating fields. A real protocol must also define URL normalization, length limits, encoding rules, Unicode handling, algorithm, key identifier, and request rejection policies.

## 14. Replay Protection Using Nonces, Timestamps, and Sequence Numbers

A MAC confirms that the message and tag match, yet does not know whether the message was processed before. An attacker can record a valid request and resend it.

Common approaches:

- **Nonce:** a unique value per request. The receiver stores used nonces over the relevant window and rejects repeated nonces.
- **Timestamp:** binds the request to a time window. The server rejects requests too old or too far in the future.
- **Sequence number:** an incrementing counter. The receiver checks that the sequence number has not been processed or falls within the allowed window.

These fields must be covered by the MAC-authenticated data. If a nonce is sent outside the tag, an adversary can alter it.

Timestamps alone are not always sufficient: within the acceptance window, the same request can be replayed multiple times. Systems often pair timestamps with stored deduplication nonces or durably managed sequence numbers.

## 15. HMAC Key Management

HMAC security directly depends on key secrecy and quality.

Key management practices:

1. **Key generation:** use a CSPRNG, never usernames, timestamps, or predictable strings.
2. **Key length:** choose length matching the algorithm and policy. For HMAC-SHA-256, a 32-byte random key is a common practical choice.
3. **Storage:** use a secret manager, KMS, or HSM where appropriate; restrict which processes and operators can read keys.
4. **Purpose separation:** never reuse the same key across unrelated protocols or roles.
5. **Rotation:** support key identifiers and overlap periods to rotate keys without disrupting the system.
6. **Revocation:** when key compromise is suspected, invalidate the old key and issue a new one.
7. **Monitoring:** never write keys or sensitive tags into logs in ways that aid forgery or leak information.

If a root key must yield multiple subkeys, use a standard KDF like HKDF with distinct context/info per purpose. Never split keys by slicing strings arbitrarily.

### 15.1. Never Use Passwords Directly as MAC Keys

Human-chosen passwords typically have low entropy and are vulnerable to offline guessing. Never feed raw passwords as HMAC keys. If password-based authentication is needed, use a protocol or key-derivation mechanism designed for that case, with salt and proper parameters.

Fast cryptographic hashes like SHA-256 are also unsuitable for standalone password storage. Use dedicated password hashing/KDFs like Argon2id, scrypt, bcrypt, or PBKDF2 per system policy and capacity.

## 16. HMAC and Digital Signatures

HMAC and digital signatures both authenticate integrity, yet their key models differ.

| Feature | HMAC | Digital Signature |
|---|---|---|
| Keys | Shared secret key | Private key signs, public key verifies |
| Who can create? | Anyone holding the secret key | Holder of the private key |
| Who can verify? | Parties holding the secret key | Anyone with the matching public key |
| Origin authentication | Within the group holding the key | Can bind to an identity via certificates/trust infrastructure |
| Non-repudiation | No | Can support under appropriate legal and key-management models |
| Cost | Typically fast, suited for internal auth | Typically heavier, useful when public verification is needed |

HMAC suits scenarios where two services already share a key and need efficient message authentication. Digital signatures suit scenarios where verifiers must not possess the signing key—such as verifying publisher-signed software packages.

Digital signatures do not automatically prove a specific human performed an action. Private keys must be protected, certificates validated, and proper audit trails maintained.

## 17. HMAC in Secure Channels

A secure channel typically requires multiple properties:

- Peer authentication.
- Key agreement.
- Data confidentiality.
- Data integrity and authentication.
- Replay protection and ordering guarantees.
- Error handling and secure key rotation.

HMAC alone only solves key-based authentication/integrity. It does not establish keys over public networks, encrypt data, or establish initial identity.

In modern TLS:

- Certificates and digital signatures can authenticate the server during the handshake.
- Key exchange mechanisms establish a shared secret.
- HKDF uses HMAC as a component to derive session keys.
- TLS 1.3 protects records using AEAD algorithms like AES-GCM or ChaCha20-Poly1305 instead of using standalone HMAC as the record tag.

In certain older protocols or versions, MAC/HMAC is used directly in record protection constructions. Follow the negotiated protocol version and cipher suite strictly; never combine HMAC and encryption in arbitrary order yourself.

## 18. Hashes in Storage and Distributed Systems

Hashes are widely used beyond message authentication:

- **Content-addressed storage:** using digests as content identifiers to detect duplicate blobs and verify contents.
- **Merkle trees:** organizing hashes in a tree to verify a subset of data without downloading the entire dataset.
- **Artifact verification:** verifying installers or build artifacts against digests in a trusted manifest.
- **Deduplication:** identifying identical data blocks.
- **Consistent hashing:** distributing keys across nodes by hash in certain distributed systems.

Not all hash applications need the same security level. For instance, bucket-selection hashes may prioritize speed and uniform distribution; adversarial artifact verification requires cryptographic properties and a trusted digest source.

In a Merkle tree, each parent node is typically computed from the hashes of its child nodes. If one leaf changes, digests of nodes along the path to the root also change. The root hash only provides authentication value if the root itself is protected or trusted.

## 19. Common Implementation Mistakes

- **Using `SHA-256(message)` for authentication:** anyone can recompute the digest after modifying the message; use a MAC or digital signature when facing an adversary.
- **Using `H(key || message)` as a MAC:** this is not a secure general-purpose MAC construction; use standard HMAC.
- **Using HMAC to encrypt:** HMAC does not hide content; use AEAD when confidentiality and integrity are needed.
- **Comparing tags with ordinary comparison:** can introduce timing leaks; use a constant-time function like `compare_digest`.
- **Omitting critical fields:** unauthenticated methods, paths, versions, or identifiers can be altered.
- **No replay protection:** old valid tags can still be resent.
- **Using weak or hardcoded keys:** adversaries can guess, extract, or reuse keys.
- **Reusing one key across multiple purposes:** widens impact upon compromise and can cause unintended interactions.
- **Arbitrary tag truncation:** lowers forgery detection probability; only truncate per protocol standards and analyzed lengths.
- **Writing custom algorithms:** prone to padding, encoding, comparison, key management, or edge-case flaws.

## 20. Workflow for Designing and Verifying a MAC

When designing a protocol using HMAC, follow this workflow:

1. Identify exactly which messages require authentication.
2. Specify unambiguous byte encoding and canonicalization.
3. Choose a standard algorithm, e.g., HMAC-SHA-256 per protocol requirements.
4. Generate and distribute keys over a trusted channel.
5. Separate keys by client, service, version, or purpose as needed.
6. Compute the tag over every field affecting request meaning and authorization.
7. Verify tags using constant-time comparison.
8. Check timestamps, nonces, or sequence numbers for replay protection.
9. Reject requests on missing fields, invalid encoding, invalid tags, or failed freshness.
10. Test standard vectors, empty bytes, long messages, long/short keys, and single-byte tampering.
11. Monitor and plan key rotation.

Also inspect operational aspects: where keys are stored, who can read them, how compromised keys are revoked, how both sides transition protocol versions, and whether logs inadvertently capture secrets.

## 21. Key Takeaways

- Cryptographic hashes produce fixed-length digests from data; core properties are preimage, second-preimage, and collision resistance.
- A standalone hash does not authenticate origin unless the digest comes from a trusted source.
- Checksums catch accidental errors; cryptographic hashes resist intentional modification better yet do not replace MACs.
- MACs use a secret key to authenticate integrity and origin among key-holding parties.
- HMAC is a standard hash-based MAC construction using inner and outer hashes with `ipad`/`opad`.
- Never use `H(key || message)` in place of HMAC.
- HMAC does not encrypt, does not prevent replay on its own, and does not provide non-repudiation.
- Compare tags using timing-safe functions and authenticate all critical fields.
- Keys must be randomly generated, securely stored, separated by purpose, and rotated.
- When confidentiality and integrity are both needed, use AEAD; when public verification is needed, consider digital signatures.
- A complete secure channel combines peer authentication, key agreement, data protection, replay protection, and key lifecycle management.
