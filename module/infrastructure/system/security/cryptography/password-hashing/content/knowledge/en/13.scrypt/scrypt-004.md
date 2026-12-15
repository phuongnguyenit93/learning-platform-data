# scrypt Parallelization

When configuring scrypt, developers commonly encounter three parameters: **`N`, `r`, and `p`**. Because `p` is called the *parallelization parameter*, it is easy to jump to a false conclusion: “Raising `p` from 1 to 4 means the algorithm runs four times faster across four CPU threads.” In reality, **`p` specifies the number of independent processing branches scrypt executes**, while execution speed and memory usage depend on how the library schedules those branches on the underlying hardware.

The lesson **“scrypt Parallelization”** belongs to the **scrypt** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module covers storing and verifying passwords securely against offline guessing, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, practicing salt usage, cost configuration, hash upgrades, and login flow protection. This lesson focuses on **the meaning of `p`, the effects of changing `p`, its relationship to `N` and `r`, and how to measure and deploy scrypt safely**.

## 1. Recap: What Is scrypt Used For?

**scrypt** is a *password-based key derivation function* (KDF) designed so a single derivation demands considerable **computation** and **memory**. This increases the cost of bulk password guessing when an adversary obtains stored password verifiers.

A scrypt call can be represented as:

```text
derived_key = scrypt(
    password,
    salt,
    N,       # CPU/memory cost
    r,       # block-size parameter
    p,       # parallelization parameter
    dkLen    # number of output bytes
)
```

| Component | Role | Is It Secret? |
| --- | --- | --- |
| Password | User-supplied secret; potentially low entropy | **Yes**, never store in plaintext |
| Salt | Random value unique to each verifier creation | No; stored alongside the verifier |
| `N` | Workload and memory scale of the ROMix stage; typically a power of 2 | No |
| `r` | Block size parameter, affecting ROMix memory and cost | No |
| `p` | Number of independent ROMix branches, affecting total work and parallelizability | No |
| `dkLen` | Length of the derived key, e.g., 32 bytes | No |

When using scrypt for **password verification**, the system must store `N, r, p`, salt, relevant format/version metadata, and the hash output. When using scrypt to **derive an encryption key**, those parameters must likewise be stored to re-derive the key during decryption. scrypt is not a two-way encryption scheme, and a 32-byte derived key **does not turn a weak password into a secret with 256 bits of entropy**.

## 2. What Does `p` Represent Inside scrypt?

According to the structure defined in RFC 7914, scrypt executes three conceptual stages:

1. An initial PBKDF2 step over the password and salt produces data consisting of **`p` blocks**.
2. Each block is processed by a **ROMix** invocation with the same `N` and `r` parameters. These ROMix invocations can be processed **independently of one another**.
3. The processed blocks are concatenated and passed through a final PBKDF2 step to output a key of length `dkLen`.

```mermaid
flowchart TB
    A[Password + salt] --> B[Initial PBKDF2]
    B --> C1[Block B0]
    B --> C2[Block B1]
    B --> C3[Block B2]
    B --> C4[Block B3]
    C1 --> R1[ROMix N, r]
    C2 --> R2[ROMix N, r]
    C3 --> R3[ROMix N, r]
    C4 --> R4[ROMix N, r]
    R1 --> D[Concatenate processed blocks]
    R2 --> D
    R3 --> D
    R4 --> D
    D --> E[Final PBKDF2]
    E --> F[Derived key]
```

This diagram specifically illustrates **`p=4`**. When `p=1` there is one branch; when `p=2` there are two branches. Because the branches do not depend on each other's ROMix output, concurrent execution is possible, **but libraries are not required to spawn `p` OS threads**.

**Key point:** `p` is a parameter defining the **cryptographic workload to compute**, not simply a performance toggle like “number of workers in a thread pool.” One library may execute all branches sequentially, another may distribute them across CPU cores, and GPU implementations may schedule them differently again.

### Distinguishing Three “Parallelism” Concepts

| Concept | Exact Meaning | Example |
| --- | --- | --- |
| scrypt `p` | Number of independent ROMix branches that **a single derivation** must complete | `p=4` creates four branches |
| Program threads / workers | Number of OS or runtime tasks actually running concurrently | A library might run `p=4` on a single thread |
| Concurrent login requests | Number of independent scrypt calls currently served by the server | 100 login requests, each with `p=2` |

These three numbers interact in resource demand, yet **none can substitute for another**. A system may handle 100 concurrent verifications where each uses `p=1`; conversely, a single verification with `p=4` does not guarantee four CPU cores will be utilized.

## 3. How Does Increasing `p` Change Total Work?

Keep the password, salt, `N`, `r`, and implementation fixed. Because each branch executes a ROMix call, increasing `p` generally scales the **ROMix branch workload** nearly proportionally with `p`. Initial/final PBKDF2 steps and overhead also apply, so **measured latency has no universal strictly linear formula**.

```text
Number of ROMix branches = p

With N, r constant:
  total ROMix work ≈ p × single-branch work

If p increases from 1 to 4:
  there are 4 ROMix branches instead of 1
  DO NOT assume latency strictly increases 4× or decreases 4×
```

Suppose a single ROMix takes time `T` under test conditions:

- **Sequential execution:** four branches may take close to `4T` plus overhead.
- **Concurrent execution with ample resources:** four branches may complete closer to `T`, but compute and memory resources must be provisioned for all branches at once.
- **Contended execution:** if CPU cores, memory bandwidth, or RAM are scarce, latency can climb substantially and match neither ideal case.

Raising `p` can **increase attack cost** by increasing total work, yet it should not be treated as the best GPU-resistance lever in every situation. An attacker can also parallelize independent branches as well as distinct candidate passwords. When selecting scrypt parameters, evaluate **`N` and `r` alongside `p`**, rather than cranking up `p` alone as a strength metric.

## 4. scrypt Memory: `N` and `r` Dominate the Core Footprint

A common estimate for the primary working memory of **a single ROMix branch** is:

```text
M_branch ≈ 128 × N × r  (bytes)
```

This approximates the **primary buffer**, excluding auxiliary buffers, runtime overhead, or secondary data structures. With `N=2^15=32768` and `r=8`:

```text
M_branch ≈ 128 × 32768 × 8
         = 33,554,432 bytes
         = 32 MiB
```

Introducing `p` requires separating **total work** from **peak memory**:

| Configuration, fixed `N=2^15, r=8` | ROMix Branches | Core Memory If Run One Branch at a Time | Branch Memory If All Held Simultaneously |
| --- | ---: | ---: | ---: |
| `p=1` | 1 | ≈ 32 MiB | ≈ 32 MiB |
| `p=2` | 2 | ≈ 32 MiB | ≈ 64 MiB |
| `p=4` | 4 | ≈ 32 MiB | ≈ 128 MiB |
| `p=8` | 8 | ≈ 32 MiB | ≈ 256 MiB |

These values sum only **the main ROMix buffer in idealized scenarios**. Initial and final PBKDF2 steps, `p`-block buffers, execution overhead, and library buffer reuse introduce further differences. A sequential implementation can reuse most of the workspace; an implementation running `p` branches concurrently must hold workspace for all active branches simultaneously.

Therefore, saying “**scrypt always uses `128 × N × r × p` bytes of RAM**” is overly simplistic, while saying “**`p` never affects RAM**” is false across implementations. A more accurate statement is:

> Primary working memory per branch is approximately `128Nr` bytes; total peak RAM also depends on how many branches actually run simultaneously and library overhead.

### Diagram of Two Execution Strategies for `p=4`

```text
SEQUENTIAL (reusing workspace):
  time:   [ROMix 0] [ROMix 1] [ROMix 2] [ROMix 3]
  memory: [ ~M ]      [ ~M ]      [ ~M ]      [ ~M ]

PARALLEL (if sufficient CPU and RAM):
  time:   [ROMix 0]
          [ROMix 1]
          [ROMix 2]
          [ROMix 3]
  memory: [ ~M ][ ~M ][ ~M ][ ~M ] simultaneously

Here M ≈ 128 × N × r bytes per branch.
```

This diagram is conceptual and **does not guarantee** which strategy your library chooses. Measure on the exact library version and target server hardware.

## 5. Why Is `p` Not “CPU Thread Count”?

There are three reasons:

1. **Algorithm definition differs from scheduling.** The RFC defines `p` independent ROMix computation groups; it does not mandate that a library spawn `p` threads or processes.
2. **OS and runtime impose their own limits.** A server might only have two vCPUs even when `p=8`, or be handling many concurrent requests so branches contend for CPU time.
3. **Memory may be the bottleneck.** On a host already near its RAM limit, parallelizing branches can trigger OOMs, paging, or reduced throughput.

In code, when an API accepts `p`, treat it as a **KDF parameter**, not a latency-improvement promise. Parameter names like `parallelism` can invite mistaken assumptions unless documentation is read carefully.

**Also avoid confusing scrypt's `p` with Argon2id's `p`.** Both relate to parallelism, yet their internal mechanics and memory allocation models **differ**:

- In scrypt, ROMix branches can be computed independently, each with a workspace of order `128Nr`.
- In Argon2id, `p` defines processing lanes within a single memory structure sized by total parameter `m`; total memory is not simply `m × p`.

Hence, **you cannot directly compare “scrypt p=4” against “Argon2id p=4” using a direct ratio**.

## 6. When Attackers Have GPUs, How Does `p` Help?

When an attacker possesses a copy of password verifiers, they can test candidate passwords **offline**. GPUs excel at executing many independent computations in parallel; two levels of parallelism apply:

- **Across password candidates:** each candidate can be tested independently of every other candidate.
- **Across ROMix branches within one scrypt call:** even for a single candidate, the `p` branches can be computed independently before final aggregation.

scrypt raises attack costs by demanding substantial memory buffers and memory accesses. However, branch-level parallelism **does not disappear** as `p` rises; on suitable hardware, attackers can exploit that exact independence. `N` and `r` play an especially decisive role in setting the memory footprint of each branch.

```mermaid
flowchart TD
    A[Attacker has verifier, salt, and N/r/p] --> B[Select many candidate passwords]
    B --> C[Each candidate has p ROMix branches]
    C --> D[Allocate CPU/GPU and workspaces]
    D --> E[Constrained by compute, memory capacity, and bandwidth]
    E --> F[Compare output against verifier]
    F --> G{Any candidate matches?}
    G -->|No| B
    G -->|Yes| H[Password guessed]
```

There is no universal conversion formula from `N, r, p` to “passwords/sec on GPU.” Actual speed depends on device architecture, VRAM size, memory bandwidth, candidate batching strategy, and implementation. Never take server CPU benchmark figures and declare them to be GPU/ASIC cracking speeds.

The same holds across algorithms:

| Algorithm | Primary Cost Mechanism | Relationship to Parallelism |
| --- | --- | --- |
| **scrypt** | Memory and compute via `N, r, p` | `p` creates independent ROMix branches; concurrent execution varies by implementation |
| **Argon2id** | Memory `m`, time `t`, lanes `p` | `p` controls lanes inside Argon2id's memory layout; different semantics from scrypt |
| **bcrypt** | Work factor scaling roughly `2^cost` | Multiple candidate checks run in parallel; lacks a large memory knob like scrypt |
| **PBKDF2** | Repeated PRF calls, usually HMAC | Independent candidates parallelize readily; cost is primarily computational |

For new systems, **Argon2id** is generally preferred when supported by the runtime and libraries. **scrypt** remains a strong memory-hard password KDF in many scenarios. More important than the algorithm name alone are **sufficiently strong parameters, unpredictable passwords, unique salts, and secure operations**.

## 7. Hands-On: Measuring the Effect of `p` in Python

The Python standard library provides `hashlib.scrypt` for deriving key bytes. This example uses **the same test password, salt, `N`, and `r`**, varying only `p` and measuring elapsed time. Its purpose is to observe library behavior on the current machine, **not to measure cracking speed or certify production parameters**.

```python
import hashlib
import secrets
from statistics import median
from time import perf_counter

PASSWORD = b"lab-only-password-not-used-by-any-account"
SALT = secrets.token_bytes(16)

# Parameters for lab exercise only, not a production recommendation.
N = 1 << 14
R = 8
P_VALUES = (1, 2, 4)
MAX_MEMORY_BYTES = 128 * 1024 * 1024  # API resource limit.
SAMPLES = 5


def derive(p: int) -> bytes:
    return hashlib.scrypt(
        PASSWORD,
        salt=SALT,
        n=N,
        r=R,
        p=p,
        dklen=32,
        maxmem=MAX_MEMORY_BYTES,
    )


for p in P_VALUES:
    measurements_ms = []
    for _ in range(SAMPLES):
        start = perf_counter()
        key = derive(p)
        measurements_ms.append((perf_counter() - start) * 1000)
        assert len(key) == 32

    one_branch_mib = 128 * N * R / (1024 * 1024)
    print(
        f"p={p}",
        f"ROMix_branches={p}",
        f"one_branch_main_memory_MiB={one_branch_mib:.1f}",
        f"median_ms={median(measurements_ms):.1f}",
    )

# Never print derived keys, real passwords, or user verifiers.
```

When running the program, **record the measurement conditions**: Python/OpenSSL versions, CPU model, allocated vCPUs, available RAM, and background load. With `N=2^14, r=8`, primary memory per `128Nr` is roughly **16 MiB for a single branch**. `MAX_MEMORY_BYTES` is an API-level guardrail, **not an actual RSS reading or a commitment that 128 MiB is allocated**.

**Interpreting results accurately:**

- If `p=4` is nearly four times slower than `p=1` on a given runtime, branches are likely executing roughly sequentially or hitting resource constraints.
- If `p=4` is less than four times slower, do not conclude the computation requires less work; the library may be using parallelism or optimization differences.
- If a call is rejected due to `maxmem` or runtime limits, that is a **resource constraint to handle**, not proof that the configuration is cryptographically invalid.
- Never claim `p=4` gives “four times the security.” Real attack cost depends on hardware, full parameter tuning, and candidate ordering.

In real applications, measure both **hash creation** and **verification**, load-test concurrent logins, and track p95/p99 latency, RAM, CPU, timeouts, and error paths. For scrypt, passing `maxmem` to an API never replaces application-level concurrency limits.

## 8. Choosing `p` Together with `N` and `r`, Not in Isolation

scrypt's three parameters create interacting trade-offs:

| Change | Trend Impact | What to Verify |
| --- | --- | --- |
| Increase `N`, keep `r,p` | Memory per branch and workload increase | Valid `N` constraints, memory limits, latency |
| Increase `r`, keep `N,p` | Primary memory per branch scales roughly with `r`, workload increases | RAM, parameter bounds, memory bandwidth |
| Increase `p`, keep `N,r` | More ROMix branches, total workload increases | Concurrent branch execution, CPU, peak memory, latency |
| Increase `N,r,p` together | Can raise cost substantially but increases overload risk | System benchmarks and offline resistance |

A practical selection workflow:

1. **Define the threat model:** assume verifiers/backups are exposed and the attacker has parallel hardware and a guessing budget.
2. **Choose starting parameters from current guidance and constraints:** do not treat lab exercise values as default policy.
3. **Measure per-branch and actual peak memory:** `128Nr` is only an estimation baseline, not a substitute for runtime measurement.
4. **Measure latency and throughput:** test `p` across valid configurations while holding `N,r` fixed to isolate `p`'s effect.
5. **Run concurrent load tests:** many simultaneous verifications can cause CPU/RAM contention even when an isolated run looks fast.
6. **Finalize parameters against security goals and SLOs:** balance offline cost, user experience, and availability, and monitor post-deployment.

```mermaid
flowchart TD
    A[Choose algorithm and threat model] --> B[Propose N, r, p set]
    B --> C[Benchmark single hash/verify]
    C --> D[Measure RAM and concurrent load]
    D --> E{Meets security and SLO targets?}
    E -->|Not yet| F[Adjust parameters or infrastructure]
    F --> B
    E -->|Yes| G[Deploy, observe, plan upgrades]
```

For new products, evaluating **Argon2id** first is sensible since modern guidelines generally prefer it. If scrypt is chosen, however, **configure and benchmark `N, r, p` holistically**, rather than assuming higher `p` is always better.

## 9. Where Should `p` Be Stored for Verification and Upgrades?

**`p` is password verifier metadata**, not a secret. When hashing, the system must store it **alongside salt, `N`, `r`, output length, algorithm/format, and hash value**. If verification parameters differ from creation parameters, the output will differ even when the user enters the right password.

Not every scrypt library returns a self-describing verifier string. For instance, Python's `hashlib.scrypt` returns **raw key bytes** without providing a database record format. When using such an API in authentication systems, the application must carefully manage the record structure or prefer a maintained high-level password-hashing library with a built-in format and `verify` API.

**Illustrative** data structure example:

```json
{
  "algorithm": "scrypt",
  "format_version": 1,
  "n": 32768,
  "r": 8,
  "p": 2,
  "dklen": 32,
  "salt": "<encoded-salt-string>",
  "hash": "<encoded-hash-string>"
}
```

The strings in `<...>` are placeholders, **not valid authentication data**. Never arbitrarily change `p=2` to `p=4` in a stored record: the same password, salt, and other parameters will yield a **different hash**, breaking verification.

### Safe Rehashing Flow

```text
saved = database.get_verifier(user_id)

# Parser strictly restricts algorithm, N/r/p, sizes, and version.
params = parse_and_validate(saved)
ok = verify_scrypt(password_input, params, saved.salt, saved.hash)

if not ok:
    return generic_login_failure()

if policy.needs_rehash(params):
    # New hash using current N/r/p and a fresh random salt.
    fresh = create_scrypt_verifier(password_input, current_policy)
    database.update_if_unchanged(user_id, old=saved, new=fresh)

continue_mfa_and_establish_session()
```

This is **pseudocode** to clarify the logic. Hash comparison must use an appropriate API or constant-time comparison such as `hmac.compare_digest` over equal-length byte buffers. Never concatenate verifier strings in ways susceptible to format ambiguity, never store raw passwords, and never log derived key bytes.

When raising `N, r, p`, verification runs with **stored legacy parameters**. Only after the user enters the correct password can the system compute a new hash with a fresh salt and updated parameters. Storing `p` from day one is mandatory so accounts across parameter generations continue to verify cleanly. For dormant accounts that rarely log in, plan a recovery/password-reset flow if legacy profiles must eventually be retired.

### Preventing Malicious Metadata from Exhausting Resources

If a corrupted record or untrusted input can feed `N=2^30` or huge `r`/`p` values into the library, the application risks excessive RAM or CPU allocation. **Strictly validate parameters and enforce resource caps before calling the KDF**, even when metadata comes from an internal database:

- Accept only algorithms and format versions explicitly supported by the system.
- Restrict `N` to valid powers of two within an evaluated set/range; validate `r,p` before multiplication to avoid overflows and excessive costs.
- Cap salt, hash, and record lengths; apply `maxmem` when supported by the API.
- Cap concurrent hash/verify operations, including when users repeatedly submit wrong passwords.

## 10. `p` and Login System Overload Risks

An **online** attack does not require stealing the database: an attacker can send floods of login requests to force the server to evaluate the KDF. If each request uses a high `p`, total CPU and potentially RAM demand becomes a serious concern.

Suppose each ROMix branch requires roughly **32 MiB of main memory**, and an implementation executing `p=4` branches concurrently requires roughly **128 MiB** for workspaces in a single verification. If the application handles **40 concurrent verifications** under those conditions:

```text
40 × 4 × 32 MiB = 5,120 MiB = 5 GiB
```

This is a **calculation scenario assuming concurrent branch memory**, not a promise that `hashlib.scrypt` or any specific library will allocate exactly 5 GiB. Actual peak memory varies with concurrent branch scheduling, workspace reuse, overhead, and CPU limits. Even so, the example clearly demonstrates **why you must test concurrent logins** rather than only single hashes.

Operational controls to combine:

- **Rate limiting and anomaly monitoring** on login attempts, as well as signup and password change/reset endpoints.
- **Bounded worker pools and queues** to prevent triggering too many memory-heavy KDFs at once.
- **Timeouts and memory caps** on KDF tasks; define load-shedding/backpressure behavior when budgets are exhausted.
- **MFA**, session management, and suspicious-activity alerts to mitigate account takeover when passwords are guessed or reused.
- **DB, backup, and log access controls** to reduce the chance of verifiers being exfiltrated for offline cracking.

Do not treat sudden `p` reductions as the sole fix for overload. Lowering cost makes new verifiers cheaper to guess; evaluate overall design, implementation, and capacity before altering security policy.

## 11. Common Misconceptions About Parallelization

| Misconception | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| “`p=4` means the library opens exactly four threads.” | The KDF defines four branches, not the OS scheduler behavior | Check library docs and benchmark the implementation |
| “Raising `p` from 1 to 4 guarantees 4× speedup.” | Total work increases; actual speed depends on concurrency and hardware | Measure real latency, throughput, and RAM |
| “Larger `p` gives better GPU resistance without increasing `N`.” | GPUs can parallelize branches; per-branch memory is still driven by `N,r` | Evaluate `N,r,p` together against the threat model |
| “scrypt RAM is always `128Nrp`.” | Formula ignores sequential buffer reuse and overhead | Distinguish per-branch RAM from process peak RSS |
| “scrypt `p` and Argon2id `p` work identically.” | Memory layouts and internal semantics differ | Never compare the two `p` values directly |
| “With a salt, you don't need a memory-hard work factor.” | Salts do not make per-guess testing of weak passwords expensive | Both unique salts and strong costs are required |
| “Raising `p` later just means updating metadata.” | Existing hashes no longer match the altered parameters | Verify legacy hashes, then rehash with a fresh salt |
| “One fast hash proves the server handles load.” | Ignores hundreds of concurrent requests and peak RAM | Measure concurrency, p95/p99, and bound queues/workers |
| “Rate limiting stops anyone with the DB from cracking.” | Offline attacks bypass the API | Use a proper KDF and protect verifiers from leaks |

## 12. Applied Scenarios

**Scenario A — A Python API sets `p=4` on a container with only 1 vCPU.** The team assumes four branches will execute simultaneously. **Assessment:** no such guarantee exists. Measure on the real deployment environment; throughput may be bottlenecked by CPU and branch scheduling.

**Scenario B — Raising `p` from 1 to 8 while keeping `N,r` low.** The team believes GPUs will run out of memory. **Assessment:** unlikely. Per-branch memory is primarily set by `128Nr`; branches can run sequentially or concurrently on capable hardware. Evaluate the full parameter set against current guidance.

**Scenario C — A container repeatedly hits OOM during login spikes.** Operations notes that an isolated scrypt call runs fine. **Assessment:** measure under concurrency, bound workers and resources, and inspect implementation peak RAM. Never rely on a single-call benchmark alone.

**Scenario D — Attempting to change `p` without the original password.** The data team plans to update column `p` in the DB. **Assessment:** invalid; it will break verification. Rehash upon valid password entry or use an approved reset workflow.

**Scenario E — Comparing scrypt `p=4` with Argon2id `p=4`.** The team concludes both algorithms use 4× RAM. **Assessment:** incorrect. scrypt uses independent ROMix branches with separate workspaces; Argon2id uses lanes inside a shared total memory budget `m`. Benchmark and evaluate each algorithm in its own terms.

**Scenario F — Weak passwords and a data breach.** Accounts use common passwords, and scrypt has a high `p`. **Assessment:** passwords can still be guessed quickly. Beyond scrypt, block common/breached passwords, encourage unique passwords, enforce MFA, and execute incident response.

## 13. Pre-Deployment Verification Table

| Question | What to Verify |
| --- | --- |
| Is `p` properly understood as scrypt's parallelization parameter? | Number of ROMix branches, not confused with worker threads |
| Is `N` valid and security-reviewed? | Appropriate power of two within library and policy bounds |
| Are `r` and `p` within API validity limits? | Type, range, overflow, and memory-limit checks in place |
| Has per-branch memory been estimated? | `128Nr` bytes as baseline, distinct from peak RSS |
| Has peak RAM been measured under `p` and concurrency? | Data from production-like hardware, not guesswork |
| Have latency, CPU, and throughput been benchmarked? | Compare configs with fixed `N,r` to isolate `p`'s effect |
| Are online DoS defenses in place? | Rate limiting, bounded workers/queues, and monitoring |
| Are `N,r,p`, salt, version, and hash all stored? | Complete metadata to verify across parameter generations |
| Is there a rehash path? | Verify with legacy config, rehash after valid password check |
| Are password verifiers protected from export/logging? | DB, backup, and log access controls plus incident procedures |

## 14. Key Takeaways

- **`p` is the number of independent ROMix branches in scrypt**, not automatically CPU thread count or concurrent login capacity.
- **Holding `N,r` constant, increasing `p` raises total ROMix work**; actual elapsed time depends on implementation and parallel resources.
- **Primary memory per branch is roughly `128Nr` bytes.** Peak memory also depends on concurrent branch execution and overhead; do not blindly apply `128Nrp` across all implementations.
- **Choose `N, r, p` as a combined set.** Memory hardness aims to raise offline guessing costs, not make GPUs impossible or rescue weak passwords.
- **Store `p` alongside salt, `N`, `r`, and hash.** When raising costs, verify legacy configs first and rehash verified passwords with a fresh salt.
- **Security and availability go hand in hand.** Measure RAM, CPU, and latency under concurrent load, bound workers, and protect login flows with rate limiting, MFA, and data access controls.

### References

- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): PBKDF2/ROMix structure, `N,r,p` parameter set, and constraints.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): configuring scrypt, Argon2id, salts, work factors, and hash upgrades.
- [Python — hashlib.scrypt](https://docs.python.org/3/library/hashlib.html#hashlib.scrypt): `n,r,p,dklen,maxmem` API and deriving keys with scrypt.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2 parameters and structure for comparison with scrypt.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): protecting password verifiers, offline guessing resistance, and authentication lifecycle.