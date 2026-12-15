# Exposed Database: Threat Model for Password Hashing

## 1. Scenario to Defend Against

Suppose a service is hit by a SQL injection attack, a database read account is compromised, a backup is accidentally uploaded to a public location, or an authorized insider exfiltrates the `users` table. The attacker obtains the account records, including the `password_hash` column. The core question is: **from a copy of the database, to what extent can the attacker recover users' real passwords?**

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal of password hashing is to reduce the damage when authentication data is exposed and to support password verification without the server having to store plaintext passwords. This lesson focuses on the trust boundary broken when **the database is exposed**, especially the risk of **offline password cracking**.

A hypothetical record:

```text
user_id       = 1042
email         = linh@example.test
password_hash = $argon2id$v=19$m=65536,t=3,p=1$[salt_base64]$[hash_base64]
```

This is an illustrative format, not a valid hash for testing. With Argon2id's PHC format, the algorithm, version, parameters, salt, and hash value are packaged together. **The salt and parameters do not need to be kept secret**; the design must remain secure even when an attacker can read them.

### Assets, Attacker Capabilities, and Boundaries

| Component | Assumption in the primary scenario | Consequence |
| --- | --- | --- |
| Database and backups | The attacker can read the users table, hashes, salts, parameters, and possibly emails | Has the data needed to test guessed passwords without calling the login API |
| Running application | Not yet assumed to have code execution compromise | Does not automatically have access to read environment variables, the secret manager, or process memory |
| Original passwords | Not stored in plaintext in the database | The attacker must guess and verify each candidate |
| Pepper, if used | Kept separately from the database and not exposed | Can raise the barrier against a database-only exposure scenario |
| Sessions, tokens, API keys | Not assumed by default to be within the scope of exposed data | Must be evaluated separately if the database also stores tokens, sessions, or other sensitive data |

**Important limitation:** the model here is primarily *database read access*. If the attacker also controls the application, can modify records, read the pepper, or observe passwords while users log in, the defensive measures must be re-evaluated. Password hashing does not address every consequence of a data breach.

## 2. Why Is Exposed Hash Data Still Dangerous?

A password hashing function takes a password, salt, and cost parameters, and produces a value that can later be used to check the password. There is no "decrypt hash" operation to retrieve the password. However, an attacker can **guess a password, re-run the algorithm, and compare the result**.

```mermaid
flowchart TD
    A["Attacker has a copy of the database"] --> B["Read algorithm, parameters, salt, and hash"]
    B --> C["Build candidate password list"]
    C --> D["Compute password hash for each candidate"]
    D --> E{"Does the result match?"}
    E -->|No| C
    E -->|Yes| F["Knows a password that can log in"]
    F --> G["Attempt login or reuse on other services"]
```

Common ways to generate candidates include lists of common passwords, password data from previous breaches, name/date variations, keyboard patterns, and rule-based combinations. Attackers typically prioritize **high-probability passwords**, so both guessing speed and password quality affect the outcome.

| Characteristic | Online guessing | Offline guessing after database exposure |
| --- | --- | --- |
| Where passwords are tested | Service's login API/form | Machine or infrastructure controlled by the attacker |
| Login rate limiting | Can block, slow down, or temporarily lock | **Does not apply directly** to guesses run against a copied hash |
| CAPTCHA, suspicious IP alerts | Can help | Cannot observe offline guesses |
| Factors determining cost per guess | Service latency and policy | Algorithm, parameters, hardware, and access to additional secrets |
| MFA | Can block account access when only the password is known | Does not make the stored hashed password harder to guess |

Guessing speed depends on the algorithm, parameters, memory, parallelism, and the attacker's hardware. An intuitive formula is:

```text
estimated time ≈ number of candidates to test / guesses per second
```

This is only a simple cost model; in reality, candidates are **not tested uniformly at random with equal probability**. Weak passwords can be guessed very early even when the total password space is large. You should not use a "how many years to crack" figure as a security guarantee.

### Downstream Impact When a Password Is Guessed

- **Account takeover on the exposed service:** especially if the account lacks MFA or has additional flaws in the login flow.
- **Credential stuffing on other services:** users who reuse the same password may be affected even if the original service locks their account.
- **Escalation risk:** administrator accounts, staff accounts, or linked access permissions can lead to greater impact.
- **Exposure of non-password data:** emails, personal information, and other fields in the database have already been stolen; password hashing does not "hide" that data.

## 3. Why Must Dedicated Password Hashing Be Used?

The following storage approaches have different properties:

| Storage method | Protection when the database is exposed |
| --- | --- |
| Plaintext password (`plaintext`) | Immediately exposes passwords; no guessing needed |
| Decryptable encryption, e.g., AES | If the decryption key is also exposed, passwords can be recovered in bulk; requires key management and does not fit a verification-only requirement |
| Fast hash functions such as SHA-256, SHA-512, MD5, even with salt | Does not directly reveal passwords, but hardware can test huge numbers of candidates; unsuitable as a standalone password storage mechanism |
| Adaptive password hashing such as Argon2id, scrypt, bcrypt, PBKDF2 | Every guess must pay an intentional cost; resistance depends on algorithm, configuration, and password quality |

Password hashing differs from regular encryption in **purpose**: the application only needs to check "is the password the user just entered correct?", without needing to recover the old password. When a password is forgotten, the system should implement an authenticated **password reset**, not a "view old password" feature.

### Independent Salt for Each Password

A salt is a random string generated by a **cryptographically secure pseudorandom number generator (CSPRNG)**, typically at least 16 bytes, and different for each hash creation. Reputable password hashing libraries usually generate and store the salt inside the hash string automatically.

A salt solves two problems:

1. Two accounts that choose the same password will have different hashes if their salts differ; an attacker cannot easily detect identical passwords just by comparing hashes.
2. An attacker cannot use a single precomputed hash table across all users; they must recompute for each salt.

**A salt is not a second password** and does not replace a high-cost algorithm. A system-wide fixed salt, a predictable salt, or a salt generated from a timestamp does not meet the requirements of randomness and independence.

### Compute and Memory Cost

Dedicated algorithms have tunable parameters so each guess is sufficiently expensive. Argon2id and scrypt also require a significant amount of memory, reducing the advantage of specialized parallel guessing hardware. As servers become more powerful, the cost can be raised for new hashes and old hashes upgraded gradually.

Cost always involves trade-offs: legitimate users also have to wait for verification, and the server must allocate CPU/RAM for login requests. If configured beyond load capacity, an attacker can send many login requests and exhaust resources. Therefore, you must benchmark on **actual deployment hardware**, limit concurrency, and monitor latency and memory.

### Pepper: An Additional Secret Layer Outside the Database

A pepper is a shared or versioned secret kept **outside the database** (e.g., in a secret manager/HSM). When implemented properly, stealing only a database copy is not enough to verify guessed passwords offline without the pepper. A pepper is a **hardening layer**, not a substitute for per-password salts or properly configured Argon2id/scrypt.

You must design how the pepper is incorporated into the computation using a vetted cryptographic mechanism, manage access to the secret, and plan key rotation and recovery if the secret is exposed. If the pepper is lost with no way to verify old passwords, password resets may be required; if the pepper is read alongside the application, its benefit in a broader compromise scenario is greatly reduced.

## 4. Choosing an Algorithm Assuming the Database Can Be Read

| Algorithm | Notable characteristics | When to consider |
| --- | --- | --- |
| **Argon2id** | Has memory (`m`), iteration (`t`), and parallelism (`p`) parameters; combines protections against multiple attack types | **Preferred choice** for new systems when libraries and infrastructure allow |
| **scrypt** | Memory-hard, configured with `N`, `r`, `p` | Good alternative when Argon2id is unavailable |
| **bcrypt** | Widely used, has a `cost` parameter; input limit is typically **72 bytes** and string handling varies across libraries | Legacy systems already using it properly; check byte limits, Unicode handling, and upgrade path |
| **PBKDF2-HMAC** | Increases cost via iteration count, not memory-hard like Argon2id/scrypt | When environment compatibility or specific cryptographic standards/approvals are required, such as FIPS configurations |

There is no single optimal configuration for every service. You should consult actively maintained security guidance, set an appropriate **baseline floor**, and then benchmark on real servers, including peak load and repeated-invocation scenarios. Reasonable input length limits should also be enforced to prevent resource abuse, without silently truncating user passwords.

Example Argon2id configuration to **illustrate how parameters are specified** (not a mandatory default for every system):

```text
variant = Argon2id
memory  = 65536 KiB (64 MiB)
time    = 3 passes
lanes   = 1
salt    = 16 random bytes, unique per hash
output  = 32 bytes
```

When evaluating, measure at least high-percentile verification latency, RAM usage under concurrent requests, and the number of verifications per second the system can sustain. When raising the configuration, update hashes upon successful login rather than trying to "convert" old hash strings without the original password.

## 5. Example of a Safe Verification and Hash Upgrade Flow

Python example using the `argon2-cffi` library. The library automatically generates a random salt and stores the parameters in the hash string. The configuration values in the example must be validated against benchmarks and actual security policy.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

ph = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def create_password_hash(password: str) -> str:
    # Used during registration or password reset.
    return ph.hash(password)


def verify_and_maybe_upgrade(
    stored_hash: str, candidate_password: str
) -> tuple[bool, str | None]:
    try:
        ph.verify(stored_hash, candidate_password)
    except (VerificationError, InvalidHashError):
        # Application returns a generic login failure message.
        return False, None

    # Only after the password is verified can a new hash be created
    # using the current configuration and a new salt.
    upgraded_hash = (
        ph.hash(candidate_password)
        if ph.check_needs_rehash(stored_hash)
        else None
    )
    return True, upgraded_hash
```

Application flow:

1. On **registration/password reset**, validate input policy, call `create_password_hash`, and store only the hash string (never store the raw password, including in logs).
2. On **login**, query the account's hash and call `verify_and_maybe_upgrade`; the library verifies using the algorithm, salt, and parameters **recorded in the old hash itself**.
3. If valid and `upgraded_hash` is returned, update the record safely—ideally conditionally replacing it only if the old hash still matches the one just verified to avoid overwriting concurrent updates.
4. If invalid, return a generic login error; apply rate limiting, monitoring, MFA, and anti-account-enumeration controls at the service layer.

The example assumes the data store only holds the `password_hash` field. In a real application, you also need to control when sessions are issued, restrict data access, handle errors, and keep passwords out of telemetry. **Do not implement Argon2id yourself**, do not "encrypt one more time" with an ad-hoc formula, and do not compare hashes with custom logic when the library already provides a verification function.

For legacy accounts using bcrypt or PBKDF2, the system must explicitly identify the algorithm from the hash metadata/format, verify with a compatible handler, and then create a new Argon2id hash after the user logs in successfully. A SHA-256 or bcrypt hash cannot be upgraded to Argon2id without knowing the original password while preserving verification.

## 6. Defenses Across Attack Stages

| Stage | Measures | Limitations to understand |
| --- | --- | --- |
| Before data is taken | Minimize database read privileges, separate service accounts, patch injection flaws, manage secrets, encrypt and control backup access, monitor data exports | Must reduce the probability of exposure from the outset |
| Attacker already has hash and salt | Properly configured Argon2id/scrypt, per-hash random salt, hard-to-guess passwords, separate pepper if viable | Makes each guess more expensive; does not guarantee no password can be found |
| Attacker tries guessed passwords | MFA/phishing-resistant auth, login attempt limits, anomalous login detection, session management, user alerts | Cannot remove the original password from prior breaches or other services |
| After confirming an incident | Contain, remediate the vulnerability, assess what data was read, invalidate tokens if relevant, notify and reset passwords based on risk | Changing the algorithm for future hashes does not immediately invalidate already-guessed passwords |

**Encryption at rest** is useful when a disk or backup file is taken without the key. However, if an attacker exports data through a database account granted read permission, the data may already be decrypted upon query. This measure complements password hashing; it does not replace it.

**MFA** protects the subsequent login step, while password hashing protects how hard it is to recover the password from stolen data. Both measures must go together, especially because users may reuse passwords elsewhere.

## 7. Incident Response Drill When Database Exposure Is Detected

Suppose the operations team confirms a copy of the users table has been exfiltrated. The response must address both **the source of the leak** and **the risk of passwords being guessed**:

1. **Block and preserve evidence:** lock/restrict the exploited access path, isolate abused accounts, and retain logs, timestamps, and configuration snapshots needed for investigation.
2. **Determine scope:** which fields were taken, what algorithm the hashes use, whether per-record salts exist, what cost parameters are set, and whether plaintext passwords, tokens, sessions, or peppers were exposed; also check backups and secondary environments.
3. **Assess risk by group:** prioritize fast/legacy hashes, weak passwords identified through legitimate system checks, privileged accounts, and users without MFA. You should not and do not need to export or test users' real passwords to "evaluate" them.
4. **Reduce access risk:** increase monitoring for anomalous logins, restrict suspicious logins, require additional verification where appropriate, and revoke sessions/tokens if evidence indicates they were also exposed.
5. **Notify and recover accounts:** execute controlled password resets when risk warrants it, warn about password reuse and phishing; follow incident notification procedures and applicable legal requirements.
6. **Long-term remediation:** migrate weak hashes to a suitable algorithm, implement upgrade-on-login or password-reset flows; benchmark, tune cost, and review access permissions and backups.

Never conclude "the database was exposed, but it only had hashes so it's fine." Nor should you conclude "every password has been cracked." Damage must be assessed from **the algorithm, parameters, salt, password quality, additional secrets, and other accessed data**.

## 8. Comparative Scenario for Self-Assessment

A system with 50,000 accounts discovers its `users` table was copied. Group A stores `SHA256(password)`; Group B stores `bcrypt` with per-record salt and an old configuration; Group C stores Argon2id with per-record salt and a benchmarked configuration. In all three groups, some users chose common passwords.

| Question | Group A | Group B | Group C |
| --- | --- | --- | --- |
| Can passwords be tested offline with only the dump? | Yes | Yes | Yes |
| Cost per guess | Low, hash is too fast | Higher than SHA-256 depending on cost | Intentional CPU and RAM cost, depending on parameters |
| What does a per-record salt help with? | If absent, no help; identical hashes may reveal identical passwords | Prevents duplicate hashes and precomputed tables | Same, and must be paired with adequate cost |
| Priority technical action | Stop creating SHA-256 hashes, plan migration and appropriate resets | Check cost, 72-byte limit, consider upgrading | Benchmark and update parameters, assess load and password policy |

Observation: Group C has stronger defenses **if configured strongly enough and implemented properly**, but accounts with passwords like `123456` are still among the first candidates tested. A good algorithm cannot fix an easily guessable password or password reuse across multiple sites.

### Check Questions

1. If the salt is stored alongside the hash, why is the salt still useful when the database is stolen?
2. Why does a rate limit of 5 login attempts per minute not slow down a program testing passwords directly against a database copy?
3. When changing Argon2id configuration, can all old hashes be converted to new hashes without the real passwords? Why or why not?
4. If hashes are protected by Argon2id, but login tokens were also in the stolen data, what is the additional risk?
5. How does a pepper help in a database-only exposure scenario, and when is that benefit lost?

**Key takeaway:** password hashing design must be evaluated assuming the attacker *can read every hash, salt, and parameter*. Per-record salts prevent reuse of precomputed results; appropriately costly password hashing makes guessing expensive; hard-to-guess passwords, MFA, access controls, and incident response reduce residual damage.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — principles for choosing algorithms, salt, pepper, and tuning cost.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — description of Argon2 and design parameters.
