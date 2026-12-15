# How Does Password Hashing Differ from Encryption?

In a login system, the server needs to answer the question **"does the user know the right password?"**, not retrieve the original password. This difference in requirements determines how data should be protected: **login passwords should be stored using a purpose-built password hashing algorithm**, whereas **encryption** is appropriate when the system genuinely needs to decrypt data for reuse.

Both techniques appear in cryptography, yet they solve two different problems. Confusing them can cause an application to store passwords in a recoverable form, or use an overly fast hash function to defend against an attacker who has stolen the database.

## 1. Goal: Verification or Data Recovery?

### Encryption: securing content while allowing decryption

Encryption transforms **plaintext** into **ciphertext** using an algorithm and a key. A party holding the appropriate key can decrypt it to recover the plaintext. For example, a storage service may need to encrypt a document yet still decrypt it so a user can read it; a secrets management system may need to decrypt credentials for an external service when establishing a connection.

With symmetric encryption, the same secret key (or a related derived key) serves both encryption and decryption. A modern example is **AES-GCM**, which provides both confidentiality and tamper detection when used properly. When data must be recoverable, key protection and management are essential: if both the ciphertext **and** the key are exposed, an attacker can read the plaintext again.

### Password hashing: checking an entered value

Password hashing takes a password and produces a **hash record for verification**. The system stores that record, and at login uses the password the user just entered to check whether it matches. The verification process **requires no "decryption" operation on the hash to retrieve the password**.

The point to understand accurately: *having no decryption operation* does not mean *the password cannot be guessed*. An attacker can test candidate passwords and check each candidate against the exposed hash. Therefore, good password hashing must make **each attempt consume substantial time, memory, or both**.

| Criterion | Encryption | Dedicated password hashing |
| --- | --- | --- |
| Primary goal | Conceal data while permitting recovery | Verify a supplied password |
| Reversibility | Decryptable when the appropriate key is present | No direct decryption function |
| Secret to protect | Encryption key | User password; optionally a separate *pepper* if implemented |
| Stored value | Ciphertext, along with required metadata like nonce/IV and tag | Hash string containing algorithm, cost parameters, salt, and derived output |
| When stored data is stolen | Attacker needs the key to decrypt | Attacker can guess passwords **offline** |
| Appropriate algorithms | E.g., AES-GCM for data needing decryption | E.g., Argon2id, scrypt, bcrypt, PBKDF2 |
| Use cases | Encrypting documents, secrets needing recovery | Storing login password verification data |

**Selection rule:** if the system only needs to know whether an entered password is correct, use password hashing. If a business workflow strictly requires recovering the original value, evaluate encryption and key management; do not try to use hashing for data that must be decrypted.

## 2. Password Hashing in the Login Flow

During **registration or password change**, the server executes these steps:

1. Receive the password over a TLS/HTTPS-protected connection; keep plaintext only within the necessary processing scope.
2. Invoke a dedicated password hashing library. The library creates a **unique random salt** per record and applies the configured algorithm and cost parameters.
3. Store the **formatted hash string** in the database—never store plaintext passwords or decryptable encrypted passwords.

During **login**, the server retrieves the stored hash string and calls `verify(stored_hash, candidate_password)`. The library reads the algorithm, salt, and parameters from the record to compute and match. Only if valid does the application proceed to establish a login session; if invalid, authentication is rejected.

```mermaid
flowchart TD
    A[User creates password] --> B[Library generates random salt]
    B --> C[Password hashing with cost parameters]
    C --> D[(Store hash string in DB)]
    E[User enters password at login] --> F[Read stored hash string]
    D --> F
    F --> G[verify: recompute using stored salt and parameters]
    E --> G
    G --> H{Match?}
    H -->|Yes| I[Authentication succeeds]
    H -->|No| J[Deny login]
```

An Argon2id hash string has an illustrative structure like the following (the salt and output segments are abbreviated):

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Here `m` denotes memory cost (in KiB), `t` denotes iteration count, and `p` is parallelism. The stored string typically **exposes the algorithm name, parameters, and salt openly**; keeping those details secret is not the primary defense mechanism. The password value itself is what must not be retained. Do not split this string manually to write custom comparisons: the library's `verify` function handles parsing and appropriate matching.

## 3. Why Is Ordinary SHA-256 Not Enough to Store Passwords?

General-purpose cryptographic hash functions like SHA-256 and SHA-512 are engineered to compute **fast**. That property is useful for data integrity checks, digital signatures, or other cryptographic protocols, yet disadvantageous when protecting human-chosen passwords.

Suppose an account database leaks and an attacker obtains the hash strings. They do not need to send requests to the server: they can download common password lists and variations of names/birthdates, then compute hashes for each candidate on their own hardware. This is **offline password guessing**. Application login rate limits cannot block this process because the application is no longer in the guessing path.

- `SHA256(password)` is both fast and produces identical output for identical input. If two users pick the same password, their hashes match; precomputed hash tables can also be reused.
- `SHA256(salt || password)` with a unique random salt per user resolves hash collisions for identical passwords and limits reuse of precomputed tables, **but SHA-256 is still far too fast** for password storage.
- Argon2id, scrypt, bcrypt, and PBKDF2 are designed to raise guessing costs by performing more work for **each** candidate password. Argon2id and scrypt can also require substantial memory, making large-scale guessing much more expensive.

For instance, an 8-digit PIN has at most `10^8` possibilities without additional constraints. Fast hash algorithms allow testing huge numbers of candidates in a short period; password hashing algorithms increase the cost per attempt, **yet do not turn a weak password into a strong one**. Long, unpredictable, non-reused passwords remain necessary.

## 4. What Roles Do Salt and Pepper Play?

A **salt** is a random byte string generated **uniquely for each password**, commonly at least 16 bytes long in standard practice. The salt is fed into hash derivation. Two accounts using the same password with two different salts will have different hash records (with overwhelming probability).

Salt solves three practical problems: it ensures hashes of identical passwords no longer match, prevents using a single precomputed hash table across all accounts, and forces an attacker to perform separate work for each salt. **Salt is not a secret key**: it may be stored alongside the hash and does not require separate encryption. Let a reputable library generate salts using a secure random number generator; do not use usernames, current timestamps, or a fixed string instead of a random salt.

A **pepper** is an optional system-wide secret kept **separate from the hash database** (such as in a key/secrets management system). Unlike salt, pepper must be kept confidential; if leaked, its added benefit disappears. Pepper is a conditional enhancement: you must consider key rotation procedures, recovery upon secret loss, and impact on verifying existing passwords. Do not ad-hoc concatenate a pepper into a hash without an appropriate design and library support.

| Element | Must be secret? | Should it be unique per password? | Role |
| --- | --- | --- | --- |
| Salt | No | Yes, random and independent | Prevents duplicate hashes and shared precomputed tables |
| Pepper (optional) | Yes | Not necessarily | Adds a secret outside a leaked DB |
| Cost parameters | No | Can be uniform per configuration version | Defines resources required to test one candidate |

## 5. Which Algorithms Are Suitable for Password Hashing?

All algorithms below are more suitable than fast general-purpose hashes, though they carry different characteristics and limitations.

| Algorithm | Key characteristics | Points to note |
| --- | --- | --- |
| **Argon2id** | Modern design with tunable time, memory, and parallelism; balances memory-hardness and side-channel resistance | Usually the preferred choice for new applications when platforms and libraries support it |
| **scrypt** | Memory-hard key derivation function with configurable cost parameters | Suitable option when Argon2id cannot be used; tune parameters against resource budgets |
| **bcrypt** | Widely supported, with a `cost` parameter to increase processing rounds | Common **72-byte** input limit; handling of long passwords and encoding must be clearly defined by the library without silent truncation |
| **PBKDF2** | Uses an HMAC-based pseudorandom function with many iterations; broad ecosystem and standards support | Primarily increases **CPU cost**, offering less resistance against parallel hardware advantages than memory-hard designs; often chosen under compatibility/compliance constraints |

Do not pick one fixed cost number for every system. For Argon2id, tune `memory_cost`, `time_cost`, and `parallelism` after measuring on real infrastructure; for bcrypt use `cost`; for PBKDF2 use the iteration count. Cost levels must be high enough to slow guessing, while still allowing the system to handle legitimate login volume under heavy load. Values should be reviewed and raised gradually as hardware or security recommendations evolve.

An important distinction: **password-based key derivation** and **storing hashes for password authentication** may share KDFs like Argon2id/PBKDF2, yet the outputs serve different purposes. When an encryption key derived from a user's password is needed, design the use of the derived key, salt, encryption algorithm, and integrity protection separately; do not treat the hash string stored in the DB as a shared encryption key.

## 6. Implementation Example: Registration, Verification, and Hash Upgrades

The Python example below uses the `argon2-cffi` library to demonstrate the proper interface of **dedicated password hashing**. Parameter `memory_cost=65536` means roughly **64 MiB** per computation, and `time_cost=3` means three iterations; this is an **illustrative** configuration that must be load-tested and tuned before production use.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,   # KiB (64 MiB)
    parallelism=1,
)


def hash_for_registration(password: str) -> str:
    # The library generates a new salt automatically and returns a parameterized hash string.
    return hasher.hash(password)


def verify_for_login(candidate: str, stored_hash: str) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, candidate)
    except VerifyMismatchError:
        return False, None
    except (VerificationError, InvalidHashError):
        # Malformed hash data or verification error: deny access.
        # Record internal failure via safe telemetry without logging the password.
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        # Compute a new hash only after the password has been verified successfully.
        return True, hasher.hash(candidate)
    return True, None
```

**Integration pattern:** at registration, save the output of `hash_for_registration` into the `password_hash` column. At login, fetch the hash by account identifier and call `verify_for_login`. If it returns `(True, new_hash)`, issue a login session per application policy and update the hash record to `new_hash`; perform the update **conditionally against the old hash** to avoid overwriting a concurrent password change. If `new_hash` is `None`, no DB write is needed. Password recovery flows use a **time-limited, single-use reset token** to subsequently hash a new password rather than sending the "current password" to the user.

Hash formats typically carry legacy parameters, allowing upgrades to happen **gradually upon the next valid login**. For records that are overly outdated or lack safe verification conditions, the application may require a password reset. Never assume that changing default configuration automatically updates every already-stored hash.

A complete application also needs to handle missing accounts, hash formatting errors, concurrency during data updates, and resource limits when many verifications happen simultaneously. The snippet above illustrates only the hash/verify layer, not the entire login service.

## 7. What Does Password Hashing Protect—and What Doesn't It?

Consider three independent scenarios:

1. **An attacker only steals a copy of the user table:** if the table contains only strong Argon2id hashes, independent salts, and unpredictable user passwords, offline guessing becomes substantially harder. However, common passwords can still be discovered.
2. **An attacker can send continuous login requests:** **rate limiting**, automated guessing protections, and anomaly monitoring are required. Hashing algorithms do not block online requests on their own.
3. **An attacker compromises the application server or steals an active login session:** password hashing does not replace server hardening, session management, access control, or multi-factor authentication (MFA).

Combined defense layers should include: TLS/HTTPS to protect passwords in transit; dedicated hashing to limit damage from DB breaches; rate limiting and account enumeration defenses on authentication endpoints; MFA on high-protection accounts; and secure session and password reset handling. Never write passwords to logs, URLs, analytics events, error messages, or incident trackers.

Additionally, setting hash costs too high can exhaust CPU/RAM when many logins occur concurrently. Parameter tuning must account for **concurrent resource consumption**, not just the latency of a single isolated `verify` call.

## 8. Common Misconceptions and Design Mistakes

| Misconception or anti-pattern | Problem | Correct practice |
| --- | --- | --- |
| "Encrypting passwords with AES is safer than hashing because it's stronger." | The application can decrypt all passwords if the key is compromised. | Use password hashing when only verification is needed and plaintext recovery is unnecessary. |
| "Running SHA-256 twice is enough." | Fast hashes still permit testing massive numbers of candidates. | Use Argon2id/scrypt/bcrypt/PBKDF2 with appropriate cost. |
| "Salts must be kept hidden." | Salt is not a secret; hiding it does not solve guessing attacks. | Generate a unique random salt and store it alongside the hash. |
| "One system-wide salt is enough." | Identical passwords can still yield identical hashes; attacks across accounts remain easy to reuse. | Use a distinct salt for every password record. |
| "Once hashed, the login API needs no protection." | Attackers can still guess passwords online. | Add rate limiting, monitoring, and session protection. |
| "Once hashed, it never needs upgrading." | Costs adequate today may become too weak in a few years. | Store parameterized formats, raise costs, and rehash after successful verification. |
| "If forgotten, just read it back from the DB." | Requires the system to store recoverable secrets. | Issue a password reset workflow with a secure token. |

## 9. Self-Check

**Scenario A:** two users choose the same password, but the system uses Argon2id with two independent random salts. Should their hash strings match? **No.** Different salts lead to different outputs, even with identical original passwords.

**Scenario B:** an engineering team replaces `SHA256(password)` with `SHA256(salt || password)` and claims offline guessing is solved. Is that conclusion valid? **No.** Salt prevents reusing precomputed hashes across records, yet does not make each SHA-256 calculation expensive enough. A dedicated password hashing algorithm is required.

**Scenario C:** a service needs to retrieve a partner's API key to call APIs on a user's behalf. Should it store only a hash of that key? **No.** Because the program needs to reuse the original value, this is a recoverable secret storage problem; appropriate encryption and key/secrets management are required. It differs from user login password verification.

**Scenario D:** after increasing Argon2id cost settings, do old records automatically become stronger? **No.** They continue using parameters from their old hashes until rehashed, typically upon a subsequent successful login or a controlled password reset campaign.

The key point to remember is that **encryption serves authorized decryption; password hashing serves verification without password recovery**. Password protection quality depends simultaneously on a suitable slow algorithm, unique salts, benchmarked cost parameters, password policies, and the security of the entire login flow.
