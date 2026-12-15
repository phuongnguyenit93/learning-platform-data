# Argon2 Parameters

**Argon2** is a family of *password-based key derivation functions* (password KDFs) capable of tuning both **computational cost** and **working memory**. Unlike fast hashes applied directly such as SHA-256, Argon2 is designed so that every attempt to test a candidate password incurs resource costs. This is especially important when an adversary steals the salt and password hash table and performs **offline guessing**, bypassing the login endpoint.

This lesson belongs to the **Argon2** chapter of module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. The focus is understanding the meaning and selection of **Argon2 parameters**, recognizing differences between Argon2id/Argon2i/Argon2d, storing sufficient metadata to verify and upgrade hashes, and controlling the impact on service latency and RAM. These concepts complement unique salts, unpredictable passwords, pepper management (if any), and full login-flow protection. Password hashing serves **candidate verification**, not encryption for later decryption to retrieve the password.

## 1. What Work Does One Argon2 Invocation Perform?

Conceptually, the result is computed as:

\[
\mathrm{tag}=\mathrm{Argon2}(\mathrm{password},\mathrm{salt},m,t,p,
                            \mathrm{type},\mathrm{version},\mathrm{tagLen},\ldots)
\]

Where `tag` is the output used to check the password; the resource-tuning parameters are not secret. Argon2 allocates and processes blocks in a working memory region so that computing with **less RAM** incurs additional cost according to the algorithm's design model. Legitimate users perform a few verifications; an adversary trying to test millions of candidates must pay the corresponding cost for each attempt.

```mermaid
flowchart LR
    A["Candidate password"] --> K["Argon2id"]
    B["Unique salt"] --> K
    C["m, t, p, version"] --> K
    K --> D["Hash / tag output"]
    D --> E{"Verify against stored record"}
    E -->|Match| F["Proceed with login checks"]
    E -->|Mismatch| G["Reject candidate"]
```

**Salt** must be randomly and uniquely generated for **every hash record** via a CSPRNG; it is typically stored publicly alongside the result. On login, the library must use the **stored salt and parameters**, not generate a new salt to verify an existing record.

The three main tuning knobs of Argon2 are **`m` (memory cost), `t` (time cost), and `p` (parallelism)**. These are not three interchangeable scales: increasing each parameter changes attack cost and service load in different ways.

## 2. Parameter Reference Table

| Parameter | Common API name | Unit / meaning | Caution |
| --- | --- | --- | --- |
| **`m`** | `memory_cost` | Typically **KiB**; **total** working memory size for one hash computation | Do not confuse KiB with bytes or MiB; do not multiply by `p` yourself |
| **`t`** | `time_cost` | Number of **passes** over memory, an integer | Not seconds; the same `t` has different latency on different hardware |
| **`p`** | `parallelism` | Number of logical **lanes** of the algorithm | Affects computation layout and CPU utilization; not synonymous with concurrent login requests |
| **Variant** | `type` | `Argon2id`, `Argon2i`, or `Argon2d` | For standard password hashing, prefer **Argon2id** |
| **Version** | `version` / `v` | Format/algorithm version, e.g. `v=19` | Keep for verifying legacy records; do not confuse with `t` |
| **Salt length** | `salt_len` | Number of random salt bytes when creating a record | Salt is stored with the hash; not extra entropy added to the password |
| **Tag length** | `hash_len` | Number of hash output bytes | Do not use increasing tag length as a substitute for increasing `m` or `t` |

Some libraries expose advanced options such as `secret` and `associated_data`. Use them only when the application and library documentation support a specific security design; do not treat these fields as a shortcut to roll your own pepper via string concatenation.

## 3. `m` — Memory Cost: Memory per Hash Operation

The parameter `m` determines the amount of working memory Argon2 uses. In many APIs, notably `argon2-cffi`, `memory_cost` is measured in **KiB** (*kibibytes*):

\[
1\ \mathrm{MiB}=1024\ \mathrm{KiB}.
\]

| `memory_cost` (KiB) | Equivalent capacity |
| ---: | ---: |
| `16_384` | 16 MiB |
| `32_768` | 32 MiB |
| `65_536` | 64 MiB |
| `131_072` | 128 MiB |

For example, setting `memory_cost=65536` means roughly **64 MiB** of working memory for **one computation**, not 65,536 MiB and not 64 MiB per lane. With `p > 1`, the lanes coordinate work across the total memory allocated for that single run.

Argon2 enforces technical constraints between memory and lane count (such as requiring enough capacity for blocks across `p` lanes). Implementations must enforce **valid parameter sets** according to the library/version used; do not choose tiny values and ignore configuration errors. Certain details such as internally rounding usable capacity to align with lane count may depend on the Argon2 specification.

### Why Does Increasing `m` Help?

- Each candidate requires a larger memory region, so GPUs/ASICs or clusters with finite memory can be constrained in how many attempts run concurrently.
- Accessing many blocks can consume memory bandwidth and memory latency; having many compute cores alone does not guarantee proportional throughput scaling.
- Under certain strategies, trying to use less memory forces an adversary to recompute intermediate data. This is the core idea of **memory hardness**.

However, **there is no guarantee that "doubling `m` doubles security."** Impact also depends on the variant, `t`, `p`, RAM/VRAM bandwidth, and the adversary's optimization strategy. At the same time, the legitimate verification server must allocate RAM for every request.

## 4. `t` — Time Cost: Number of Passes, Not Seconds

`time_cost` is usually the **number of passes** over working memory. Increasing `t` makes the algorithm perform more work and typically increases the time to compute a record, though not necessarily linearly in every environment.

Example:

```text
Argon2id(m=65536 KiB, t=2, p=1)
Argon2id(m=65536 KiB, t=3, p=1)
```

Both configurations request about 64 MiB of working memory, but `t=3` performs one extra pass compared to `t=2`. **`t=3` does not mean three seconds.** The exact same parameter set can exhibit vastly different latencies across a developer laptop, a shared-CPU server, and a GPU.

Increasing `t` can be a way to raise computational cost when RAM is already near the server's budget. Yet `t` does not create a larger memory footprint. Choosing `m` and `t` should rely on risk assessment, recommended configurations, measurements on real infrastructure, and operational constraints.

**Note on comparing configurations:** do not multiply `m × t` and treat that product as an exact "security score." Time–memory trade-off attacks, parallelism, and device characteristics can give two configurations with the same product different attack costs.

## 5. `p` — Parallelism: Lanes Within **One** Argon2 Execution

Argon2 organizes memory into **lanes**; `parallelism` specifies the number of logical lanes in a single computation. An implementation may use multiple execution threads to process lanes, though actual OS threads or speedup depends on the library and host machine.

Two concepts must be distinguished:

- **`p` in the hash record:** structural algorithm setting for **one** computation/verification.
- **`C` concurrent verifications:** number of login requests the server processes **simultaneously**. This is a system-wide task count, not the parameter `p`.

With the same `m`, switching from `p=1` to `p=4` **does not multiply the total working memory of one hash by four**. However, it can change memory partitioning, response time, cores utilized, and access bandwidth. Increasing `p` also **does not necessarily increase cracking difficulty by the same factor**; in some setups, higher parallelism helps both the server and the attacker's hardware utilize resources more effectively.

Therefore, test `p` settings suited to your CPUs and latency targets. Do not set `p` solely equal to machine core count or concurrent user count. The values `m, t, p` must be stored in the hash for accurate verification later.

## 6. Argon2id, Argon2i, and Argon2d — Which Variant to Choose?

| Variant | Core property | Implication when handling passwords |
| --- | --- | --- |
| **Argon2d** | Part of memory access depends on input data | Resists certain compute optimizations, but requires assessing side-channel risks when passwords are processed on observable machines |
| **Argon2i** | Uses input-data-independent memory access | Reduces some risks of leaking information via access patterns; carries its own computational trade-offs |
| **Argon2id** | Combines access modes of Argon2i and Argon2d | **Usual preferred choice** for server-side password hashing per modern security guidance |

In registration and login applications, **Argon2id** is usually the sensible starting point. Do not switch to Argon2d just because a benchmark shows faster speeds, and do not treat Argon2i, Argon2d, and Argon2id as interchangeable names in stored records.

The common Argon2 version in current storage formats is **`v=19`** (decimal equivalent of version `0x13`). The algorithm, version, and parameters are encoded in the record so the verifier knows exactly how to compute. Upgrading library versions may require compatibility checks; do not assume changing global settings alters existing records.

## 7. Salt Length and Hash Length Are Not Primary Cost Knobs

### Salt Length: Preventing Shared Work Across Records

Salt is a random value **independent for every hash record**, commonly **16 bytes (128 bits)** in suitable library configurations. Salt does not need to be secret and is stored alongside the hash record. Using unique salts ensures two accounts with the same password generally yield different hashes; an attacker cannot directly reuse a KDF computation performed with account A's salt to check account B's hash.

Increasing `salt_len` from 16 to 32 bytes **does not add 128 bits of entropy to the password**. Public salt does not make a weak password like `123456` harder to guess; it defends against precomputation and cross-record computation reuse.

A trusted KDF library should generate the salt itself using a CSPRNG. **During login, never generate a new salt**: verification must retrieve the salt of the stored record itself.

### Hash/Tag Length: Output Length for Storage and Matching

`hash_len` controls Argon2's output length, usually in **bytes**. For example, `hash_len=32` produces a 32-byte tag before encoding into a storage string. This length should fit verification goals and library guidance; do not aggressively truncate it just to save a few bytes of storage.

**Increasing `hash_len` does not increase `m` or `t`**, nor does it make a low-entropy password unpredictable. Resistance to offline guessing mainly relates to **password strength** and **KDF cost**; unique salts isolate effort across records.

## 8. How Does a Hash Record Encode Parameters?

An Argon2 library typically outputs strings in **PHC format** (*Password Hashing Competition string format*) of the conceptual form:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<tag-base64>
```

Meaningful components:

| Component | Interpretation |
| --- | --- |
| `argon2id` | Variant used to create the hash |
| `v=19` | Algorithm version |
| `m=65536` | Working memory declared in **KiB** (64 MiB) |
| `t=3` | Number of passes |
| `p=1` | Number of logical lanes |
| `salt-base64` | Random salt of **this record**, encoded for storage |
| `tag-base64` | Encoded KDF output |

Values inside `<...>` are **placeholders**, not verifiable hash strings. Base64 encoding in PHC format follows specific rules; **do not construct strings via concatenation** when the library provides `hash()`, `verify()`, and `check_needs_rehash()`.

When an application changes policy from `m=32768,t=2,p=1` to `m=65536,t=3,p=1`, old records still hold the old parameters. During verification, the library uses the record's exact metadata; the system can then detect the need to **rehash** using the new configuration. Changing settings for records created *from now on* does not automatically upgrade hashes already stored in the database.

## 9. Choosing `m, t, p` Based on Load and Threat Model

No single parameter set fits all services, because computation cost rises for both the attacker and **the server performing legitimate logins**. Tuning should begin from current recommendations of the library and applicable security standards, then be measured on real hardware and load.

### 9.1. Calculating a RAM Budget for Multiple Verifications

An initial estimate:

\[
M_{\mathrm{working}}\approx C\times m_{\mathrm{MiB}},
\]

where `C` is the number of Argon2 runs executing simultaneously and `m_{\mathrm{MiB}}` is the working memory of **each run**, excluding the application, runtime, connections, caches, or other overhead.

| Concurrent Argon2 runs | `m` = 32 MiB | `m` = 64 MiB | `m` = 128 MiB |
| ---: | ---: | ---: | ---: |
| 8 | 256 MiB | 512 MiB | 1 GiB |
| 32 | 1 GiB | 2 GiB | 4 GiB |
| 80 | 2.5 GiB | 5 GiB | 10 GiB |

For example, a server verifying 80 requests at once with `memory_cost=65536 KiB` needs about **5 GiB** solely for Argon2 working memory. If the container has a lower RAM limit, OOM kills or service-wide degradation can occur. Actual RAM demand also varies with instance count, queuing, threads, and library memory.

Rows in the table are **capacity estimates**, not throughput or latency predictions. Eighty tasks will also contend for CPU, memory, and bandwidth, so processing time can be much slower than a single isolated hash.

### 9.2. Measurement Workflow

1. **Choose Argon2id** and a maintained library/version. Confirm the API takes `memory_cost` in KiB and persists metadata.
2. **Set operational targets:** login latency budget, p95/p99, available RAM/CPU, concurrent verifications, container limits, and headroom for spikes.
3. **Start from recommended parameters** matching applicable security policy; avoid copying an educational example straight to production defaults.
4. **Test values of `m`, `t`, and `p` incrementally**, recording latency, peak RAM, CPU, queues, bandwidth, and errors. Change only a few variables in a controlled manner so effects remain clear.
5. **Benchmark under representative concurrent load** reflecting peak hours and abuse scenarios. One isolated `hash()` call on a laptop is insufficient evidence.
6. **Design concurrency caps**, rate limiting, traffic triage, and bot detection to protect resources. Pay attention to password reset flows and non-existent accounts, where bad actors can trigger abnormal verification volume.
7. **Roll out with monitoring:** track p95/p99, CPU/RAM, OOMs, failed login rates, and backlog; prepare adjustment plans as system budgets evolve.

For memory-intensive hashing, **pushing `m` very high is not a security win** if real users cannot log in or bots can exhaust application RAM.

### 9.3. Illustrative Configuration for Testing

`m=65536 KiB, t=3, p=1` is a **concrete test point** (64 MiB, 3 passes, 1 lane). It might be fast on one machine and prohibitively expensive on another. A chosen configuration must be backed by load testing and risk evaluation; byte counts of the hash, password character counts, or how "complex it looks" do not substitute for this step.

When assessing offline attacks, remember attackers can use GPUs/ASICs and parallel implementations. Argon2id makes memory cost an important factor, **does not render GPUs powerless**, and provides no absolute guarantee for common or short passwords.

## 10. Python Example: Configuring Argon2id, Storing, and Verifying

This example uses `argon2-cffi` via its high-level API. The numbers below illustrate **parameter meanings**; before deployment, consult current library recommendations and tune on real environments.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB per Argon2 invocation
    parallelism=1,      # 1 logical lane
    hash_len=32,        # 32-byte tag
    salt_len=16,        # 16-byte random salt generated by library
    type=Type.ID,       # Argon2id
)


def hash_new_password(raw_password: str) -> str:
    # Policy checks may run first; do not log the password.
    # Returns a string containing algorithm, version, params, salt, and tag.
    return hasher.hash(raw_password)


def verify_candidate(encoded_record: str, candidate: str) -> bool:
    try:
        return hasher.verify(encoded_record, candidate)
    except (InvalidHashError, VerificationError):
        return False


record = hash_new_password("example-only-never-use-this-password")
assert verify_candidate(record, "example-only-never-use-this-password")
assert not verify_candidate(record, "wrong-candidate")

# For legacy records, only check rehash after successful verification.
needs_upgrade = hasher.check_needs_rehash(record)
```

Notes when reading the code:

- `PasswordHasher.hash()` generates a **new salt** when creating a record; do not pass salts derived from usernames or timestamps.
- `verify()` reads the salt and parameters from `encoded_record`. If the application generates a new salt during verify, even the right password will fail to match the old hash.
- `check_needs_rehash()` compares metadata against current policy; returning `True` **does not mean** the password is wrong or compromised.
- Every hash invocation consumes RAM and CPU. Do not use illustrative `assert` statements in place of integration tests, concurrency tests, or production error-handling policies.
- In a real application, handle **resource errors, corrupted data, update races, and account enumeration defenses** without leaking passwords or secrets via logs.

### Local Timing Measurement Example

```python
from time import perf_counter

start = perf_counter()
encoded_record = hasher.hash("test-only-representative-value")
latency_ms = (perf_counter() - start) * 1000

# Measure/record only timing and resources for benchmarking.
# Never log passwords, salts, or sensitive data to telemetry.
```

The timing of one hash **is not enough to pick parameters**. Measure multiple runs after machine warmup and under representative concurrency, recording RAM limits and latency percentiles.

## 11. Upgrading Argon2 Parameters Without Breaking Login

Over time, attacker hardware improves or the system upgrades its servers. You may then need to raise `m`/`t`, adjust `p`, update library versions, or migrate from a legacy KDF (such as bcrypt/PBKDF2) to Argon2id.

**Principle:** the hash record must carry enough information to **verify under the policy that created it**. Once the password is verified as valid, the system can rehash the newly submitted plaintext under the new policy with a **new salt** and safely update the record:

```text
User submits candidate password over TLS
       |
       v
Read stored password record (algorithm, version, m/t/p, salt, tag)
       |
       v
Verify with configuration encoded in the record
       |
       +-- Invalid --> Reject (with online brute-force controls)
       |
       +-- Valid   --> If needed, rehash using new-policy Argon2id
                           with a new salt and new metadata
                       --> update record with write-conflict protection
                       --> continue MFA steps and issue session
```

Orchestration pseudocode:

```python
def login_and_maybe_rehash(user, entered_password):
    saved = user.password_record
    if not password_verifier_for(saved).verify(saved, entered_password):
        return generic_auth_failure()

    if password_policy.needs_upgrade(saved):
        replacement = current_argon2id_hasher.hash(entered_password)
        password_records.replace_if_unchanged(
            user_id=user.id, old_record=saved, new_record=replacement
        )

    return continue_authentication_with_required_checks(user)
```

This is **pseudocode**; `password_verifier_for`, `password_policy`, `password_records`, and `current_argon2id_hasher` represent application-specific mechanisms. If an older hash version/structure is not understood by the current Argon2 library, the system must provide a matching verifier during the transition period or require a password reset.

**You cannot recompute a new hash of the original password from the old hash** simply by increasing `m` or running extra `t` rounds. Proper rehashing requires the original password during a valid verification or through a password reset flow. Likewise, raising current hash cost **does not revoke** stolen copies of old hashes; if a breach occurred, evaluate reset requirements, session revocation, and notifications.

### Quick Comparison When Weighing Algorithms

| KDF | Primary cost knobs | Memory hardness | Migration considerations |
| --- | --- | --- | --- |
| **Argon2id** | `memory_cost, time_cost, parallelism` | Yes, explicitly tunable | Needs concurrent RAM budgeting and complete metadata storage |
| **scrypt** | `N, r, p` | Yes | Memory math and configuration differ from Argon2; do not map parameters by name |
| **bcrypt** | Cost / iteration count | No large tunable working region like Argon2id | Many implementations limit passwords to the **first 72 bytes**; avoid silent truncation |
| **PBKDF2** | PRF/HMAC iteration count | Primarily increases CPU work | Must set iteration counts per compatibility/compliance rules and hardware |

Do not use a fast hash like `SHA256(password + salt)` as a substitute for Argon2id. **Unique salts** prevent sharing precomputed tables across records, while **Argon2id with proper cost** makes each guess consume resources.

## 12. Common Argon2 Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading `memory_cost` as bytes instead of KiB | Wildly misconfigured RAM, risking OOM or invalid parameters | Confirm API units and calculate KiB/MiB accurately |
| Assuming `t` means seconds | Misjudges latency and cost | Understand `t` as passes; benchmark for real ms |
| Assuming `p` means concurrent requests | Sets parallelism for the wrong goal, fails to control service RAM | Separate single-hash `p` from system-wide `C` task limits |
| Calculating single-hash RAM as `m × p` | Wrong capacity forecast | `m` is usually total RAM per Argon2 run; measure overhead separately |
| Setting huge `m` without concurrency limits | OOM or DoS risk under bot traffic | Cap concurrent KDFs, enforce rate limiting, and load test |
| Using `Argon2d` without evaluating side channels | Picks a variant ill-suited to the threat model | Prefer `Argon2id` per current guidance |
| Using a global static salt or username-derived salt | Enables reusing computations and precomputed tables | Let the library generate unique random salts |
| Generating a new salt on verify | Valid passwords may always be rejected | Use the salt encoded inside the stored hash |
| Storing only the tag, dropping algorithm/version/`m,t,p`/salt | Cannot verify properly after settings change | Store the full library hash string with metadata |
| Updating config values and thinking old hashes grew stronger | Old records still carry old costs | Rehash after successful verification or perform controlled resets |
| Logging passwords or intermediate values | Exposes secrets without cracking hashes | Redact inputs, restrict logs, and protect transport |
| Assuming a strong algorithm removes the need for MFA/rate limits | Credential stuffing, phishing, and online attacks can still succeed | Protect the entire authentication, session, and account recovery flow |

## 13. Practical Scenario: Tuning Parameters for a Growing Service

**Context:** A system uses Argon2id with `m=32768 KiB, t=2, p=1`. As user count grows, servers run up to 80 concurrent verifications. The security team wants to raise it to `m=131072 KiB, t=3, p=2` out of concern that GPUs could crack leaked hashes.

**Initial quantitative analysis:**

- Before change: `32768 KiB = 32 MiB` per run; 80 runs need roughly **2.5 GiB** of working memory.
- After change: `131072 KiB = 128 MiB` per run; 80 runs need roughly **10 GiB** of working memory.
- `p=2` does not turn 128 MiB into 256 MiB per run just because there are two lanes, though it can alter CPU and bandwidth demand.
- `t=3` increases passes over `t=2`; you cannot conclude latency increases by exactly 50% without measuring.

**Design questions:**

1. Does the actual RAM limit of each instance/container allow 10 GiB of working memory before overhead?
2. Can concurrent verifications be capped using a bounded queue while maintaining latency and availability?
3. How do p95/p99 latencies change when bots send login requests, resets, or call verification endpoints?
4. Does the tested parameter set improve offline cost enough for the goal while fitting current resources?
5. How will users with remaining `m=32768, t=2, p=1` records be verified and upgraded?

**Approach:** Use representative load benchmarks to choose the configuration rather than deploying immediately just because `m` is higher. Consider keeping `m` within the RAM budget, tuning `t` and `p` per measurements, capping concurrent KDFs, and rolling out rehash on valid login. Monitor OOMs, latency percentiles, verification errors, and migration progress. Inactive accounts need an explicit handling policy rather than assuming the entire database has been upgraded.

## 14. Checklist and Self-Check Questions

### Configuration and Operations Checklist

- [ ] Using **Argon2id** from a maintained library; understand version and hash format?
- [ ] Know `m` is in **KiB**, `t` is **pass count**, and `p` is **logical lanes**?
- [ ] Using a unique random salt generated by a CSPRNG; never generating a new salt at verification?
- [ ] Appropriate `hash_len`, `salt_len`, and algorithm/parameter metadata without silent data truncation?
- [ ] Benchmarked p50/p95/p99, CPU, RAM, bandwidth, and OOM under realistic concurrent logins?
- [ ] Rate limiting, concurrent KDF cap, endpoint protection, and non-leaking error responses in place?
- [ ] Legacy records still verifiable, `needs_rehash` or equivalent implemented, and atomic updates used?
- [ ] Password managers supported, unique passwords encouraged, MFA/passkeys enabled, and no plaintext logging?
- [ ] Investigation/password change, session revocation, and hash upgrade plans ready in case of a data breach?

### Self-Check Questions

1. How many MiB does `memory_cost=65536` in `argon2-cffi` represent? Why must it not be read as 65,536 MiB?
2. Does `time_cost=3` mean one verification lasts three seconds? What determines real latency?
3. Does increasing `parallelism` from 1 to 4 automatically quadruple RAM per invocation? Is it the same as handling four concurrent requests?
4. Why might `m=128 MiB` work fine on a standalone machine yet OOM a service when 80 verifications run concurrently?
5. In `$argon2id$v=19$m=65536,t=3,p=1$...`, which values are stored so the library can verify the record?
6. Why is increasing `hash_len` or `salt_len` not equivalent to increasing `memory_cost`? Does salt need to be secret?
7. When changing Argon2 policy, why can't old hashes be upgraded from the stored hash alone without the original password?
8. Argon2id helps resist offline guessing, so why are unique passwords, MFA, rate limiting, and session protection still necessary?

**Key takeaway:** Argon2 parameters must be understood **in their exact units and roles**: `m` controls total working memory, `t` controls passes, and `p` controls logical lanes, while salt, tag length, variant, and version ensure consistent record creation and verification. **Argon2id + unique salt + parameters measured under real load** form a solid foundation for storing passwords, yet unpredictable passwords, hash upgrade mechanisms, and login-flow defenses against phishing, credential stuffing, and resource abuse remain essential.
