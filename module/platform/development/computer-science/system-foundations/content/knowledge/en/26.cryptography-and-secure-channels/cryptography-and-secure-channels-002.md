# Distinguishing Encryption, Encoding, Hashing, and Compression

## 1. Why Distinguish Data Transformations?

When sending data over a network or storing data on a device, we frequently encounter operations that appear similar. They all produce a different representation of the original data, yet their purposes and properties are very different.

In this lesson, **encryption** refers to cryptographic encryption; **encoding** refers to data representation encoding; **hashing** refers to cryptographic/digest hashing; and **compression** refers to data compression.

Clearly distinguishing these four concepts helps you choose the right tool for each requirement:

- To keep content confidential: use cryptographic encryption.
- To represent bytes in a compatible format: use encoding.
- To create a fixed-length fingerprint for verification or lookup: use an appropriate hash function.
- To reduce storage or transmission size: use compression.

These transformations are not interchangeable. Base64 does not protect confidentiality; SHA-256 cannot be decrypted to recover a message; gzip does not authenticate a sender; and cryptographic encryption generally does not make data smaller.

In the Cryptography and Secure Channels chapter, this topic forms the foundation for understanding TLS, digital certificates, message authentication, password storage, and secure data exchange between computers.

## 2. Quick Overview of the Four Transformations

| Transformation | Primary Purpose | Can Original Data Be Recovered? | Requires a Secret? | Examples |
|---|---|---|---|---|
| Encryption | Protect content confidentiality | Yes, with the proper key | Yes, secret key or private key | AES-GCM, ChaCha20-Poly1305 |
| Encoding | Convert data representation | Yes, using public rules | No | UTF-8, Base64, hexadecimal |
| Hashing | Produce a fixed-length representative value | Practically irreversible for cryptographic hashes | No key required for plain hashing | SHA-256, SHA-3 |
| Compression | Reduce data size | Yes for lossless compression; not fully for lossy compression | No | gzip, zstd, JPEG |

A useful question to ask is: **Do we need the data to be secret, easy to transmit, easy to compare, or smaller?** The answer determines which transformation to use.

## 3. Cryptographic Encryption

**Cryptographic encryption** transforms plaintext into ciphertext using an algorithm and a key. Someone without the proper key cannot recover the content provided the algorithm and implementation are secure.

~~~text
Plaintext + encryption key
        |
        v
    Algorithm
        |
        v
Ciphertext

Ciphertext + decryption key
        |
        v
    Algorithm
        |
        v
Plaintext
~~~

Encryption is intended to ensure **confidentiality**. Someone can observe the ciphertext yet cannot read its content without the key. However, encryption alone does not necessarily guarantee that data has not been tampered with or authenticate the true sender; an authenticated mechanism should be chosen when full security is required.

### 3.1. Symmetric Encryption

In **symmetric encryption**, both sides use the same secret key to encrypt and decrypt, or closely related keys derived from the same secret.

Common algorithms:

- **AES**: a widely used block cipher; AES has a 128-bit block size and supports 128-, 192-, or 256-bit keys.
- **ChaCha20**: a stream cipher often paired with Poly1305 to form an authenticated encryption mechanism.

Symmetric encryption is generally efficient for large volumes of data. A major challenge is key distribution and management: both parties must securely obtain the secret key before exchanging data.

Do not design your own encryption algorithm or mode of operation. Use vetted libraries and authenticated encryption (AEAD) modes whenever possible.

### 3.2. Asymmetric Encryption

In **public-key cryptography**, each party has a key pair:

- **Public key**: can be shared.
- **Private key**: must be kept secret.

With public-key encryption, the sender uses the recipient's public key to protect data; the recipient uses the corresponding private key to decrypt it. This partially solves the problem of exchanging secrets without pre-sharing a single symmetric key.

Public-key operations are generally more resource-intensive than symmetric encryption and have data-size constraints. Therefore, real-world systems typically use **hybrid encryption**: a public-key mechanism establishes or protects a session key, while symmetric encryption protects the bulk of the data.

Digital signatures also use a public/private key pair, yet their purpose is origin authentication and tamper detection, not message encryption. Never equate “encrypting with a private key” with “signing with a private key”.

### 3.3. Authenticated Encryption (AEAD)

A secure channel usually needs both confidentiality and tamper detection. **AEAD** (Authenticated Encryption with Associated Data) combines encryption and authentication to protect:

- **Confidential data** (plaintext): encrypted into ciphertext.
- **Integrity and authenticity**: the receiver checks the authentication tag to detect whether the ciphertext or associated data was modified.
- **Additional associated data** (AAD): not encrypted, yet authenticated—for example, protocol version or certain header fields.

Common AEAD choices include AES-GCM and ChaCha20-Poly1305. Upon decryption, the application should only use plaintext after authentication succeeds; if the tag is invalid, decryption must fail.

A nonce (number used once) is typically transmitted alongside the ciphertext and does not need to be kept secret, yet it must follow the algorithm's rules. Specifically, with AES-GCM, a nonce must never be reused with the same key. Repeating a nonce can severely break security guarantees.

~~~text
Key + nonce + plaintext + AAD
              |
              v
             AEAD
              |
              v
       Ciphertext + tag

Key + nonce + ciphertext + tag + AAD
              |
              v
         AEAD decrypt
              |
       +------+------+
       |             |
   Valid tag     Invalid tag
       |             |
   Plaintext     Reject data
~~~

### 3.4. Encryption Does Not Equal Identity Authentication

If an application only encrypts data with a key known to multiple parties, the recipient can read the data but may not know for sure who sent it. AEAD authenticates data under the key, whereas authenticating the identity of a person or machine requires additional key and identity management mechanisms, such as digital certificates and signatures in TLS.

Encryption also does not automatically protect metadata such as IP addresses, timing, packet sizes, or certain outer protocol fields. An observer may still infer information from traffic without reading the content.

## 4. Encoding

**Encoding** converts data from one representation to another according to a public rule. It serves compatibility, storage, or transmission, not content hiding.

Ordinary encoding is reversible if the receiver knows the right rules and has sufficient data. No secret key is required to decode a representation.

### 4.1. Character Encoding: Unicode and UTF-8

Computers store bytes, whereas humans work with characters. A character encoding specifies how to map characters to bytes and vice versa.

**Unicode** defines code points for characters. **UTF-8** is a way of encoding Unicode code points into byte sequences of 1 to 4 bytes per code point. UTF-8 is compatible with ASCII in the ASCII character range.

For example, the character `A` has ASCII/Unicode code point U+0041 and is represented by byte `0x41` in UTF-8. An accented Vietnamese character may require multiple bytes. If two systems use mismatched encodings when reading the same byte sequence, text may suffer display corruption (mojibake).

### 4.2. Base64 and Hexadecimal

**Base64** converts binary data into a character string belonging to the Base64 alphabet. It is commonly used when bytes must be placed inside text formats, such as email bodies, JSON, or certain protocol fields.

Base64 is not cryptographic encryption. Anyone with the Base64 string can decode it using a public algorithm without a key. Base64 data is typically about one-third longer than the original data, excluding line breaks or padding rules.

**Hexadecimal** (hex) represents each byte with two hex digits. For instance, byte `0x4A` is written as string `4A`. This representation is easy to read when inspecting binary data, yet it usually doubles the length.

~~~text
Raw bytes:      48 65 6C 6C 6F
ASCII:          Hello
Hex:            48656C6C6F
Base64:         SGVsbG8=
~~~

All strings in the example represent the same byte sequence for the word `Hello`. They provide no differing levels of confidentiality.

### 4.3. URL Encoding and Serialization

URL percent-encoding represents certain bytes with a percent sign followed by two hex digits. For example, a space may be represented using hex byte code 20 in a URI. Its purpose is to make data conform to URI syntax, not to hide information.

**Serialization** converts in-program data structures into a form suitable for storage or transmission, such as JSON, Protocol Buffers, or CBOR. Serialization and encoding are related but not entirely synonymous: serialization defines how an object is structured into data, whereas encoding defines how that data is represented as bytes or characters.

When receiving data, applications must validate syntax, size, types, and limits before deserializing. Valid Base64 or UTF-8 does not mean the content is safe to process.

## 5. Hashing

A **cryptographic hash function** takes an input of arbitrary length and produces a fixed-length hash value (digest). For example, SHA-256 produces a 256-bit digest, often written as 64 hex digits.

~~~text
Message of arbitrary length
           |
           v
  Cryptographic hash function
           |
           v
    Fixed-length digest
~~~

Cryptographic hash functions are designed so that inverting a digest back to its input is computationally infeasible, and finding two different inputs with the same digest is hard under the function's security criteria.

### 5.1. Important Properties

A good cryptographic hash function typically requires three properties:

1. **Preimage resistance**: given a digest, it is very hard to find any message that produces that digest.
2. **Second-preimage resistance**: given one message, it is very hard to find a different message with the same digest.
3. **Collision resistance**: it is very hard to find any two different messages with the same digest.

Because digests have a fixed length, collisions mathematically always exist when inputs have infinite possibilities. The goal is to make finding collisions infeasible with practical resources.

Common cryptographic hash functions include SHA-256 and SHA-3. MD5 and SHA-1 are no longer suitable for purposes requiring collision resistance. They should not be used when designing new protocols that require security guarantees.

### 5.2. A Hash Is Not Encryption

Encryption is reversible with a decryption key. Plain hashing has no decryption operation to recover the original data. If the input comes from a small space, an attacker can still try possibilities sequentially and compare digests. Thus, hashing does not protect a simple value such as a PIN or short password when used directly.

Hashing also does not authenticate the sender on its own. If Alice sends a message alongside its SHA-256 hash, an attacker can alter both and forward them. The recipient needs a shared secret or a trusted public key to authenticate origin and integrity.

### 5.3. What Is Hashing Used For?

Hashing can be used to:

- Check whether data has changed relative to a trusted digest.
- Generate content identifiers in storage or file distribution systems.
- Build data structures such as hash tables, Merkle trees, or content-addressed storage.
- Serve as a building block in HMAC, digital signatures, and cryptographic protocols.

When downloading a file, if the vendor publishes a SHA-256 hash, the recipient can compute the file's digest and compare them. This comparison only meaningfully authenticates origin if the reference digest was obtained over a trusted channel. If an attacker can alter both the file and the digest, the check does not prevent tampering.

### 5.4. HMAC and Digital Signatures

**HMAC** (Hash-based Message Authentication Code) combines a hash function with a secret key to create a message authentication code. A recipient holding the same key can recompute the HMAC and check whether the message was altered, while confirming the sender belongs to the group holding the key.

**Digital signatures** use a private key to sign and the corresponding public key to verify. Signatures authenticate origin according to the identity bound to the key and detect content changes. Digital signatures are typically built using hash functions, yet signatures and digests are two distinct concepts.

| Mechanism | Uses a Key? | Protects Integrity? | Can Authenticate Creator? |
|---|---|---|---|
| Plain hash | No | Only aids tamper detection if the reference digest is trusted | No |
| HMAC | Shared secret key | Yes | Authenticates a holder of the shared key |
| Digital signature | Private key to sign, public key to verify | Yes | Can authenticate the entity bound to the public key |
| AEAD | Secret key | Yes | Authenticates data under the key; specific identity requires proper key management |

### 5.5. Password Hashing

Passwords should never be stored in plaintext or hashed once with SHA-256. Attackers can use dictionaries and GPUs to test massive numbers of passwords rapidly.

Authentication systems should use a dedicated **password hashing function** or KDF with tunable computational/memory cost, such as Argon2id, scrypt, bcrypt, or PBKDF2 with appropriate configuration.

Each password needs a unique, random **salt**. The salt is stored alongside the hash output and does not need to be kept secret; it ensures the same password across two accounts yields different outputs and prevents direct reuse of precomputed rainbow tables. Some systems also use a pepper as an additional secret stored separately from the database.

When a user logs in, the system retrieves the stored salt and parameters, runs the password hashing function again on the entered password, and compares the result securely. Selecting algorithms and parameters requires balancing resistance against password guessing with server authentication load.

## 6. Compression

**Data compression** reduces the number of bytes needed to represent or transmit content. Compression algorithms exploit repetition, structure, or statistical patterns in data.

Compression answers questions such as:

- Can file storage or network traffic size be reduced?
- Does the data contain repeated patterns or compressible structure?
- Is the CPU cost of compressing and decompressing worth the space saved?

### 6.1. Lossless Compression

**Lossless compression** allows exact byte-for-byte recovery of the original data after decompression. It suits text, source code, logs, configuration data, and many data types requiring exact preservation.

Examples:

- gzip/DEFLATE.
- zstd.
- Brotli.
- ZIP using lossless compression methods.

Not all data compresses efficiently. Already-compressed files, random data, or ciphertext rarely contain enough repetitive patterns for the algorithm to exploit. For very small inputs, the compressed format's header and metadata can even make the output larger than the input.

### 6.2. Lossy Compression

**Lossy compression** discards a portion of information to achieve greater size reduction. Decompressed data closely resembles the original according to a perceptual or quality criterion, yet cannot be recovered byte-for-byte.

Examples:

- JPEG commonly used for images.
- MP3 or AAC commonly used for audio.
- Certain video codecs such as H.264 or AV1 with lossy compression modes.

Lossy compression suits scenarios where minor discrepancies are acceptable, such as displayed images or streaming audio. It is unsuitable for data requiring exact precision such as source code, cryptographic keys, executables, or transaction data.

### 6.3. Compression Ratio and Cost

A size ratio can be expressed as:

~~~text
Size ratio = Compressed size / Uncompressed size
~~~

For example, a 10 MB file compressed down to 2 MB has a size ratio of 0.2, meaning an 80% size reduction. Distinguish size ratio from how individual tools define “compression ratio”, as some tools use the convention of original size divided by compressed size.

Stronger compression generally consumes more CPU or memory. Real-time transmission systems must balance size, latency, throughput, and computational cost.

## 7. Comparing Reversibility and Goals

A clear way to distinguish them is to examine what happens after receiving transformed data:

| Transformation | What Does the Recipient Need to Recover or Use It? | What Is Guaranteed? |
|---|---|---|
| Encryption | Matching decryption key and algorithm | Confidentiality; AEAD also authenticates data under the key |
| Encoding | Representation decoding rules | Recovers bytes or characters according to rules |
| Hashing | No recovery operation; can only recompute to compare | One-way and collision-resistant properties by design |
| Lossless compression | Decompression algorithm/format | Exact data recovery |
| Lossy compression | Compatible decoder | Approximate recovery according to codec characteristics |

Transformations can also be combined. For example, an application may serialize an object into bytes, compress the bytes, apply authenticated encryption, and then Base64-encode if the ciphertext must fit into a text-only field.

## 8. Combining Transformations in a System

Suppose an application needs to send a JSON document across a channel or intermediary that only supports text fields. A processing pipeline could be:

1. **Serialization**: convert the object to bytes using UTF-8/JSON.
2. **Compression**: compress bytes with gzip or zstd if beneficial.
3. **Encryption**: encrypt using AEAD with a session key, unique nonce, and appropriate AAD.
4. **Encoding**: Base64-encode the ciphertext, nonce, and tag to place them in a text field.
5. **Transmission**: send the data along with required metadata.
6. **Recipient processing**: Base64-decode, verify and decrypt AEAD, decompress, and deserialize.

~~~mermaid
flowchart LR
    A["Application object"] --> B["Serialization / UTF-8"]
    B --> C["Compression"]
    C --> D["AEAD Encryption"]
    D --> E["Base64 Encoding"]
    E --> F["Transmission"]
    F --> G["Base64 Decoding"]
    G --> H["AEAD Verify / Decrypt"]
    H --> I["Decompression"]
    I --> J["Deserialize"]
    J --> K["Original object"]
~~~

Order matters:

- Usually compress before encrypting, because ciphertext appears nearly random and cannot be compressed effectively.
- Apply authenticated encryption before transmitting over untrusted environments.
- Use encoding only when the transport format requires representing bytes as characters.
- Only decompress and deserialize after verifying data authenticity, while also bounding size and resources to prevent compressed payloads from causing excessive memory consumption.

Not every system needs all four transformations. If a protocol natively supports binary bytes, Base64 may be unnecessary. If data is very small or incompressible, the compression step can be skipped.

### 8.1. Why Not Compress Ciphertext?

Secure encryption algorithms are designed so ciphertext reveals no useful statistical patterns of the plaintext. Consequently, encrypted data rarely compresses significantly. Compressing ciphertext usually wastes CPU and can enlarge data due to overhead.

In certain protocols, compressing before encryption can introduce side-channel risks if secret data and attacker-controlled data are compressed together in the same context and ciphertext size is observable. Attacks like CRIME/BREACH exploit size differences to infer secrets under specific conditions. Therefore, avoid compressing secrets together with untrusted input in contexts where sizes are easily observed.

## 9. Practical Python Example

The following example demonstrates encoding, hashing, and lossless compression using the standard library. The three transformations are reversed or used in different ways:

~~~python
import base64
import hashlib
import zlib

message = "Xin chào".encode("utf-8")

# Encoding: convert bytes to Base64 and recover bytes.
encoded = base64.b64encode(message)
decoded = base64.b64decode(encoded)
assert decoded == message

# Hashing: produce a fixed digest; there is no digest decryption operation.
digest = hashlib.sha256(message).hexdigest()

# Compression: lossless compression and exact recovery of original bytes.
compressed = zlib.compress(message)
restored = zlib.decompress(compressed)
assert restored == message

print("Base64:", encoded.decode("ascii"))
print("SHA-256:", digest)
print("Original size:", len(message))
print("Compressed size:", len(compressed))
~~~

The compressed size depends on content and format overhead. For a short message like the example, compressed data may be larger than the original data.

### 9.1. Authenticated Encryption Example

The following conceptual example uses the `cryptography` library and AES-GCM. In a real application, keys must be managed securely; nonces must be unique per key; and AAD must be agreed upon by both sides.

~~~python
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

key = AESGCM.generate_key(bit_length=256)
aead = AESGCM(key)

plaintext = b"system foundations"
aad = b"message-version:1"
nonce = os.urandom(12)

# encrypt() returns ciphertext along with the authentication tag.
ciphertext_and_tag = aead.encrypt(nonce, plaintext, aad)

# The recipient needs the exact key, nonce, and AAD to verify and decrypt.
recovered = aead.decrypt(nonce, ciphertext_and_tag, aad)
assert recovered == plaintext
~~~

The nonce in this example is generated randomly as 96 bits following common AES-GCM practice. In high-traffic systems or long key lifetimes, nonce allocation must be designed to guarantee uniqueness under the same key. If verification fails, the library must raise an error and the application must never use unauthenticated data.

## 10. Application in TLS Secure Channels

TLS is a protocol protecting data exchanged between endpoints. In a modern TLS session, each transformation plays a distinct role:

- Digital certificates and signatures enable the client to verify server identity against trust chains and domain names.
- The handshake establishes session secrets and required keys.
- AEAD such as AES-GCM or ChaCha20-Poly1305 protects record data for confidentiality and integrity.
- Encoding is used for structured representations requiring byte or text formats; it is not a security layer.
- Hashing is used internally for handshake operations, key derivation, signatures, or transcript verification per TLS rules.

TLS does not use Base64 to make content confidential, nor does it rely on plain hashes as a substitute for encryption. Digital certificates are not encrypted forms of the entire session; they authenticate public keys and identities within PKI. Application data after session setup is protected using symmetric session keys.

TLS 1.3 removed compression at the TLS record layer. This also avoids risks arising from compressing confidential data prior to encryption in an observable context.

## 11. Common Design Mistakes

| Incorrect Practice | Why It Is Wrong | Appropriate Approach |
|---|---|---|
| Using Base64 to “encrypt passwords” | Base64 is public and reversible | Use a dedicated password hashing function to store passwords |
| Using SHA-256 directly to store passwords | Hashing is too fast and easily brute-forced | Use Argon2id, scrypt, bcrypt, or PBKDF2 with salt and proper parameters |
| Using a plain hash to authenticate senders | Attackers can alter both data and digest | Use HMAC, digital signatures, or appropriate AEAD |
| Using unauthenticated encryption for messages needing integrity | Ciphertext can be altered without proper detection | Prefer AEAD and verify the tag before using plaintext |
| Reusing a nonce with the same AES-GCM key | Can break the encryption mode's security guarantees | Manage nonces strictly per algorithm rules |
| Compressing after encryption | Ciphertext compresses poorly and can add overhead | Compress before encryption if truly needed while assessing side-channel risks |
| Assuming encrypted data needs no size limits | Plaintext after decryption or decompression can still be huge | Bound sizes, processing time, and resources |
| Using lossy compression for content needing exact fidelity | Cannot recover original bytes | Use lossless compression |

## 12. Choosing a Transformation by Requirement

When designing a data pipeline, start from the requirement to achieve:

| Requirement | Appropriate Choice | Notes |
|---|---|---|
| Keep data confidential in transit/at rest | Cryptographic encryption | Manage keys; prefer AEAD |
| Represent bytes in text-only fields | Base64 or hex | This is not a security control |
| Convert Unicode text to bytes | UTF-8 | Both sides must agree on encoding |
| Check whether content matches a trusted digest | SHA-256 or equivalent modern hash | Digest must come from a trusted source |
| Authenticate messages using a shared secret | HMAC | Both sides must manage the shared key |
| Verify signer and integrity | Digital signature | Requires verifying certificate/public key |
| Store passwords | Argon2id or suitable password hashing function | Unique salt per password |
| Reduce size of data requiring exact recovery | gzip, zstd, Brotli, or equivalent lossless codec | Measure compression ratio on real data |
| Reduce size of images/audio tolerating loss | JPEG, AV1, AAC, or suitable codec | Choose quality level per requirements |

## 13. Self-Check

1. How do Base64 and AES-GCM differ in purpose and key requirements?
2. Why can you not decrypt a SHA-256 digest to recover the original message?
3. Is a plain hash enough to prove who the sender is? Why or why not?
4. How do HMAC and digital signatures differ in key usage?
5. Why is storing passwords directly with SHA-256 an inappropriate choice?
6. How does lossless compression differ from lossy compression in data recovery?
7. Why should a typical pipeline compress before encrypting?
8. How does AEAD protect AAD, and is AAD kept confidential?
9. Why is reusing a nonce with the same AES-GCM key dangerous?

**Answer hints:** Base64 is a public encoding whereas AES-GCM is keyed authenticated encryption; hashes are designed to be one-way; unkeyed digests do not authenticate origin; HMAC uses a shared secret key whereas digital signatures use private/public keys; SHA-256 is too fast for password storage so a slow salted KDF is needed; lossless recovers exact bytes whereas lossy discards information; ciphertext compresses poorly so compressing before encrypting is more effective; AAD is not encrypted yet is authenticated; repeating a nonce with the same AES-GCM key can severely compromise both confidentiality and authentication.

## 14. Conclusion

Cryptographic encryption, encoding, hashing, and compression all transform data yet solve different problems. Encryption protects confidentiality with keys; encoding changes representation via public rules; hashing creates one-way digests; and compression reduces size, either losslessly or lossily. Secure systems combine them in the right order and for the right goals: serialization, compression when needed, authenticated encryption, and encoding if the transport format demands it. Clearly distinguishing each mechanism prevents mistakes like treating Base64 as security, using plain hashes for authentication or password storage, and reusing nonces in authenticated encryption.
