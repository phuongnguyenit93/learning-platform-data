# Hardware Benchmarking: Choosing a Password KDF Suited for Real Servers

**Chapter:** Benchmarking  
**Topic:** Hardware Benchmarking  
**Module Scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — securely storing and verifying passwords against offline guessing threats; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning work factors, upgrading hashes, and protecting the login flow.

## Learning Objectives

After this lesson, learners can:

1. Explain why the same password KDF performs differently across CPUs, RAM configurations, architectures, and deployment environments.
2. Recognize hardware factors affecting Argon2id, bcrypt, scrypt, and PBKDF2: CPU microarchitecture, instruction sets, caches, RAM bandwidth, NUMA, and power/thermal limits.
3. Design fair benchmarks across KDFs without conflating cost parameters or weakening the security profile for speed.
4. Distinguish hash time, verify time, wall-clock latency, CPU time, throughput, memory footprint, and p95/p99.
5. Benchmark on physical machines, VMs, containers, and cloud instances with production-like configurations.
6. Measure single-request performance, concurrent load, mixed workloads, and peak traffic separately.
7. Produce reproducible benchmark reports containing hardware configuration, OS, runtime, libraries, KDF parameters, and measurement date.
8. Interpret results to select a work factor that meets security policy, latency SLOs, CPU/RAM budgets, and KDF DoS resistance.
9. Determine when to re-benchmark after changing CPUs, RAM, runtimes, container quotas, libraries, or cloud instance families.
10. Use Python examples to measure hash/verify for Argon2id, bcrypt, scrypt, and PBKDF2 without printing passwords or verifiers.

## 1. Why Benchmark by Hardware?

Password KDFs are intentionally designed to consume resources. When storing a password, the server creates a verifier using a chosen algorithm and work factor. During login, the server must run the corresponding computation to verify the password entered by the user.

A configuration can run fast on a developer laptop yet slow down in a production container because:

- Laptops have high-clock desktop CPUs, whereas containers run on shared cloud CPUs.
- Developer machines have multi-channel, high-bandwidth RAM; production VMs may have limited memory bandwidth.
- Containers are constrained by CPU quotas or memory limits.
- Cloud instances can have different CPU generations despite having the same vCPU count.
- Native libraries may be compiled with different compiler flags or instruction sets.
- Runtimes, kernels, hypervisors, and schedulers introduce different overheads.
- CPUs experience thermal throttling or power limits under sustained load.
- Many concurrent KDF requests contend for cache, RAM, and CPU.

Therefore, **a KDF's speed is not a constant of the algorithm**. It is the outcome of the specific algorithm, parameters, implementation, input profile, hardware, and workload.

### Two Distinct Decisions

Benchmarking supports two decisions:

1. **Security profile:** selecting the algorithm and parameters that meet the offline-guessing resistance policy.
2. **Deployment capacity:** determining the hardware, concurrency, and instance count needed to serve logins within the SLO.

Do not invert this order by picking the lowest cost just to fit an existing server. If the hardware cannot meet the security profile, change capacity or serving architecture—do not automatically weaken password verifiers.

## 2. How Does Hardware Affect KDFs?

### CPU Architecture and Microarchitecture

CPUs differ in:

- Physical core count and hardware threads.
- Instruction pipelines, execution ports, and cache hierarchies.
- SIMD/vector instructions.
- Instruction sets that accelerate cryptographic primitives.
- Base/turbo frequencies and power limits.
- Efficiency when running multiple concurrent tasks.
- Per-core performance and ability to sustain long-running loads.

Two instances both advertised as 8 vCPUs do not necessarily deliver the same KDF throughput. A vCPU is a platform allocation unit; it does not always equal an independent physical core.

### RAM and Memory Subsystem

For Argon2id and scrypt, RAM is a critical design component. Results can depend on:

- Available RAM capacity.
- Number of memory channels.
- Memory bandwidth.
- Memory latency.
- Cache size and cache miss rate.
- NUMA topology and memory allocation placement.
- Memory pressure from other workloads.
- Page faults, swapping, and cgroup memory limits.

A machine with a fast CPU but low memory bandwidth may fail to scale Argon2id throughput proportionally with core count.

### CPU Cache

Memory-hard KDFs have working sets larger than CPU cache. Cache still matters, but you cannot assume the entire memory cost fits inside L1/L2/L3. When many verifications run concurrently, working sets compete for cache and the memory controller.

### NUMA

On multi-socket servers or NUMA nodes, accessing memory from a remote node can be slower than local memory. Thread placement, process affinity, and allocator behavior can cause latency to vary across benchmark runs.

### Thermal and Power Management

Turbo boost can help short benchmarks, but sustained workloads heat the CPU and reduce clock speeds. A laptop may achieve great results during a brief warm-up and then slow down markedly over a few minutes. Servers can also hit power caps or thermal policies.

**A benchmark lasting only a few seconds does not represent sustained login load.**

## 3. Four KDFs React Differently to Hardware

No single CPU type is optimal for all password KDFs. Measure each algorithm on the target hardware and implementation.

| KDF | Primary Work | Notable Hardware Influences | What to Measure |
| --- | --- | --- | --- |
| **Argon2id** | Memory-hard, multiple passes over memory blocks | RAM bandwidth/latency, CPU, cache, NUMA, parallelism | Wall latency, CPU time, peak memory, concurrency |
| **scrypt** | Memory-hard ROMix with Salsa20/8 | RAM capacity/bandwidth, cache, CPU | Peak memory, memory pressure, throughput |
| **bcrypt** | Iterative EksBlowfish key setup across rounds | CPU/core performance, compiler/library implementation | Verify/hash latency, CPU utilization |
| **PBKDF2-HMAC** | Iterating PRF/HMAC by iteration count | CPU, HMAC implementation, instruction acceleration | CPU time, throughput, latency distribution |

### Argon2id

Argon2id combines properties of Argon2i and Argon2d to balance side-channel resistance and resistance to parallel GPU attacks. Common parameters:

- m: memory cost.
- t: time cost / number of passes.
- p: parallelism.
- Salt and output length.

Increasing memory cost can reduce how many verifications run concurrently within a given RAM limit. Increasing time cost generally increases processing work. Parallelism affects how the algorithm splits lanes/threads; real-world effectiveness depends on CPU and library.

Do not assume higher `p` is linearly faster or linearly more secure. Benchmark the full `(m, t, p)` tuple and concurrency.

### scrypt

scrypt uses memory-hard ROMix and has parameters `N`, `r`, `p`. Core memory is commonly approximated as `128 × N × r` bytes, though implementations add overhead. `N`, `r`, and `p` must be validated before verification so malformed encoded verifiers cannot force the application to allocate excessive RAM.

A machine with high RAM bandwidth can process scrypt substantially differently from a memory-bandwidth-throttled VM.

### bcrypt

bcrypt has a cost factor typically stored inside the encoded hash. Core work grows roughly exponentially as cost increases by one unit. It primarily creates CPU load; core count, per-core performance, and how the native library is built have a clear impact.

Traditional bcrypt implementations have a 72-byte input limit. Benchmarks must use the same input profile as production and record library behavior; increasing cost does not fix truncation.

### PBKDF2-HMAC

PBKDF2 iterates a PRF such as HMAC-SHA-256 for a number of iterations. It primarily consumes CPU. Native libraries can benefit from HMAC optimizations and instruction sets on certain CPUs, so two CPU generations can yield different results even with identical core counts.

PBKDF2 is not memory-hard like Argon2id/scrypt. A faster PBKDF2 result on one CPU does not prove equivalent resistance to GPUs/ASICs.

## 4. Do Not Compare Cost Numbers Directly

KDF parameters have different meanings:

| KDF | Example Parameter | Cannot Be Interpreted As |
| --- | --- | --- |
| Argon2id | m=65536 KiB, t=3, p=1 | “Cost 3” equivalent to bcrypt cost 3 |
| bcrypt | cost=12 | “12” equivalent to 12 iterations |
| scrypt | N=32768, r=8, p=1 | “N=32768” equivalent to 32768 PBKDF2 rounds |
| PBKDF2-HMAC | 600000 iterations | “600000” equivalent to an Argon2 memory cost level |

These numbers merely illustrate parameter representations, **not a table of equivalent security configurations**.

A sound benchmark must:

1. Determine the security guidance/policy for each scheme.
2. Select one or more policy-valid profiles.
3. Benchmark each profile on the target hardware.
4. Compare latency, CPU, RAM, and throughput across those profiles.
5. Eliminate configurations that fail security requirements, even if they are faster.
6. Choose hardware/capacity that satisfies both security and availability.

Do not lower iterations/memory/cost just to make a comparison table look nicer. Do not call two configurations “security-equivalent” merely because they have the same latency.

## 5. Define Benchmark Questions Before Measuring

Before running benchmarks, define concrete objectives.

| Question | Appropriate Measurement |
| --- | --- |
| How long does one verify take on one core? | Single-operation latency and CPU time |
| How many logins can one instance handle? | Sustained throughput under concurrency |
| Does Argon2id cause OOM? | Peak RSS, memory pressure, concurrency |
| Is the KDF hitting CPU throttling? | CPU quota/throttled time |
| Where do users perceive slowness? | Full login p50/p95/p99 |
| Does rehashing cause spikes? | Mixed verify + new hash workload |
| Is cloud instance A or B better? | Same profile, same harness, same load |
| How can replicas scale? | Per-instance capacity × replica budget, with headroom |
| Does upgrading the library change performance? | A/B benchmark with same hardware and parameters |
| Does a newer CPU accelerate PBKDF2? | Same implementation/profile across different CPUs |

Never run a benchmark without knowing what decision the results will inform. If you only need single-request latency, do not extrapolate production throughput from a sequential measurement.

## 6. Distinguish Hash Time and Verify Time

During registration or setting a new password, the application generates a verifier. During login, the application verifies the candidate password against the stored verifier.

| Operation | Content | Benchmark Needed? |
| --- | --- | --- |
| Hash/create | Generate salt and derived verifier | Yes |
| Verify | Recompute KDF and compare result | Yes |
| Parse encoded verifier | Parse scheme, version, and parameters | Yes, in production path |
| Rehash decision | Check whether verifier needs upgrade | Can measure separately, usually very small |
| CAS/database update | Write new verifier and revision | Measure in integration/full-flow |
| Full login | Lookup + verify + MFA/risk/session | Mandatory for product SLO |

For many KDFs, hash and verify perform nearly the same KDF work when using identical parameters, but API wrappers, parsing, random salt generation, and comparison can introduce different overheads. Do not assume the two operations are strictly identical.

### Benchmark the High-Level API Production Uses

A low-level function can measure pure KDF cost. However, production typically calls a high-level API with encoded formats, parsers, validation, exception mapping, and policy checks. Include all three:

- Low-level microbenchmark to understand primitive cost.
- Realistic API benchmark to measure the production code path.
- End-to-end test to measure DB, network, MFA, and session overhead.

## 7. Benchmark Environment Must Be Fully Described

A result is only meaningful when you know where it was measured.

### CPU

Record:

- Vendor/model/family where possible.
- Socket count, physical cores, and logical processors.
- vCPU quota and CPU affinity.
- Base/turbo frequency or power policy if observable.
- Relevant instruction set flags.
- CPU generation and virtualization platform.

Do not simply write “8 cores” if it is actually 8 vCPUs on a cloud VM.

### RAM

Record:

- Total RAM.
- RAM available to the process/container.
- Memory limit and memory reservation.
- Memory channels/speed if known.
- NUMA nodes.
- Swap policy.
- Peak RSS and memory pressure during the test.

### Runtime and Software

Record:

- OS and kernel version.
- Container image/base image.
- Language runtime and version.
- KDF package/library version.
- Native crypto provider and build options.
- Compiler/build flags if self-built.
- Container CPU/memory quota.
- Benchmark harness commit/version.

### Cloud/VM

Record:

- Instance family/size.
- Dedicated/shared/burstable class if known.
- CPU credit state for burstable instances.
- Region/zone.
- Hypervisor/host class if disclosed by the provider.
- Autoscaling/placement behavior.
- Noisy-neighbor signals if observable.

Do not include secrets, passwords, salts, verifiers, or tokens in benchmark reports.

## 8. Laptop, VM, Container, and Cloud Benchmarks Are Not the Same

| Environment | Points to Watch |
| --- | --- |
| Developer laptop | Short-term turbo, thermal throttling, power saver, background tasks |
| Physical workstation/server | NUMA, memory channels, BIOS power profile, CPU affinity |
| Self-managed VM | vCPU scheduling, hypervisor, noisy neighbors |
| Container | CPU quota, throttling, memory limit, cgroup version |
| Cloud general purpose | CPU generation, shared host, instance family |
| Cloud burstable | CPU credits and performance degradation once credits deplete |
| Serverless | Cold start, runtime lifecycle, concurrency model, memory/CPU coupling |

### Container CPU Quota

A container allocated 4 vCPUs can still be throttled once it exhausts its quota within a period, even when the host has idle CPU. This causes latency jitter and lower-than-expected throughput.

### Burst Workloads

Burstable cloud instances can run fast briefly using CPU credits. Short benchmarks easily produce overly optimistic numbers. Run sustained workloads long enough to observe behavior when credits drop or run out.

### Noisy Neighbors

VMs may share a physical host with other workloads. If results vary widely across runs, inspect CPU steal time, throttling, host contention, and scheduling. Never treat one anomalous run as the sole baseline.

## 9. Standardize Input and Salt in Benchmarks

For fair comparison:

- Use the same synthetic password fixture across all schemes.
- Use an input profile equivalent to production, including encoding/normalization.
- Use scheme/library-appropriate salt lengths and generate a fresh salt when benchmarking hash.
- For verify, generate a verifier once and measure repeated verifications against that record.
- Do not put real passwords or production verifiers into the harness.
- Do not use an empty salt or a fixed salt as a production configuration.
- Do not print passwords, salts, or derived digests in output.

Key points to watch:

### Hash Benchmark

Each hash operation should use a fresh random salt to reflect the real verifier-creation path. Salt generation is usually cheap relative to the KDF, but if the production API generates the salt internally, benchmark that full API.

### Verify Benchmark

To measure verify, pre-generate a valid verifier fixture. Then measure repeated verification of the correct candidate. If measuring mismatch, create a separate benchmark with an incorrect candidate; do not mix the two results without explicitly noting it.

### Input Length

Different password lengths can affect some implementations, especially bcrypt and input preprocessing. Record the fixture's length bucket without recording plaintext. Do not benchmark solely with very short passwords if production supports long passphrases.

## 10. Warm-Up, Repetitions, and Latency Distribution

A single measurement is insufficient for drawing conclusions.

### Warm-Up

Warm-up helps eliminate initial runtime, dynamic library, allocator, cold-cache, and JIT initialization costs. However, do not warm up so long that you inadvertently hide cold-start behavior that needs to be measured.

### Repetitions

Run enough iterations to obtain a distribution. Report:

- Minimum: for reference only.
- p50/median: typical experience.
- p95: important tail latency.
- p99: stricter tail latency.
- Mean: useful for total CPU demand, but sensitive to outliers.
- Standard deviation or spread: stability.

### Why Minimum Does Not Represent Production

Minimums typically happen when the machine is idle, caches are hot, and the CPU is in a favorable state. Real users experience queues, schedulers, contention, and network latency. Do not choose a cost based solely on best-case minimum.

### Do Not Overheat the Machine and Stop Early

Record test duration and monitor thermal/power state. A longer benchmark showing CPU downclocking or rising memory pressure provides valuable data, not noise to discard.

## 11. Single-Thread and Concurrent Benchmarks

These two benchmark types answer different questions.

### Single-Thread/Single-Operation

- Measures latency of one hash/verify operation.
- Useful for understanding baseline cost and minimum UX latency.
- Does not reflect instance-wide throughput.
- Does not reveal RAM and CPU contention at peak.

### Concurrent/Sustained

- Runs multiple KDF operations concurrently.
- Measures throughput, queueing, p95/p99, CPU, and RAM.
- Better reflects login peak.
- Exposes memory bandwidth bottlenecks, CPU throttling, and OOM.

### Do Not Increase Concurrency Unboundedly

A memory-hard KDF operation can use tens of MiB or more depending on policy. Adding workers can initially raise throughput and then cause latency to spike, RAM to saturate, and the system to swap/OOM.

Find the concurrency cap via load testing against the SLO and resource budget, not by increasing threads until the machine becomes unresponsive.

## 12. CPU Time, Wall Latency, and Throughput

These three quantities cannot substitute for one another:

| Metric | Interpretation |
| --- | --- |
| CPU time | Total CPU execution time spent on the operation |
| Wall-clock latency | Elapsed time the caller waits |
| Throughput | Number of operations completed per second |
| CPU utilization | Proportion of CPU capacity currently used |
| Queue wait | Time spent waiting for a worker before KDF |
| In-flight | Number of KDF operations executing concurrently |

A KDF with 200 ms wall latency does not necessarily consume exactly 0.2 CPU-seconds. If the library uses multiple threads, total CPU time can be higher. If the process is throttled or waiting on memory bandwidth, wall time can be higher without a proportional increase in CPU work.

### Capacity Example

If a benchmark measures an average verify consuming 0.10 CPU-seconds and peak traffic is 50 verifications/second:

~~~text
CPU demand ≈ 50 × 0.10
           = 5 CPU-seconds/second
~~~

That is roughly 5 core-equivalents dedicated to KDF if workload is steady and CPU-time measurement is accurate. To keep utilization under 65%, more than 5 cores are needed, plus room for web runtime, DB, TLS, MFA, telemetry, and headroom.

This is only an initial estimate. Confirm with concurrent load testing.

## 13. Memory Benchmarking for Argon2id and scrypt

For memory-hard KDFs, peak memory per operation directly governs concurrency.

~~~text
KDF memory budget
= container memory limit
  − application baseline
  − other workloads
  − safety margin

Memory-based concurrency ceiling
≈ floor(KDF memory budget / measured peak memory per KDF)
~~~

This is a preliminary ceiling; CPU, bandwidth, latency SLO, and allocator overhead may force a lower cap.

### How to Measure Memory

- Process peak RSS/working set.
- Container memory usage.
- `cgroup` `memory.current`/`memory.peak` where available.
- Major/minor page faults.
- Swap-in/swap-out.
- OOM kills and memory pressure.
- Memory bandwidth/cache counters if supported by hardware and tooling.

Do not use total host RAM as the memory budget for a container. A container may have a much lower limit.

### Argon2id Memory Cost and Observed RSS

KDF memory cost is an algorithmic parameter, not the exact single figure by which process RSS increases. There is runtime, allocator, native library, thread stack, and concurrent-request overhead. Measure peak memory under realistic workloads.

### scrypt Memory

Core memory is commonly estimated as `128 × N × r` bytes for a single ROMix instance, but implementation and `p`/concurrency can raise the total footprint. Check library semantics and measure empirically; do not rely solely on the formula.

## 14. CPU Counters and Profiling

If permissions allow in the benchmark environment, hardware performance counters help explain why a KDF is slow:

- Cycles and instructions.
- Instructions per cycle (IPC).
- Cache references/misses.
- Branch misses.
- Context switches.
- CPU migrations.
- Page faults.
- CPU steal/throttled time.
- Memory bandwidth or uncore counters if supported.

### Platform Tools

- Linux: `perf`, `time`, `pidstat`, `vmstat`, and cgroup metrics.
- Windows: Performance Monitor, ETW/WPA, and appropriate profiling tools.
- macOS: Instruments and Activity Monitor for basic observation.
- Cloud: provider metrics for CPU credits, throttling, memory, and instance health.

Illustrative Linux example:

~~~bash
/usr/bin/time -v python benchmark_password_kdf.py
perf stat -e cycles,instructions,cache-misses,context-switches \
  python benchmark_password_kdf.py
~~~

Available counters and permissions depend on the kernel, CPU, and system configuration. Not all cloud/container environments permit `perf` counters. Do not run heavy profiling on production without a plan.

## 15. Separate Primitive Benchmarks from Full Login Benchmarks

KDF microbenchmarks measure the cryptographic portion, while real logins also include:

~~~text
HTTP parsing
  → rate limit/admission
  → DB lookup
  → parse verifier
  → KDF verify
  → optional rehash
  → MFA/risk check
  → session issuance
  → response
~~~

Measuring only the KDF cannot predict full login latency. Conversely, if full login is slow, do not conclude the KDF is the bottleneck without separating spans/timings.

Maintain three tiers:

1. **KDF microbenchmark:** pure hash/verify and resource cost.
2. **Auth service benchmark:** DB lookup, policy checks, worker pool, rehash, and KDF.
3. **End-to-end benchmark:** client, network, gateway, MFA, session store, and overall latency.

Ensure tracing never collects passwords, reset tokens, or encoded verifiers.

## 16. Benchmark Against the Production Request Mix

Real traffic does not consist solely of identical Argon2id verifications.

A realistic mix may include:

- Current Argon2id login.
- Legacy bcrypt/scrypt/PBKDF2 login.
- Successful login requiring rehash.
- Wrong-password login.
- Signup.
- Password reset.
- Password change.
- Non-existent account if dummy verification is used.
- MFA challenge and session issuance.

### Why the Mix Matters

A successful legacy request may run an old verify plus create a new hash. Signup/reset create a new hash. A post-incident reset burst can create a load profile very different from normal logins.

Benchmarks containing only current-hash verifications can underestimate CPU/RAM demand during migrations or recovery campaigns.

### Reporting the Request Mix

Document the proportion of each operation type in the test. Use synthetic accounts representing scheme/cost buckets; never use a production credential dump as a benchmark dataset.

## 17. Selecting Hardware: Look Beyond Core Count

A hardware comparison table should include:

| Attribute | Instance A | Instance B | Instance C |
| --- | --- | --- | --- |
| CPU generation/model | Record actual | Record actual | Record actual |
| vCPU / physical cores | Specify type | Specify type | Specify type |
| RAM | Capacity | Capacity | Capacity |
| Memory bandwidth | If measurable | If measurable | If measurable |
| NUMA | Topology | Topology | Topology |
| CPU quota/throttle | Observe | Observe | Observe |
| Runtime/library | Same version | Same version | Same version |
| Argon2id profile | Same tuple | Same tuple | Same tuple |
| bcrypt profile | Same cost | Same cost | Same cost |
| scrypt profile | Same N/r/p | Same N/r/p | Same N/r/p |
| PBKDF2 profile | Same PRF/iterations | Same PRF/iterations | Same PRF/iterations |
| p95 verify latency | Measure | Measure | Measure |
| Verify throughput | Measure | Measure | Measure |
| Peak RSS | Measure | Measure | Measure |
| CPU-seconds/op | Measure | Measure | Measure |

Only vary hardware in an A/B comparison; hold KDF parameters, library versions, runtime, input profile, repetitions, and concurrency constant. If multiple variables change at once, you cannot tell what caused an improvement.

## 18. Benchmarking Cloud Instances and CPU Credits

Cloud instances with the same vCPU count can differ in CPU generation, memory bandwidth, dedicated/shared characteristics, and quotas. Burstable instances can use CPU credits to burst briefly.

### Testing Burstable Instances Properly

1. Record CPU credit state before the test.
2. Run warm-up and sustained workload.
3. Monitor credits during the test.
4. Record CPU throttling/credit exhaustion.
5. Measure latency and throughput before and after credits deplete.
6. Repeat under equivalent conditions.

If a benchmark runs while credits are full and stops before credits deplete, the results do not represent sustained peak performance.

### Region and Placement

The same instance family in different regions may land on different hardware generations over time. Record region/zone and inspect actual CPU info where the provider allows.

Do not include sensitive internal instance metadata or account IDs in public benchmark reports.

## 19. Benchmarking Containers and Orchestration

In Kubernetes/container runtimes:

- CPU request is used by the scheduler for placement, not necessarily as a hard cap.
- CPU limit can cause throttling when a process exceeds its quota.
- Memory limit can cause the container to be OOMKilled.
- Pod density and noisy neighbors affect results.
- Node autoscaling and scheduling can alter underlying hardware across runs.
- Sidecars/telemetry agents consume shared resources.
- CPU pinning/Guaranteed QoS can yield different results than BestEffort/Burstable QoS.

### Record

- Pod CPU request/limit.
- Pod memory request/limit.
- Node instance type and CPU model.
- Container runtime/kernel/cgroup version.
- Number of replicas and worker cap.
- Sidecar resource usage.
- CPU throttled periods/time.
- Pod restart/OOM events.
- Placement/NUMA if observable.

Benchmarking on a host machine and applying the numbers directly to a container with tighter quotas is a common mistake.

## 20. Python Benchmark Harness: Argon2id, bcrypt, scrypt, and PBKDF2

The example below measures hash and verify latency separately using real libraries. It uses a synthetic password fixture, a fresh random salt for each hash, and never prints passwords, salts, digests, or encoded verifiers.

Install external dependencies beyond the standard library:

~~~bash
python -m pip install argon2-cffi bcrypt
~~~

### Script

~~~python
import argparse
import hashlib
import hmac
import json
import math
import platform
import secrets
import statistics
import sys
import time

import bcrypt
from argon2.low_level import Type, hash_secret_raw


def percentile_ms(values, percentile):
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index] / 1_000_000


def measure(operation, warmups, repetitions):
    for _ in range(warmups):
        operation()

    samples_ns = []
    for _ in range(repetitions):
        start = time.perf_counter_ns()
        operation()
        samples_ns.append(time.perf_counter_ns() - start)

    total_seconds = sum(samples_ns) / 1_000_000_000
    return {
        "samples": len(samples_ns),
        "p50_ms": percentile_ms(samples_ns, 0.50),
        "p95_ms": percentile_ms(samples_ns, 0.95),
        "p99_ms": percentile_ms(samples_ns, 0.99),
        "mean_ms": statistics.mean(samples_ns) / 1_000_000,
        "throughput_ops_s": len(samples_ns) / total_seconds,
    }


def build_argon2id(args, password):
    def create():
        salt = secrets.token_bytes(16)
        digest = hash_secret_raw(
            secret=password,
            salt=salt,
            time_cost=args.argon_time,
            memory_cost=args.argon_memory_kib,
            parallelism=args.argon_parallelism,
            hash_len=32,
            type=Type.ID,
        )
        return salt, digest

    record = create()

    def verify():
        salt, expected = record
        actual = hash_secret_raw(
            secret=password,
            salt=salt,
            time_cost=args.argon_time,
            memory_cost=args.argon_memory_kib,
            parallelism=args.argon_parallelism,
            hash_len=32,
            type=Type.ID,
        )
        if not hmac.compare_digest(actual, expected):
            raise RuntimeError("Argon2id fixture verification failed")

    return create, verify


def build_bcrypt(args, password):
    def create():
        return bcrypt.hashpw(
            password,
            bcrypt.gensalt(rounds=args.bcrypt_cost),
        )

    record = create()

    def verify():
        if not bcrypt.checkpw(password, record):
            raise RuntimeError("bcrypt fixture verification failed")

    return create, verify


def build_scrypt(args, password):
    def derive(salt):
        return hashlib.scrypt(
            password,
            salt=salt,
            n=args.scrypt_n,
            r=args.scrypt_r,
            p=args.scrypt_p,
            dklen=32,
            maxmem=args.scrypt_maxmem,
        )

    def create():
        salt = secrets.token_bytes(16)
        return salt, derive(salt)

    record = create()

    def verify():
        salt, expected = record
        actual = derive(salt)
        if not hmac.compare_digest(actual, expected):
            raise RuntimeError("scrypt fixture verification failed")

    return create, verify


def build_pbkdf2(args, password):
    def derive(salt):
        return hashlib.pbkdf2_hmac(
            "sha256",
            password,
            salt,
            args.pbkdf2_iterations,
            dklen=32,
        )

    def create():
        salt = secrets.token_bytes(16)
        return salt, derive(salt)

    record = create()

    def verify():
        salt, expected = record
        actual = derive(salt)
        if not hmac.compare_digest(actual, expected):
            raise RuntimeError("PBKDF2 fixture verification failed")

    return create, verify


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--warmups", type=int, default=3)
    parser.add_argument("--repetitions", type=int, default=30)

    # These are sample benchmark settings only, not universal policy.
    parser.add_argument("--argon-memory-kib", type=int, default=65536)
    parser.add_argument("--argon-time", type=int, default=3)
    parser.add_argument("--argon-parallelism", type=int, default=1)
    parser.add_argument("--bcrypt-cost", type=int, default=12)
    parser.add_argument("--scrypt-n", type=int, default=2**15)
    parser.add_argument("--scrypt-r", type=int, default=8)
    parser.add_argument("--scrypt-p", type=int, default=1)
    parser.add_argument("--scrypt-maxmem", type=int, default=256 * 1024 * 1024)
    parser.add_argument("--pbkdf2-iterations", type=int, default=600000)
    args = parser.parse_args()

    if args.warmups < 0 or args.repetitions < 10:
        parser.error("Use non-negative warmups and at least 10 repetitions")

    # Synthetic fixture only. Never replace this with a real user password.
    password = b"benchmark-only-password-fixture"

    cases = {
        "argon2id": build_argon2id(args, password),
        "bcrypt": build_bcrypt(args, password),
        "scrypt": build_scrypt(args, password),
        "pbkdf2_hmac_sha256": build_pbkdf2(args, password),
    }

    report = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "warmups": args.warmups,
        "repetitions": args.repetitions,
        "parameters": {
            "argon2id": {
                "memory_kib": args.argon_memory_kib,
                "time_cost": args.argon_time,
                "parallelism": args.argon_parallelism,
            },
            "bcrypt": {"cost": args.bcrypt_cost},
            "scrypt": {
                "n": args.scrypt_n,
                "r": args.scrypt_r,
                "p": args.scrypt_p,
            },
            "pbkdf2_hmac_sha256": {
                "iterations": args.pbkdf2_iterations
            },
        },
        "results": {},
    }

    for name, (create, verify) in cases.items():
        report["results"][name] = {
            "hash": measure(create, args.warmups, args.repetitions),
            "verify": measure(verify, args.warmups, args.repetitions),
        }

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
~~~

### How to Interpret Results

- p50/p95/p99 represent operation latencies in the sequential run.
- `throughput` in the script is completed operations divided by total measured time; it is not production throughput under concurrency.
- Hash uses a new salt on each run.
- Verify uses a pre-generated verifier fixture.
- The script does not measure peak RSS, CPU throttling, memory bandwidth, or full login.
- The `processor` string may be blank or insufficient to describe the CPU; supplement it with hardware inventory from the OS/cloud.
- The script provides a baseline for comparing on the same machine and configuration; add a load generator for concurrent benchmarks.

**Do not use the sample parameters in the script as production security recommendations.** Determine profiles according to current guidance, organizational policy, and threat model before benchmarking.

## 21. Running Benchmarks Fairly

A simple invocation:

~~~bash
python benchmark_password_kdf.py --warmups 5 --repetitions 100
~~~

Run each hardware class with:

- Same source/harness version.
- Same Python/runtime version.
- Same versions of `argon2-cffi` and `bcrypt`.
- Same KDF parameters.
- Same input fixture and input profile.
- Same warmups/repetitions count.
- Same concurrency per comparison.
- Same container limits, or explicitly document differences.
- Same sustained-load duration.
- Same power/thermal conditions where possible.

### Repeated Runs

Run multiple independent trials, saving timestamps and machine state. If results fluctuate widely across runs, investigate CPU contention, thermals, credits, garbage collection, scheduler behavior, or background workloads before averaging.

Do not delete slow runs merely because they make the results look worse. Record outliers and exclusion rationales when backed by evidence.

## 22. Concurrent Benchmarking with a Load Generator

A sequential harness does not tell you how many verifications/second an instance serves when many requests arrive concurrently.

A concurrency load test should:

1. Create a pool of synthetic account fixtures for each scheme/cost bucket.
2. Generate matching synthetic candidate passwords.
3. Send verify requests through the production API/worker path.
4. Cap offered rate and concurrency.
5. Record latency histograms, accepted/rejected rates, and throughput.
6. Track CPU/RAM/throttling/queue metrics.
7. Ramp load in controlled steps.
8. Stop before thresholds that cause OOM or damage the environment.
9. Verify queue recovery after bursts.
10. Repeat with a request mix including rehash/signup/reset.

### Do Not Measure Maximum Throughput Alone

Maximum throughput can occur when p99 has already blown past the SLO and the system is near OOM. Operational capacity should be the throughput achieved **within latency, error-rate, CPU/RAM headroom, and security-policy limits**.

### Offered Load vs. Achieved Throughput

- Offered load: requests sent by the load generator.
- Accepted load: requests admitted to run.
- Completed throughput: operations completed.
- Rejected/throttled: requests blocked prior to KDF.
- Queue depth: waiting backlog.

If you report only completed throughput without reporting offered/rejected counts, a system dropping most traffic can appear stable.

## 23. Designing a Benchmark Matrix

A matrix should vary one factor at a time in a controlled manner.

| Axis | Variants |
| --- | --- |
| Hardware | CPU generation A/B, instance family A/B |
| Memory | RAM size, bandwidth class, NUMA layout |
| Deployment | Bare metal, VM, container |
| KDF | Argon2id, bcrypt, scrypt, PBKDF2 |
| Parameters | Security-policy-approved profiles |
| Operation | Hash, verify, full login |
| Concurrency | 1, 2, 4, 8, 16, or per capacity |
| Load shape | Steady, burst, mixed workload |
| Runtime | Supported version and candidate version |
| Library | Current and candidate upgrade |
| Resource cap | Production CPU quota/memory limit |
| Duration | Short baseline and sustained run |

Do not run every combination if the cost is excessive. Tailor the matrix to specific questions, hold unrelated variables constant, and save exact configurations.

## 24. Reading Results: Latency, Throughput, and Resource Cost

A benchmark report should include a dedicated table for each scheme/profile.

| Hardware | Scheme/profile | Hash p95 | Verify p95 | Verify p99 | Verify/s | CPU/op | Peak RSS |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Instance A | Argon2id profile A | Measure | Measure | Measure | Measure | Measure | Measure |
| Instance A | bcrypt profile B | Measure | Measure | Measure | Measure | Measure | Measure |
| Instance A | scrypt profile C | Measure | Measure | Measure | Measure | Measure | Measure |
| Instance A | PBKDF2 profile D | Measure | Measure | Measure | Measure | Measure | Measure |
| Instance B | Same profiles | Measure | Measure | Measure | Measure | Measure | Measure |

This is a template, not hypothetical benchmark results.

### Interpreting the Signals

- **Latency rising, CPU near saturation:** likely insufficient CPU capacity or contention.
- **Latency rising, low CPU, high RAM pressure:** inspect memory bandwidth, swapping, NUMA, and KDF concurrency.
- **Throughput plateaus as concurrency grows:** likely hitting CPU, RAM, memory bandwidth, or pool limits.
- **p99 rises faster than p50:** queueing, contention, or noisy neighbors.
- **KDF latency stable but full login slow:** inspect DB, network, MFA, session store, and rate-limit service.
- **Hash fast but verify slow:** inspect API path, parsing, comparison, and input profile; do not assume this is intrinsic KDF behavior.
- **First run slower:** likely cold-start, library initialization, or cache/CPU state.

Do not infer root cause from a single metric; use profiling/counters and A/B benchmarks.

## 25. Choosing Hardware Based on Security Profile and SLO

A decision process:

1. Determine the approved security profile for new password verifiers.
2. Benchmark that profile on each hardware candidate.
3. Measure verify and hash latency, throughput, CPU-seconds, and peak memory.
4. Measure concurrency at the latency SLO threshold.
5. Size capacity for peak login, signup, reset, password change, and rehash traffic.
6. Reserve headroom for bursts, failures, and autoscaling.
7. Compare per-instance cost against the required replica count.
8. Check instance behavior under sustained load, credits, and thermal state.
9. Select hardware that meets the SLO without lowering the KDF policy.
10. Save the baseline to re-benchmark after future changes.

### Cost per Login

You can estimate infrastructure cost:

~~~text
KDF CPU cost per login
≈ CPU-seconds per verify
  × CPU price per second

Monthly KDF CPU demand
≈ average verifies per second
  × CPU-seconds per verify
  × seconds per month
~~~

This is only part of the cost. Include memory, idle instance capacity, standby replicas, network, database, KMS, observability, and peak headroom. Never optimize cost by weakening the work factor without security approval.

## 26. Benchmarking Rehash and Migration

When upgrading legacy bcrypt/PBKDF2/scrypt to Argon2id, a successful login may execute:

~~~text
lookup old verifier
  → verify old KDF
  → create new Argon2id verifier
  → CAS update credential revision
~~~

Benchmark separately:

- Legacy verification per cost bucket.
- Target Argon2id hashing.
- Combined verify + rehash.
- CAS/database update.
- Rehash rate when many legacy accounts log in simultaneously.
- CPU/RAM/latency during migration alongside normal traffic.

### Do Not Batch Rehash Using Old Hashes

A one-way password KDF cannot directly convert a bcrypt verifier into an Argon2id verifier without knowing the candidate password. Rehashing requires the password the user just entered after successful verification, or a new-password flow.

Never store plaintext passwords in a queue waiting for idle CPU. Cap rehash concurrency and perform it within verified flows according to policy.

## 27. Reproducibility: Storing the Benchmark Report as an Engineering Artifact

A report can include:

~~~yaml
benchmark:
  id: auth-kdf-hw-2026-01
  date_utc: "2026-01-15"
  harness_version: "git-commit-or-release"
  environment:
    provider: "example-cloud"
    region: "example-region"
    instance_type: "example-instance"
    cpu_model: "reported-cpu-model"
    vcpu: 8
    memory_gib: 16
    os: "reported-os-version"
    kernel: "reported-kernel-version"
    runtime: "Python 3.x"
    container_cpu_limit: "8"
    container_memory_limit: "16Gi"
  library_versions:
    argon2_cffi: "record-exact-version"
    bcrypt: "record-exact-version"
    openssl: "record-exact-version"
  workload:
    operation: "verify"
    warmups: 5
    repetitions: 100
    concurrency: 8
    duration_seconds: 300
  policy:
    target_policy_id: "kdf-policy-vN"
    parameters_ref: "approved-profile-reference"
  measurements:
    p50_ms: "measured-value"
    p95_ms: "measured-value"
    p99_ms: "measured-value"
    throughput_per_second: "measured-value"
    cpu_seconds_per_operation: "measured-value"
    peak_rss_mib: "measured-value"
  notes:
    - "record throttling, noisy-neighbor and thermal conditions"
~~~

These values are placeholders. Use real measurements, and never fabricate data to make a report look complete.

### Reports Must Never Contain

- Plaintext fixture passwords.
- Real passwords.
- Encoded verifiers.
- Salts or digests.
- Peppers, KMS keys, or tokens.
- Real account identifiers.
- Production database dumps.

You may record a non-sensitive password length bucket or fixture ID instead of plaintext.

## 28. When Must You Re-Benchmark?

Re-benchmark whenever there is a significant change to:

- CPU generation or cloud instance family.
- vCPU count/quota or container limits.
- RAM, memory channels, or NUMA layout.
- OS/kernel/container base image.
- Language runtime.
- Argon2/bcrypt/scrypt/PBKDF2 library version.
- Native crypto provider/compiler flags.
- KDF target parameters.
- Concurrency/worker pool.
- Login request mix or rehash rate.
- Region/placement model.
- CPU power policy or burstable credit model.

You do not necessarily need to benchmark every combination after every minor patch. However, evaluate whether a change can impact the KDF path or resource scheduling; if so, run the corresponding regression benchmark.

### Performance Regression Gate

Internal thresholds can be set for:

- p95/p99 verify latency.
- Throughput at target concurrency.
- Peak memory.
- CPU-seconds per operation.
- Queue wait/rejection rate.
- Full login latency.

Thresholds must be based on a production-like baseline and SLO, not copied generically from another project.

## 29. Common Mistakes When Benchmarking Password KDFs

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Benchmarking on a laptop and extrapolating to production | Different hardware/power | Measure on production-like hardware |
| Comparing cost numbers across KDFs | Parameters have different meanings | Compare security-policy-approved profiles |
| Picking the fastest config despite too-low cost | Weakens offline-guessing resistance | Security gate before performance |
| Measuring only once | Noise and outliers | Warm-up and repetitions |
| Reporting only minimum | Best case is unrepresentative | Report p50/p95/p99 and mean |
| Measuring single-threaded only | Unknown concurrent capacity | Concurrent sustained test |
| Measuring maximum throughput only | May exceed SLO/OOM | Throughput within resource/SLO budget |
| Ignoring RAM | Argon2id/scrypt can OOM | Peak RSS and memory budget |
| Ignoring CPU quota | Container gets throttled | Record cgroup limits/counters |
| Ignoring CPU credits | Burstable instances are only fast briefly | Sustained test |
| Omitting library versions | Not reproducible | Pin and report versions |
| Using fixed salt in hash benchmark | Does not reflect salt generation | Random salt per hash |
| Using production passwords | Secret leakage | Synthetic fixtures |
| Printing verifiers in output | Creates extra credential copies | Print only timings/metadata |
| Not separating hash and verify | Unknown which operation is slow | Benchmark separately |
| Benchmarking KDF only, concluding full login | Misses DB/MFA/network | End-to-end benchmark |
| Omitting rehash traffic | Underestimates peak CPU/RAM | Mixed workload |
| Increasing concurrency until OOM | Fails to find operational capacity | Stop at safety thresholds |
| Deleting outliers without explanation | Hides noisy neighbors/throttling | Keep and document causes |
| Changing hardware and library simultaneously | Unknown which variable caused difference | Vary one variable per A/B test |
| Running tests too briefly | Misses thermal/CPU credits | Sustained run |
| Omitting region/instance class | Hard to reproduce results | Record environment metadata |
| Using stale VM replicas to cut costs | Wrong auth semantics in load test | Use an equivalent authoritative path |
| Lowering work factor to meet SLO | Security downgrade | Increase capacity/optimize operations |

## 30. Case Study Exercise

An engineering team is selecting hardware for an authentication service. They benchmark Argon2id on a developer laptop and on a cloud VM. The laptop yields significantly faster results. The cloud VM has 8 vCPUs and 16 GiB RAM, but the container has a 4 vCPU limit. A 20-second benchmark achieves good latency; during a 10-minute sustained load test, p99 increases and CPU throttling appears.

### Question 1. Can you conclude the laptop is a better production choice?

**Hint:** No. You must compare hardware, CPU quota, runtime, libraries, parameters, concurrency, and a production-equivalent environment.

### Question 2. Why is recording “8 vCPUs” insufficient?

**Hint:** The container is only allocated 4 vCPUs via its limit. Both the host/VM vCPUs and the effective container quota must be recorded.

### Question 3. Why can a 20-second benchmark be overly optimistic?

**Hint:** It does not reflect thermal state, sustained CPU throttling, memory pressure, or CPU credits.

### Question 4. Should you lower Argon2id memory/time cost to bring p99 back down?

**Hint:** Not arbitrarily. Keep the security profile, measure bottlenecks, bound concurrency, and add capacity or choose suitable hardware.

### Question 5. If Argon2id p95 is good but peak RSS climbs sharply at 16 workers, what should you do?

**Hint:** Determine the memory-based concurrency ceiling, test lower concurrency levels, and set KDF worker caps based on both RAM and CPU.

### Question 6. Can you compare bcrypt cost 12 and PBKDF2 600000 iterations just by looking at the numbers?

**Hint:** No. Parameters mean different things; benchmark each approved profile.

### Question 7. Why must rehashing be measured?

**Hint:** A legacy login may verify the old KDF and then generate a new verifier, increasing CPU/RAM and DB writes.

### Question 8. What metadata should a benchmark result record?

**Hint:** CPU model/vCPU quota, RAM, OS/kernel, runtime, library versions, parameters, input profile, warmups/repetitions, concurrency, duration, latency, throughput, CPU, and peak memory.

### Question 9. If two benchmark runs fluctuate by 30%, should you take the faster run?

**Hint:** No. Investigate noisy neighbors, throttling, thermals, CPU credits, scheduling, and background workloads; retain data/outliers with explanations.

### Question 10. Does a good KDF benchmark replace a full login load test?

**Hint:** No. Full login also involves DB, rate limits, MFA, network, session issuance, and side effects.

## 31. Self-Check Questions

**1. Why does the same KDF run at different speeds on two machines?**  
Because CPU microarchitecture, RAM, cache, NUMA, quotas, runtime, libraries, and workloads differ.

**2. What must be measured for Argon2id and scrypt beyond CPU?**  
Peak RAM, memory bandwidth/pressure, and concurrency.

**3. Why should bcrypt cost not be compared directly to PBKDF2 iterations?**  
The parameters represent different amounts of work and do not establish security equivalence.

**4. Why does a laptop benchmark not represent a cloud container?**  
Cloud environments differ in CPU generation, vCPU scheduling, quotas, memory limits, and noisy neighbors.

**5. What is the purpose of warm-up?**  
Reduces runtime/library initialization and certain cold-start effects, though it must not mask sustained behavior.

**6. Why must p95/p99 be measured?**  
Tail latencies reveal queueing, contention, and slow requests that mean/minimum can hide.

**7. Do hash and verify need to be benchmarked separately?**  
Yes. API paths, salt generation, parsing, and comparison can introduce different overheads.

**8. Is maximum throughput the same as production capacity?**  
No, if it is reached while p99 violates the SLO or CPU/RAM are nearly exhausted.

**9. Why do container CPU limits matter?**  
Processes get throttled when exceeding quota, even when the host has spare CPU.

**10. How do CPU credits affect benchmarks on burstable instances?**  
Short tests can run fast while credits are full; sustained tests show performance after credits drop.

**11. Why must benchmarks record library versions?**  
Implementations and native optimizations change across versions, affecting results.

**12. Should production passwords be used in benchmarks?**  
No. Use synthetic fixtures and never print passwords/hashes/salts.

**13. Why is concurrent benchmarking needed?**  
To observe throughput, queueing, memory pressure, and tail latency when many logins run simultaneously.

**14. Why must rehashing be benchmarked?**  
A legacy request may perform both verification and new hash creation, nearly doubling KDF work.

**15. When should benchmarks be re-run?**  
When hardware, quotas, RAM, runtime, libraries, KDF parameters, concurrency, or request mix change in impactful ways.

**16. If hardware cannot meet the SLO with the approved security profile, what should be done?**  
Add capacity, tune workers/queues, or choose different hardware; never unilaterally lower the work factor.

## Core Takeaways

**Password KDF benchmarking must be tied to real hardware and deployment environments.** Argon2id/scrypt are sensitive to RAM, memory bandwidth, and concurrency; bcrypt/PBKDF2 typically highlight CPU cost, yet every scheme depends on implementation and CPU generation. Before comparing, lock down **security profile, parameters, input, library/runtime, and workload**; measure hash and verify separately, then measure concurrent and full login flows. Record **p50/p95/p99, throughput, CPU-seconds, peak RSS, queueing, throttling, and sustained-run duration**. For cloud/containers, record vCPU quotas, instance families, CPU credits, regions, and memory limits. Never pick the fastest configuration if it fails security policy; select hardware and concurrency that satisfy **offline-guessing resistance, login SLOs, and resource budgets**. Save reproducible reports without passwords/hashes/salts/peppers, and re-benchmark whenever hardware, runtimes, libraries, or traffic change.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDF selection, work factors, salts, and migration.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id, memory/time cost, and parallelism.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt N/r/p and memory-hard design.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC and iterations.
- [OpenBSD bcrypt manual](https://man.openbsd.org/crypt) — bcrypt password hashing interface and cost format.
- [Python hashlib documentation](https://docs.python.org/3/library/hashlib.html) — scrypt and PBKDF2-HMAC APIs.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/en/stable/) — Python Argon2 API and parameter handling.
- [bcrypt Python package documentation](https://bcrypt.readthedocs.io/en/stable/) — hash/checkpw API and implementation details.
- [Linux perf documentation](https://perf.wiki.kernel.org/index.php/Main_Page) — CPU performance counters and profiling.
- [Linux cgroup v2 documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html) — CPU/memory controllers and resource limits.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/) — capacity, overload, and latency.
- [OpenTelemetry Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/) — latency, throughput, and resource observability.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — memorized secrets and authentication.
