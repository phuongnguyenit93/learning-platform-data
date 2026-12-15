# What Is Salt in Password Hashing?

> **Chapter:** Salt
>
> **Module Scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — learn how to store and verify passwords securely against offline guessing, distinguish password hashing from general encryption; understand Argon2id, bcrypt, scrypt, and PBKDF2; practice using salt, tuning hashing cost, upgrading hashes, and protecting the login flow. This lesson focuses on the nature, purpose, usage, and limitations of **salt**.

## 1. What Is Salt?

**Salt** is an additional value, usually a sequence of random bytes, generated **individually each time a password hash is created**. The salt is fed into the password hashing algorithm alongside the password to produce the value stored in the database. When two accounts choose the same password, two different salts will cause the hash outputs to differ with overwhelming probability.

```text
Account A password: "mat khau cua toi"
Salt A:             random value A
Hash A:             PasswordHash("mat khau cua toi", Salt A, cost)

Account B password: "mat khau cua toi"
Salt B:             random value B
Hash B:             PasswordHash("mat khau cua toi", Salt B, cost)

Salt A != Salt B  =>  Hash A != Hash B (almost certainly)
```

The strings above only illustrate the principle, are **not real hashes**, and sample passwords should not be used in applications. In practice, modern password hashing functions like Argon2id usually generate the salt automatically and encode the salt along with the algorithm parameters into the stored hash string.

Salt has three easy-to-remember properties:

1. **Different across hashes:** every time a new hash is created, use a new salt, independent of previous salts.
2. **Does not need to be kept secret:** the salt is usually stored right alongside the hash and can be read to verify the password.
3. **Does not replace a strong password or a slow hashing algorithm:** salt invalidates certain ways of leveraging precomputed results, but it does not prevent testing individual candidate passwords against a known salt.

Conceptual model:

```text
stored_record = PasswordHash(password, random_salt, work_factor)
```

This is a descriptive expression; in application code, you should use the library's `hash()`/`verify()` APIs. Do not manually concatenate passwords and salts with SHA-256 or design a custom algorithm to store passwords.

## 2. Why Is Salt Needed If a Hash Function Is Already Used?

Suppose a system stores `SHA-256(password)` directly for thousands of accounts. Because a hash function is deterministic, every account using the same password will have the **same hash result**. An attacker who obtains the hash table can identify accounts sharing the same password and use precomputed tables (*rainbow tables*, dictionaries of common hashes) to match them in bulk.

Salt directly addresses these two problems:

- **Eliminates hash sharing across multiple accounts:** even if two users share the same password, different salts yield different hashes. The attacker must run tests for each specific salt rather than using a single test result against the entire table.
- **Defeats bulk lookup via shared precomputed hash tables:** a precomputed password → hash mapping table created without knowing each record's salt no longer matches directly; precomputing tables for many salts causes storage and computation costs to increase dramatically.

### Illustrating the Offline Guessing Risk

| Storage approach | When two users share the same password | What an attacker can do after obtaining the DB |
| --- | --- | --- |
| `SHA-256(password)` | Same hash, exposing password reuse relationships. | Use a precomputed hash list or one trial pass across many accounts. |
| `SHA-256(salt + password)` with unique salt | Usually produces different hashes. | Must test per salt, **but SHA-256 is still too fast**; insufficient for secure password storage. |
| `Argon2id(password, salt, cost)` with unique salt | Usually produces different hashes. | Must pay the algorithm's CPU/memory cost for each guess; this is the appropriate design direction. |

Salt cannot prevent **offline** guessing if the password is too weak. Once the salt and hash are obtained, an adversary can pick a candidate password, compute the password hash with that salt, and check for a match. Therefore, salt must be combined with a **dedicated password hashing algorithm with a work factor** (prefer Argon2id in many new systems; consider scrypt, bcrypt, or PBKDF2 depending on deployment constraints).

## 3. What Characteristics Should Salt Have?

| Property | Practical recommendation | Why |
| --- | --- | --- |
| **Randomly generated** | Use a cryptographically secure pseudorandom number generator (*CSPRNG*) or let the hashing library generate it. | Reduces the risk of structured salts that easily collide, can be guessed, or get reused. |
| **Unique per hash** | Generate a new salt each time a password is set/changed or rehashed. | Avoids a shared salt that would allow many accounts to be attacked using the same precomputed results. |
| **Sufficiently long** | 16 random bytes (128 bits) is a common, strong standard for avoiding salt collisions; follow the algorithm/library requirements. | A space of 2^128 values makes accidental collision probability negligible at typical application scales. |
| **Stored intact** | Store alongside the hash or in the format specified by the library. | Verification must use the exact salt that created the original hash. |
| **Does not need encryption to hide the salt** | Allow the salt to appear in the hash string; still protect database access. | Password hashing security does not rely on keeping the salt secret. |

**Note on collision probability:** Random salts can mathematically collide, but with 128 properly generated bits, that probability is extremely low even when a system stores a very large number of passwords. We do not need a global salt-tracking database to guarantee absolute uniqueness in typical applications. What matters is using a reliable CSPRNG and not intentionally reusing salts.

### Salt Must Not Be Derived from Account Data

The following values should not be chosen as salt:

```text
Wrong: salt = "password-salt"             # One fixed salt for all accounts
Wrong: salt = email                       # Predictable data that can change
Wrong: salt = user_id                     # May be sequential and non-random
Wrong: salt = current_date                # Many users share the same date
Wrong: salt = insecure random()           # Does not guarantee cryptographic properties
Right: let the password hashing API generate the salt using a CSPRNG
```

Salt does not strictly have to be **unpredictable** once stored (since it is inherently public), but generating it via a CSPRNG with an appropriate length is the simple, reliable way to avoid repetition and exploitable structure. Do not confuse this requirement with generating *password reset tokens*: reset tokens must be kept secret and unpredictable.

### When Is Salt Generated?

- **Registration:** generate a new salt when creating the hash for the initial password.
- **Password change or reset:** generate a new salt for the new hash, even if the user happens to choose the old password again.
- **Work factor increase / algorithm migration:** after verifying a valid password, generate a new hash with a new salt and the current parameters.
- **Normal login:** **do not generate a new salt to check**; the verifier reads the salt attached to the stored hash. Only generate a new salt during a rehash step.

## 4. How Is Salt Stored and Used During Login?

With Argon2id, the hash string typically uses the PHC format containing the algorithm, version, cost parameters, salt, and hash output. The example below is only an **illustrative structure**:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

Where `m` represents memory (in KiB under common usage), `t` is the number of iterations, and `p` is the parallelism level. The salt and hash output are typically represented as storage-safe encoded strings; **representational encoding** such as Base64 is not synonymous with encryption for secrecy.

When verifying a password, the library reads the parameters/salt from the stored record, runs the computation according to the corresponding algorithm, and checks the candidate. Here is a visual illustration:

```mermaid
flowchart TD
    A["Registration: receive password"] --> B["Library generates random salt"]
    B --> C["Hash with Argon2id + salt + cost"]
    C --> D["Store hash string containing parameters, salt, output"]
    E["Login: receive candidate password"] --> F["Retrieve stored hash string"]
    D --> F
    F --> G["Library reads salt and cost from hash"]
    G --> H["Verify candidate password"]
    E --> H
    H --> I{"Match?"}
    I -- "No" --> J["Return generic authentication error"]
    I -- "Yes" --> K["Check MFA, account status, then create session"]
```

Assuming the hash is stored in a `password_hash` column, the application may only need a single column holding the PHC string. There is no need to add a separate `salt` field if the library already embeds the salt properly; manually splitting/joining strings can lose metadata needed for later verification and hash upgrades.

Salt is also **not a password**, so users should not be asked to remember or submit a separate salt on every login. Users only enter their password; the server uses the stored hash to locate the corresponding salt.

## 5. Practice: Letting Argon2id Generate Salt Automatically

Python 3.10+ example using the `argon2-cffi` library:

```bash
pip install argon2-cffi
```

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Illustrative parameters; benchmark and enforce concurrency limits in practice.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB, in KiB
    parallelism=1,
    salt_len=16,        # Library generates 16-byte salt from a secure source
    hash_len=32,
)


def create_password_hash(password: str) -> str:
    # Each hash() call lets the library generate a new salt.
    return hasher.hash(password)


def verify_password(password: str, encoded_hash: str) -> bool:
    # verify() extracts the salt and parameters from encoded_hash.
    try:
        return hasher.verify(encoded_hash, password)
    except (VerificationError, InvalidHashError):
        return False


password = "Cay xanh giua troi dem 2026!"
stored_hash_a = create_password_hash(password)
stored_hash_b = create_password_hash(password)

assert stored_hash_a != stored_hash_b  # Same password, different random salts.
assert verify_password(password, stored_hash_a)
assert verify_password(password, stored_hash_b)
assert not verify_password("nhap sai", stored_hash_a)
```

Three points to observe:

1. Both `stored_hash_a` and `stored_hash_b` verify the **same password** yet are not equal, because they carry different random salts.
2. When `verify_password()` is called, there is no line creating a salt manually; the library extracts the **stored** salt from `encoded_hash`.
3. The database only stores the hash string; the application does not log the raw password or separate salt. The example string is for testing only, not a production password.

### If You Need to Illustrate Salt Generation Separately

Python provides `secrets` for generating cryptographically secure random bytes:

```python
import secrets

salt = secrets.token_bytes(16)
assert len(salt) == 16
```

This snippet only shows **how a 128-bit salt is generated**, not a requirement to add to the Argon2id example above. Avoid passing salts manually when a high-level library already handles it properly. Never replace `secrets` with a standard random function intended for simulations or games.

## 6. How Does Salt Interact with Password Hashing Algorithms?

| Algorithm | How is salt used? | What to watch out for |
| --- | --- | --- |
| **Argon2id** | The library typically generates a random salt and stores it with the algorithm/cost in a PHC string. | This is the preferred choice for many new systems; tune memory, time, and parallelism based on actual load. |
| **scrypt** | The function takes a unique salt and parameters `N`, `r`, `p`; the library or application must preserve the salt/metadata properly. | It is a memory-hard algorithm; use a standard library to encode all parameters and output completely. |
| **bcrypt** | The salt is integrated into the bcrypt hash string alongside the cost. | No separate salt column needed; watch out for the 72-byte input limit in many implementations. |
| **PBKDF2-HMAC** | Salt is a standard input alongside the iteration count and PRF. | Must store the salt, algorithm, and iteration count for verification; generally not memory-hard like Argon2id/scrypt. |

**Salt and work factor solve two different problems:** salt limits the benefit of precomputation and reusing results across multiple hashes; work factor makes **each individual guess** consume more resources. With Argon2id/scrypt, memory cost also reduces the efficiency of massive parallel guessing on specialized hardware. It is not enough to simply "have a salt"; you must also choose an appropriate algorithm and parameters to resist guessing.

For example, if Argon2id is configured to use 64 MiB per hash operation, 30 concurrent verifications can require roughly 1.9 GiB of RAM dedicated solely to the hashing memory region, excluding other components. Therefore, increasing cost must be paired with login rate limiting, concurrency limits on hashing requests, and resource monitoring. This is an operational decision, unrelated to keeping the salt secret.

## 7. Distinguishing Salt from Pepper and Other Values

| Value | Secret? | Where is it stored? | Purpose |
| --- | --- | --- | --- |
| **Salt** | **Does not need to be secret.** | Usually stored with the password hash in the database. | Produces different hashes even when passwords match; mitigates precomputation and reuse of guess attempts. |
| **Pepper** | **Must be secret.** | Secret manager/HSM or a location separate from the database. | Adds a layer of protection if only the data table is leaked; requires a secret management/rotation plan. |
| **User password** | **Must be secret.** | Exists only transiently during input/processing; never stored in plaintext. | Factor proving the user possesses the secret. |
| **Encryption key** | **Must be secret.** | Appropriate key management system. | Encrypts/decrypts data; distinct from one-way password hashing. |
| **Nonce/IV in encryption** | Depends on mode; usually not secret but has specific usage rules. | According to the encryption format/protocol. | Guarantees security properties for the specific encryption operation; does not replace a password hash salt. |

**Do not use pepper as a fixed salt** across all accounts. If pepper is applied, you still need a unique salt and an algorithm with an appropriate cost. Because pepper is a shared secret, losing or having to rotate the pepper affects the entire verification pipeline; only deploy it when you have a practical management and recovery plan.

## 8. Common Mistakes About Salt

| Misconception or bad practice | Correct understanding |
| --- | --- |
| "Salt must be hidden like a password." | Salt can sit right next to the hash; security does not depend on concealing the salt. |
| "Same password must produce the same hash for comparison." | With unique salts, hashes usually differ; use `verify(password, stored_hash)`, do not generate a new hash and compare strings. |
| "Using email as salt is good enough." | Emails and identifiers are often predictable, mutable, and do not guarantee the required randomness/uniqueness. |
| "A shared secret salt across the whole system is the same as unique salts." | No; a fixed salt defeats the benefit of preventing work reuse across accounts. A shared secret is the concept of pepper, which requires different management. |
| "Once salted, SHA-256 is safe for passwords." | Salt does not make SHA-256 slow; use dedicated password hashing with a work factor. |
| "Generate a new salt on every verification." | `verify` must use the original salt from the stored hash, otherwise it will not match. |
| "To upgrade a hash, just re-hash the old hash string with a new salt." | You must verify the password the user just entered, then hash **that password** with the new algorithm/cost/salt. |
| "Salt stops all attacks on login." | Salt primarily reduces the advantage of offline guessing; you also need TLS, rate limiting, MFA, and session protection against other attack vectors. |

### Scenario 1: Two Accounts Choose the Same Password

Suppose users A and B both choose the same weak password. With Argon2id and unique salts, the two `password_hash` rows differ. This prevents an adversary from concluding directly from looking at the hashes that the two users share a password. **However**, if the adversary guesses the weak password correctly, they can still verify that candidate against both records using their respective salts. Salt cannot rescue an overly common password.

### Scenario 2: Legacy Database Has Unsalted Hashes

A legacy system stores `SHA-256(password)` and wants to migrate to Argon2id. Having only the old hash in the database means **the original password is unknown**; you cannot compute `Argon2id(password, new_salt, cost)` from the old hash. The migration path is to retain a verifier for legacy records during a transition period, verify the password just entered, then generate a new Argon2id hash with a new salt and perform a conditional update. Accounts that no longer log in may require a password reset workflow.

### Scenario 3: Salt Accidentally Exposed in a Backup

If a backup leaks hash strings containing salts, that is a serious incident because attackers can perform offline guessing. However, **having the salt read is not an independent design flaw**: salts are assumed to be public by design. Incident response efforts should focus on assessing the scope of hash exposure, algorithm/cost strength, weak passwords, and affected accounts; forcing password resets, revoking sessions, and adding protective layers may be needed depending on incident severity.

## 9. Design Self-Check Checklist

A salt implementation in authentication should be able to answer yes to the following questions:

1. Is the salt generated automatically by a trusted password hashing library or obtained from a CSPRNG?
2. Does every hash creation—including password changes and rehashes—receive a fresh unique salt?
3. Is the salt long enough per the algorithm/library recommendation (typically around 16 bytes or more)?
4. Does the hash stored in the database retain sufficient information about the algorithm, salt, and parameters for future verification and upgrades?
5. Does the login code call `verify()` with the **stored hash**, rather than generating a new salt or new hash and comparing strings?
6. Does the algorithm have a work factor strong enough to resist offline guessing and benchmarked under realistic load?
7. Are rate limiting, concurrent hashing limits, MFA where appropriate, and login session protection in place?
8. Is there a migration process for legacy hash records without recovering, logging, or storing plaintext passwords?

**Conclusion:** Salt is a random value, unique to each password hash, that does not need to be kept secret. It protects against precomputation and reusing guess attempts across multiple accounts. A secure design requires **salt + a dedicated password hashing algorithm + an appropriate work factor**, combined with password policies and login flow protections.

**References:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), and [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Check the official documentation of your library and current deployment requirements before choosing production parameters.
