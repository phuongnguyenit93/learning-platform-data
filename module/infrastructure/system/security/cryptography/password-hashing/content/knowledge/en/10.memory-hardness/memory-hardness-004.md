# Parallelism: parallelism in password hashing and memory hardness

## 1. Why does parallelism matter when protecting passwords?

Suppose a service stores passwords using a fast hash algorithm such as SHA-256. When the database is leaked, an attacker can run thousands or millions of **independent** password guesses across multiple CPU cores, GPUs, or specialized hardware. Login attempt limits on the API do not slow down those guesses because they run on a copy of the data.

**Memory hardness** is a property where each computation requires substantial memory and has data-access dependencies; scaling to many concurrent computations demands extra memory capacity and bandwidth rather than merely adding compute units. That is one reason Argon2id and scrypt are useful for protecting passwords against offline guessing.

However, **memory-hard does not mean non-parallelizable**. Argon2id also has a parameter called `p`, usually referred to as *parallelism*. Therefore, we must clearly distinguish: "one hash using multiple processing lanes" and "an attacker testing many passwords simultaneously" are two different concepts.

This lesson belongs to the **Memory hardness** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. We will clarify parallelism at each layer, how to interpret Argon2id's `m`, `t`, and `p` parameters, compare with bcrypt, scrypt, and PBKDF2, and practice choosing cost settings and upgrading hashes for authentication infrastructure.

## 2. Three types of parallelism to distinguish

| Layer | Concurrent unit | Who controls it? | Security and operational meaning |
| --- | --- | --- | --- |
| **Inside a single hash** | Multiple *lanes* within one Argon2id calculation | Parameter `p` and library implementation | Can utilize multiple cores to reduce latency of one hash, yet still consumes resources for that single verification |
| **Across login requests** | Multiple password verification tasks across accounts | Application, queues, thread pools, concurrency caps | Directly impacts CPU/RAM load, wait times, and DoS resilience |
| **Across attack candidates** | Many candidate passwords tested on a hash dump | The attacker and their hardware | Determines offline guessing throughput; memory and bandwidth constraints must be assessed |

Suppose a system chooses Argon2id with `p=4`:

- **One** call to create or verify a hash can utilize up to multiple processing lanes for **that single computation** per the specification.
- **Ten** concurrent login requests spawn ten separate verifications; they do not merge into one computation with `p=40`.
- An attacker can execute **many thousands of independent candidates** according to their infrastructure capacity, regardless of each hash's `p` value. They still must compute the stored algorithm and parameters for each candidate.

A conceptual diagram:

```mermaid
flowchart TD
    A["One target password hash"] --> B["Many independent candidate passwords"]
    B --> C["Attempt 1: Argon2id(m, t, p)"]
    B --> D["Attempt 2: Argon2id(m, t, p)"]
    B --> E["Attempt N: Argon2id(m, t, p)"]
    C --> F["Each attempt has internal lanes"]
    D --> F
    E --> F
    F --> G["Contention over capacity, RAM bandwidth, and compute"]
```

This diagram does not imply attempts must be scheduled using the exact same number of physical threads: libraries and hardware platforms can schedule lanes differently.

## 3. Why does memory hardness constrain parallel scaling?

With fast cryptographic hashes, each computation typically needs very little memory and huge numbers of independent attempts can run on high-compute hardware. With **Argon2id/scrypt**, each attempt must also process a significant working memory region. To run more concurrent attempts, an attacker must address all of:

1. **RAM/VRAM capacity:** each attempt requires a working memory region corresponding to the algorithm and configuration.
2. **Memory bandwidth:** many concurrent attempts reading/writing memory can make memory rather than CPU the bottleneck.
3. **Latency and data dependencies:** not all steps can be freely reordered or skipped without paying a penalty.
4. **Hardware and power costs:** memory that is large enough, fast enough, and concurrently accessible is also a costly resource.

This represents **increasing the economic cost of guessing**, not proof that GPUs/ASICs are helpless against memory-hard algorithms. Attackers can distribute across many machines, exploit hardware characteristics, and trade off time against memory in certain ways.

### Memory capacity bound example

Suppose an Argon2id configuration uses roughly **64 MiB of working memory per computation**. A device with **8 GiB of available memory dedicated solely to these computations** has a theoretical capacity limit of approximately:

```text
8 GiB / 64 MiB = 128 concurrent computations
```

**128 is not actual throughput.** The OS, libraries, auxiliary data, CPU limits, memory bandwidth, allocator overhead, and scheduling can make the effective concurrency considerably lower. Nor can how long a single computation takes be deduced from this capacity division.

If the memory cost **per hash** increases from 64 MiB to 128 MiB while the device's memory supply stays constant, the *capacity-based* limit halves. Yet actual wall-clock time and attempts/second **do not necessarily** halve: that still depends on bandwidth utilization, CPU, and the algorithm.

**Engineering conclusion:** evaluating offline guessing difficulty requires examining **per-candidate cost and achievable parallelism**, rather than merely asking "how many milliseconds does one hash take on my laptop?".

## 4. Understanding `m`, `t`, and `p` accurately in Argon2id

Argon2id combines memory-access strategies of the Argon2 family for password hashing. Three main parameters:

| Parameter | Unit and meaning | Common misconception |
| --- | --- | --- |
| `m` — *memory cost* | Memory footprint for **one complete hash operation**, usually declared in KiB | "`p=4` means `m` must be multiplied by four" |
| `t` — *time cost* | Number of passes over the memory structure (*passes*) | "`t=3` means exactly three seconds" |
| `p` — *parallelism* | Number of working *lanes* in the Argon2 structure, enabling parallel processing | "`p=4` makes the hash four times safer or serves four times as many logins" |

In Argon2's structure, memory is partitioned across lanes; independent work within each slice can execute in parallel, while cross-stage dependencies enforce synchronization constraints. **`m` indicates total memory for the hash call, not MiB allocated per lane.**

Two illustrative configurations:

```text
A: Argon2id(memory_cost=65536 KiB, time_cost=3, parallelism=1)
B: Argon2id(memory_cost=65536 KiB, time_cost=3, parallelism=4)
```

Both A and B require roughly **64 MiB for one hash call** per parameter `m`. B has four lanes; **it does not automatically become 256 MiB**. In practice, total process memory also depends on library overhead and active threads.

A hash string format may contain:

```text
$argon2id$v=19$m=65536,t=3,p=4$[salt-base64]$[hash-base64]
```

This is purely an **illustration of the PHC structure**, not a complete hash string for verification. The salt is random data unique to each hash; `m`, `t`, `p`, and the salt are stored publicly alongside the hash. The verifier must use **the exact historical parameters from the record** before considering a hash upgrade.

### Does increasing `p` help or weaken the system?

This cannot be answered solely from the number `p`.

- On a machine with multiple cores and sufficient RAM bandwidth, raising `p` **can** lower latency for **a single** hash because part of the work runs in parallel.
- Raising `p` can also increase busy threads/cores per **each** verification, reducing how many login requests can run concurrently and causing memory contention.
- Once CPU or memory bandwidth is saturated, increasing `p` may yield **no improvement** or even degrade latency/throughput.
- For an attacker, lanes of a single hash can also be computed in parallel. Increasing `p` **is not** a linear security multiplier by `p`.
- `p` is an algorithmic parameter affecting the hash output. When changing configurations, stored hashes must be verified using their old parameters; you cannot alter `p` in metadata and expect the verifier to still succeed.

Therefore, do not assume `p=1` is always faster, `p=4` is always safer, or `p=8` always utilizes eight cores efficiently. Measure in reality with `m`, `t`, and `p` **together**.

## 5. Comparing the meaning of parallelism across algorithms

Password hashing algorithms all aim to raise password-guessing cost, though their resource controls differ.

| Algorithm | Cost tuning | Relation to parallelism | Notes |
| --- | --- | --- | --- |
| **Argon2id** | `m`, `t`, `p` | `p` is the lane count inside **one** hash; `m` is that hash's total memory | Often preferred for new systems when supported by libraries and infrastructure |
| **scrypt** | `N`, `r`, `p` | `p` controls the number of independent computational chunks; memory/thread allocation depends on implementation | Memory-hard; scrypt's `p` parameter **does not mean the same thing** as Argon2's `p` |
| **bcrypt** | `cost`, usually exponential round count | One hash has no lane parameter like Argon2; **different candidates** can still run concurrently | Watch the common 72-byte input limit and actual library costs |
| **PBKDF2-HMAC** | `iterations` with PRF/HMAC | Each derivation has sequential dependent steps; **independent candidate passwords remain parallelizable** | Increases CPU cost but is not memory-hard like Argon2id/scrypt |
| **Direct SHA-256** | No dedicated password-hashing work factor | Very favorable for large-scale parallel computation | Do not use standalone for password storage, even with a salt |

In scrypt, `N` and `r` heavily govern memory/work per computational chunk, while `p` increases total work that can be processed via independent chunks. **Never copy a set of `N,r,p` numbers into Argon2's `m,t,p`**: identical parameter names do not guarantee identical units or effects.

With bcrypt or PBKDF2, lacking a `p` parameter **does not** force an attacker to test passwords serially. They can run **independent** attempts across many cores or machines. Hence the critical distinction is not just whether one hash supports multiple threads, but **the minimum resources needed to test many candidates concurrently**.

### Salt and pepper do not replace memory hardness

- **Salt** must be random and unique per hash; it prevents accounts with the same password from sharing identical digests and reduces the effectiveness of precomputed tables. Salt does not make a fast hash memory-hard.
- **Pepper**, if present, is a secret kept outside the database. It can protect in cases where only hashes leak without the secret, though it requires key management and rotation. If the pepper leaks, KDF cost and password quality remain the primary lines of defense.
- **MFA** and rate limits protect the online login flow; they do not directly slow offline attempts against a copied database.

## 6. Choosing parameters to satisfy both security and login load

A system must answer **two questions simultaneously**:

1. How much CPU/memory/bandwidth will each password candidate cost an attacker?
2. When many users verify concurrently, does the server have enough RAM/CPU to serve them without self-inflicted denial of service?

### 6.1. Practical benchmarking workflow

1. **Select a maintained algorithm and library.** For new systems, usually evaluate Argon2id first; consult current security guidance for baseline costs.
2. **Hold `m` and `t` fixed and compare `p`** across a few meaningful values, such as 1, 2, 4. Measure hash and verify timings on target hardware; do not assume raising `p` improves linearly.
3. **Experiment with changing `m`/`t` alongside `p`** to find a balance between offline cost and acceptable latency. Check minimum configurations on weaker nodes in the cluster as well.
4. **Measure under realistic concurrent load**: p50/p95/p99 latency, verifications/second throughput, peak memory, memory bandwidth, CPU, queues, and timeout rates.
5. **Test abuse scenarios**: bursts of failed logins, parallel bot requests, or extremely long inputs. Ensure quotas, input size limits, concurrency limits, and monitoring work properly.
6. **Store configuration inside the hash** and maintain an upgrade path for legacy accounts. Re-evaluate periodically when hardware or threat models change.

Never benchmark only **a single isolated hash** on a development machine and use that result as the production configuration. A `p` value that reduces single-call latency can sometimes reduce total cluster login throughput because calls contend for CPU cores or RAM bandwidth.

### 6.2. Server-side concurrency limits

Suppose a service sets `m=64 MiB` per verification. If 100 concurrent calls are allowed on one node, the theoretical working set alone is roughly **6.25 GiB**, before counting application RAM, caches, connections, and library overhead.

A preliminary limit on concurrent hash operations is:

```text
max_concurrent_by_memory
    <= floor(memory_budget_for_hashes / memory_per_hash)
```

This is only a **capacity limit**. You must still measure CPU, lane/thread counts, bandwidth, and latency to set a lower cap if required. When `p` increases, nominal total RAM for **each** Argon2id call stays governed by `m`, but parallel CPU execution demand may rise.

Useful mechanisms include: bounded queues, a semaphore/thread pool for KDF tasks, rate limiting by IP/account, and monitoring. If capacity is full, return an appropriate service error or throttle safely; never silently switch to a faster hash or weaken security parameters to speed up logins.

## 7. Python practice: comparing `p=1`, `p=2`, and `p=4`

This example uses `argon2-cffi` to time creating and verifying **one** password hash with the same `m` and `t` but varying `p`. The library generates a random salt automatically and packs algorithm, parameters, and salt into the hash string.

```python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher

SAMPLE = "chi-la-mat-khau-demo-khong-su-dung-thuc-te"


def benchmark_one_parallelism(p: int, repeats: int = 3) -> dict:
    hasher = PasswordHasher(
        time_cost=3,
        memory_cost=65536,  # KiB = 64 MiB for the ENTIRE hash call
        parallelism=p,
        hash_len=32,
        salt_len=16,
    )
    hash_times = []
    verify_times = []

    for _ in range(repeats):
        start = perf_counter()
        stored = hasher.hash(SAMPLE)
        hash_times.append(perf_counter() - start)

        start = perf_counter()
        assert hasher.verify(stored, SAMPLE)
        verify_times.append(perf_counter() - start)

    return {
        "p": p,
        "hash_median_ms": round(median(hash_times) * 1000, 1),
        "verify_median_ms": round(median(verify_times) * 1000, 1),
    }


for lanes in (1, 2, 4):
    print(benchmark_one_parallelism(lanes))
```

**How to interpret results:**

- Timing values are **measured on the machine running the code**, not a predetermined benchmark. Results can differ on bare metal, VMs, containers, shared CPUs, or different library builds.
- Three iterations are only illustrative. When selecting production parameters, run many iterations after warm-up and check tail latency, RAM, and concurrent requests.
- Measure and print only **timings**, never log passwords, real hashes, or sensitive tokens into operational logs.
- `p=4` may or may not be faster than `p=1` on a given machine; this test **does not yet prove** which configuration resists offline brute force better or handles concurrent load better.
- Do not run heavy load tests casually on production servers; use a resource-capped staging environment.

### Verifying legacy hashes and upgrading when parameters change

The `p` parameter is part of the stored hash metadata. When changing the active configuration, **verify using the historical algorithm and parameters first**, and rehash only when the user-entered password verifies successfully:

```python
from argon2.exceptions import InvalidHashError, VerificationError

current = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


def verify_and_upgrade(
    stored_hash: str, candidate_password: str
) -> tuple[bool, str | None]:
    try:
        # verify() reads m, t, p, and salt from stored_hash.
        current.verify(stored_hash, candidate_password)
    except (VerificationError, InvalidHashError):
        return False, None

    if current.check_needs_rehash(stored_hash):
        # Generate new salt and store current m/t/p parameters.
        return True, current.hash(candidate_password)
    return True, None
```

If a new hash is produced, the backend should update the record inside a transaction or with the condition "old hash still equals the verified value" to avoid overwriting a concurrent password change. Legacy accounts stored with bcrypt, PBKDF2, or scrypt require a compatible verifier for their historical format, then transition to the new format after successful authentication or password reset.

**You cannot take an old hash string and directly edit `p=1` to `p=4`** to upgrade it. Changing a parameter alters the computation; generating a valid new hash requires the original password at login or a legitimate reset.

## 8. Misconceptions and consequences

| Claim | True or false? | Explanation |
| --- | --- | --- |
| "`p=4` means one hash uses four times as much RAM as `p=1` if `m` stays unchanged" | **False** | `m` is the nominal total memory for one Argon2id call; lanes share this memory budget |
| "`p=4` always makes hashing four times faster" | **False** | Depends on CPU cores, memory, synchronization, library, and concurrent load |
| "Increasing `p` also increases offline resistance fourfold" | **False** | Attackers can exploit parallel lanes too; evaluate actual resources and overall parameters |
| "Memory-hard means GPUs cannot crack" | **False** | GPUs/ASICs can still run it, though they incur extra memory and bandwidth costs |
| "One request with `p=4` equals four requests with `p=1`" | **False** | One multi-lane hash differs from four independent hash calls |
| "Rate limiting stops a tool testing hashes stolen from the database" | **False** | Service rate limits only govern online requests |
| "Unique salts solve the large-scale parallel guessing problem" | **Insufficient** | Salts prevent sharing outputs across records, but each candidate can still be tested against its known salt |
| "Raising `m` infinitely is the safest approach" | **False** | Excessive cost can trigger DoS and prevent the service from serving legitimate users |

### Scenario analysis

An authentication server has 8 CPU cores, limited RAM for the verification tier, and heavy login traffic at the start of the workday. The development team chooses Argon2id with `m=65536 KiB`, `t=3` and raises `p` from 1 to 8 assuming "using more cores will be both faster and more secure."

Points to evaluate before deploying:

1. Does **single-hash latency** actually decrease when raising `p` on that exact CPU, library, and deployment environment?
2. Does **throughput under concurrent requests** increase, or do verifications fight over the same eight cores and build longer queues?
3. Each verification still needs roughly **64 MiB per `m`**, so are RAM, memory bandwidth, and overhead sufficient for the permitted concurrency?
4. If bots generate many failed logins, how do concurrency caps, rate limits, and overload shedding behave?
5. When the `p` configuration changes, how will stored hashes be verified and **upgraded** without locking out users?

**Guided answer:** there is no basis to conclude `p=8` is optimal purely from CPU core count. You must benchmark both single tasks and concurrent load, choose `m,t,p` according to risk and real capacity, cap concurrent KDF jobs, and gradually upgrade hashes after valid logins.

## 9. Self-check questions

1. In Argon2id, is `p` the number of lanes in one computation or the number of concurrent login requests the app accepts?
2. If `m=65536 KiB` and `p=4`, does each hash require 64 MiB or 256 MiB of nominal memory?
3. Why does memory hardness make large-scale attacks more expensive without rendering GPUs powerless?
4. Why is measuring the latency of a single verify call insufficient to pick `p` for a system with high login concurrency?
5. Can scrypt's `p` be interpreted and set to the same numeric value as Argon2id's `p` without checking differences?
6. Does a system using bcrypt or PBKDF2 without a lane parameter stop an attacker from checking many candidate passwords in parallel?
7. Why can setting the cost too high cause denial-of-service issues for the service itself?
8. When migrating `p=1` to `p=2` for new hashes, why can't you just edit the metadata of stored hashes?
9. What distinct roles do salt, pepper, rate limiting, and MFA play compared to memory hardness?

**Key takeaway:** **parallelism** appears at three layers: lanes inside one password hash, multiple verifications on the server, and multiple candidate passwords tested concurrently by an attacker. Argon2id uses `m` for **total memory per hash**, `t` for passes, and `p` for lanes; raising `p` does not equate to linear RAM scaling or automatic security gains. To resist offline guessing, combine a memory-hard algorithm with per-record salts, benchmarked parameters, hard-to-guess passwords, and a hash-upgrade workflow. To protect the online service, add concurrency caps, rate limits, MFA, and secure session management.

### References

- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — lane structure, `m,t,p` parameters, and memory-hardness goals.
- IETF, [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — `N,r,p` parameters and scrypt design.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — algorithm selection, salts, peppers, work factors, and cost tuning.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — password storage and verification guidance.
