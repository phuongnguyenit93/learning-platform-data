# Choosing the Right Primitive: Hash Functions, KDFs, and Password Hashing

In cryptography, a **primitive** is a foundational building block designed for a specific task: hashing data, authenticating messages, deriving keys, encrypting data, or verifying passwords. Primitives may use similar underlying operations, yet **they are not interchangeable**. Specifically, a fast cryptographic hash such as SHA-256 is insufficient for storing user passwords, whereas a slow password hashing algorithm like Argon2id is unreasonable for integrity-checking millions of ordinary data blocks.

The goal of this lesson is to answer: **"What asset am I protecting, against which attacks, and why is this primitive appropriate?"** The focus is storing and verifying passwords securely against offline guessing while distinguishing it from key derivation, integrity checking, message authentication, and data encryption.

## 1. Choose by Security Goal, Not by Algorithm Name

Before selecting a primitive, precisely identify the **inputs**, **outputs**, **secrets that must be kept**, **whether original data must be recovered**, and **what the adversary controls**.

| Problem | Required Outcome | Appropriate Primitive | Rationale |
| --- | --- | --- | --- |
| Storing passwords for login verification | Verify user-entered passwords without storing plaintext | **Argon2id**, or scrypt, bcrypt, PBKDF2 under specific constraints | Makes testing each candidate password resource-intensive if hashes leak |
| Deriving an encryption key from a human passphrase | Turn a low-entropy secret into structured keying material with high guessing cost | **Argon2id/scrypt** or PBKDF2 with salt and suitable parameters | Must resist offline password guessing; then use the key with a suitable cipher |
| Deriving multiple keys from a strong root secret | Separate independent keys by intended purpose | **HKDF** with a suitable hash and designed salt/info | Context separation for keying material that already has high entropy |
| Detecting data changes without an active adversary | Compare checksums or fingerprints | **SHA-256**, SHA-3, or a suitable hash | Fast computation over large data volumes |
| Proving a message came from a party holding a secret key | Authenticate messages and prevent tampering | **HMAC-SHA-256** or an appropriate MAC | Unkeyed hashes do not prove who created a message |
| Keeping content confidential when later decryption is needed | Encrypt and decrypt when authorized | **AEAD**, such as AES-GCM or ChaCha20-Poly1305, with proper key and nonce management | Hashing is one-way and has no decryption function |
| Storing randomly generated high-entropy access tokens | Verify tokens without storing raw tokens | **SHA-256** can work on sufficiently strong random tokens, or HMAC with a server key when needed | Long random tokens differ fundamentally from user-chosen passwords |

**Asking the right question matters more than picking the most talked-about algorithm.** For instance, when a message needs authentication, SHA-256—despite speed and collision resistance—cannot replace HMAC because it lacks a secret key. For passwords, HMAC with a server key also does not by default replace a dedicated password hashing algorithm.

## 2. Three Easily Confused Groups: Fast Hashes, KDFs, and Password Hashing

### 2.1. General-Purpose Cryptographic Hashes (Fast Cryptographic Hashes)

SHA-256, SHA-512, SHA-3, and other cryptographic hash functions accept arbitrary-length data and output fixed-length hash values. Essential properties, within each algorithm's standard assumptions, include difficulty finding an input from an output, difficulty finding a second input matching a given hash, and difficulty finding collisions.

Common uses include file integrity checks, fingerprinting, and serving as components in digital signatures or other protocols. **High speed is an advantage** when processing large data, yet a liability if an adversary can evaluate millions of candidate passwords.

```text
SHA-256(file)                    -> fingerprint for comparing data
SHA-256(password)                -> UNSUITABLE for storing passwords
SHA-256(salt || password)        -> still INSUFFICIENT: computes too quickly
```

A hash computed from a file checks whether the file changed relative to a **trusted reference value**. If an attacker can alter both the file and the reference hash, an unkeyed hash alone **is not enough to authenticate the data source**.

### 2.2. KDFs: Key Derivation Functions

A **KDF** takes a secret source and context parameters to produce cryptographic keying material. However, two KDF families have distinct input models:

- **HKDF** is suited for deriving context-specific keys from a root secret that already has sufficient entropy, such as a shared secret from a key-exchange protocol. HKDF uses *extract* and *expand* steps; the `info` label separates keys used for different purposes. HKDF **creates no extra entropy** from guessable passwords and **is not a mechanism for slowing password guessing**.
- **Password-based KDFs** such as Argon2id, scrypt, and PBKDF2 are used when the input secret is a human-chosen password or passphrase. They impose computational/memory costs on each candidate. A key derived from a weak password can still be guessed; a KDF only raises attack cost rather than magically turning a password into strong randomness.

For example, from a high-entropy root key, HKDF with distinct context labels can derive `key-for-encryption` and `key-for-authentication`. If the source is a user passphrase, handle it as a **low-entropy password** first; you cannot simply substitute HKDF for Argon2id.

### 2.3. Password Hashing: KDFs for Password Verification

When an application only needs to check whether a user knows the right password, use the library's **password hashing interface**, typically offering two operations:

```text
hash(password)                    -> encoded string containing algorithm,
                                     cost parameters, salt, hash output
verify(stored_hash, candidate)    -> true/false, without decrypting the password
```

Stored outputs should have a **self-describing format** recording algorithm and parameters. For instance, an Argon2id string typically looks like:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

The salt and hash segments above are placeholders for illustration. `m` denotes memory in KiB, `t` is the pass count, and `p` is parallelism. **Never interpret this string as an encryption key**; it is a record for verifying passwords.

To derive **raw key bytes** for passphrase encryption, the application must use the appropriate KDF interface to obtain keying material, then encrypt with an AEAD having explicit nonce, tag, and storage rules. That is a separate design—not grabbing a password hash string from the DB to use as an AES key.

## 3. The Threat Model Determines the Primitive

### Scenario A: The Attacker Only Submits Login Requests

The adversary tests passwords via the API. The application can enforce attempt limits, require MFA, rate-limit, monitor behavior, and manage sessions. Still, each verification should use dedicated password hashing to protect against future hash leaks.

### Scenario B: A Hash Dump or Backup Is Stolen

The adversary can read the algorithm, salt, parameters, and hash and run guesses on their own hardware. API rate limiting cannot block these computations. Each trial depends primarily on **password unpredictability**, **algorithm**, **configured cost**, and **adversary resources**.

A unique random salt per record prevents reusing a single computation across accounts with different salts. Password hashing that consumes time/memory cuts down how many candidates fit within an attack budget. Weak passwords can still be discovered very quickly if they sit among the first guesses.

```mermaid
flowchart TD
    A[What does the application need to protect?] --> B{Must plaintext be recovered?}
    B -->|Yes| C[Choose AEAD and key management]
    B -->|No| D{Verify a user password?}
    D -->|Yes| E[Password hashing: prefer Argon2id when suitable]
    D -->|No| F{Keying secret involved?}
    F -->|Yes, high entropy| G[HKDF to derive and separate keys]
    F -->|Yes, user password| H[Password-based KDF then use key per purpose]
    F -->|No| I{Authenticate data origin?}
    I -->|Yes| J[HMAC, digital signature, or suitable auth mechanism]
    I -->|No, only detect changes| K[Fast hash such as SHA-256]
```

This is a **directional diagram**, not a replacement for protocol analysis. A real system may need multiple primitives simultaneously: Argon2id for storing passwords, AES-GCM for encrypting backups, HMAC for authenticating messages, and HKDF for deriving session keys.

## 4. Comparing Argon2id, scrypt, bcrypt, and PBKDF2

All four can process passwords, yet they differ in resource profiles, limits, and deployment ecosystems.

| Primitive | Cost-Scaling Mechanism | Common Parameters | When to Consider |
| --- | --- | --- | --- |
| **Argon2id** | Consumes both memory and time; blends properties of Argon2 variants | Memory cost, time cost, parallelism | Preferred starting choice for many new systems when trusted libraries exist |
| **scrypt** | Memory-hard, making bulk candidate evaluation memory-intensive | `N`, `r`, `p` (per library interface) | When environment supports scrypt well or Argon2id is unavailable |
| **bcrypt** | Scales CPU cost via work factor; embeds salt in hash format | `cost` / log rounds | Maintaining legacy systems or broad integration ecosystems; watch input handling |
| **PBKDF2-HMAC** | Iterates an HMAC-based computation many times; mainly increases CPU cost | PRF/HMAC, iteration count, output length | When driven by standards, compliance, or integration requirements for PBKDF2 |

**Argon2id** is usually a strong starting point for password storage in new applications. Its memory parameter increases resource costs for attackers running bulk guesses on GPUs/ASICs; this also requires the server to budget RAM and regulate concurrent verification requests.

**scrypt** is also designed to consume substantial memory, though the meanings and interactions of its parameters differ from Argon2id. You cannot compare scrypt's `N` to Argon2id's `t` by looking at raw numbers.

**bcrypt** has a well-known **72-byte** input limit. That is bytes, not 72 Unicode characters. Some library versions truncate excess bytes while others reject them; verify actual behavior and avoid silent truncation. When long passphrases are required, prefer options without such limits or design a carefully reviewed compatible transition.

**PBKDF2** is widely available across platforms and sometimes required for compliance. However, simply "using PBKDF2" does not prove compliance with FIPS or other standards: verify the algorithm, validated cryptographic module/library, and specific deployment policy. PBKDF2 offers less memory-based resistance against parallel guessing hardware than Argon2id and scrypt.

Never judge strength by algorithm name alone. **Argon2id configured with overly low cost** can pose more risk than another option carefully implemented and tuned. Furthermore, no primitive can rescue an easily guessable password.

## 5. Salt, Pepper, Secret Keys, and Parameters Are Not the Same Thing

| Component | Must Be Kept Secret? | Role and Proper Use |
| --- | --- | --- |
| **Salt** | No | Random value **unique per password**; typically stored with the hash so identical passwords produce different hashes |
| **Cost parameters** | No | Specify computation/memory required per hash/verify; must remain usable for verifying legacy records |
| **Pepper** | Yes, if used | Additional secret kept **outside the hash DB**, managed independently; useful only if not stolen alongside data |
| **HMAC/AEAD key** | Yes | Secret used to authenticate messages or encrypt data; requires lifecycle, access, and revocation management |
| **HKDF info / context label** | Usually no | Separates keys by purpose; labels are not a source of secret entropy |

Salts should be generated with a cryptographically secure random generator; let the password hashing library generate salts automatically whenever possible. A unique random salt of around **16 bytes or more** is common. Never construct salts from emails, timestamps, or predictable fixed strings and treat them as random sources.

A pepper can be a useful extra layer when only the hash DB leaks while the secret store remains secure. Even so, it complicates rotation because the server cannot recompute hashes from original passwords until users submit them again. Never combine a pepper using ad-hoc string concatenation or substitute `SHA256(pepper || password)` for Argon2id entirely.

**Password entropy and primitive cost are two separate factors.** Salts vary the computation per record; KDFs make computations expensive; yet users picking common passwords can still be guessed in the earliest attempts.

## 6. Choosing Computational Cost by Measurement, Not Guesswork

When selecting parameters, balance attacker cost against the capacity to serve legitimate users.

1. **Select the primitive from the threat model and platform requirements.** For password hashing, start with Argon2id if feasible; choose alternatives only for support, standards, or compatibility reasons.
2. **Define a budget for one verification.** Measure latency, peak memory, CPU, and behavior under realistic server load. Never treat a configuration number found online as a security guarantee.
3. **Measure concurrency**, not just a single isolated hash. For instance, an Argon2id configuration using ~64 MiB per run can consume roughly 6.25 GiB for 100 simultaneous runs before overhead; systems need contention caps and resource headroom.
4. **Estimate scaling costs.** Single-core server verification time does not directly reflect guessing speeds of adversaries equipped with multiple machines and GPUs.
5. **Version parameters inside hash records** and review periodically. When raising costs, rehash from successfully verified passwords.

Illustrative example: `memory_cost=65536` (64 MiB), `time_cost=3`, `parallelism=1` is a sample Argon2id baseline for initial measurement, **not a guaranteed optimum or minimum for every environment**.

Additionally, impose a clear input password size cap to prevent resource exhaustion from huge payloads; never truncate silently. For Unicode, normalization and UTF-8 encoding rules must match across registration, login, and password change.

## 7. Python Example: Proper Interface for Storing and Verifying Passwords

This snippet uses `argon2-cffi`. `PasswordHasher` automatically creates salts, embeds algorithm and parameter metadata in the hash, and provides verification plus upgrade detection.

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Illustrative configuration; tune to real load and resources.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, equivalent to 64 MiB
    parallelism=1,
)


def create_password_verifier(password: str) -> str:
    # Called during registration or password reset.
    # The library generates a unique salt per hash.
    return hasher.hash(password)


def authenticate(
    candidate: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        # The library reads salt and parameters from stored_hash.
        hasher.verify(stored_hash, candidate)
    except (
        VerifyMismatchError,
        VerificationError,
        InvalidHashError,
    ):
        # Generic auth failure; never log candidate passwords.
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        # Generate a new hash ONLY AFTER successful verification.
        return True, hasher.hash(candidate)
    return True, None


stored = create_password_verifier("distinct illustrative passphrase")
valid, replacement = authenticate(
    "distinct illustrative passphrase", stored
)
assert valid
```

In a real service, store `stored` in the `password_hash` column instead of the raw password. When `replacement` is not `None`, update the record **conditionally on the old hash** to prevent overwriting a concurrent password change. When changing algorithms or Unicode preprocessing rules, check the record version accurately first before hashing the newly submitted password.

This example only demonstrates hash/verify functionality. Real login flows require TLS in transit, rejecting invalid logins without revealing account existence, rate limiting, session management, MFA where suitable, and secure password reset workflows. You must also enforce concurrency caps on memory consumed by Argon2id calls.

### Why Not Hash and Compare Strings Yourself?

Never write `sha256(candidate) == stored_hash` for user passwords; SHA-256 is too fast if hashes leak. Even after choosing Argon2id, still call the library's `verify` function so formatting and parameters are handled properly. Never roll your own salt format, parser, or matching logic when the library provides a vetted API.

## 8. Contrast: Why Can SHA-256 Be Suitable for Random Tokens?

Compare two types of secrets:

| Attribute | User Password | Token Generated from a Secure Random Source |
| --- | --- | --- |
| Generation source | Human-chosen, often patterned | CSPRNG generating independent random bytes |
| Effective entropy | Can be low despite long strings | Can be very high if enough random bytes are generated |
| Risk when digest leaks | Adversaries run dictionaries and common patterns | Infeasible to enumerate if space is sufficiently large |
| Storage choice | Dedicated password hashing with salt and cost | SHA-256 digest or keyed MAC by design, if token has high entropy |

For example, a token generated from **32 random bytes** spans a possibility space of \(2^{256}\). Assuming a secure generator and no leakage elsewhere, a SHA-256 digest of the token can be sufficiently secure for lookup verification. This **does not apply** to 6-digit OTPs, short guessable reset codes, or user-chosen tokens.

```python
import hashlib
import secrets


def issue_api_token() -> tuple[str, str]:
    # 32 random bytes before URL-safe encoding.
    raw_token = secrets.token_urlsafe(32)

    # Prefix separates purpose from other digest types.
    token_digest = hashlib.sha256(
        b"api-token:v1:" + raw_token.encode("ascii")
    ).hexdigest()

    # Return the raw token to the user only over a secure channel on issuance.
    # The DB stores only the digest for lookup and revocation.
    return raw_token, token_digest
```

This pattern is appropriate when tokens are **randomly generated with sufficient length**, transmitted only over secure channels, and kept out of logs, URLs, telemetry, and other leak paths. When authenticating tokens from sensitive datastores, consider HMAC with a separately held server key depending on operational needs. Fast hashes are not inherently "safe for all credentials"; the distinction lies in **source entropy** and the **attack model**.

## 9. Distinguishing HKDF, HMAC, and AEAD in a Login System

Suppose an application stores user password hashes while also encrypting backups, authenticating messages between services, and deriving session keys from a key-exchange secret. Appropriate primitives may include:

- **Argon2id** for storing password verifiers to resist offline guessing if the DB leaks.
- **AEAD** such as AES-GCM for encrypting backups or data the service must decrypt when authorized. Keys should be provided by proper key management; never use stored password hashes as keys.
- **HMAC-SHA-256** for authenticating messages between parties sharing a secret key. Where origin verification is required without sharing the key with the verifier, consider digital signatures and public-key infrastructure.
- **HKDF** for generating purpose-specific keys from a high-entropy root secret using distinct context labels.

A common error is writing `SHA256(secret || message)` as a custom MAC. That construction can suffer cryptographic flaws, including length-extension issues with certain hash families. When a MAC is needed, use **standardized HMAC with library support**.

Similarly, **AEAD requires following algorithm nonce/IV rules**, dedicated key management, and storing authentication tags. Picking Argon2id for password storage does not automatically solve backup encryption; they are independent control layers.

### When Do You Need a KDF to Derive a Key from a Passphrase?

Suppose a user uses a passphrase to unlock a locally encrypted file. The system needs an encryption key, so it can use **Argon2id in raw-key derivation mode** (or scrypt/PBKDF2) with a random salt and appropriate cost, then encrypt with AEAD using the derived key. When opening the file, the user re-enters the passphrase and the system re-derives the same key from the salt/parameters stored with the file.

Recognize the difference: here the KDF output is **raw key bytes**, whereas in a login service the password hashing output is a **verification record**. Passphrase-encrypted files remain subject to offline guessing if an adversary holds the encrypted file and tag, making unpredictable passphrases and strong KDF cost vital.

## 10. Common Primitive Selection Mistakes

| Wrong Choice | Consequence | Fix |
| --- | --- | --- |
| Storing `SHA256(password)` or `SHA512(password)` | Enables very fast guessing after DB compromise | Use Argon2id/scrypt/bcrypt/PBKDF2 with unique salts and measured parameters |
| Merely adding a salt to SHA-256 | Stops precomputed tables but fails to slow guessing enough | Switch to dedicated password hashing |
| Using HKDF directly on user passwords | Adds no meaningful guessing cost for low-entropy passwords | Apply a password-based KDF before using derived keys |
| Storing AES-encrypted passwords just to match logins | Forces managing a key capable of decrypting all passwords | Store one-way password hash records |
| Using SHA-256 to "authenticate" data where an adversary can alter both data and hash | Adversary can swap both content and valid digest | Use HMAC, digital signatures, or a trusted reference hash source |
| Reusing one raw key for multiple purposes | Increases cross-protocol impact risk | Separate keys via HKDF or another context-labeled mechanism |
| Hiding salt/algorithm as the sole secret | Adversary holding the record can still guess passwords | Assume algorithm, parameters, and salt are exposed; protect with KDF and strong passwords |
| Setting extreme Argon2id parameters without load testing | Slow verification can exhaust RAM/CPU under login floods | Benchmark concurrency, cap contention, and tune budgets |
| Changing hash settings and assuming old records get stronger | Old hashes and old backups retain weak settings | Rehash after valid verification, handle legacy records and restore plans |
| Using SHA-256 for low-entropy PINs/OTPs just because it works for random tokens | Short candidate spaces remain easy to enumerate | Combine attempt limits, expiration, session binding, and suitable controls |

## 11. Primitive Decision Exercises

### Scenario A — Storing Passwords for an E-Commerce Website

An application needs to store passwords to verify subsequent logins and faces DB breach risk. One proposal suggests encrypting all passwords with AES-GCM.

**Choice:** use password hashing such as **Argon2id** with unique salts, tested cost parameters, and a `verify` function. AES-GCM is meant for data that must be decrypted; the website does not need to recover plaintext passwords for login.

### Scenario B — Creating Two Keys from One Key-Exchange Secret

A protocol produces a high-entropy shared secret and needs separate keys for encryption and another distinct purpose.

**Choice:** use **HKDF** with `info` labels distinguishing purposes and specifying context clearly. Do not use Argon2id simply because it is a widely recommended password hashing name.

### Scenario C — Machine-Generated API Tokens

A service issues random tokens from 32 CSPRNG bytes and stores only a representation for lookup. Does every token need Argon2id?

**Choice:** not necessarily. For high-entropy tokens, a **SHA-256** digest can work; consider HMAC depending on the secret model and operational needs. Protect issuance channels, storage, logs, and token revocation. If switching to short human-entered codes, re-evaluate.

### Scenario D — Legacy Application Only Has PBKDF2

Infrastructure mandates a validated library for a specific compliance profile that does not yet support Argon2id. Should you write your own Argon2id to be "stronger"?

**Choice:** never write custom cryptographic algorithms. Use **PBKDF2-HMAC** from the vetted library with unique salts, appropriately measured iteration counts, and concrete compliance documentation. Plan an upgrade once platform constraints change.

### Scenario E — Backups Were Stolen Despite Strong Hashes

A backup contains Argon2id hashes with unique salts, yet a few users chose common passwords. Which layer is missing?

**Choice:** password hashing makes each guess expensive but cannot unconditionally protect weak passwords. Block common/breached passwords, support password managers, add MFA, encrypt and restrict access to backups, and run incident response procedures.

## 12. Pre-Production Primitive Checklist

Before deploying, engineering teams can use these questions in design reviews:

1. **What are the asset and security goal?** Password verification, key derivation, message origin proof, tamper detection, or encryption for recovery?
2. **What is the secret source's entropy?** Human password, short PIN, random token, or securely generated root key?
3. **Can an adversary test candidates offline?** Could they obtain hashes, salts, backups, encrypted files, or token digests?
4. **Does the primitive use the right interface and parameters?** Password hashing with salt and `verify`, HKDF with context-separating `info`, AEAD with nonce/tag management, HMAC with proper keys?
5. **Have costs and concurrency been measured?** Including verification latency, memory, input limits, and request-flood resilience.
6. **Is there an upgrade and recovery plan?** Do records store algorithm/cost, and is there handling for legacy hashes, old backups, and password resets?
7. **Are system-level controls complete?** TLS, MFA, rate limiting, log protection, key management, access controls, and monitoring.

The core principle is matching the **primitive to the security goal and attack model**, not merely picking a "strong-sounding algorithm name." For **login passwords**, prefer well-maintained password hashing (typically Argon2id), unique random salts, measured cost, and hash-upgrade workflows. For **high-entropy keys**, use a KDF such as HKDF for context separation; for **message authentication**, use HMAC; for **data needing decryption**, use AEAD. Each choice must be paired with corresponding protocol design and operational controls.
