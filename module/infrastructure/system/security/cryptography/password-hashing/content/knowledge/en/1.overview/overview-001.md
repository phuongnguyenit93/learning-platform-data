# What Is Password Hashing?

## 1. Why Shouldn't Systems Store Raw Passwords?

When a user registers an account, the server needs a way to verify the password on subsequent logins. The simplest approach is to store the plaintext password and compare against it, but this creates a severe risk: if an attacker manages to read the database, they immediately see the password of every account. Exposed passwords can also be tried on other services if users reuse them.

**Password hashing** is a method of transforming a password into a value used for future verification without the system **needing to store the original password**. At login time, the system runs a purpose-built password hashing algorithm on the password the user just entered and checks the result against the stored data.

Key point: a hash value cannot be directly "decrypted" to recover the password, **but the password can still be guessed** by trying candidate values. Because human-chosen passwords are usually much more predictable than random cryptographic keys, a password hashing algorithm must make each guess sufficiently resource-intensive to make mass cracking expensive.

> **Goal:** If the account database is stolen, an attacker cannot immediately read the passwords and must pay a significant cost to try guessing each password. Password hashing reduces the damage of a data breach; it cannot save overly weak passwords and does not replace login protection measures.

## 2. How Does Password Hashing Work?

A secure password hash record typically depends on four components:

1. **User password**: the secret entered by the user, kept in memory only long enough to process the request.
2. **Salt**: a random byte string unique to each hash generation, ensuring two accounts with the same password still have different hashes.
3. **Algorithm and cost parameters**: for example, Argon2id along with memory size, iteration count, and parallelism; these parameters determine how expensive each guess is.
4. **Output value**: the data the application stores to verify the password later.

Overview diagram:

```mermaid
flowchart TD
    A[User chooses a password] --> B[Library generates a random salt]
    B --> C[Password hashing algorithm<br/>Argon2id + cost parameters]
    A --> C
    C --> D[Store algorithm, parameters,<br/>salt, and hash in database]
    E[User enters password at login] --> F[Read stored record]
    D --> F
    F --> G[Library verifies with<br/>stored salt and parameters]
    E --> G
    G --> H{Match?}
    H -->|Yes| I[Authentication succeeds]
    H -->|No| J[Deny login]
```

During registration or password change, the library generates a new salt and hash. During login, **never generate a new salt to compare against the old hash**: the library extracts the salt and parameters embedded in the stored record, performs the corresponding computation, and verifies the result.

A standard-format record typically looks like this (this is an **illustrative structure**, not a real hash):

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Here `argon2id` identifies the algorithm; `v` is the version; `m`, `t`, and `p` are the memory usage (KiB), time cost, and parallelism respectively; the final two parts contain the encoded salt and hash result for storage. Specific values must be benchmarked and chosen per system. Reputable libraries typically generate, parse, and verify this entire string for the application.

### Example: same password, two different outputs

Suppose Alice and Bob both choose the password `CaPhe!2026`:

| Component | Alice's account | Bob's account |
| --- | --- | --- |
| Entered password | `CaPhe!2026` | `CaPhe!2026` |
| Random salt | `salt_A` | `salt_B` |
| Stored hash | `Hash(password, salt_A, cost)` | `Hash(password, salt_B, cost)` |

Because `salt_A` differs from `salt_B`, the two outputs are also different even though the password is the same. The salt is **not a secret**; it is stored alongside the hash. Security comes from the algorithm, computational cost, and password unpredictability, not from hiding the salt.

## 3. How Does It Differ from General Hashing and Encryption?

| Mechanism | Primary purpose | Recover original input? | Suitable for storing passwords? |
| --- | --- | --- | --- |
| Fast hash such as SHA-256, SHA-3 | Integrity checking, identifier generation, or protocol building block | Not directly reversible, but easy to test very large numbers of candidate passwords | **No**, if used directly on passwords, even with a manually added salt |
| Symmetric encryption such as AES-GCM | Keep data confidential while allowing key holders to decrypt | **Yes**, when the key is available | **Not a standard choice** for password verification; leaking the key can expose all encrypted passwords |
| Password hashing such as Argon2id, bcrypt, scrypt, PBKDF2 | Verify passwords with adjustable guessing cost | No decryption; only tests candidate passwords | **Yes**, when properly configured and using a trusted library |

SHA-256 is a good cryptographic hash function for appropriate purposes, but it is designed to run **fast**. If `SHA256(password)` is used for a user database, an attacker can test massive volumes of passwords per second on specialized hardware. Manually iterating SHA-256 multiple times still does not replace a purpose-built, peer-analyzed password hashing mechanism.

**Password hashing is a form of password-based key derivation** used to store and verify credentials. Some algorithms in the same family are also used to derive encryption keys, but in the login problem we only store a *verifier* (verification data) and do not retain a key to decrypt passwords.

## 4. Why Do Salt and Computational Cost Matter?

### Salt prevents reusing cracking results

Without a salt, two users with the same password usually have the same hash. An attacker can identify accounts sharing the same password and reuse precomputed hash tables, commonly called *rainbow tables*, to look up multiple records.

A random, sufficiently long, and practically unique salt for each hash makes precomputation or sharing attack results ineffective. When a user changes or resets their password, the system should generate a **new salt**. Common practice is to use a random salt of at least 128 bits, though the best approach is to let the password hashing library generate the salt according to its own format and recommendations.

A salt **does not make a password like `123456` strong**. An attacker who knows the salt can still try `123456` against each record. Therefore, salt must be combined with a resource-intensive algorithm and good password policies.

### Computational cost slows down password guessing

An attacker who steals a database can perform **offline cracking**: they do not need to send requests to the server, so login attempt limits no longer protect the exposed hashes. Each guess will consume the amount of time and/or memory required by the algorithm.

Three common cost axes are:

- **Time / iteration count:** increases the work performed for each candidate.
- **Memory:** forces each attempt to occupy significant RAM, reducing the advantage of hardware running many attempts in parallel.
- **Parallelism:** adjusts the number of threads that can be used in a single computation, depending on the algorithm and configuration.

Cost configuration must balance resistance to guessing against latency and server RAM/CPU usage when many users log in concurrently. Do not pick one universal number to apply to every machine, and do not invent a custom algorithm.

## 5. Common Algorithms

| Algorithm | Characteristics | Usage guidance |
| --- | --- | --- |
| **Argon2id** | Combines resistance to certain side-channel attacks with resistance to hardware-based cracking; allows tuning time, memory, and parallelism | Preferred choice for most new systems when suitable libraries and environments are available |
| **scrypt** | Memory-hard key derivation function that increases the cost of parallel attacks | Suitable option when Argon2id is unavailable and resources can be configured properly |
| **bcrypt** | Widely adopted algorithm with a `cost` parameter; primarily tunes computational time | Common in legacy systems; note the ~**72-byte** input limit and how the library handles long passwords |
| **PBKDF2** | Uses a pseudorandom function such as HMAC-SHA-256 and an iteration count; primarily increases CPU cost without heavy memory usage | Useful when compatibility, standards, or compliance environments only permit approved primitives |

A few notes when choosing an algorithm:

- Do not treat `bcrypt` and `PBKDF2` as "unsafe in all cases": security also depends on cost, library, password strength, and operations. However, memory-hard algorithms like Argon2id generally have an advantage against modern cracking.
- With bcrypt, the limit is **72 bytes**, not 72 Unicode characters. Do not silently truncate long passwords or apply ad-hoc input preprocessing; understand the library's exact behavior and plan migration to a modern algorithm.
- With PBKDF2, the choice of HMAC variant and iteration count must follow current security guidance; configurations from years ago may now be too weak.
- Never substitute Argon2id with `MD5(password)`, `SHA1(password)`, `SHA256(password + salt)`, or a "homegrown" chain of transformations.

## 6. Implementation Example: Registration, Login, and Hash Upgrades

The example below uses Python and the `argon2-cffi` library. The library automatically generates a salt when calling `hash()` and stores the algorithm, parameters, salt, and hash in the resulting string. `verify()` uses the stored metadata; if the password is wrong, the library raises an error. This is a processing flow example and does not include database queries or session management.

```python
# Install: pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

hasher = PasswordHasher()  # Tune configuration after real-world benchmarking.


def create_password_record(password: str) -> str:
    # Store only the returned string; never store the raw password.
    return hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    # When current configuration is stronger than the old one, generate a new hash
    # after successful verification so the application can update the database.
    newer_hash = hasher.hash(password) if hasher.check_needs_rehash(stored_hash) else None
    return True, newer_hash
```

Usage flow:

1. **Registration / password reset:** call `create_password_record(password)` and store the returned string in the account's `password_hash` field.
2. **Login:** retrieve the account's `password_hash`, call `verify_password(password, stored_hash)`; authenticate only when the first return value is `True`.
3. **Upgrade:** if the function returns `newer_hash`, update the corresponding record after successful login. In systems with concurrent requests, use a conditional update so you do not overwrite a newer version.

The `check_needs_rehash()` function only tells you whether the record matches the **library's current configuration**. To upgrade safely, the system must manage configuration according to an explicit policy; do not accidentally downgrade cost due to differing defaults across deployments. Also account for the RAM/CPU budget under high load, especially with Argon2id.

> **Practical rules:** Never generate salts from the current timestamp, username, or sequential numbers; never compare hashes via raw string equality when the library provides a verification API; never store or log raw passwords, even when verification fails.

## 7. How Far Does Password Hashing Protect?

Distinguish between two scenarios:

| Scenario | What does the attacker have? | Primary defenses |
| --- | --- | --- |
| **Online guessing** | Access to the login form to submit guessed passwords | Rate limiting, anomaly detection, MFA, error responses that do not reveal account existence |
| **Offline cracking** | A copy of the database containing salts and password hashes | Dedicated password hashing algorithm, unique salt per hash, sufficiently strong cost parameters, hard-to-guess passwords |

Even when hashes are stored properly, an attacker can recover some weak passwords using dictionaries, common password lists, and variations based on personal information. Conversely, server-side login rate limiting cannot stop offline cracking once the database has been leaked. Therefore, both sets of controls must be combined.

Some systems also use a **pepper**: a system-level secret managed separately from the database, such as in a secrets manager or HSM. A pepper can increase difficulty when only the database is leaked, but deployment, rotation, and recovery if the pepper is lost are more complex. A pepper **does not replace a salt, an appropriate algorithm, or cost parameters**.

## 8. Production Readiness Checklist

- [ ] Use a well-maintained, purpose-built algorithm; prefer Argon2id when appropriate.
- [ ] Let the library generate a unique random salt per hash; store it alongside the algorithm and parameters.
- [ ] Measure latency and resource consumption at expected login load; choose cost strong enough without causing service bottlenecks.
- [ ] Verify using the library API, treat malformed hashes as failed logins, and never expose passwords in logs.
- [ ] Plan gradual hash upgrades upon successful user login, along with a password reset flow for inactive accounts.
- [ ] Protect the login flow with TLS, rate limiting, MFA where appropriate, and error messages that avoid account enumeration.
- [ ] Verify password length and Unicode policies, especially if using bcrypt.

## 9. Knowledge Self-Check

1. **If the database is leaked, why is using only SHA-256 to hash passwords insufficient?** Because SHA-256 is very fast, making it relatively cheap to test massive numbers of candidate passwords.
2. **Should two users with the same password have the same password hash?** No. Independent random salts make the stored values different.
3. **Does a salt need to be kept secret?** No. The salt usually sits alongside the hash; its purpose is to prevent reusing cracking results, not to act as a secret key.
4. **When increasing Argon2id parameters, must users be forced to change passwords immediately?** Not necessarily. You can verify against the old hash and generate a new hash with the new configuration upon successful login; accounts that have not logged in for a long time need a supplementary strategy.
5. **Does password hashing eliminate the need for MFA and login rate limiting?** No. Password hashing mainly reduces damage if hash data is stolen, whereas MFA and rate limiting protect the online authentication flow.

**Takeaway:** Password hashing is a way to **store data to verify passwords without storing the passwords themselves**. A sound design combines a dedicated algorithm like Argon2id, random salts, appropriate computational cost, a hash upgrade process, and login protection layers.
