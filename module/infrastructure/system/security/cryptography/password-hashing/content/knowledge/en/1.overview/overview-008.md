# Learning Roadmap: From Principles to Operations

## 1. Destination of the Roadmap

**Password hashing** is the technique of generating a one-way verification value from a password so a server can verify future logins without retaining the original password. It is an essential layer of defense when account data leaks, especially against **offline guessing attacks**: an attacker possesses a copy of the database and can test massive numbers of passwords on their own hardware.

Within **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, learners progress from threat modeling, distinguishing hashing from encryption, and choosing among Argon2id, bcrypt, scrypt, and PBKDF2, to building registration/login flows, tuning computational costs, upgrading hashes, and operating safely. The ultimate goal is **to be able to explain design decisions, implement a minimal flow, and know how to verify it in practice**.

After this lesson, you should be able to do five things:

1. Explain why plaintext passwords must not be stored, why MD5/SHA-256 should not be used directly, and why fast hash functions fail to solve password storage.
2. Distinguish **salt**, **pepper**, computational cost, *memory-hard* properties, and metadata stored alongside the hash.
3. Choose an algorithm fitting system constraints and benchmark verification costs before moving to production.
4. Design registration, verification, password change, hash upgrade, and account recovery flows without exposing secrets.
5. Monitor and handle operational scenarios: login traffic spikes, configuration changes, legacy hash data, and suspected database breaches.

### Map of learning stages

```mermaid
flowchart TD
    A["Stage 1: Understand risks and principles"] --> B["Stage 2: Compare algorithms"]
    B --> C["Stage 3: Choose parameters and benchmark"]
    C --> D["Stage 4: Registration and verification"]
    D --> E["Stage 5: Hash upgrades"]
    E --> F["Stage 6: Protect login flow"]
    F --> G["Stage 7: Operations and incident response"]
```

| Stage | Question you must be able to answer | Practical deliverable |
| --- | --- | --- |
| 1. Principles | What happens if the user table is copied? | Threat diagram and allowed-storage decisions |
| 2. Algorithms | When to pick Argon2id, bcrypt, scrypt, or PBKDF2? | Decision table with rationale |
| 3. Tuning | How much time and memory does each verification consume? | Benchmark results across load levels |
| 4. Integration | How do registration and login verify passwords? | Hash/verify flow and behavioral tests |
| 5. Upgrades | How to migrate old hashes to a new config? | Login-and-safe-*rehash* scenario |
| 6. Defense | How to reduce password guessing risk via the login interface? | Throttling policy, error messaging, and sessions |
| 7. Operations | How to detect misconfigurations and respond to incidents? | Deployment, monitoring, and response checklist |

The stages follow a dependency chain: **understand threats → choose a suitable function → measure costs → integrate properly → maintain and protect the system**. You can use one small sample login service throughout rather than building seven separate apps.

## 2. Stage 1 — Understanding Principles from an Attacker's Perspective

### 2.1. Password hashing is not like ordinary data hashing

Suppose a user registers with password `P`. Three storage options yield three different risk models:

| Storage method | Can `P` be recovered from stored data? | When the database leaks |
| --- | --- | --- |
| Plaintext password | Yes, read directly | All passwords are exposed immediately |
| Symmetrically encrypted password | Yes, if the decryption key is available | If the key also leaks, bulk decryption is possible |
| Password hashed with a dedicated KDF | No direct decryption operation | Attackers must **guess each password and test it**; each guess's cost is intentionally high |

**Encryption** is designed to decrypt when a key is present; **password hashing** is designed to verify a secret without recovering it. These two techniques address different needs. Encryption at rest remains useful as a general defense layer, yet does not replace password hashing.

Fast hash functions such as SHA-256 may be right for integrity checks, yet are a weak choice when used **directly** for passwords: GPUs/ASICs can test vast candidate volumes. Repeating a custom loop of SHA-256 rounds also cannot replace a password hashing mechanism analyzed and maintained by the cryptographic community.

### 2.2. Distinguishing offline and online attacks

- **Offline:** an attacker obtains hash strings and tests candidates independently without going through the login API. Server-side attempt limits or CAPTCHA **do not** block this attack vector. KDF choice, salt, computational cost, and password strength are the primary factors.
- **Online:** an attacker calls the real login API, which can be throttled by account/IP/device, monitored, challenged, and protected with MFA. An expensive KDF raises the cost of each attempt yet **does not** replace application-layer controls.

A common password or one present in breach lists can still be guessed, even when Argon2id is used correctly. Hashing raises the price of an attack; it does not turn a weak password into a strong one.

### 2.3. What roles do salt, parameters, and pepper play?

A conceptual model:

```text
At registration:
  password --(KDF: algorithm, random salt, cost)--> encoded_hash
  store encoded_hash in the user table

At login:
  extract salt / algorithm / cost from encoded_hash
  verify entered password via the KDF library
  library returns match / mismatch
```

A **salt** is a random string unique to each hash generation, produced by a cryptographically secure random number generator (CSPRNG). Salt **does not need to be kept secret**; it stops two users with the same password from producing identical hashes and reduces the usefulness of precomputed shared tables. A common practical baseline is a random **16-byte (128-bit)** salt when configurable; prefer letting a trusted library generate and encode the salt automatically.

**Cost** is the parameter set governing the difficulty of one attempt. *Memory-hard* functions like Argon2id/scrypt also force each trial to allocate substantial memory, making parallel acceleration much more expensive for attackers. High cost consumes server resources too, so it must be measured.

A **pepper** is an optional secret shared according to system policy and kept **outside the database** (e.g., in a secrets manager or HSM). A pepper can raise difficulty when only the DB leaks, yet complicates key management, recovery, and rotation. Do not confuse pepper with salt, never place a pepper right next to hashes in the DB, and never combine a pepper in an ad-hoc manner without proper design. Standard hashing with proper salt/cost remains the foundation.

A **PHC-style** storage string may look like this (values abbreviated for illustration):

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

Algorithm, version, parameters, and salt are normally already embedded in the string; the application neither needs to store plaintext nor invent a new storage layout. If another library-specific format is used, it must still retain sufficient metadata to verify legacy hashes and upgrade later.

**Stage 1 exercise:** Draw two attack branches when an adversary (a) knows one account's password and (b) copies the `users` table. Map effective defense layers to each branch. You master this stage when you can explain why rate limiting fails to solve offline threats, and why salts do not strengthen weak passwords.

## 3. Stage 2 — Choosing an Algorithm with Justification

No single parameter set fits every server; first understand the characteristics of the four common algorithm families.

| Algorithm | Characteristics | When suitable | Points of attention |
| --- | --- | --- | --- |
| **Argon2id** | Modern *memory-hard* KDF; tunes memory, passes, and parallelism | Usually the preferred choice for **new systems** when libraries and infrastructure support it | Measure RAM limits under concurrent verifications; use the **id** variant specifically |
| **bcrypt** | Mature KDF, mainly tunes CPU cost by factor `2^cost` | Maintaining systems already on bcrypt, or when library constraints delay migration | Historic **72-byte** input limit in many implementations; clearly define behavior for long and Unicode passwords |
| **scrypt** | *Memory-hard* KDF with parameters `N`, `r`, `p` | When trusted libraries, policy support, or compatibility call for scrypt | Configuration is less intuitive; check resource usage formulas and implementation behavior |
| **PBKDF2-HMAC** | Standardized KDF, loops HMAC many times, primarily CPU-bound | Environments with compatibility or compliance requirements, such as FIPS cryptographic policies | Not *memory-hard* like Argon2id/scrypt; iteration counts must track current policy and real benchmarks |

**Selection workflow:**

1. Check policy, library, runtime version, and operational constraints.
2. For new services without compatibility constraints, start evaluating **Argon2id**; if unavailable, evaluate scrypt or another suitable choice with technical justification.
3. With existing bcrypt/PBKDF2 data, retain the ability to **verify legacy hashes** during transition. Upgrades should occur via successful login or password reset; original passwords cannot be reversed from legacy hashes.
4. Explicitly document the algorithm, library, storage format, target configuration, and upgrade plan. Avoid writing merely "use secure hashing" without concrete decisions.

**Stage 2 exercise:** Write a technical decision record for two contexts: (a) a new API able to install Argon2id, (b) a legacy system storing bcrypt with continuous login traffic. For each context, state the choice, primary risks, and future reconfiguration plan.

## 4. Stage 3 — Tuning Cost Through Measurement

Password hashing security relies heavily on **cost configuration**. The goal is making a single guess noticeably resource-intensive while ensuring the system handles legitimate login traffic and resists overload.

### 4.1. Reading parameters accurately

For Argon2id:

- `m` or `memory_cost`: memory allocated per task, usually expressed in **KiB**.
- `t` or `time_cost`: number of passes.
- `p` or `parallelism`: internal parallelism of one hash computation, distinct from concurrent login requests.

A practical example `m=65536 KiB`, `t=3`, `p=1` roughly requires **64 MiB of working memory per calculation**, plus runtime/library overhead. This is a **benchmarking starting point**, not a universal constant across all organizations.

With bcrypt, incrementing the cost factor by 1 roughly doubles computational work. With scrypt, `N`, `r`, and `p` jointly impact RAM and CPU. With PBKDF2, `iterations` must be assessed against the HMAC algorithm, library, security policy, and server hardware; never copy a number without knowing when or where it applied.

### 4.2. Benchmarking under realistic load

Run benchmarks in a production-like environment and record **p50/p95/p99 latencies** for `hash` and `verify`, CPU/RAM consumption, concurrent verification requests, and impact on other endpoints. Compare at least one lighter and one heavier configuration on identical hardware.

Suppose 100 Argon2id verifications run concurrently and each takes 64 MiB; working memory alone can reach:

```text
100 × 64 MiB = 6,400 MiB ≈ 6.25 GiB
```

This figure **excludes** application memory, OS, database clients, and auxiliary buffers. Thus, raising cost without bounding concurrency can starve the service of memory or invite denial-of-service exploitation.

**A sound measurement process:** generate sample hashes using the real library; verify under single and concurrent loads; monitor throughput and out-of-memory conditions; bound parallel KDF tasks with a queue or worker pool if needed; then pick the strongest guessing resistance within the measured resource budget. Repeat when hardware, runtimes, or production settings change.

**Stage 3 exercise:** Build a benchmark table with columns `algorithm`, `parameters`, `requests_concurrent`, `p95_ms`, `peak_memory_mib`, `error_rate`, and `decision`. Justify the final choice using measured numbers, not merely "slower is safer."

## 5. Stage 4 — Building Registration and Verification Flows

### 5.1. Data rules

User-entered passwords should exist only for the duration of request processing, travel over TLS, and **never appear in logs, error messages, URLs, analytics, or message queues**. Before hashing, handle strings under a consistent encoding policy; never silently `trim()` whitespace or truncate long passwords. For bcrypt, check the specific library's **byte-based** limit to prevent distinct strings from colliding as identical passwords due to 72-byte truncation.

The database needs only a column holding the **formatted encoded hash string** alongside user attributes. Pick a column type sized for current and future formats (such as `TEXT`), and avoid splitting out salt if the library already embeds it in the hash string. Never share a single fixed salt across all users.

### 5.2. Python example with Argon2id

The example below illustrates the **core password hashing logic** using `argon2-cffi`. It is not yet a production login endpoint: an application still needs rate controls, session management, input validation, and operational observability.

```bash
pip install argon2-cffi
```

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Illustrative values: must benchmark before production deployment.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, equivalent to 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def hash_for_registration(password: str) -> str:
    """Library automatically generates random salt and returns hash string with metadata."""
    return hasher.hash(password)


def verify_and_plan_upgrade(
    password: str, stored_hash: str
) -> tuple[bool, str | None]:
    """Return (login_valid, new_hash_if_upgrade_needed)."""
    try:
        hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(password)
    return True, None
```

At registration, call `hash_for_registration(password)` and store the returned value. At login, fetch the hash from the DB and call `verify_and_plan_upgrade(password, stored_hash)`; issue a session only after verification succeeds and other account checks pass. If `new_hash_if_upgrade_needed` is returned, perform a conditional update to prevent overwriting data from another request.

A trusted library generates salts, parses parameters from the hash string, and conducts proper matching. Never implement custom hash algorithms or compare digests with ordinary string equality operators.

### 5.3. Verification flow branches

```mermaid
flowchart TD
    A["Receive login request over TLS"] --> B["Apply attempt limits and status checks"]
    B --> C["Look up account"]
    C --> D{"Account exists?"}
    D -- "No" --> E["Run controlled dummy verification"]
    E --> F["Return generic credential error"]
    D -- "Yes" --> G["Verify using stored hash algorithm"]
    G --> H{"Password matches?"}
    H -- "No" --> F
    H -- "Yes" --> I{"Hash needs upgrade?"}
    I -- "Yes" --> J["Rehash and update conditionally"]
    I -- "No" --> K["Check MFA / access rules"]
    J --> K
    K --> L["Issue secure session and log minimal event"]
```

In practice, minimize timing and response differences between "account does not exist" and "wrong password." One technique is verifying against a **pre-prepared dummy hash** when no account is found, while returning a generic error message. This reduces timing leaks, yet does not replace attempt throttling and does not guarantee identical execution times across all paths.

If a stored hash is corrupted, has an unrecognized format, or carries an unsupported version, **reject login safely and emit a secret-free technical warning**, rather than treating it as passwordless or silently falling back to a weak algorithm.

**Stage 4 exercise:** Write tests confirming that hashing the same password twice yields distinct strings that both verify successfully; wrong passwords are rejected; strings with Vietnamese diacritics, emoji, and spaces are not silently altered; and logs contain no passwords. Add tests for tampered hash strings and nonexistent accounts.

## 6. Stage 5 — Upgrading Hashes and Migrating Legacy Systems

Password hashing configurations have a lifecycle. As hardware or policies advance, configurations once considered strong enough may need revision. Handling depends on whether the system sees the **plaintext password at the moment a user logs in successfully**.

### 6.1. Rehashing on login

1. Read the legacy hash and its algorithm/parameters identified via the stored string.
2. Verify the user-supplied password using the **exact algorithm of the legacy hash**.
3. If verification succeeds yet the algorithm/parameters fall short of current policy, create a new hash from the just-entered password using the new configuration.
4. Write the new hash via a conditional update: `UPDATE ... WHERE user_id = ? AND password_hash = ?` to prevent overwriting concurrent password changes or logins.
5. Issue a session per policy, record aggregate metrics on migration progress, and gradually remove legacy verification code once dependencies reach zero.

Example migration from bcrypt to Argon2id: retain the bcrypt verification path for bcrypt-formatted strings during a transition window; after a valid login, generate a new Argon2id hash. **You cannot "bulk rehash" old bcrypt strings into Argon2id without plaintext passwords.** Long-inactive accounts may require a password reset flow using short-lived, single-use tokens.

During migration, set strict limits on legacy algorithms and monitor remaining account counts. Never allow clients to pick weak algorithms or low cost settings at login. If verifying legacy hashes uses a library with a 72-byte limit, evaluate real-world impact before finalizing migration.

### 6.2. Changing or resetting passwords

When users **change passwords**, verify authorization per policy and hash the **new password** with current settings; invalidate relevant sessions if policy requires. When users **forget passwords**, use identity verification and a time-limited, single-use, brute-force-resistant reset token; original passwords cannot be sent back because the system never retains them.

If a pepper is used and must be rotated, design key versioning, transitional verification, and reset workflows for accounts unable to upgrade automatically. Never rotate by swapping a configuration variable and leaving all existing hashes unverifiable.

**Stage 5 exercise:** Seed sample data with one legacy hash and one current hash. Prove that a successful login with the legacy hash writes an upgraded record, whereas a failed login leaves the DB untouched. Simulate two concurrent requests to prove conditional updates never overwrite a newer password change.

## 7. Stage 6 — Protecting the Entire Login Flow

Choosing a strong KDF alone is insufficient. Remaining authentication components must work together to prevent online guessing, account enumeration, and session hijacking.

| Defense layer | Purpose | Common mistake |
| --- | --- | --- |
| **TLS and input secret protection** | Reduce password exposure in transit and internally | Sending passwords in URLs, logging request bodies or analytics events |
| **Rate limiting and abuse controls** | Throttle online attempts by account, source, and risk signals | Limiting by IP alone; attackers rotating IPs can keep guessing |
| **KDF load controls** | Prevent CPU/RAM exhaustion during traffic spikes | Allowing every incoming request to spawn unbounded Argon2id tasks |
| **Generic error messages** | Limit account discovery | Returning "email not registered" in one branch and "wrong password" in another |
| **MFA / passkeys where appropriate** | Reduce blast radius if a password leaks | Treating password hashing as a substitute for additional auth factors |
| **Secure session management** | Reduce post-login session hijacking | Missing `Secure`, `HttpOnly`, `SameSite` cookie flags or skipping session ID rotation |
| **Password policies** | Lower likelihood of weak password selection | Forcing arbitrary periodic rotation, or truncating/transforming passwords so users cannot use long ones |
| **Reset and credential change flows** | Stop account takeover through side doors | Reset tokens that never expire, remain reusable, or appear in logs |

When designing login throttling, balance attack prevention against legitimate access: locking accounts indefinitely after a few wrong tries can be abused for denial of service. Favor multi-signal risk controls that apply progressive delays, extra challenges, and sensible recovery.

One easily overlooked detail: **client-side hashing does not replace server-side password hashing**. If a browser-computed hash becomes the credential submitted to the server, that value acts like a substitute password if stolen. The server must still enforce proper authentication protocols and secure storage.

**Stage 6 exercise:** Build a case matrix covering: repeated failed logins, nonexistent accounts, one IP probing many accounts, sudden login traffic surges, reusing a reset token a second time, and old sessions after a password change. For each case, document returned status, throttling behavior, permitted log events, and rationale.

## 8. Stage 7 — Deployment, Observability, and Incident Response

### 8.1. Before deployment

Verify the KDF config has been benchmarked in a production-equivalent environment under both concurrent load and constrained resources. Pin audited library versions, maintain patching processes, document algorithms/formats clearly, and confirm DB restore procedures do not alter hash strings.

Roll out gradually when switching algorithms or significantly increasing cost. Monitor migration progress and keep a rollback path where **code remains compatible with existing hashes**. Never roll back by overwriting new hashes with old hashes: doing so could require plaintext passwords and inadvertently weaken protection.

### 8.2. Tracking operational signals

Track aggregate metrics such as `login_success_rate`, `login_failure_rate`, `password_verify_p95` duration, active KDF tasks, peak RAM, `rate_limit_triggered`, `legacy_hash_count`, `rehash_success_count`, and hash format error counts. Set alerts for unusual swings, performance degradation, and verification error spikes.

**Never log** passwords, full hashes, secret salts/peppers, login tokens, or reset tokens. Even though hashes are not plaintext passwords, they remain sensitive data: leaking hashes opens the door to offline attacks. Log only error codes, timestamps, minimally identifying event IDs, and necessary aggregate metrics.

### 8.3. If a hash database breach is suspected

1. Activate incident response, isolate affected systems, and investigate the scope of unauthorized access.
2. Identify impacted accounts, algorithms, and parameters; prioritize legacy/low-cost hashes and privileged accounts.
3. Revoke or rotate secrets **genuinely at risk of exposure** (including peppers if used), following a plan that preserves login/recovery availability.
4. Consider forced password resets, session invalidation, heightened monitoring, and notifications per applicable policy/law; never assume hash data is harmless merely because it is "not decryptable."
5. After containment, upgrade parameters or algorithms and remediate the root cause of unauthorized data access.

Response decisions must reflect actual leaked data, configuration strength, signs of exploitation, and organizational obligations; no single action fits every incident.

**Stage 7 exercise:** Write a one-page runbook for two scenarios: (a) post-release verification latency spikes, slowing down APIs; (b) unauthorized download of the hash table copy is detected. The runbook must define detection signals, owners, mitigation actions, recovery steps, and incident closure criteria.

## 9. Capstone Exercise: Sample Account Service

Build a small service exposing `register`, `login`, `change-password`, and `reset-password`. Use a `users(id, login_id, password_hash, ...)` table; store the full hash string emitted by the library. The reset flow can be simulated with an expiring, single-use token store, keeping tokens out of logs.

| Test scenario | Passing result |
| --- | --- |
| Two accounts registered with the same password | Two distinct hash strings; both verify cleanly via unique salts |
| Wrong password, nonexistent account | No session created; external error message does not reveal account existence |
| Long passwords, Unicode, spaces | Not truncated or unexpectedly altered; behavior matches explicit policy |
| Tampered/unrecognized hash | Rejected safely, emits technical signal, logs no sensitive data |
| Hash using old parameters | Successful login upgrades it; failed login does not |
| Two concurrent hash-update requests | Updates only if stored hash still matches the version just read |
| High-volume attempts per account or source | Abuse controls trigger without exhausting service resources |
| Password recovery | Single-use, time-limited token; new password uses current KDF |
| Cost or library version update | Has benchmarks, backward compatibility for old hashes, and a rollout plan |
| Simulated DB breach | Includes impact assessment, runbook, and recovery actions |

To complete the exercise, submit a **data diagram + login flow**, **algorithm selection record**, **benchmark table**, and **test evidence** for all scenarios above. A system that merely "lets users log in" without cost justification, an upgrade path, or KDF load controls has not yet met operational goals.

## 10. Competency Self-Check and Misconceptions to Avoid

**Question 1 — Why shouldn't two users with the same password share the same hash?** Because unique random salts make outputs differ, hindering duplicate-password detection and shared precomputed table attacks. Salts do not need to be secret.

**Question 2 — Why not use AES to "hash" passwords?** AES is encryption reversible with a key. For authentication password storage, we need a one-way verifier built to slow down password guessing.

**Question 3 — Should I generate salts manually and store them in a separate column?** Usually no: trusted password hashing libraries already generate salts and pack metadata automatically. Manage salts manually only when an API/library requires it for a concrete reason.

**Question 4 — Once using Argon2id, can we drop rate limiting?** No. Argon2id primarily raises offline guessing costs; attackers can still hammer the live API and create CPU/RAM load if unthrottled.

**Question 5 — Is raising cost as high as possible always better?** Not unconditionally. Excessive cost causes login latency, lowers throughput, or exhausts RAM; parameters need benchmarks and a defined resource budget.

**Question 6 — Can we migrate from bcrypt to Argon2id by hashing the old bcrypt strings?** That is not standard password migration: it merely wraps another hash layer, changing verification semantics and risking compatibility traps. The standard path is verifying the password just supplied by the user and computing **Argon2id directly from that password**, or executing a controlled reset.

**Question 7 — Does not using a pepper mean the implementation is wrong?** No. Pepper is an optional defense requiring strict secret management. Unique salts and a proper KDF with reasonable cost remain the foundational requirements.

**Question 8 — Can we display a forgotten password back to the user?** No. A properly built system does not store recoverable passwords; it must provide a secure password reset workflow.

### References to continue

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): guidance on selecting algorithms, parameters, salts, and upgrade strategies per application security practices.
- [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106): Argon2 mechanics and parameters, including Argon2id.
- Documentation for the **exact library version in use**: verify memory units, input data types, error handling, salt encoding, and legacy hash verification support.

**Roadmap completion criterion:** You can not only explain why Argon2id/bcrypt/scrypt/PBKDF2 and salts are necessary, but also **prove through configuration, benchmarks, tests, and runbooks** that the service stores, verifies, upgrades, and protects passwords safely throughout its operational lifecycle.
