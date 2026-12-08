# Data Error Detection, Integrity Checking, and Limitations of Checksums

A downloaded image file may open with a few corrupted pixels; a network packet may be altered in transit; a backup may no longer match the original data. At the computer level, images, text, and databases are ultimately represented as **bits** and **bytes**. When bits change unintentionally, programs need to know whether the data remains intact or has been corrupted.

A common approach computes a **check value** from data when sending or saving, then recomputes it upon receiving or reading. If the two values differ, the data no longer matches the check value. However, matching values **do not prove with absolute certainty** that the data did not change: distinct inputs can produce the same checksum. In particular, ordinary checksums cannot defend against someone deliberately modifying both the content and the check value.

This lesson belongs to the **Information and Representation** chapter, connecting binary representation, bitwise operations, verification logic, algorithms, and probability with how data travels over networks, gets written to files, lives in databases, and serves real applications.

## 1. Lesson Objectives and Problem Context

After this lesson, learners can:

1. Describe the differences between **semantically correct data**, **syntactically valid data**, and **data intact relative to a reference**.
2. Compute parity bits and modulo addition checksums by hand on a byte example.
3. Explain the principle of CRC and why CRC detects many transmission errors well yet cannot serve as a security signature.
4. Compare checksums, CRC, cryptographic hashes, HMAC, and digital signatures by purpose and fault model.
5. Design a file or message integrity verification workflow, specifying the provenance and trustworthiness of reference values.
6. Recognize limitations: collisions, undetected errors, deliberate tampering, errors occurring before checksum creation, and data re-processing issues.

### 1.1. Where Can Errors Arise?

~~~text
Source data
    |
    v
[Encode, packetize, compute check value]
    |
    v
[RAM / cache / network / storage device]
    |                 bit errors, data loss,
    |                 truncated writes, miswrites, or unintended edits can occur
    v
[Receive, read, or reassemble data]
    |
    v
[Recompute check value and compare]
    |
    +---- Mismatch ------> Detect anomaly, reject,
    |                      retransmit, or recover from another copy
    |
    +---- Match ---------> Proceed per trust level
                           and other required checks
~~~

Causes can include line noise, storage block corruption, write bugs, software bugs, dropped connections mid-transfer, or deliberate tampering. Not every error is a "single bit flip": a file can be truncated, blocks reordered, data mis-encoded/mis-decoded, or an application may write bad values and compute a valid checksum over them.

### 1.2. Three Questions That Must Be Separated

| Question | Example | Appropriate Check |
| --- | --- | --- |
| **Structurally valid?** | Does a JSON message obey syntax and schema? | Parsing, schema, types, value ranges |
| **Intact relative to reference?** | Do the bytes of a downloaded file match previously checked content? | Checksum, CRC, hash, and a trusted reference source |
| **Business-correct and trustworthy provenance?** | Was the transfer amount approved by an authorized user? | Business rules, authentication, authorization, MAC/digital signature, audit logs |

JSON can be well-formed yet hold the wrong payment amount. A modified file can still pass a weak checksum via collision. A file whose SHA-256 matches a hash provided by an attacker still has unverified publisher origin. **Never substitute integrity checks for business validation or origin authentication.**

## 2. What Is a Checksum? Generation and Verification Model

A **checksum** in the broad sense is a check value computed from a data block by a deterministic rule. In systems usage, it often refers to short values like byte sums, one's-complement sums, or CRCs; cryptographic hashes are a distinct family typically used for stronger integrity checks.

Let original data be \(D\) and the algorithm be \(f\). The sender or storage system computes:

\[
c = f(D).
\]

The receiver gets data \(D'\) and reference value \(c\), then checks:

\[
f(D') \stackrel{?}{=} c.
\]

- **If different:** there is a mismatch between received data and the reference value. Assuming the reference was preserved properly and algorithm/parameters match, the data changed.
- **If equal:** the check **detected no error**; this is not absolute proof that \(D'=D\), since collisions \(f(D_1)=f(D_2)\) with \(D_1\ne D_2\) can exist.

A tiny example:

~~~text
Sent data:         41 42 43  (hex, three bytes of "ABC")
Check value:       computed from 41 42 43
Received data:     41 42 44  (last byte changed)
Recomputed value:  computed from 41 42 44
Result:            mismatch reported as anomaly
~~~

**The reference value must bind to the exact bytes and version of the data.** If the sender hashes before compression while the receiver hashes compressed data, values differ even with zero transmission error. If characters are normalized, line endings changed, or fields reordered, both sides must agree whether to verify *raw bytes* or data transformed under canonical rules.

### 2.1. Why Can't a Short Checksum Detect Every Error?

Suppose infinitely many input byte strings exist, while a checksum is only \(k\) bits long. Then there are at most \(2^k\) distinct checksum values. By the **pigeonhole principle**, at least two distinct inputs must share the same checksum.

For instance, an 8-bit checksum represents only 256 values from 0 to 255. There are already \(256^3\) three-byte messages—far more than 256. Hence **collisions are unavoidable**, no matter how clever an 8-bit algorithm is.

Checksum length and algorithmic structure govern which error classes can be detected. Looking solely at bit count does not reveal which error patterns are guaranteed caught, especially when data or error patterns are non-random.

## 3. Parity Bit: The Simplest Error Detection

A **parity bit** is appended to a bit group so the total count of 1 bits obeys a convention:

- **Even parity:** total 1 bits, including the parity bit, must be even.
- **Odd parity:** total 1 bits, including the parity bit, must be odd.

Consider 7 data bits:

~~~text
Data:                   1 0 1 1 0 0 1
Count of 1 bits:        4 (even)
Even parity bit:        0
Message with parity:    1 0 1 1 0 0 1 | 0
~~~

If **one bit** flips during transmission, parity changes and the check detects an anomaly. If **two bits** flip together, parity remains unchanged and a single parity bit misses it. Likewise, any even number of bit flips escapes this check.

Expressed via XOR:

\[
p=b_1\oplus b_2\oplus \cdots \oplus b_n
\]

for even parity, where XOR yields 1 for an odd count of 1 bits. The receiver XORs all data bits and the parity bit; the result should be 0. This shows parity tests one very narrow property: **evenness/oddness of the 1-bit count**, storing no information about where an error occurred.

| Event | Detected by even parity? |
| --- | --- |
| Zero bits flipped | No error reported |
| Exactly one bit flipped | Yes |
| Exactly two bits flipped | No |
| Exactly three bits flipped | Yes |
| Bytes swapped while total 1-bit count stays unchanged | No |

Parity illustrates **error detection**, yet one parity bit cannot tell which bit failed in order to fix it. Error-correcting codes like **Hamming codes** add multiple structured check bits to locate and, within design limits, correct certain errors. Error detection and error correction are distinct capabilities.

## 4. Byte-Addition Checksum: Intuitive Yet Collision-Prone

A basic checksum sums all byte values and takes the remainder modulo \(256\):

\[
c=\left(\sum_{i=1}^{n}b_i\right)\bmod 256,
\qquad b_i\in\{0,\ldots,255\}.
\]

The result fits in 8 bits. For ASCII `"ABC"`, the three bytes are 65, 66, 67:

\[
c=(65+66+67)\bmod256=198=\mathrm{C6}_{16}.
\]

If the third byte rises from 67 to 68, the checksum becomes 199 and the change is caught. However, two changes can **cancel out**:

~~~text
Original data:       "ABC"  -> 65 + 66 + 67 = 198
Altered data:        "@CC"  -> 64 + 67 + 67 = 198
Checksum mod 256:     198                     198
Conclusion:          different data, identical checksum
~~~

**Reordering bytes** leaves the sum unchanged too: `"ABC"` and `"CBA"` share the same additive checksum. Any increase by a multiple of 256 also leaves the modulo remainder unchanged.

### 4.1. 8-Bit Checksum Function in Python

~~~python
def checksum8(data: bytes) -> int:
    return sum(data) % 256


original = b"ABC"
changed = b"@CC"

assert original != changed
assert checksum8(original) == 198
assert checksum8(changed) == 198
assert checksum8(original) == checksum8(changed)
~~~

This shows a check can **execute the algorithm flawlessly** yet **fail to catch a specific data corruption**. Whenever selecting a checksum, ask: which error patterns must be caught, and what guarantees or miss probabilities does the algorithm have?

### 4.2. Variants and Caveats

Simple addition can extend to summing 16-bit words, folding carries, or using **one's-complement sums**. Internet protocol checksums, such as TCP's 16-bit checksum, follow specific designs and rules; **never equate** them with the modulo-256 byte sum above. Such sums are fast to compute but offer no protection against malicious tampering.

Depending on the algorithm, handling trailing odd bytes, endianness, initial values, complementation, and checksum field placement can differ. If two sides compute differently, identical data yields different results. Thus, **algorithm names and full parameters belong in the communication contract**, never just "use checksum."

## 5. CRC: Error Detection via Bitwise Polynomial Division

**Cyclic Redundancy Check (CRC)** is a family of error-checking codes engineered to catch common bit error patterns in communication and storage efficiently. Rather than merely adding bytes, CRC treats a bit sequence as coefficients of a polynomial over \(\mathrm{GF}(2)\), performing polynomial division where addition and subtraction both correspond to **XOR**.

### 5.1. Mathematical Idea

Let the binary message \(M\) be represented by polynomial \(M(x)\) and generator polynomial \(G(x)\) have degree \(r\). The sender multiplies \(M(x)\) by \(x^r\) (appending \(r\) zero bits), divides by \(G(x)\), and takes remainder \(R(x)\) of degree below \(r\). The transmitted frame is:

\[
C(x)=M(x)x^r+R(x).
\]

Because addition and subtraction coincide in \(\mathrm{GF}(2)\), \(C(x)\) is divisible by \(G(x)\). The receiver runs the CRC check on the received sequence: a remainder differing from expected signals an error. In this basic variant, valid sequences yield remainder 0. Real CRCs often add initialization rules and final XOR masks, so use the exact variant specification.

### 5.2. Manual Example with 3-Bit CRC

Let message be **1101** and generator polynomial in bits be **1011** (representing \(x^3+x+1\)), so \(r=3\).

~~~text
Message:                 1101
Append three 0 bits:     1101000
Generator polynomial:    1011

XOR division of 1101000 by 1011:
  final remainder:       001

Encoded frame:           1101 001
Check 1101001 / 1011:    remainder 000 -> no error detected
~~~

Verify this via binary XOR division, **without integer borrowing**. If one bit flips, the sequence typically ceases to be divisible by the generator, and CRC flags an error.

Notable properties:

- With a generator having a nonzero constant term, CRC structurally detects all single-bit errors in the message under the standard model.
- A suitable degree-\(r\) CRC can guarantee detection of **burst errors** (errors confined to a contiguous span of bits) up to length \(r\); additional guarantees depend on polynomial choice, frame length, and parameters.
- CRC cannot guarantee catching every arbitrary-length error pattern. Any error pattern corresponding to a polynomial divisible by \(G(x)\) leaves the check unchanged.
- Detection power depends on more than CRC bit width. **Generator polynomial, frame length, bit ordering, and implementation** all matter.

In practice, labels like CRC-16, CRC-32, and CRC-32C alone are insufficient without knowing the variant. Parameters to confirm include **polynomial**, **initial value**, **input/output bit reflection**, **final XOR**, and **covered byte range**.

### 5.3. CRC in Networking and Storage

For example, Ethernet uses a **Frame Check Sequence (FCS)** based on CRC-32 to detect many frame errors. When a check fails, the frame is usually discarded; retransmission, if needed, is handled by other system layers. CRCs are also used in various file formats and storage protocols.

In some systems, network-layer checksums and link-layer CRCs coexist. They have different scopes and goals: one check may cover a single-hop frame while another covers a higher-layer message. Never conclude application data is fully intact solely because one transport layer passed its check.

### 5.4. Security Weakness of CRC

CRC is a linear transform over bits in its standard model. Anyone able to modify data and the CRC field can recompute a valid CRC for the forged payload. Therefore, **CRC provides neither sender authentication nor tamper resistance**. CRC works well against random physical errors under appropriate engineering models, but cannot replace HMAC or digital signatures against active adversaries.

## 6. Cryptographic Hashes: Integrity Checks with Longer Digests

A **cryptographic hash** turns arbitrary-length data into a fixed-length value called a *digest*. For example, SHA-256 produces a 256-bit digest (32 bytes, usually printed as 64 hex characters).

Modern cryptographic hashes aim for these properties:

- **Deterministic:** identical byte sequences under the same algorithm produce identical digests.
- **Preimage resistance:** infeasible to deduce a matching input from a digest alone.
- **Second-preimage resistance:** given a specific input, infeasible to find another input with the same digest.
- **Collision resistance:** infeasible to find *any two* distinct inputs sharing the same digest.

**Infeasible to find does not mean mathematically impossible**; because digests are finite in length, collisions exist. For SHA-256, ideal collision resistance is commonly cited at around \(2^{128}\) work via the birthday bound; this characterizes computational difficulty, not absolute certainty, and does not apply uniformly to all hash algorithms.

### 6.1. Computing SHA-256 of a File

Instead of loading an entire large file into RAM, stream it in chunks:

~~~python
from hashlib import sha256

def sha256_file(path: str) -> str:
    digest = sha256()

    with open(path, "rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)

    return digest.hexdigest()
~~~

For the same byte contents, the output is independent of chunk boundaries when updating the hash. Chunked reading shrinks application memory footprint; it does not prevent the file from being modified **while being read**. To verify a consistent version, use snapshots or appropriate change-control mechanisms.

Comparing a downloaded file against a digest **received beforehand from a trusted source** strongly verifies that bytes did not alter unintentionally. However:

- Hashing does not check whether a file is **business-correct** or **malware-free**.
- If a publisher releases a broken file and computes SHA-256 over that broken file, the comparison still matches.
- If an attacker replaces both the file and the digest served over the same unauthenticated channel, the receiver can be fooled.
- Never use MD5 or SHA-1 where modern cryptographic collision resistance is required; they have known collision weaknesses.

### 6.2. Are Hashes and Checksums the Same?

Pragmatically, both yield a representative value for comparison. Yet **additive checksums/CRCs** primarily optimize catching specific random error models cheaply, whereas **cryptographic hashes** are built to resist deliberate collision or preimage attacks at higher computational cost.

Comparison table:

| Check | Strengths | Limitations to Remember | Typical Uses |
| --- | --- | --- | --- |
| 1-bit parity | Very simple; catches odd numbers of bit flips | Misses all even-bit flips | Illustrating error detection; simple hardware checks |
| Byte sum mod 256 | Fast to compute; compact | Misses byte swaps and canceling edits | Basic checks in low-stakes systems |
| Parameterized CRC | Efficiently catches many bit/burst errors | Has collisions; easily recomputed after edits | Network frames, certain storage blocks and formats |
| SHA-256 | Strong modern collision/preimage resistance | Digest does not authenticate author | Comparing file bytes against trusted digest |
| HMAC-SHA-256 | Verifies integrity and authenticates shared-key holder | Requires distributing, protecting, and managing keys | Authenticating messages between key-sharing parties |
| Digital signature | Verifies signature via public key; authenticates private-key holder | Requires public-key authentication, key management, and release processes | Software releases, signed documents |

No single row is "best" for every problem. Cost, fault model, source trust, and authentication needs dictate the choice.

## 7. Integrity Under Adversarial Conditions: MAC and Digital Signatures

Suppose a client receives a data payload and its SHA-256 from a server. If an adversary controls the channel and can alter both, seeing the two match **does not confirm** the data truly came from the intended server. This requires **authentication** or an authenticated digest distribution channel, not just random-error detection.

### 7.1. HMAC: Integrity Bound to a Secret Key

**HMAC (Hash-based Message Authentication Code)** combines a cryptographic hash with a secret key shared between parties. Only holders of the key can generate a valid MAC for a new message, assuming sound algorithms and key management.

~~~text
Sender                            Receiver
Message M                         Receives message M' and tag t
Secret key K                      Holds same secret key K
        |                                  |
        v                                  v
tag = HMAC(K, M)                   t' = HMAC(K, M')
        |                                  |
        +---- send M and tag ------------->+
                                           |
                                     compare t' with t
                                           |
                        Match: valid per key and received data
                        Mismatch: reject processing
~~~

Python standard library example:

~~~python
import hashlib
import hmac

# Demo key for learning only. Never hardcode real keys in source code.
secret_key = b"demo-key-for-example-only"
message = b"class=CS101&student=SV000123"

tag = hmac.new(secret_key, message, hashlib.sha256).digest()

assert hmac.compare_digest(
    tag, hmac.new(secret_key, message, hashlib.sha256).digest()
)

tampered = b"class=CS102&student=SV000123"
tampered_tag = hmac.new(secret_key, tampered, hashlib.sha256).digest()
assert not hmac.compare_digest(tag, tampered_tag)
~~~

In real systems, generate strong keys via cryptographically secure randomness, store keys in secret managers, restrict permissions, plan rotation/revocation, and never leak keys into logs or repositories. Compare MACs using constant-time APIs like **hmac.compare_digest** to curb timing side channels where applicable.

HMAC verifies a message came from **a party holding the same key** (or authorized by one); when two sides share the key, HMAC does not prove to a third party which of the two generated it. Nor does HMAC **automatically prevent replay** of an old valid message. Add sequence numbers, nonces, bounded timestamps, or used transaction IDs as required.

### 7.2. Digital Signatures: Verification with a Public Key

With digital signatures, the publisher keeps a **private key** to sign content (or a hash representation per scheme), while receivers use an **authenticated public key** to verify. Modern algorithms like Ed25519 support signatures; exact workflows must follow the chosen library and standard.

If an installer is properly signed, receivers can verify the content matches a valid signature and a trusted public key. Even so, if a receiver grabs a fake public key from a compromised source, verification can still be tricked. Protect **key provenance, trust chains, and revocation/update policies**, not just the math check.

**Key point:** Hash, HMAC, and digital signatures serve different goals. Hashing proves correspondence to a reference digest; HMAC and digital signatures bind verification to keys under appropriate trust models.

## 8. Error Detection vs. Error Correction and Data Recovery

Three capabilities are frequently lumped together:

1. **Detection:** knowing data shows a mismatch (checksum, CRC, or hash).
2. **Error correction:** using structured redundancy to deduce and fix errors within code bounds (e.g., Hamming codes, certain Reed–Solomon codes).
3. **Recovery:** retrieving data from replicas, backups, parity blocks, or retransmission requests; this is a system-level workflow.

A bare checksum usually gives only a "match/mismatch" verdict and lacks enough information to reconstruct original content. For instance, two huge files sharing an 8-bit checksum cannot be reconstructed from that single checksum byte.

In communication protocols, errors cause frames to be dropped and messages **retransmitted** at the appropriate layer. In storage, systems use replicas or redundancy blocks to **repair** blocks failing checksums. Error-correcting codes have limits on how many and what kinds of errors they can fix; beyond those bounds they may detect without fixing, or fail depending on the code and implementation.

**RAID, error-correcting codes, and backups are not synonymous.** RAID keeps systems running through certain drive failures, yet provides no version history to recover from accidental deletions or ransomware encryption. Backups must be protected, tested for readability, and tested for restoration. A backup whose checksum matches corrupted source data is still an **intact copy of corrupted data**.

## 9. End-to-End Integrity Checking: Where Do Checks Actually Matter?

A check protects only **the byte scope it covers** within a **defined timeframe** and **trust model**. If data can change after being checked, an earlier pass does not guarantee final state.

### 9.1. Trustworthy File Download Workflow

Suppose a user needs to download an installer package from a publisher.

~~~text
Publisher source
  |-- version V file
  |-- SHA-256 of file V
  |-- digital signature / authenticated metadata channel
  |
  v
Download file over HTTPS (with valid certificate verification)
  |
  v
Check size and format per policy
  |
  v
Compute SHA-256 directly over downloaded bytes
  |
  +-- Differs from trusted digest --> Reject use, re-download from trusted source
  |
  +-- Matches digest ---------------> Continue checking signature, version,
                                      and trust policy before installing
~~~

Steps to watch:

1. **Identify exact target:** bind digest to exact filename, version, architecture, and content scope; avoid comparing file A against file B's hash.
2. **Trust the reference:** use an authenticated channel or digital signature backed by an authenticated public key. A digest posted right beside a file on a compromised page does not stop tampering.
3. **Verify raw bytes:** compute using the same algorithm and byte scope; do not silently alter line endings, encoding, or normalization unless the contract specifies it.
4. **Fail safely:** never open/run files failing required checks. Log technical errors without dumping secrets.
5. **Protect after checking:** if data can change between check and use (TOCTOU), read/open consistently, verify at point of use, or lock data versions.

HTTPS/TLS protects integrity and authenticates endpoints **in transit** when properly configured and certificate-checked. It neither verifies whether the publisher built a sound file nor guarantees data stored afterward cannot corrupt on disk.

### 9.2. Long-Term Storage and Databases

Storage engines can compute block checksums on write and verify on read. Recovery still requires **another good copy** or sufficient redundancy. With only a single copy, catching corruption leads to an error rather than magic reconstruction.

When applications write DB records, checksums do not replace:

- **Schema and business constraints:** primary keys, foreign keys, value ranges, balance invariants.
- **Transactions:** ensuring related changes commit or roll back atomically per DB semantics.
- **Logs and recovery:** WAL, backups, and crash recovery using DB tooling.
- **Authentication and authorization:** allowing only valid operations on data.

If an app hashes a record that was already wrong, the system merely confirms subsequent reads match that **wrong record**. Technical integrity and business correctness require separate verification.

### 9.3. Chunked Data

For huge files, compute per-chunk checksums to pinpoint corrupted chunks and re-download only those chunks, alongside a whole-file hash verifying final assembly.

~~~text
File V
  |-- chunk 0 ---> digest_0
  |-- chunk 1 ---> digest_1
  |-- chunk 2 ---> digest_2
  +-- ...      ...
  |
  +-- whole_file_digest

Read / re-download chunks -> verify each digest
Assemble in right order and version -> verify whole_file_digest
~~~

Explicitly specify **chunk boundaries, sizes, and order**, never assembling arbitrarily. In distributed systems, a **Merkle tree** aggregates chunk hashes hierarchically, enabling proofs that a chunk belongs to the committed content via a root hash. Whether using a whole-file digest or a Merkle root, the **reference root/digest still requires a trusted source** against adversaries.

### 9.4. Byte Representation vs. Semantically Equivalent Data

Two identical-looking strings can have different byte sequences. For instance, accented Unicode characters can be precomposed or decomposed into base letter plus combining mark. Hashing runs on **bytes**, so both forms produce different hashes despite looking alike.

Similarly, two JSON objects with identical keys and values in different key orders or whitespace yield different hashes if hashing raw text:

~~~json
{"a":1,"b":2}
~~~

~~~json
{ "b": 2, "a": 1 }
~~~

If the goal is checking **exact file bytes**, this difference is meaningful. If the goal is checking **logical equivalence**, both sides must agree upfront on canonical serialization rules covering encoding, numbers, and Unicode rather than improvising.

## 10. Python Practice: Seeing a Checksum Collision Firsthand

This example uses only the Python standard library to compare byte summation, `zlib` CRC-32, and SHA-256 on the same two byte strings. You can run it in Python 3 to verify directly; the lesson does not depend on any specific deployment environment.

~~~python
import hashlib
import zlib


def sum8(data: bytes) -> int:
    """Sum of bytes modulo 256."""
    return sum(data) & 0xFF


original = b"ABC"
modified = b"@CC"

assert original != modified

# Two distinct byte sequences share the same sum: 65+66+67 = 64+67+67.
assert sum8(original) == sum8(modified) == 198

crc_original = zlib.crc32(original)
crc_modified = zlib.crc32(modified)

hash_original = hashlib.sha256(original).hexdigest()
hash_modified = hashlib.sha256(modified).hexdigest()

print("Byte sum:", sum8(original), sum8(modified))
print("CRC-32:", f"{crc_original:08x}", f"{crc_modified:08x}")
print("Original SHA-256:", hash_original)
print("Modified SHA-256:", hash_modified)

# For these two specific strings, CRC-32 and SHA-256 tell them apart.
assert crc_original != crc_modified
assert hash_original != hash_modified
~~~

**Interpreting results:** the script deliberately chooses an error missed by additive checksums. CRC-32 and SHA-256 catch the difference here. Never extrapolate from one test that CRC-32 or SHA-256 catches **every** possible difference; both have finite outputs. Nor should you equate CRC and SHA-256 "security levels" merely because both distinguished these two strings.

### 10.1. File Verification Function Against a Known SHA-256

~~~python
from hashlib import sha256
import hmac


def verify_file_sha256(path: str, expected_hex: str) -> bool:
    expected_hex = expected_hex.strip().lower()

    # SHA-256 hex consists of exactly 64 chars in [0-9a-f].
    if len(expected_hex) != 64 or any(
        ch not in "0123456789abcdef" for ch in expected_hex
    ):
        return False

    digest = sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)

    return hmac.compare_digest(digest.hexdigest(), expected_hex)
~~~

This snippet checks **a file against a supplied digest**, without verifying digest provenance, authenticating the publisher, or applying application I/O error policies. While standard-library comparisons are used, security of the workflow rests on **how `expected_hex` is obtained, how the file is protected, and how the app responds on mismatch**.

For large inputs in production, bound input size, validate paths and permissions, handle file-read exceptions, consider concurrent modifications during checks, and log appropriately. That is software engineering and operations responsibility beyond the hashing algorithm itself.

## 11. Probabilistic Analysis and Limits of a Match

A frequent misconception claims "an 8-bit checksum only has a 1/256 chance of missing any error." That figure **only makes sense in an idealized model**: if corrupted checksums were uniformly distributed and independent of the reference checksum, collision probability would sit near \(1/2^8\). Yet for byte-sum checksums, structured errors like compensating edits or byte swaps are missed **with certainty**, not probability 1/256.

For an \(r\)-bit CRC, a miss rate near \(2^{-r}\) can be a useful estimate for **certain sufficiently uniform random error models**. It does not replace analyzing generator polynomial traits, message lengths, or real error patterns. Any claim of "guaranteed detection" must state **which error patterns are guaranteed caught**.

For cryptographic hashes, distinguish:

- **Collisions exist:** by the pigeonhole principle, distinct inputs can share a hash.
- **Finding a collision:** depends on algorithm strength, compute power, and attack strategy.
- **Trusting a match:** depends on digest provenance, channel security, keys, versions, and post-check file immutability.

Therefore, never turn an ideal checksum/CRC random-miss probability into a security guarantee. Active adversaries **craft inputs** to exploit algorithm structure rather than producing random noise.

## 12. Common Design Mistakes

| Conceptual or Design Mistake | Why It Is Wrong | Proper Approach |
| --- | --- | --- |
| "Matching checksum means bytes definitely didn't change" | Collisions exist; bounded by algorithm and fault model | State confidence level and check scope |
| "CRC-32 protects messages from tampering" | Attackers can recompute CRC over edited payloads | Use MAC/digital signature or authenticated channel against adversaries |
| "SHA-256 posted next to file proves the file is trustworthy" | Attackers can replace both file and digest | Authenticate digest source or signature |
| "Valid JSON means valid data" | Schema does not capture all business rules | Add domain range and invariant validation |
| "Detecting error means auto-correcting it" | Check values lack enough info for recovery | Use error-correcting codes, replicas, or retransmission |
| "Check once and use anytime safely" | Data may change after verification | Use immutable versions, verify at point of use |
| "Checksum verifies a file is benign" | Intact bytes can still carry malware | Use provenance checks, access controls, security reviews |
| "Network-layer protection suffices for long-term data" | Corruption can happen post-transit or at application layer | Add integrity checks wherever protection is needed |

Another mistake is **inventing custom checksum algorithms for critical data**. Simple transforms work for learning, whereas real systems should adopt well-specified algorithms and vetted libraries suited to the target fault model. Likewise, substituting bare cryptographic hashes for HMAC fails when message authentication is actually required.

## 13. Self-Check Exercises and Guided Solutions

### Exercise 1 — Computing Modulo-256 Checksum

A message has two hex bytes **1F** and **F0**. Compute its byte-sum modulo 256 checksum. Then replace them with **1E** and **F1**. Does the checksum change?

**Hint:** \(0x1F=31\), \(0xF0=240\), sum is 271, remainder modulo 256 is **15** (hex **0F**). The second message sums to \(30+241=271\), so the checksum is unchanged. This is a collision from compensating changes.

### Exercise 2 — What Errors Does Parity Catch?

A 7-bit sequence has four 1 bits and uses even parity. What parity bit must be appended? If two data bits flip, will the check always raise an error?

**Answer:** parity bit is **0** since the 1-bit count is already even. If two bits flip, parity remains unchanged so single parity misses it. A pass does not prove data is unchanged.

### Exercise 3 — Choosing Verification Mechanisms

A. Detect random errors on transmitted data frames cheaply.

B. Compare a downloaded file against an authenticated digest from the publisher.

C. Receive messages between two services sharing a secret key while preventing deliberate tampering.

D. Distribute updates to many users, each verifying with the publisher's public key.

**Hint:** A typically fits a **properly parameterized CRC**; B can use **SHA-256**; C requires **HMAC** or equivalent authenticated protocol; D typically requires **digital signatures** with trusted public-key management. Each case must also specify environment conditions, versioning, and failure handling.

### Exercise 4 — Analyzing a File Download Incident

A user downloads a ZIP file and a SHA-256 file together from an unauthenticated website. Both match. Can we conclude the file came from the true publisher?

**Answer:** **Not yet.** They only match each other. If the website is spoofed or compromised, both file and digest could have been swapped. You need an authenticated channel/source, or digital signature verification via a verified public key.

### Exercise 5 — Replaying a Valid Message

A request "transfer 100,000 VND" has a valid HMAC. An adversary copies the exact message and MAC and replays it repeatedly. Does HMAC automatically block this?

**Answer:** **No.** HMAC detects content modification and binds to the secret key, yet the exact same old message retains a valid tag. The system needs unique transaction IDs, anti-replay checks, and idempotency over the appropriate scope.

### Exercise 6 — Backup Integrity

A database file was written wrongly on Monday, checksummed on Tuesday for backup, and verified matching on Wednesday. Can we conclude the original data was valid?

**Answer:** **No.** The checksum only confirms the checked backup matches the data used to generate the reference on Tuesday. Evaluating earlier business corruption requires trusted history logs, transaction journals, data constraints, or reconciliation procedures.

## 14. Checklist When Designing Integrity Verification

Before settling on a design, answer every question thoroughly:

1. **What must be protected?** File bytes, packets, records, or canonically normalized logical content?
2. **Which fault classes can occur?** Random bit flips, lost blocks, reordering, software bugs, deliberate tampering, or replays?
3. **Need detection, correction, or recovery?** If data is corrupted, which copy or source restores it?
4. **What is the exact algorithm?** Specify variant name, size, parameters, covered bytes, and encoding/serialization rules.
5. **Where does the reference value come from?** Is it protected or authenticated independently of the data?
6. **When does verification run?** Upon receipt, before use, on storage read, periodically, or on every access?
7. **How does the app react on mismatch?** Reject, quarantine, retransmit, try replica, alert, or recover?
8. **Have miss/edge cases been tested?** Test 1-bit flip, multi-bit flips, byte swaps, truncation, swapping both data and checksum, replay, and pre-hash corrupted inputs.
9. **Do resources and latency fit?** Stream in chunks to bound RAM, measure throughput, and avoid checking live mutating files.
10. **Are other protective layers sufficient?** Schema checks, business invariants, access controls, transactions, and backups still require dedicated design.

## 15. Conclusion

Checksums answer a narrow question: **"Does the current data yield the same check value as the reference?"** Different answers indicate inconsistency; matching answers only indicate the check **did not detect corruption**. Parity and byte sums illustrate basic principles, CRC catches many structured bit errors, and cryptographic hashes provide far stronger computational collision resistance. Against deliberate tampering, add authentication via HMAC, digital signatures, or suitable security protocols.

From bitwise XOR up to gigabyte file hashes, the core task remains picking the right **representation, algorithm, fault model, trust source, and verification criteria** for the need. Clearly seeing the limits of checksums prevents mistaking a technical check value for an absolute guarantee of data truth, security, or provenance.
