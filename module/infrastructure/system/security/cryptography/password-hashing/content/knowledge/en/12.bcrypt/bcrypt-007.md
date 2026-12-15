# When to Use bcrypt?

**Chapter:** bcrypt  
**Topic:** When to Use bcrypt  
**Module scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords securely against offline guessing, distinguishing password hashing from ordinary encryption, choosing among Argon2id/bcrypt/scrypt/PBKDF2, salting, setting work factors, upgrading hashes, and protecting the login flow.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **when bcrypt is appropriate**, especially for systems already running bcrypt, needing hash-format compatibility, or facing library constraints.
2. Distinguish bcrypt's properties from **Argon2id, scrypt, and PBKDF2**, avoiding the extremes of "bcrypt is always best" or "bcrypt is obsolete and must be ripped out immediately."
3. Understand the **exponential work factor**, unique salts, and the **72-byte** input limit in many bcrypt implementations.
4. Write safe hash/verify code using a bcrypt library while identifying what sample code leaves out.
5. Design a roadmap to **verify legacy hashes and gradually upgrade to Argon2id** without disrupting logins or silently altering password semantics.
6. Evaluate CPU costs, login throughput, brute-force defenses, and service overload risks.

## 1. What Role Does bcrypt Play in Password Storage?

**bcrypt** is a salted password-hashing/key-derivation algorithm with an adjustable cost parameter. Built on Blowfish's key setup schedule, bcrypt intentionally makes each password check resource-intensive to slow down bulk guessing compared to general-purpose cryptographic hashes such as raw SHA-256.

During registration or password changes, the application passes the password to a bcrypt library, which returns a verification string for database storage. At login, the application uses the **`verify`/`checkpw` API** to test the candidate against the stored bcrypt hash string. You neither need nor have the ability to "decrypt a bcrypt hash" to recover the original password.

The core challenge of password hashing is that an attacker can **copy hashes from a database** and test guesses offline, bypassing API rate limits. bcrypt raises the cost **per guess** compared to raw SHA-256, yet it does not make weak passwords unguessable and lacks the **memory-hard** properties of Argon2id or scrypt.

**Practical selection rule:** for new systems with solid algorithm and library support, **Argon2id is generally preferred**; for existing systems already running bcrypt properly, bcrypt can remain an operational choice while managing compatibility, risk, and incremental upgrades.

## 2. When Should You Continue Using bcrypt?

No single answer fits every application. Look at current storage state, operational capability, compatibility requirements, and threat model.

| Scenario | Is bcrypt suitable? | Priority action |
| --- | --- | --- |
| **Existing service already stores bcrypt hashes** with unique salts, tracked cost, and a maintained library | **Can continue** while planning an upgrade | Maintain strict format verification, benchmark cost, and schedule rehashing |
| **New system** supporting Argon2id with reasonable RAM budget | Usually **not the best default** | Use Argon2id, benchmark `m/t/p`, and cap concurrent KDFs |
| Platform only offers a trustworthy bcrypt implementation without Argon2id/scrypt | **Can be a pragmatic choice** | Benchmark cost, test 72-byte handling, schedule adoption of a stronger KDF |
| Application must verify existing bcrypt hashes while moving to a new platform | **Yes, for the legacy verify path** | Dispatch by hash format; issue new hashes using the current preferred algorithm |
| Deployment rules require an approved/validated KDF under a specific standard | **Check requirements**; never assume bcrypt qualifies | Consider PBKDF2-HMAC or another compliant validated implementation |
| Must support long Unicode passphrases while bcrypt enforces a 72-byte cap | **Use caution** | Prefer Argon2id; never silently truncate passwords |
| Need memory-bound guessing cost to penalize parallel hardware | bcrypt is **not optimal for this goal** | Consider Argon2id or scrypt |
| Risk of high login request volume exhausting resources | bcrypt still requires load controls | Rate limits, bounded KDF queues, MFA/passkeys, and monitoring |

### Case 1 — Legacy system already running bcrypt

An application with millions of bcrypt-hashed accounts does not need to force every user to reset passwords overnight just to move to Argon2id. bcrypt can keep **verifying legacy hashes**; when users log in successfully, the application can generate a new Argon2id hash.

This lowers abrupt migration costs, preserves UX for active users, and maintains the principle of **never recovering plaintext passwords from hashes**. Even so, you must audit versions, work factors, long inputs, password pre-processing, and legacy limits.

### Case 2 — Platform or library constraints

If a runtime or environment only provides a reliable bcrypt library, using it is far better than hand-rolling Argon2 or looping SHA-256 to invent a "custom algorithm." The prerequisites are a maintained library, a properly chosen cost, random salts, and transparent handling of the 72-byte/Unicode boundaries.

This **does not mean** platform limits should remain forever. Put Argon2id support on the engineering roadmap when feasible.

### Case 3 — Compatibility with other systems or services

Because bcrypt has a long history across authentication frameworks, partner or legacy services may still rely on it. During integration or migration, verify that libraries agree on **prefix/version**, input length, encoding, and cost. Never assume two libraries named "bcrypt" behave identically on legacy data or inputs exceeding 72 bytes.

## 3. When to Choose Argon2id, scrypt, or PBKDF2?

| Algorithm | How cost is created | Considerations | Typical role |
| --- | --- | --- | --- |
| **Argon2id** | Memory, time, and parallelism: `m/t/p` | Uses significant RAM; requires benchmarking and concurrency bounds | Preferred for many new password-storage systems |
| **scrypt** | Memory and CPU: `N/r/p` | Requires tuning memory, parameters, and library selection | Memory-hard fallback when Argon2id is unavailable |
| **bcrypt** | Base-2 exponential cost, mostly CPU | Many implementations cap at 72 bytes; lacks modern memory-hardness | Legacy, compatibility, constrained environments |
| **PBKDF2-HMAC** | HMAC iteration count | Not memory-hard; iterations drive CPU cost | Compatibility or specific compliance standards |
| **Direct SHA-256** | Very fast, no password work factor | Cheap offline guessing | **Never use alone for password storage** |

Never compare `bcrypt cost=12`, `Argon2id time_cost=3`, and `PBKDF2 iterations=600000` by their raw numbers. Their cost models differ; both cracking resistance and verification latency must be evaluated per algorithm on real hardware.

**Salts** ensure two accounts with the same password yield different verifiers and curb precomputed tables; **work factors** make each attempt costly. Both are required regardless of whether you choose bcrypt, Argon2id, scrypt, or PBKDF2.

## 4. bcrypt Work Factor: Why Does Cost Grow So Quickly?

In bcrypt, the tuning parameter is commonly called **cost**, **work factor**, or `rounds`. In standard usage, core work scales roughly as `2^cost`; raising cost by 1 approximately **doubles** the work, rather than adding a single loop iteration.

The table below shows **theoretical scaling of the core workload**, not timing benchmarks on specific hardware:

| bcrypt cost | Value of `2^cost` | Relative to cost 10 |
| ---: | ---: | ---: |
| 10 | 1,024 | 1× |
| 11 | 2,048 | 2× |
| 12 | 4,096 | 4× |
| 13 | 8,192 | 8× |
| 14 | 16,384 | 16× |

Raising cost from 12 to 14 roughly quadruples core work, yet **actual measured latency does not necessarily quadruple** due to overhead, CPU behavior, load, and implementation details.

### Choosing an appropriate cost

1. Identify the exact algorithm/library deployed in production, including version and CPU architecture.
2. Take baseline starting costs from current professional guidance, **never treating one fixed number** as right for every hardware profile.
3. Benchmark hashing and verification with **synthetic** passwords, measuring p50/p95/p99, CPU, and throughput under concurrency.
4. Test aggregate load across registration, login, password changes, resets, and hash upgrades running together.
5. Configure **concurrent KDF limits** and backpressure so bursts of invalid logins do not choke the system.
6. Record cost inside stored verifiers, preserve legacy verification, and plan periodic upgrades over time.

bcrypt consumes significant CPU yet **does not enforce a large configurable RAM footprint** like Argon2id/scrypt. Consequently, observing "how many milliseconds one verify takes on the server CPU" does not imply an attacker with GPUs/ASICs faces that exact same slowdown ratio.

## 5. What Does a bcrypt Hash Format Contain?

A bcrypt hash string typically looks like:

```text
$2b$12$<22 encoded salt chars><31 encoded digest chars>
│   │       │                       │
│   │       └─ unique salt          └─ bcrypt output
│   └─ cost = 12 (illustrative)
└─ bcrypt version/prefix
```

A standard encoded hash is **60 ASCII characters** long, regardless of how many characters the password had. This is a format for **storage and verification**, not an encrypted password that can be decrypted.

Prefixes like `$2a$`, `$2b$`, and `$2y$` can appear in legacy records or different ecosystems; support and compatibility must be verified for the specific library. Never rewrite a prefix via string editing and consider the record upgraded.

**Never extract the salt manually and invoke SHA-256/Blowfish by hand**, and never compare two newly created hash strings with `==` to test password equality. Because each hash normally receives a fresh salt, two hashes of the same password will differ. Always call the library's `checkpw`/verify API.

## 6. The 72-Byte Limit: The Most Critical Decision Factor

Many bcrypt implementations use only the **first 72 bytes** of input, and some newer libraries **reject** passwords longer than 72 bytes instead of silently truncating. Policy must reflect the **exact behavior of the running version**, not general assumptions.

ASCII example:

```text
P1 = "A" repeated 72 times + "alpha"
P2 = "A" repeated 72 times + "beta"
```

If an older implementation silently inspects only the first 72 bytes, these two differing passwords can produce the **same verify result against a single bcrypt hash**. Users believe the entire long password is protected while bytes past 72 do not participate in verification.

### 72 bytes does not mean 72 characters

| Input | Code points | UTF-8 bytes | Relation to 72-byte threshold |
| --- | ---: | ---: | --- |
| 72 `A` letters | 72 | 72 | At threshold |
| 73 `A` letters | 73 | 73 | Over threshold |
| 36 precomposed `á` letters | 36 | 72 | At threshold |
| 37 precomposed `á` letters | 37 | 74 | Over threshold |
| 18 `🔒` emoji | 18 | 72 | At threshold |
| 19 `🔒` emoji | 19 | 76 | Over threshold |

Unicode data can have multiple normalization forms. For example, an accented letter can be a **single precomposed code point** or a **base letter plus combining mark**; visually identical strings can have different byte counts. Normalization policies (if any) must match between hash creation and verification, with a compatibility plan for legacy accounts.

**Never work around this by truncating to 72 bytes and reporting success.** That alters the secret the user believes they set. If a bcrypt library cannot support long passwords/passphrases required by product policy, the preferred solution is adopting a password KDF without bcrypt's cap, such as Argon2id.

### Issues with policies permitting long passphrases

Modern authentication guidance calls for supporting long passwords, including accepting **at least 64 characters** under NIST SP 800-63B. Because Unicode code points can take multiple bytes, a system with a hard 72-byte cap **cannot automatically claim to support every 64-character Unicode password**.

When bcrypt must remain in an existing system, publish the exact real limit, test clients thoroughly, and maintain a path to resolve incompatibilities. For new systems supporting long Unicode passphrases, Argon2id is usually simpler and better suited.

### bcrypt and input pre-processing

Some systems apply **pre-hashing** before bcrypt to bypass the byte cap; done wrong, this introduces cryptographic or compatibility bugs. For instance, passing a **raw binary digest** into a bcrypt implementation with special `NUL`-byte handling, or appending a pepper via ad-hoc concatenation, can break password semantics.

Never improvise `bcrypt(SHA256(password))` and assume it is safe. If pre-hashing is mandatory in a system locked to bcrypt, use a **vetted design and input-encoding scheme**, consider keyed HMAC with an off-DB pepper where appropriate, apply clear versioning, test byte/NUL edge cases, and design migration. For new projects, avoid extra transformation layers by choosing an appropriate KDF from the start.

## 7. Python Example: Creating and Verifying a bcrypt Hash

This example demonstrates Python's `bcrypt` library. `rounds=12` is purely an **educational value**; benchmark and check current guidance for real use. The snippet explicitly **rejects** passwords over 72 UTF-8 bytes on new creation; this limit does not suit every password policy, so if your product needs longer passwords, prefer Argon2id.

```python
# python -m pip install bcrypt
import bcrypt

EXAMPLE_COST = 12
BCRYPT_MAX_BYTES = 72

def _encode_new_password(value: str) -> bytes:
    if not isinstance(value, str):
        raise ValueError("Invalid password")

    # Unicode normalization, minimum length, breached-password checks, etc.
    # must be applied consistently at the application layer.
    password_bytes = value.encode("utf-8")

    if len(password_bytes) > BCRYPT_MAX_BYTES:
        raise ValueError("Password exceeds bcrypt's byte limit")

    return password_bytes

def hash_new_password(password: str) -> str:
    raw = _encode_new_password(password)

    # gensalt generates a random salt; hashpw returns the encoded hash
    # with prefix, cost, and salt. Never store plaintext passwords.
    encoded = bcrypt.hashpw(
        raw,
        bcrypt.gensalt(rounds=EXAMPLE_COST),
    )
    return encoded.decode("ascii")

def verify_password(password: str, stored_hash: str) -> bool:
    try:
        raw = _encode_new_password(password)
        encoded = stored_hash.encode("ascii")
        return bcrypt.checkpw(raw, encoded)
    except (ValueError, TypeError, UnicodeEncodeError):
        return False
```

**Important limitations of the example:**

- `verify_password` enforces a policy **rejecting inputs over 72 bytes**. It fits **new records** created by `hash_new_password` under this policy, and is **not sufficient as a verifier for all legacy records**: older systems may have silently truncated, used different pre-processing, or used libraries with differing behavior.
- Never `trim()` whitespace, alter casing, or normalize Unicode in one path without matching all others. If applying Unicode normalization, tie the rule to a version so legacy records verify properly.
- Do not accept longer passwords merely because a library "happened not to error." Verify whether the **entire input** was actually checked.
- Return a generic login error on wrong passwords; operations should distinguish corrupted hashes or misconfigurations for alerting rather than treating every system failure as "user typed wrong password."
- The snippet omits rate limiting, MFA, TLS, session handling, anti-enumeration, reset tokens, DB protection, and secret manager integration.
- Never log passwords, password bytes, tokens, or hashes in ways that increase exposure.

### Verifying unique salts

```python
pwd = "synthetic-test-password"

first = hash_new_password(pwd)
second = hash_new_password(pwd)

assert first != second        # Unique random salt per creation
assert verify_password(pwd, first)
assert verify_password(pwd, second)
assert not verify_password("wrong-password", first)
```

This is a small sanity check on library behavior; it does not replace load testing or brute-force defense testing.

## 8. Estimating Cost via Benchmarks, Not Guesswork

When choosing a bcrypt cost, measure hash creation and verification times in a production-like environment. Minimal benchmark example:

```python
import statistics
import time
import bcrypt

test_bytes = b"synthetic-benchmark-password"
samples_ms = []

for _ in range(25):
    encoded = bcrypt.hashpw(test_bytes, bcrypt.gensalt(rounds=12))
    start = time.perf_counter()
    assert bcrypt.checkpw(test_bytes, encoded)
    samples_ms.append((time.perf_counter() - start) * 1000)

print("Median verify (ms):", statistics.median(samples_ms))
print("Max sample (ms):", max(samples_ms))
```

This snippet measures sequential verification, not concurrent load. Separately measure hash creation, p95/p99 verification in the real application, CPU usage, and concurrency limits. Results on a developer laptop do not represent full production environments.

A deployment decision table can look like this; **do not fill measured columns with fabricated numbers**:

| Parameter | p50 verify (ms) | p95 verify (ms) | CPU under concurrency | Verification throughput | Conclusion |
| --- | --- | --- | --- | --- | --- |
| bcrypt cost = config A | *Measure* | *Measure* | *Measure* | *Measure* | Evaluate |
| bcrypt cost = config B | *Measure* | *Measure* | *Measure* | *Measure* | Evaluate |
| Argon2id m/t/p = config C | *Measure* | *Measure* | *Measure* | *Measure* | Evaluate |

Never crank cost up until a single verification takes seconds. When verification is overly heavy, legitimate users face delays and attackers can exhaust CPU with invalid requests. Aim for **high offline guessing expense within a reasonable online serving budget**.

## 9. Decision Workflow for Adopting bcrypt in a Real System

An engineering team can follow this decision flow:

```mermaid
flowchart TD
    A["Choose password KDF"] --> B{"New project supports Argon2id?"}
    B -->|Yes| C["Prefer Argon2id, benchmark m/t/p"]
    B -->|No| D{"Maintained and tested bcrypt available?"}
    D -->|No| E["Evaluate scrypt/PBKDF2 and platform constraints"]
    D -->|Yes| F{"Can password policy exceed 72 bytes?"}
    F -->|Yes| G["Prefer another KDF or a vetted design"]
    F -->|No| H["Validate cost, salt, compatibility, and load test"]
    H --> I["Protect login, prepare upgrade roadmap"]
    C --> I
    G --> I
    E --> I
```

This is a decision-aid diagram, **not an automatic security certification**. Whichever branch you take, verify compliance obligations, offline guessing risks, user characteristics, and operational reality.

### Checklist before approving continued bcrypt use

1. Library and version are tested, with an update/maintenance plan.
2. Stored records contain **unique random salts** and sufficient metadata to verify the exact version/cost.
3. Cost is chosen via security guidance and benchmarks, not defaulted from a dev laptop.
4. Tested the **72-byte** boundary, Unicode, NUL bytes (if legacy data exists), and all client behaviors.
5. New hashes never **silently truncate** or normalize differently from verification.
6. Rate limiting, automation detection, MFA/passkeys, and password-reset protections are designed.
7. CPU/concurrency caps, bounded queues, latency observability, and DoS mitigation are in place.
8. A policy exists to **upgrade old hashes** and verify legacy records prior to replacement.
9. Plaintext passwords, hashes, tokens, or peppers are never casually logged.
10. If using a pepper, the secret is managed **outside the DB** with strict access control and rotation planning.

## 10. Upgrading bcrypt to Argon2id on Login

Password hashes are not two-way encrypted data; an application **cannot decrypt a bcrypt hash** to convert it to an Argon2id hash of the old password without the original password. Safe upgrades occur when the user supplies a valid password during login.

Workflow:

1. Read the stored hash and identify the algorithm/version from supported formats.
2. Verify the password using the **exact rules applied when the old hash was created**, including encoding, pre-processing/pepper, byte limit, and library version.
3. Once valid, enforce additional authentication policies (MFA or risk evaluation) before issuing a session.
4. If the record still uses bcrypt or outdated cost parameters, compute a **new Argon2id hash from the just-verified password** using a fresh salt and current settings.
5. Update the DB **conditioned on the stored hash still matching the old hash** to prevent overwriting a concurrent password change/reset.
6. Track migrated account counts and define a plan for inactive accounts.

```mermaid
flowchart TD
    A["User logs in"] --> B["Read hash and metadata"]
    B --> C{"Hash format?"}
    C -->|legacy bcrypt| D["Verify under legacy bcrypt policy"]
    C -->|current Argon2id| E["Verify Argon2id"]
    D --> F{"Verification succeeded?"}
    E --> F
    F -->|No| G["Generic rejection; record failure"]
    F -->|Yes| H{"Upgrade needed?"}
    H -->|No| I["Proceed to MFA checks and issue session"]
    H -->|Yes| J["Create new Argon2id hash from verified password"]
    J --> K["Compare-and-swap DB; handle races"]
    K --> I
```

### A subtle trap: legacy bcrypt accounts that truncated at 72 bytes

If a record was created by a library that **silently dropped bytes past byte 72**, a "successful" verify may prove only that the **first 72 bytes match**; trailing characters entered by the user might differ from the original password. Consequently, immediately rehashing the entire candidate into Argon2id could accidentally establish a new password.

When such data is detected or suspected, apply a **dedicated migration policy**: assess scope, require users to reset their password via trusted recovery or strong step-up verification, and never assume bytes past 72 were verified. Never fix this by passing the truncated password into Argon2id, as that locks in a weaker secret.

### Migration pseudocode example

```text
login(user, password):
    record = get_password_verifier(user)

    if record.scheme == "bcrypt-legacy":
        result = verify_using_exact_legacy_policy(password, record)
        if not result:
            reject_login()

        if record.may_have_silent_truncation:
            require_safe_password_replacement_flow()
            # Do not claim suffixes >72 bytes were verified.
        else:
            replacement = argon2id_hash(password, new_random_salt)
            compare_and_swap_hash(record.original_hash, replacement)

    elif record.scheme == "argon2id":
        require(argon2id_verify(record, password))
        if parameters_are_stale(record):
            compare_and_swap_hash(
                record.original_hash,
                argon2id_hash(password, new_random_salt)
            )
    else:
        reject_unsupported_verifier()

    complete_mfa_and_session_controls()
```

This is a **logical model**, not runnable code. Migration and legacy risk handling must be tailored to your library and dataset; never leave a "legacy" path overly permissive for unrecognized formats.

## 11. bcrypt Cost and Protecting the Login Endpoint

Because bcrypt imposes a CPU work factor, unthrottled bursts of thousands of failed login requests can consume significant auth-service CPU. Password KDFs raise guessing cost, yet **do not replace** online brute-force defenses.

Defensive layers to combine:

- **Multi-dimensional rate limiting** by account, IP/source, device/session, and automation signals; avoid permanent account lockouts after only a few bad attempts.
- **Bounded concurrent bcrypt/Argon2id executions** so request spikes cannot exhaust resources; queues should be bounded.
- **MFA or passkeys** to limit risk when a valid password was leaked elsewhere; password hashing alone does not stop credential stuffing.
- **Generic error messages** that do not reveal account existence in responses; evaluate timing differences alongside verification CPU budgets to avoid opening DoS vectors.
- **Protect every authentication path**, including mobile APIs, password changes, resets, recovery codes, and session issuance.
- **Cap request body and password input sizes** before KDF execution, while still supporting long passphrases under published policy.
- **Monitor p95/p99 latency, CPU, timeouts, rate limits, and anomalous logins**; never write passwords to logs.

If the database is copied, adversaries guess passwords **offline** on their own machines, where none of the online request limits apply. Password unpredictability, salt, and stored bcrypt cost determine guessing expense in that scenario.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using direct SHA-256 because "bcrypt is too slow" | Each offline guess is very cheap | Use a password KDF, benchmark it, and throttle load |
| Picking bcrypt out of habit for every new system | Misses memory-hard KDFs and inherits the 72-byte limit | Evaluate Argon2id/scrypt first |
| Storing a static shared salt | Facilitates precomputation reuse and exposes duplicate passwords | Let the library generate unique random salts |
| Truncating input to 72 bytes before hashing | Remainder of password is silently ignored | Reject transparently or adopt a KDF supporting full input |
| Counting 72 "characters" instead of 72 bytes | Unicode passwords may be handled inconsistently | Check UTF-8 byte length per policy |
| Assuming all bcrypt versions handle long input identically | Verification errors or changed legacy password semantics | Test each library/version; plan legacy compatibility |
| Encrypting passwords reversibly for "future upgrades" | Exposes plaintext passwords if the encryption key leaks | Use one-way hashing and upgrade after valid verify |
| Raising cost repeatedly without load testing | CPU saturation, slow logins, higher DoS risk | Benchmark p95/p99 and cap concurrency |
| Manually editing hash prefixes from `2a` to `2b` | No guarantee of compatibility or algorithm upgrade | Use proper verify APIs and rehash when needed |
| Treating a truncated legacy verify as proving >72-byte input | May migrate an unverified suffix into Argon2id | Use controlled reset/step-up flows |
| Protecting only the web login form | Mobile APIs or reset endpoints can be brute-forced unchecked | Enforce controls across all auth paths |
| Logging plaintext passwords or hashes during debug | Widens credential exposure surface | Minimal event logging; strip all secrets |

## 13. Pre-Production Testing Checklist for bcrypt

| Scenario | Expected outcome |
| --- | --- |
| Hash the same password twice | Two different strings due to unique salts; both verify successfully |
| Correct password / wrong password | `checkpw` API returns exact result without leaking sensitive details |
| Exactly 72-byte ASCII password | Processed completely per example policy |
| 73-byte ASCII password | Explicitly rejected on creation; never silently truncated |
| Unicode password with 36 or 37 NFC `á` letters | Accurate UTF-8 byte counting; verifies 72 vs. 74 byte boundary |
| Two strings differing only after byte 72 | Never claim full input was verified if library truncates suffixes |
| Legacy prefix/cost hashes | Verified properly or unsupported cases handled cleanly |
| Malformed hash | No session issued; emits proper operational error signal |
| Registration / password change / reset | Consistent input handling and current cost policy |
| Recovering legacy long-bcrypt accounts | Users not locked out unexpectedly by new >72-byte rejections |
| Rehashing bcrypt to Argon2id | Occurs only after valid verify; legacy truncation handled explicitly |
| Two concurrent hash updates | Compare-and-swap prevents overwriting a recent password change |
| Burst of concurrent bad logins | CPU/concurrency and queues stay within budget; rate limiting triggers |
| Simulated bcrypt DB dump | Security team assesses offline guessing cost without relying on API rate limits |
| Log and trace audit | Zero plaintext passwords, tokens, peppers, or sensitive intermediates |

Generate **legacy hash fixtures** from synthetic test data to test compatibility after library upgrades. Never use real user passwords as test fixtures.

## 14. Case Study Exercises

A commercial application has stored bcrypt hashes for years. Its authentication service is being rewritten, planning to adopt Argon2id for new accounts. Engineering discovers the old library sometimes truncated passwords beyond 72 bytes, whereas the new library rejects them.

**Question 1.** Should the team convert all legacy bcrypt hashes to Argon2id via a single DB update script?

**Suggested answer:** No. bcrypt hashes do not contain recoverable plaintext passwords. Verify passwords under legacy rules and rehash from the verified input; legacy cases that may have truncated suffixes require a safe password reset flow.

**Question 2.** If two users share the same password yet have different bcrypt hashes, is that abnormal?

**Suggested answer:** No. Unique random salts generated on each hash creation make the verifiers differ.

**Question 3.** If logins slow down when cost is increased while still using bcrypt, should the team drop cost to the lowest setting to boost throughput?

**Suggested answer:** No. Benchmark, cap concurrent KDFs, scale infrastructure, enforce rate limits, and schedule migration to an appropriate KDF. Lowering cost recklessly raises offline guessing risk.

**Question 4.** Why can a 50-character Unicode passphrase exceed bcrypt's 72-byte limit?

**Suggested answer:** Each Unicode code point can occupy multiple UTF-8 bytes. Many bcrypt implementations enforce the limit on **input bytes**, not visible character count.

**Question 5.** After a user logs in successfully against a legacy bcrypt hash using a 90-byte password, can the app immediately treat all 90 bytes as verified and rehash into Argon2id?

**Suggested answer:** If the legacy library may have truncated at byte 72, verification only proves the processed prefix matched. Check the legacy policy and consider requiring a password reset or additional verification before migrating.

**Question 6.** Does strong bcrypt replace protecting password-reset tokens and login sessions?

**Suggested answer:** No. Stored hashes are only one piece; reset tokens must be random, single-use, and short-lived, sessions must be properly managed/revoked, and endpoints need rate limiting/MFA.

## 15. Self-Check Questions

**1. Is bcrypt still suitable for every new project?**  
Do not default to it. When reliable Argon2id and sufficient resources exist, Argon2id is usually preferred. bcrypt remains useful for legacy compatibility and certain platform constraints.

**2. What does increasing bcrypt cost from 12 to 13 mean?**  
Core computational work roughly doubles; actual timing must still be measured on target deployment hardware.

**3. Is a bcrypt salt secret and must it be stored outside the DB?**  
No. Unique random salts live inside the encoded hash string. A pepper, if used, is the separate secret managed outside the DB.

**4. Why not replace bcrypt with direct SHA-256 to speed up logins?**  
Fast hashes make offline guessing dramatically cheaper if the DB leaks. Password KDFs are designed to make every candidate costly.

**5. Are 72 bytes and 72 characters the same?**  
No. Under UTF-8, many Unicode characters use multiple bytes. Validate by byte length and exact library behavior.

**6. Can you compare two newly generated bcrypt hashes to check if passwords match?**  
No. Random salts produce different outputs. Call the verify API against the stored hash.

**7. Does switching from bcrypt to Argon2id require knowing the original password?**  
It requires a valid password just entered and verified by the user, or a **new** password set through a trusted reset flow. You cannot decrypt an old hash to recover the original password.

**8. Does a high bcrypt cost eliminate the need for rate limiting?**  
No. A KDF only makes each check resource-intensive; online brute force still demands rate limiting, monitoring, MFA/passkeys, and DoS protection.

## Core Takeaway

**bcrypt is best suited when maintaining and verifying passwords in an existing bcrypt-based system, or when platform constraints preclude a better KDF.** For new systems, **Argon2id** is generally preferred for its memory-hard design. When using bcrypt, benchmark cost, generate unique random salts, address the **72-byte** limit transparently, test Unicode and legacy libraries, protect all login paths, and build a hash-upgrade roadmap. Neither a work factor nor a single algorithm replaces unpredictable passwords and layered authentication defenses.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — when to use bcrypt, 72-byte limit, alternative algorithms, salts, peppers, and work factors.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — authentication policies, brute-force defenses, and sensitive flows.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — principles for password verifiers, password length, and authentication requirements.
- [Python bcrypt documentation (PyPI)](https://pypi.org/project/bcrypt/) — API, version support, and input-password handling behavior.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id characteristics for comparison and upgrade design.
