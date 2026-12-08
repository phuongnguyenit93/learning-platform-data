# Distinguishing Lookup Hashing from Cryptographic Hashing

When using a dictionary, a program can locate a value by key very quickly thanks to a **hash function for lookup**. When downloading a file, we often see a long string like a **SHA-256 digest** to verify its contents. Both are called a "hash," and both turn data into a finite-size representation, yet **they solve different problems and cannot be substituted for one another carelessly**.

A hash function for a hash table mainly spreads keys across storage locations for efficient lookup; **collisions are permitted** and the structure must handle them. A cryptographic hash function is designed so that certain attacks attempting to find preimages or generate collisions are computationally infeasible. Even so, **a digest is not encryption, does not by itself prove who sent the data, and cannot mathematically eliminate collisions**.

This lesson belongs to the **Hash Table Variants** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data structure foundations through **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to choose the right structure. Here we clarify the **goals, guarantees, costs, and usage boundaries** of both families of hashing techniques, connecting them to hash maps, hash sets, and data integrity scenarios.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **hash value**, **bucket/slot**, **key**, **digest**, and **equality comparison**.
2. Explain why a hash table can achieve expected O(1) lookup yet must still handle **collisions**, **load factor**, **rehashing**, and **the cost of hashing long keys**.
3. State the three common goals used to evaluate cryptographic hashes: **preimage resistance**, **second-preimage resistance**, and **collision resistance**.
4. Know the purpose and limits of **SHA-256**, **HMAC**, **digital signatures**, and **password key derivation functions**; avoid using one tool for everything.
5. Analyze why a deterministic digest is useful for content comparison, whereas Python's `hash()` is not a durable ID to persist in a database.
6. Distinguish **matching digests** from **guaranteed identical messages**, as well as **detecting accidental corruption** from **defending against intentional tampering**.
7. Evaluate the cost of computing a hash by data length and the cost of a hash table by key count, load factor, and collision rate.
8. Pick the right tool for dictionaries, sets, caches, checksums, authenticated communication, and password storage.

## 2. "Hash" Is an Umbrella Term for Many Goals

Conceptually, a hash function maps inputs from a huge domain into a value from a finite set of possibilities:

\[
h:X\rightarrow H.
\]

If \(|X|>|H|\), the **pigeonhole principle** guarantees at least two distinct inputs share the same hash value. Therefore, **no fixed-length hash function can uniquely distinguish every arbitrary-length string**.

Common applications:

| Use Case | Input | Output | Primary Goal |
| --- | --- | --- | --- |
| Hash table / hash map | Key | Hash integer or bits used to pick a slot | Locate exact key and minimize comparisons |
| Hash set | Element | Hash used to find slot | Efficient membership testing |
| Checksum / CRC | Data bytes | Short check code | Detect accidental transmission/storage errors without an active adversary |
| Cryptographic hash | Byte data | Fixed digest, e.g., 256 bits | Make preimage/collision attacks infeasible under security goals |
| HMAC | Secret key + message | Authentication tag | Detect tampering and verify a party holding the key |
| Password KDF | Password + salt + parameters | Verification hash / derived key | Make password guessing resource-intensive |
| Digital signature | Signing private key + message (usually hashed internally) | Signature | Public verification via public key per signature scheme |

All involve "hashing," yet **error-detection codes, indexing hashes, cryptographic hashes, and MACs do not share the same security specification**. Picking the wrong one can leave a program running smoothly with plausible output while silently failing correctness or security requirements.

## 3. Lookup Hashing: Goals and Invariants

### 3.1. A Hash Table Must Handle Two Keys with Matching Hashes

Suppose a dictionary stores:

~~~text
"An"    -> 8
"Bình"  -> 9
"Chi"   -> 7
~~~

When looking up `"Bình"`, a hash table typically performs:

1. Compute `h = hash("Bình")`.
2. From the hash and table size/layout, locate a slot or sequence of slots to check.
3. Upon finding a candidate key, compare **the actual keys** to verify whether it truly equals `"Bình"`.
4. If equal, return 9; otherwise continue collision resolution or report not found.

~~~text
key ──hash──> h ──pick slot/probe──> (candidate key, value)
                                         |
                                         +── check equality
                                         |
                                         +── match? return value
~~~

**Map invariant:** every live logical key maps to a single value under key equality. Two distinct keys **can** share a hash and must still be separated accurately.

### 3.2. Collision Example in a Toy Hash Function

The function below sums character codes modulo 8. It suffices to show collisions, yet is **unfit for production data or security**:

~~~python
def toy_hash(text):
    return sum(ord(ch) for ch in text) % 8


assert toy_hash("ab") == toy_hash("ba")
assert "ab" != "ba"
~~~

Two distinct strings have the exact same character-code sum. If a programmer stores only:

~~~python
# Wrong: using hash value as the sole key loses the ability to distinguish keys!
bad_table = {}
bad_table[toy_hash("ab")] = "first"
bad_table[toy_hash("ba")] = "second"

assert len(bad_table) == 1
assert bad_table[toy_hash("ab")] == "second"
~~~

then `"first"` gets overwritten. **This is a structural design bug**, not a "rare edge case you can ignore."

A valid hash table retains actual keys and uses a collision-resolution strategy such as:

- **Separate chaining:** each bucket holds candidate entries sharing a slot.
- **Open addressing:** when a slot is occupied, probes alternate slots by a defined rule.
- **Other variants:** Robin Hood hashing, cuckoo hashing, or hybrid/adaptive mechanisms.

Every scheme must preserve **mapping correctness** even when collisions occur. How Python's `dict` chooses internal slots is not accurately described by a naive `hash(key) % capacity` formula.

### 3.3. The Hash/Equality Contract

Whenever two keys are considered equal, their hashes must agree:

\[
a=b\;\Longrightarrow\; h(a)=h(b).
\]

The converse is **false**. Never treat `h(a) == h(b)` as proof that two keys are equal.

In Python, an object used as a `dict` key or `set` element must be **hashable**. Attributes participating in `__hash__` and `__eq__` must remain immutable while the object sits in the table. With composite or mutable keys, mutating fields used in hashing after insertion breaks lookups.

~~~python
# A tuple of hashable values is a valid key.
grades = {("DS-101", "vi", 3): 95}

assert grades[("DS-101", "vi", 3)] == 95

# A mutable list is not hashable:
# wrong = {["DS-101", "vi"]: 95}  # TypeError
~~~

In a hash table, correctness comes from **consistent hashing + accurate equality + collision handling**, not from demanding "each key must have a unique hash."

## 4. Hash Table Speed and Its Underlying Assumptions

### 4.1. Expected O(1) Does Not Mean Everything Is O(1)

With N keys, a hash table typically achieves:

- Lookup: **expected O(1)** if the hash distributes well, load factor is reasonable, and hash/equality costs are small.
- Insert: **expected or amortized O(1)** under similar conditions; table resizing can take O(N) on an individual resize event.
- Worst case: heavy collisions or pathological states may inspect many keys, **O(N)** probes/comparisons.

Let m be the length of a string key. If hashing from scratch across all m units, computing the hash alone can cost **O(m)**. Thus:

\[
T_{\text{lookup}} =
T_{\text{hash-key}} +
T_{\text{probe}} +
T_{\text{equality}}.
\]

Even in a well-spread table, looking up a **fresh, m-byte string key** generally requires reading the key bytes, so total work cannot casually be called O(1) in m.

### 4.2. Load Factor and Rehashing

If a table stores N items across M effective storage slots, the **load factor** is commonly denoted:

\[
\alpha = \frac{N}{M}.
\]

As the table fills, probing algorithms inspect more positions. Many implementations grow capacity and **redistribute entries** past a threshold. One expansion costs O(N), yet across an operation sequence, geometric growth supports **amortized** analysis.

There are two separate cost dimensions:

1. **Key hashing and key comparison**: depends on key size/type, sometimes aided by cached hashes.
2. **Table layout, probing, collisions, and resizing**: depends on N, M, hash spread, and implementation algorithm.

Do not conflate the cost of a cryptographic hash algorithm with the cost of an entire hash table.

### 4.3. What Might Lookup Hashing Prioritize?

Hash functions for hash tables are typically chosen for:

- **Consistency with equality.**
- **Good key spread** over expected inputs.
- **Speed and CPU efficiency** for the target key types.
- **Resistance to adversarial inputs**, if keys arrive from untrusted users.
- Compatibility with the collision policy and memory layout.

A fast hash with poor spread slows the table down; a heavy cryptographic hash using excessive CPU may be unnecessary for every internal lookup.

## 5. Cryptographic Hashing: Desired Security Properties

A **cryptographic hash function** like SHA-256 takes input bytes and outputs a fixed-length digest. For SHA-256, the output is **256 bits = 32 bytes**.

Commonly analyzed properties:

### 5.1. Preimage Resistance

Given a digest y, it should be infeasible to find any message x such that:

\[
H(x)=y.
\]

This is the problem of "given a hash, find a matching input." For an ideal b-bit output hash, brute-force random guessing takes roughly **2^b attempts** in order of magnitude under suitable assumptions. Never treat this as an absolute shield for arbitrary real inputs: weak passwords come from a tiny input space and can be guessed via dictionary attacks.

### 5.2. Second-Preimage Resistance

Given **a known message x**, it should be infeasible to find another message `x' != x` such that:

\[
H(x')=H(x).
\]

This differs from finding *any two colliding messages*. Ideally, generic work for a b-bit output scales around **2^b**, though real-world security depends on algorithm structure, message length, and attack model.

### 5.3. Collision Resistance

It should be infeasible to find **any pair of distinct messages** `x != y` such that:

\[
H(x)=H(y).
\]

For an ideal b-bit hash, finding **any colliding pair** via a birthday attack takes roughly **2^(b/2) attempts**.

Distinguish all three tasks clearly:

| Task | Given Input | Attacker Must Find |
| --- | --- | --- |
| Preimage | One digest y | Any x satisfying `H(x) = y` |
| Second preimage | One message x | `x'` different from x with the same digest |
| Collision | No fixed message required | Any distinct x and y sharing a digest |

Any fixed-output hash function **definitely has collisions** over a large enough message space. "Collision resistant" means **finding collisions is computationally infeasible**, not **collisions do not exist**.

### 5.4. Avalanche Effect

A common design property and heuristic check is that a tiny input change flips many output bits. This is the **avalanche effect**; it is helpful, yet **observing two very different-looking digests does not prove cryptographic security**.

A toy hash can easily produce wildly different outputs for a few inputs while still exposing linear structure or allowing deliberate collision crafting.

## 6. Demonstrating SHA-256 in Python

Python's standard `hashlib` module computes several cryptographic hashes:

~~~python
import hashlib

message = "Bài học về bảng băm".encode("utf-8")

digest_bytes = hashlib.sha256(message).digest()
digest_hex = hashlib.sha256(message).hexdigest()

assert len(digest_bytes) == 32       # 256 bits.
assert len(digest_hex) == 64         # 64 hex characters.
assert digest_bytes.hex() == digest_hex
~~~

Distinguish:

- `digest()` returns **32 raw binary bytes**.
- `hexdigest()` returns **64 hexadecimal characters** representing those exact 32 bytes.
- 64 hex characters do **not** mean a 512-bit digest.
- SHA-256 operates on **bytes**, so Unicode strings must be encoded consistently, e.g., UTF-8.

### 6.1. Determinism

~~~python
import hashlib

data = b"course:DS-101"
a = hashlib.sha256(data).digest()
b = hashlib.sha256(data).digest()

assert a == b
~~~

Given identical byte sequences and the same algorithm, SHA-256 yields identical digests. This differs from persisting Python's `hash("...")` directly as a durable ID: internal Python hashes for some types are **randomized across processes**.

### 6.2. Changing One Byte and Inspecting the Output

~~~python
import hashlib

original = hashlib.sha256(b"lesson-100").digest()
modified = hashlib.sha256(b"lesson-101").digest()

assert original != modified
~~~

This is an observation on two specific inputs; it **does not prove** every distinct pair produces distinct digests. No fixed-length hash can have that property over infinite messages.

### 6.3. Streaming Hash Without Loading an Entire File in RAM

~~~python
import hashlib

payload = b"ABCDEF"

one_shot = hashlib.sha256(payload).digest()

hasher = hashlib.sha256()
hasher.update(b"AB")
hasher.update(b"CD")
hasher.update(b"EF")
streamed = hasher.digest()

assert one_shot == streamed
~~~

Sequential `update` calls feed **input bytes in order** into the hash state. This is not `hash(digest_of_part_1 + digest_of_part_2)`; combining separate digests does not automatically equal hashing the concatenated bytes.

For large files, read chunks and call `update(chunk)`; memory stay bounded by chunk size. Total hashing work still scales with total bytes processed.

## 7. Direct Comparison of the Two Hash Families

| Criterion | Lookup Hashing (Hash Tables) | Cryptographic Hashing (e.g., SHA-256) |
| --- | --- | --- |
| Primary goal | Spread keys to lookup/insert/delete efficiently | Produce a digest with defined attack-resistance properties |
| Input | Numbers, strings, tuples, hashable objects, etc. | Raw byte sequences (including encoded text) |
| Output | Hash code used for slot-selection mechanics | Fixed-size algorithm-defined digest |
| Can collisions happen? | **Yes**, and the table must handle them | **Yes mathematically**, designed to make finding them infeasible |
| Must check key equality? | **Yes**, to distinguish colliding keys | When inferring identical content from digests, raw byte comparison may still be needed for absolute certainty |
| Preimage / adversarial collision resistance? | Not a general requirement for every table hash | Core design requirement |
| Requires a secret key? | Not necessarily; some tables use keyed hashes against collision DoS | SHA-256 is **unkeyed**; HMAC is a separate keyed construction |
| Stable across processes? | Never assume for Python's `hash(str)` | Deterministic for identical bytes under SHA-256 |
| Performance | Often heavily optimized for small/fixed keys | Must typically process all input bytes; carries security-round cost |
| Suitable as a long-term ID? | **No** for runtime `hash()` | Deterministic digests can identify content, provided collision risk is accepted/handled |
| Proves who created a message? | No | **Plain SHA-256 does not either**; requires HMAC or digital signatures |

Notably, **a cryptographic hash does not by itself create a hash table**. SHA-256 produces a digest; to support lookups, you still need a mapping structure from key/digest to value, collision handling, storage, and equality checks.

## 8. Should Hash Tables Use SHA-256 for Every Key?

The short answer: **usually unnecessary**. Using SHA-256 inside a hash table does not make every operation strictly O(1) nor eliminate collisions.

Suppose a table has 8 buckets and picks slots by:

\[
\mathrm{bucket}(x) =
\mathrm{int}(\mathrm{SHA256}(x)) \bmod 8.
\]

Even though SHA-256 outputs 256 bits, **only 8 bucket outcomes remain**. With more than 8 distinct keys, some keys must share a bucket. The hash table still must compare real keys and handle collisions.

Example illustrating bucket extraction from a digest:

~~~python
import hashlib


def demo_bucket(data, capacity):
    if capacity <= 0:
        raise ValueError("capacity must be positive")

    digest = hashlib.sha256(data).digest()
    number = int.from_bytes(digest, "big")
    return number % capacity


for key in [b"An", b"Binh", b"Chi"]:
    slot = demo_bucket(key, 8)
    assert 0 <= slot < 8
~~~

This merely illustrates **one way to map to a bucket**, not how to build a production hash table. Practical issues to weigh:

- Full cryptographic hashing can burn far more CPU than a table-optimized hash.
- For an m-byte key, SHA-256 must process m bytes, so cost in m remains.
- A table with M slots **still has collisions**, because the digest compresses down to M slots.
- Not all inputs face threats requiring SHA-256's strength; pick according to threat model.
- Some hash tables use **keyed hashing** to thwart crafted collision sets without paying for full SHA-256 on everything.

Pairing a very strong hash algorithm with a poorly designed table also fails to fix bugs in equality, load factor, resizing, memory, or long-key handling.

## 9. How Do Table Collisions and Cryptographic Collisions Differ?

### 9.1. Collisions in a Hash Table Are Normal Design Conditions

With 100 keys in 16 buckets, multiple keys **must** share buckets. The table is engineered to find the right key **despite** that.

~~~text
bucket 0:  ("An", 8) -> ("Chi", 7)
bucket 1:  ("Bình", 9)
bucket 2:  ...
...
~~~

In chaining, one bucket holds multiple items; in open addressing, keys occupy alternate slots along probe paths. Hash spread affects probe counts and speed, yet collisions **do not mean data was forged**.

### 9.2. Digest Collisions Carry Security Implications

In a system trusting `H(file)` to validate content, if an attacker discovers **two different files sharing a digest**, they may exploit digest checks. Therefore, **cryptographic collision resistance** is critical when facing active adversaries.

However, to prevent replacing **a specific already-fixed file**, **second-preimage resistance** is also relevant. Analyze the exact scenario: who chooses the original file, who chooses the replacement, and which digest is trusted.

### 9.3. Birthday Bound and Digest Bit Width

For an ideal b-bit output function, given q roughly random independent messages with q small relative to possible hash outputs, the probability of at least one collision is approximately:

\[
P_{\mathrm{collision}}\approx
1-\exp\left(-\frac{q(q-1)}{2^{b+1}}\right).
\]

The threshold where collision probability becomes significant scales as:

\[
q\approx 2^{b/2}.
\]

Idealized benchmarks:

- **64-bit** digest: birthday bound around \(2^{32}\) samples, not \(2^{64}\).
- **256-bit** digest: birthday bound around \(2^{128}\) samples; astronomical work in standard general models.
- **Truncating** SHA-256 down to 64 bits drops generic collision resistance of that 64-bit value to around \(2^{32}\) attempts, even though the underlying function outputs 256 bits.

These figures are **theoretical estimates** for near-uniform distributions, not absolute guarantees for every system, and ignore potential algorithmic weaknesses. Never choose digest size solely because "we don't have many files yet" without considering system lifetime and threat models.

## 10. SHA-256 Hashing Is Not Encryption

Hashing and encryption differ in purpose and interface:

- **Hash:** maps data to a digest; there is no standard decryption to invert a digest back to the original message. Yet for predictable inputs, an attacker can **hash candidate guesses** to recover the message.
- **Encryption:** transforms plaintext into ciphertext under a key; someone holding the proper decryption key can recover the plaintext.
- **MAC/HMAC:** uses a secret key to authenticate messages and detect modification by parties lacking the key.
- **Digital signature:** signs with a private key and verifies with a public key.

A long, "mysterious-looking" hash string **is not proof that content was kept confidential**. Hashing `"123456"` with SHA-256 still lets an attacker crack that weak input via a dictionary search.

Hence, systems needing **recoverable confidentiality** must use proper encryption, not digests. Systems needing **sender authentication** must use MACs or digital signatures, not a plain SHA-256 supplied by the sender themselves.

## 11. Integrity Verification: Is a Digest Trustworthy?

### 11.1. Checking Content Against a Trusted Digest

Suppose a publisher posts a SHA-256 digest over a **trusted channel**. After downloading a file, the recipient hashes the file bytes and compares against the reference digest. If they differ, the data does not match. If they match, the chance of undetected accidental corruption is tiny, and tampering resistance depends on algorithm strength and trustworthiness of the reference digest.

In-memory bytes demonstration:

~~~python
import hashlib
import hmac

trusted_data = b"report-version-1"
trusted_digest = hashlib.sha256(trusted_data).digest()

downloaded = b"report-version-1"
actual_digest = hashlib.sha256(downloaded).digest()

assert hmac.compare_digest(actual_digest, trusted_digest)
~~~

`hmac.compare_digest` compares byte sequences in a way that reduces timing side-channel leaks under suitable conditions. It **does not make an untrusted digest trustworthy**; the provenance of `trusted_digest` is what matters.

### 11.2. When an Attacker Controls Both the Data and the Digest

If an attacker can alter both a file and the `sha256=...` line sitting next to it, they simply:

1. Replace the file with forged content.
2. Compute SHA-256 of the forged content.
3. Replace the accompanying digest with the new value.

The recipient sees a matching digest, yet has **no proof of origin**. Plain cryptographic hashing solves **consistency checks against a trusted reference digest**, not **authentication**.

A checksum or CRC can similarly catch random transmission errors, yet cannot stop an attacker who intentionally modifies data and recomputes the check value.

## 12. HMAC: Integrity Checking with a Secret Key

**HMAC (Hash-based Message Authentication Code)** combines a cryptographic hash with a **shared secret key**. Sender and receiver share the key, whereas anyone without the key cannot easily forge a valid tag for an arbitrary message.

### 12.1. Python Example

~~~python
import hashlib
import hmac

# Demo key for instruction only; production apps must manage secrets securely.
demo_secret = b"demo-secret-do-not-use-in-production"
message = b"amount=100&currency=VND"

tag = hmac.new(demo_secret, message, hashlib.sha256).digest()

def verify(message_bytes, supplied_tag):
    expected = hmac.new(
        demo_secret, message_bytes, hashlib.sha256
    ).digest()
    return hmac.compare_digest(expected, supplied_tag)


assert verify(message, tag)
assert not verify(b"amount=900&currency=VND", tag)
~~~

**Security requirement:** the secret key must have high entropy, stay secret, and be distributed/managed securely. Hardcoding a demo secret as shown **must never be copied into production**.

### 12.2. Why Not Roll `H(key + message)` Yourself?

Several popular hash constructions exhibit vulnerabilities such as **length-extension attacks** if misused. Inventing a custom MAC like `SHA256(secret + message)` can introduce flaws. HMAC is a standardized construction analyzed specifically for safely combining a hash function with a secret key, instead of ad-hoc concatenation.

Message **fields** must also be serialized unambiguously. For example, authenticating multiple fields by joining `field1 + field2` without delimiters lets two distinct field pairs form identical byte strings **before hashing**, even without breaking SHA-256.

### 12.3. HMAC Differs from Digital Signatures

HMAC relies on a **shared symmetric key**. Any party holding the key can forge valid tags. Thus HMAC suits two services sharing a secret or a system authenticating its own tokens, yet **does not let a third party verify publicly without gaining the ability to forge tags**.

**Digital signatures** use a private signing key and a public verification key. For software distribution, public documents, or multi-party protocols where verifiers must not hold the signing key, digital signatures fit where HMAC cannot.

## 13. Passwords: Why Plain SHA-256 Is Not Enough

Storing `SHA256(password)` instead of plaintext passwords **is not an appropriate modern password storage design**. Human-chosen passwords typically have **low entropy** and are easy to guess. A general-purpose hash like SHA-256 is built to be very fast; an attacker holding a leaked digest database can test massive numbers of password guesses rapidly.

The proper approach is **password hashing / password-based key derivation** featuring:

- **Unique per-password random salt:** defeats precomputed lookup tables and hides whether two users share the same password.
- **Dedicated algorithms** such as **Argon2id**, **scrypt**, or **bcrypt** per system requirements, with properly tuned and updated parameters.
- **Deliberate compute/memory cost:** makes bulk password guessing expensive.
- **Stored metadata** recording algorithm, parameters, salt, and derived hash for future verification and migration.
- **Login rate limiting and database protection**, not relying solely on key derivation.

### 13.1. Illustrative `scrypt` Example in Python's Standard Library

~~~python
import hashlib
import hmac
import secrets

password = b"correct-horse-battery-staple"
salt = secrets.token_bytes(16)

# Parameters are for API illustration only; production use must
# tune time/memory cost, system policy, and storage encoding.
derived = hashlib.scrypt(
    password,
    salt=salt,
    n=2**14,
    r=8,
    p=1,
    dklen=32,
)

candidate = b"correct-horse-battery-staple"
candidate_derived = hashlib.scrypt(
    candidate,
    salt=salt,
    n=2**14,
    r=8,
    p=1,
    dklen=32,
)

assert hmac.compare_digest(derived, candidate_derived)
~~~

**Never store plaintext `password`** in an application. Store the **salt, algorithm, parameters, and derived value** using a library with standard encoding and versioning. The literal password in the snippet exists solely to demonstrate the API, not how to handle secrets in production.

Argon2id is commonly recommended for new password designs when a well-maintained library and proper configuration are available. No single fixed parameter set suits every machine or threat profile; applications must benchmark cost, resources, attacker budgets, and upgrade paths.

### 13.2. Salt Differs from a Secret Key

**A salt does not need to be secret**; its job is ensuring identical passwords yield distinct hashes and blocking shared precomputation. A **pepper** (if used) is an optional extra secret managed separately; it **never replaces a per-password salt** or a proper password-hashing algorithm.

A fast cryptographic hash **does not turn a weak password into a strong one**. Password security requires the right algorithm, unique salt, tuned work factors, authentication policies, rate limits, and secret management.

## 14. Randomized Keys in Hash Tables and Collision Attacks

There is an interesting intersection: **lookup hashing can still need attack-resistant properties** when keys come from untrusted external inputs.

If a server parses thousands of user-supplied form fields or JSON keys, an attacker who knows a weak deterministic hash can send many keys mapping to the same bucket, forcing the hash table to scan huge candidate lists. This causes **hash-flooding / collision denial of service (DoS)**.

Runtimes commonly mitigate this via:

- **Randomized hashing / hash seeding:** hash values of certain key types change across processes, making precomputed colliding sets unpredictable.
- **Keyed hashing:** using a process-internal secret key with an algorithm designed for short-key hash tables.
- **Input size/count caps**, bounded load factors, timeouts, and resource limits.
- **Fallback structures/variants** when buckets grow anomalously long.

In some runtimes, functions like **SipHash** serve as **keyed hash functions** resistant to collision prediction for hash tables. That **does not mean** `hash(s)` outputs should be treated as **signatures, HMACs, or authentication tags**. Their interfaces, bit widths, keys, threat models, and API contracts differ.

In common Python runtimes, string/byte hashing uses **cross-process randomization**; never use `hash("message")` as integrity proof or a durable identifier.

## 15. Performance: Both Hash Families Must Read the Data

### 15.1. Fixed Output Size Does Not Make Time O(1)

A SHA-256 digest is always 32 bytes whether the input is 1 KB or 1 GB. Yet for the digest to depend on the entire message, the algorithm must process **every byte block**:

\[
T_{\mathrm{SHA256}}(m)=O(m)
\]

where m is message byte length, in a model counting input size with constant work per block.

A table hash for a string can also take O(m) if uncached, even though it returns one machine integer. Fixed output width is **not** the same as constant input-reading cost.

### 15.2. Hash Table Lookup Cost Depends on Both N and Key Length

Let:

- N: number of stored entries.
- m: length of key being hashed.
- P: number of candidates checked due to probing/collisions.
- `C_eq`: cost of comparing one candidate key.

A simple cost model:

\[
T_{\text{lookup}}=O(m + P\cdot C_{eq}).
\]

If hashes are cached on objects or keys are small fixed words, the O(m) term can shrink in some designs; if P grows large under collisions, comparisons dominate. When equality compares long strings with matching prefixes, `C_eq` can also scale with m.

**Never conflate** these distinct statements:

- Expected O(1) **probe count** in a well-distributed hash table.
- Amortized O(1) **insertion** across geometric resizes.
- O(m) **hashing m unprocessed bytes**.
- O(N) **worst-case under heavy collisions/scans**.

### 15.3. Cryptographic Hashing Is Not Free

Cryptographic hashes run multiple mixing rounds for security properties that simple lookup hashes do not need; real CPU usage depends on algorithm, data size, library optimizations, and hardware acceleration. Never deduce exact speeds solely from **algorithm names**.

In some environments, hardware-accelerated SHA-256 runs fast while a hand-written Python hash runs slowly despite looking mathematically simple. Whenever performance matters, use standard libraries and **measure on realistic key types, runtimes, hardware, and workloads**.

### 15.4. Holding Data in RAM vs. Streaming

A cryptographic hasher can process chunks via `update` with bounded internal state without loading an entire file into RAM. Yet if the app still needs to **store, transmit, or inspect original bytes**, a digest **cannot replace the content**: losing the file while keeping only its digest leaves no way to reconstruct the file.

Similarly, a map from `digest -> file_path` is merely an **index**. To handle theoretical collisions or guarantee absolute exactness, programs may still compare raw bytes or apply independent verification policies.

## 16. Canonical Data Representation Before Hashing

Whether hashing for lookup or content verification, all parties must agree on **the exact bytes/keys being hashed**.

### 16.1. Unicode and Encoding

Visually identical characters can have different Unicode representations:

~~~python
import hashlib
import unicodedata

a = "\u00e9"      # Single code point é.
b = "e\u0301"     # e + combining accent.

assert a != b
assert hashlib.sha256(a.encode("utf-8")).digest() != (
    hashlib.sha256(b.encode("utf-8")).digest()
)

normalized_a = unicodedata.normalize("NFC", a)
normalized_b = unicodedata.normalize("NFC", b)

assert normalized_a == normalized_b
assert hashlib.sha256(normalized_a.encode("utf-8")).digest() == (
    hashlib.sha256(normalized_b.encode("utf-8")).digest()
)
~~~

This reflects two specific inputs under a specific normalization rule. Not every system should blindly apply NFC: when verifying **exact file bytes**, normalizing alters the bytes and changes the digest. Decide explicitly whether requirements call for **raw byte equality** or **normalized text equality**.

### 16.2. Composite Keys and Field Boundaries

When building keys from two fields, concatenating strings without boundaries introduces ambiguity:

~~~python
assert "ab" + "c" == "a" + "bc"
assert ("ab", "c") != ("a", "bc")
~~~

Computing SHA-256 over wrongly concatenated strings produces **identical input bytes** for both pairs, yielding identical digests **without needing a cryptographic collision**. That is a **serialization bug**, not a weakness in SHA-256.

Length-prefixed field encoding avoids ambiguity:

~~~python
def encode_pair(left, right):
    a = left.encode("utf-8")
    b = right.encode("utf-8")

    return (
        len(a).to_bytes(8, "big")
        + a
        + len(b).to_bytes(8, "big")
        + b
    )


assert encode_pair("ab", "c") != encode_pair("a", "bc")
~~~

This snippet assumes each field's byte length fits in an 8-byte unsigned integer (less than \(2^{64}\)); real protocols must also validate bounds, version tags, field types, and format rules before exchanging data.

### 16.3. JSON, Key Order, and Canonical Serialization

Two objects representing the same logical data can serialize to different byte streams if **field order**, whitespace, number formatting, or Unicode escaping differ. Taking SHA-256 of serialized bytes yields different digests whenever bytes differ.

To hash structured logical data consistently, you need a fully specified **canonical serialization**. For example, `json.dumps(..., sort_keys=True)` stabilizes certain aspects in Python, yet **is not a universal canonical JSON standard** across languages, numeric formats, and signing rules. Cross-platform signing/verification requires an agreed canonical serialization format on both sides.

## 17. Scenarios and Choosing the Right Tool

### 17.1. Looking Up Student Scores by ID

Requirement: look up a student's score quickly by ID.

~~~python
scores = {"HV-001": 8, "HV-002": 9}

assert scores["HV-002"] == 9
~~~

**Choice:** a hash map/dictionary with lookup hashing, keeping original keys for equality checks. There is no need to compute SHA-256 on every ID just to call `dict.get`; `dict` handles hashing and collisions internally.

### 17.2. Tracking Visited IDs

Requirement: during graph traversal, mark visited vertices.

~~~python
visited = set()

visited.add(("A", 2))
assert ("A", 2) in visited
assert ("A", 3) not in visited
~~~

**Choice:** a hash set of hashable keys. Hashing speeds up membership checks; small immutable tuples work well. BFS/DFS still requires its own queue/stack to control exploration order.

### 17.3. Verifying a Downloaded File

Requirement: confirm downloaded file bytes match an official digest published on a trusted channel.

**Choice:** SHA-256 or a system-specified cryptographic hash, streamed over file bytes and compared against the trusted digest. If the digest lives alongside a file an attacker could also modify, use a trusted channel or signed manifest/digest.

### 17.4. Authenticating Messages Between Two Services

Requirement: receiver verifies a message originated from a partner sharing a secret key and was not altered in transit.

**Choice:** HMAC with a strong secret key, unambiguous message encoding, constant-time tag comparison, and replay protection if required (timestamps, nonces, sequence numbers). HMAC **does not prevent replay on its own**; a valid old message can be re-sent unless the protocol enforces freshness/usage checks.

### 17.5. Publishing Public Software Updates

Requirement: anyone can verify an update package came from the publisher without holding the publisher's signing secret.

**Choice:** **digital signatures** over a canonically serialized manifest/payload; SHA-256 can serve as the internal hash before signing. Publishing an unauthenticated SHA-256 digest **does not replace digital signatures**.

### 17.6. Storing Passwords

Requirement: verify user credentials without storing plaintext passwords.

**Choice:** dedicated password hashing with per-password random salts and tuned work factors; never store `hash(password)` or plain `SHA256(password)` as the sole design.

## 18. Common Confusions

**Confusion 1 — "A dictionary's hash is a cryptographic hash."** Hash tables prioritize distribution and speed; do not assume preimage or cryptographic collision resistance.

**Confusion 2 — "SHA-256 never collides."** Its finite output guarantees collisions exist mathematically; SHA-256 is built to make finding collisions computationally infeasible under standard models.

**Confusion 3 — "Two strings with the same hash are the same key."** False. Hash tables must verify key equality; matching hashes do not prove equal keys.

**Confusion 4 — "SHA-256 outputs 256 bits, so hashing huge files is O(1)."** Processing m bytes requires work scaling with m, typically O(m).

**Confusion 5 — "Hash table lookups are always O(1), even for long strings and adversarial keys."** Expected O(1) relies on cheap hash/equality and good spread; always include key-hashing cost and probing/comparisons.

**Confusion 6 — "Using SHA-256 to pick buckets eliminates collisions."** Even a 256-bit digest reduced modulo finite buckets still collides. Tables still need collision resolution.

**Confusion 7 — "A digest is a digital signature or proof of sender."** No. Digests use no secret key; anyone can hash any data they choose.

**Confusion 8 — "HMAC is just `SHA256(secret + message)`."** HMAC has a specific standardized construction; naive concatenation can expose vulnerabilities such as length-extension attacks.

**Confusion 9 — "Storing SHA-256 of passwords is good enough."** Fast general hashes fail against low-entropy passwords; use dedicated password-hashing/KDF algorithms with salts.

**Confusion 10 — "Python's `hash()` is a stable ID for files or records."** Runtime hashes for some types randomize across processes and make no long-term stability promise.

**Confusion 11 — "Hashing is encryption."** Hashes have no standard decryption, yet guessable messages can still be found by trial hashing; hashing does not keep low-entropy content confidential.

**Confusion 12 — "CRC/checksums stop deliberate tampering."** Checksums catch accidental errors; an attacker modifying data can recompute the checksum.

**Confusion 13 — "Matching digests prove two files are 100% identical."** Where absolute guarantees or collision handling are required, byte-level comparison may still be needed; a digest provides a content identifier carrying collision risk per its security model.

**Confusion 14 — "Composite data needs no careful serialization before SHA-256."** Distinct field pairs can yield identical bytes under bad concatenation; serialization errors happen before hashing even begins.

**Confusion 15 — "HMAC automatically stops replay attacks."** HMAC verifies a tag on a message; preventing replays requires nonces/timestamps/sequences and freshness state tracking.

**Confusion 16 — "Randomized hash tables and cryptographic hashes are totally unrelated."** Some tables use keyed hashes to mitigate collision DoS, yet their purpose and interface remain distinct from HMACs or signatures.

## 19. Practice Exercises and Solutions

### Exercise 1. Choosing the Right Hash

A system stores `course_id -> title` and queries frequently by `course_id`. Should you use a standard hash table or hash each title with SHA-256 as the key?

**Answer:** use a hash map keyed directly by `course_id`. The hash table manages ID hashing and collisions. SHA-256 of the title does not support lookups by `course_id` and breaks if titles change.

### Exercise 2. Two Strings with the Same Toy Hash

Given `h(s) = sum(ord(c) for c in s) % 8`, why does `h("ab") == h("ba")` not make the two keys identical?

**Answer:** character code sums match so their hashes collide, yet character order differs so `"ab" != "ba"`. A valid hash table stores and compares actual keys.

### Exercise 3. One File, One Digest

If a file has a 256-bit SHA-256 digest, can we state no other file shares that digest?

**Answer:** no. There are infinitely many byte inputs and only \(2^{256}\) digests. Collision resistance means finding distinct inputs with matching digests is **computationally infeasible**, not mathematically impossible.

### Exercise 4. Preimage vs. Collision

Given digest y of a secret message, an attacker wants any x with H(x) = y. What attack is this? What if no y is given and the attacker merely wants any two distinct messages with the same digest?

**Answer:** the first is a **preimage attack**. The second is a **collision attack**. They have different generic work bounds for ideal hash functions.

### Exercise 5. Where Is the O(m)?

A table holds N = 30 entries; every query constructs a fresh string key of length m = 500,000 bytes and looks it up. Why is "lookup is definitely O(1)" incomplete?

**Answer:** the key must be hashed before probing. Hashing m fresh bytes takes O(m) work by itself, even though table probing is expected O(1) under good spread.

### Exercise 6. SHA-256 Modulo Capacity

A table has 16 buckets and uses `int(SHA256(key)) % 16`. With 100 distinct keys, can all land in separate buckets? Does SHA-256 eliminate bucket collisions?

**Answer:** no. With 16 buckets and 100 keys, collisions are guaranteed. Mapping a 256-bit digest modulo 16 still yields only 16 bucket outcomes.

### Exercise 7. Trusting a Digest

A user downloads `file.zip` and `sha256.txt` from the same attacker-controlled mirror. Does matching `sha256.txt` prove the file came from the real publisher?

**Answer:** no. The attacker can swap both file and digest. A trusted reference channel or digital signature/equivalent authentication is needed.

### Exercise 8. HMAC or Digital Signature?

Two internal services share a secret key to verify messages between them. Meanwhile, a public software repository wants any user to verify releases without holding any signing secret. What should each use?

**Answer:** for two services sharing a secret, **HMAC** fits when protocols align. For public verification of releases, use **digital signatures**.

### Exercise 9. Passwords and Salt

Why is `SHA256(password)` unsuitable for storing passwords, even though SHA-256 is preimage-resistant on unpredictable random messages?

**Answer:** human passwords occupy a small searchable space; SHA-256 is fast, letting attackers brute-force dictionaries rapidly. Use a password KDF like Argon2id or scrypt with unique random salts and appropriate cost factors.

### Exercise 10. Birthday Bound

For an ideal b = 64-bit digest, roughly how many random samples are needed in order of magnitude to expect a colliding pair?

**Answer:** roughly \(2^{64/2}=2^{32}\) samples (order of magnitude for substantial probability), not \(2^{64}\). That is a **collision** between any two messages; **preimage** is a separate problem.

### Exercise 11. Internal Hash as a Cross-Process ID

A program saves `hash("DS-101")` into a database for tomorrow's run. Why does this design lack guarantees?

**Answer:** Python string hashes randomize across processes and have no durable ID contract. Use business IDs or a deterministic digest over canonical byte serialization if a content-derived ID is genuinely needed.

### Exercise 12. Ambiguous Serialization

Two records have fields `("ab", "c")` and `("a", "bc")`. If we compute SHA-256 of `left + right`, what happens to their digests and where is the bug?

**Answer:** both yield identical byte string `"abc"` before hashing, so their digests match **exactly**. This is a boundary-less input serialization bug, not a SHA-256 collision on distinct byte inputs. Use structured tuples or length/delimiter-tagged serialization.

### Exercise 13. Comparing with CRC

If you only need to detect bit errors across a channel without active attackers, can CRC work? What if a sender could be impersonated?

**Answer:** CRC suits **accidental error detection** per protocol design with appropriate polynomial and width. Against deliberate tampering or sender forgery, you need a MAC/signature or equivalent authentication; CRC provides none.

### Exercise 14. Replay Attacks

A message with a valid HMAC is recorded by an attacker and replayed unchanged the next day. Is the tag still valid? How do you prevent replays?

**Answer:** the tag remains valid because message and key are unchanged. Protocols must embed timestamps/nonces/sequence numbers and **actively validate** freshness and prior usage; HMAC alone does not block replays.

## 20. Tool-Selection Workflow

When facing a problem involving the word "hash," clarify the goal with these questions:

1. **Looking up values by key?** Use a hash map or hash set; define equality/hashability and manage load factor and collisions.
2. **Comparing content for equality?** A cryptographic digest works as a filter or content ID under stable serialization; where absolute certainty is required, compare raw bytes if needed.
3. **Detecting accidental transmission errors?** Checksums/CRCs may fit, per protocol and error-detection requirements.
4. **Ensuring data was not modified by someone lacking a key?** Use MAC/HMAC under a secret-key protocol with proper key management.
5. **Publicly verifying an issuer?** Use digital signatures with a trusted public-key distribution mechanism.
6. **Verifying passwords?** Use dedicated password hashing/KDFs with unique salts and work factors.
7. **Adversarial inputs possible?** Enforce size/count caps, defend against hash flooding, prevent resource exhaustion, and authenticate sources.
8. **Which exact bytes are being hashed?** Specify UTF-8, Unicode normalization, field order, serialization, versioning, and unambiguous boundaries.
9. **What variable governs cost?** Distinguish input byte length m from table entry count N; also measure CPU, RAM, concurrency, and I/O.
10. **Is the digest trusted?** A digest without a trusted origin cannot protect data from intentional tampering.

There is no single "best hash" independent of requirements. One system can use a **dictionary** for ID indexing, **SHA-256** to verify release artifacts, **HMAC** for internal APIs, and a **password KDF** for account login. That combination works precisely because **each tool fulfills a different contract**.

## 21. Conclusion

**Lookup hashing** and **cryptographic hashing** both produce compact outputs from data, yet differ in **core goals and guarantees**:

- **Hash-table hashing** distributes keys and minimizes comparisons. Collisions are routine; tables rely on **equality** checks to return right records. Expected O(1) holds only under appropriate assumptions on spread, load factor, and key costs.
- **Cryptographic hashing** such as SHA-256 produces deterministic digests designed against **preimage, second-preimage, and collision** attacks. Fixed-width outputs never guarantee mathematical uniqueness and never make hashing m bytes O(1).
- **Plain SHA-256** does not encrypt, does not authenticate senders, and does not replace **HMAC, digital signatures, or password KDFs**.
- **Keyed hashing for hash tables** reduces collision-DoS risk, yet never turns runtime `hash()` into a MAC, digital signature, or durable identifier.
- **Sound designs also govern data representation**: Unicode/encoding, field boundaries, canonical byte streams, key immutability, and trusted digest provenance.

Before choosing a hash algorithm, ask **whether you are optimizing lookup or proving integrity/authenticity**, **whether adversaries can alter inputs**, **whether a secret key exists**, **whether time scales by entry count or byte length**, and **whether outputs must stay stable across systems**. Answering those questions matters far more than looking at a function's name.
