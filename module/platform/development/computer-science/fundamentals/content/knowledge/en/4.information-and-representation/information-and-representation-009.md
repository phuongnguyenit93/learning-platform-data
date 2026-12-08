# What Purposes Do Encoding, Compression, Encryption, and Hashing Serve?

> **Chapter:** Information and Representation  
> **Scope:** COMPUTER_SCIENCE_FUNDAMENTALS — computer science foundations via computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs run across operating systems, networks, databases, and real-world problems.

A Vietnamese text file can pass through several transformations before reaching a recipient: characters are **encoded** into bytes, bytes may be **compressed** to reduce traffic, data packets are **encrypted** so outsiders cannot read them, and a **hash value** may be used to detect whether the data changed. Those four operations all process information, yet they solve **four different problems**.

In Vietnamese, the word "mã hóa" is often used for both **encoding** and **encryption**. This is a very common source of confusion: converting text to Base64 does not make it secret; ZIP compression does not automatically protect confidentiality; computing SHA-256 cannot replace encryption; and AES is not a compression algorithm. To design correct programs, we must clearly state the goal of each transformation and how it is reversed or verified.

## 1. Lesson Objectives

After this lesson, learners can:

1. Distinguish **encoding**, **compression**, **encryption**, and **hashing** in terms of goal, input, output, reversibility, and key requirements.
2. Explain why the same byte sequence can be interpreted as text, numbers, images, or binary data under conventions.
3. Choose UTF-8, Base64, serialization formats, or representation rules appropriately when exchanging data.
4. Distinguish **lossless** from **lossy** compression, understanding trade-offs across size, quality, CPU, and memory.
5. Identify the security goals of authenticated encryption, and the roles of keys, nonces, authentication, and key management.
6. Explain how non-cryptographic hashes, cryptographic hashes, HMAC, digital signatures, and password hashing differ.
7. Trace a data path across layers from application to storage to network and verify results with Python examples.

## 2. Overall Map: Which Layers Does a Message Traverse?

Suppose an application sends **"Đã nhận đơn hàng"** ("Order received") from machine A to machine B. Possible transformation layers:

~~~mermaid
flowchart TD
    A["Characters and structured information"] --> B["Encoding: to bytes by convention"]
    B --> C["Compression: compact representation if beneficial"]
    C --> D["Authenticated encryption: protect content and detect tampering"]
    D --> E["Network transit / storage"]
    E --> F["Verify authentication and decrypt"]
    F --> G["Decompress with matching algorithm"]
    G --> H["Decode bytes back to information"]
~~~

This diagram shows **one applicable pipeline**, not that every system needs all layers. For instance, HTTPS usually protects data in transit, while a file on disk may not need encryption if confidentiality is not required. Ordering also follows protocol constraints; when designing custom formats, **compress before encrypting** because good ciphertext looks near-random and resists compression.

| Transformation | Primary Goal | Can Original Data Be Recovered? | Secret Key Required? | Examples |
| --- | --- | --- | --- | --- |
| **Encoding** | Share uniform understanding of data via byte/symbol rules | Yes, if reversible and data is valid | No | UTF-8, Base64 |
| **Compression** | Reduce data volume or improve transfer/storage efficiency | Lossless: yes; lossy: not completely | No, fundamentally | gzip, PNG, JPEG |
| **Encryption** | Conceal content from unauthorized parties lacking the key | Yes, with valid key and parameters if intact | Yes, secret key | AES-GCM, ChaCha20-Poly1305 |
| **Hashing** | Produce a fixed-size digest or lookup value | Not uniquely invertible in general | Ordinary hash: no; HMAC: keyed | SHA-256, hash table |

**Three terms to remember:** reversing encoding is **decoding**, reversing encryption is **decryption**, and reversing compression is **decompression**. For a cryptographic hash function, there is generally **no "unhash" operation** to retrieve the input. A hash value helps **compare/verify** data, but does not itself contain the full data.

### 2.1. Input Bytes Carry No Independent Meaning

To know what bit sequence `01000001` means, we must know the **type and convention**. As an 8-bit unsigned integer, it is 65; in ASCII, it is the letter A; as a color channel, it is intensity 65; as a byte inside a compressed archive, proper decompression is needed to reveal the original information.

In algorithms and databases, distinguishing **value** from **representation** matters deeply. Two objects with the same meaning can serialize differently; conversely, identical bytes interpreted under two different formats produce different information.

## 3. Encoding: Making Data Uniformly Understandable

### 3.1. Encoding Is an Agreement on Meaning

An **encoding** specifies how a set of information is represented using symbols or bytes. It is designed for **interoperability, exchange, storage, or transmission**, not for hiding content from unauthorized readers. Anyone knowing the convention and holding valid data can decode the representation.

Common representation layers:

- **Numbers:** 13 in binary is 1101; it may be stored in 1, 2, 4, or 8 bytes depending on type and protocol.
- **Text:** Unicode assigns code points; UTF-8 maps those code points to bytes.
- **Structured data:** JSON, Protocol Buffers, CBOR, or custom binary formats turn objects into structured interchange forms.
- **Binary data over text channels:** Base64 turns arbitrary bytes into characters from a restricted alphabet.
- **URLs:** percent-encoding represents bytes needing escaping within URL components under syntax rules.

These layers can nest. For example, a JPEG image can be Base64-encoded inside a JSON string; JPEG itself is a compressed image format, while Base64 simply turns JPEG bytes into text safe for a text channel.

### 3.2. Unicode and UTF-8: Characters Are Not Identical to Bytes

**Unicode** assigns code point identifiers to characters; **UTF-8** represents those code points as sequences of 1 to 4 bytes. In Vietnamese text, accented characters can take multiple bytes. Moreover, a single user-visible character can comprise multiple Unicode code points, such as a base letter plus combining diacritics.

Python example:

~~~python
message = "Chào"
raw = message.encode("utf-8")

print(raw)              # UTF-8 bytes
print(len(message))     # Code points in Python string
print(len(raw))         # Byte count: can exceed len(message)
assert raw.decode("utf-8") == message
~~~

If the sender emits UTF-8 while the receiver decodes with a different code page, text becomes garbled. Slicing mid-sequence in multi-byte data causes strict UTF-8 decoding to raise an error. The solution is not "guessing encodings blindly" but **agreeing on protocols and declaring encodings explicitly when needed**.

Unicode also defines **normalization forms** like NFC and NFD. Identical-looking characters sometimes have different code point sequences; thus username comparison, search, or key generation may need a normalization rule. Choose normalization to fit the domain: encoding normalization is not accent stripping or natural-language collation.

### 3.3. Base64 for Passing Bytes Through Text Channels

**Base64** groups 3 bytes into 4 characters from a standardized alphabet, optionally adding **`=`** padding. Hence standard Base64 payload size is roughly **4/3** of the original bytes, excluding padding; for n bytes, the encoded string is `4 × ceil(n/3)` ASCII characters.

~~~python
import base64

raw = "Chào".encode("utf-8")
encoded = base64.b64encode(raw).decode("ascii")
decoded = base64.b64decode(encoded).decode("utf-8")

assert decoded == "Chào"
print(encoded)
~~~

**Base64 is not encryption**: anyone can decode it because there is no secret key. It fits channels requiring text-safe characters, such as protocols or formats embedding binary blobs. For most JSON APIs, consider transferring large images/videos separately because Base64 inflates payload size and processing memory.

**Base64URL** is a variant using an alphabet friendlier to URLs and tokens. Seeing Base64URL segments in a token does not prove the token is encrypted; some tokens are only signed, leaving their payload readable once decoded.

### 3.4. Numeric Representation: Byte Width and Endianness

The integer `0x1234` across two bytes can be stored in **big-endian** as `12 34` or **little-endian** as `34 12`. Both sides must agree on byte ordering when reading/writing binary protocols. Traditional "network byte order" in many protocols is big-endian, though individual formats may specify otherwise.

~~~python
value = 0x1234
assert value.to_bytes(2, "big") == bytes([0x12, 0x34])
assert value.to_bytes(2, "little") == bytes([0x34, 0x12])

raw = bytes([0x12, 0x34])
assert int.from_bytes(raw, "big") == 0x1234
assert int.from_bytes(raw, "little") == 0x3412
~~~

**Endianness is a representation rule**, neither protecting secrecy nor compressing data. Beyond byte order, systems must agree on signedness, width, floating-point representation, string length encoding, and size limits.

### 3.5. Serialization and Data Boundaries

A library record such as:

~~~json
{
  "bookId": "CS-009",
  "title": "Nhập môn khoa học máy tính",
  "available": true
}
~~~

can be **serialized** to JSON, and the JSON text encoded in UTF-8. Upon receipt, the program must decode bytes as UTF-8, parse JSON, check types, and enforce business constraints. Do not confuse "JSON parsed cleanly" with "data is valid": missing fields, nonexistent IDs, or out-of-bounds values may still need rejection.

Binary formats can be smaller or faster depending on structure, yet require both parties to agree on schemas, field types, versioning, and backward/forward compatibility. For security-sensitive applications, parsing must bound input length, nesting depth, and compute resources to prevent malicious resource exhaustion.

## 4. Data Compression: Reducing Storage and Transfer Costs

### 4.1. Lossless Compression: Exact Reversibility

**Lossless compression** produces a typically shorter representation for data with repetitive patterns, and **decompression restores the original bytes identically**. This suits documents, source code, databases, numeric data needing exactness, and archives requiring exact recovery.

Consider the string:

> AAAAAAAAAABBBBBCCCC

In an illustrative **run-length encoding (RLE)** scheme, one could store "10 A's, 5 B's, 4 C's" instead of 19 characters. However, for a non-repeating string like "ABCDEFG", RLE can actually **make the file larger** because run counts must be added.

Real algorithms such as **DEFLATE** (widely used in gzip and ZIP) combine repeated-substring matching with symbol entropy coding. LZ77/LZ78, Huffman coding, and arithmetic coding are foundational ideas leveraging **redundancy and probability distributions**.

### 4.2. Lossy Compression: Discarding Information Under Quality Goals

**Lossy compression** gives up exact byte/sample recovery in exchange for major size reductions permitted by a quality model. Examples:

- **JPEG images:** typically discard high-frequency visual detail according to human vision characteristics and chosen quality settings.
- **AAC, Opus audio:** exploit psychoacoustic masking models; decoded waveforms do not match input waveforms identically.
- **H.264/AVC, H.265/HEVC, AV1 video:** combine inter-frame prediction, transforms, and quantization to cut bitrates.

**PNG** generally compresses images **losslessly relative to the encoder's input pixel values**, whereas common JPEG is lossy. However, an image whose colors were converted or degraded before saving as PNG cannot recover details already lost earlier.

When choosing lossy compression, specify the **quality to preserve**: image crispness, audio clarity, timing accuracy, or suitability for downstream algorithms. A high compression ratio is counterproductive if it blurs critical business details like small text in scanned documents or measurement spikes.

### 4.3. Compression Ratio, Data Characteristics, and Compute Cost

One metric is the **compression ratio**:

\[
R = \frac{\text{input size}}{\text{compressed size}}.
\]

For instance, 10 MB shrunk to 2 MB gives `R = 5`, meaning one-fifth the original size. Some contexts use the inverse ratio or percentage saved; always state the **definition** and units when comparing. Already well-compressed data resists further compression and may grow on a second pass due to headers and metadata.

| Criterion | Fast compression, moderate ratio | Strong compression, higher effort |
| --- | --- | --- |
| Compression time | Usually shorter | Can be longer |
| Output size | Can be larger | Can be smaller |
| CPU and memory | Usually lower, algorithm-dependent | Can be higher |
| Decompression | Usually fast | Format-dependent, not necessarily as slow |
| Use cases | Network streams or real-time logs | Long-term archives and large package distribution |

These are general trends, not universal laws across all algorithms. Always benchmark on **representative data**, because repetitive text, photos, executables, encrypted data, and random bytes compress very differently.

### 4.4. Why Can't Every File Be Compressed Smaller?

If lossless compression must recover every n-bit sequence, it must map inputs one-to-one to compressed outputs. Yet the count of bit strings shorter than n bits is:

\[
1+2+\dots+2^{n-1}=2^n-1,
\]

fewer than the \(2^n\) n-bit inputs. By the pigeonhole principle, **no deterministic lossless algorithm can shrink every n-bit string while remaining uniquely invertible**. Hence, some inputs cannot shrink under a fixed lossless compressor, and with format overhead some grow larger.

**Information entropy** in a probabilistic source model describes the average lower bound on bits needed to encode data losslessly under appropriate assumptions. It does not mean "every single file compresses to H bits", and entropy analysis depends on the source model.

### 4.5. Python Example: Compressing Repetitive Text

~~~python
import gzip

text = ("Computer science helps us understand data. " * 200)
source = text.encode("utf-8")
compressed = gzip.compress(source, mtime=0)
restored = gzip.decompress(compressed)

assert restored == source
print("Original:", len(source), "bytes")
print("Gzip:", len(compressed), "bytes")
~~~

Correctness of **lossless** compression here means verifying decompressed bytes equal original bytes. Do not just compare string lengths or eyeball similar text. For untrusted inputs, cap **decompressed output size**: a tiny compressed payload can expand into massive data (*decompression bomb*), exhausting RAM or disk.

### 4.6. Compression and Sensitive Data

Compressing before encrypting makes sense for efficiency because **good ciphertext has high apparent randomness and compresses poorly**. However, compressing data that mixes **secrets with attacker-controlled input** and letting an adversary observe ciphertext length can leak secret information via length differences (a side-channel class seen in contexts like CRIME/BREACH).

Therefore, "compress → encrypt" is an efficiency rule with **security conditions**. For mixed sensitive payloads, consider disabling compression, isolating secrets from attacker-controlled inputs, avoiding length leakage, or applying threat-appropriate mitigations.

## 5. Encryption: Protecting Content from Those Without the Key

### 5.1. Data Confidentiality and Threat Models

**Encryption** transforms **plaintext** into **ciphertext** using an algorithm and a key. Holders of the right key can decrypt to recover plaintext; unauthorized observers should not deduce useful content from ciphertext, provided the algorithm, implementation, and key management meet security assumptions.

High-level symmetric diagram:

~~~mermaid
flowchart LR
    P["Plaintext P"] --> E["Encrypt with key K and nonce N"]
    K["Secret key K"] --> E
    N["Nonce N"] --> E
    E --> C["Ciphertext C and auth tag T"]
    C --> D["Decrypt/verify with K and N"]
    K --> D
    N --> D
    D --> P2["Plaintext P or verification error"]
~~~

Security design must answer **who the adversary is, what they can observe and modify, who holds keys, and the impact of key compromise**. Encryption protects payload content yet does not automatically hide all metadata: message sizes, send times, IP addresses, access frequency, or endpoint identities may remain observable depending on protocol and model.

**Encryption does not delete data, compress data, or validate business correctness.** An authenticated encrypted message can still contain invalid data entered by an authorized sender.

### 5.2. Symmetric Encryption

In **symmetric encryption**, both parties share the same secret key or tightly linked key material for encryption/decryption. It is efficient for bulk data. Modern schemes typically use **authenticated encryption with associated data (AEAD)**, such as **AES-GCM** or **ChaCha20-Poly1305**.

AEAD combines these goals:

- **Confidentiality:** unauthorized parties without the key cannot read content.
- **Ciphertext integrity and authenticity:** unauthorized changes to ciphertext or associated authenticated data are detected, with forgery probability bounded by the scheme and assumptions.
- **Additional authenticated data (AAD):** binds headers, identifiers, or protocol versions to ciphertext without encrypting the AAD bytes.

AEAD **does not automatically identify who the user is**, enforce authorization, or prevent **replay of an entire valid packet**. Replay protection requires tracking sequence numbers, timestamps, nonces, sessions, or appropriate identifiers at the application or protocol layer.

### 5.3. Key, Nonce, and Tag

Three components often confused:

| Component | Role | Must Be Kept Secret? |
| --- | --- | --- |
| **Key** | Secret material governing encryption/decryption capability | **Yes** |
| **Nonce / IV** | Per-encryption value ensuring uniqueness/separation under the same key | Usually **no**, but usage rules must be obeyed |
| **Authentication tag** | Value allowing tamper detection during decryption | Not necessarily secret; must be verified |

**A nonce is not a password.** With AES-GCM, **never reuse a nonce with the same key**; reuse can catastrophically break both confidentiality and integrity. Common practice uses 96-bit nonces generated or managed per library/protocol rules. With random nonces, total encryptions under one key remain bounded to keep collision probability negligible.

Never cobble together a bare cipher and a hash function and assume you built AEAD. Authentication order and formatting details have deep security consequences; use **vetted cryptographic libraries and protocols** via high-level APIs.

### 5.4. AEAD Example Using a Dedicated Library

The Python example below requires installing the **cryptography** library; it illustrates AEAD API usage, not a complete key-management system:

~~~python
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

key = AESGCM.generate_key(bit_length=256)
aes = AESGCM(key)

nonce = os.urandom(12)  # 96 bits; must not repeat under the same key.
plaintext = "Data to protect".encode("utf-8")
aad = b"format=v1"

ciphertext_and_tag = aes.encrypt(nonce, plaintext, aad)
restored = aes.decrypt(nonce, ciphertext_and_tag, aad)
assert restored == plaintext
~~~

If ciphertext, nonce, or AAD is modified so verification fails, **decrypt** will not return plaintext; the library raises an authentication error. Production systems must store/transmit nonces and AAD cleanly, protect and rotate keys, enforce access control, respect per-key message limits, and never log keys or commit them to source code or URLs.

**Never hardcode a static key in application code** merely to decrypt after restarts. Use dedicated key storage/management such as a KMS, environment secret store, or appropriate infrastructure matching system scale and threat model.

### 5.5. Asymmetric Encryption and Key Distribution

Public-key cryptography uses a **public key** and a **private key** whose operations are defined by the algorithm. Public-key mechanisms can support **key exchange/establishment**, **session-key encryption**, or **digital signatures**, though not every public-key algorithm supports all three.

In practice, systems usually employ a **hybrid model**:

1. Two parties use a secure key-establishment mechanism to obtain a shared secret or session key.
2. Bulk data is protected via symmetric AEAD using the session key.
3. The protocol manages identities, record sequence numbers, key lifetimes, and replay risks.

**TLS** is widely used in HTTPS to protect data **in transit** and authenticate endpoints per certificates, configuration, and handshake parameters. TLS does not automatically keep data encrypted after the server receives and saves it to disk. **Encryption at rest** and **end-to-end encryption** are distinct security goals beyond HTTPS alone.

### 5.6. Digital Signatures Are Not Encryption

**Digital signatures** let the holder of a **private key sign** a message; anyone with the **public key verifies** the signature and content mathematically. This verifies content integrity and that the signature came from the matching private key, yet **does not hide message content**. Tying a signature to a specific identity still requires a trustworthy way to authenticate that the public key belongs to that entity (e.g., PKI certificates or an authenticated key-distribution channel).

Thus, **confidentiality**, **integrity**, **source authentication**, and **replay protection** are related requirements that do not substitute for one another. Applications must select mechanisms matching each requirement.

## 6. Hashing: Producing Digests for Lookup and Verification

### 6.1. What Is a Hash Function?

A hash function maps an input of arbitrary length to an output within a fixed-size domain. For a **cryptographic hash function** like SHA-256, the output is called a **digest**; SHA-256 outputs 256 bits = 32 bytes, whether the input is one character or gigabytes.

~~~python
import hashlib

data = "Computer science".encode("utf-8")
digest = hashlib.sha256(data).hexdigest()
print(digest)  # 64 hex characters representing 32 digest bytes.

assert hashlib.sha256(data).digest() == hashlib.sha256(data).digest()
assert hashlib.sha256(data).digest() != hashlib.sha256(
    "Computer science!".encode("utf-8")
).digest()
~~~

Hash functions are **deterministic**: identical byte sequences yield identical digests under the same algorithm. Changing one byte produces a markedly different digest, though security must never be defined merely by "seeing the digest change a lot." To hash semantically identical data consistently, inputs must be normalized and serialized identically; JSON objects differing only in key order or whitespace yield different digests for the same logical data.

### 6.2. Hash Tables vs. Cryptographic Hashes

A **hash table** uses a hash function to map keys into storage buckets for fast average lookup, insertion, and deletion. Priorities are key distribution, collision handling, and speed; lookup hashes need not offer strong cryptographic security.

**Cryptographic hash functions** are designed so finding an input matching a known digest or finding two colliding inputs is computationally infeasible under stated security bounds and assumptions:

- **Preimage resistance:** infeasible to find `x` given only `h(x) = y`.
- **Second-preimage resistance:** given `x`, infeasible to find `x′ ≠ x` with the same digest.
- **Collision resistance:** infeasible to find any two distinct inputs `x` and `x′` producing the same digest.

No fixed-output hash function can guarantee **zero collisions** when the input space exceeds the digest space: by the pigeonhole principle, collisions **must exist**. Security relies on collisions being **infeasible to find**, not mathematically impossible.

For an n-bit digest modeled as uniformly random outputs, finding an input matching a specific digest typically takes around **2^n** trials; finding **any colliding pair** takes around **2^(n/2)** trials due to the birthday effect. This is an ideal intuition, not an exact runtime guarantee or substitute for per-algorithm cryptanalysis.

### 6.3. Common Applications of Hashing

| Purpose | How Hashing Helps | Limit to Keep in Mind |
| --- | --- | --- |
| Fast lookup | Locates bucket in hash table | Collisions must be resolved; offers no security proof |
| Detecting file changes | Compares before/after digests | Must trust the reference digest and algorithm |
| Content-addressed IDs | Uses digest as content identifier | Identical bytes give identical IDs; different bytes are not mathematically guaranteed distinct |
| Deduplication | Compares digests to spot candidate duplicates | If certainty is mandatory, compare raw bytes or apply trust policy |
| Merkle trees | Hashes chunks and builds tree upward | Needs trusted Merkle root; hashing alone proves no authorship |
| Digital signatures | Usually signs a digest derived from message per signature scheme | SHA-256 itself is not a signature |
| HMAC | Combines hash with secret key for message authentication | Keys and protocol must be managed properly |
| Passwords | Uses dedicated salted, high-cost password hashing | Raw SHA-256 is unsuitable for storing passwords |

### 6.4. Hashing Does Not Automatically Authenticate Origin

Suppose a vendor publishes the SHA-256 digest of an installer. After downloading, a user computes SHA-256 and compares it to the reference digest. If they match and the algorithm remains sound under that model, this gives strong evidence that the downloaded bytes match the reference file.

However, if an attacker can **replace both the file and the published digest**, the comparison still matches without catching tampering. To **authenticate origin**, you need a trusted digest channel, digital signature, or keyed mechanism. Hashing verifies **content correspondence**, while trust in **who published the content** must come from another mechanism.

### 6.5. Hash, Checksum, and CRC

Simple **checksums** and **CRCs** detect accidental corruption during transit or storage; they are fast and effective for modeled random errors. However, they are **not designed to resist deliberate tampering**, since an attacker can simply recompute the checksum/CRC.

Cryptographic hashes like SHA-256 provide much stronger collision and preimage resistance, yet **unkeyed hashes still do not authenticate senders**. Against active adversaries, use HMAC, AEAD, or digital signatures as required.

## 7. HMAC, Digital Signatures, and Password Hashing: Hash-Related Yet Distinct Roles

### 7.1. HMAC Authenticates Messages Between Key-Sharing Parties

**HMAC (hash-based message authentication code)** combines a cryptographic hash with a **shared secret key** to produce an authentication tag. Parties holding the key can create and verify tags; anyone lacking the key cannot feasibly forge a valid tag when algorithm and key management are sound.

~~~python
import hashlib
import hmac
import secrets

shared_key = secrets.token_bytes(32)
message = b"order=123&status=paid"

tag = hmac.new(shared_key, message, hashlib.sha256).digest()
valid = hmac.compare_digest(
    tag,
    hmac.new(shared_key, message, hashlib.sha256).digest()
)
assert valid
~~~

`compare_digest` helps prevent timing side-channel leaks during tag comparison in relevant contexts. HMAC protects **integrity and authentication between parties sharing the key**, yet **does not encrypt content** and does not automatically handle authorization, ordering, freshness, or replay protection. Because both sides share the same key, an HMAC tag also does not prove to a third party which of the two sides created it.

**HMAC vs. digital signatures:** digital signatures use a secret private key to sign and a public key to verify; verifiers need not hold any secret. With HMAC, anyone able to verify must share the secret key, yielding different distribution and non-repudiation models.

### 7.2. Why Not Hash Passwords with Plain SHA-256?

User-chosen passwords typically have **low entropy** compared to random 256-bit keys: attackers can test common strings and dictionary variants. SHA-256 is engineered to run fast, so storing bare SHA-256 password hashes lets attackers test huge numbers of guesses cheaply if the digest database leaks.

The solution is **password hashing / password-based key derivation** with:

1. **Unique random salt per password:** prevents two users with the same password from sharing identical hash records and defeats precomputed lookup tables.
2. **Controlled computational cost:** makes each guess substantially more expensive than a fast SHA-256 call.
3. **Memory-hardness where possible:** makes massive parallel guessing on specialized hardware memory-expensive; e.g., **Argon2id**.
4. **Explicit parameters and record format:** stores salt, algorithm version/cost parameters, and output in a library-supported format enabling future upgrades.

Example using an application-level Argon2id library (API and installation depend on the package):

~~~python
# Example with argon2-cffi (third-party library).
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

hasher = PasswordHasher()
stored = hasher.hash("a user-supplied password")

assert hasher.verify(stored, "a user-supplied password")
try:
    hasher.verify(stored, "wrong password")
except VerifyMismatchError:
    print("Password mismatch")
~~~

This illustrates the **verification API**, not putting real passwords in source code. Real systems obtain passwords through secure input channels, use maintained libraries, tune cost parameters for target hardware and login load, enforce rate limits, support secure recovery, and never log passwords.

**Salt is not a secret key.** It is normally stored openly alongside the password hash record. It does not turn a weak password into a strong one; its main job is breaking hash equality and defeating precomputed tables. A **pepper**, if used, is a separate secret managed outside the database; designs using peppers must handle secret storage and rotation.

### 7.3. Password Hashing Is Not Password Encryption

Login systems generally need to **verify the user knows the password**, not read back the original password. Storing a password hash and calling `verify` fits that goal. If passwords were encrypted for bulk decryption, leaking the key would expose every user's password unnecessarily.

Some problems genuinely require retrieving a secret for later use (e.g., third-party service credentials provided by a user). In that case, the system needs **encryption with protected keys**, access controls, and key lifecycle management; hashing cannot work because hashes cannot recover inputs. This distinction flows directly from **business requirements**.

## 8. A Practical Data Flow: From Objects to Protected Bytes

Consider a system receiving a **support ticket** containing ticket ID, title, and Vietnamese body text. The server must send the record securely, store it, and later verify it was not accidentally altered.

### 8.1. How Might the Layers Be Organized?

~~~mermaid
flowchart TD
    A["Support ticket object"] --> B["Serialize JSON with defined schema"]
    B --> C["Encode UTF-8"]
    C --> D["Optional: lossless compress when safe and useful"]
    D --> E["Authenticated encryption AEAD"]
    E --> F["Store or transmit ciphertext + nonce + metadata"]
    F --> G["Verify tag, then decrypt"]
    G --> H["Optional: bounded decompression"]
    H --> I["Decode UTF-8, parse JSON, validate schema"]
~~~

Such a pipeline requires **explicit packet/record format design**. The receiver must know the version, chosen algorithms, whether compression is used, how to obtain nonce and AAD, maximum sizes, where to look up keys, and how to reject invalid inputs. Sensitive metadata should be encrypted if confidentiality requires it; public metadata affecting semantics should be **authenticated via AAD or protocol mechanisms**.

An essential rule: **never process decrypted output before verifying ciphertext authentication** when using AEAD. Check authentication tags and handle library errors; data coming from outside must still undergo schema and business-rule validation after decryption.

### 8.2. Illustrative Example: Encoding → Compression → Hash

Example using only the Python standard library. This flow has **no encryption**; hashing only verifies whether stored/received bytes match a trusted reference content:

~~~python
import base64
import gzip
import hashlib
import json

record = {"id": "T-100", "title": "Yêu cầu hỗ trợ", "closed": False}

# 1. Serialize object to JSON text, then encode as UTF-8.
json_text = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
plain_bytes = json_text.encode("utf-8")

# 2. Lossless compression.
packed = gzip.compress(plain_bytes, mtime=0)

# 3. Hash compressed bytes to identify exact representation.
digest = hashlib.sha256(packed).hexdigest()

# 4. Base64-encode compressed bytes for demo transport over text channel.
transport_text = base64.b64encode(packed).decode("ascii")

# 5. Reverse at receiver.
received_packed = base64.b64decode(transport_text)
assert hashlib.sha256(received_packed).hexdigest() == digest
received_bytes = gzip.decompress(received_packed)
restored = json.loads(received_bytes.decode("utf-8"))
assert restored == record
~~~

Inspecting the variables clarifies the layers: **record** is the meaningful object, **plain_bytes** is the UTF-8 representation, **packed** is the compressed representation, **digest** is the 256-bit summary shown in hex, and **transport_text** is the Base64 representation. Each step plays a distinct role.

This example has deliberate limitations:

- Digest is computed over compressed bytes, so it compares **the exact compressed representation**. Two different compressors can restore the same text yet produce different digests.
- SHA-256 is unkeyed, so it can only check against a digest **from a trusted source**. An attacker swapping both payload and digest passes this check.
- Base64 hides nothing; an adversary can decode and decompress it.
- Real applications must limit both pre- and post-decompression sizes on incoming data to prevent resource exhaustion.

### 8.3. When Encryption Is Needed, Where Does It Go?

If the requirement is protecting the support ticket at rest or in transit, add **AEAD after compression (once side-channel risks are checked)** and before transmission/storage. On receipt, **authenticate and decrypt first**, then decompress and parse.

When using HTTPS from browser to server, TLS already protects the channel assuming valid certificates and settings; the application does not necessarily need to implement AES manually over HTTP payloads. Conversely, when **encryption at rest** or **end-to-end encryption** (where intermediate servers cannot read plaintext) is required, key boundaries and authorized decryptors must be defined. Never invent custom cryptographic protocols when standard protocols or services satisfy the requirement.

## 9. Selection Criteria by Problem and Cost

### 9.1. Start from What Must Be Guaranteed

| Requirement | Appropriate Approach | What Is Not Solved by That Alone |
| --- | --- | --- |
| Send Vietnamese accurately between two systems | Suitable normalization, UTF-8, schema | No confidentiality, no tamper resistance |
| Pass bytes inside a text-only field | Base64/Base64URL per channel spec | No size reduction, no secrecy |
| Save space on backups or transfers | Lossless compression suited to data | No secrecy or origin authentication |
| Shrink images/video with acceptable quality | Lossy compression, quality evaluation | Cannot restore discarded information |
| Keep content secret and detect ciphertext tampering | AEAD with proper key/nonce | No automatic business auth or replay prevention |
| Verify file has exact bytes as reference | SHA-256 against trusted reference digest | Does not prove origin if digest can be swapped |
| Authenticate message between parties sharing secret | HMAC | Does not hide content or prove to third parties who signed |
| Prove message was signed by matching private key | Digital signature and authenticated public key | Does not hide message content |
| Verify user password without needing recovery | Argon2id or dedicated password hashing | Does not replace login policies or rate limiting |
| Fast in-memory key lookup | Hash table | No cryptographic guarantees just from using a hash |

### 9.2. Encoding Is Not "Security by Obscurity"

Certain transforms make data look unreadable: Base64, hex, Unicode escapes, swapping byte order, renaming fields, or compressing and renaming extensions. They **provide zero cryptographic confidentiality**, because decoding rules are public and no secret key protects them. "Security by assuming outsiders don't know your transform" breaks quickly once software, formats, or traffic are observed.

True confidentiality requires modern encryption, publicly scrutinized algorithms and protocols, and **protected keys**. Making the algorithm public is normal in sound cryptographic design; what stays secret are keys and model-specified secrets.

### 9.3. Estimating Processing Cost

For an n-byte message, **sequential reading/writing, hashing, or transforming all data** typically takes time at least proportional to n; exact algorithm cost depends on format and implementation. Computing SHA-256 on large files can stream in chunks using a small buffer rather than loading the entire file into RAM.

Compression uses more CPU than sending raw bytes, yet can reduce total latency over slow links. On fast links with busy CPUs, aggressive compression can slow down the system. Sound choices measure **total processing time, transfer time, size, memory usage, and latency**; compressed size alone is insufficient.

With encryption, performance is not just AES/ChaCha throughput — it also involves **nonces, keys, packet framing, error handling, authentication, and key loss handling**. A very fast implementation that reuses nonces or logs keys is broken.

## 10. Applications to Operating Systems, Networks, and Databases

### 10.1. Visiting a Web Page

Suppose a browser sends an HTTPS request to a server and receives JSON:

1. **Application:** server builds an object and serializes it to JSON text per schema.
2. **Representation:** JSON bytes are normally sent in UTF-8 per format/protocol standards.
3. **Compression (if applied):** server may send compressed content via **Content-Encoding** when both sides support it and compression is safe/beneficial.
4. **Transport protection:** TLS protects application data over HTTPS. Along the path, unauthorized intermediaries cannot read application content, though some connection metadata may remain observable.
5. **Receiver:** browser/protocol decrypts, decompresses per spec, then parses JSON and validates application data.

**Content-Type** states the media type, whereas **Content-Encoding** states HTTP-layer encoding like `gzip` or `br`; they are different concepts. Never infer file type solely from file extensions or sender labels while skipping inspection of actual bytes.

### 10.2. Storing Data in a Database

An accented string may live as Unicode in application code and be stored by a database under system-defined encoding and collation. **Collation** governs string comparison and sorting; it differs from the byte encoding mapping characters to bytes.

If hashing content to detect duplicates, decide whether to **hash raw bytes**, **hash normalized strings**, or **hash a canonical serialized object**. Those three choices answer three different questions:

- Hashing raw bytes: are two files byte-for-byte identical?
- Hashing normalized text: are two strings equivalent under a specific Unicode normalization rule?
- Hashing a canonicalized object: do two values share the same canonical representation?

When using digests as verification keys or signature inputs, you cannot casually change normalization rules between sender and receiver. When two sides hash different bytes, verification fails even when objects look identical.

### 10.3. Downloading Files and Verifying Release Origin

A software distribution system may publish **the file**, **SHA-256 digest**, **digital signature**, and **public key / key verification mechanism**. The receiver workflow can look like:

~~~mermaid
flowchart TD
    A["Download file and accompanying metadata"] --> B["Compute SHA-256 over file bytes"]
    B --> C{"Matches reference digest?"}
    C -->|"No"| D["Data mismatch: reject"]
    C -->|"Yes"| E["Verify signature or trusted digest source"]
    E --> F{"Verification valid?"}
    F -->|"No"| G["Untrusted origin"]
    F -->|"Yes"| H["Basis to trust published content"]
~~~

If a signature covers a **manifest** listing filename, size, and digest, verify the manifest properly and bind the matching filename/file. If the digest simply sits on the same unauthenticated download page, an attacker controlling the page can swap both digest and file. Also remember: authentic provenance does not automatically prove a file is **functionally safe**; that is a separate software auditing concern.

### 10.4. Backup and Recovery

Backups can combine:

- **Lossless compression** to save storage space.
- **Authenticated encryption** to keep data private and detect unauthorized modification.
- **Digests or Merkle trees** to detect blocks differing from trusted references and verify data.
- **Format versioning and restore drills** so decompression/decryption tools can still read archives later.

Backup integrity only matters if **data can be restored accurately and completely**. A compact compressed archive, matching digest, or saved ciphertext never replaces controlled restoration tests. Storing the decryption key solely alongside the lost data can render every backup useless.

## 11. A Workflow for Choosing Methods and Writing Specifications

For data to be stored or transmitted, draft a concise specification using this template:

| Question | Decision Needed |
| --- | --- |
| What is the original information? | String, number, record, image, audio, key, password... |
| To what level must it be recovered? | Exact original bytes, equivalent semantic value, or lossy tolerance |
| How do both sides understand each other? | Encoding, schema, version, and serialization rules |
| What are the resource limits? | Size, latency, CPU, RAM, disk/network I/O |
| Who may read or modify the data? | Threat model, access control, confidentiality needs |
| Which properties must be protected? | Confidentiality, integrity, origin authentication, replay protection |
| How are keys provisioned and rotated? | Secret store, key lifecycle, revocation, recovery |
| How are modifications detected? | Trusted reference digest, HMAC, AEAD, digital signature |
| How are errors handled? | Invalid decode, oversized decompression, invalid tag, unsupported version |

Example specification for an **internal log file**:

> Log files are generated in UTF-8, consisting of JSON lines following schema version 1. Data must be recoverable byte-for-byte; lossy compression is forbidden. Archives are losslessly compressed when beneficial, then protected by authenticated encryption using keys from the key management system. Restored blocks must pass authentication verification, enforced decompression size limits, and UTF-8 and schema validation. Decryption keys are restricted to authorized services; all decryption or schema errors are logged per policy without exposing secrets in logs.

Such a specification need not spell out internal cipher math. It must state **inputs/outputs, correctness criteria, trust boundaries, recoverability, and error behavior**. This links "Information and Representation" with computational thinking and program design.

## 12. Hands-On Labs: Observing the Four Transformations Yourself

### Lab 1 — Encoding and Size

Write a program taking three strings: `"ABC"`, `"Chào"`, and a string containing combining diacritics. For each string, print:

1. Element count in the Python string.
2. UTF-8 byte count.
3. Hex representation of bytes.
4. Base64 string.
5. Decoded result and equality check against original string.

**Questions:** why can UTF-8 byte count and Python string length differ? Why is Base64 longer than raw bytes? Are two identical-looking strings guaranteed to share the same digest?

### Lab 2 — Lossless, Lossy, and Incompressible Data

Create three datasets: a repetitive text passage, a randomly generated byte string, and an existing JPEG image. Apply a suitable lossless compressor and measure sizes before/after; for text, verify decompressed bytes match pre-compression bytes.

**Questions:** which dataset compresses best and why? For random bytes, why can size increase? Converting a JPEG image into a lossless format — does that restore details already discarded by JPEG?

**Completion criteria:** include a measurement table, commentary on compression ratios, and post-decompression integrity verification. Do not generalize from a single file to all data types.

### Lab 3 — Hash of Same Meaning vs. Different Representations

Create two JSON objects with identical fields and values in different key orders. Serialize with defaults to compute SHA-256 on each UTF-8 byte output; then apply **a unified canonical serialization rule** (such as sorted keys and deterministic separators within lab scope).

**Questions:** when do digests match? Why can't a digest of an arbitrary JSON string serve as a "semantic content ID" without an agreed canonicalization rule? Is simple key sorting enough for canonical JSON across all numeric types and Unicode?

**Hint:** sorting keys and stripping whitespace solves **some** differences in an exercise context, whereas full cross-language canonical JSON involves subtleties around numbers, Unicode, and normalization rules; pick an established standard if used for signatures.

### Lab 4 — Hashing and Trustworthiness of Reference Sources

Simulate downloading a file alongside a reference digest.

1. Compute SHA-256 before modifying data.
2. Alter one byte and check the new digest.
3. Suppose an attacker alters both file and reference digest: does the comparison catch it?
4. Propose a trusted channel or digital signature to protect the reference digest.

**Completion criteria:** distinguish **verifying matching bytes** from **verifying who published the file**. Never conclude "having a hash makes it completely secure."

### Lab 5 — Confidentiality, Integrity, and Replay Protection

Suppose a system receives payment requests from clients. Propose mechanisms for these requirements:

- Prevent intermediaries from reading payload contents in transit.
- Detect unauthorized message modification.
- Know the sender is authenticated and authorized for the operation.
- Avoid recording two transactions if the same request is resent due to a dropped response.

**Hint:** HTTPS/TLS protects the transport channel; user authentication and authorization operate at the application layer; idempotency keys, transactions, and data constraints prevent duplicate records. Bare AES, Base64, or SHA-256 alone cannot satisfy all of these.

## 13. Self-Check Questions and Explained Answers

**1. A string is Base64-encoded and sent via email. Is it secure?**  
No. Base64 is a publicly reversible encoding. If content requires secrecy, use proper encryption and key management.

**2. Why can't gzip always shrink every file?**  
Because under lossless decompression, there are not enough bit strings shorter than n bits to represent all n-bit sequences uniquely. Adding metadata can even make some inputs longer.

**3. Is ZIP necessarily encrypted security?**  
No. ZIP is an archive container supporting compression; some ZIP creation tools support encryption depending on format and options. You must verify **which encryption mechanism is actually enabled** and whether it is secure.

**4. To what extent do JPEG and PNG restore input images?**  
Common JPEG is lossy compression, so it generally cannot restore exact pre-compression pixels. Standard PNG preserves pixels losslessly relative to the pixel data fed into the PNG encoder, yet cannot recover prior edits or color losses.

**5. Why shouldn't you compress ciphertext after AES-GCM?**  
Good cryptographic ciphertext lacks repeating patterns usable by general compressors; further compression saves little or nothing and adds overhead. Compressing before encryption must be evaluated for length-leakage side channels on sensitive data.

**6. Does a SHA-256 value tell you which publisher released a file?**  
Not by itself. It summarizes byte content; trusting origin requires obtaining the reference digest over a trusted channel or verifying a digital signature with an authenticated public key.

**7. Can a hash be decoded like Base64?**  
There is no general unhashing inverse to uniquely recover inputs, because many inputs map to the same fixed-length digest. For weak inputs like common passwords, attackers can still **guess and hash-check**, necessitating dedicated password hashing.

**8. Why is raw SHA-256 insufficient for storing passwords?**  
It runs fast, aiding massive offline password-guessing attacks. Unique salts and slow/memory-hard algorithms like Argon2id with appropriate parameters are required.

**9. How do HMAC and digital signatures differ?**  
HMAC requires a shared secret key to create and verify tags; digital signatures use a private key to sign and a public key to verify. Neither hides message content like encryption.

**10. Can the same AES-GCM nonce be used to encrypt two messages under the same key?**  
No. Nonce reuse under the same key can severely compromise security. Nonces are typically public, yet must obey uniqueness/generation rules.

**11. For the same JSON record, why might two digests differ?**  
Because hashing operates on bytes. Field order, whitespace, number formatting, Unicode forms, and text encoding can alter bytes; value-level comparison requires a shared canonical serialization rule.

**12. If an HTTP request is protected by TLS, does the server automatically know the user is authorized to transfer money?**  
No. TLS can authenticate the server and protect the channel per configuration; user authentication, authorization, and business checks must still be enforced at the application layer.

## 14. Common Design Mistakes and Fixes

| Mistake | Why It Is Wrong | Appropriate Fix |
| --- | --- | --- |
| Base64-encoding secrets and treating them as confidential | No key; anyone can decode | Modern encryption and key management |
| Hashing data and assuming no one can tamper with it | Adversaries can replace both data and hash | HMAC/AEAD/signatures or trusted digest channel |
| Rolling repeating-key XOR to "encrypt" | Leaks structure and lacks modern cryptographic guarantees | Use AEAD from vetted libraries |
| Reusing AES-GCM nonces under one key | Can break confidentiality and integrity | Enforce unique nonces and per-key limits |
| Unsalted SHA-256 for passwords | Exposes identical passwords and invites dictionary attacks | Argon2id/scrypt/PBKDF2 properly configured with per-user salts |
| Trusting checksum/CRC against deliberate tampering | CRCs are unkeyed and easily recomputed | MAC, AEAD, or digital signatures |
| Compressing before encryption while ignoring length leaks | Can create side channels for secrets | Review threat model; disable/isolate compression when needed |
| Decompressing untrusted input without limits | Small payloads can expand massively | Cap output size, nesting depth, CPU, and time |
| Decoding data and trusting it immediately | Valid encoding does not imply valid business logic | Parse, validate schema, and enforce authorization |
| Losing backup encryption keys | Data remains intact yet unrecoverable | Key backup, rotation, and recovery procedures |
| Using MD5/SHA-1 against adversarial collisions | Known collision attacks make them unsuitable | Choose accepted modern cryptographic hashes like SHA-256 |

## 15. Conclusion: Four Questions to Pick the Right Tool

When designing information processing, ask yourself:

1. **How must two systems interpret the data identically?** → Choose representation, encoding, schema, and decoding rules.
2. **Can size be reduced while keeping required quality?** → Choose lossless or lossy compression, measure ratio and costs; guard against dangerous decompression.
3. **Who is allowed to view or modify the information?** → Choose authenticated encryption, key management, and suitable authentication/authorization models.
4. **How do we identify content and verify changes or provenance?** → Use hashes, HMAC, digital signatures, or other verification tailored to requirements; never conflate goals.

These four technique families appear together across disk storage, APIs, browsers, databases, distributed systems, and security engineering. Understanding **what each transformation preserves, what it discards, what assumptions it requires, and how correctness is verified** enables learners to build programs with accurate data, efficient transport, and sound protection for real-world problems.
