# Offline Guessing: Guessing Passwords Offline

## 1. Context and Learning Objectives

In the **threat model** of a login system, *offline guessing* is the scenario in which an attacker obtains the data used to verify passwords and then tests candidate passwords on hardware under their own control. Each attempt does not need to send a request to the login server. Therefore, login attempt limits, CAPTCHAs, or account lockouts **do not directly limit** offline guessing speed.

This lesson belongs to the **password hashing** topic: storing and verifying passwords securely against offline guessing, distinguishing password hashing from decryptable encryption, and selecting and tuning Argon2id, scrypt, bcrypt, or PBKDF2.

After this lesson, you will be able to:

- Describe the assets, trust boundaries, adversary capabilities, and sequence of events leading to offline password guessing.
- Explain why salts, slow hashing algorithms, and memory cost raise the price of guessing, yet cannot turn a weak password into a strong one.
- Distinguish the roles of password hashing, encryption, pepper, MFA, and online guessing countermeasures.
- Design storage, verification, hash upgrades, and incident response when a credentials database is exposed.

## 2. Scenario: Exposed Authentication Database

Suppose a learning service stores each account with `user_id`, `email`, and `password_hash`. Due to an exposed backup, SQL injection, a compromised database administrator account, or insider privilege abuse, an attacker downloads the users table. Even though the application **does not store plaintext passwords**, the adversary can still guess passwords by repeating the verification computation against the stolen data.

The **assets to protect** are user passwords, account access, and accounts on other services if users reuse passwords. **The trust boundary is crossed** when authentication records move from service-controlled storage to the adversary's hardware.

| Component | Assumption in the model |
|---|---|
| Starting point | Attacker has a copy of the users table or a backup containing password hashes. |
| Potentially exposed data | Account names, algorithm, salt, cost parameters, and hash values. This information is **not treated as secret**. |
| Adversary capabilities | Generating candidate password lists, using CPUs/GPUs, distributing guesses, and running without connecting to the victim server. |
| Out-of-scope conditions | Does not assume the adversary compromised the application server, obtained a separately stored pepper key, or bypassed MFA. If these change, re-evaluation is required. |
| Objective | Find a candidate password whose verification output matches a stolen hash. |
| Consequence | Unauthorized login where stronger protections are absent, account takeover, and testing exposed passwords on other services. |

**Typical progression (without a secret pepper):**

```mermaid
flowchart TD
    A["Exposed copy of authentication data"] --> B["Read hash, salt, and KDF parameters"]
    B --> C["Select candidate password"]
    C --> D["Compute candidate KDF with salt and parameters"]
    D --> E{"Result matches?"}
    E -- "No" --> C
    E -- "Yes" --> F["Candidate password found"]
    F --> G["Can attempt login or reuse elsewhere"]
```

There is no need to "decrypt" the hash. The attacker only needs to recompute the same function with the same salt and parameters, then compare the output. Because users tend to choose passwords by habit, testing common candidates first makes difficulty depend heavily on the **actual password distribution**, not just the length or size of the hash string.

### Distinguishing from Online Guessing

| Criterion | Online guessing | Offline guessing |
|---|---|---|
| Where verification occurs | Service's login endpoint | Attacker's machine |
| Prerequisite | Ability to send authentication requests | Exposed password verification data |
| Rate-limiting factor | Rate limits, network latency, account lockout, monitoring | Compute and memory cost per guess, adversary's hardware and budget |
| Observable indicators | Usually produces failed login logs | Usually leaves no logs from local guesses |
| Primary controls | Rate limiting, anti-automation, MFA, alerts | Dedicated KDF with appropriate cost, per-record salt, hard-to-guess passwords, protection of authentication data |

MFA helps prevent account takeover after a password is guessed, but does not prevent an adversary from finding the password from an exposed hash. Similarly, rate limiting remains essential for the **login flow**, yet does not replace secure password hashing.

## 3. Why Is Regular Hashing Not Enough?

Symmetric encryption stores a value recoverable with a key; thus storing user passwords as ciphertext introduces the risk of decryption key exposure. **Password hashing** uses a password-based key derivation function (KDF) to produce a one-way verification value. During login, the system recomputes or invokes the check function with the entered password; the application never needs to recover the original password.

A general-purpose cryptographic hash like SHA-256 is very fast, which suits its goals for file processing and integrity checks. But that same speed lets an adversary test vast numbers of passwords once they obtain the hash. Simply writing `SHA256(password)` or `SHA256(salt || password)` is **not** an adequate password storage scheme. Use a dedicated password hashing library instead of rolling your own multi-round hashing or combining encryption primitives ad hoc.

### Salt: Public, but Must Differ per Hash

A salt is a random string generated uniquely for each password hash, typically using at least 16 bytes from a cryptographic random source. The salt is stored alongside the hash:

```text
stored_hash = PasswordKDF(password, random_salt, cost_parameters)
record      = (algorithm_name, cost_parameters, salt, stored_hash)
```

Salts ensure that two accounts with the same password still produce different stored outputs, prevent direct reuse of a single precomputed hash table across all salts, and make sharing computation across multiple accounts much less effective. **Salts do not need to be hidden**, nor do they stop an adversary from testing candidates against a specific account. Fixed system-wide salts or salts derived from predictable data are unsuitable designs.

A **pepper** is an additional secret kept *outside* the hash database, such as in a key management system or HSM. If a design uses a pepper and the database is exposed while the pepper is not, the adversary faces an additional barrier when checking passwords offline. A pepper does not replace a salt or a KDF; losing or rotating a pepper requires a pre-designed process that sometimes forces users to reset passwords. Do not mix a pepper into the algorithm via arbitrary string concatenation.

### Time and Cost per Guess

Let `N` be the number of candidates an adversary plans to test and `R` be the number of guesses per second on their actual hardware. Scanning the entire candidate set takes roughly `N / R`; the time to find a specific password also depends on where that password falls in the testing order.

As an **illustrative example only**, with one million candidates:

- At 1,000,000 candidates/second, scanning all candidates takes about 1 second.
- At 100 candidates/second, scanning all candidates takes 10,000 seconds (about 2 hours and 47 minutes).

These are not measured speeds for SHA-256, Argon2id, or any specific GPU. Actual speeds vary by algorithm, parameters, memory, hardware, parallelizability, and even the number of target accounts. **Common passwords can still be found very early**, even when each guess is relatively expensive. Increasing password strength and raising per-guess cost are two complementary defensive layers.

## 4. Choosing a Password Derivation Function

| Algorithm | Defensive characteristics | When to consider / points to note |
|---|---|---|
| **Argon2id** | Combines CPU and memory cost; has `m` (memory), `t` (iterations), and `p` (parallelism) parameters. | Preferred choice for new systems when libraries and environments support it. Must benchmark with realistic login load. |
| **scrypt** | Uses significant memory and is hard to accelerate massively with compute-only hardware. | Good option when Argon2id is unavailable; tune `N`, `r`, `p` using a reputable library. |
| **bcrypt** | Has a work factor controlling CPU cost, widely used and suitable for maintaining legacy systems. | Lower memory requirement than Argon2id/scrypt; many implementations only process the first 72 bytes of input. Understand byte limits, UTF-8 encoding, and library version. |
| **PBKDF2-HMAC** | Increases cost via iteration count, with many standardized implementations. | Useful when specific compatibility or compliance requirements exist, though less resistant to specialized hardware acceleration than memory-hard KDFs. |

Dedicated KDFs are not "unbreakable." Their purpose is to make **each guess significantly more expensive**. With Argon2id and scrypt, memory also becomes a resource that must be paid for when an adversary runs massive parallel guesses. With bcrypt or PBKDF2, carefully weigh legacy systems, compatibility requirements, and compute cost.

Illustrative example packaging verification info into a PHC-formatted string:

```text
$argon2id$v=19$m=65536,t=3,p=1$<encoded_salt>$<encoded_hash>
```

In the example, `m=65536` corresponds to 64 MiB in KiB units, `t=3` is the pass count, and `p=1` is the parallelism parameter. The salt and hash fields above are **placeholders only**, not a usable login hash. Storing the full algorithm name, version, and parameters allows verifying legacy hashes while upgrading gradually later.

### Tuning Cost in a Real Environment

Do not copy a single set of parameters and treat it as a permanent answer. Choose starting values from actively maintained security guidance (such as the OWASP Password Storage Cheat Sheet), benchmark on actual infrastructure, and revisit them when hardware or threat models change.

1. Set a password verification latency target compatible with the login experience, accounting for weaker clients and high load.
2. Measure time and memory per hash/verify on target deployment servers; measure high-percentile latency when many users log in concurrently.
3. Calculate the memory budget for active operations: if each computation needs 64 MiB, then 100 concurrent computations may require about 6.25 GiB just for that memory footprint.
4. Pick a cost that is expensive enough for attackers yet sustainable for legitimate traffic; cap resources and concurrent KDF jobs to avoid CPU/RAM exhaustion.
5. Record the algorithm and parameters in the hash, monitor capacity, and plan upgrades as hardware limits evolve.

Pushing cost extremely high can cause self-inflicted denial of service when an attacker sends many login requests. Thus you need **both** a properly tuned KDF **and** protections on the login endpoint.

## 5. Practice: Storing, Verifying, and Upgrading Argon2id

The following Python example uses `argon2-cffi` with Argon2id. The parameters are **illustrative configuration only**; before production use, select and benchmark them against system requirements. The library generates a random salt automatically on every `hash` call.

```python
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,  # KiB: 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

def create_password_hash(password: str) -> str:
    return hasher.hash(password)

def verify_and_upgrade(
    password: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(password)
    return True, None
```

In the login flow, the application retrieves the account's `stored_hash`, checks it with `verify_and_upgrade`, and creates a login session only if verification succeeds and all other authentication controls (if any) pass. If a `new_hash` is returned, update the record conditionally on the old hash to avoid overwriting a concurrent password change. Never log passwords, intermediate values, or hashes. Error paths must return a generic login response to avoid inadvertently revealing whether an account exists.

This example handles **upgrading Argon2id parameters** for hashes already using a compatible format. If the system has legacy bcrypt/PBKDF2 or custom hashes, classify the algorithm from the record format, verify using **the exact legacy mechanism**, and then generate a new Argon2id hash **after the user logs in successfully**. An old hash cannot be converted directly into an Argon2id hash of the original password without knowing the password. For accounts that have not logged in for a long time, a secure password reset workflow may be needed.

For users, password policy should encourage long, unique passwords or hard-to-guess passphrases; check passwords against breached-password lists and support password managers. Do not rely solely on special-character rules or scheduled password expiration when there is no sign of compromise.

## 6. Design Review Scenarios

| Scenario | Assessment | Appropriate action |
|---|---|---|
| Storing `SHA256(password)` in DB | Hash is too fast and lacks per-record salt; easy to guess and spot identical passwords. | Migrate to a dedicated KDF with random salts; require password resets where needed. |
| Storing `SHA256(salt || password)` | Salt addresses some precomputation reuse, but SHA-256 is still far too fast. | Use Argon2id/scrypt/bcrypt/PBKDF2 with evaluated cost. |
| Same salt for all users | Lacks per-record uniqueness; creates opportunities for shared computation. | Generate a new CSPRNG salt per hash; can be stored publicly with the hash. |
| Strong hash, but user sets a very common password | Password may sit right at the front of initial guess lists. | Check against weak/breached passwords, support long passphrases, MFA, and password managers. |
| Has CAPTCHA and a 5-attempt login limit | Useful against online guessing; does not block hash checking on the adversary's machine. | Keep login controls and strengthen password hashing. |
| Raising Argon2id until the system runs out of RAM under load | Risk of service degradation or DoS. | Benchmark, cap concurrent jobs, and adjust parameters to server capacity. |
| Pepper stored in the same hash table or exposed backup | Adversary can obtain both inputs; the benefit of the pepper is lost. | Manage pepper separately, restrict access, and plan rotation. |

### Pre-Deployment Assessment Checklist

- [ ] Identify where hashes and backups are stored, read permissions, data replication paths, and exposure risks.
- [ ] Use a password-specific KDF and store the algorithm, cost, and unique salt; never store plaintext passwords.
- [ ] Parameters are benchmarked under concurrent load and reviewed periodically as risks/hardware change.
- [ ] Login path has rate limiting, generic error messages, anomaly detection, and MFA support.
- [ ] Process exists to upgrade hashes after successful login, handle legacy algorithms, and address inactive accounts.
- [ ] Incident response plan exists: assess leaked data, notify per applicable obligations, force password resets when needed, and revoke sessions if takeover is possible.

## 7. When Hashes Are Discovered to Be Leaked

There is no reliable way to directly observe offline guesses: they occur outside the service's infrastructure. Operations must determine the scope of exposed records, algorithms/parameters at exposure time, affected account types, and whether a pepper or additional secrets were also exposed. From there, prioritize password resets, session/token revocation, user notifications, and monitoring for anomalous logins or credential stuffing. If a password has likely been guessed, merely increasing the current hash cost **does not invalidate the already-exposed password**.

**Core point:** offline guessing is an attack on a *stolen copy of verification data*. Secure design must assume salts and hash parameters can be exposed, use a sufficiently costly KDF to slow each guess, improve password quality, isolate additional secrets, and maintain login protections to reduce the impact if a password is eventually guessed.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDF selection, salt, pepper, cost, and legacy migration.
- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 characteristics and parameters.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — password management and authentication practices.
