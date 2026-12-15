# Password Hashing in Authentication

> **Chapter:** The Big Picture
>
> **Module scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — master how to store and verify passwords safely against offline guessing threats; distinguish password hashing from ordinary encryption; compare Argon2id, bcrypt, scrypt, and PBKDF2; practice using salts, tuning computational cost, upgrading hashes, and protecting login flows.

## 1. Where Does Password Hashing Fit in Authentication?

In a password-based system, **authentication** is the process of checking whether the party logging in can prove control over an account. Password hashing solves a very specific part of that process: **storing data to verify passwords later without needing to store the original password**.

When creating an account or changing a password, the server runs a dedicated *password hashing* function on the password and stores the result. At login, the server uses the same library's **verify** function to check the newly entered password against the stored value. Only if verification succeeds does the system proceed to steps such as MFA checks, establishing a login session, and enforcing access policies.

For example, Alice chooses the password `VungSang#2048`. The database should not hold that string, but instead a record formatted like this (only a structural illustration, not a real verifiable hash):

```text
$argon2id$v=19$m=65536,t=3,p=1$<encoded-salt>$<encoded-hash-result>
```

This record typically holds the **algorithm name, version, cost parameters, salt, and hash output**. The salt and parameters do not need to be kept secret. What makes password hashing effective is that an attacker must test password guesses through a resource-intensive computation.

### Overall flow

```mermaid
flowchart TD
    A["Register or change password"] --> B["Library generates random salt and hashes password"]
    B --> C["Store hash with algorithm and parameters in DB"]
    D["Login over HTTPS"] --> E["Check rate limits and look up account"]
    E --> F["Read stored hash or simulated hash for nonexistent account"]
    F --> G{"Verify valid password and existing account?"}
    G -- "No" --> H["Generic authentication failure message"]
    G -- "Yes" --> I{"Are hash parameters outdated?"}
    I -- "Yes" --> J["Generate new hash and update safely"]
    I -- "No" --> K["Check MFA/policies then issue session"]
    J --> K
```

| Stage | Data handled by server | Action required |
| --- | --- | --- |
| Registration/password change | Password just received over TLS | Generate a unique salt and hash with a dedicated algorithm; store only the hash. |
| Login | Newly entered password and stored hash string | Call `verify(password, stored_hash)`; the library reads salt and parameters from the hash to check. |
| Verification succeeds | Verification outcome and current hash config | Optionally upgrade the hash; then check other protection layers and issue a session. |
| Verification fails | Mismatch or invalid account | Return a generic message, apply rate limiting, and do not disclose whether the account exists. |

**Key takeaway:** There is no need—and no reason—to "decrypt the hash" at login. The system must verify the candidate password using the API matching the algorithm used.

## 2. What Threats Does Password Hashing Protect Against?

Suppose an attacker steals the `users` table containing emails and password hashes. This scenario allows them to conduct **offline password guessing**: testing millions or billions of candidate passwords on their own infrastructure without sending requests to the login API. Website rate limiting cannot block those offline trials.

A general-purpose hash like `SHA-256(password)` is engineered to compute **very fast**. Fast execution is an asset when checking file integrity, yet a severe liability for storing passwords: an attacker can try huge candidate volumes in a short time, especially with GPUs or specialized hardware.

Dedicated password hashing combines the following mechanisms:

1. **Random, per-record salt:** ensures two accounts with the same password still have distinct hash strings; limits precomputed hash tables and work reuse across accounts.
2. **Configurable cost (work factor):** makes each password attempt consume CPU and/or memory; algorithms such as Argon2id and scrypt intentionally require substantial RAM to curtail the advantage of parallel hardware.
3. **Format preserving parameters:** allows the verifier to keep checking legacy hashes after configuration changes, and upgrade them when a valid password is presented.

Salt is **not a secret key** and does not replace a strong password. If an account uses an overly common password, an attacker can still guess it. Hashing increases the cost per guess rather than turning a weak password into a strong one.

### Comparison with other techniques

| Technique | Primary purpose | Suitable for storing login passwords? |
| --- | --- | --- |
| **Password hashing** (Argon2id, scrypt, bcrypt, PBKDF2) | Produce a salted, high-cost one-way value to verify passwords. | **Yes.** This is the right choice. |
| **General hashing** (SHA-256, SHA-512, MD5) | Fast data hashing, integrity checks, or building blocks in other protocols. | **No**, even with ad-hoc repeated hashing. |
| **Symmetric encryption** (e.g., AES) | Encrypt and decrypt data when a key is present. | **Should not be used** in place of password hashing: if the key leaks, passwords can be decrypted en masse. |
| **HMAC** | Authenticate integrity/messages using a secret key. | **Do not use standalone** as a password storage mechanism; may serve as a building block inside PBKDF2 or a controlled pepper design. |

## 3. Four Algorithms to Distinguish

| Algorithm | Characteristics | When to choose | Notes |
| --- | --- | --- | --- |
| **Argon2id** | Memory-hard, combining properties of Argon2i and Argon2d to balance cracking resistance and resistance to certain side-channel attacks. | **Preferred for new systems** when environment and libraries support it. | Configure memory `m`, iterations `t`, parallelism `p`; budget RAM for concurrent verifications. |
| **scrypt** | Memory-hard, uses CPU and RAM via parameters `N`, `r`, `p`. | Good alternative when Argon2id is not yet available. | Choose parameters per library, accounting for memory and concurrent load. |
| **bcrypt** | Long-standing algorithm, widely supported; adjusts cost via a cost factor. | Maintaining existing systems or when newer options do not yet fit. | Many implementations impose a **72-byte** input limit; Unicode characters can take multiple bytes. Understand library rejection/truncation behavior; avoid custom preprocessing. |
| **PBKDF2-HMAC** | Iterates a PRF (usually HMAC-SHA-256) many times; primarily CPU-bound, not memory-hard like Argon2id/scrypt. | When platform compatibility or FIPS compliance with validated implementations is required. | Use a sufficiently high iteration count per current guidance; review periodically. |

No single parameter set is optimal for every system. For example, an Argon2id deployment might start evaluating from `m=19456 KiB` (19 MiB), `t=2`, `p=1` as referenced in the OWASP Password Storage Cheat Sheet; systems with suitable capacity can choose higher levels after benchmarking. Code examples later in this lesson use `m=65536 KiB` (64 MiB), `t=3`, `p=1` to make parameters clear—**not as a mandatory configuration**.

When evaluating algorithms, favor well-maintained cryptographic libraries and official `hash`/`verify` APIs. Never assemble a custom hash function, salt, and loop into a homemade "password algorithm."

## 4. Salt, Pepper, and Storage

### Salt

A **salt** is a random byte sequence generated via a secure random number generator, unique per hash creation. For the same password, two `hash()` calls must return two distinct hash strings. Modern password hashing libraries typically **generate and embed the salt in the output string automatically**; the application does not need to generate it manually or store it in a separate column.

```text
Account A: password = p; salt = salt_A  => hash_A
Account B: password = p; salt = salt_B  => hash_B
                                  hash_A != hash_B
```

Never use a fixed salt for all users, derive a salt from email or user ID, or generate a new salt on every `verify`, as doing so changes the comparison target. During verification, the library reads the **original salt embedded in the stored hash string**.

### Pepper (optional)

A **pepper** is a shared secret managed **outside the database** (for instance, via a secrets manager/HSM). When designed properly, a pepper can add a layer of defense if only the database table is breached. However, pepper complicates secret distribution, key rotation, and account recovery; it cannot replace salt or a high-cost hashing algorithm. Only deploy it after clearly designing rotation, access control, backup, and secret-compromise procedures.

### What should be stored in the database?

Typically a single string column `password_hash` of sufficient length can store the full PHC format, for example:

```text
users(id, email, password_hash, password_changed_at, ...)
```

Values requiring protection are the **original password and any additional secrets**. Hashes are also sensitive data: restrict access to the authentication service only, limit table read permissions, encrypt backups appropriately, and keep hashes out of logs/APIs. Never send hashes to the browser for client-side verification.

## 5. Python Practice with Argon2id

Example using Python 3.10+ and the `argon2-cffi` library:

```bash
pip install argon2-cffi
```

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# memory_cost is in KiB: 65536 KiB = 64 MiB per hash operation.
# Must benchmark and tune according to real service resources.
password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def hash_for_storage(password: str) -> str:
    """Call on account creation or password change; the library generates the salt."""
    return password_hasher.hash(password)


def verify_and_maybe_rehash(password: str, stored_hash: str) -> tuple[bool, str | None]:
    """Return (verification_succeeded, new_hash_if_upgrade_needed)."""
    try:
        password_hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    if password_hasher.check_needs_rehash(stored_hash):
        return True, password_hasher.hash(password)

    return True, None
```

The application stores only the string from `hash_for_storage`; **it never stores `password`**. `verify` uses the algorithm, salt, and parameters encoded inside `stored_hash`. `check_needs_rehash` checks whether the hash differs from the current configuration; if needed, the just-verified password is used to compute a new hash with a new salt.

Database integration can be expressed in pseudocode as follows:

```text
REGISTER:
    enforce password policy and input size limits
    encoded_hash = hash_for_storage(password)
    INSERT user(password_hash = encoded_hash)

LOGIN:
    apply rate limiting and concurrency bounds before costly hashing
    user = look up account by normalized identifier
    encoded_hash = user.password_hash if user exists,
                   otherwise use a pre-prepared valid dummy hash
    ok, upgraded_hash = verify_and_maybe_rehash(password, encoded_hash)
    if user does not exist or ok == false:
        record failure, return generic error "Invalid credentials"
    if upgraded_hash is not null:
        UPDATE users SET password_hash = upgraded_hash
        WHERE id = user.id AND password_hash = encoded_hash
    complete additional authentication steps (MFA, account status check)
    create/rotate secure session ID, return session cookie
```

The `AND password_hash = encoded_hash` predicate ensures safe hash writes when multiple logins or password changes happen concurrently: the update succeeds only if the hash in the DB is still the one just verified. If the update affects zero rows, the application should not overwrite the newer value. A dummy hash helps narrow processing differences between existing and nonexistent accounts; rate limiting and avoiding account-identifying leaks in timing or response bodies remain necessary.

### Quick verification of correct behavior

```python
first = hash_for_storage("MotMatKhauDuDai#2026")
second = hash_for_storage("MotMatKhauDuDai#2026")

assert first != second  # Different salts.
assert verify_and_maybe_rehash("MotMatKhauDuDai#2026", first)[0]
assert not verify_and_maybe_rehash("SaiMatKhau", first)[0]
```

In a real application, passwords must never be printed to the console, telemetry, logs, or exceptions. The verification snippet uses self-authored test strings only, never real user passwords.

## 6. Choosing Work Factors That Are Both Secure and Operable

Increasing hashing cost affects **both attackers and legitimate servers**. Argon2id uses three key parameters:

| Parameter | Meaning | Operational impact |
| --- | --- | --- |
| `memory_cost` (`m`) | Memory used per hash operation, measured in KiB in the `argon2-cffi` example. | Raises attacker hardware cost while consuming service RAM. |
| `time_cost` (`t`) | Number of passes over the memory region. | Increases CPU/processing time per hash operation. |
| `parallelism` (`p`) | Number of parallel processing lanes. | Affects CPU utilization and runtime; must be balanced against total concurrent load. |

To configure on a solid footing:

1. **Set a safe baseline** following trusted guidance and maintained libraries; never default to overly low settings just because tests run faster.
2. **Benchmark on production-like infrastructure**: measure verification latency at normal and peak load, CPU, RAM, concurrent hash operations, and maximum acceptable throughput.
3. **Bound resources before calling verify**: rate limit by IP/account/risk signals, use a queue or semaphore for hashing operations, and bound request size and password input length to prevent resource exhaustion.
4. **Document policy and review cadence**: increase costs as hardware and attack capabilities advance; monitor latency and resource errors after upgrades.

For example: at 64 MiB per Argon2id operation, **40 concurrent runs can require roughly 2.5 GiB of RAM just for hashing memory**, excluding application, database, or overhead memory. Raising protection without bounding concurrency can turn the login endpoint into a denial-of-service target.

Never fix load issues by reverting to `SHA-256(password)`; instead adjust concurrency, request caps, and algorithm settings based on measured data.

## 7. Upgrading Hashes as the System Evolves

After several years, stored hashes may use a lower cost factor than current policy or an algorithm slated for retirement. Because original passwords are not saved, the service **cannot recompute new hashes for every account** from old hashes alone. The standard pattern is **rehash on successful login**:

1. Read the stored hash, identifying its algorithm and parameters from its format.
2. Verify the entered password **using the record's old algorithm/cost**. If verification fails, there is no basis to upgrade.
3. If it succeeds and the hash is outdated, compute a new hash from the **just-entered password**, using the new algorithm/policy and a new salt.
4. Save the new hash via a conditional update to prevent overwriting a concurrent password change; then continue the rest of the login flow.

When migrating from bcrypt or PBKDF2 to Argon2id, the verifier must be able to read legacy formats during the transition period. Accounts that rarely log in may have to upgrade at their next login or through a password reset flow. **Never directly hash an old hash string and treat it as a hash of the original password**: that hashes different data and fails to verify the user's password properly.

If the database has already been breached, rehashing alone is not enough to address passwords that may have been cracked. Incident response may require revoking sessions, forcing password resets, auditing affected accounts, and strengthening other defenses depending on exposure scope.

## 8. Protecting the Entire Login Flow

Password hashing protects password data **at rest** and limits damage when hashes are stolen. The system must still defend against **online** attacks and post-authentication session threats:

- **Protect data in transit:** accept passwords only over HTTPS/TLS; never put passwords in URLs, logs, analytics events, or error messages.
- **Stop online guessing:** rate limit across multiple signals, detect credential stuffing, enforce risk-based backoff/challenges, and avoid indefinite account lockouts that attackers can abuse for denial of service.
- **Minimize account enumeration:** return unified failure messages; avoid leaking whether an account exists via response body, status code, or obvious timing differences. Dummy hashes can help, but do not replace rate limiting.
- **Preserve user-entered passwords verbatim:** do not silently `trim`, truncate at 72 bytes, lowercase, or apply inconsistent Unicode normalization between registration and login. Set generous byte-based input limits and state rejection policies clearly; if normalization is required, both flows must apply the same documented rule.
- **Secure sessions:** generate unpredictable session IDs, rotate upon login, configure `Secure`, `HttpOnly`, and `SameSite` cookies appropriately, protect against CSRF, and enforce session expiration/revocation.
- **Add authentication layers:** MFA/passkeys where appropriate; password hashing does not stop reuse of passwords leaked from other services.
- **Control sensitive data zones:** keep hashes strictly server-side; enforce least privilege, monitor DB access, and protect separate secrets/peppers if used.

## 9. Applied Scenario and Common Mistakes

**Scenario:** An application currently stores `SHA-256(password + salt)` for 200,000 accounts. The team wants to migrate to Argon2id while letting users continue logging in smoothly. The sensible path is keeping the old verifier **strictly for legacy records**, detecting hash format per account, verifying old passwords at user login, then generating an **Argon2id hash directly from the newly entered password** with a conditional update. Accounts that do not return need a password reset flow. From the cutover point onward, new accounts never use plain SHA-256.

Every statement below is **false**:

| False claim | Reality to apply |
| --- | --- |
| "With a salt, SHA-256 is secure enough for passwords." | Salt prevents many precomputation/reuse attacks, yet SHA-256 remains far too fast to resist offline guessing. |
| "Generating a new salt on every login is more secure." | Verification must use the salt bound to the stored hash; generate a new salt only when creating a new hash. |
| "Hashing is encryption so you can decrypt to check." | A password hash is one-way; you must call `verify`. |
| "Just cranking cost to the maximum is best." | Excessively high cost can exhaust service RAM/CPU under concurrent requests; tune parameters via benchmarks and load limits. |
| "Rate limiting stops all brute force." | Rate limiting only throttles attempts hitting endpoints; it cannot stop an attacker cracking a stolen database copy offline. |
| "Migrate algorithms by hashing the old hash." | You must verify the raw password just supplied by the user, then rehash from that password. |

### Self-review criteria for an implementation

A password hashing design in authentication is on the right track when: the database stores only standard-formatted hashes; every hash generation uses a unique salt; algorithm and cost are chosen from the threat model and measured load; login code invokes the library's `verify`; error messages do not reveal accounts; rate and resource limits are enforced; hash upgrades occur on successful login; and sessions/MFA run after password verification.

**Further reading:** [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) and [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html) to cross-check current recommendations and requirements when moving systems into production.
