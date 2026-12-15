# Brute Force in the Threat Model of Password Hashing

**Chapter:** Threat Model  
**Topic:** Brute force  
**Scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords securely against offline guessing; distinguishing password hashing from encryption; understanding the roles of salts, computational cost, hash upgrades, and login flow controls.

## Learning Objectives

After this lesson, the learner will be able to:

1. Explain what brute force is, distinguish different password-guessing methods, and identify the differences between **online** and **offline** attacks.
2. Analyze the assets to protect, attacker capabilities, and consequences when a system stores passwords with fast or unsalted hashes.
3. Explain why **Argon2id, scrypt, bcrypt, PBKDF2**, random salts, and cost parameters change the price of guessing without guaranteeing that a weak password becomes safe.
4. Design defensive layers for login, account recovery, hash upgrades, and anomalous behavior monitoring.
5. Evaluate a password hashing scheme using concrete attack scenarios rather than looking solely at the algorithm name.

## 1. What Is Brute Force?

**Brute force** is the act of testing many candidate password values until one satisfies the authentication condition. With no prior knowledge of the password and no smarter strategy, an attacker can sequentially try elements in the password space. In practice, testing order is heavily shaped by human password habits: common strings, dictionaries, variations with digits or special characters, and previously leaked data are prioritized.

Several closely related terms should be distinguished:

| Technique | Testing approach | Key distinction |
| --- | --- | --- |
| Pure brute force | Enumerating combinations across a character set or candidate space | Size grows rapidly with length and character set |
| Dictionary / rule-based guessing | Trying common words and high-probability variations | Can succeed early against predictable human passwords |
| Password spraying | Trying a few common passwords across many accounts | Exploits insufficient *per-account* rate limiting |
| Credential stuffing | Trying username–password pairs leaked from other services | Reuses stolen credentials rather than necessarily guessing |
| Online guessing | Sending requests to a login or authentication endpoint | Subject to rate limits, MFA, monitoring, and application policy |
| Offline guessing | Holding leaked hash data and testing candidates on the attacker's own hardware | Does not send each attempt to the server; endpoint rate limits have no effect |

**Core point:** password hashes are not designed to be "decrypted" backward. An attacker picks a candidate, computes or verifies it against the stolen hash data, and compares the result. Security depends on password unpredictability, the password derivation function, salt, cost parameters, and whether any additional secrets remain isolated.

## 2. Assets, Trust Boundaries, and Attacker Capabilities

When threat modeling, you must specify **where the attacker currently has access**. You cannot rely on the same control to address every scenario.

| Scenario | What does the attacker have? | Objective | Primary controls |
| --- | --- | --- | --- |
| A. Guessing via login form | Endpoint address, list of possibly existing usernames | Bypass authentication by sending many requests | Multi-dimensional rate limiting, anomaly detection, MFA/passkeys |
| B. Users table exposed | Stored hash and salt values, possibly algorithm parameters | Guess passwords **offline** to log in or reuse elsewhere | Dedicated KDF like Argon2id, per-record salt, strong passwords |
| C. Both DB and app config exposed | Data from Scenario B plus some operational secrets | Reduce guessing cost if pepper or keys were also exposed | Separate secrets from DB, least privilege, access monitoring |
| D. Using passwords leaked elsewhere | Real account–password pairs from external sources | Take over accounts that reuse passwords | MFA/passkeys, breached-password blocking, stuffing detection |
| E. Abusing recovery flow | Ability to send forgot-password requests or guess verification codes | Change password without knowing the old password | Strong single-use short-lived tokens, request rate limits |

Assets to protect include **raw passwords**, **the ability to prove identity**, **stored hashes**, **pepper if used**, **password reset tokens**, and **login sessions**. Critical trust boundaries sit between the browser and the authentication server, between the server and the database, and between the database and the secret store.

A concrete evaluation scenario:

> The users database is copied, while the login server remains operational and keys/secrets in the key management service have not been exposed. The attacker can run offline guesses against that copy; a limit of 5 failed logins at the API does not stop testing on their own machine.

Therefore, for Scenario B, prioritize controls in **hash format and verification cost**, alongside reducing the likelihood of DB exposure. For Scenario A, prioritize controls in the **authentication flow and request-accepting endpoints**.

```mermaid
flowchart TD
    A["Attacker wants account access"] --> B{"Have exposed hash and salt?"}
    B -->|No| C["Attempt via online login"]
    B -->|Yes| D["Attempt offline guessing on copied data"]
    C --> E["Rate limiting, anomaly detection, MFA/passkeys"]
    D --> F["Slow, memory-hard KDF; hard-to-guess passwords"]
    E --> G["Reduce probability of account takeover"]
    F --> G
```

## 3. Guessing Cost: Password Space and Testing Speed

Let:

- **N** be the number of possible candidates in a space assumed to be uniformly distributed.
- **R** be the number of candidates testable per second under a given model.
- **T** be the time required to test candidates.

When exhaustively scanning the space, `T ≈ N / R`. If a password is chosen **uniformly and randomly** from that space, the average time to hit the right value is approximately `N / (2 × R)`. This is only an illustrative calculation. In practice, passwords are not uniformly distributed, and speed varies by hardware, thread count, algorithm, parameters, and system limits.

**Illustrative example (not a real-world algorithm benchmark):** a 6-digit code has `10^6 = 1,000,000` possibilities. If an online system steadily allows 10 attempts per second on the same account with no other protections, an attacker can exhaust all possibilities in about 27.8 hours; average time under a uniform random assumption is about 13.9 hours. The system must limit guessing rather than relying on users picking hard-to-guess codes.

In the **offline** scenario, `R` depends strongly on the hash format:

- Very fast general-purpose hashes (e.g., using SHA-256 directly for passwords) allow computing vast numbers of candidates at low cost. SHA-256 is valuable for other problems, but **insufficient as standalone password hashing**.
- Dedicated password derivation functions (*password KDFs*) impose a cost on **every attempt**. Argon2id and scrypt also require significant memory, making parallel guessing much more expensive to scale.
- Attackers can still deploy multiple machines or processors. You cannot take the duration of a single verification on your server and extrapolate a guaranteed real-world cracking time.

Length is only part of guess resistance. `Password123!` may be longer than a short random string yet still appear very early in attacker guess lists. **Long, unpredictable passwords unique to each service** and password managers help reduce this risk.

## 4. Why Salts Matter—and What Salts Cannot Do

A salt is random data generated **uniquely for each password when hashed**. A record typically stores a hash format containing the algorithm name, cost parameters, salt, and derived result. A salt is **not a secret** and may sit right next to the hash.

Suppose two users share the same password `Example-Illustration-Only`:

- If hashed without a salt, the outputs typically match, revealing that two accounts share the same password and allowing reuse of precomputed results.
- If each record has its own salt, the outputs differ; a shared precomputed table across all accounts becomes ineffective.
- If an attacker already knows the salt for **one** account, they can still test candidate passwords one by one with that salt. A salt **does not replace** a strong password or a costly KDF.

Let a reputable password hashing library generate the salt using a secure random generator; 16 bytes (128 bits) is a common choice. Never construct salts from usernames, current timestamps, sequential IDs, or a shared constant string.

A **pepper** is an additional system-wide secret distinct from a salt. If used, it must be stored **outside the DB** in an appropriate secret store with access and rotation policies. A pepper can increase resilience when only the DB is exposed, but introduces operational challenges around secret loss and hash migration during rotation. Never assume a pepper helps if the attacker can also retrieve it.

## 5. Choosing an Appropriate Password Hashing Algorithm

| Algorithm | Key properties to know | Notes for defending against brute force |
| --- | --- | --- |
| **Argon2id** | KDF resisting guesses via time **and memory** cost; combines Argon2i/Argon2d traits | Strong default choice for new systems when supported; benchmark load and tune `memory_cost`, `time_cost`, `parallelism` |
| **scrypt** | Memory-hard KDF with CPU/memory cost parameters | Suitable option when Argon2id is unavailable; configuration must be tested against resource limits |
| **bcrypt** | Salted password hash with tunable work factor | Can remain suitable for existing systems; watch the **72-byte** input limit in many implementations and how libraries handle long inputs |
| **PBKDF2** | HMAC-based KDF with tunable iteration count | Valuable where compatibility or standards constraints apply; not memory-hard like Argon2id/scrypt |
| **Direct MD5/SHA-1/SHA-256** | General-purpose hash, computes very fast | **Do not use directly to store passwords**, even when concatenated with a salt |

Do not design your own hash algorithm, iterate SHA-256 with an ad-hoc formula, or "two-way encrypt and decrypt to compare." **Encryption** requires a key to recover plaintext; **password hashing** uses a one-way derivation to verify a candidate without recovering the original password.

A KDF's cost must balance two objectives simultaneously: each guess must be expensive enough for an attacker, while the system can verify legitimate logins within latency and resource limits. No single fixed parameter set is optimal for all applications.

How to tune cost:

1. Pick a maintained library and a starting configuration from current library or security standard guidance.
2. Benchmark hash and verify operations on real deployment hardware, measuring p95/p99 latency, CPU, memory, and concurrent requests.
3. Calculate peak memory based on concurrency. For example, a configuration consuming roughly 64 MiB per verification may require about **3.2 GiB** for 50 concurrent runs, before other overhead. Set concurrency limits so KDF cost does not become a resource exhaustion vector.
4. Lock in and document the algorithm version, parameters, upgrade mechanism, and resource budget in operational configuration.
5. Re-benchmark periodically and increase cost as hardware or threat levels evolve, while ensuring old hashes continue to verify.

## 6. Python Example: Hash, Verify, and Upgrade on Login

The following example uses `argon2-cffi` with Argon2id. The `64 MiB / 3 passes / 1 lane` parameters are **technical illustrations only**: benchmark and check current guidance before production use.

```python
# Install library in project environment: python -m pip install argon2-cffi
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,   # Unit KiB: 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def hash_password(raw_password: str) -> str:
    # The library generates a new salt using a secure random source.
    # Store only the returned value, never raw_password.
    return hasher.hash(raw_password)

def verify_and_maybe_rehash(
    raw_password: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, raw_password)
    except (VerificationError, InvalidHashError):
        return False, None

    # Upgrade only after the password has been successfully verified.
    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(raw_password)
    return True, None
```

How to integrate this into a real flow:

1. Look up the user record by normalized identifier; apply rate limiting and anti-automation controls at the authentication layer.
2. Call `verify_and_maybe_rehash` with the password submitted by the user over a secure connection.
3. If wrong, return a **generic** login error, record the failure, and apply retry-limiting policy.
4. If right, complete remaining authentication steps (e.g., MFA/risk challenge) before issuing a session.
5. If a new hash is produced, write it back to the DB **conditioned on the old hash still being unchanged** (*compare-and-swap*) to prevent overwriting during concurrent logins or a simultaneous password change.

A stored Argon2id string may look like `$argon2id$v=19$m=65536,t=3,p=1$...`, holding the details needed for verification and gradual upgrades. Do not manually split fields or compare hash strings using regular equality; use the library's verify API. This example illustrates only password hashing—it is **not** a complete login endpoint with rate limiting, monitoring, session management, and account recovery.

## 7. Preventing Brute Force via the Login Endpoint

A good KDF slows down password processing, yet **does not replace** online defenses. Conversely, a service with strong rate limiting can still be attacked offline if the hash table is copied.

```mermaid
flowchart TD
    A["Login request over TLS"] --> B["Normalize identifier and check limit state"]
    B --> C{"Exceeded risk policy?"}
    C -->|Yes| D["Backoff / challenge / temporary deny"]
    C -->|No| E["Look up account and verify with password KDF"]
    E --> F{"Valid password?"}
    F -->|No| G["Record failure, return generic error"]
    F -->|Yes| H["MFA / risk check if needed"]
    H --> I{"Authentication complete?"}
    I -->|No| G
    I -->|Yes| J["Issue secure session; update hash if needed"]
```

Control layers should work together:

- **Multi-dimensional guess limits:** account, traffic source, address range, device/session, and automation signals. IP-only limits are easily bypassed with multiple sources; per-account-only lockouts can be abused to cause denial of service to real users.
- **Adaptive backoff and challenges:** increase wait times, require extra checks, or temporarily deny after suspicious behavior. Avoid permanent lockouts after just a few wrong attempts.
- **MFA and passkeys:** adding an independent factor or phishing-resistant authentication reduces the impact of guessed or reused passwords. Protect recovery mechanisms as well so they do not become a bypass.
- **Consistent responses:** do not disclose via messages, error codes, or response times whether an account exists; however, techniques to reduce timing leaks must be balanced against KDF cost and DoS risk.
- **Behavior detection:** many accounts probed from one source, many sources probing one account, sudden spikes in error rates, login success following failure streaks, or geographic/device shifts.
- **Distributed operation:** rate-limit counters must be shared across instances with appropriate expiration rules. Checking and incrementing counters must prevent race conditions.
- **Post-login account protection:** monitor anomalous logins, protect password changes, session issuance, and recovery tokens, and notify account owners when appropriate.

An example of flawed design: "Lock account for 24 hours after 5 wrong attempts, with no sensible unlock mechanism." An attacker can deliberately enter wrong passwords for thousands of users to lock them out. A sound design combines backoff, multi-dimensional quotas, risk detection, and secure recovery.

## 8. Common Misconceptions and Design Flaws

| Misconception / flaw | Why it is dangerous | How to fix |
| --- | --- | --- |
| "HTTPS stops brute force" | HTTPS protects transit, not attempt counts or offline guessing speed | Combine TLS with secure authentication controls and hash storage |
| "With rate limiting, direct SHA-256 hashing is fine" | API rate limits become useless once the hash DB is exposed | Use an appropriate password KDF |
| "Adding a salt makes guessing impossible" | Salts are usually stored publicly with the hash; each candidate can still be tested | Per-record salt **and** appropriately costly KDF |
| "Hash every account with the same salt for convenience" | Enables bulk recomputation and reveals matching passwords | Unique random salt per record |
| "bcrypt treats any password length the same" | Some implementations have a 72-**byte** limit, silently losing the tail of the password | Check limits, handle long inputs per library guidance; do not silently truncate |
| "Make the KDF as heavy as possible" | Can bottleneck logins or create a DoS vector via cheap attacker requests | Benchmark, cap concurrency, apply anti-abuse controls |
| "Comparing hashes with `==` is enough" | Does not account for salted/parameterized formats; manual comparison is error-prone and has timing risks | Call the library's verify API |
| "Only protect the login form" | Attackers can pivot to mobile APIs, password reset, or OTP codes | Cover every authentication and recovery path |

Another key point: **never log raw passwords, OTP codes, or recovery tokens**. When monitoring is needed, log minimal event metadata: timestamp, failure type, internal or pseudonymized identifier, access source, and control decision, in line with the system's privacy policy.

## 9. Upgrading Hashes When the System Evolves

A system using bcrypt, scrypt, or PBKDF2 does not necessarily have to force everyone to reset their passwords immediately just to switch to Argon2id. A common strategy:

1. Store or detect the **format and parameters** of the current hash per record; invoke the matching verify mechanism.
2. On successful login, check whether the record needs migration to a new algorithm/parameters.
3. Compute the new hash using the just-verified password and a new library-generated salt, then update conditionally.
4. For accounts that have not logged in for a long time, prepare a protected password change/recovery flow; you cannot infer the original password from the old hash alone to convert it automatically.
5. Ensure all **password creation and change** paths use the new configuration going forward, test rollback, and track the proportion of legacy hashes remaining.

If the system previously stored fast or unsalted hashes, assess risk based on exposure likelihood and password strength; in high-risk cases, trigger mandatory password changes and extra account protections. Never assume "rehashing the old hash string" is equivalent to hashing the original password with the new KDF.

## 10. Verifying Defenses with Concrete Scenarios

| Test scenario | Expected result |
| --- | --- |
| Two accounts created with the same password | Stored hashes differ due to independent salts; both accounts still verify correctly |
| Correct password / wrong password | Verify returns accurate results; invalid inputs do not leak internal details |
| Corrupted or malformed hash data | Fails safely, remains investigable, does not bypass authentication |
| Repeated wrong logins against one account | Appropriate backoff/throttling or challenge applies; does not easily lock permanently |
| One source tries one password across many accounts | Spraying detection does not rely solely on per-account counters |
| Many distributed sources target the same account | Counters and monitoring operate consistently across instances |
| Simulated DB hash and salt exposure | Defenders evaluate offline guessing feasibility, KDF cost, and weak passwords; do not rely on API rate limits |
| Legacy hash verified successfully | Upgraded only after successful verify; new data carries current parameters |
| High concurrent login attempts | KDF memory/CPU and queues stay within budget; no easy resource exhaustion |
| Forgot password, OTP, reset tokens | Have expiration, attempt limits, single use where appropriate, and do not disclose account status |

For periodic risk assessment, track metrics such as: failed login rate, accounts targeted per source, sources targeting a single account, challenge/rate-limit trigger counts, verify p95/p99 latency, memory usage under high concurrency, percentage of hashes on legacy algorithms, and trends in passwords matching known breach lists. Monitoring data should never contain raw passwords.

## 11. Self-Check Questions

**Question 1.** A service limits failed logins to 3 attempts per minute. If an attacker has a copy of the `users` table with hashes and salts, does this policy reduce offline guessing speed?

**Answer:** No. The attacker tests candidates on their own system without sending requests to the service. Appropriate controls are a sufficiently costly password KDF, per-record salts, hard-to-guess passwords, and protection of data and secrets.

**Question 2.** Why should two users with the same password still have two different hash values?

**Answer:** Per-record salts prevent using one hash result or precomputed table across all accounts, while limiting exposure of duplicate passwords.

**Question 3.** Why shouldn't Argon2id's `memory_cost` be raised as high as possible?

**Answer:** Because the system must verify legitimate requests within available resources. Excessively large parameters can overload CPU/memory or be exploited for DoS under parallel requests.

**Question 4.** Which is better against credential stuffing: only increasing PBKDF2 iterations, or combining passkeys/MFA, behavioral detection, and attempt limits?

**Answer:** The second approach. Credential stuffing typically uses **already-correct** passwords leaked elsewhere, so simply raising hash cost does not block logins if supplemental controls are missing.

**Question 5.** When upgrading bcrypt to Argon2id, can the stored bcrypt hash string be fed as the "password" into Argon2id and considered a complete migration?

**Answer:** No. To upgrade properly, verify the original password entered by the user and then create a new Argon2id hash from the **original password**. Without the original password, you must wait for a login or use a protected password reset flow.

## Core Summary

Brute force threatens both the **online authentication flow** and **exposed hash databases**. Online guessing requires rate limiting, monitoring, MFA/passkeys, and protection across all authentication paths. Offline guessing requires hard-to-guess passwords, **unique random salts**, and an **appropriately costly password KDF** such as Argon2id. Upgrading hashes on successful login and benchmarking load before raising parameters keeps security strong while preserving system stability. No single control replaces a complete threat model.

## Reference Materials

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — algorithms, salt, pepper, and work factors.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login controls, authentication errors, and guessing defenses.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — design and technical parameters of Argon2.
