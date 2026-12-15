# Argon2id: Password Hashing with Tunable Memory Cost

## 1. What Problem Does Argon2id Solve?

When an application allows password-based login, the server needs to verify the secret entered by the user **without storing the original password**. If the account database is stolen, an attacker can copy the hash values and test candidate passwords on their own machines. This is **offline password cracking**, which is not subject to the application's login attempt limits.

Fast cryptographic hash functions like SHA-256 are very useful for integrity checks, but they are unsuitable for storing `SHA256(password)` directly: an attacker can check vast numbers of candidates, especially when passwords are common or reused.

**Argon2id** is the hybrid variant of the **Argon2** family, a *password-based key derivation function* (KDF). It is designed so that each password attempt requires **significant processing time and memory**, making mass guessing—especially on parallel processing hardware—more expensive.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, Argon2id is a core solution for **storing and verifying passwords against offline guessing risks**. It works alongside random salts, password policies, hash upgrade mechanisms, and login protection layers.

> **Remember:** Argon2id **does not encrypt passwords for later decryption**. The system stores a *verifier*, then uses a library to check the password entered by the user. Argon2id does not turn a password like `123456` into a strong secret, nor does it replace MFA or rate limiting.

## 2. How Does Argon2id Differ from Argon2i and Argon2d?

Argon2 has three commonly referenced variants:

| Variant | Memory access pattern | Key property | Usage direction |
| --- | --- | --- | --- |
| **Argon2i** | Memory access following a **password-independent** pattern (*data-independent*) | Reduces the risk of information leakage via side channels related to memory access patterns | Useful in contexts requiring strict side-channel consideration |
| **Argon2d** | Memory access following a **data-dependent** pattern (*data-dependent*) | Makes certain hardware guessing accelerations harder; access patterns can leak information via side channels | Should not be the default choice for password hashing exposed to side-channel risks |
| **Argon2id** | **Combines** both access patterns | Balances resistance to certain side-channel types and hardware attack cost | **Usually preferred** for storing passwords in applications |

In Argon2id mode, the **first half of the first pass** uses data-independent memory access (like Argon2i); the remainder uses data-dependent access (like Argon2d). This combination is designed to limit certain side channels in the early phase while still making mass guessing difficult.

That **does not mean Argon2id is immune to every side channel**. Security still depends on the library, execution environment, processing time, secret key access, and other information the application exposes.

~~~mermaid
flowchart LR
    A["Password + salt + parameters"] --> B["Initialize memory region"]
    B --> C["Argon2id: initial phase uses data-independent access"]
    C --> D["Subsequent phases: data-dependent access"]
    D --> E["Derived output / password verifier"]
~~~

Argon2id is standardized in **RFC 9106**. At the application level, use a current library implementing the standard rather than writing the algorithm yourself, building custom memory structures, or trying to replicate internal processing steps.

## 3. Salt, Parameters, and Hash: Components to Store

An Argon2id hash computation depends on:

- **Password:** the user-entered secret; never store plaintext and never log it.
- **Salt:** a random byte sequence unique to each hash creation; **not a secret**, and typically stored alongside the hash.
- **Cost parameters:** memory `m`, passes `t`, and parallelism `p`.
- **Algorithm version and output length:** required for compatible verification in the future.

An illustrative **PHC string format** storage string looks like:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
~~~

Where:

| Component | Meaning |
| --- | --- |
| `argon2id` | Algorithm variant |
| `v=19` | Argon2 version, represented as decimal 19 in the format |
| `m=65536` | Requires **65,536 KiB = 64 MiB** of memory for a single computation |
| `t=3` | Three passes over the memory region (*passes*) |
| `p=1` | One logical processing stream/lane as configured by the algorithm |
| `salt-base64` | Encoded salt embedded in the string; does not need to be hidden |
| `hash-base64` | Encoded Argon2id result for storage, not the original password |

This is a **structural template**, not a valid hash to put into a database. In production, store the exact string returned by the library; do not manually assemble strings, slice them, or convert the salt yourself.

To verify, the library must read the **salt and parameters from the stored record**. If you generate a different salt and hash the user's input password, the result will generally not match even when the password is correct.

## 4. Three Key Parameters: m, t, p

### 4.1. Memory `m`

`m` is the total amount of memory requested by Argon2, usually declared in **KiB** in libraries and PHC strings. For example:

\[
m = 65\,536 \text{ KiB} = 64 \text{ MiB}.
\]

Increasing `m` makes each guess require more memory, making it harder or more expensive to deploy large numbers of parallel guesses. This is a key distinction between Argon2id and mechanisms that are primarily CPU-bound.

**Note:** `m` is the total memory of the Argon2 computation, **not memory per lane**. Do not multiply `m` by `p` to estimate memory for a single hash. However, if multiple hashes run **concurrently**, the total memory of those computations adds up along with process overhead.

### 4.2. Passes `t`

`t` (*time cost*) represents the **number of passes over the memory region**, not directly a number of milliseconds. Increasing `t` generally increases work and computation time, though the measured impact depends on CPU, RAM, memory bandwidth, `m`, and `p`.

You cannot say `t=3` means "takes three seconds." It is an algorithm parameter, not a timer.

### 4.3. Parallelism `p`

`p` is the **number of lanes** used by Argon2; depending on the library, it may map to threads supporting parallel computation. It affects how work is split and how resources are used.

Increasing `p` does not automatically make a hash "`p` times stronger" or reduce latency proportionally. The effect depends on hardware architecture, thread scheduling overhead, and memory configuration; it must be measured in practice.

### Comparison Table of Parameter Changes

| Change | Common consequence | What to measure |
| --- | --- | --- |
| Increase `m` | Increases RAM per guess; can raise latency and mass-attack cost | Peak RAM, memory bandwidth, concurrent verifications |
| Increase `t` | Increases work over the same memory region | Verification latency, CPU, throughput |
| Change `p` | Changes work splitting, lane count, and thread usage capability | CPU, actual threads, latency, and stability under many requests |

**Do not directly compare** `Argon2id t=3` with `bcrypt cost=12`: the parameters have different meanings and scales. Nor should you choose solely from a single test on a personal laptop.

## 5. Why Does Argon2id Resist Offline Guessing Better Than Fast Hashes?

Suppose an attacker obtains an account record containing the Argon2id string, salt, and cost. Salt is not secret, so the attacker can test candidate passwords with the exact salt; however, **each candidate must pay the Argon2id cost**.

~~~mermaid
flowchart TD
    A["Attacker has a copy of hash and salt"] --> B["Pick candidate password"]
    B --> C["Compute Argon2id with stored m, t, p"]
    C --> D{"Does hash match?"}
    D -->|"No"| B
    D -->|"Yes"| E["Candidate may be the right password"]
~~~

Comparing the effect of each layer:

| Control | What risk does it reduce? | What it cannot solve |
| --- | --- | --- |
| **Unique random salt** | Prevents reusing precomputed hash tables / rainbow tables across multiple records | Does not block testing candidates individually per record |
| **Argon2id with proper cost** | Increases CPU/RAM/time for each password guess | Does not eliminate guessable passwords; an attacker with time/resources can still try |
| **Long, unpredictable password** | Reduces the probability of a candidate succeeding | Does not protect the hash if stored with a weak algorithm or leaked in plaintext |
| **Secret, optional pepper** | Can prevent independent offline attempts when only the DB leaks, if properly integrated and the pepper stays secret | Does not replace salt, cost, and key management |
| **Rate limit / MFA** | Protects the online login path | Does not limit attempts against a stolen copy of the hashes |

Argon2id **does not guarantee absolute security** when a password is `123456` or when users reuse breached passwords. Check against common/leaked password lists, allow long passphrases, and support password managers and MFA where appropriate.

## 6. Choosing an Argon2id Configuration for a Real System

There is no single best parameter set for every server. Security guides such as RFC 9106 and OWASP provide reference configurations for different goals and resources; when deploying, consult current guidance and **measure on real hardware**.

Example application configuration to take into benchmarking:

~~~text
Argon2id
memory_cost = 65536 KiB   # 64 MiB
time_cost   = 3
parallelism = 1
salt_len    = 16 bytes
hash_len    = 32 bytes
~~~

This is a **test candidate**, not a claim of an "optimal level" or mandatory standard. Choosing a configuration requires considering simultaneously:

1. **Single-verification latency:** time to run the KDF under light load.
2. **End-to-end login p95/p99:** including DB lookup, validation, network, queuing, and MFA checks.
3. **Memory per attempt:** the number of KDFs running simultaneously per instance.
4. **Throughput and bursts:** request volume at peak hours, bot traffic, and when a cluster node fails.
5. **Ability to increase cost in the future:** configuration and format allowing verification of old hashes followed by safe upgrades.

### Memory Budget Example

If a configuration requires **64 MiB** per attempt, **24** concurrent attempts can use roughly:

\[
24 \times 64\text{ MiB} = 1536\text{ MiB} = 1.5\text{ GiB}.
\]

This is an **estimate of the KDF memory portion**, excluding library overhead, runtime, threads, networking, caches, and other processes. When running in a 2 GiB-capped container, this number alone shows the need for concurrency limits and budgeting for the rest. Do not infer that 24 concurrent requests are always safe on a machine with 2 GiB of RAM.

### What Should Benchmarking Do?

- Measure multiple hash creations and verifications on hardware equivalent to production, using non-sensitive test data.
- Measure **p50/p95/p99**, RAM, CPU, thread count, and queue length under increasing load.
- Test concurrent login bursts and high volumes of wrong-password requests, not just one sequential request.
- Cap the maximum number of active Argon2id operations; apply rate limits and input validation **before** spending hashing resources.
- Record library version, parameters, and measurement date as a basis for future review.

## 7. Python Practice with the `argon2-cffi` Library

The following snippet demonstrates **hashing**, **verifying**, and **detecting when a hash needs an upgrade**. The library automatically generates a random salt and returns a self-describing string suitable for storing in a `password_hash` field.

~~~python
# Install: pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.low_level import Type
from argon2.exceptions import InvalidHashError, VerificationError

# Illustrative parameters; must be benchmarked before production use.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def hash_new_password(password: str) -> str:
    # The library generates a salt using a secure random source.
    # The application stores only the returned string, never the password.
    return hasher.hash(password)


def verify_and_plan_upgrade(
    submitted_password: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, submitted_password)
    except (VerificationError, InvalidHashError):
        return False, None

    # Runs only after the password has been successfully verified.
    if hasher.check_needs_rehash(stored_hash):
        return True, hasher.hash(submitted_password)
    return True, None


example_hash = hash_new_password("mat-khau-vi-du-khong-dung-that")
valid, upgraded = verify_and_plan_upgrade(
    "mat-khau-vi-du-khong-dung-that", example_hash
)
assert valid
assert upgraded is None
~~~

In the example, `upgraded is None` because the record was just created with the active configuration. If the application has raised the cost compared to when an older hash was stored, `check_needs_rehash()` can return `True` and the function creates a new hash with a **new salt**.

**Implementation notes:**

- Never hardcode passwords in real code, logs, or APM tools. The example value above is purely illustrative.
- Do not convert hashes into another encoding or write your own string comparison. Use the library's `verify()`.
- Handle error messages on the login endpoint in a way that does not reveal whether an account exists; for corrupted hashes, record an operational error without exposing secrets.
- Never return stored hashes to the browser. The application only needs to store hashes on the server and provide the authentication result.
- If the application applies **Unicode normalization** to passwords, apply it consistently before both `hash()` and `verify()`; changing rules on existing hashes requires a compatibility plan.
- Cap input sizes at a reasonable limit to prevent massive payloads from overloading the server, while supporting long passphrases and **never silently truncating passwords**.

## 8. Using the Result in Registration and Login

### During Registration or Password Reset

1. Validate the new password against length policies, blocklists, and supported character rules.
2. Apply consistent Unicode rules if defined by the system.
3. Call `hash_new_password(password)` to generate an Argon2id string with a new salt.
4. Store that string in the database; do not store plaintext, and do not put hashes in logs.
5. When a user changes/resets a password, manage credential state and revoke sessions per policy.

### During Login

1. Check rate limits, request size, and abuse signals before the resource-intensive Argon2id step.
2. Fetch the active record and confirm the account and password method are in an allowed state.
3. Call `verify_and_plan_upgrade(password, stored_hash)`.
4. If the password is wrong, return a generic response; if right, **recheck credential state/version when issuing the session** to avoid races with password changes.
5. Proceed with MFA and policy checks before issuing a session/token.
6. If a new upgraded hash exists, perform a conditional update using the record version so you do not overwrite another password change.

~~~mermaid
sequenceDiagram
    actor U as User
    participant A as Login API
    participant D as Database
    participant K as Argon2id
    U->>A: Submit username and password over TLS
    A->>A: Rate limit, input validation
    A->>D: Fetch status and active hash
    D-->>A: PHC hash + credential version
    A->>K: verify(stored hash, submitted password)
    K-->>A: Valid / invalid
    alt Invalid
        A-->>U: Generic error message
    else Valid
        A->>D: Recheck status/version
        A->>A: MFA, risk policy
        A-->>U: Issue session if eligible
    end
~~~

Do not use a "password was valid" cache to skip verification on a **new login request**. Authenticated sessions have their own mechanisms and must support revocation when credentials change.

## 9. Upgrading Hashes When Changing Parameters

Long-term upgradability is an advantage of a hash format that embeds algorithm and parameters. As hardware or threat levels change, you can increase memory/passes while still verifying hashes created with previous configurations.

Example:

~~~text
Old hash: $argon2id$v=19$m=32768,t=2,p=1$...$...
New hash: $argon2id$v=19$m=65536,t=3,p=1$...$...
~~~

Both strings are **illustrative**, not valid hashes. Safe upgrade flow:

1. Use metadata in the old hash to **verify the password** with a supported library.
2. If the password is correct and current policy requires the new configuration, create a new hash from **the password the user just submitted**, with a new random salt.
3. Perform a compare-and-swap update: replace the hash only if the record is still the version just verified.
4. Once updated successfully, subsequent logins use the new hash; if a concurrent update occurred, do not overwrite the newer value.
5. For accounts that rarely log in, you can support old hashes during a controlled transition period or apply a policy-driven password reset flow.

Do not store plaintext passwords or enqueue them to "rehash later." It is impossible to generate a valid Argon2id hash for a password **solely from the old hash string** without the original password. Nor should **rehashing the same password** be confused with **invalidating a leaked password**: if someone else knows that secret, they can still log in unless the user changes it or the system revokes the credential.

### Why Not Automatically Lower the Work Factor?

`check_needs_rehash()` usually only detects that the old hash **differs from the current configuration**; the function itself cannot judge whether the current configuration is stronger or weaker. If a library changes its defaults or a deployment rolls back settings, rehashing could accidentally weaken records.

Manage parameters by security policy version, test before deployment, and upgrade only through **intentional** changes.

## 10. Resource Limits and Handling Untrusted Input

Argon2id is designed to consume resources. This helps resist offline guessing but also creates an abuse surface when many login requests arrive concurrently.

| Risk | Mitigation |
| --- | --- |
| Bots sending many wrong passwords | Rate limit before the KDF, monitor across multiple signals, cap active Argon2id operations |
| Many KDF requests using RAM simultaneously | Bounded worker pool, semaphore, backpressure, and per-instance RAM budget |
| Abnormal hash/metadata containing huge cost | Allow only approved algorithms, versions, and parameter ranges; never allocate unbounded resources from untrusted records |
| Non-existent user responds too fast, leaking account status | Generic response; consider balanced dummy hash/timing paired with rate limits since dummy hashes also consume resources |
| Successful login needs another rehash | Account for this in capacity planning; monitor rehash rate and latency during migration |
| Library, runtime, or configuration changes | Re-benchmark on production-equivalent environments and monitor rollout |

If using a dummy hash to reduce timing differences between existing and non-existing accounts, remember it also consumes CPU/RAM. Do not configure an excessively heavy dummy hash without rate limiting; nor can a single dummy hash eliminate every account enumeration channel.

When a node becomes overloaded, use controlled rejection/retry mechanisms rather than letting the login queue grow unboundedly. p95/p99 latency, peak RSS/RAM, CPU, and pending request count are critical operational signals.

## 11. Argon2id Compared to bcrypt, scrypt, and PBKDF2

| Algorithm | Cost tunability | Strengths | Limitations / notes |
| --- | --- | --- | --- |
| **Argon2id** | Time, **memory**, parallelism | Modern choice balancing multiple threats and supporting memory parameters | Requires RAM management and concurrency limits |
| **scrypt** | CPU/memory via `N, r, p` | Also designed to consume memory | Parameters differ from Argon2id; requires resource calculation and load testing |
| **bcrypt** | `cost` increases computation volume | Long-standing use, wide library support | Many implementations limit password input to around **72 bytes**; mainly time-tuned |
| **PBKDF2** | Iteration count with a PRF like HMAC-SHA-256 | Compatible in environments with standards or API constraints | Low memory usage; requires iteration counts updated to current recommendations |

Not every system using bcrypt/PBKDF2 is "broken." Security depends on parameters, libraries, password policies, and operations. However, when building a new application with a trusted library available, **Argon2id is typically the preferred choice**.

When migrating from bcrypt/PBKDF2/scrypt to Argon2id, store the legacy record's algorithm type explicitly so it is verified with the right mechanism, then **upgrade upon successful user login**. Avoid feeding the old hash string directly into Argon2id as if it were the original password. For legacy bcrypt, carefully inspect the **72-byte** limit and how the library handles Unicode or overly long inputs; never silently truncate passwords during conversion.

## 12. Common Misconceptions

**"Argon2id is just repeated SHA-256."** False. It is a password KDF designed with memory usage structures and more complex access mechanisms; it cannot be replaced with a hand-written SHA-256 loop.

**"Salt must be kept secret."** False. Salt can reside inside the PHC string; its job is to give each hash an independent problem, not to act as a secret key.

**"Increasing `p` from 1 to 4 means using four times the RAM."** Incorrect by definition. `m` specifies the total memory for one Argon2 execution; `p` is the lane count. It is **concurrent** executions that multiply total system memory usage.

**"Argon2id with `m=65536` always takes a fixed amount of time."** False. `m` is KiB and `t` is the pass count, while latency depends on hardware and real-world load.

**"With Argon2id alone, the password `123456` is safe."** False. Attackers usually try very common passwords first. Cost makes each attempt more expensive, but it does not make a guessable secret random.

**"Changing the configuration automatically upgrades old hashes."** False. Old hashes carry old cost metadata and are typically verified using those parameters; controlled rehashing is required.

**"Rehashing makes a previously leaked password invalid."** False if the same password is still used. The password must be changed or invalidated and affected sessions handled.

**"Argon2id allows removing login rate limits."** False. Password hashing mainly raises offline guessing costs, whereas rate limits/MFA protect the online login path.

## 13. Argon2id Deployment Checklist

- [ ] Use a reputable, maintained Argon2id library; do not implement cryptographic functions yourself.
- [ ] Store a PHC string or equivalent format containing full algorithm, version, salt, and parameters.
- [ ] Generate a new random salt every time a password hash is created, changed, or reset.
- [ ] Choose `m, t, p` after benchmarking both KDF latency and concurrent login load.
- [ ] Cap RAM/CPU per instance, concurrent KDFs, rate limits, and timeouts.
- [ ] Verify using the library API with parameters from the stored hash; do not generate a salt during verify.
- [ ] Establish a hash upgrade workflow by configuration version, rehashing only after successful verification.
- [ ] Do not cache plaintext passwords; never write passwords, hashes, or intermediate data to logs.
- [ ] Reject invalid hashes and out-of-range costs; track operational errors separately from public responses.
- [ ] Enforce a breached-password blocklist, support long passphrases, and handle Unicode consistently.
- [ ] Protect the login path with TLS, rate limits, MFA, and session management/credential revocation.
- [ ] Maintain an incident response plan for leaked password hashes, including weak or already compromised passwords.

## 14. Knowledge Self-Check

1. **What is Argon2id's goal when hashing passwords?** Making password guesses consume time and memory to reduce offline guessing advantages, while supporting verification without storing the original password.
2. **How does Argon2id differ from Argon2i and Argon2d?** It combines data-independent memory access in the initial phase with data-dependent access in the remainder.
3. **What do the three parameters `m, t, p` represent respectively?** Memory, number of passes, and parallelism; `t` is not seconds, and `m` is usually in KiB.
4. **Why do two accounts with the same password still have different hashes?** Each hash creation uses its own random salt.
5. **Which salt should the library use when verifying?** The salt and parameters from the stored hash record, not a newly generated salt.
6. **Approximately how much memory for the KDF portion do 24 concurrent Argon2id runs at 64 MiB each require?** About 1.5 GiB, excluding overhead.
7. **Why call `check_needs_rehash()` after a successful verify?** To detect that the hash was created with a configuration different from the current policy, then perform a controlled upgrade without storing the original password.
8. **If a password was leaked, is merely increasing Argon2id memory and rehashing enough?** No. The old secret remains valid unless changed or invalidated.

**Key takeaway:** Argon2id is a **password KDF with tunable memory, passes, and parallelism** that increases the cost of offline password guessing. Using it safely requires random salts, load-benchmarked configurations, standard verification APIs, a hash upgrade plan, and login-flow defenses beyond the hashing algorithm itself.
