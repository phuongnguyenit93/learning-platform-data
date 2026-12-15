# ASICs and password cracking

An **ASIC** (*application-specific integrated circuit*) is an integrated circuit designed to execute one specific task with high hardware optimization. In the context of **password cracking**, an ASIC can be engineered to perform massive numbers of candidate password checks, rather than running a general-purpose program on a CPU. A password hashing algorithm relying solely on fast, low-memory computations often lets an adversary exploit high parallelism and specialized hardware.

This lesson belongs to the **Memory hardness** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The goal is to explain why **memory requirements** can raise costs when attackers use GPUs, FPGAs, or ASICs for offline password guessing, while the server must still sustain acceptable login performance. This is part of the broader problem of secure password storage and verification, combining **Argon2id, scrypt, bcrypt, PBKDF2**, per-record salts, work factors, hash upgrades, and full authentication-flow protection.

> **Key takeaway:** Memory hardness does not make an algorithm "ASIC-immune." It forces an attacker to factor in memory capacity, bandwidth, access latency, and silicon area/hardware cost per attempt, rather than merely multiplying compute cores.

## 1. How do attackers guess passwords offline?

Consider a system storing records containing a password hashing algorithm, salt, cost parameters, and hash result. If the database is stolen, an attacker can run checks on their own infrastructure without submitting each candidate password to the login API:

```text
Obtained table of hashes and salts
              |
              v
Select candidate list: common passwords,
mangling rules, or generated strings
              |
              v
For each candidate and corresponding salt:
    PasswordKDF(candidate, salt, parameters)
              |
              v
Compare against leaked hash
       |                  |
     match             mismatch
       |                  |
Candidate found      Try next candidate
```

This is **offline guessing**: website rate limiting, CAPTCHA, and temporary account lockouts do not directly limit the number of computations on the attacker's machines. Whether guessing succeeds depends on **the user password distribution**, **the stored hashing algorithm and parameters**, **the adversary's compute/memory capacity**, and the **time and budget** they are willing to spend.

A long randomly generated password differs in unpredictability from a long password built from familiar phrases. Memory hardness raises the cost of testing one candidate; it **does not add entropy** to the password a user chose.

### Why can massive batches of attempts run?

Candidate checks are usually independent across inputs and salts, so an attacker can partition work across many devices or processing units. If the checking function uses only a tiny amount of memory, adding more compute cores can deliver huge throughput. Conversely, if each check requires a large RAM region and frequent accesses to it, adding cores alone is no longer enough: the adversary needs more **memory and data-transfer subsystems**.

## 2. How do CPUs, GPUs, FPGAs, and ASICs differ?

| Hardware | Strengths | Constraints to consider for memory-hard password hashing |
| --- | --- | --- |
| **CPU** | Flexible, has caches, suited for diverse workloads and control flow | Concurrent hashes and RAM bandwidth remain bounded; legitimate servers pay the cost too |
| **GPU** | Very many processing threads, capable of high throughput on parallel workloads | Available memory capacity and bandwidth per device/thread, access contention, and scheduling create bounds; can still run memory-hard algorithms |
| **FPGA** | Reconfigurable logic, optimized pipelines and specific operations | Logic, on-chip memory, and external memory interfaces are finite resources; efficiency depends on the specific design |
| **ASIC** | Custom silicon dedicated to one algorithm, capable of optimizing power, area, and operations/sec | Large memory and data buses must be laid out or interfaced; silicon area, power, design, and fabrication costs can be high |

There is no absolute rule that "GPUs are always faster than CPUs" or "ASICs always win on every algorithm." Results depend on the algorithm, implementation version, parameters, memory subsystem, investment scale, and metric compared: **single-attempt latency**, **attempts per second**, **energy per attempt**, or **cost per attempt**.

### 2.1. What can an ASIC optimize?

For fast hashes, an ASIC can strip away unnecessary general-purpose CPU components and deploy many parallel compute circuits. When the working state is small, the circuit can keep data in registers or on-chip memory, reducing latency and external RAM access costs.

For memory-hard functions, each hashing unit may need to process a data region far larger than small registers or caches. ASIC designs then typically face trade-offs:

- **On-chip memory:** fast access, yet consumes substantial silicon area and cost at large capacities.
- **Off-chip memory:** can provide higher capacity, yet demands appropriate interfaces, bandwidth, power, and packaging.
- **Number of parallel compute units:** adding hashing cores helps little if they all stall waiting on memory or contend for bandwidth.
- **Memory reduction:** designers may try recomputing intermediate data instead of storing it; this can raise execution time and operation counts.

Memory hardness aims to make those choices **more expensive** across many hardware architectures, rather than claiming ASICs cannot be built for Argon2id or scrypt.

## 3. What precisely is memory hardness?

A *memory-hard* function is designed to **exploit a substantial amount of memory** during computation while penalizing attempts to use less memory with extra time or computational work. Depending on formal definitions and algorithm design, memory hardness can be analyzed under different memory and time models.

Three factors must be distinguished:

1. **Working memory capacity:** how many bytes per hash are required for state blocks and intermediate data?
2. **Memory bandwidth:** how much data per second can the system transfer between compute units and memory?
3. **Latency and access pattern:** which data addresses must the algorithm wait for; how effectively can accesses be predicted, batched, or parallelized?

An algorithm that merely **allocates a lot of RAM without using it in a constraining dependency structure** does not necessarily provide corresponding security benefits. Memory hardness depends on computational design, data-access patterns, and feasible time–memory trade-offs, not solely on requested byte allocation.

### 3.1. What is a time–memory trade-off?

A **time–memory trade-off** reduces active memory usage by recomputing previously generated data. Illustrative example:

```text
Approach A: keep intermediate blocks in RAM
    -> requires more memory
    -> accessing computed blocks again is faster

Approach B: keep only a fraction of intermediate blocks
    -> reduces memory
    -> when a discarded block is needed, must recompute it
    -> spends extra time / operations
```

An adversary with an ASIC may find **recomputation** cheaper than placing vast RAM inside a particular design. Therefore, when comparing attack costs one must not measure only "how much RAM is allocated," but examine the **trade-off curve** between memory, operations, and runtime. A sound algorithm seeks to prevent memory-cutting strategies from yielding overly large cost advantages.

Memory hardness **does not force** all attempts to run strictly serially and does not eliminate all optimizations: valid parallelization, circuit specialization, and software tuning remain possible.

## 4. Analyzing Argon2id, scrypt, bcrypt, and PBKDF2

| Algorithm | Design focus and parameters | When the adversary has specialized hardware |
| --- | --- | --- |
| **Argon2id** | Tunable memory `m`, passes `t`, parallelism `p`; combines two memory-access modes in design | Puts pressure on memory capacity/bandwidth for parallel attempts; optimizations and time–memory trade-offs still exist |
| **scrypt** | Uses a memory-intensive structure, tunable `N`, `r`, `p` | Bounded by both compute and memory; costs shift with parameter choices and hardware |
| **bcrypt** | Uses a Blowfish-based derivation function, tunable `cost` on a logarithmic scale | Can make attempts CPU-intensive, yet does not require large memory capacities like Argon2id/scrypt; watch input limits in many implementations |
| **PBKDF2-HMAC** | Repeats a PRF for a configured iteration count, storing salt and PRF identifier | Increases operations per candidate but generally exerts low memory pressure, making it friendlier to parallel hardware than well-configured memory-hard designs |

**Argon2id** is typically preferred for new deployments when trustworthy libraries and suitable resources exist. **scrypt** is a useful memory-hard choice when it fits deployment needs. **bcrypt** and **PBKDF2** still appear in systems with specific compatibility or standards requirements. Never judge ASIC resistance purely by **algorithm name**; overly low parameters can make even a memory-hard algorithm cheap.

### 4.1. How does Argon2id use memory?

Argon2id processes memory blocks in a deterministic structure, with access phases combining **data-independent** and **data-dependent** properties. This aims to balance protection against certain *side-channel* risks and memory–time optimization attacks studied in the literature.

Three main parameters:

- `m` (*memory cost*): working memory for **one hash call**; in `argon2-cffi`, `memory_cost` is measured in **KiB**.
- `t` (*time cost*): number of passes over memory. Changing `t` affects runtime/compute cost; not all cost scaling is linear in every environment.
- `p` (*parallelism*): number of lanes/parallelism **inside one hash call**. Total memory `m` is not multiplied again by `p` when `m` already denotes whole-invocation memory per the API.

Increasing `p` can let a single hash use more processing resources to finish faster, while simultaneously reducing how many independent jobs the server can handle. **Do not assume raising `p` increases ASIC resistance.**

### 4.2. How does scrypt use memory?

scrypt has common parameters `N`, `r`, and `p`; the core working memory typically scales close to:

\[
\text{Memory} \approx 128 \times N \times r\ \text{bytes}
\]

This is an estimate for **the main working section**, excluding implementation overhead and the effects of processing `p` chunks. `N` usually must satisfy library-specific constraints; `N,r,p` configurations must be tested on real infrastructure. Never compare scrypt's `N` directly against Argon2id's `m` as if they shared the same meaning.

### 4.3. bcrypt and PBKDF2 still provide work factors

Not being memory-hard **does not mean** bcrypt/PBKDF2 fail to slow attackers down. bcrypt increases work as `cost` rises; incrementing by one roughly doubles operations. PBKDF2 increases PRF iterations; for a fixed implementation, runtime typically scales with iteration count.

However, they can allow **higher attempt density** on specialized hardware when memory is not a severe bottleneck. Algorithm choice must follow the threat model, applicable standards, and migration capability; never substitute raw SHA-256 or a fast hash with a prepended salt.

## 5. Calculating parallel cost: memory is a finite resource

Suppose each Argon2id hash needs `64 MiB` of working memory, and a device has **8 GiB (8,192 MiB)** of RAM **exclusively available for hashing**. An upper bound by **capacity** on concurrent hashes can be estimated as:

\[
\left\lfloor \frac{8192\ \text{MiB}}{64\ \text{MiB/hash}}\right\rfloor = 128
\]

That is at most **128 concurrent calls under ideal capacity**, ignoring overhead, reserved memory, and all other bottlenecks. **Do not** infer the hardware achieves 128 hashes per unit time: throughput is still constrained by RAM bandwidth, processors, scheduling, and single-hash duration.

If `memory_cost` per hash increases:

| Memory per hash | Ideal concurrency bound with 8 GiB | Interpretation conditions |
| ---: | ---: | --- |
| 16 MiB | 512 | By memory capacity alone |
| 32 MiB | 256 | Excluding processing time |
| 64 MiB | 128 | Excluding bandwidth and overhead |
| 128 MiB | 64 | Requires further load and RAM testing |
| 256 MiB | 32 | Does not guarantee proportional effectiveness across all hardware |

These numbers serve to **illustrate the relationship between capacity and parallelism**, not to recommend setting `memory_cost` to a specific figure. For ASICs, RAM capacity and interfacing memory chips carry economic and engineering costs; for GPUs, on-device memory is also finite. With large clusters, an adversary can still buy more devices, so a single capacity division cannot predict total attack capability.

### 5.1. Bandwidth and latency matter too

Two devices with the same 8 GiB of RAM do not necessarily run Argon2id at the same speed. One with high bandwidth and strong concurrent access handling can be much more efficient; another with plenty of RAM but narrow bandwidth will stall. Thus memory hardness is evaluated not merely from `memory_cost` and total GB of RAM, but from **algorithm–hardware architecture interaction**.

For ASICs, SRAM area/off-chip data buses, power draw, and memory packaging can pose cost barriers. Still, advances in memory technology and circuit design can lower costs over time; **memory hardness is a relative advantage**, not a timeless invariant level of protection.

## 6. Is ASIC cracking completely blocked by Argon2id?

**No.** Claims like "ASICs cannot crack Argon2id" or "only CPUs can compute scrypt" are false. ASICs can implement the required operations and memory, so one must evaluate **hardware and resource costs for a given throughput**. Memory-hard designs force scaling up attempts to replicate expensive components rather than tiny compute circuits alone.

Several limitations must be kept in mind:

1. **Common passwords remain weak:** if the secret is among the first candidates an attacker tests, very high speed is unnecessary to find it.
2. **KDF cost can be set too low:** using Argon2id with inadequate memory and time can forfeit much of the expected benefit.
3. **Adversary optimization evolves:** more devices, higher bandwidth, optimized libraries, time–memory trade-offs, or new ASIC designs can drive down cost per attempt.
4. **Adversaries can bypass hashing:** phishing, malware, leaked tokens, or logs containing plaintext passwords bypass the hash layer entirely.
5. **Defensive resources are also finite:** overly heavy configurations risk login bottlenecks and DoS, especially under spikes of unauthenticated requests.

A sound assessment therefore does not rely on a standalone "ASIC-resistant" label, but evaluates **expected attack cost**, password unpredictability, defensive overhead, and upgradability.

## 7. Choosing parameters to resist cracking without causing DoS

In an authentication service, every password registration, change, or verification consumes real resources. The goal is to set costs that make offline attacks more expensive while preserving acceptable latency and stability.

### Tuning workflow

1. **Define the load model:** peak logins, workers/processes/containers, genuinely available RAM, and acceptable endpoint latency.
2. **Consult current policy and maintained libraries:** check active security guidance and version-compatible parameters. Do not copy a "standard config" verbatim without checking applicability.
3. **Start with a feasible memory-hard configuration:** pick `m` fitting the RAM and concurrency budget; then measure `t` and `p` in the actual environment.
4. **Measure hash and verify separately, then under concurrent load:** track median, p95/p99, CPU, RSS/peak RAM, queue length, throughput, out-of-memory errors, and end-to-end API response time.
5. **Test abusive conditions:** attackers can send bursts of invalid logins to force the server to spend CPU/RAM. Apply rate limiting, admission control, concurrent hashing caps, and appropriate timeouts.
6. **Maintain upgradability:** store algorithm, salt, parameters, and hash in a clear format; implement verify and rehash upon successful login; provide a reset path for dormant accounts.

No single `m`, `t`, or `p` value is universally optimal across all services, hardware, and eras. Nor should hashing cost be **arbitrarily lowered under load** for new passwords, as that creates inconsistently weak hashes. Protect throughput via job limits and resource management.

### 7.1. Illustrative Python Argon2id benchmark

This example uses `argon2-cffi` (`pip install argon2-cffi`). The program **uses only a dummy password** and returns timings; it never prints hashes or passwords. Its purpose is to illustrate timing a single hash, not to serve as a concurrent production load benchmark.

```python
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher


def benchmark_argon2id(
    memory_kib: int = 65536,
    time_cost: int = 3,
    parallelism: int = 1,
    runs: int = 5,
) -> tuple[float, float]:
    if runs < 1:
        raise ValueError("runs must be greater than 0")

    hasher = PasswordHasher(
        memory_cost=memory_kib,  # KiB, e.g., 65536 KiB = 64 MiB
        time_cost=time_cost,
        parallelism=parallelism,
        salt_len=16,
    )
    password = "only-a-local-test-password"
    warmup = hasher.hash(password)
    assert hasher.verify(warmup, password)

    hashing_ms = []
    verifying_ms = []
    for _ in range(runs):
        start = perf_counter()
        stored = hasher.hash(password)  # fresh salt, do not log
        hashing_ms.append((perf_counter() - start) * 1000)

        start = perf_counter()
        assert hasher.verify(stored, password)
        verifying_ms.append((perf_counter() - start) * 1000)

    return median(hashing_ms), median(verifying_ms)


# Run on a test machine under a controlled RAM budget:
# median_hash_ms, median_verify_ms = benchmark_argon2id()
# Also measure RAM, bandwidth, and concurrent load with appropriate tools.
```

**Limitations of the example:** sequential single-process timing does not reflect memory bandwidth, concurrency, container pressure, or ASIC exploitation potential. `memory_kib=65536`, `time_cost=3`, and `parallelism=1` are strictly illustrative parameters, not immutable recommendations. During evaluation, test across multiple configurations on production-equivalent machines—never on real accounts.

### 7.2. Parameter decision record table

| Information | What to record? | Why? |
| --- | --- | --- |
| Algorithm and library version | E.g., Argon2id and exact package version | To reproduce results and manage upgrades |
| Hash parameters | `m, t, p` or `N,r,p`, `cost`, iteration count | To capture the exact cost chosen |
| Hardware and service limits | CPU, RAM, container memory limit, worker count | To prevent invalid cross-environment comparisons |
| Latency and throughput | Median/p95/p99 verify, verifications per second | To verify UX and serving capacity |
| Resources at high load | Peak RSS, CPU, bandwidth, queue, OOM errors | To prevent DoS or unexpected degradation |
| Migration policy | When to rehash, when to require reset | To avoid keeping obsolete hashes indefinitely |

## 8. Rehashing: increasing memory hardness over time

Suppose today a system accepts `Argon2id(m=32768 KiB,t=2,p=1)`, and after benchmarking and risk review decides on a stronger new configuration. You cannot merely edit the `m` metadata in old hash strings: the outputs were generated under the original parameters.

Standard workflow:

1. Upon receiving a login password, call the `verify` API against **the currently stored hash string**, which contains the old salt and parameters.
2. If the password is correct and the version/cost no longer meets policy, call `hash` with the entered password to produce a **new hash and new salt**.
3. Update the hash in the database **conditionally**, only if the record has not changed between read and write, avoiding overwriting a concurrent password change.
4. Track the remaining ratio of legacy hashes via metadata rather than logging hashes; for dormant accounts or disallowed formats, use a secure password reset flow.

For many Argon2id libraries, the flow can be illustrated as:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


current = PasswordHasher(memory_cost=65536, time_cost=3, parallelism=1)


def verify_and_maybe_rehash(password: str, stored_hash: str):
    try:
        current.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False, None

    if current.check_needs_rehash(stored_hash):
        return True, current.hash(password)
    return True, None


# If new_hash is not None, update the DB with compare-and-swap:
# UPDATE ... WHERE account_id = ? AND password_hash = old_stored_hash
# Never log password or new_hash.
```

This `argon2-cffi` example handles compatible Argon2 formats supported by the library. If the legacy system used bcrypt or PBKDF2, you must dispatch to the **matching legacy verify library**, and then use the verified password to generate an Argon2id hash. Never pass the old hash string as the password input to "upgrade" it and treat that as equivalent to rehashing the original password.

## 9. Scenario questions and common reasoning errors

### Scenario A: ASIC with many cores but little memory

A group wants to design a high-core-count ASIC to run password hashing. Their target algorithm requires a large memory region and frequent reads of intermediate blocks. They propose adding more cores while keeping total memory capacity/bandwidth fixed.

**Analysis:** adding cores does not guarantee proportional throughput gains. Hashing units may lack independent RAM or contend over shared bandwidth, causing stalls. The group can either add memory or use recomputation strategies; each option carries its own cost. Real-world speed cannot be inferred from core count alone.

### Scenario B: "Our server takes 300 ms, so an attacker gets at most 3 tries/sec"

An engineer concludes this from a single-instance verify benchmark.

**Analysis:** false, because that figure is **latency on one configuration**; an attacker can deploy multiple machines, multiple cores, GPUs/ASICs, or custom optimizations. Evaluate adversary budget, throughput, and memory characteristics instead of taking the reciprocal of a single timing measurement.

### Scenario C: raising RAM while forgetting concurrent load

A service raises `memory_cost` from 64 MiB to 256 MiB while concurrency is capped at 32 tasks. Ignoring overhead, working memory changes as:

\[
32 \times 64\ \text{MiB} = 2\ \text{GiB}
\qquad\longrightarrow\qquad
32 \times 256\ \text{MiB} = 8\ \text{GiB}.
\]

**Analysis:** if an instance lacks sufficient RAM budget, the new configuration can trigger OOMs, delays, or degraded availability. Load-test and cap tasks, rather than treating higher `memory_cost` as unconditionally "better."

### Scenario D: using Argon2id with an easily guessed password

A user picks a very common password; the service uses Argon2id with a unique salt and fairly resource-intensive parameters.

**Analysis:** an attacker can find the candidate very early, avoiding billions of attempts. Memory hardness raises cost **per attempt**, without altering the probability that a user picked an already common password. Support random passwords, strong passphrases, and block breached passwords.

### Scenario E: confusing salt with memory cost

A team claims `salt_len = 16` (16 bytes) means the hash requires 16 MiB of RAM, and concludes raising salt length to 64 bytes will make ASICs four times harder.

**Analysis:** incorrect. **Salts** isolate hashes and defeat precomputed lookup tables; **memory cost** is the working memory region required by the algorithm. Increasing salt length does not increase `memory_cost` and does not quadruple hashing cost in that manner.

### Design review checklist

- [ ] Clearly distinguish offline guessing from online logins; do not rely on rate limiting to protect leaked hashes.
- [ ] Understand CPU/GPU/FPGA/ASIC bounds and memory capacity, bandwidth, and latency costs.
- [ ] Select a purpose-built password hashing algorithm; never substitute raw SHA-256.
- [ ] Each hash creation has a unique random salt; salts are not confused with peppers or memory cost.
- [ ] Parameters for Argon2id/scrypt or other algorithms are benchmarked on production-like environments.
- [ ] Measure latency, throughput, concurrency, RAM, and login bottleneck/DoS risk.
- [ ] Hash format stores complete algorithm, parameters, and salt for safe verification and rehashing.
- [ ] Passwords, tokens, peppers, and hash values are never written to logs/debug/telemetry.
- [ ] Have a workflow to upgrade cost and migrate legacy hashes via matching-algorithm verification.

**Conclusion:** ASICs can boost password-guessing efficiency through custom hardware optimization, yet **memory-hard password hashing** forces attack scaling to pay extra costs for memory and data-access subsystems. Argon2id and scrypt aim to reduce parallel-hardware advantages within appropriate models; they do not guarantee stopping every ASIC. Practical protection comes from **hard-to-guess passwords + per-record salts + appropriate algorithm/cost + login system controls + rehashing policies over time**.
