# Cryptographic Hash Functions, MACs, Digital Signatures, and Their Different Goals

A learning platform needs to verify that downloaded lecture files have not been tampered with, that an incoming webhook truly originates from a registered partner service, and that a course completion certificate was signed by the issuing organization. All three scenarios involve cryptography, yet **you should not use the exact same tool for all three goals**.

A **cryptographic hash function** produces a fixed-length or parameterized digest from input bytes, detecting alterations whenever the expected hash comes from a **trusted source**. A **MAC (Message Authentication Code)** authenticates messages using a **shared secret key**, detecting tampering and proving the message came from a party holding that key. A **digital signature** relies on asymmetric keys: the signer holds a **private key**, while verifiers use a **trusted public key**. Signatures enable broader public verification than MACs, yet also demand identity governance, key lifecycle controls, and explicit signed message scopes.

The central challenge is not finding whichever tool emits the "most random-looking" string. The challenge is defining **the threat model, security goal, who holds which keys, who is allowed to verify, and what counts as valid evidence**.

This lesson belongs to the **Information Security** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. It builds foundational computer science understanding across byte representations, logic and algorithms, probability and complexity, data structures, operating systems, networks, databases, and practical applications. Examples use Python and illustrative protocols; every key shown in demos is **dummy sample material**, never for real use.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **integrity, authenticity, confidentiality**, and accountability/attribution.
2. Explain the definition and core security properties of a **cryptographic hash function**.
3. Distinguish **preimage resistance**, **second-preimage resistance**, and **collision resistance**.
4. Understand the ideal \(2^n\) brute-force baseline and the **birthday bound \(2^{n/2}\)**.
5. Know when to choose **SHA-256, SHA-3, SHA-512, BLAKE2**, and why **MD5/SHA-1** are unsuitable wherever collision resistance is needed.
6. Distinguish **ordinary checksums**, cryptographic hashes, and **keyed hashes**.
7. Explain why a file's hash hosted on the same compromised server **cannot authenticate the publisher**.
8. Understand **HMAC** and how HMAC differs from ad-hoc key-plus-message concatenation before hashing.
9. Create and verify HMACs using Python's `hashlib`, `hmac`, and `compare_digest`.
10. Explain **shared-secret authentication**, MAC limits, and risks when too many parties share one key.
11. Design anti-**replay attack** defenses via nonces, timestamps, counters, sequence numbers, or operation IDs.
12. Determine **which bytes** to authenticate—headers, canonicalization order, body, and request target.
13. Explain digital signatures via **private key, public key, signing, and verification**.
14. Distinguish signature families **Ed25519/EdDSA, ECDSA, RSA-PSS** and the hazards of weak randomness or wrong schemes.
15. Understand the role of **certificates, PKI, trust anchors, and key rotation**.
16. Distinguish **digital signatures, asymmetric encryption, symmetric encryption, and AEAD**.
17. Understand why password storage needs **dedicated password hashing/KDFs** such as Argon2id instead of plain SHA-256.
18. Analyze architectures using **manifests, Merkle trees, content addressing, artifact signing, and authenticated updates**.
19. Identify flaws such as **key substitution, downgrade, canonicalization mismatch, algorithm confusion, timing leaks, and key reuse**.
20. Apply these mechanisms across webhooks, APIs, learning credentials, durable storage, and software distribution.

## 2. Four Frequently Confused Security Goals

| Goal | Question | Example |
| --- | --- | --- |
| **Integrity** | Was data altered unexpectedly? | Lecture file modified by one byte |
| **Authenticity** | Did data originate from an authorized key/party? | Webhook sent by a legitimate partner |
| **Confidentiality** | Can unauthorized parties read the content? | Private exam grades |
| **Non-repudiation / Accountability** | Is there sufficient evidence tying an action to a principal under a legal/operational model? | Document signed under an organizational key |

### 2.1. Integrity Is Not Automatically Authentication

If a client obtains data \(m\) and hash \(H(m)\), comparing digests detects changes **relative to that expected hash**. However, if an attacker can replace both the file and the hash the client trusts, the check still passes.

### 2.2. Authentication Is Not Automatically Confidentiality

A valid HMAC protects integrity and source authenticity without **hiding message contents**. A digitally signed request remains readable by everyone unless encrypted separately.

### 2.3. Digital Signatures Do Not Guarantee Business Truth or Legality Alone

A mathematically valid signature proves only that the private key matching the verification public key signed those bytes. Attributing **organizational legal responsibility** still demands identity bindings, trust policies, key custody controls, and contextual evidence.

### 2.4. The Threat Model Drives the Choice

A file corrupted during download requires different controls from a message forged by an active adversary. Before selecting primitives, define **what an adversary can read, alter, substitute, replay, delay, or which keys they might compromise**.

## 3. From Information to Byte Sequences

Cryptographic algorithms operate on **byte sequences** defined by specs and protocols. Application strings must encode cleanly to bytes prior to hashing, MACing, or signing.

Python example:

~~~python
message = "An toàn thông tin"
raw = message.encode("utf-8")

print(type(raw))       # <class 'bytes'>
print(len(message))    # Number of Unicode code points in Python
print(len(raw))        # Number of UTF-8 bytes; may be larger
~~~

### 3.1. Identical Visual Text Need Not Mean Identical Bytes

Unicode can represent certain characters via multiple visually equivalent byte sequences. Differences in LF vs. CRLF newlines, whitespace, case, and JSON key order likewise shift raw bytes.

### 3.2. Hash Functions Do Not "Understand Semantics"

Two documents expressing identical business meaning with differing byte serializations normally yield different digests. **Protecting bytes** differs from **protecting business meaning**.

### 3.3. Representation Rules Belong to the Contract

If a sender signs raw JSON and the receiver parses and re-serializes before verifying, both sides may verify different byte sequences. Explicitly specify whether signatures cover **raw wire bytes or a canonical representation**.

### 3.4. Never Hash Arbitrary Python Objects with Built-In `hash()`

Python's built-in `hash()` serves internal hash tables (with randomized seeds per run) and is not a stable cryptographic hash. Always use `hashlib` with explicitly defined byte encodings.

## 4. What Is a Cryptographic Hash Function?

A cryptographic hash maps arbitrary-length byte inputs to a fixed-size **digest** (or configurable output size in extendable-output variants).

Notation:

\[
H:\{0,1\}^{*}\rightarrow\{0,1\}^{n}.
\]

where:

- \(\{0,1\}^{*}\): all finite bit strings.
- \(n\): digest length in bits.
- \(H(m)\): digest of message \(m\).

For instance, SHA-256 outputs **256 bits = 32 bytes = 64 hexadecimal characters** in hex notation.

### 4.1. Deterministic

Given the same algorithm and **identical input bytes**, the digest is always identical.

### 4.2. Avalanche Effect

Flipping a single input bit normally changes roughly half the output bits unpredictably. While valuable structurally, the avalanche effect **does not replace formal preimage or collision definitions**.

### 4.3. A Digest Is Not Compressed Reversible Data

Hashing is a many-to-one mapping. No general algorithm can "decrypt SHA-256" back into arbitrary messages from 256 bits.

### 4.4. Collisions Mathematically Exist

Because possible inputs are infinite while outputs number \(2^n\), by the pigeonhole principle there exist \(m_1 \ne m_2\) with \(H(m_1)=H(m_2)\). Security demands that **finding useful collisions be computationally infeasible** for vetted algorithms.

## 5. Standard Python SHA-256 Example

~~~python
import hashlib

data = b"Hello, computer science!"
digest = hashlib.sha256(data).digest()
hex_digest = hashlib.sha256(data).hexdigest()

print("Digest bytes:", len(digest))       # 32
print("Hex characters:", len(hex_digest)) # 64
print("Digest:", hex_digest)
~~~

### 5.1. `digest` vs. `hexdigest`

- **`digest()`:** returns raw bytes suitable for passing into downstream protocols or MACs.
- **`hexdigest()`:** returns lowercase hex string encoding of the same digest, handy for display/storage.

Hex formatting **adds zero cryptographic strength**; each byte simply expands into two ASCII hex characters.

### 5.2. Inputs Must Be Bytes

~~~python
import hashlib

name = "Bài giảng số 1"
result = hashlib.sha256(name.encode("utf-8")).hexdigest()
print(result)
~~~

### 5.3. Never Hardcode Guessed Digests

Examples illustrate computation steps; learners run code locally to obtain exact digests rather than inventing dummy hex strings and claiming they match SHA-256 outputs.

### 5.4. SHA-256 Does Not Hide Low-Entropy Content

If a message has low entropy, attackers can hash candidate guesses and compare digests. Thus **hashing never replaces encryption** when confidentiality is required.

## 6. Preimage Resistance: Hard to Invert

**Preimage resistance** states: given digest \(y\), it is computationally infeasible to find any input \(m\) such that:

\[
H(m)=y.
\]

For an ideal \(n\)-bit hash and random high-entropy target, brute force costs around \(2^n\) evaluations.

### 6.1. Why "Preimage"?

An attacker sees only the hash output and tries finding an input that maps to it. With SHA-256 and high-entropy inputs, inverting directly remains infeasible under current knowledge.

### 6.2. Not All Hashed Secrets Are Safe

Password `"123456"` comes from a tiny search space. Attackers don't "invert SHA-256"—they simply hash common candidate passwords and look up matches.

### 6.3. Security Depends on Input Distribution

Secrecy of a hashed input hinges on **how hard it is to guess acceptable inputs**, not solely on digest bit length \(n\). That is why passwords demand specialized password hashing and rate limits.

## 7. Second-Preimage Resistance: Hard to Forge a Twin for a Given Input

Given a specific fixed message \(m_1\), an adversary seeks:

\[
m_2\ne m_1 \quad\text{such that}\quad H(m_2)=H(m_1).
\]

This is a **second-preimage attack**.

### 7.1. Differs from General Collision Attacks

In second-preimage resistance, \(m_1\) is fixed ahead of time; the attacker cannot craft both inputs freely.

### 7.2. Ideal \(n\)-Bit Baseline

For fixed targets under standard conditions, cost scales around \(2^n\) ideally (though long-message structural subtleties exist in Merkle–Damgård hashes, so avoid treating simple bounds as theorems across every construction).

### 7.3. Practical Use Case

Once a software release digest is legitimately published and verified, second-preimage resistance protects against replacing the release file with another file sharing that exact digest—**provided the expected digest itself came from a trusted channel**.

## 8. Collision Resistance: Hard to Find Any Two Inputs Sharing a Digest

In a **collision attack**, the adversary freely chooses both inputs:

\[
m_1\ne m_2,\qquad H(m_1)=H(m_2).
\]

### 8.1. The Birthday Bound

For an ideal \(n\)-bit hash output, finding any collision scales roughly as:

\[
O(2^{n/2}).
\]

This is vastly smaller than the \(2^n\) cost of brute-forcing a preimage.

### 8.2. Example for \(n=256\)

An ideal 256-bit hash yields roughly \(2^{128}\) collision work—not \(2^{256}\). This represents an **ideal collision-strength estimate**, not a fixed runtime guaranteed across every implementation or adversary.

### 8.3. Why It Matters When Signing Hashes

Signature schemes typically sign a digest internally. If attackers manufacture **two conflicting documents sharing one digest**, they can trick a signer into signing the benign document and substitute the harmful one sharing the signature.

### 8.4. Weakened Collision Resistance Does Not Break Every Non-Security Use Identically

Actual exposure depends on usage, chosen-prefix control, and threat model. Still, **never use MD5 or SHA-1 whenever modern collision resistance is needed**.

## 9. Summary of the Three Security Properties

| Property | What Adversary Knows / Chooses | Objective | Ideal \(n\)-Bit Cost |
| --- | --- | --- | --- |
| **Preimage** | Target digest | Find any message matching digest | \(\approx 2^n\) |
| **Second preimage** | Fixed message \(m_1\) | Find distinct \(m_2\) matching \(H(m_1)\) | \(\approx 2^n\) baseline |
| **Collision** | Freely picks both messages | Find any colliding pair | \(\approx 2^{n/2}\) |

### 9.1. Never Count Hex Characters as Security Bits

SHA-256 outputs 64 hex characters, yet its digest stays **256 bits**, offering roughly **128-bit collision strength** ideally.

### 9.2. Length Does Not Excuse a Broken Algorithm

A long digest cannot rescue a flawed hash construction or buggy implementation.

### 9.3. Uniform Output Does Not Prove Collision Security

Good avalanche behavior alone does not prove collision security against adversaries. Choose **vetted, standardized cryptographic hash families**.

## 10. Common Hash Algorithms and How to Choose

| Algorithm / Family | Typical Output Sizes | Key Notes |
| --- | --- | --- |
| **SHA-256** | 256 bits | Widely adopted default for general data digests |
| **SHA-512** | 512 bits | SHA-2 family; different block/word parameters from SHA-256 |
| **SHA-384** | 384 bits | Truncated variant of SHA-512 in SHA-2 |
| **SHA3-256** | 256 bits | SHA-3 / Keccak sponge design, structurally independent from SHA-2 |
| **SHAKE128 / SHAKE256** | Variable output length | XOF requiring explicit output-length and goal design |
| **BLAKE2b / BLAKE2s** | Configurable sizes | Modern fast hash with built-in keyed mode |
| **MD5** | 128 bits | Broken for collision resistance; avoid in security |
| **SHA-1** | 160 bits | Practical collision attacks demonstrated; avoid for new security digests/signatures |

### 10.1. Why Never Use MD5 for Software Integrity?

Practical chosen-prefix collision tools exist for MD5. Against prepared inputs, MD5 fails modern signature and release verification needs.

### 10.2. SHA-1 in Legacy Systems

Some legacy tools still use SHA-1 in non-adversarial or compatibility paths. That **is never a reason to adopt SHA-1 in new adversarial threat models**.

### 10.3. SHA-256 and SHA3-256 Output Different Digests

Identical bytes hashed under SHA-256 vs. SHA3-256 produce distinct digests. Always specify an explicit **algorithm identifier**, never merely "256-bit hash."

### 10.4. Never Arbitrarily Truncate Digests

Protocol-standardized truncations exist carefully analyzed, yet cutting digests shrinks collision and preimage margins. Pick sizes per standard and threat model rather than slicing bytes casually.

## 11. Checksums, CRCs, and Cryptographic Hashes Differ

Checksums such as **CRC32** excel at catching accidental noise in storage and transmission.

| Tool | Primary Purpose | Resists Active Adversary? |
| --- | --- | --- |
| **Simple checksum** | Detect accidental errors | Not designed for adversaries |
| **CRC** | Catch common bit-burst transmission errors | Never replace MACs |
| **Cryptographic hash** | Preimage/collision-resistant digest under assumptions | Cryptographic properties, yet does not authenticate origin alone |
| **MAC** | Integrity + origin authentication with shared secret | Yes, within shared-key scope |
| **Digital signature** | Integrity + origin authentication via trusted public keys | Yes, within key/trust scope |

### 11.1. CRCs Remain Very Useful

Disk formats, archives, and network frames rely on CRCs for fast bit-error checks. Trouble arises only when **treating CRCs as tamper-proof security tags**.

### 11.2. Longer Unkeyed Hashes Never Turn Into MACs

SHA-512 uses no secret key; an attacker altering data can trivially recompute SHA-512 over their altered version.

### 11.3. Layer Mechanisms Properly

Downloads may check CRCs for transport errors while checking a **signed manifest** to verify expected cryptographic digests came from the authentic publisher.

## 12. Why Expected File Hashes Must Come from a Trusted Source

Suppose a user downloads both:

~~~text
lesson.zip
lesson.zip.sha256
~~~

from the same compromised mirror. An attacker can swap **both the ZIP and the `.sha256` file**, passing digest comparison while delivering tampered software.

~~~mermaid
flowchart TD
    D["Download data"] --> H["Compute SHA-256 of data"]
    T["Expected hash value"] --> TRUST{"Is hash source authenticated?"}
    H --> CMP["Compare digests"]
    TRUST --> CMP
    CMP --> EQ{"Digests match?"}
    EQ -->|No| FAIL["Mismatch detected"]
    EQ -->|Yes + trusted digest| PASS["Integrity verified against expected release"]
    EQ -->|Yes + untrusted digest| UNCERTAIN["Publisher authenticity unproven"]
~~~

### 12.1. What Hashing Does Well

When the expected digest comes via an **independently authenticated channel** or a properly signed manifest, hashing reliably detects altered bytes.

### 12.2. What HTTPS Solves

HTTPS authenticates the TLS endpoint hostname and protects wire bytes on that leg. Yet if the origin host or publisher account was breached, HTTPS **does not prove the hosted files represent an approved release**.

### 12.3. Signed Manifests

Organizations sign release metadata bundling filename, digest, version, expiration, and scope. Clients verify the signature with a **trusted public key** before trusting file digests.

## 13. Streaming Hashes for Large Files

Never read multi-gigabyte files entirely into RAM just to compute SHA-256.

~~~python
from pathlib import Path
import hashlib

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while True:
            chunk = file.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()

# Example with a caller-specified safe local path:
# print(sha256_file(Path("lesson.zip")))
~~~

### 13.1. Why Does Chunking Yield the Exact Same Digest?

Streaming hash APIs maintain internal compression state across contiguous bytes. Calling `update()` iteratively yields the identical digest as hashing the full byte stream at once.

### 13.2. Complexity

For \(n\) input bytes, hashing takes \(O(n)\) time reading all bytes. Streaming lowers **extra working memory** to \(O(\text{chunk size} + \text{hash state})\), without eliminating read I/O cost.

### 13.3. Guard Against Post-Check Modification

If files can change between hashing and execution, **TOCTOU (time-of-check to time-of-use)** risks appear. Secure directory permissions, use atomic renames, or hash verified immutable copies.

### 13.4. Never Execute Code Merely Because a Self-Computed Checksum Matched an Adjacent Hash

Always verify the **trust source of the expected digest** before making trust decisions.

## 14. Password Hashing Is Not Plain SHA-256

User passwords hold **far lower entropy** than random 256-bit keys. Storing:

~~~text
SHA256(password)
~~~

lets anyone stealing the DB test vast password lists against stolen hashes at high speed.

### 14.1. Purpose-Built Password Hashing / KDFs

Use a dedicated **password hashing** algorithm engineered to make offline guessing expensive—such as **Argon2id** with tuned cost settings (or approved scrypt/bcrypt/PBKDF2 per system rules).

### 14.2. Salts

A salt is a **unique random value per password record** fed into password hashing:

- Ensures identical passwords yield different stored hashes.
- Thwarts bulk precomputed rainbow/lookup tables.
- Does not need to be secret.

### 14.3. Peppers

A pepper is an optional secret kept **outside the password database** (e.g., in KMS/secret vault). Peppers complement—never replace—unique salts and slow password KDFs.

### 14.4. Why Not Replace Password KDFs with HMAC?

HMAC is a fast MAC meant for message authentication, **not slowing down millions of guesses against weak passwords**. It never substitutes for Argon2id.

### 14.5. Core Distinction

**Data integrity hashing and password hashing address completely different problems**, even though both invoke cryptographic primitives.

## 15. Unkeyed Hashes and Message Forgery

Broken API design:

~~~text
Request:
  body = {"courseId":42}
  digest = SHA256(body)
~~~

The server recomputes `SHA256(body)` and compares. Changing `courseId=99`, an attacker simply computes **`SHA256(new body)`** and updates the digest field.

### 15.1. What Is Missing?

There is no **secret or trust anchor** distinguishing authorized senders from attackers who control both payload and digest.

### 15.2. Appropriate Choices

- Two systems sharing a **secret key**: use a MAC, typically HMAC.
- Many verifiers lacking signing authority: use digital signatures with authenticated public keys.
- Secrecy in transit/payloads: use TLS, AEAD, or suitable encryption.

### 15.3. Tamper Protection Requires More Than Matching Digests

Equality checks prove zero origin authenticity when untrusted senders supply both data and expected hash.

## 16. MAC: Message Authentication Code

A **MAC** is a keyed algorithm producing a tag from a secret key and message:

\[
t = \operatorname{MAC}_K(m).
\]

A receiver holding shared key \(K\) verifies:

\[
\operatorname{Verify}_K(m,t)\in\{\text{accept},\text{reject}\}.
\]

### 16.1. Protection Goal

Under standard security models, an adversary **lacking \(K\)** cannot forge a valid tag for a new message.

### 16.2. Key Sharing Limits Author Attribution

Because both A and B hold \(K\), cryptographically **either A or B can generate valid MACs**. A MAC never proves to a third party that strictly A produced the message.

### 16.3. MACs Do Not Encrypt Payloads

~~~text
message:  "userId=42&role=student"
tag:      MAC_K(message)
~~~

Eavesdroppers read plaintext messages freely when protocols omit encryption, even though they cannot forge modified messages without \(K\).

### 16.4. Bind the Exact Message Scope

If a MAC covers only the body while omitting **HTTP method, path, or timestamp**, attackers may replay or shift the signed body across contexts unless the server checks scope.

## 17. HMAC: Building a MAC Safely from Hash Functions

**HMAC (Hash-based Message Authentication Code)** is a standardized construction combining a hash function with a secret key—avoiding ad-hoc concatenation hazards.

For hash \(H\):

\[
\operatorname{HMAC}_K(m)
=H\big((K'\oplus opad)\,\|\,H((K'\oplus ipad)\,\|\,m)\big).
\]

where:

- \(K'\) is the key padded/hashed to block size per HMAC spec.
- \(ipad\), \(opad\) are fixed constant byte pads.
- \(\|\) denotes byte concatenation.
- \(\oplus\) denotes bitwise XOR.

### 17.1. Why Nest Inner and Outer Hashes?

HMAC's double-hash construction neutralizes **length-extension** and structural weaknesses encountered when naively concatenating keys and messages.

### 17.2. HMAC-SHA256

Applies HMAC with SHA-256, outputting a **32-byte** tag (though protocols occasionally define bounded safe truncation).

### 17.3. Never Hand-Roll HMAC

Understand the formula conceptually—**never reimplement XOR padding manually**. Use standard libraries to avoid padding, key-length, and timing flaws.

### 17.4. Strong Hashes Cannot Rescue Leaked Keys

If \(K\) leaks, attackers forge arbitrary valid HMAC-SHA256 tags effortlessly regardless of SHA-256 strength.

## 18. Python HMAC Creation and Verification

~~~python
import hashlib
import hmac
import secrets

# Generate random keys strictly at runtime.
secret_key = secrets.token_bytes(32)
message = b"POST\n/api/enrollments\ncourseId=42"

tag = hmac.new(
    secret_key,
    message,
    hashlib.sha256,
).digest()

# Simulate receiver holding the same key:
received_message = message
received_tag = tag

expected = hmac.new(
    secret_key,
    received_message,
    hashlib.sha256,
).digest()

valid = hmac.compare_digest(expected, received_tag)
print("HMAC valid:", valid)  # True

# When data is modified:
tampered = b"POST\n/api/enrollments\ncourseId=99"
tampered_expected = hmac.new(
    secret_key,
    tampered,
    hashlib.sha256,
).digest()
print(hmac.compare_digest(tampered_expected, tag))  # False
~~~

### 18.1. Why `secrets`?

`secrets.token_bytes` uses OS CSPRNGs suited for cryptographic secrets. Never use `random.Random` or system timestamps for MAC keys.

### 18.2. Why `compare_digest`?

Standard equality checks can short-circuit on the first mismatched byte, leaking timing side channels. `hmac.compare_digest` mitigates byte-mismatch timing leaks.

### 18.3. `compare_digest` Does Not Fix Every Side Channel

Input lengths, types, parsing errors, and surrounding branches can still leak timing signals. Enforce strict tag-length checks, types, canonical parsing, and bounds.

### 18.4. This Demo Does Not Stop Replay

Valid `(message, tag)` pairs captured once can be re-submitted identically. **MACs authenticate byte integrity, not one-time usage.**

## 19. A MAC Does Not Prove "Only the Sender Could Create It"

Suppose Service A sends messages to Service B sharing key \(K\):

~~~text
A holds K -> can compute HMAC_K(message)
B holds K -> can compute HMAC_K(message)
Attacker without K -> cannot feasibly forge tags for new messages
~~~

### 19.1. Authenticating Within a Shared-Key Group

A valid MAC proves a message came from **some holder of \(K\)** (or was replayed from one), assuming \(K\) stayed secret.

### 19.2. Why No Public Verification?

Any third party given \(K\) to verify HMAC tags **also gains the ability to forge tags**. Thus HMACs cannot prove sole authorship to outside parties.

### 19.3. Limit Key Sharing Scope

If 100 microservices share one HMAC key, compromising one lets it impersonate all others. Issue pairwise or purpose-scoped keys to contain blast radius.

### 19.4. MACs Do Not Authenticate Human Users Automatically

Service A holding \(K\) proves a request originated from that service key—**not which human user clicked a button**. Enforce user sessions, authorization, and audits alongside service auth.

## 20. Never Build a DIY MAC by Concatenating Key and Message

Risky construction:

~~~text
tag = SHA256(secret_key || message)
~~~

For Merkle–Damgård hashes like SHA-256, naive prefix-MACs expose **length-extension attacks** under standard conditions.

### 20.1. Length-Extension Intuition

Knowing `H(key || message)` and total padded length, an attacker exploits internal hash chaining state to emit a valid digest for:

~~~text
key || message || padding || attacker_controlled_suffix
~~~

**without knowing `key`**, whenever servers accept extended payloads.

### 20.2. Practical Nuance

SHA-3 and HMAC resist this differently from Merkle–Damgård hashes. Regardless, **there is zero reason to invent custom prefix-MACs** instead of using HMAC.

### 20.3. Is `SHA256(message || key)` Equivalent to HMAC?

No. Reordering operands does not match HMAC's security proof. Stick to **HMAC-SHA256** or standardized MACs.

### 20.4. Unkeyed Hashes Still Serve Valid Roles

SHA-256 without a key remains right for deduplication or comparing against a trusted signed digest. Length extension applies to misusing unkeyed hashes as secret-prefix MACs, not hashing itself.

## 21. Signing/MACing HTTP Requests: Choose the Right Byte Scope

Webhooks often must authenticate **HTTP method, request target, timestamp, and body**, not merely parsed JSON fields.

Illustrative canonical input:

~~~text
METHOD
PATH_AND_QUERY
TIMESTAMP
BODY_SHA256_HEX
~~~

Example:

~~~text
POST
/api/webhooks/payment?mode=live
2026-11-29T10:00:00Z
c18a...digest...
~~~

### 21.1. Why Not MAC Only the Body?

`{"state":"paid"}` means something very different on `/payments/confirm` vs. `/orders/preview`. Authenticating only the body across shared-key endpoints invites **cross-context replay**.

### 21.2. Lock Down Canonical Request Format

Explicitly define:

- Uppercase vs. preserved HTTP method?
- Exact URL percent-encoding rules?
- Query parameter sorting and duplicate-key handling?
- Is `Host` / authority covered?
- Exact timestamp unit and format?
- Which headers are included and in what order?
- Raw wire body bytes vs. post-decompression?
- Newline characters, UTF-8 encoding, and delimiters?

### 21.3. Avoid Ambiguous Delimiterless Concatenation

Concatenating:

~~~text
a || bc
ab || c
~~~

collides across distinct tuples unless framed cleanly. Use **length prefixes, unambiguous canonical separators, or standard encodings**.

### 21.4. Hash/MAC Exact Wire Bytes on the Receiver

Never parse JSON and re-serialize assuming tags match. Webhook providers compute signatures over **exact raw request body bytes** prior to JSON parsing per provider specs.

## 22. Timestamped Webhook HMAC Example

This demo signs a message combining **timestamp** and **raw body** under an illustrative shared format:

~~~python
import hashlib
import hmac
import secrets
import time

SECRET = secrets.token_bytes(32)

def payload_to_sign(timestamp: str, body: bytes) -> bytes:
    # Timestamp string uses ASCII integer seconds.
    return timestamp.encode("ascii") + b"." + body

def sign_webhook(timestamp: str, body: bytes) -> str:
    return hmac.new(
        SECRET,
        payload_to_sign(timestamp, body),
        hashlib.sha256,
    ).hexdigest()

def verify_webhook(
    timestamp: str,
    body: bytes,
    provided_hex: str,
    now_seconds: int,
    max_skew_seconds: int = 300,
) -> bool:
    try:
        sent_at = int(timestamp)
    except (ValueError, TypeError):
        return False

    if abs(now_seconds - sent_at) > max_skew_seconds:
        return False

    if len(provided_hex) != 64:
        return False

    try:
        provided = bytes.fromhex(provided_hex)
    except ValueError:
        return False

    expected = hmac.new(
        SECRET,
        payload_to_sign(timestamp, body),
        hashlib.sha256,
    ).digest()
    return hmac.compare_digest(expected, provided)

body = b'{"eventId":"evt-1","status":"paid"}'
timestamp = str(int(time.time()))
tag = sign_webhook(timestamp, body)

assert verify_webhook(timestamp, body, tag, int(time.time()))
assert not verify_webhook(
    timestamp,
    b'{"eventId":"evt-1","status":"failed"}',
    tag,
    int(time.time()),
)
~~~

### 22.1. Timestamps Only Narrow the Replay Window

Inside a 300-second window, captured requests can still **replay identically**. Timestamps + HMAC alone never enforce once-only event execution.

### 22.2. Add Durable Event ID Deduplication

Where webhooks carry `eventId`, deduplicate by event ID inside database transactions so retries or replays never repeat business side effects.

### 22.3. Watch Clock Skew

Distributed hosts drift. Tune skew tolerances and monitor NTP synchronization rather than widening windows loosely just to silence false rejects.

### 22.4. Not a Universal Production Webhook Spec

Every provider defines custom signature headers, canonicalization, timestamp formats, secret rotation, and encodings. **Follow your specific provider's exact specification**, never copying this demo verbatim.

## 23. Replay Attacks and Anti-Replay Defenses

A **replay attack** captures a valid signed/MACed message and re-transmits it to trigger duplicate unintended effects.

~~~mermaid
sequenceDiagram
    participant C as Legitimate client
    participant A as Observing attacker
    participant S as Server
    C->>S: Valid Message + MAC
    C-->>A: Attacker captures copy on observable path
    A->>S: Replays old Message + MAC
    Note over S: Tag still validates without freshness/dedup checks
~~~

### 23.1. Timestamps

Limit acceptance to a narrow time window—helpful, yet **does not prevent replays inside that window**.

### 23.2. Nonces

Require unique one-time protocol nonces tracked on the server within the window, rejecting duplicates.

### 23.3. Sequence Numbers

Stateful channels track monotonically increasing sequence numbers or sliding replay windows per protocol.

### 23.4. Operation IDs

Side-effect endpoints like payments bind **business operation IDs / idempotency keys** to database unique constraints and transactions so each effect executes at most once.

### 23.5. Unused Random Nonces Do Nothing

Including a random nonce inside a MACed payload while the server **never stores or checks seen nonces** still permits infinite replays.

## 24. MAC Keys: Generation, Distribution, and Protection

Secure MACs demand **high-entropy secret keys** generated via CSPRNGs.

### 24.1. Never Use Human Passwords Directly as Keys

~~~text
"mysecret"
"123456"
"companyname2026"
~~~

are easily guessed and completely unsuitable as production HMAC keys.

### 24.2. Key Storage

Use secret managers, KMS, HSMs, or governed runtime secret injection. Keep keys out of source code, git commits, container images, and logs.

### 24.3. Key Distribution

Both creator and verifier must share the secret via authenticated, access-controlled channels.

### 24.4. Lifecycle

- Generate via CSPRNG.
- Assign **`key_id`** and scope.
- Enforce least privilege.
- Rotate periodically or on suspected exposure.
- Revoke immediately if compromised.
- Audit usage and investigate anomalies.

### 24.5. HMAC Keys Are Not Password Hashes

HMAC keys require **unpredictable random entropy**—never pipe user passwords straight into raw keys without appropriate KDFs.

## 25. Key Rotation and Key IDs

During rotation, systems often honor both old and new keys briefly for in-flight traffic:

~~~text
Key ID k2026-10: retired / verify-only during grace window
Key ID k2026-11: active / mints new tags
~~~

### 25.1. Do Not Brute-Try Unbounded Keys

A `key_id` header selects the verification key cleanly. Although `key_id` is public metadata, validate it strictly against trusted allowlisted keys and policies.

### 25.2. Scope Accepted Legacy Keys

Limit legacy keys to short grace windows and specific routes. Upon key compromise, **revoke immediately**—never leave breached keys enabled for "compatibility."

### 25.3. Key Rotation and Long-Lived Messages

Archived records requiring long-term verification need historical public verification keys/policies preserved, whereas retired shared MAC secrets require strict access controls and scheduled disposal.

### 25.4. Never Let Attackers Pick Arbitrary Algorithms

Sender-supplied `alg` headers must never coerce servers into **skipping verification** or switching to weak algorithms. Verifiers enforce allowed `(key, algorithm, context)` policies strictly.

## 26. Domain Separation: Never Reuse Signed Formats Across Purposes

Suppose two workflows share an HMAC key and payload layout:

~~~text
Role assignment: user=42, value=admin
Coupon issuance: user=42, value=admin
~~~

Without domain context, a valid tag minted for coupons can be replayed against role assignment.

### 26.1. Explicit Context in Authenticated Bytes

Example:

~~~text
"LEARNING_PLATFORM_ROLE_V1" || encoded_role_request
"LEARNING_PLATFORM_COUPON_V1" || encoded_coupon_request
~~~

with **canonical, collision-free prefixes and encodings**.

### 26.2. Separate Keys by Purpose

Prefer **independent keys** or context-bound HKDF subkeys per workflow instead of sharing one key globally.

### 26.3. Bind Protocol Versions Too

If V1 and V2 messages carry differing semantics, V1 tags must never validate under V2 parsers.

### 26.4. Domain Separation Does Not Replace Authentication

Clear prefixes stop cross-context confusion, yet anyone holding a leaked key can forge prefixed tags freely. Keep keys secret and scopes narrow.

## 27. Other MACs: CMAC, GMAC, KMAC, and Poly1305

HMAC is not the only MAC family:

| Mechanism | Basis | Notes |
| --- | --- | --- |
| **HMAC** | Cryptographic hash + key | Ubiquitous, standardized |
| **CMAC** | Block cipher (often AES-CMAC) | Rely on standard vetted APIs |
| **GMAC** | Authentication half of GCM | Depends strictly on never repeating nonces/IVs |
| **KMAC** | Keccak / SHA-3 native keyed construct | Standardized keyed sponge MAC |
| **Poly1305** | Universal-hash authenticator | Requires strict one-time per-message keys |

### 27.1. Obey Strict Nonce / One-Time-Key Rules

GMAC and Poly1305 carry critical **one-time key/nonce invariants**—violating them shatters authentication.

### 27.2. Prefer Complete AEAD Library Protocols

**ChaCha20-Poly1305** and **AES-GCM** package encryption and authentication safely together. Prefer vetted AEAD APIs over manually wiring primitives.

### 27.3. Never Swap Keys or Nonces Across Algorithms

Do not share keys or nonces across unrelated algorithms just because byte lengths happen to match.

## 28. How Hashes, MACs, and AEAD Differ

**AEAD (Authenticated Encryption with Associated Data)** delivers **payload encryption plus ciphertext/AAD integrity authentication** in one unified primitive:

\[
(c,t)=\operatorname{AEAD.Encrypt}_K(n,m,a),
\]

where:

- \(m\): confidential plaintext.
- \(n\): nonce.
- \(a\): associated data authenticated without encryption.
- \(c\): ciphertext.
- \(t\): authentication tag.

### 28.1. Bind Headers/Metadata in Associated Data

Include `record_id`, `version`, and `tenant_id` in AAD so encrypted payloads cannot be transplanted across tenants or records undetected.

### 28.2. AEAD Does Not Block Replay Automatically

Replaying identical `(n, c, a, t)` tuples still decrypts and verifies cleanly. Enforce **sequence/nonce tracking and idempotency** at application/protocol layers.

### 28.3. Nonce Reuse Is Catastrophic

In AES-GCM and ChaCha20-Poly1305, repeating a nonce under the same key can break confidentiality and forgery resistance. Follow library nonce generation/rotation contracts strictly.

### 28.4. When to Choose AEAD vs. MAC?

When requiring both **confidentiality and integrity**, choose AEAD. When content is public yet origin/integrity must be proven, choose MAC (shared secret) or digital signatures (public verification).

## 29. Digital Signatures: The Asymmetric Signing Model

A digital signature scheme defines three core operations:

1. **KeyGen:** generate private/public key pair.
2. **Sign:** sign message using private key.
3. **Verify:** check message and signature using public key.

Notation:

\[
(pk,sk)\leftarrow\operatorname{KeyGen}(),
\]

\[
\sigma\leftarrow\operatorname{Sign}_{sk}(m),
\]

\[
\operatorname{Verify}_{pk}(m,\sigma)\in\{\text{true},\text{false}\}.
\]

### 29.1. Who Can Verify?

Anyone holding the **authentic trusted public key** verifies signatures without needing the private key.

### 29.2. Is a Public Key Secret?

No—it is designed for distribution. Security depends on verifying **the public key genuinely belongs to the trusted identity/organization**.

### 29.3. Signatures Never Hide Content

Signed documents stay readable plaintext. Use encryption when secrecy is needed.

### 29.4. Signature Verification Is Conditional

A valid signature confirms use of the corresponding private key under algorithm assumptions. Binding that key to a human or organization depends on PKI, identity proofing, and key custody.

## 30. Digital Signatures vs. MACs

| Aspect | MAC (e.g., HMAC) | Digital Signature |
| --- | --- | --- |
| Secret kept private | Shared secret \(K\) | Private signing key \(sk\) |
| Verification key | Same shared \(K\) | Public key \(pk\) |
| Verifiers | Parties holding \(K\) | Arbitrarily many holding trusted \(pk\) |
| Can verifier forge? | Yes, since verifier knows \(K\) | No, knowing \(pk\) cannot sign |
| Third-party proof | Weak due to shared secret | Possible with valid identity trust binding |
| Typical compute cost | Usually low | Higher than MAC depending on algorithm |
| Key management | Secure shared-secret distribution | Public-key trust/PKI + private key custody |
| Content secrecy | No | No |
| Built-in anti-replay | No | No |

### 30.1. MACs Fit Tight Service-to-Service Links

Co-managed internal services can use HMAC effectively while protecting shared secrets carefully.

### 30.2. Signatures Fit Broad Public Verification

An organization signs software releases; thousands of users verify via public keys **without ever receiving permission to sign new releases**.

### 30.3. Do Not Assume Fixed Performance Ratios

Ed25519, ECDSA, RSA-PSS, message sizes, pre-hashing, and hardware acceleration vary widely—benchmark if throughput matters.

## 31. Signing and Verification Flow

~~~mermaid
sequenceDiagram
    participant A as Publisher / Signer
    participant V as Verifier
    A->>A: Holds private key sk and public key pk
    A->>A: signature = Sign(sk, document bytes)
    A-->>V: document + signature + key identifier
    V->>V: Fetch trusted public key from trust store
    V->>V: Verify(pk, document bytes, signature)
    V-->>V: Accept only if key, message, and policy match
~~~

### 31.1. Altering One Byte

Modifying signed bytes breaks signature verification cleanly under sound implementations.

### 31.2. Swapping the Public Key

If an attacker supplies tampered bytes, a matching forged signature, **and their own public key** to an unanchored verifier, math passes against the attacker's key. Therefore **trust stores / key bindings are mandatory**.

### 31.3. Bind Business Context

Signing bare text bytes does not specify whether a document is a **course certificate** or an **unrelated contract**. Include metadata: issuer, document type, version, subject, timestamp, expiry, and scope.

### 31.4. Enforce Algorithm and Parameter Allowlists

Verifiers must dictate allowed algorithms per key—never letting incoming payloads switch Ed25519 down to `"none"` or weak schemes.

## 32. Ed25519/EdDSA, ECDSA, and RSA-PSS

Three mainstream signature families have distinct models:

| Algorithm Family | Characteristics | Key Things to Watch |
| --- | --- | --- |
| **Ed25519 (EdDSA)** | Standardized Edwards elliptic-curve signatures | Follow exact API, byte framing, and key serialization |
| **ECDSA** | Elliptic-curve signatures over selected curves | Severe key compromise if signing nonce/RNG repeats or leaks |
| **RSA-PSS** | Standardized probabilistic RSA padding scheme | Select appropriate modulus, hash, padding, and policy |
| **RSA PKCS#1 v1.5 signature** | Legacy RSA signature format still seen in older tools | Enforce strict verification and migration; prefer newer schemes for new designs |

### 32.1. Why Is Ed25519 Convenient?

Ed25519 exposes fewer hazardous parameter knobs, deterministic/safe nonce handling, and compact keys/signatures. Still protect **private keys strictly** and verify via standard libraries.

### 32.2. ECDSA Nonce Safety Is Critical

In ECDSA, reusing or leaking a signing nonce \(k\) across messages lets attackers algebraically recover the private key. Never implement ECDSA RNG or signing math by hand.

### 32.3. RSA-PSS Is Not Raw RSA Encryption

RSA defines separate padding/verification specs for encryption vs. signatures; **never substitute raw modular exponentiation** for RSA-PSS or RSA-OAEP.

### 32.4. Choose per Protocol Ecosystem

TLS, X.509 certificates, artifact signing, tokens, and embedded devices support differing curves/algorithms. Factor **interoperability and policy** into selection.

## 33. Ed25519 Example with a Dedicated Library

Python's standard library offers no high-level Ed25519 API comparable to `hashlib/hmac`. This demo uses the third-party **cryptography** package, installed from trusted sources and tracked as a managed dependency.

~~~python
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

# Demo: generate ephemeral keys in RAM. Never hardcode secrets.
private_key = Ed25519PrivateKey.generate()
public_key = private_key.public_key()

document = b"certificate-id=123;course-id=42"
signature = private_key.sign(document)

try:
    public_key.verify(signature, document)
    print("Valid signature")
except InvalidSignature:
    print("Invalid signature")

tampered = b"certificate-id=123;course-id=99"
try:
    public_key.verify(signature, tampered)
    print("Unexpected: valid")
except InvalidSignature:
    print("Tampered document rejected")
~~~

### 33.1. What Does This Demo Verify?

The library verifies the signature over exact `document` bytes under the matching `(private_key, public_key)` pair.

### 33.2. What Remains Unhandled?

- Does not prove the public key belongs to the issuing organization.
- Does not persist keys safely or protect private keys inside HSM/KMS.
- Does not handle certificate expiration or revocation.
- Does not prevent replaying a valid document into a different context.
- Does not define canonical certificate serialization.

### 33.3. Never Log Private Keys

In real systems, signing private keys are crown jewels—keep them out of stdout, logs, and plain source files.

### 33.4. Never Use Ephemeral Startup Keys for Long-Lived Signatures

If public keys change on every server restart, previously issued signatures fail verification. Maintain **persistent key lifecycles, key IDs, and durable trust stores**.

## 34. Digital Signatures Are Not "Encryption with a Private Key"

A common oversimplification claims "signing = encrypting a hash with your private key." That mental model misleads learners badly on **Ed25519, ECDSA, and modern signature padding**.

### 34.1. Signing and Encryption Have Distinct Purposes

- **Digital signature:** authenticate messages under public keys.
- **Public-key encryption:** encrypt confidential data for the matching private key.
- **Symmetric encryption / AEAD:** share secret key to protect secrecy and integrity.
- **Hash:** compute unkeyed digest.

### 34.2. Never Substitute Encryption Primitives for Signatures

Possessing an RSA key pair does not make arbitrary "private-key transforms" safe signatures. Always call **dedicated standardized signature schemes and verifiers**.

### 34.3. Signatures Do Not Prove Freshness

Old signatures remain mathematically valid indefinitely. When credentials expire or get revoked, policies must verify **timestamps, revocation status, and context**, not merely `Verify == True`.

## 35. Certificates, PKI, and Trust Anchors

**Public Key Infrastructure (PKI)** organizes how public keys bind to identities and distribute trust through certificates and policies.

Web TLS example:

~~~text
System-trusted Root CA
    ↓ signs intermediate CA cert
Intermediate CA
    ↓ signs server cert
learning.example certificate
    ↓ binds public key and host identities
Client verifies chain, hostname, validity dates, and policy
~~~

### 35.1. What Is a Certificate?

An X.509 certificate bundles a public key, identity claims, validity period, key usage extensions, and issuer signature—far more than "just a public key file."

### 35.2. Trust Anchors

A root CA or pinned anchor explicitly trusted in client trust stores. Signature chains prove nothing unless **terminated at an authorized trust anchor**.

### 35.3. Hostname Verification

A validly signed certificate for **other.example** never proves a server is **learning.example**. TLS clients enforce hostname/SAN matching strictly.

### 35.4. Expiration and Revocation

Certificates expire or get revoked (OCSP/CRL). Handling revocation and offline states varies across ecosystems; **passing signature math never guarantees valid certificate status**.

### 35.5. TLS Certificates Differ from Learning Certificates

An **HTTPS certificate** authenticates network endpoints in TLS. A **course completion certificate** is a signed domain credential authenticating the academic issuer; though both rely on digital signatures, their semantics differ completely.

## 36. Binding Public Keys to Identities Is Mandatory

Suppose a client receives:

~~~text
document = "User A completed Course X"
signature = ...
public_key = ...
~~~

If attackers generate all three—document, signature, and `public_key`—math succeeds, **proving only that the attacker signed with their own key**.

### 36.1. Anchor Trust Independently

- Bundle trusted public keys inside the app via authenticated release channels.
- Verify X.509 certificate chains up to trusted root CAs.
- Verify public-key fingerprints over independent authenticated channels.
- Fetch registries signed by an already-trusted root key.

### 36.2. TOFU: Trust On First Use

Some tools remember a peer key on initial contact and alert if it later changes. TOFU accepts first-connection interception risk and is **not equivalent to CA PKI or out-of-band key verification**.

### 36.3. Key Pinning Carries Operational Trade-Offs

Pinning keys curtails rogue CA swaps yet complicates legitimate rotation and recovery; maintain backup pins and migration windows.

### 36.4. Never Accept Unbound Keys Bundled Inside the Untrusted Message

That invites trivial **key substitution**: attackers sign forged payloads with self-minted keys attached alongside.

## 37. Canonicalization in JSON, URL, and Document Signatures

Signing **raw bytes** differs fundamentally from signing **"logical JSON content."**

Two JSON payloads represent identical data with different byte strings:

~~~json
{"courseId":42,"studentId":7}
~~~

~~~json
{
  "studentId": 7,
  "courseId": 42
}
~~~

### 37.1. Common Divergence Causes

- JSON key ordering.
- Whitespace and line endings.
- Numeric formatting (`1`, `1.0`, huge integers).
- Unicode normalization and string escaping.
- URL percent-encoding, query parameter sorting, duplicate keys.
- Header casing and folding whitespace.
- Type coercion post-parse (number vs. string).

### 37.2. Two Viable Options

**Option A:** sign exact raw bytes and verify exact raw bytes before parsing/re-serializing.

**Option B:** adopt a well-defined **canonical serialization specification** supported consistently across all sender/verifier languages.

### 37.3. Never Assume `JSON.stringify` Is Canonical

Languages and serializers vary on key ordering, float formatting, and Unicode escaping. Use formal canonicalization standards whenever logical canonical signing is needed.

### 37.4. Verify Before or After Parsing?

For signed webhooks, verify signatures over **raw wire bytes** per provider documentation before trusting parsed structures. Afterward, still validate schemas and policies strictly.

## 38. JWT, JWS, and Algorithm Confusion Flaws

**JSON Web Signature (JWS)** represents signed or MACed payloads; **JWT** tokens use JWS or JWE envelopes depending on architecture.

### 38.1. JWT Does Not Mean Encrypted

Compact JWS tokens simply **Base64url-encode** headers and claims—anyone holding the token reads its payload freely unless wrapped with encryption (JWE).

### 38.2. Signature Verification Alone Is Insufficient

Verifiers must validate:

- Algorithm matches an explicit server **allowlist** tied to the configured key.
- `kid` selects strictly from **trusted server-side keys**, never fetching arbitrary attacker-controlled URLs.
- `iss`, `aud`, `sub`, `exp`, `nbf`, and domain claims per policy.
- Expected token type/use-case.
- Subject authorization against target resources.

### 38.3. Algorithm Confusion

Historic flaws let attackers manipulate headers (e.g., switching asymmetric RS256 verification into symmetric HS256 using the server's public key as HMAC secret, or specifying `"alg": "none"`). **Never let untrusted token headers dictate verification trust rules.**

### 38.4. Never Craft JWTs Manually by Concatenating Base64 Strings

Use maintained JOSE libraries configured with strict validation rules and comprehensive negative tests. Valid-looking formatting never implies verified tokens.

## 39. Non-Repudiation Requires More Than `Verify() == True`

Digital signatures yield third-party verifiable evidence without disclosing signing keys, yet **never claim every valid signature confers absolute legal non-repudiation automatically**.

### 39.1. Supporting Questions Required

- Was the private key held exclusively by the attributed signer?
- Could automated services or delegates invoke the HSM to sign?
- Was the public key authoritatively identity-bound?
- Could the key have leaked before or after signing?
- Did timestamps originate from trustworthy authorities?
- Were the exact document version and context formally approved?
- Do audit logs, auth checks, and legal policies corroborate?

### 39.2. MACs Lack Third-Party Attribution

Any party holding the shared MAC key can forge identical tags—marking a fundamental distinction between MACs and asymmetric signatures.

### 39.3. Signatures Alone Do Not Prove Human Intent

Malware invoking an internal signing API produces mathematically valid signatures without authorized human approval. Enforce **approval workflows, least privilege, and signing audits**.

### 39.4. Non-Repudiation Is an Evidentiary Conclusion

Cryptographic signatures supply vital math, while **process governance and trust anchors** determine real-world accountability.

## 40. Key Rotation, Revocation, and Long-Lived Signatures

An institution may sign thousands of credentials per year and rotate signing keys periodically.

### 40.1. Retain Old Public Keys While Old Credentials Need Verification

For long-lived certificates, verifiers need the **historical public key and trust policy valid at issuance**. Private keys can retire securely on schedule while non-secret public keys remain available for audit/verification.

### 40.2. When Private Keys Compromise

Adversaries can forge arbitrary items scoped to that key. Execute incident steps:

- Remove compromised key from active signing immediately.
- Publish revocation/advisory notices per policy.
- Bound the suspected compromise time window.
- Provision trusted replacement keys via authenticated channels.
- Instruct verifiers how to treat unverified or window-spanning artifacts.

### 40.3. Unverified Timestamps Do Not Prove When Signing Occurred

Payload strings like `"signed_at=..."` can be backdated by anyone holding the key. Where signing time is security-critical, pair with **trusted timestamping authorities** and archival proofs.

### 40.4. Algorithm Agility

Version formats so suites and keys upgrade smoothly, while **verifiers enforce strict accepted policies**—blocking attacker-induced downgrades.

## 41. Software Signing and Supply Chain Integrity

Software release pipelines typically:

1. Build release artifacts.
2. Hash each artifact securely.
3. Assemble a manifest listing **names, paths, versions, sizes, and digests**.
4. Sign the manifest with a protected release private key.
5. Publish artifacts, manifest, and signature.
6. Clients verify signer trust, metadata, manifest signature, and per-artifact digests.

~~~mermaid
flowchart TD
    ART["Release artifacts"] --> HASH["Compute SHA-256 per artifact"]
    HASH --> META["Manifest with version, path, digest, expiry"]
    META --> SIGN["Sign manifest with private key"]
    SIGN --> DELIVERY["Distribute artifacts + manifest + signature"]
    TRUST["Trusted public key / policy"] --> VERIFY["Verify signature & manifest"]
    DELIVERY --> VERIFY
    VERIFY --> CHECK["Verify each artifact hash & policy"]
    CHECK --> USE["Use only when all checks pass"]
~~~

### 41.1. Why Sign Manifests Instead of Isolated Loose Files?

Signed manifests bind **coherent file sets, paths, and versions**, catching swapped, missing, or version-mismatched artifacts. Per-file signatures also work when designed carefully.

### 41.2. Anti-Rollback / Anti-Replay

Valid signatures over **older vulnerable releases** remain valid. Clients enforcing anti-rollback check **monotonic versions, expirations, release channels, and update policies**.

### 41.3. Never Verify Unanchored Signatures

If attackers swap manifests alongside bogus public keys, local signature math passes. **Trust anchors** must live outside attacker-controlled distribution channels.

### 41.4. Context Binding

Bind file paths, package types, target architectures, tenants, and usage scopes so artifacts meant for one environment cannot masquerade in another.

## 42. Merkle Trees: Authenticating Datasets Efficiently via Hashes

A **Merkle tree** organizes hashes hierarchically where leaves hash data blocks and parent nodes hash child hashes deterministically.

Four-block illustration:

~~~text
                     Root = H(N12 || N34)
                           /         \
                  N12 = H(L1||L2)   N34 = H(L3||L4)
                    /    \             /    \
              L1=H(B1) L2=H(B2)   L3=H(B3) L4=H(B4)
~~~

### 42.1. Benefits

To verify **B3 belongs under an authentic Root**, a verifier needs only B3 plus sibling hashes along its root path (`L4`, `N12`) instead of downloading the whole dataset.

### 42.2. Proof Complexity

In a balanced binary tree of \(N\) leaves, inclusion proofs require **\(O(\log N)\)** sibling hashes—linking cryptography directly with trees and asymptotic complexity.

### 42.3. Roots Must Come from Trusted Sources

If an attacker freely picks both **Merkle root and proof**, they fabricate the whole tree. Proofs only carry security when the root itself is anchored via signatures, MACs, trusted channels, or committed consensus.

### 42.4. Domain Separation Between Leaves and Internal Nodes

Sound trees tag byte encodings distinctly for **leaves** vs. **internal nodes** (e.g., `0x00` vs. `0x01` prefixes) to prevent structural ambiguity/second-preimage tricks.

### 42.5. Merkle Trees Alone Do Not Prove Freshness

An outdated signed root remains cryptographically valid. Anti-rollback still demands **monotonic versions, trusted timestamps, or consensus policies**.

## 43. Content-Addressed Storage: Identifiers Derived from Digests

Storage systems often key blobs by content hash:

~~~text
object key = SHA256(content)
~~~

On read, systems re-hash retrieved bytes and assert equality against the key.

### 43.1. Great for Deduplication and Caching

Identical byte sequences share the identical key automatically via **content addressing**.

### 43.2. Keys Do Not Authenticate Ownership

Attackers can mint bogus content and supply its matching SHA-256 key. Client safety requires obtaining expected keys from **trusted signed manifests or authorized indexes**.

### 43.3. Guessable Inputs Leak Under Public Content Keys

If content is short or low-entropy private data, attackers knowing a key can hash candidate plaintexts and test matches. **Content addressing never provides confidentiality or anonymity.**

### 43.4. Does Not Replace Access Control

Knowing a blob's digest must never bypass authorization checks for private objects.

### 43.5. Digest Strength and Collision Resistance

Adversarial content stores demand collision-resistant cryptographic hashes—**never use CRC32 as a security content identifier**.

## 44. Hashing and Integrity Checks in Databases

An application might store:

~~~text
document_id
document_bytes
document_sha256
~~~

and recompute `SHA-256(document_bytes)` on reads to catch discrepancies.

### 44.1. What If Attacker Modifies Both Data and Hash?

Any account with `UPDATE` rights across both columns rewrites both consistently. Unkeyed DB hashes **cannot defend against adversaries able to modify both rows and digests**.

### 44.2. Stronger Integrity Under Active Threats

- Sign digests/manifests externally with private keys isolated outside DB privileges.
- Compute MACs using secret keys stored outside DB compromise scope.
- Anchor checkpoints/root hashes in independent tamper-resistant storage.
- Enforce append policies and independent audit logs.

### 44.3. Storage Integrity Does Not Replace Relational Constraints

Hashes never prove **`student_id` points to a real user** or **`courseId` belongs to the caller**. Foreign keys, unique constraints, schema rules, and transactions guard domain invariants.

### 44.4. Backups Need Authentication Too

Bundling SHA-256 digests beside backups detects bit rot. Against active tampering of both backups and checksums, use **signed manifests, external MAC secrets, or immutable backup vaults**.

## 45. TLS Protects Connections; Signatures Protect Artifacts

HTTPS secures bytes across the network between browsers and verified TLS endpoints. Once decrypted at proxies, app servers, or disk, persistence relies on backend controls.

### 45.1. End-to-End Boundaries

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS connection"| P["Reverse proxy"]
    P -->|"Internal connection"| S["Application service"]
    S --> DB["Database"]
    S --> STORE["Object storage"]
~~~

Where proxies terminate TLS, payloads are inspectable at proxies. Valid TLS **never replaces access controls or cryptographic signatures on persisted artifacts**.

### 45.2. When Are Content Signatures Needed Beyond TLS?

- Artifacts served through untrusted CDNs or mirrors.
- Files requiring publisher verification **after offline storage**.
- Third-party verification without sharing secrets.
- Future device firmware/software updates.

### 45.3. MACs Suit Trusted Internal Links

Between two co-owned internal services, HMAC pairs well alongside TLS—remembering shared secrets prevent public third-party proof.

### 45.4. No Single Primitive Replaces All Layers

TLS, MACs, digital signatures, transactions, authorization, and audits are **complementary layers**, never interchangeable aliases.

## 46. Designing Signed Course Completion Certificates

Suppose the platform issues completion records:

~~~json
{
  "certificateId": "cert-2026-0042",
  "issuer": "Learning Platform",
  "subjectId": "student-42",
  "courseId": "cs-fundamentals",
  "completedAt": "2026-11-20T09:00:00Z",
  "schemaVersion": 1
}
~~~

### 46.1. Define the Signed Payload

Specify canonical byte representation covering critical fields:

- Certificate ID.
- Issuer identity.
- Subject identifier.
- Course ID and completion timestamp.
- Schema version.
- Optional expiration/revocation status pointer.

### 46.2. Sign via Isolated Signing Service

Delegate signing to a dedicated **signing service** with tight permissions rather than scattering raw private keys across user-facing API workers.

### 46.3. What Must Verifiers Check?

1. Valid schema and canonical serialization.
2. Valid signature under matching public key.
3. Public key anchored to trusted issuer identity.
4. Allowed algorithm and `key_id` per policy.
5. Unexpired and unrevoked credential status if required.
6. Context appropriateness in verification workflow.

### 46.4. Authentic Signatures Never Guarantee Factual Truth

If buggy grading logic or a breached admin account issues a wrong completion date, the signature still validates. **Signatures attest origin and byte integrity**, not business-process accuracy.

### 46.5. Do Not Sign Visual Images Directly When Verifying Fields

PNG images are poor formats for deterministic structured parsing. Sign **structured credential data**, rendering display PDFs/PNGs separately linked cleanly to the signed assertion.

## 47. Private Keys, HSM/KMS, and Signing Authorization

The crown jewels are **private keys** and **MAC secrets**, never public digests or verification keys.

### 47.1. Least Privilege

Workers that only **verify signatures** receive solely public keys—never private signing keys.

### 47.2. Isolated Signers

Signing services wrap private keys inside HSMs/KMS, authorizing signatures only for **approved artifact types** after policy checks.

### 47.3. Rate Limiting Sign APIs

Even when private keys stay locked in HSMs, attackers breaching access to the **signing API** mint valid forged signatures. Pair with authentication, authorization, approvals, throttling, and audits.

### 47.4. Backup and Recovery

Guard critical signing keys with multi-party backup/recovery policies—**never spawn casual unencrypted private-key copies** for operational convenience.

### 47.5. Revocation and Communication

Key-compromise playbooks must revoke keys, roll out trusted replacements, notify verifiers, and handle historical artifacts—changing one env variable rarely covers the ecosystem.

## 48. Algorithms and Interoperability

Long-lived systems support diverse clients, devices, and libraries.

### 48.1. Choose per Standards and Security Margins

Never invent shortcuts "for speed." Pick suites matching **vetted standards, organizational policies, library support, data lifetimes, and client targets**.

### 48.2. Policy-Governed Algorithm Agility

Migration windows can permit multiple algorithms, provided verifiers constrain accepted suites strictly per key/issuer and reject malformed inputs.

### 48.3. Prevent Silent Downgrades

Reject incoming requests asking for `alg=none`, MD5, or SHA-1 unconditionally.

### 48.4. Crypto Agility and Post-Quantum Readiness

Practical quantum computers would affect symmetric hashes vs. RSA/ECC signatures differently. Track **post-quantum standards and migration roadmaps** rather than assuming current suites stay permanent.

### 48.5. Increasing Parameter Lengths Never Fixes Broken Logic

Broken RNGs, leaked keys, missing trust anchors, or flawed code fail regardless of doubling bit lengths.

## 49. Implementation Flaws and Side Channels

Sound math fails through implementation bugs:

| Bug | Impact | Remediation |
| --- | --- | --- |
| Naive timing-leaky tag comparisons | Leaks correct bytes via timing | `compare_digest` or constant-time library APIs |
| Missing tag-length checks | Accepts truncated weak tags | Enforce exact expected length/policy |
| Weak RNGs | Predictable keys or ECDSA nonces | CSPRNGs and vetted signing APIs |
| Logging private keys / MAC secrets | Total loss of forgery protection | Secret management and log redaction |
| Re-serializing JSON before verifying | Byte mismatches / parser differentials | Verify exact wire bytes / strict canonical spec |
| Unbound public keys | Accepts attacker-supplied keys | Trust stores and certificate/PKI verification |
| Missing issuer/audience checks | Cross-service token abuse | Verify full claims and context |
| Missing anti-replay | Repeated side effects | Nonces, sequence numbers, idempotency |
| Reusing keys across features | Cross-protocol tag reuse | Domain separation and isolated keys |
| Unbounded inputs | CPU/RAM exhaustion DoS | Rate limits, size caps, timeouts |
| Unsigned fallbacks | Downgrade attacks | Fail closed |
| Swallowed verification exceptions | Bypasses Verify failures | Strict exception handling and negative tests |
| Hand-rolled RSA/ECDSA | Broken math, padding, nonces | Standardized cryptographic libraries |

### 49.1. What Does "Fail Closed" Mean?

When keys, algorithms, tags, or signatures fail verification, **reject the protected action** completely—never fall back silently to accepting unverified inputs to keep UX smooth.

### 49.2. Parser Differentials Are Security Bugs

If verification and business handlers parse payloads differently, signed checks cover one interpretation while execution obeys another. Maintain **one authoritative parser/representation** and strict bounds.

### 49.3. Side Channels Go Beyond Timing

Cache lines, secret-dependent branches, error wording, and memory allocations leak signals too. Stick to hardened constant-time libraries.

## 50. Testing Cryptography Properly

### 50.1. Known-Answer Tests (KATs)

Verify hashes, MACs, and signatures against **published standard test vectors**, catching encoding/implementation bugs rather than solely testing self-generated round trips where both sides might share identical flaws.

### 50.2. Negative Tests

Verifiers must reject when:

- Body flips 1 byte.
- Covered HTTP method or path alters.
- Tag or signature flips 1 byte.
- `kid` sits outside trusted stores.
- Timestamps fall outside tolerance windows.
- Nonces or event IDs repeat.
- Algorithm falls outside allowlists.
- Tokens expire or target wrong audiences.
- Signatures fail format checks.
- Payloads exceed size bounds or break schemas.

### 50.3. Cross-Language Canonicalization Tests

Where Python signs and Java/Go verify, test identical byte behavior across Unicode, newlines, large numbers, whitespace, query ordering, and duplicate fields.

### 50.4. Rotation Tests

Verify transitions across:

- Active keys.
- Verify-only retiring keys during grace periods.
- Revoked keys.
- Unknown key IDs.
- Records signed pre- vs. post-rotation.

### 50.5. Never Use Production Private Keys in Test Suites

Generate dedicated test keys; never check production secrets into test fixtures.

## 51. Performance: Hashes, MACs, Signatures, and Large Payloads

### 51.1. Data Reading Cost

Hashing \(n\) bytes requires reading all \(n\) bytes—at least \(O(n)\) streaming work, often bounded by disk/network I/O.

### 51.2. HMAC

HMAC computes inner and outer hashes cleanly, fitting high-volume small messages well within CPU/hardware limits.

### 51.3. Digital Signatures

Asymmetric operations cost noticeably more per call. Large-file schemes typically pre-hash internally or follow prehash specs—**verify library docs before manually feeding pre-hashed digests into `Sign()`**.

### 51.4. Amortizing Signature Verification Cost

Signing one release manifest containing file hashes pays asymmetric verification cost once per release while validating bulk files via fast SHA-256.

### 51.5. Never Trade Correctness for Speed

Truncating HMAC-SHA256 from 32 bytes down to 2 bytes saves 30 bytes while wrecking forgery resistance. Set lengths from security analysis, not byte counts saved.

## 52. Truncated Tags

Suppose a full \(n\)-bit MAC tag is truncated to its leading \(t\) bits.

### 52.1. Guessing Probability

Under an idealized model for one fresh message, a single-guess forgery succeeds roughly with probability:

\[
P_{\text{forge}}\approx 2^{-t}.
\]

Over \(q \ll 2^t\) independent attempts:

\[
P_{\text{forge in q trials}}\approx \frac{q}{2^t}.
\]

These **simplified illustrations** omit protocol-specific MAC bounds, key limits, and lockout rules.

### 52.2. 16-Bit Tag Example

\(2^{16}=65\,536\) guesses is tiny—easily exhausted over networks against online endpoints.

### 52.3. Rate Limiting Helps Yet Cannot Replace Tag Bits

Throttling slows probes without fixing tiny cryptographic security margins. Choose standard tag widths first.

### 52.4. Do Not Apply MAC Truncation Formulas to Signatures

Digital signatures carry distinct algebraic structures; never slice bytes off signatures assuming HMAC guessing math applies.

## 53. Case Study: Securing a Learning Platform

Platform components:

~~~mermaid
flowchart TD
    UI["Learner app"] --> API["Learning API"]
    API --> DB["Database"]
    API --> SIGNER["Certificate signing service"]
    API --> WEBHOOK["Webhook receiver"]
    SIGNER --> CERT["Signed credentials"]
    PUBLISH["Release pipeline"] --> MANIFEST["Signed content manifest"]
    MANIFEST --> CDN["CDN / object storage"]
    WEBHOOK --> PAY["Payment / partner events"]
~~~

Core needs:

1. Learners download official unaltered lecture PDFs.
2. Partners send payment-update webhooks.
3. Organization issues verifiable completion certificates.
4. Learners authenticate with passwords.
5. Exam grades stay confidential in transit and storage.

### 53.1. PDFs: Hashing + Signed Manifests

Pipelines compute SHA-256 per PDF and embed digests, sizes, paths, and versions into a publisher-signed manifest. Clients verify the manifest with a trusted public key before validating downloaded file digests.

**Hashing detects file changes; signatures authenticate the manifest publisher.**

### 53.2. Webhooks: HMAC + Anti-Replay

Partner and receiver share secret \(K\) via secret management. The receiver:

- Reads raw wire bytes.
- Validates schema and max payload caps.
- Computes HMAC per provider canonicalization.
- Compares tags via `compare_digest`.
- Enforces timestamp windows.
- Deduplicates `event_id` inside transactions.
- Applies only authorized business state transitions.

**HMAC alone never blocks replayed identical valid requests.**

### 53.3. Academic Certificates: Ed25519 Signatures

The signing service guards private keys; learners and employers receive structured credential data, signature, and `key_id`. Verifiers hold organization-anchored public keys checking signature, issuer, revocation/expiry, and context.

**Never distribute private signing keys to verifiers.**

### 53.4. Passwords: Argon2id + Salts

Store memory-hard salted password verifiers—never plaintext or plain `SHA-256(password)`.

### 53.5. Grades: TLS/AEAD + Authorization

Protect secrecy in transit via verified TLS and at rest via access control and/or AEAD encryption. MACs/signatures alone never encrypt grade payloads.

### 53.6. Logging and Audits

Log `request_id`, `certificate_id`, and `key_id` for traceability while omitting HMAC secrets, private keys, passwords, bearer tokens, and raw PII.

### 53.7. Key Lifecycles

Define key rotations, credential revocation, key IDs, inventories, and incident response—keeping older public verification keys available per historical policy.

### 53.8. Case Study Takeaway

One platform requires **multiple distinct primitives**, tailored to who verifies, secrecy needs, trust anchors, and freshness/idempotency constraints.

## 54. Tool Selection Decision Table

| Practical Question | Primary Mechanism to Use | What Cannot Substitute |
| --- | --- | --- |
| Does file match an authentic digest? | SHA-256 / vetted hash | Unkeyed hashes alone cannot authenticate publishers |
| Detect accidental non-malicious bit errors? | Checksum / CRC | Never use CRCs as security signatures |
| Two services share a secret and verify messages? | HMAC / standard MAC | Offers no third-party public proof |
| Could webhooks be replayed? | HMAC + timestamp / event dedup | Standalone HMAC fails to block replays |
| Many outsiders verify without signing power? | Digital signature | Shared-key MACs fail separation |
| Prove public key belongs to issuer? | Certificates / trust stores / pinning | Signature math with arbitrary embedded keys fails |
| Payload needs both secrecy and integrity? | TLS / AEAD + key governance | Hashes/signatures alone leave plaintext exposed |
| Store login passwords for checking? | Password KDF (Argon2id etc.) | Plain SHA-256 or HMAC never replaces password KDFs |
| Ensure webhooks execute business logic once? | Unique event IDs + transactions | Signatures never enforce idempotency |
| Verify software updates end-to-end? | Signed manifest + hashes + anti-rollback | HTTPS and bare hashes leave blind spots |
| Verify selected blocks without full downloads? | Merkle proofs anchored to trusted root | Attacker-supplied roots prove nothing |
| Prevent concurrent DB overwrites? | Versions / conditional updates / transactions | Signatures don't handle concurrency |
| Prove when signing occurred? | Trusted timestamping + audits | Self-reported payload timestamps lack integrity |
| Guard DB rows against DB tampering of row+hash? | External MAC/signature keys | Unkeyed hashes stored beside rows get recomputed |
| Support smooth incident key replacement? | `key_id`s, allowlists, rotation/revocation | Letting clients pick `alg`/`key` invites downgrade |

## 55. Common Misconceptions

| Misconception | Why Incorrect / Incomplete | Accurate Perspective |
| --- | --- | --- |
| "SHA-256 is encryption." | No general decryption exists | Hashing creates one-way digests |
| "Matching hashes guarantee safety." | Expected digest might be tampered too | Source the expected hash authentically |
| "Long hashes prove sender identity." | Anyone can hash arbitrary data | Use MACs or signatures for authenticity |
| "CRCs work as file signatures." | CRCs don't resist active adversaries | Use cryptographic primitives |
| "Preimage and collision cost identically." | Birthday bound cuts collision cost | Distinguish \(2^n\) vs. \(2^{n/2}\) |
| "MD5 is fine when speed matters." | Practical collision exploits exist | Avoid MD5 for security |
| "`SHA-256(password)` is secure." | Low password entropy, fast brute forcing | Use Argon2id + unique salts |
| "Salts must stay secret." | Salts are unique non-secret per-record values | Peppers add optional separate secrecy |
| "HMAC equals `SHA256(key || message)`." | Different construction; vulnerable to length extension | Always use standard HMAC |
| "HMAC hides plaintext." | MACs do not encrypt | Pair with TLS/AEAD when secrecy is needed |
| "HMAC proves only sender created the message." | Recipients holding shared secrets can also MAC | Limits non-repudiation |
| "Valid HMAC means fresh request." | Captured identical copies verify again | Track nonces/idempotency |
| "Timestamps prevent all replays." | Replays succeed inside the grace window | Pair with durable deduplication |
| "Re-serializing parsed JSON keeps HMAC identical." | Bytes change across parsers/orders | Sign/verify exact raw wire bytes or canonical specs |
| "Sharing one key across all APIs is harmless." | Invites cross-context reuse and wide blast radius | Separate keys and domains |
| "Digital signatures encrypt with private keys." | Modern schemes are distinct primitives | Call standard `Sign`/`Verify` |
| "Bundled signature + public key suffices." | Attackers attach self-generated keys | Anchor trust independently |
| "Valid signature proves factual truth." | Authorized keys can sign erroneous business facts | Validate issuers and processes |
| "Ed25519 private keys need less protection." | Any key holder forges arbitrary signatures | Use HSM/KMS and least privilege |
| "JWT means encrypted JSON." | Compact JWS payloads are Base64url plaintext | Never place secrets in unencrypted JWTs |
| "Signature validation alone accepts tokens." | Misses `iss`, `aud`, `exp`, and claims | Enforce full claims and policy |
| "CORS/TLS replace artifact signatures." | Separate boundaries and lifetimes | Layer defenses properly |
| "Any Merkle root authenticates leaves." | Attacker-chosen roots fake trees | Authenticate the root first |
| "Signed releases block version rollbacks." | Older signed versions remain valid | Enforce monotonic version checks |
| "Key rotation only swaps secrets." | Breaks in-flight/historical verification without planning | Use key IDs, windows, and revocation |
| "Constant-time comparison fixes every timing leak." | Earlier parsing/branches also leak timing | Secure the whole verification path |
| "256-bit hashes have 256-bit collision resistance." | Ideal birthday bound is ~128 bits | Match property to security target |
| "Signatures alone establish legal non-repudiation." | Legal accountability spans custody, ID, and logs | Consider full evidentiary trust models |

## 56. Practice Exercises

### Exercise 1 — Choosing Security Mechanisms

A platform needs to detect altered downloads, verify partner webhooks, and prove course certificates came from the organization. Which primary mechanism fits each?

### Exercise 2 — Digest Sizes

How many bits, bytes, and full hex characters make up one SHA-256 digest?

### Exercise 3 — Hashing Is Not Encryption

Why can't `SHA-256(message)` protect message confidentiality?

### Exercise 4 — Preimage, Second Preimage, and Collision

Distinguish all three properties. For an ideal 256-bit hash, compare expected brute-force vs. collision complexity.

### Exercise 5 — SHA-1, MD5, and CRC

When designing new software release signing, why avoid MD5, SHA-1, and CRC32 for anti-tamper trust?

### Exercise 6 — Checksum Hosted on a Breached Server

A user downloads both `software.zip` and `software.zip.sha256` from one compromised server and the digests match. Is authenticity guaranteed? What is missing?

### Exercise 7 — Hashing Huge Files

You must SHA-256 hash a 5 GiB file. Why stream in chunks, and does chunking shrink total bytes processed?

### Exercise 8 — Passwords

Why is storing `SHA256(password)` flawed? What roles do salts and Argon2id serve?

### Exercise 9 — MAC vs. Unkeyed Hash

An attacker alters JSON and recomputes SHA-256. Why does checking `SHA-256(body)` against the attacker's digest provide no source authenticity?

### Exercise 10 — HMAC

Outline how to compute and verify HMAC-SHA256 in Python's standard library. Why call `compare_digest`?

### Exercise 11 — Shared Secrets

Service A sends an HMAC to Service B sharing key \(K\). Can a third party prove conclusively that only A minted that tag? Why?

### Exercise 12 — Webhook Replay

A validly HMACed request with a fresh timestamp within 5 minutes arrives twice. What else stops processing the same payment twice?

### Exercise 13 — Canonicalization

Why do two JSON strings with identical fields in different order yield different signatures? Propose two solutions.

### Exercise 14 — Length Extension

Why avoid DIY `SHA256(secret || message)` MACs, and what should replace it?

### Exercise 15 — Digital Signatures

Who holds the private key vs. public key? Can signatures hide confidential documents?

### Exercise 16 — Forged Public Keys

A client receives a document, signature, and public key together from an untrusted source, and `Verify()` passes. What does that prove, and what remains unproven?

### Exercise 17 — AEAD and Replay

AES-GCM guarantees confidentiality and integrity. Will replaying an intact `(nonce, ciphertext, tag)` tuple automatically be rejected? What must be added?

### Exercise 18 — Merkle Trees

A balanced Merkle tree holds 1,024 blocks. Roughly how many sibling hashes belong in an inclusion proof? Why must the root be authenticated?

### Exercise 19 — JWTs and Signing Keys

A JWT carries a valid signature yet has the **wrong audience** or comes signed under a key outside the trusted issuer's store. Should the API accept it? Why?

### Exercise 20 — Full Design

Design cryptographic protections, key custody, anti-replay, and negative test cases for a learning platform storing passwords, receiving payment webhooks, issuing certificates, distributing CDN lecture files, and serving private exam results.

## 57. Solution Hints

**Exercise 1.** Downloads: SHA-256 verified against an **authentically sourced digest**. Webhooks: provider-spec HMAC or signature plus anti-replay. Certificates: digital signature with organization private key verified against trusted public keys.

**Exercise 2.** **256 bits**, **32 bytes**, **64 hex chars**. Hex is display formatting, adding no strength.

**Exercise 3.** Hashes are one-way digests rather than secret-key encryption; low-entropy or guessable messages are trivially brute-forced by hashing candidates. Use TLS/AEAD encryption for confidentiality.

**Exercise 4.** Preimage: find any message matching a target digest; second preimage: find a distinct message matching a given fixed message's digest; collision: find any two distinct inputs sharing any digest. Ideally for 256 bits: \(\approx 2^{256}\) preimage work vs. \(\approx 2^{128}\) collision work.

**Exercise 5.** CRCs ignore adversaries; MD5 and SHA-1 suffer practical collision breaks. Use modern SHA-256/SHA-3 alongside **properly signed manifests/artifacts** per policy.

**Exercise 6.** No. Attackers controlling the host swap both archive and checksum file. Obtain **signed manifests verified by trusted public keys** or hashes over independent authenticated channels, plus version/anti-rollback checks.

**Exercise 7.** Chunk streaming bounds extra RAM usage rather than buffering 5 GiB upfront, while still processing all \(O(n)\) bytes.

**Exercise 8.** SHA-256 is far too fast for low-entropy passwords offline. Use tuned **Argon2id** with unique per-record random salts to defeat precomputed tables and slow down brute guessing.

**Exercise 9.** Attackers control both body and hash, making pairs self-consistent. Use **secret-keyed HMAC**, asymmetric signatures, or authenticated origin channels.

**Exercise 10.** Call `hmac.new(secret, raw_message, hashlib.sha256).digest()`, recompute on the receiver over identical bytes, and check via **`hmac.compare_digest`** to reduce timing leaks—paired with tag-length, algorithm, and replay checks.

**Exercise 11.** No. B also possesses \(K\) and could generate identical tags, preventing cryptographic proof to third parties that strictly A created it. Digital signatures enable public verification with trust bindings.

**Exercise 12.** Persist **`event_id` / `operation_id`** with DB unique constraints/transactions (or stateful sequence/nonces) for strict deduplication. Timestamps merely narrow windows rather than preventing replays inside them.

**Exercise 13.** Primitives sign raw bytes; field order/whitespace shifts bytes. Either **sign and verify exact untouched raw wire bytes**, or agree on a strict **canonical serialization spec**.

**Exercise 14.** Naive Merkle–Damgård prefix-MACs expose length-extension flaws under certain protocol conditions. Use standardized **HMAC-SHA256**, never ad-hoc secret concatenation.

**Exercise 15.** Signers safeguard the **private key**; verifiers inspect with a **trusted public key**. Signatures leave messages readable plaintext; add encryption for secrecy.

**Exercise 16.** Passing verification proves only the signature matches the bundled key—never proving the legitimate issuer created it. Anchor public keys via certificates, trust stores, pinning, or independent authenticated channels.

**Exercise 17.** Not necessarily; valid intact AEAD frames verify cleanly again on replay. Track sequences/nonces, idempotency event IDs, or protocol state machines.

**Exercise 18.** For \(1024 = 2^{10}\) leaves in a balanced binary tree, proofs take roughly **10 sibling hashes** (\(O(\log N)\)). Roots must be trusted via signatures or authentic anchors—otherwise attackers forge whole fake trees.

**Exercise 19.** No. Tokens must satisfy **issuer, audience, expiry, trusted key binding, and authorization rules**—not mere signature math under arbitrary keys or wrong audiences.

**Exercise 20.** Store passwords with Argon2id + per-user salts. Verify webhooks via raw-byte HMAC, bounded timestamps, and transactional `event_id` deduplication. Sign certificates with Ed25519 inside an isolated KMS/HSM signer, distributing trusted public keys cleanly. Deliver CDN files paired with SHA-256 and **signed manifests** enforcing version/expiry/anti-rollback. Serve private grades over verified HTTPS/TLS with authorization and storage encryption. Enforce `key_id` versioning, rotation, revocation, least privilege, and secret-free logs. Negative-test single-byte tampering, spoofed keys, bad tags/sigs, replays, expirations, rotations, canonicalization mismatches, and oversized inputs.

## 58. Self-Assessment Checklist

### Goals and Threat Models

- [ ] Can I separate integrity, authenticity, confidentiality, and accountability?
- [ ] Do I know who may modify data, who verifies it, and who holds keys?
- [ ] Have I identified trustworthy origins for expected digests and public keys?
- [ ] Have I distinguished accidental corruption from active adversaries?
- [ ] Do I know which exact byte representations are protected?

### Cryptographic Hashes

- [ ] Can I explain preimage, second-preimage, and collision resistance?
- [ ] Do I understand the birthday bound on ideal \(n\)-bit hashes?
- [ ] Am I avoiding MD5 and SHA-1 wherever collision resistance applies?
- [ ] Am I avoiding unkeyed hashes for sender authentication?
- [ ] Am I avoiding plain SHA-256 for password storage?
- [ ] Do large files stream chunk-by-chunk during hashing?
- [ ] Are expected digests verified from authenticated sources?

### MACs and HMAC

- [ ] Am I using standardized HMAC/MACs rather than ad-hoc key-message joins?
- [ ] Are keys high-entropy, scoped, and protected outside code/logs?
- [ ] Do verifiers inspect the exact signed wire bytes?
- [ ] Are covered HTTP methods, paths, timestamps, and bodies defined?
- [ ] Are tags checked in constant time with strict length validation?
- [ ] Are replays prevented via nonces, event IDs, or sequence tracking?
- [ ] Are rotation, `key_id` handling, and revocation defined?
- [ ] Are keys or domains separated cleanly across distinct operations?

### Digital Signatures and PKI

- [ ] Do I keep private and public keys strictly distinct?
- [ ] Are private keys never sent to verifiers?
- [ ] Are public keys bound to identities via trusted PKI or stores?
- [ ] Are standard schemes like Ed25519/ECDSA/RSA-PSS used without DIY math?
- [ ] Are algorithm allowlists and explicit contexts enforced?
- [ ] Are certificate expirations and revocations checked where needed?
- [ ] Do I avoid assuming signatures give confidentiality or business accuracy?
- [ ] Is historical verification across key rotations planned?

### Production Systems

- [ ] Do confidential payloads use verified TLS/AEAD?
- [ ] Are TLS connections kept distinct from offline artifact signatures?
- [ ] Do CDN/mirror downloads verify signed manifests and hashes?
- [ ] Are version/anti-rollback guards enforced for updates?
- [ ] Are idempotency/deduplication paired alongside HMAC/signatures?
- [ ] Do API authorization and DB transactions protect side effects?
- [ ] Are forged, replayed, expired, and malformed inputs tested negatively?
- [ ] Are signing operations and key usages monitored and audited?
- [ ] Are keys, tokens, passwords, and PII scrubbed from logs?

## 59. Summary

**Cryptographic hashes, MACs, and digital signatures solve overlapping yet distinct problems and must never be swapped blindly.** Cryptographic hashes like SHA-256 compute deterministic digests verifying data matches an expected value, yet **cannot authenticate publishers if untrusted hosts supply both file and hash**. MACs such as HMAC introduce a shared secret key to authenticate bytes among key-holders, yet **neither hide plaintext, prevent replays alone, nor provide third-party attribution** because any key-holder can generate tags.

**Digital signatures** allow private-key holders to sign while letting anyone holding **trusted public keys** verify. This fits documents, credentials, and software distribution cleanly—yet signatures never encrypt payloads or verify factual domain correctness on their own. **PKI, identity key binding, certificate policy, canonicalization, key rotation, and revocation** are essential pillars of safe signature deployments.

Use verified TLS/AEAD for **confidentiality**, tuned salted password KDFs for **passwords**, and **nonces, idempotency keys, unique constraints, and transactions** to stop duplicate processing—because a valid HMAC or signature alone never proves a request wasn't replayed. Across multi-file releases or huge datasets, combine **signed manifests, hashes, and Merkle trees** anchored to trusted roots/digests.

In every real design, ask clearly: **which exact bytes are protected, who holds secrets/private keys, where verifiers establish public-key trust, how freshness/validity hold, and how replay or cross-context reuse is blocked.** Answering those turns cryptographic tools into reliable, verifiable engineering security.
