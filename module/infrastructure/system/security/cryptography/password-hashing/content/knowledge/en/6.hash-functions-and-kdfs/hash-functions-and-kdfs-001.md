# Cryptographic Hash Functions: Foundations of Hashing and KDFs

## 1. What is a Cryptographic Hash Function?

A **cryptographic hash function** is a function that transforms an arbitrary-length message into a fixed-length bit string, called a **digest** or **hash value**. Unlike hash functions used to distribute data in hash tables, a cryptographic hash function must also satisfy specific properties that resist attacks.

For a function `H` with an `n`-bit output, the mathematical model is:

\[
H:\{0,1\}^{*}\rightarrow\{0,1\}^{n}
\]

For example, SHA-256 produces a 256-bit (32-byte) digest, typically represented as a 64-character hexadecimal string. Whether the input is just three bytes or a large file, the digest size remains 32 bytes.

The **Hash Functions and KDFs** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module distinguishes general-purpose cryptographic hash functions from **password hashing** used to store and verify passwords. The overarching goal of this module is to reduce offline guessing after credential data is exposed, choose among Argon2id/bcrypt/scrypt/PBKDF2, use salts, tune cost parameters, upgrade hashes, and protect login flows. To understand why some functions are suitable for data integrity but **unsuitable for storing passwords directly**, we must start with the properties of cryptographic hash functions.

After this lesson, you will be able to:

- Explain digests, determinism, the avalanche effect, and the three core security properties: preimage resistance, second-preimage resistance, and collision resistance.
- Distinguish hashing from encryption, HMAC, digital signatures, KDFs for high-entropy keys, and KDFs specifically designed for passwords.
- Select an appropriate cryptographic hash algorithm for integrity checks or message authentication while avoiding weakened algorithms.
- Identify design flaws in storing passwords with SHA-256, even when salted, and explain how to fix them.

## 2. How Hash Functions Work in Practice

A typical hash function call:

```text
Message:  "hello"
     |
     v
   SHA-256
     |
     v
Digest: 32 bytes (commonly printed as 64 hex characters)
```

Key characteristics:

| Characteristic | Meaning | Design Considerations |
| --- | --- | --- |
| **Deterministic** | The same algorithm and the same input byte sequence produce the same digest. | Differences in whitespace, UTF-8 encoding, or data serialization will produce a different input. |
| **Fixed-size output** | The digest has a constant length for a given algorithm/variant. | Digest length does not reflect the strength or length of the input message. |
| **Fast and efficient** | Most general-purpose cryptographic hashes are designed to process large amounts of data quickly. | This very speed makes standalone SHA-256 unsuitable for password hashing. |
| **Avalanche** | A small change in the input typically causes many output bits to change unpredictably. | This is a useful design property, but it is **not sufficient** to prove collision resistance or preimage resistance. |
| **No secret key required** | Standard SHA-256 and SHA-3 allow anyone to compute the digest. | A digest alone does not prove who created the message; authentication requires HMAC or digital signatures. |

A runnable Python example:

```python
import hashlib

message = b"abc"
digest_hex = hashlib.sha256(message).hexdigest()
print(digest_hex)
# ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad

print(len(hashlib.sha256(message).digest()))  # 32 bytes
```

Hash functions operate on **bytes**, not automatically on the abstract notion of "characters." For Unicode text, conversion to bytes must be consistent, such as `text.encode("utf-8")`. Two visually identical strings can have different Unicode representations; do not automatically normalize Unicode or strip whitespace from passwords during login if the policy at hash creation time did not do so.

## 3. Three Core Security Properties

Because inputs can be arbitrarily long while outputs only have `2^n` possible values, **many different messages inevitably share the same digest**. A cryptographic hash function does not promise that collisions are mathematically impossible; it aims to make **finding** useful collisions computationally infeasible in practice.

### 3.1. Preimage Resistance

Given only a digest `y = H(x)`, it is computationally hard for an adversary to find **any** `x'` such that `H(x') = y`. For an ideal `n`-bit output function and a random target, brute-force search typically requires on the order of `2^n` trials to find a preimage.

This property is often misunderstood as "knowing the digest makes it impossible to find the password." In reality, if the password comes from a small candidate set, an adversary can **try candidates one by one and compare digests**. They do not need to mathematically invert the hash function. The strength of SHA-256 cannot compensate for a password chosen from a few thousand common strings.

### 3.2. Second-Preimage Resistance

Given a specific message `x`, it is computationally hard for an adversary to find a **different** message `x' \ne x` such that `H(x') = H(x)`. This matters when preventing an attacker from replacing the contents of an object that already has a valid digest with different contents while preserving the same digest.

In the ideal `n`-bit function model, the typical difficulty is on the order of `2^n` trials; specifics involving iterative constructions and extremely long messages may require separate analysis. Idealized numbers should not be treated as an absolute guarantee against attacks on every real-world construction.

### 3.3. Collision Resistance

An adversary is allowed to choose **both** messages `x\ne x'` and attempt to find `H(x)=H(x')`. This is a different problem from matching a pre-specified target digest.

By the *birthday bound*, for an ideal function producing an `n`-bit output, finding an arbitrary collision pair typically requires around `2^{n/2}` trials rather than `2^n`.

| Property of an Ideal 256-bit Digest | General Difficulty | What to Avoid Misinterpreting |
| --- | --- | --- |
| Finding a preimage for a given digest | On the order of `2^256` trials | Applies only to a random ideal target; does not reflect the difficulty of guessing a weak password. |
| Finding a second preimage for a given message | Typically on the order of `2^256` | Structure and message length must be considered in deeper analysis. |
| Finding **any collision pair** | On the order of `2^128` | Does not mean the digest is only "128-bit strong" for every property. |

**Distinguish the three problems:** finding two arbitrary files with the same digest does not imply the ability to modify an already-signed file to match the original file's digest. When an algorithm is said to have a *collision attack*, you must understand the attack type and its degree of impact on the specific use case.

## 4. Hashing Is Neither Encryption Nor Message Authentication

### 4.1. Hashing and Encryption Have Different Goals

| Mechanism | Key Inputs | Can Original Content Be Recovered? | Typical Goal |
| --- | --- | --- | --- |
| **Cryptographic hash** | Message | No decryption operation; anyone can recompute the digest. | Data fingerprinting, change detection, building block in cryptographic protocols. |
| **Symmetric encryption** | Plaintext and secret key | Yes, when possessing the valid decryption key. | Confidentiality of data at rest or in transit. |
| **HMAC** | Message and shared secret key | Does not recover the message from the MAC. | Authenticating message origin and integrity between parties holding the key. |
| **Digital signature** | Message, private signing key, and public verification key | Verifying a signature does not decrypt content. | Verifying a message signed by the private key holder, supporting software distribution checks. |
| **Password KDF** | Password, salt, cost parameters (and sometimes a separately managed secret) | No decryption operation for the original password. | Storing and verifying passwords with resistance to guessing. |

A digest is not an "encrypted password." A cryptographic hash function also does not prove authenticity on its own, because an attacker who modifies the content **can recompute a new digest** and replace both the content and the digest if both are within their control.

### 4.2. Integrity Verification and Trusted Digest Sources

Suppose a vendor publishes the SHA-256 digest of a downloadable file. You can compute the SHA-256 of the received file and compare; if they differ, the data was altered or does not match the hashed release. However, if an attacker controls both the file and the page publishing the digest, a matching digest **does not prove the file is genuine**.

To authenticate a release, you need a trusted digest source, a signed manifest, or a digital signature mechanism verified with the proper public key. This is why **data integrity** must be distinguished from **data origin authenticity**.

### 4.3. HMAC Differs from `SHA256(secret || message)`

When two systems need to verify both the integrity and origin of a message using a shared key, use **HMAC-SHA-256** or a standard MAC construction. Do not roll your own MAC by concatenating the key with a string and hashing it:

```text
Do NOT roll your own:
    SHA256(secret || message)
    SHA256(message || secret)

Use instead:
    HMAC_SHA256(secret, message)
```

With traditional Merkle–Damgård functions such as SHA-256, `SHA256(secret || message)` can also be vulnerable to a **length-extension attack** in improperly designed protocols: an adversary can derive the digest of an extended message without knowing the secret, if they know/guess the prefix length and the protocol accepts parsing the appended message. HMAC has a structure analyzed specifically for message authentication and avoids this design flaw.

Python example with HMAC:

```python
import hashlib
import hmac

def make_mac(secret_key: bytes, payload: bytes) -> bytes:
    return hmac.new(secret_key, payload, hashlib.sha256).digest()

def valid_mac(secret_key: bytes, payload: bytes, claimed_mac: bytes) -> bool:
    expected = make_mac(secret_key, payload)
    return hmac.compare_digest(expected, claimed_mac)
```

The application must retrieve `secret_key` from a trusted secret management store and define a clear message format (avoiding ambiguity when concatenating fields). `compare_digest` reduces timing leaks when comparing two MAC values; it **does not by itself solve** request replay, authorization, or key management.

## 5. Common Cryptographic Hash Algorithms

| Algorithm | Digest | General Usage Assessment | Notes |
| --- | --- | --- | --- |
| **MD5** | 128-bit | **Do not use** when cryptographic collision resistance is required. | Practical collision attacks exist; still encountered in legacy checksums, but misleading if treated as authenticity evidence. |
| **SHA-1** | 160-bit | **Avoid** for applications requiring collision resistance. | Practical collision attacks exist; legacy systems should migrate to suitable algorithms. |
| **SHA-256 (SHA-2)** | 256-bit | Popular choice for hashing data, integrity checks, and use inside HMAC. | It is a fast hash function; do not use directly for passwords. |
| **SHA-512/256 (SHA-2)** | 256-bit | SHA-2 variant with a 256-bit digest using a SHA-512-based processing structure. | Differs from simply truncating the first 256 bits of SHA-512. |
| **SHA3-256 (SHA-3)** | 256-bit | Another standardized option for a cryptographic hash function. | Uses a sponge construction different from SHA-2; API and digests are not interchangeable with SHA-256. |
| **BLAKE2b / BLAKE2s** | Configurable | Modern cryptographic hash function, often efficient across many platforms. | Supports keyed hashing; being fast does not make it suitable for storing passwords directly. |

**Both SHA-2 and SHA-3 are actively used algorithm families**; a larger number in the name does not automatically mean an algorithm is faster or suitable for every requirement. Choosing an algorithm must consider security goals, compatibility standards, library APIs, and operational requirements. For new systems, do not pick MD5 or SHA-1 simply because they are fast or appear in an old example.

Do not arbitrarily change the algorithm or digest format when a protocol, signature scheme, or storage system mandates them. Migration must support legacy records, update manifests/metadata, and undergo compatibility testing.

## 6. Practice: Computing File Digests Safely

Hashing is well suited to detecting changes in byte contents. Example reading a file in chunks to avoid loading an entire large file into RAM:

```python
from pathlib import Path
import hashlib

def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as data_stream:
        for block in iter(lambda: data_stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

# Compute the digest of a file you own:
# print(sha256_file("package.zip"))
```

The result can be compared against a digest obtained from an **authenticated source**. Pay attention to the risk of the file being modified between checking and use (*time-of-check/time-of-use*): in high-assurance flows, the system must control or pin the verified object rather than comparing a digest and later reusing a mutable path.

Using SHA-256 for checksums with a controlled publication source is an appropriate use case. Conversely, using a **single pass** of SHA-256 for passwords is an inappropriate use case because passwords typically have far lower entropy than a random key.

## 7. Why SHA-256 Is Not Password Hashing

Suppose a database stores:

```text
password_hash = SHA256(password)
```

If the hashes are exposed, an adversary can test large numbers of candidate passwords on their own hardware without sending a single login attempt to the system. SHA-256 is optimized to be **fast**, enabling guesses at high throughput on suitable hardware. If multiple users share the same password, identical inputs also produce identical digests.

Adding a unique salt solves part of the problem but is not enough:

```text
password_hash = SHA256(salt || password)
```

A distinct random salt per hash ensures hashes of the same password differ and hinders sharing precomputed hash tables. However, an adversary who steals the table obtains both the salt and the digest; they can still compute **SHA-256 very quickly** for each candidate against an account. Salts are allowed to be public and are not a secret that replaces the password.

**Password hashing** uses a derivation function designed so that each guess consumes time, and for many algorithms, substantial memory as well. Each record should store:

```text
algorithm + version + cost_parameters + random_salt + derived_hash
```

| Mechanism | Cost Characteristics | When to Use |
| --- | --- | --- |
| **SHA-256 / SHA3-256** | Very fast, useful for general data processing. | Integrity digests, protocol primitives; do not store passwords directly. |
| **Argon2id** | Configurable memory, iterations, and parallelism; memory-hard. | Preferred for password hashing in new systems when supported by libraries and infrastructure. |
| **scrypt** | Configurable CPU/memory cost parameters; memory-hard. | Good option when Argon2id is unavailable or compatibility is required. |
| **bcrypt** | Scales CPU cost via a work factor. | Compatible with many legacy systems; note that many implementations only process the first 72 bytes of the password. |
| **PBKDF2-HMAC** | Iterates HMAC many rounds; primarily increases computation cost. | Suitable for specific standardization or compliance requirements; tune iteration counts according to current guidance and measurements. |

Cost levels cannot be chosen solely from a single number in documentation. They must be tested on production hardware under concurrent login load; overly heavy configurations can exhaust RAM/CPU or open the door to denial of service. You must also enforce rate limiting, access controls, MFA, session management, and strong password policies, because a strong KDF **does not make an easily guessable password hard to guess**.

### Distinguishing Password KDFs from KDFs for High-Entropy Keys

The term **KDF** covers multiple purposes:

- **HKDF** is typically used to extract and expand keying material that already has sufficiently high entropy into keys for distinct purposes; HKDF is not designed to slow down password guessing.
- **PBKDF2, scrypt, and Argon2id** have designs and parameters tailored for human-chosen passwords, which generally have low entropy and are guessable.
- A cryptographic hash function like SHA-256 can serve as a building block inside a KDF or HMAC, but **that does not make calling `SHA256(password)` a secure password KDF**.

You must select the right tool for the entropy source and intended purpose; do not use one algorithm for every type of secret just because they all output a similar-looking byte sequence.

## 8. Proper Password Hashing Example with Argon2id

The `argon2-cffi` library provides an API to create and verify hashes. In this example, the parameters are **illustrative configuration values** that must be tuned to your actual environment before moving to production:

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=64 * 1024,  # 64 MiB, unit is KiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def store_new_password(password: str) -> str:
    # The library generates a different random salt for every hash.
    return hasher.hash(password)

def verify_password(password: str, stored_hash: str) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, password)
    except exceptions.VerifyMismatchError:
        return False, None
    except (exceptions.InvalidHashError, exceptions.VerificationError):
        # Hash errors must be monitored internally; do not expose details publicly.
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(password)
    return True, None
```

During registration or password change, store the string returned by `store_new_password`. During login, retrieve the account's hash and use `verify_password` rather than manually extracting the salt and hashing again with SHA-256. If the password is valid and `new_hash` is returned, you can update the record using a **conditional write on the old hash** so you do not overwrite a concurrent password change.

Example Argon2id string format:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_encoded>$<derived_hash_encoded>
```

The placeholders inside `<...>` are illustrative only and not valid data. Storing the algorithm, version, cost, and salt enables the verifier to apply the exact computation when verifying records across generations and to decide when rehashing is needed.

**You cannot directly upgrade a legacy SHA-256, bcrypt, or PBKDF2 hash to an Argon2id hash of the same password without knowing the original password.** When supporting multiple formats, the system selects the appropriate verifier for the legacy record, verifies successfully against the newly submitted password, and then computes and safely writes a new Argon2id hash. If the legacy algorithm cannot be verified safely or an account has not logged in for a long time, a password reset flow may be required.

## 9. Common Mistakes

| Flawed Design or Assumption | Why Is It Wrong? | How to Address It |
| --- | --- | --- |
| "Hashing is one-way encryption that can be decrypted with a key." | General hashes have no decryption operation or secret key; inputs can be **guessed** and rehashed. | Distinguish hashing, encryption, and password KDFs. |
| "SHA-256 produces a long digest, so it's definitely safe for storing passwords." | SHA-256 is far too fast for human-chosen passwords. | Use Argon2id/scrypt/bcrypt/PBKDF2 with appropriate cost and a unique random salt. |
| "Adding a salt to SHA-256 is enough to stop brute force." | Salt prevents shared precomputation, but does not meaningfully slow down each SHA-256 guess. | Use a dedicated password KDF; a salt is still required. |
| "If a file's digest matches, the publisher is definitely trustworthy." | An adversary who can alter both the file and the digest can create a new matching pair. | Verify digests from an independent trusted source, digital signatures, or a signed manifest. |
| "MD5/SHA-1 is fine because no errors have appeared in our app." | Collision attacks have weakened them for use cases requiring collision resistance. | Migrate to algorithms aligned with current standards and protocols. |
| "`SHA256(secret || message)` is a standard MAC." | Homegrown designs can suffer from length-extension and message-framing bugs. | Use standard HMAC or AEAD implementations. |
| "Just compare two digest strings using `==`." | In authentication protocols, comparison timing can be a side-channel leak. | Use a dedicated verification API or constant-time comparison for MACs/secrets. |
| "Always cranking KDF cost to the maximum is safer." | Login traffic can exhaust memory/CPU, creating a DoS vector. | Benchmark, bound concurrent KDF executions, and pair with rate limiting/MFA. |

### Checklist for Reviewing a Hash-Based Design

- [ ] Identify the goal: byte-change detection, message authentication, digital signature, key derivation, or password storage.
- [ ] Choose a currently supported cryptographic hash; do not use MD5/SHA-1 where collision resistance is required.
- [ ] Precisely define input bytes, data structures, versioning, and encoding/serialization.
- [ ] If origin authentication is required, use HMAC with a protected key or digital signatures with trusted verification keys.
- [ ] If storing passwords, use a dedicated password KDF with a unique salt and benchmarked parameters; do not use standalone SHA-256.
- [ ] Never log passwords, peppers, MAC keys, or session tokens; apply proper key management and access controls.
- [ ] Include a mechanism to upgrade algorithms/parameters and safely verify legacy data during migration.
- [ ] Protect login paths against online guessing, enable MFA where appropriate, and keep session policies independent from password hashes.

## 10. Summary

A **cryptographic hash function** takes a message and produces a fixed-length digest, targeting preimage resistance, second-preimage resistance, and collision resistance. It is an essential tool for integrity checks and many cryptographic protocols, but a digest alone neither encrypts content nor proves who created it.

For **password hashing**, the primary threat is an attacker stealing hashes and guessing passwords offline. SHA-256, SHA-3, and BLAKE2 are designed for fast data hashing, so they do not directly satisfy the requirement of slowing down guessing attempts. To store and verify passwords, use a dedicated KDF such as **Argon2id** or another suitable option, paired with a unique random salt, validated cost parameters, and a hash upgrade process—combined with strong password policies, MFA, and login protections.

### References

- NIST, [FIPS 180-4: Secure Hash Standard (SHS)](https://csrc.nist.gov/pubs/fips/180-4/upd1/final) — SHA-2 family, algorithms, and standard definitions.
- NIST, [FIPS 202: SHA-3 Standard](https://csrc.nist.gov/pubs/fips/202/final) — SHA-3 family and Keccak-based functions.
- RFC 2104, [HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104) — hash-based MAC construction.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — selecting KDFs, salts, peppers, and upgrading hashes.
- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 design and parameters.
