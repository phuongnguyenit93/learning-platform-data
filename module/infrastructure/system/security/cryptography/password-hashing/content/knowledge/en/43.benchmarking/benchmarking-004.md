# Concurrency Benchmarking

Password hashing intentionally consumes CPU and, with Argon2id or scrypt, memory as well. A sequential measurement only reveals how long a single isolated request takes; it does not tell you how the authentication service behaves when dozens or hundreds of requests verify passwords simultaneously. **Concurrency benchmarking** measures performance and resource consumption when multiple hash/verify operations run concurrently, identifying the load region where the system maintains throughput, tail latency, and stability.

The **“Concurrency Benchmarking”** lesson belongs to the **Benchmarking** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. It covers distinguishing request concurrency from internal KDF parallelism, designing repeatable benchmarks, choosing concurrency levels, measuring CPU/RAM/memory bandwidth, reading p50/p95/p99, detecting saturation, and applying findings to configure worker pools and admission control for Argon2id, bcrypt, scrypt, and PBKDF2.

> **Principle:** Benchmarks must use the exact algorithm, parameters, libraries, runtime, and resource limits intended for deployment. Ramp concurrency until throughput gains flatten or latency/resources cross thresholds; the safe operating region typically sits below the saturation point and must be confirmed with representative load.

## 1. What Does Concurrency Benchmarking Measure?

Concurrency benchmarking answers:

- How many KDF operations can one instance process simultaneously?
- How does throughput scale as concurrent requests increase?
- How does RAM grow with concurrency for Argon2id and scrypt?
- Does CPU saturate, get throttled, or experience worker contention?
- At what load level do p95/p99 latencies spike?
- How many KDF operations should the worker pool or semaphore allow?
- Does a KDF profile still meet its SLO when running alongside legacy profiles?

### 1.1. Three Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| Request concurrency | Number of requests currently being handled concurrently | 40 HTTP login requests in-flight |
| KDF concurrency | Number of password hash/verify operations actually executing | 24 Argon2id verify operations |
| KDF parallelism | Number of internal lanes/workers a single KDF op can use | Argon2id parameter `p=2` |

A request may be waiting on the DB or rate limiter without executing KDF yet. Conversely, a successful login requiring rehash may run verify and then a new hash in the same flow. Thus, request concurrency and KDF concurrency are not always equal.

### 1.2. Internal Parallelism Is Not Request Count

Argon2id has a parallelism parameter `p` describing internal parallelism of one computation. If a server runs `C` independent Argon2id operations, each using `p` lanes, total lanes/workers scheduled by the library can be roughly `C × p`, though actual threads depend on the implementation and runtime.

Do not confuse them:

- Increasing `p` changes how a single KDF operation uses CPU.
- Increasing concurrency `C` runs multiple independent KDF operations simultaneously.
- Increasing both can drive up oversubscription, memory pressure, and tail latency.

For bcrypt and PBKDF2, there is usually no internal parallelism parameter equivalent to Argon2id; concurrency primarily comes from independent hash/verify operations and the application's thread/worker pool.

## 2. Why Sequential Benchmarking Is Insufficient

Suppose one Argon2id verify takes 180 ms when running alone. You cannot conclude 8 concurrent operations will finish in 180 ms or that throughput will be 8 / 0.18 = 44.4 ops/s. When executing simultaneously:

- The CPU scheduler time-slices across workers.
- KDF operations contend for cache and memory bandwidth.
- RAM working set grows roughly with the number of active memory-hard ops.
- The runtime/native library may spawn extra threads.
- Containers may hit CPU throttling or memory pressure.
- Database, limiter, and logging also compete for resources.

Consequently, throughput can scale sub-linearly while p95/p99 latency climbs rapidly as the system nears saturation.

### 2.1. Longer Individual Ops Do Not Necessarily Mean Lower Throughput

Higher concurrency can raise per-operation latency while still increasing total operations completed per second until resources saturate. The goal is not making every individual operation fastest under all conditions; the goal is selecting a concurrency region balancing **throughput, tail latency, RAM, and CPU**.

### 2.2. Visual Example

Suppose a benchmark collects the following hypothetical data:

| KDF concurrency | Throughput | p50 latency | p99 latency |
| ---: | ---: | ---: | ---: |
| 1 | 5 ops/s | 190 ms | 205 ms |
| 2 | 9 ops/s | 210 ms | 245 ms |
| 4 | 16 ops/s | 240 ms | 330 ms |
| 8 | 25 ops/s | 310 ms | 560 ms |
| 12 | 27 ops/s | 445 ms | 920 ms |
| 16 | 27.5 ops/s | 590 ms | 1,400 ms |

This is illustrative data only. From concurrency 8 to 16, throughput barely rises while latency degrades sharply. Level 8 or lower may be an operating point worth examining if the SLO requires low p99; the final decision must rest on production load and limits.

## 3. What Workloads Need Benchmarking?

Do not benchmark only one fixed password and one KDF type. A real service may verify multiple hash generations, perform rehashes, or handle non-existent accounts.

### 3.1. Operation Types

| Operation | KDF Work | Notes |
| --- | --- | --- |
| Hash new password | Hash | Signup, password change, reset |
| Verify correct password | Verify | Successful login |
| Verify wrong password | Verify | Must still execute KDF before concluding mismatch |
| Rehash-on-login | Verify + new hash | Only after old password MATCHES |
| Dummy verify | Verify a pre-prepared fake hash | May be used in anti-timing-enumeration policy |
| Legacy verify | Verify bcrypt/scrypt/PBKDF2 or old profile | Needs separate benchmarking |

### 3.2. Realistic Workload Mix

Example test workload:

- 75% login verify with current Argon2id profile.
- 15% legacy bcrypt/PBKDF2 verify.
- 5% successful login requiring rehash.
- 3% signup or reset creating a new hash.
- 2% password mismatch.

These proportions are illustrative only. Derive aggregates from safe telemetry, strip identifying data, and never record passwords/hashes in benchmark inputs or reports.

### 3.3. Hash and Verify Must Be Measured Separately

Do not assume hash and verify have identical performance. Some libraries share the KDF core, but APIs, encoding, allocation, salt generation, or encoded-hash parsing can differ.

Measure separately:

- New hash under target profile.
- Verify of hashes produced by the intended library/format.
- Verify for each legacy profile.
- Rehash path including verify, new hash, and DB/CAS update.
- End-to-end login if assessing user experience.

### 3.4. Password Inputs in Benchmarks

Use synthetic passwords generated for testing. Input lengths should cover policy-appropriate classes: valid short, long passphrases, Unicode, and cases near technical limits. Never use real user passwords.

For bcrypt, include long-input boundary behavior in tests; many implementations process at most 72 bytes with specific semantics. Ensure the benchmark does not accidentally measure a pre-hash wrapper that differs from production.

## 4. Metrics That Must Be Collected

### 4.1. Throughput

Throughput is completed KDF operations per unit time:

\[
X=\frac{\text{completed KDF operations}}{\text{measurement duration}}.
\]

Count completed operations, not merely received requests or started workers. Separate successes, mismatches, errors, and rejections.

### 4.2. Latency Percentiles

Measure the latency distribution rather than only the mean:

- **p50:** half of operations finish no slower than this value.
- **p95:** 95% of operations finish no slower than this value.
- **p99:** 99% of operations finish no slower than this value.
- **Max:** largest sample value, sensitive to outliers and sample size.

For login, p95/p99 often matter because slow requests can trigger user retries, amplifying load into an overload feedback loop.

### 4.3. CPU

Collect:

- Total and per-process/container CPU utilization.
- CPU time for KDF workers.
- CPU throttling and quotas.
- Run queue/context switching where available.
- CPU frequency/thermal throttling in the benchmark environment.

100% CPU does not always mean good throughput; it can reflect oversubscription, spinning, contention, or workers doing unproductive work.

### 4.4. Memory

Collect:

- Process RSS/working set.
- Container/cgroup memory usage and limit.
- Peak memory throughout the test.
- Swap/page faults if allowed by the environment.
- OOM kills and allocation failures.

Argon2id/scrypt can push RAM up substantially as concurrency rises. Do not measure memory only after the test finishes, as the peak may have occurred mid-test.

### 4.5. Queue and Admission

If the application uses a semaphore/worker pool, measure:

- In-flight KDF count.
- Queue depth.
- Queue wait p50/p95/p99.
- Timeouts, rejections, and admission failures.
- Elapsed time from HTTP request arrival until KDF starts.

Separate queue wait from KDF execution latency to determine whether the bottleneck lies in admission or the algorithm.

## 5. Stepwise Concurrency Measurement

Do not jump straight from concurrency 1 to a huge number. Step up in controlled increments while observing throughput, latency, and memory.

### 5.1. Concurrency Matrix

An initial matrix might be:

| Run | Target KDF Concurrency |
| --- | ---: |
| Baseline | 1 |
| Low | 2 |
| Moderate | 4 |
| Medium | 8 |
| High | 12 |
| Stress | 16 or per test environment limit |

These numbers are not production recommendations. If each Argon2id op uses significant RAM, you may need to start lower; if bcrypt/PBKDF2 is CPU-bound, base concurrency on CPU cores and measurements.

### 5.2. Controlled Concurrency Ramp

At each level:

1. Start the system and warm up.
2. Run a fixed workload over a sufficiently long measurement window.
3. Collect throughput, p50/p95/p99, CPU, peak RSS, queue stats, and errors.
4. Repeat to assess variance.
5. Only advance to the next level when no memory safety or operational limits are violated.
6. Stop when throughput barely increases, tail latency exceeds SLO, or resources approach limits.

Do not keep raising concurrency after OOM just to look for a higher “peak.” Set test limits and stop safely before thresholds that could break the host/cluster.

### 5.3. Separate Warm-Up and Measurement Phases

Separate:

- **Startup:** loading runtime/native libraries, initializing pools and connections.
- **Warm-up:** warming code paths/caches/JIT if the runtime uses one.
- **Measurement:** collecting steady-state samples.
- **Cool-down:** waiting for backlog completion and recording remaining errors.

Do not fold startup latency into KDF latency if the goal is measuring KDF operations. However, for end-to-end cold-start or autoscaling benchmarks, measure startup as a distinct scenario.

### 5.4. Repeat and Report Variance

Run multiple trials under equivalent conditions. If throughput or p99 swings widely, identify causes such as noisy neighbors, CPU frequency, GC, memory pressure, or the load generator. Report the median and spread across runs rather than cherry-picking the best run.

## 6. Concurrency and RAM in Argon2id

Argon2id is a memory-hard KDF. Because each verification demands a large memory region, concurrent count determines the total working set.

### 6.1. Memory Estimation

If a profile uses `m` KiB, the parameter-defined working memory per op is roughly:

\[
M_{\mathrm{one}}\approx\frac{m}{1024}\ \text{MiB}.
\]

For `C` independent concurrent operations:

\[
M_{\mathrm{KDF}}\approx C\times M_{\mathrm{one}}.
\]

For example, `m=65536 KiB` equals roughly 64 MiB per op. At concurrency 12, parameter working memory is roughly 768 MiB. Actual process RSS also includes allocator, runtime, worker stacks, buffers, and other services.

### 6.2. Memory Matrix

| Argon2id Concurrency | Working Memory if ~64 MiB per Op |
| ---: | ---: |
| 1 | 64 MiB |
| 2 | 128 MiB |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 12 | 768 MiB |
| 16 | 1,024 MiB |
| 24 | 1,536 MiB |
| 32 | 2,048 MiB |

This is a nominal working-memory multiplication. Do not set a semaphore equal to total RAM divided by 64 MiB because no space will remain for the OS/runtime and other workloads.

### 6.3. Distinguish Concurrency and Argon2 Parallelism

Two variables must be tuned independently in benchmarks:

- `C`: number of independent Argon2id operations running.
- `p`: number of internal lanes/parallelism per operation.

Comparison example:

| Scenario | Concurrent KDF Ops | `p` per Op | Meaning |
| --- | ---: | ---: | --- |
| A | 8 | 1 | Many ops, fewer lanes each |
| B | 8 | 2 | Same op count, increased internal lanes |
| C | 4 | 2 | Fewer ops, more lanes per op |
| D | 16 | 1 | Many independent ops, higher RAM needed |

These scenarios can exhibit very different throughput, latency, and CPU scheduling. Do not assume Scenario B spawns exactly twice as many threads as A; libraries may use internal pools or different scheduling.

### 6.4. Check Memory Pressure

As concurrency rises, monitor:

- Peak RSS and container working set.
- Page faults, swap, and memory reclaim.
- Allocation latency or allocation errors.
- OOM kills/restarts.
- p99 KDF latency under memory-bandwidth contention.

When RAM approaches its limit, throughput can drop before OOM due to memory reclaim and paging. Benchmarks must halt at pre-set safety boundaries.

## 7. Concurrency for scrypt, bcrypt, and PBKDF2

### 7.1. Scrypt

Scrypt is also memory-hard. Primary working memory for a ROMix instance generally scales as:

\[
M\approx128Nr\ \text{bytes}.
\]

Where `N`, `r`, and `p` are cost/parallelization parameters. Actual total memory and parallelism depend on implementation; `p` may run multiple ROMix blocks concurrently or sequentially. Measure peak RSS at each concurrency level rather than assuming a fixed factor.

Benchmarks should include:

- A fixed, valid scrypt profile.
- Multiple independent concurrency levels.
- The `p` level intended for production.
- Peak RSS, CPU, throughput, and p99.
- Coexisting legacy profiles.

### 7.2. Bcrypt

Bcrypt primarily generates CPU load. Incrementing cost by one unit roughly doubles work by bcrypt's definition. As concurrency grows:

- CPU utilization can rise up to core/quota limits.
- Worker oversubscription increases context switches and p99.
- Throughput may plateau once CPU saturates.
- Other application tasks can face CPU starvation.

Benchmark each legacy cost profile as well as the new profile. Do not benchmark only the target cost if the database still contains many records at other costs.

### 7.3. PBKDF2-HMAC

PBKDF2 primarily consumes CPU proportional to iteration count and PRF. As concurrency rises, measure:

- CPU time/operation.
- Throughput by iteration count.
- CPU throttling and run queue.
- Tail latency under worker contention.
- Effect of hardware acceleration if supported by the environment.

### 7.4. Resource Profile Comparison

| KDF | Typically Dominant Resource | Key Metrics When Scaling Concurrency |
| --- | --- | --- |
| Argon2id | RAM, CPU, memory bandwidth | Peak RSS, p95/p99, throughput, OOM |
| scrypt | RAM, CPU | Peak RSS, p95/p99, throughput |
| bcrypt | CPU | CPU saturation, context switches, throughput |
| PBKDF2-HMAC | CPU | CPU time, throughput, throttling |

These are general traits, not absolute rules. Implementations, parameters, hardware, and runtimes can shift the bottleneck.

## 8. CPU, Memory Bandwidth, Cache, and NUMA

### 8.1. CPU Utilization Does Not Tell the Whole Story

CPU-bound KDFs like bcrypt/PBKDF2 can keep cores continuously busy. However, 100% CPU in a benchmark can indicate:

- High useful throughput.
- Too many workers contending for CPU.
- Heavy context switching.
- Oversubscribed internal threads.
- Container CPU quota/throttling.

Read CPU utilization alongside throughput, p99, run queue, and throttling.

### 8.2. Memory Bandwidth

Argon2id and scrypt access large memory regions. Multiple simultaneous runs can contend for memory bandwidth and cache. Even with free RAM remaining, throughput may stop scaling linearly because the memory controller nears saturation.

Observe:

- Throughput as concurrency rises.
- p95/p99 once working sets exceed cache.
- Memory bandwidth counters if supported by hardware/tools.
- NUMA locality and remote memory access.

Do not use CPU core count as the sole predictor for memory-hard KDFs.

### 8.3. Cache Effects

Repeatedly benchmarking on the exact same input can create cache conditions unlike real workloads. KDFs have large working sets, yet allocators, salt generation, encoded hash parsing, and code paths can still be cache-sensitive.

Use diverse test fixtures and do not assume one password/salt represents all users. Still, never use real passwords or log credentials.

### 8.4. NUMA

On multi-socket/NUMA machines, memory is attached to hardware nodes. A worker running on a CPU on one node while allocating or accessing memory on another node can experience different latency/bandwidth.

Benchmarks should record:

- CPU affinity and NUMA topology.
- Container CPU/memory placement if configured.
- First-touch/allocation behavior.
- Results with workers pinned vs. unpinned (if matching production).

Do not arbitrarily pin threads and treat those numbers as representative of production. Only change affinity when you understand the scheduler and deployment topology.

## 9. Fixed Concurrency vs. Fixed Arrival Rate

Two load-generation models answer different questions.

### 9.1. Fixed Concurrency (Closed-Loop)

The load generator maintains a fixed number of workers. Once an operation finishes, that worker submits the next one. This makes controlling concurrent operations easy and helps find throughput at each concurrency level.

Example:

```text
workers = 8
repeat until duration elapsed:
    submit one KDF operation
    wait for completion
    submit next operation
```

Pros:

- Easy to cap concurrency.
- Suited for stepping through throughput curves.
- Easy to locate the plateau region.

Cons:

- When the server slows down, the load generator automatically slows down.
- Can mask backlogs/latencies experienced by a system receiving a fixed arrival rate.
- Risk of coordinated omission if latency is not recorded carefully.

### 9.2. Fixed Arrival Rate (Open-Loop)

The load generator issues requests on a pre-scheduled arrival cadence regardless of whether previous requests have completed. This directly tests “what happens if the system receives 100 KDF/s?”.

```text
target_arrival_rate = 100 operations/second
for each scheduled arrival:
    submit operation at scheduled time
record:
    completed, rejected, timed_out, dropped
    queue_wait and end_to_end_latency
```

Pros:

- Models target arrival rates.
- Exposes queue growth and overload.
- Measures SLOs under steady load or bursts.

Cons:

- Must bound the load generator's backlog.
- Must explicitly record dropped/rejected/timed-out requests.
- Must ensure the load generator has enough capacity to emit the target load.

### 9.3. Use Both

A solid workflow:

1. Fixed concurrency to map the throughput/latency curve.
2. Select candidate concurrency levels below saturation.
3. Fixed arrival rate to verify at expected load and bursts.
4. Failure testing to verify SLO adherence upon node or dependency loss.

Never rely solely on closed-loop results to claim a system sustains a fixed production arrival rate.

## 10. Coordinated Omission and How to Avoid It

Coordinated omission occurs when a load generator pauses sending requests while the system slows down, causing intervals where requests should have arrived to go unrecorded in the histogram. The result can make latency appear artificially better than reality.

For instance, if a client only sends a new request after the previous one completes, when the server slows from 200 ms to 2 seconds, fewer requests are sent. The histogram only reflects sent requests, failing to capture the delays a fixed arrival schedule would incur.

### 10.1. Mitigations

- Use an open-loop/arrival-rate generator for SLO verification.
- Record scheduled arrival time and actual completion time.
- Count dropped, rejected, timed-out, and unsent requests.
- Use corrected histograms where supported by the tool.
- Track queue depth and queue wait.
- Do not strip outliers without an explicit rule.

### 10.2. Prevent the Load Generator from Becoming the Bottleneck

A single load generator can exhaust CPU/network before the auth service does. Measured throughput then reflects the generator's ceiling.

Check:

- Generator CPU/RAM/network.
- Connection counts and file descriptors.
- Client-side queueing and scheduler delays.
- Whether multiple generators or distributed load are needed.
- Clock synchronization between generator and server.

## 11. Designing Reproducible Benchmarks

Every benchmark must document enough context for others to repeat and compare it.

### 11.1. Pin the Environment

Record:

- CPU model, core/vCPU count, and memory.
- OS/kernel, container runtime, and cgroup limits.
- Runtime/language version.
- KDF library/version and native backend.
- Hash scheme/profile/parameters.
- Worker pool, semaphore, and thread settings.
- CPU quota/affinity and NUMA placement if relevant.
- Database/Redis/KMS dependencies if measuring end-to-end.

### 11.2. Pin the Workload

Record:

- Hash or verify.
- Password input length/character classes (using synthetic data).
- Hash profile and legacy scheme proportions.
- Operation mix.
- Concurrency or arrival rate.
- Warm-up, measurement duration, and repetition count.
- Timeout/retry/reject policy.

### 11.3. Pin Measurement Conditions

- Run in an environment free of uncontrolled competing workloads.
- Monitor temperature/frequency scaling if hardware is susceptible.
- Do not run overlapping KDF benchmarks on the same node.
- Flag noisy runs and document exclusion reasons.
- Compute latency/throughput identically across versions.

### 11.4. Reports Must Separate Measured Results from Estimates

Never mix real measurements with projections. Every table must clearly distinguish:

- Directly measured values.
- Derived formulas.
- Assumptions and limits.
- Environment version.
- Run timestamp and accountable owner.

## 12. Benchmarking Application Worker Pools and Semaphores

Benchmarking the KDF library directly shows algorithm limits on the machine. Real applications also have worker pools, semaphores, queues, request timeouts, and dependencies. Measure both layers.

### 12.1. Library Microbenchmark

Purpose:

- Measure pure hash/verify with fixed inputs and profiles.
- Compare independent concurrency levels.
- Measure KDF RAM/CPU.
- Locate library/hardware saturation.

Excludes DB, HTTP, rate limiter, or session store.

### 12.2. Application Benchmark

Purpose:

- Measure elapsed time from request entry to response return.
- Measure queue wait and semaphore admission.
- Verify timeouts, retries, rejections, and cancellations.
- Measure DB/Redis/KMS and worker pool interactions.
- Verify requests do not hold a DB connection throughout KDF execution unless required by design.

Application benchmark results are typically lower than microbenchmarks due to added overhead. That gap is valuable information, not an error to eliminate.

### 12.3. Semaphore Pseudocode

Illustrative admission logic, independent of any specific library:

```text
async function verifyWithAdmission(encodedHash, password):
    permit = await kdfSemaphore.acquire(timeout = maxQueueWait)
    if permit unavailable:
        return OVERLOADED

    try:
        return passwordKdf.verify(encodedHash, password)
    finally:
        kdfSemaphore.release(permit)
```

In real applications:

- The semaphore must bound the right resource profile, not just HTTP handlers.
- Admission timeouts and request timeouts must coordinate.
- Permits must be released on exceptions/cancellations as well.
- Do not hold a permit while awaiting DB/MFA when KDF is not running.
- Do not let cancellation abandon a native KDF and release the permit prematurely while the computation is still running.

### 12.4. Queue Wait and KDF Duration Must Be Separated

Example:

\[
T_{\mathrm{total}}=
T_{\mathrm{validation}}+
T_{\mathrm{queue}}+
T_{\mathrm{KDF}}+
T_{\mathrm{DB}}+
T_{\mathrm{response}}.
\]

If login latency rises while `T_KDF` stays flat and `T_queue` grows, the bottleneck is admission/concurrency. If `T_KDF` itself increases with concurrency, CPU/RAM contention or saturation may have been reached. If DB time climbs, inspect connection pools/locks/replicas.

## 13. Identifying the Saturation Knee

The **saturation knee** is the region where adding further concurrency yields minimal throughput gains while rapidly inflating latency or resource usage.

### 13.1. Throughput Curve

A typical progression:

1. **Low concurrency:** adding workers increases throughput nearly linearly.
2. **Approaching saturation:** throughput still rises, but less than the concurrency increase.
3. **Saturation:** throughput nearly plateaus; p95/p99 rise quickly.
4. **Overload:** queueing, timeouts, memory pressure, or throttling spike; throughput may drop.

There is no fixed concurrency number across machines. The knee depends on KDF profile, hardware, runtime, and workload mix.

### 13.2. Warning Signs

- Throughput barely grows after stepping concurrency up.
- p95/p99 grow faster than p50.
- CPU throttling or run queue grows.
- RAM/working set nears its limit.
- Memory bandwidth/cache contention intensifies.
- Queue wait rises while KDF service time also rises.
- Errors, timeouts, rejections, or OOM appear.

### 13.3. Choosing Operational Concurrency

You do not necessarily pick the exact knee. Usually pick a lower level to preserve headroom for bursts and dependencies. The final level must satisfy:

- Latency SLO at target arrival rate.
- RAM/CPU budget even under failure scenarios.
- Zero OOMs, swap storms, or sustained throttling.
- Queue wait and rejections within policy.
- Spare throughput for anticipated migration/recovery workloads.

### 13.4. Example of Interpreting Results

Suppose:

| Concurrency | Throughput | p99 | Peak RSS |
| ---: | ---: | ---: | ---: |
| 4 | 18 ops/s | 310 ms | 420 MiB |
| 8 | 31 ops/s | 520 ms | 760 MiB |
| 12 | 35 ops/s | 940 ms | 1,100 MiB |
| 16 | 36 ops/s | 1,650 ms | 1,470 MiB |

From 12 to 16, throughput increases by only 1 ops/s while p99 jumps sharply and RAM approaches limits. If the p99 SLO is 1 second, concurrency 12 is already on the edge; concurrency 8 may be a safer initial choice. These figures are illustrative only, not benchmarks of specific hardware.

## 14. Mixed Benchmarks and Legacy Profiles

During migration, systems commonly verify multiple schemes and cost profiles. Benchmarking only the new Argon2id profile can miss legacy load.

### 14.1. Break Down by Scheme and Profile

Record results by:

- Scheme: Argon2id, bcrypt, scrypt, PBKDF2.
- Bounded profile ID/version.
- Operation: hash, verify, rehash.
- Outcome: success, mismatch, error.
- Concurrency/arrival-rate level.

Never use raw hash strings or account IDs as dimensions. Profile ID is application-controlled metadata, not arbitrary user input.

### 14.2. Legacy Profiles Can Cause Heterogeneous Latency

Suppose a cluster holds:

- Current Argon2id profile.
- Older Argon2id profile with lower memory.
- Legacy bcrypt cost.
- High-iteration PBKDF2.

These profiles can have differing service times and RAM footprints. Sharing one semaphore may allow one group of operations to hold permits too long, or a memory-heavy profile to starve concurrency for others.

Consider:

- A shared semaphore capped by total resource limits.
- Separate pools for memory-heavy and CPU-heavy profiles.
- Weighted admission based on resource cost.
- Separate caps for rehash/bulk operations.

Never size separate pools so that combined concurrency exceeds node RAM/CPU. Total budgets must still be enforced at the instance/cluster level.

### 14.3. Benchmarking the Rehash Path

Rehash-on-login includes verifying the old hash and hashing under the new profile. Measure:

- Legacy verify duration.
- New hash duration.
- Total rehash-login latency.
- Peak RAM when verify and new hash run sequentially vs. in parallel.
- CAS/database update and conflicts.
- Share of records needing upgrade in the workload.

If verify and new hash run sequentially, peak working memory roughly equals the larger of the two operations plus overhead; if the application accidentally runs them in parallel, peak memory can approach the sum of both working sets. Benchmark the actual code path to be sure.

### 14.4. Do Not Run Rehashes in Parallel Unintentionally

A rehash request can hold two KDF permits if the implementation runs verify and new hash concurrently, inflating peak memory. Normally, the new hash is only needed **after verification succeeds**, and running sequentially lowers peak memory. If parallel optimization is attempted for a specific reason, measure and bound it separately.

## 15. Scheduling Benchmarks Safely

Concurrency benchmarks can exhaust resources. Run them under control to avoid impacting other systems.

### 15.1. Environment

- Prefer an isolated benchmark/staging environment matching production specs.
- Do not run stress tests on production without an approved plan.
- Use synthetic data, test accounts, and test hashes.
- Set memory/CPU quotas and load generator concurrency limits.
- Have an observer watching OOM, queues, latency, and dependencies.

### 15.2. Stop Conditions

Before running, set stop criteria:

- RAM reaches the defined safety threshold.
- OOM kill or allocation failure occurs.
- p99 crosses the test threshold.
- Sustained CPU throttling occurs.
- Queue exceeds limits or request timeouts spike.
- Load generator or dependencies saturate.

Stopping a test does not mean the test failed; it yields a valuable data point on safe limits.

### 15.3. Post-Test Cleanup

- Wait for in-flight KDF operations to finish or confirm workers have stopped.
- Remove test accounts/data per lifecycle policy.
- Ensure no benchmark artifact retains real passwords or encoded hashes.
- Save the report, configuration, and environment versions.
- Restore quotas/feature flags if temporary test settings were used.

## 16. Analyzing Results and Making Decisions

### 16.1. Read in Order

1. **Test validity:** did the load generator deliver the target arrival rate? Were requests dropped?
2. **Throughput:** did completed KDFs/s increase with concurrency?
3. **Latency:** are p50/p95/p99 still within SLO?
4. **Memory:** do peak RSS and working set retain headroom?
5. **CPU:** did saturation/throttling/context switching occur?
6. **Queue:** did queue wait rise rapidly or exceed deadlines?
7. **Dependencies:** did DB/Redis/KMS/session become bottlenecks?
8. **Correctness:** did verify success/mismatch, rehash, and error paths behave properly?

### 16.2. Post-Benchmark Decisions

| Observation | Action |
| --- | --- |
| Throughput rises, p99 stable, RAM has headroom | Can test the next concurrency step |
| Throughput plateaus, p99 rises | Choose region below saturation knee |
| RAM climbs linearly near limit | Lower concurrency or add memory capacity; do not unilaterally cut KDF cost |
| High CPU throttling | Inspect CPU quota, worker count, and instance size |
| High queue wait, stable KDF duration | Increase verified admission capacity or scale out |
| KDF duration jumps sharply with concurrency | CPU/memory contention; cap concurrency |
| High DB time, stable KDF time | Optimize pools/transactions/dependencies |
| Legacy profiles dominate load | Plan bounded migration and measure separately |
| OOM or allocation failure | Abort test, reduce concurrency, and investigate memory budget |

### 16.3. Do Not Compare Benchmarks Under Different Conditions

Do not compare throughput between two versions if any of these differ:

- CPU model or vCPU quota.
- Memory limit.
- Runtime/library version.
- KDF parameters.
- Concurrency/arrival rate.
- Warm-up/sample duration.
- Workload mix.

If comparison is unavoidable, document the differences clearly and never conclude a new algorithm/library is superior from a single number.

## 17. Concurrency Benchmark Report Template

A concise yet reproducible report can follow this structure:

```yaml
benchmark:
  name: auth-kdf-concurrency
  date: "YYYY-MM-DD"
  environment: isolated-staging
  runtime: "language-runtime-version"
  kdf_library: "library-version"
  hardware:
    cpu: "cpu-model"
    vcpu: 8
    memory_limit_mib: 8192
  profile:
    scheme: argon2id
    profile_id: approved-profile-v2
    memory_cost_kib: 65536
    time_cost: 2
    parallelism: 1
  workload:
    operation: verify
    input_set: synthetic
    load_model: fixed_concurrency
    warmup_seconds: 30
    measurement_seconds: 120
    repetitions: 3
  results:
    concurrency: 8
    throughput_ops_per_second: measured-value
    latency_p50_ms: measured-value
    latency_p95_ms: measured-value
    latency_p99_ms: measured-value
    peak_rss_mib: measured-value
    cpu_utilization_percent: measured-value
    rejected: measured-value
    errors: measured-value
  conclusion:
    saturation_observed: false
    candidate_safe_concurrency: pending-review
```

Replace `measured-value`, `pending-review`, and hardware info with real data. Never include passwords, encoded hashes, salts, tokens, or account identifiers in reports.

## 18. Recommended Benchmark Matrix

A benchmarking program can be grouped as follows:

| Group | Variable Changed | Held Constant | Purpose |
| --- | --- | --- | --- |
| Baseline | Concurrency = 1 | KDF profile, runtime, input | Measure single-op cost |
| Concurrency sweep | 1, 2, 4, 8, ... | Profile, workload, hardware | Plot throughput/latency curve |
| Memory profile | Argon2id `m` or scrypt `N/r` per policy | Controlled concurrency | Evaluate RAM and memory pressure |
| Parallelism sweep | Argon2id `p` | Independent KDF count | Isolate internal lane impact |
| CPU profile | bcrypt cost/PBKDF2 iterations | Worker pool and hardware | Evaluate CPU saturation |
| Mixed legacy | Scheme/profile proportions | Total arrival rate | Evaluate migration mix |
| Rehash path | Share of accounts needing rehash | Traffic mix | Measure verify + hash + CAS |
| Open-loop | Arrival rate and bursts | Profile, environment | Verify SLO and queueing |
| Failure | Worker/node/dependency loss | Representative workload | Verify headroom and graceful degradation |

### 18.1. Structure of a Run

Every run should have:

1. Unique ID and versioned configuration.
2. Environment and resource-limit verification.
3. Warm-up.
4. Measurement phase.
5. Cool-down and bounded queue drain.
6. Collection of metrics and errors.
7. Correctness check via test accounts.
8. Report archival and conclusion.

### 18.2. Change One Variable at a Time

When diagnosing root causes, vary one primary parameter per run. For example, changing `m`, `t`, `p`, and concurrency simultaneously makes it hard to identify what caused p99 to spike or RAM to exceed thresholds. Once individual variables are understood, run combined workloads to verify interactions.

### 18.3. Do Not Mix Cold Start and Steady State

Steady-state and cold-start benchmarks answer two distinct questions:

- Steady state: throughput/latency once the worker pool is warm.
- Cold start: time for a new instance to serve its first request, including startup, KMS/client init, and warm-up.

Record both separately. Autoscaling responsiveness can hinge on cold-start delay even when steady-state KDF capacity is strong.

## 19. Example Benchmark Analysis

Suppose a team measures a fixed Argon2id profile on staging. Hypothetical results:

| Concurrency | Throughput ops/s | p50 ms | p95 ms | p99 ms | Peak RSS MiB |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 5.0 | 190 | 198 | 205 | 120 |
| 2 | 9.4 | 205 | 225 | 245 | 190 |
| 4 | 16.2 | 235 | 290 | 330 | 330 |
| 8 | 25.1 | 305 | 470 | 560 | 610 |
| 12 | 27.0 | 430 | 780 | 920 | 890 |
| 16 | 27.4 | 570 | 1,180 | 1,400 | 1,170 |

These figures are an analytical exercise, not real benchmark results or a recommended profile.

### 19.1. Observations

- Throughput rises substantially from concurrency 1 to 8.
- From 8 to 12, throughput grows less while p99 climbs noticeably.
- From 12 to 16, throughput nearly plateaus and p99 exceeds 1 second.
- Peak RSS scales with concurrency and must be checked against memory limits/headroom.

### 19.2. Conditional Recommendation

If the p99 SLO is 700 ms and the memory budget allows 610 MiB plus overhead, concurrency 8 is a candidate to test via fixed-arrival-rate load testing. Do not lock in production from this closed-loop table alone. Proceed to verify:

- Peak arrival rates and bursts.
- Rehash/legacy workloads.
- N-1 capacity.
- DB/Redis/KMS latency.
- CPU throttling and queue wait.

### 19.3. When Results Defy Expectations

If throughput drops as concurrency rises:

1. Check whether the load generator has enough capacity.
2. Check CPU quotas/throttling.
3. Check memory reclaim, swap, and OOM.
4. Check whether the worker pool spawns too many threads.
5. Check lock contention, allocator, and native library behavior.
6. Check whether the benchmark ran alongside competing workloads.

Do not conclude an algorithm is poor based on a single noisy run.

## 20. Common Mistakes in Concurrency Benchmarking

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Benchmarking only concurrency 1 | Blind to saturation under load | Sweep multiple concurrency levels |
| Confusing Argon2id `p` with request concurrency | Mispredicts workers/CPU | Measure `C` and `p` independently |
| Measuring only throughput | Misses p99 and login UX | Measure latency histograms |
| Measuring only CPU | Misses RAM/memory bandwidth | Measure RSS, working set, and memory pressure |
| Using fixed concurrency exclusively | Can hide coordinated omission | Add fixed arrival rate tests |
| Weak load generator | Results reflect generator limits | Measure generator resources or distribute load |
| Using one real password | Leaks credentials and unrepresentative workload | Use synthetic fixtures |
| Benchmarking only new Argon2id | Ignores legacy profiles | Test mixed workloads |
| Omitting rehash path | Underestimates KDF work per login | Measure verify + hash + CAS |
| Overlapping benchmarks | Noisy results | Isolate nodes/runs |
| Ramping concurrency until OOM | Can damage environment | Set stop conditions |
| Comparing across differing hardware/runtimes | Wrong conclusions | Standardize environment |
| Picking only the best run | Hides variance | Repeat and report spread |
| Dropping timed-out/dropped requests | Artificially rosy latency | Count all scheduled arrivals |
| Unbounded queue in harness | Load generator runs out of RAM | Bounded queues and deadlines |
| Running parallel rehashes unboundedly | Unexpected memory spikes | Serialize or weighted admission |
| Failing to save run config | Irreproducible | Version benchmark manifests |

## 21. Scenario Exercises

### Scenario A: Argon2id `p=1` Outperforms `p=4` at High Concurrency

Benchmarks show `p=4` has lower single-operation latency, yet cluster throughput drops when 16 operations run simultaneously.

**Analysis:** Internal parallelism can increase CPU contention and oversubscription when many independent KDFs run concurrently. Measure `(C, p)` pairs, inspect thread counts, CPU quotas, and p99; select settings based on realistic workload concurrency.

### Scenario B: Throughput Rises While p99 Exceeds SLO

Stepping concurrency from 8 to 12 increases throughput by 10%, but p99 doubles.

**Analysis:** Throughput is not the sole metric. If the p99 SLO is breached, level 12 is unsuitable despite higher total ops/s. Choose a lower concurrency or scale out after checking dependencies.

### Scenario C: Peak RSS Exceeds `m × C`

Argon2id estimate is `8 × 64 MiB`, yet measured RSS is substantially higher.

**Analysis:** The formula only estimates KDF working memory. RSS also includes runtime, allocator, worker stacks, buffers, library overhead, and other services. Measure peak RSS/cgroup and add headroom; never use theoretical multiplication as the final cap.

### Scenario D: Closed-Loop Shows Good Latency, Production Times Out

Benchmark used 20 fixed workers. Production faces fixed arrival rates and bursts, causing queues to build.

**Analysis:** Closed-loop generators self-throttle when the server slows. Add open-loop arrival-rate tests and measure queue wait, drops/rejects, and coordinated omission.

### Scenario E: Legacy PBKDF2 Spikes CPU

Argon2id benchmarks met the SLO, yet after rollout, a cohort of high-iteration PBKDF2 accounts drives up CPU.

**Analysis:** Mixed workloads were not measured. Separate schemes/profiles, benchmark legacy verifications, factor in record proportions, and assign separate admission limits to migration.

### Scenario F: Rehash Doubles Peak Memory

Code invokes verify and new hash in two parallel tasks after login.

**Analysis:** Both KDFs can hold working sets simultaneously. Execute sequentially after a MATCH where appropriate, or reserve two permits/weighted budget and benchmark peak memory.

### Scenario G: Load Generator Is the Bottleneck

Server CPU sits at 40%, yet throughput stops rising as load-generator concurrency maxes out.

**Analysis:** Inspect generator CPU/network/connection pools, distribute load across multiple generators, and verify arrival timestamps. Never scale server capacity based on generator-bounded metrics.

### Scenario H: A Noisy Benchmark Run

One run exhibits abnormally high p99 while another process runs compaction on the host.

**Analysis:** Document co-tenancy and exclude the run from comparisons only under predefined exclusion criteria. Re-run in an isolated environment; retain noisy results in historical logs rather than deleting them.

### Scenario I: High Queue Wait, Stable KDF Duration

KDF still takes 200 ms, yet login p99 jumps to 2 seconds.

**Analysis:** The bottleneck is admission/queueing or the worker pool. Measure queue wait separately, inspect semaphore limits and arrival rates, and adjust concurrency/scaling after verifying memory/CPU headroom.

### Scenario J: Memory-Hard KDF Increases Swapping

Dashboard still shows free RAM, yet swap/page faults rise and p99 stretches out.

**Analysis:** Memory pressure can emerge before OOM. Inspect cgroup working set, reclaim, page faults, and memory bandwidth; lower in-flight concurrency or provision adequate memory.

## 22. Test Matrix and Acceptance Criteria

| Scenario | Check | Expected Outcome |
| --- | --- | --- |
| KDF concurrency 1 | Baseline hash/verify | p50/p95/p99, throughput, and RSS recorded |
| Concurrency sweep | 2, 4, 8, ... | Safe plateau/knee identified |
| Argon2id `p` sweep | Varying internal lanes | `p` vs. `C` impacts distinguished |
| Scrypt concurrency | N/r/p profile | RAM/CPU and p99 measured |
| bcrypt/PBKDF2 concurrency | Legacy cost/iterations | CPU saturation identified |
| Fixed arrival rate | Steady load and bursts | Queue/drops/rejects fully recorded |
| Rehash mixed workload | Verify legacy + new hash | Peak RAM and p99 within budget |
| Memory pressure | Approaching stop threshold | Test halts safely without unexpected OOM |
| CPU quota | Throttling | Results reflect actual quota |
| Generator saturation | Generator CPU/network | Generator limits not mistaken for server limits |
| Application path | Semaphore/DB/session | Queue wait and dependency time isolated |
| Correctness | Correct/wrong passwords | Verification outcomes accurate |
| Privacy | Logs/APM/reports | No passwords/hashes/salts/tokens |
| Repeatability | Repeated runs | Manifest and variance recorded |

### 22.1. Acceptance Checklist for a Benchmark Run

- [ ] Correct libraries, runtime, KDF scheme, and profile.
- [ ] CPU, RAM, container quotas, and environment versions recorded.
- [ ] Synthetic data used, no production credentials.
- [ ] Request concurrency, KDF concurrency, and KDF parallelism distinguished.
- [ ] Warm-up, measurement, and repetitions included.
- [ ] Throughput, p50/p95/p99, CPU, peak RSS, queueing, and errors measured.
- [ ] Fixed-concurrency sweep executed.
- [ ] Fixed-arrival-rate test executed at expected load.
- [ ] Scheduled, completed, rejected, timed-out, and dropped requests recorded.
- [ ] Mixed legacy profiles and rehash paths tested if applicable.
- [ ] Stop conditions defined and safety boundaries respected.
- [ ] Load generator is not the bottleneck.
- [ ] Report separates measured values from estimates.
- [ ] Saturation knee and candidate concurrency concluded alongside limits.
- [ ] Contains no passwords, encoded hashes, salts, tokens, or account IDs.

## 23. Concurrency Benchmarking Implementation Checklist

- [ ] Define benchmark target: KDF library, application path, or end-to-end login.
- [ ] Select operation: hash, verify, mismatch, rehash, or workload mix.
- [ ] Specify Argon2id `m/t/p`, scrypt `N/r/p`, bcrypt cost, or PBKDF2 PRF/iterations.
- [ ] Distinguish request concurrency, KDF operation concurrency, and internal parallelism.
- [ ] Start at low concurrency and step up in controlled increments.
- [ ] Measure throughput, p50/p95/p99, CPU, RAM/peak RSS, queue wait, and errors.
- [ ] Inspect memory bandwidth, cache/NUMA, and CPU throttling where relevant.
- [ ] Use fixed concurrency to locate the saturation knee.
- [ ] Use fixed arrival rate to verify SLOs and avoid coordinated omission.
- [ ] Benchmark each legacy scheme/profile and rehash workload.
- [ ] Separate queue wait, KDF execution, DB time, and end-to-end latency.
- [ ] Size semaphores/bounded queues by resource budgets, not thread counts alone.
- [ ] Set stop conditions prior to OOM, sustained throttling, or p99 breach.
- [ ] Isolate benchmarks from production and uncontrolled workloads.
- [ ] Use synthetic test data; never log passwords/hashes/tokens.
- [ ] Archive manifest, runtime/library versions, hardware, and repeat results.
- [ ] Select operational concurrency below the saturation knee and verify with load tests.
- [ ] Re-run after changes to KDF parameters, libraries, runtimes, or instance classes.

**Conclusion:** **Concurrency benchmarking** must measure both independent KDF operation counts and internal algorithmic parallelism. For Argon2id/scrypt, RAM and memory bandwidth can bound concurrency before CPU; for bcrypt/PBKDF2, CPU contention and throttling typically need close attention. Use **concurrency sweeps** to locate the saturation knee, **arrival-rate tests** to verify SLOs, and measure p50/p95/p99 alongside throughput, peak RSS, queue wait, and errors. Results are only valid when workloads, environments, and measurement conditions are fully documented—enabling selection of worker pools and admission limits that maintain steady performance without weakening password-hashing work factors.
