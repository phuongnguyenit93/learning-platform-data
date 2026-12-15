# Time cost in memory-hard password hashing

> **Chapter:** Memory hardness
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords securely against offline guessing; distinguishing password hashing from standard encryption; understanding Argon2id, bcrypt, scrypt, and PBKDF2; practicing salting, computational cost tuning, hash upgrades, and login flow protection. This lesson focuses on **time cost** and how to choose that value in password hashing design.

## 1. What is time cost?

**Time cost** is the parameter that controls the amount of work an algorithm must perform when creating or verifying a password hash. In **Argon2id**, the parameter **t** specifies the number of *passes* over the algorithm's memory region. Increasing t generally makes a single hash take longer to compute, forcing an attacker to pay a higher cost for **each candidate password guessed**.

Do not interpret t as seconds, milliseconds, login timeout, or the number of password attempts the server permits. For instance, **t = 3** means the algorithm executes three passes per the Argon2id specification; actual wall-clock time depends on the memory configuration, lane count, CPU, RAM bandwidth, library, and server load.

Example of a stored string in Argon2id PHC format:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
~~~

This is only a **structural template**, not a valid hash to verify against. Components to identify:

| Part | Meaning |
| --- | --- |
| **argon2id** | Argon2 variant combining traits of Argon2i and Argon2d; typically preferred for password hashing. |
| **m = 65536** | Memory cost, in KiB: 65,536 KiB equals 64 MiB for **one hash operation**. |
| **t = 3** | Time cost: three passes over the memory region. |
| **p = 1** | Configured degree of parallelism (*lanes/parallelism*). |
| **salt** | Random value unique to each hash creation, reused during verification. |
| **hash** | Password hashing output; not an encrypted password that can be decrypted back. |

A hash record stores **all of m, t, and p** because the library needs the exact parameters used at creation time to check existing passwords. Raising t in the current configuration does not automatically alter existing hashes.

## 2. Why does time cost matter against offline guessing?

Consider the scenario where an attacker obtains a copy of the user table containing password salts and hashes. Because they do not have to go through the login API, they can guess passwords **offline** on GPUs, large servers, or specialized hardware. Website rate limiting does not directly block such attempts.

Purpose-built password hashing increases the cost of each attempt:

1. **Per-record salts** reduce the benefit of precomputing a single hash table and reusing results across multiple users.
2. **Memory cost** forces each attempt to consume a substantial amount of RAM. Scaling up many parallel attempts demands additional memory/bandwidth resources.
3. **Time cost** requires the algorithm to perform additional work across that memory region, raising computational expense and memory-occupancy duration.
4. **Publicly designed and vetted algorithms** like Argon2id provide analyzed security properties; do not replace them with homemade SHA-256 loops.

If an attacker tests N candidates, total cost can grow as the cost of each hash increases. However, **increasing t does not guarantee attack time scales by a fixed ratio**: hardware, parallelism, optimization strategies, and *time–memory trade-offs* all affect real-world outcomes.

The risk does not disappear for weak passwords. A common password can be guessed after very few attempts even if hashed with Argon2id using a large t. Time cost must be paired with strong password policies, breached-password detection, and other authentication layers.

## 3. Distinguishing time cost, memory cost, and parallelism

The three parameters in Argon2id work together and cannot be evaluated in isolation:

| Parameter | What does it adjust? | Notable impact |
| --- | --- | --- |
| **m — memory cost** | Total memory size the algorithm uses for one hash. | Increases RAM cost and makes running huge numbers of parallel guesses with little memory harder. |
| **t — time cost** | Number of passes over the memory region. | Increases total work and resource-hold duration for one hash/verify call. |
| **p — parallelism** | Number of processing lanes in Argon2. | Affects work partitioning and core utilization; actual benefit depends on library and hardware. |

**Note on m and p:** In common Argon2 interfaces, **m denotes the total memory cost of a single hash**, not m per lane. Choosing p = 4 does not mean one hash automatically uses 4 × m memory; conversely, **40 concurrent hashes** may require roughly 40 × m of hashing memory.

Qualitative example with fixed m = 64 MiB, p = 1:

| Configuration | Nominal memory per hash | Work by t | Notes |
| --- | ---: | --- | --- |
| t = 1 | 64 MiB | Fewer passes | Not sufficient by default; consult algorithm/configuration guidance. |
| t = 2 | 64 MiB | More than t = 1 | Usually takes longer when hardware is unchanged. |
| t = 3 | 64 MiB | More than t = 2 | CPU/bandwidth cost and RAM hold duration may increase. |
| t = 4 | 64 MiB | More than t = 3 | Must check service latency and load capacity. |

The table does not claim runtime scales strictly by 2×, 3×, or 4×; that must be **empirically measured**. Likewise, raising t **does not substitute** for choosing a sufficiently large m: a configuration with very little RAM can leave substantial parallel advantage to attack hardware even with many passes.

~~~mermaid
flowchart LR
    A["Password + unique salt"] --> B["Argon2id"]
    M["m: memory amount"] --> B
    T["t: number of passes"] --> B
    P["p: number of lanes"] --> B
    B --> C["Hash stored with m, t, p, and salt"]
    C --> D["Verify uses parameters from stored hash"]
~~~

## 4. "Time cost" means different things across algorithms

Within this module's scope, Argon2id, scrypt, bcrypt, and PBKDF2 all provide ways to configure computational difficulty. However, **their parameter numbers cannot be compared directly**.

| Algorithm | Primary time-related parameter | Relationship to memory | Key point |
| --- | --- | --- | --- |
| **Argon2id** | **t**: number of passes over memory. | Has separate **m**; memory-hard algorithm. | Pick m/t together with p; measure latency and RAM concurrently. |
| **scrypt** | **N** (*CPU/memory cost*), **r**, **p** jointly determine cost. | N and r heavily govern RAM amount; p affects work/parallelism. | Raising N typically affects both memory and time; do not map N to Argon2id's "pass count t". |
| **bcrypt** | **cost** on an exponential scale: incrementing by one roughly doubles algorithmic work. | Not memory-hard in the Argon2id/scrypt sense. | cost = 12 is not equivalent to Argon2id t = 12; many implementations cap input at 72 bytes. |
| **PBKDF2-HMAC** | **iteration count**: number of PRF rounds. | Primarily CPU-based, not memory-hard like Argon2id/scrypt. | Requires iteration counts per current guidance; do not compare iteration counts directly with Argon2id's t. |

For instance, PBKDF2 with hundreds of thousands of iterations **does not necessarily** resist GPUs better than Argon2id t = 3, because the algorithms and memory footprints differ. Similarly, bcrypt cost = 12 does not mean 12 seconds or 12 iterations in Argon2id's structure.

If another algorithm must be used for compatibility or compliance reasons, choose parameters from **recommendations specific to that algorithm and library**, then assess risk and load in the target environment.

## 5. How to choose time cost for a new system?

There is no single optimal value of t for all services. The design must simultaneously achieve **offline guessing difficulty** and **legitimate login verification capacity** under real load.

Recommended workflow:

1. **Choose a standard algorithm and a maintained library version.** Argon2id is a common choice for new systems if the environment allows. Take a starting (m, t, p) configuration from official documentation and current security guidance.
2. **Set memory cost before or together with time cost.** Resistance against scaling guesses on GPUs/ASICs depends heavily on memory; do not optimize t alone on an overly low m configuration.
3. **Measure hash creation and verification separately.** Test registration, valid/invalid logins, password change, password reset, parameter increases, and legacy hash verification.
4. **Measure on production or equivalent infrastructure.** Personal laptop numbers are insufficient to predict latency on containers, VMs, shared CPUs, or memory-capped systems.
5. **Concurrent load matters as much as single-request latency.** Test with many concurrent requests, observing CPU, RSS/memory, RAM bandwidth, p95/p99 latency, and failure rates.
6. **Document an upgradable policy.** The current configuration is a measured baseline, not an immutable constant; prepare a mechanism to rehash legacy hashes upon successful user login.

An **illustrative** configuration is m = 65,536 KiB (64 MiB), t = 3, p = 1. This is not a guarantee of a specific latency or a minimum security level for every environment. Cross-check OWASP, RFC 9106, and your tech stack requirements before selecting production values.

### Measuring hash and verify in Python

The following example uses **argon2-cffi** (installed via pip) and measures only on a **dummy** password. It was not executed while authoring this document; learners may run it in an authorized test environment to gather measurements.

~~~bash
pip install argon2-cffi
~~~

~~~python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher, Type

TEST_PASSWORD = "day-la-mat-khau-minh-hoa-du-dai-2026"

def benchmark(memory_kib: int, time_cost: int, repetitions: int = 6):
    hasher = PasswordHasher(
        time_cost=time_cost,
        memory_cost=memory_kib,
        parallelism=1,
        salt_len=16,
        hash_len=32,
        type=Type.ID,
    )

    hash_times_ms = []
    verify_times_ms = []

    for _ in range(repetitions):
        start = perf_counter()
        encoded_hash = hasher.hash(TEST_PASSWORD)
        hash_times_ms.append((perf_counter() - start) * 1000)

        start = perf_counter()
        assert hasher.verify(encoded_hash, TEST_PASSWORD)
        verify_times_ms.append((perf_counter() - start) * 1000)

    # Print only metadata and timings; never print passwords or hashes.
    print(
        f"m={memory_kib} KiB, t={time_cost}, p=1 | "
        f"hash median={median(hash_times_ms):.1f} ms | "
        f"verify median={median(verify_times_ms):.1f} ms"
    )

for m in (19456, 65536):
    for t in (2, 3):
        benchmark(memory_kib=m, time_cost=t)
~~~

This code varies **both m and t so learners can observe individual and combined impacts**. Printed timings will vary by machine, background load, and library version; there is no fixed reference output. Six runs and a median only provide an initial exploration and are **insufficient** to determine p95/p99 or high-load capacity.

For production evaluation, add warm-ups, more iterations, latency distributions, concurrent execution, CPU-throttled states, memory pressure, secret-manager latency if using a pepper, and effects of repeated allocations. Never use real passwords in benchmarks or logs.

## 6. Time cost, concurrent RAM, and denial-of-service risk

A slower hash raises guessing cost, but the login server must execute it too. If an endpoint permits unbounded concurrent requests, an adversary can submit many password attempts to exhaust CPU/RAM — a form of **denial of service via resource-intensive password verification**.

Suppose each Argon2id hash uses m = 64 MiB:

~~~text
10 concurrent hashes × 64 MiB = ~640 MiB
20 concurrent hashes × 64 MiB = ~1,280 MiB = 1.25 GiB
40 concurrent hashes × 64 MiB = ~2,560 MiB = 2.5 GiB
~~~

This is **nominal memory for the hashing region**, excluding runtime, threads, request buffers, caches, or other services. Raising t from 2 to 3 does not necessarily increase **RAM per hash**, but can make it hold RAM longer; if incoming traffic does not drop, more requests may overlap or build longer queues.

Defensive layers must accompany a decision to increase t:

- **Multi-dimensional rate limiting** by IP, account, and risk signals; avoid rigid account lockouts that attackers can abuse to block legitimate users.
- **Caps on concurrent hash tasks** matching RAM and CPU budgets; queue with limits or reject gracefully when overloaded.
- **Input and request size limits** before executing expensive hash operations; preserve legitimate password content intact without silent truncation.
- **Distinguish authentication errors from resource errors** in internal telemetry; external responses must not disclose whether an account exists.
- **Protect the entire login flow** with HTTPS/TLS, MFA where appropriate, breached-password checks, and secure session/cookie management.

Never resolve overload by swapping Argon2id for a single SHA-256 pass or by **silently lowering t for new hashes** under attack pressure. Establish clear operational policies, load limits, adequate capacity, and monitoring.

## 7. Changing time cost and upgrading old hashes

As hardware and threat levels evolve, a system may need to raise t or m. The database will still hold hashes created under the older policy. Because the original password **is not stored**, the server cannot produce a new hash from the old hash by editing parameter strings or hashing the old hash.

The common upgrade pattern is **rehashing after a successful login**:

1. Retrieve the stored hash string, containing the algorithm, m, t, p, and original salt.
2. Call **verify** with the password the user just entered; the library must verify using the **parameters stored in the old hash**, without forcing the new t during verification.
3. If verification succeeds, check whether the hash requires upgrading under current policy.
4. If needed, generate a hash **from the password just entered**, using a new salt and current m, t, p.
5. Perform a conditional update anchored on the old hash so as not to overwrite a concurrent password change or reset.
6. Proceed with MFA, account-status checks, and issuing a secure login session.

Example using the **argon2-cffi** API:

~~~python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

current_policy = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    type=Type.ID,
)

def verify_and_maybe_rehash(
    candidate_password: str,
    stored_hash: str,
) -> tuple[bool, str | None]:
    try:
        current_policy.verify(stored_hash, candidate_password)
    except VerifyMismatchError:
        return False, None
    except (InvalidHashError, VerificationError) as exc:
        # Report incident/corrupted hash internally, without logging secrets.
        raise RuntimeError("Cannot verify stored password hash") from exc

    if current_policy.check_needs_rehash(stored_hash):
        # New hash uses new parameters and a new salt.
        return True, current_policy.hash(candidate_password)

    return True, None
~~~

When updating the database, use an equivalent condition:

~~~sql
UPDATE users
SET password_hash = :new_hash
WHERE id = :user_id
  AND password_hash = :previous_hash;
~~~

If zero rows are updated, a concurrent change may have occurred. Reload authentication state and handle per policy; **do not** issue a session based on an old password just reset in another flow. In systems migrating from bcrypt/PBKDF2 to Argon2id, a verifier compatible with the legacy format is needed during the transition, after which verified passwords are rehashed with Argon2id.

**Caution:** The algorithm and parameters inside a hash are data that must be parsed with bounds. Do not allow untrusted hash data to force the server to allocate memory or run loops beyond operational limits. Accept only supported formats, versions, and resource bounds.

## 8. Common misconceptions about time cost

| Misconception | Accurate understanding |
| --- | --- |
| "t = 3 means hashing must take 3 seconds." | t is the pass count; actual duration depends on hardware and m/p. |
| "Just raise t very high; low m is still safe." | Memory hardness depends strongly on m; evaluate **m and t together**. |
| "m must be multiplied by p to know RAM per hash." | In common Argon2 interfaces, m is total hash memory; concurrency across requests is what sums RAM per active hash. |
| "Raising t at server startup immediately makes old hashes stronger." | Old hashes keep old parameters until verified with a valid password and rehashed. |
| "Raising t reduces how often users pick weak passwords." | Hash parameters do not replace password policy; check common/breached passwords and support long passphrases. |
| "bcrypt cost = 12 and Argon2id t = 12 have equivalent strength." | Their cost scales and memory characteristics are completely different and cannot be compared by raw numbers. |
| "Taking more time is always better." | Excessive resource cost causes poor latency, timeouts, and DoS; benchmark and enforce load caps. |
| "Rate limiting is enough to protect stolen hashes." | Rate limiting protects the **online** endpoint; it does not stop **offline** guessing against a DB dump. |
| "Rehash by hashing the old hash string." | You must rehash the **verified original password** with a new salt and new parameters. |

## 9. Operational scenario: should t be increased from 2 to 3?

A service uses Argon2id m = 64 MiB, t = 2, p = 1, and plans to raise t = 3. During peak hours, around 40 concurrent verify calls can occur.

**No conclusion can be drawn just by comparing 2 and 3.** Both configurations consume roughly 64 MiB per task, so 40 tasks require about 2.5 GiB of hashing RAM if run concurrently. t = 3 may keep each task running longer, lowering throughput, growing request queues, or causing memory exhaustion if the system does not cap concurrency.

How to decide:

1. Compare the current configuration against recommended Argon2id guidance to determine whether **m** needs raising alongside or before **t**.
2. Benchmark hash/verify on the target environment with both configurations; evaluate p50, p95/p99, CPU, RSS, concurrent requests, and queue length.
3. Load-test together with rate limiting, hash concurrency caps, and overload shedding; do not test only a single isolated request.
4. If the new configuration meets security and responsiveness requirements, roll out the new policy for newly created passwords while upgrading old hashes upon valid login.
5. Monitor rehash rates, verify failures, timeouts, memory, and response times; maintain a plan for accounts that do not log in for long periods.

### Pre-production checklist

- Selected **Argon2id or an appropriate purpose-built algorithm**, with a unique salt per hash.
- **t, m, p** chosen together based on guidance and benchmarks, not guessed from variable names or fixed numbers.
- Latency and memory measured **under concurrent load** on real infrastructure.
- Login endpoint enforces rate limits, hash concurrency limits, and input size bounds.
- Hashes store complete algorithm, salt, and parameter data to verify legacy records.
- Rehashing occurs only after successful verification, uses conditional updates, and never logs passwords.
- Performance monitoring, CPU/RAM budget alerts, and a parameter review schedule are in place when environments change.

**Takeaway:** Time cost increases the work required to test a single password, while **memory cost** underpins the memory-hard property. Secure design coordinates t with m, p, salts, password strength, and login load controls; there is no single universal t value suitable for every system.

**References:** [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html), and [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Verify documentation and library versions when selecting parameters for production.
