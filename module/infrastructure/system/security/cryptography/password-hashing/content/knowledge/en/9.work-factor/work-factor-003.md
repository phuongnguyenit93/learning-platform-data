# Increasing Computational Cost

**Work factor** (the work coefficient or cost level) is the set of parameters determining how much time, CPU, and—for some algorithms—memory a single **password hashing** operation consumes. When storing passwords with Argon2id, scrypt, bcrypt, or PBKDF2, the server deliberately chooses a cost high enough to make checking a candidate password expensive. This slows down attackers when they obtain the hash table and try to guess passwords **offline**.

The lesson **"Increasing Computational Cost"** belongs to the **Work factor** chapter in the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The focus is on understanding the effect and limits of cost, choosing parameters on real hardware, balancing latency and concurrency, and upgrading hashes over time. Raising the work factor does not replace a **unique random salt**, hard-to-guess passwords, distinguishing hashing from general encryption, or protecting the login flow.

## 1. Why Must Password Hashing Intentionally Consume Resources?

General-purpose hash functions like SHA-256 are designed to compute quickly. In integrity checking, high speed is very useful; in password storage, high speed lets an attacker test massive numbers of candidates after obtaining the database. Using `SHA256(password)` or manually concatenating `SHA256(salt || password)` does not create a sufficiently costly defense for this purpose.

Dedicated password hashing functions introduce repeated computations and, for *memory-hard* algorithms, require substantial memory during hashing. Every legitimate login pays this cost once. If an attacker tests millions of passwords, that cost repeats for every candidate and every associated salt.

```text
Registration:
  password + new salt + current cost policy
              |
              v
     Intentionally slow password hashing
              |
              v
   stored string containing algorithm, parameters, salt, hash

Login:
  submitted password + stored hash string
              |
              v
     verify() reuses stored salt/parameters
              |
              v
   valid / invalid  --> valid and legacy hash? --> rehash to upgrade

Attacker with a copy of the hash table:
  each candidate password + record's salt
              |
              v
       repeats the corresponding computational work
```

**Two types of cost to distinguish:**

- **Legitimate verification time:** the time the server spends each time it processes a login or password change request, affecting latency and service capacity.
- **Offline attack cost:** the amount of work an attacker must perform per candidate on their hardware, including parallelism and hardware optimization.

A 200 ms latency on the server **does not mean** an attacker can only test 5 passwords/second: they can use many cores, multiple GPUs, or other hardware. The work factor increases cost, but it does not let you infer cracking speed directly from a single request's duration.

## 2. Axes of Cost Escalation

| Cost axis | Meaning | Representative algorithms | Operational consequence |
| --- | --- | --- | --- |
| **Time / processing passes** | Increases the number of operations each guess must execute | Argon2id: `t`; PBKDF2: iteration count | Increases CPU time and latency; concurrent load can easily fill queues |
| **Working memory** | Forces computation to require a certain amount of RAM, making massive replication pricier | Argon2id: `m`; scrypt: `N` and `r` | Increases RAM and memory bandwidth; must bound concurrency and test OOM risk |
| **Internal parallelism** | Controls how a single hash splits work | Argon2id: `p`; scrypt: `p` parameter with its own algorithmic meaning | Changes CPU usage, completion time, and multi-request serving capacity; does not automatically increase protection |
| **Work factor exponent** | Increases cost according to an algorithm-specific formula | bcrypt: `cost` | Raising `cost` by one unit typically roughly **doubles** computational work |

You cannot assign the same number `3`, `12`, or `100000` across algorithms and conclude they provide equivalent security. Parameter interpretation, resource demands, and implementation capabilities differ.

### 2.1. CPU-Hard and Memory-Hard Differ

**PBKDF2** executes many PRF loops (usually HMAC). **bcrypt** also requires computation scaling with cost. Both have valid uses in appropriate environments, but neither imposes large memory pressure like modern memory-hard functions.

**Argon2id** and **scrypt** use significant working memory. An attacker wanting to run massive parallel guesses must account for hardware RAM limits, bandwidth, and memory performance. This can raise the cost of large-scale attacks compared to predominantly CPU-bound algorithms, though it does not eliminate the possibility of attack.

**Do not equate "allocating lots of RAM" with "unbreakable."** Excessively large memory also makes the legitimate service itself easy to bottleneck under many concurrent requests.

## 3. Work Factors of Argon2id, bcrypt, scrypt, and PBKDF2

| Algorithm | Primary tuning parameters | How parameters take effect | Considerations when raising cost |
| --- | --- | --- | --- |
| **Argon2id** | `memory_cost` (KiB), `time_cost` (passes), `parallelism` (lanes) | Increases memory and time; parallelism determines work layout within one hash | Benchmark RAM/CPU together; `memory_cost` is the working memory of **one hash**, and should not be multiplied by `parallelism` as if each lane allocates all `m` |
| **scrypt** | `N`, `r`, `p` | `N` is CPU/memory cost, `r` affects block size, `p` increases parallel work by design | Core working memory typically scales near `128 × N × r` bytes, excluding overhead; library limits and behavior must still be verified |
| **bcrypt** | `cost` (logarithmic work factor) | Core steps scale roughly as `2^cost`; adding 1 to cost usually nearly doubles time | Primarily CPU-bound; many implementations limit input to around 72 **bytes**, requiring clarity on handling long passwords |
| **PBKDF2-HMAC** | Iteration count, PRF (e.g., HMAC-SHA-256) | Raising iterations scales nearly linearly with computation work in the same implementation | Not memory-hard; set iteration count per current policy and benchmark on real infrastructure |

**Argon2id** is typically the preferred choice for new systems when a maintained library is available. **scrypt** can fit if Argon2id is unavailable; **bcrypt** is useful for systems needing compatibility; **PBKDF2** may be required in environments with specific standards/deployment mandates. Systems must understand the algorithm in use and have an upgrade plan when conditions change.

### 3.1. Which Parameter Should Be Raised First?

With **Argon2id**, consider practical memory allocation capacity first: choose a `memory_cost` compatible with RAM and concurrent request levels, then measure latency with appropriate `time_cost` and `parallelism`. Increasing `p` does not automatically make the attacker's job harder; it can help a single hash finish earlier across multiple cores while competing with other requests. Measure the entire service.

With **scrypt**, changing `N`, `r`, or `p` alters CPU/RAM in distinct ways; do not take a configuration off the Internet and apply it without understanding library limits. With **bcrypt**, increase `cost` in small steps and re-check latency, especially under high concurrency. With **PBKDF2**, raise iterations and review the current PRF, while remembering that attackers' CPUs/GPUs advance too.

## 4. How Do Salt and Work Factor Complement Each Other?

A **salt** is a random value that differs across hash creations; it usually resides inside the hash string alongside parameters. A salt is **not a secret** and **does not increase password entropy**. Salt prevents multiple accounts with the same password from producing identical hashes and makes rainbow tables or precomputed hash tables hard to reuse across salts.

The **work factor** makes **each guess** more resource-intensive. The two mechanisms solve different aspects of offline guessing.

| Configuration | Primary risk |
| --- | --- |
| Plain SHA-256, no salt | Too fast to hash; easy to reuse precomputed results; identical passwords yield identical hashes |
| SHA-256 + unique salt | Reduces precomputed table reuse, yet every guess remains very fast |
| Costly password hashing algorithm but shared salt | Each guess is costlier, yet work can be reused across the shared salt and duplicate hashes are detectable |
| **Argon2id/scrypt/bcrypt/PBKDF2 with unique salt and proper cost** | Reduces both precomputation reuse and guessing speed; still depends on password entropy and specific config |

A **pepper** is an additional secret that can be managed separately from the database under a vetted design; it is not a salt and does not replace selecting an appropriate cost. If a plaintext password is exposed via logs, phishing, or malware, neither salt nor hashing cost can save a secret that is already known.

## 5. Does Increasing the Work Factor Increase Security Linearly?

In a simple model, if one hash costs `c` resource units and an attacker tries `q` candidates, sequential cost is roughly `q × c`. Increasing `c` raises total cost if assumptions hold. However, you cannot claim that password cracking difficulty increases with iteration count in a way equivalent to bits of entropy.

Suppose an attempt requires **4x** more work on the same implementation type and resources:

- **For the attacker:** guesses may be pricier on a given hardware setup, yet they can still parallelize, change guessing strategies, optimize architecture, or target multiple accounts.
- **For the service:** CPU/RAM duration per verification rises; resources for total login traffic also rise, potentially lowering throughput.
- **For the user:** weak passwords are still guessed early if they appear at the top of lists; raising cost does not turn `123456` into a strong secret.

Never say "doubling the iteration count adds one bit of entropy to the password." **Secret entropy** describes how hard it is to predict the input, whereas **work factor** describes the cost of verifying an input. The two quantities must be evaluated separately.

### Estimating a Service's Resource Budget

Suppose an **illustrative Argon2id hash** requires about **64 MiB of working RAM** and at peak there are **16 hashes running concurrently**:

\[
64\ \text{MiB/operation} \times 16\ \text{operations} = 1024\ \text{MiB}
\]

The algorithm's working memory alone is approximately **1 GiB**, excluding process memory, web framework, caches, connections, buffers, fragmentation, or library overhead. If concurrency reaches 64, this memory portion grows to nearly **4 GiB**. Therefore, viable parameters must be weighed against **concurrency limits**, worker/process counts, machine memory, and anomalous load.

This is a resource-sizing example, not a recommended default parameter set. Beyond RAM, check CPU usage, memory bandwidth, p95/p99 latency, and the risk of a single hashing request holding resources for too long.

## 6. Tuning the Work Factor on a Real System

Do not pick a value just because "higher is safer." A verifiable process includes these steps:

1. **Define environment and targets:** list library versions, CPU/RAM specs, container limits, worker counts, concurrent login sessions, latency SLOs, and resource limits. Determine acceptable impact for login, registration, password change, and password reset endpoints.
2. **Select initial candidates:** base them on **current** security guidance for the algorithm/library and organizational policy; avoid picking "nice" parameters without measuring. For Argon2id, specify `m`, `t`, `p`; for bcrypt, `cost`; for scrypt, `N,r,p`; for PBKDF2, PRF and iteration count.
3. **Benchmark on production-equivalent hardware:** measure `hash` and `verify` times with dummy data, warm-up, and multiple iterations; test realistic concurrent load as well. Verify results on the weakest machine profile in the serving fleet.
4. **Measure system-level effects:** monitor p50/p95/p99 latency, throughput, CPU %, RAM/peak RSS, memory bandwidth if available, queues, and resource-exhaustion errors. Good per-hash cost is insufficient if the entire system bottlenecks.
5. **Test abuse scenarios:** check rate limiting and limits on in-flight hashing tasks per client/account/system. Never let unbounded unauthenticated requests trigger high-RAM computations.
6. **Choose a policy with operational headroom:** the configuration must be costly enough for an attacker while preserving capacity to serve legitimate users, even during spikes. Document the algorithm, parameters, effective date, and measurement basis.
7. **Monitor and review:** repeat the assessment when hardware, libraries, traffic scale, or security policies change. A hash upgrade plan is part of the initial design.

A team might set an **illustrative latency budget**, such as wanting the hashing portion within a few hundred milliseconds at nominal load; that is an operational target chosen by the team, **not a security guarantee or universal recommendation**. If the application runs on a system with different resources, the tuning must change.

### 6.1. Python Example: Measuring Argon2id Cost with Dummy Data

The example uses `argon2-cffi` (`pip install argon2-cffi`) and **purely illustrative** parameters. The program uses no real passwords and writes no hash values to logs; its purpose is to measure basic operations.

```python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher


def benchmark_hasher(
    *,
    memory_kib: int = 65536,
    time_cost: int = 3,
    parallelism: int = 1,
    samples: int = 7,
) -> tuple[float, float]:
    if samples < 1:
        raise ValueError("samples must be greater than 0")

    hasher = PasswordHasher(
        time_cost=time_cost,
        memory_cost=memory_kib,
        parallelism=parallelism,
        salt_len=16,
    )
    fake_password = "sample-only-password-not-for-real-accounts"

    # Warm-up: avoid drawing conclusions from the initial startup call alone.
    warmup_hash = hasher.hash(fake_password)
    assert hasher.verify(warmup_hash, fake_password)

    hash_ms = []
    verify_ms = []
    for _ in range(samples):
        t0 = perf_counter()
        stored_hash = hasher.hash(fake_password)  # fresh salt on each creation
        hash_ms.append((perf_counter() - t0) * 1000)

        t1 = perf_counter()
        assert hasher.verify(stored_hash, fake_password)
        verify_ms.append((perf_counter() - t1) * 1000)

    # Return timings only; do not print or transmit hash strings.
    return median(hash_ms), median(verify_ms)


# Run on a test machine with appropriate resources:
# med_hash, med_verify = benchmark_hasher()
# Measure p95, RAM, and concurrent load on a dedicated measurement system as well.
```

**How to read the results:** median time is only a starting point. Actual production latency also includes input validation, DB queries, network, queues, and session issuance. The example above **does not measure** peak RAM, concurrency, p95/p99, or DoS resilience; separate system monitoring tools and load tests are required. Do not run bulk benchmarks with very high RAM settings on live user-serving systems.

### 6.2. A Tuning Results Record Table

| Field to record | Example entry | Significance |
| --- | --- | --- |
| Algorithm and version | `Argon2id / library X version Y` | Enables reproducing results and evaluating upgrades |
| Configuration | `m=65536 KiB, t=3, p=1` (illustrative) | Identifies the exact candidate tested |
| Test machine | CPU, RAM, container limit, worker count | Shows which environment the measurements apply to |
| Measured durations | Median and p95 of hash/verify | Checks typical latency and latency under high load |
| Concurrent load | Number of hashing tasks running in parallel | Relates a single hash to aggregate resource pressure |
| Resources | Peak RSS, CPU, memory errors, and wait times | Detects operational limits and bottleneck points |
| Policy decision | Accepted parameters, next review date | Supports controlled upgrades and auditing |

Do not include real passwords, real hashes, tokens, or peppers in benchmark reports. Latency figures and configuration parameters can be tracked without keeping authentication secrets.

## 7. Work Factor and Denial-of-Service Resilience

Resource-intensive hashing creates a trade-off: **the pricier it is for an offline attacker, the pricier it is for the server when handling many authentication requests**. An online attacker can send many failed logins to make the service run batches of hashes, tying up CPU/RAM and forcing legitimate users to wait.

Defense is needed across multiple layers:

- **Traffic limiting:** apply rate limiting across appropriate signals (account, traffic source, device, behavior), not solely by one IP address. Avoid policies that let an attacker easily lock out victims' accounts en masse.
- **Concurrency and queue limits:** in-flight hashes must stay within the resource budget; set timeouts, backlog caps, and appropriate load-shedding mechanisms.
- **Resource partitioning:** isolate hashing threads or bound workers/processes to protect other critical components; evaluate container RAM limits.
- **Preventing account enumeration:** failed-login responses must be sufficiently generic; if using a dummy hash for nonexistent accounts to reduce timing differences, still account for its cost and protect against abuse that drives high load.
- **Monitoring:** track failure rates, verify latency, queues, memory errors, and host load. Abnormal spikes can signal brute force, credential stuffing, or operational incidents.
- **Restricting sensitive logs:** log only event codes, summary outcomes, and permitted operational parameters—never passwords, hash strings, salts paired with hashes, or session tokens.

Do not solve load problems by automatically **lowering the work factor only for crowded or suspicious requests**. That behavior can create weak, out-of-policy, unpredictable hash records. Instead, use admission control, resource scheduling, and appropriate capacity planning.

## 8. Upgrading the Work Factor Without Knowing the Original Password

A cost that is adequate today can become cheap as hardware advances. An older hash may also use an algorithm that no longer meets policy. Systems should store hashes in a **self-describing format** containing algorithm, version, parameters, salt, and output, enabling verification with legacy settings and detection of upgrade needs.

With Argon2id, the stored string has the illustrative form:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Values inside angle brackets illustrate format structure, not hashes usable for login. Parameters are stored so verification knows exactly how to check. After a user logs in successfully, the system temporarily holds the **just-entered correct password** and can compute a new hash per policy.

### 8.1. Example of Safe Rehashing on Login

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


# New policy: parameters are purely illustrative.
current_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB
    parallelism=1,
)


def verify_and_prepare_upgrade(
    supplied_password: str, stored_hash: str
) -> tuple[bool, str | None]:
    try:
        current_hasher.verify(stored_hash, supplied_password)
    except (VerificationError, InvalidHashError):
        return False, None

    if current_hasher.check_needs_rehash(stored_hash):
        # Generate a fresh salt under the current policy.
        return True, current_hasher.hash(supplied_password)
    return True, None
```

Database integration:

1. Fetch the stored hash for the looked-up account; verify using the library API. **Do not** rehash the password with a new salt and compare two hash strings, because different salts produce different outputs.
2. Only after verification succeeds, call the policy check. If `new_hash` is not `None`, write the new hash with a **conditional update**: replace only if the DB hash column still equals the `stored_hash` just read, avoiding overwriting a concurrent password change.
3. Issue a session only after valid authentication and login-protection conditions are satisfied. How to handle a failed hash update must follow service policy; log safe technical error codes and allow retries where appropriate.
4. For accounts that have not logged in for a long time or hashes using legacy algorithms that cannot be verified safely, use a **password reset flow**. You cannot simply bump parameters on an old hash string without the original password.

The `check_needs_rehash` API in the example applies to compatible Argon2 strings supported by the library. **Do not assume an Argon2id hasher can directly verify bcrypt, scrypt, or PBKDF2.** When migrating across algorithms, use a format-recognition layer allowing **only approved legacy algorithms**, verify with the corresponding library, and create the new hash once the password is confirmed correct.

### 8.2. Phased Upgrade Rollout

- **Preparation step:** measure proportions of legacy formats/costs by reading metadata without exporting hash values; determine policy and infrastructure capacity.
- **Deploy libraries and new verification logic:** ensure allowed hashes can still be verified; monitor errors, latency, and new hash generation.
- **Enable rehashing gradually:** account for many users logging in concurrently; each login may involve one old verification **and** one new hash, increasing cost during the transition period.
- **Track and pay down technical debt:** measure the percentage of accounts still on legacy hashes, set a sunset date for weak algorithms, and use resets for accounts that cannot migrate.
- **Review versions and policies:** when raising cost again, continue using the same principle of verifying old hashes and updating conditionally.

**Do not raise the work factor by overwriting metadata** such as changing `t=2` to `t=3` while keeping the same digest. The old hash was computed with the old parameters and will fail new verifications. Nor should you treat the old hash as a "password" to feed into the new KDF and declare the migration complete: doing so retains the risks of an already-exposed legacy hash and can break verification logic.

## 9. Mistakes When Increasing Cost

| Mistake | Why is it dangerous? | Remediation |
| --- | --- | --- |
| Only adding a salt to SHA-256 | Salt blocks precomputed tables, but SHA-256 remains far too fast | Use dedicated password hashing with salt and cost parameters |
| Picking parameters from an old blog post without benchmarking | Hardware, libraries, and traffic change over time | Consult current policies, measure on real infrastructure, and review periodically |
| Increasing Argon2id `memory_cost` while ignoring concurrency | Many concurrent hashes can exhaust RAM | Calculate RAM budget, bound tasks, and load-test |
| Increasing `parallelism` and assuming the hash is harder to crack | May simply finish one hash faster across multiple cores | Measure time, CPU, bandwidth, and system throughput |
| Measuring only the median for one user | Misses high p95/p99, long queues, or OOMs | Measure many samples and concurrent load; monitor peak RSS |
| Lowering the work factor during login spikes | Produces weak hashes or inconsistent policies | Limit traffic and concurrency at the service layer |
| Raising parameters on old hashes in the DB | Hashes no longer match metadata, breaking verification | Rehash from valid passwords after login, generating fresh salts |
| Using one benchmark to compare iterations across Argon2id/PBKDF2/bcrypt | Parameters have different meanings and hardware optimizes differently | Measure each algorithm under its proper cost and load model |
| Logging passwords, hashes, or peppers during benchmarks | Leaks secrets into monitoring tools and output files | Use dummy data and log safe timing/resource metrics only |

## 10. Design Review Exercises

### Scenario A: Raising `memory_cost` Without Calculating RAM

A service uses Argon2id with `m = 64 MiB` per hash. The development team wants to raise it to `m = 256 MiB` and allow 32 concurrent verifications per instance, excluding application overhead.

**Question:** From what level to what level does the minimum working memory rise under the simple model?

**Explanation:** `64 MiB × 32 = 2048 MiB` (about 2 GiB) rises to `256 MiB × 32 = 8192 MiB` (about 8 GiB). Actual memory is even higher due to overhead and other components. If an instance cannot meet that budget, adjust parameters, concurrency limits, or serving architecture before deployment.

### Scenario B: Throughput Increases While Policy Is Outdated

An application quadruples its server count and thus processes logins faster. Can it conclude that current hashes now resist offline guessing four times better?

**Explanation:** No. Adding servers improves the service's request-serving capacity; it does not make a stolen hash more expensive on an attacker's machine. Attack cost depends on the algorithm, parameters, and the attacker's hardware.

### Scenario C: Migrating from bcrypt to Argon2id

The database holds many bcrypt hashes with a low work factor, and the project has chosen Argon2id under a new policy. Can legacy records be bulk-converted by rewriting the prefix to `$argon2id$` or hashing the stored bcrypt string?

**Explanation:** No. Changing labels does not alter cryptographic outputs. Hashing an old hash is not equivalent to hashing the original password with Argon2id either. You must verify bcrypt using the proper algorithm library during the transition period, use the valid just-entered password to create a new Argon2id hash with a fresh salt, or require a reset.

### Scenario D: CPU Hits 100% After Raising Iterations

An application raises PBKDF2 iterations and observes CPU near 100% and growing authentication queues; meanwhile, an attacker sends many failed login requests. Should it automatically reduce iterations for "suspicious" requests or do something else?

**Explanation:** Do not create a weaker hashing policy based on load conditions. Re-evaluate parameters against the resource budget, rate-limit, cap concurrent verifications, protect queues, and re-measure capacity. If a policy change is needed, execute it explicitly and upgrade hashes safely and consistently.

### Work Factor Review Checklist

- [ ] Dedicated, maintained password hashing algorithm with unique random salt and self-describing storage format containing parameters.
- [ ] Work factor chosen based on current guidance and benchmarks on near-production hardware.
- [ ] Measured hash/verify latency, p95/p99, throughput, CPU, RAM, and actual concurrency.
- [ ] Resource budget defined for peak cases and mechanisms to throttle authentication requests.
- [ ] Rehash plan upon successful password verification and reset flow for accounts that cannot migrate.
- [ ] No logging of passwords, hashes, peppers, or tokens in logs, tracing, error reports, or benchmark results.
- [ ] Schedule to review parameters when changing hardware, updating libraries, or facing new risks.

**Increasing computational cost** raises the price of each offline password guess while placing real resource pressure on the authentication system. A sound design must measure **guessing resistance**, **legitimate latency**, **concurrent load**, and **hash upgradability**. Unique salts prevent reusing computations across records; work factors make each guess pricier; both must be combined with hard-to-guess passwords and login flow protection.
