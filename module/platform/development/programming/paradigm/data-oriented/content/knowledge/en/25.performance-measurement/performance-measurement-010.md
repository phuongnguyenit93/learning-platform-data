# Assessing Variability, Reliability, and Reproducibility

A team developing a learning-progress processing engine tries moving data from a list of objects to primitive arrays under **Structure of Arrays (SoA)**. On the first run, the SoA version is “28% faster”. On the second run, it is only 5% faster. On CI, it is even slower. So is the optimization actually effective? Which result should be trusted, and how can someone else reproduce the experiment?

The answer does not lie in a single `System.nanoTime()` number. Every performance measurement is shaped by **variability**: CPU scheduling, the JIT compiler, the garbage collector, caches, allocation placement, machine temperature, workload, network, I/O, sampling strategy, and the very order in which benchmarks run. A sound conclusion must present **experimental conditions, observed effect sizes, and uncertainty**, rather than cherry-picking the single fastest run.

In the **DATA_ORIENTED_PROGRAMMING** module, performance connects to explicit data representation, minimizing mutation, locality, memory layout, ECS, batch processing, and SIMD. However, **a hardware-friendly design does not automatically guarantee faster execution**. We must test the exact same data contract, preserve correctness, control confounders, and measure both kernels and real pipelines.

This lesson belongs to the **Performance Measurement** chapter and focuses on three requirements:

1. **Variability:** How much do results fluctuate, and why?
2. **Reliability:** Is the evidence strong enough to support a conclusion given the stated margins of error and risks?
3. **Reproducibility:** Can others rerun with documented data, code, configurations, and methodology to verify the conclusion?

A good measurement study **can conclude there is insufficient evidence**. That is a useful engineering result, not a failure.

## 1. Learning objectives

After this lesson, you will be able to:

1. Define metrics with explicit **units, scope, better/worse direction, and correctness contracts**.
2. Distinguish within-run variability, cross-run variability, cross-process/fork variability, cross-machine variability, and cross-environment variability.
3. Identify noise sources: JIT/warm-up, GC, scheduler, thermal throttling, CPU frequency, NUMA, caches, I/O, and load noise.
4. Explain why **one million iterations inside a single loop do not make one million independent samples**.
5. Compute and interpret means, medians, sample standard deviations, IQR, percentiles, and coefficients of variation where appropriate.
6. Use **paired baseline–candidate blocks**, alternate A/B order, and compute speedups on **log-ratios**.
7. Distinguish confidence intervals, effect size, statistical significance, and practical operational significance.
8. Understand limitations of P95/P99, coordinated omission, tail latency, and representative load.
9. Design warm-up, measurement, forks, sample sizes, seeds, and benchmark manifests to increase reproducibility.
10. Write a Java 17 program measuring an AoS and SoA kernel in pairs, checking correctness, and printing transparent statistics.
11. Know when to use JMH, profilers, JFR, and end-to-end load tests instead of a custom harness.
12. Evaluate changes across throughput, latency, allocation/GC, memory bandwidth, tail latency, and correctness rather than a single fast/slow number.
13. Test changes to batch sizes, concurrency, ECS layouts, and SIMD without mistaking semantic differences for performance gains.
14. Present an **auditable and rerunnable benchmark report**.

## 2. Start with a testable performance question

Vague question:

> “Is SoA faster than AoS?”

Clearer question:

> “With 80,000 entities initialized from the same seed, a kernel reading only `x` and `vx`, on JDK 17 and a specific CPU, with data already in RAM and excluding layout conversion time, is SoA's per-scan latency at least 10% lower than AoS?”

The second question defines:

- **Workload:** 80,000 entities, two fields accessed.
- **Baseline:** AoS object layout.
- **Candidate:** SoA primitive arrays.
- **Measurement scope:** scan kernel only, excluding conversion.
- **Metric:** time per scan pass.
- **Run conditions:** specific JDK/hardware.
- **Practical threshold:** at least 10%, not just non-zero.
- **Correctness:** both kernels produce identical outputs per contract.

If the actual question is *“Does the entire service meet SLAs better after changing layout?”*, then a kernel microbenchmark is only **one component piece of evidence**; you must also measure conversion, I/O, queueing, GC, retries, and behavior under load.

### 2.1. Hypotheses and acceptance criteria

Example:

```text
H0 (for decision-making):
  Insufficient evidence that SoA reduces kernel latency
  by at least 10%.

Engineering goal:
  SoA improves latency >= 10%
  while preserving correctness.

Safety constraints:
  Does not push peak memory past budget;
  does not worsen service P99;
  does not change output semantics.
```

The 10% threshold here is a **pedagogical assumption**; replace it with a threshold grounded in SLAs, maintenance effort, and deployment risk.

Never treat `p < 0.05` as sufficient to ship if the effect size is only 0.1% and fails to address the real bottleneck.

## 3. Properly defining metrics, units, and denominators

| Metric | Units | Better direction | Caution |
| --- | --- | --- | --- |
| Time per operation | ns/op, µs/op, ms/op | Lower | Must define the operation |
| Throughput | ops/s, records/s, bytes/s | Higher | Depends on traffic mix/load |
| P50/P95/P99 latency | ms/request | Lower | Depends on request sampling |
| Allocation rate | bytes/op, MiB/s | Usually lower | Heap differs from native memory |
| GC pauses / allocation pressure | ms, count, bytes/s | Goal-dependent | Must examine tail latency |
| Peak live memory | MiB/GiB | Lower under equal workload | Define heap/RSS/native |
| CPU utilization | % cores / CPU-seconds | Not straightforward | Low CPU may mean I/O bottleneck |
| Memory bandwidth | GiB/s | Depends on kernel and budget | High may mean redundant work |
| Cache misses | events/op or rate | Usually lower | Must normalize and interpret |
| Energy per operation | J/op | Usually lower | Instrumentation and environment matter |

**Figures must have clear denominators.** One “scan of 80,000 entities” is a kernel-level operation; an API request may contain multiple scans, serialization, and database calls. Never compare `ns/entity` of a kernel with `ms/request` to extrapolate end-to-end speedup.

### 3.1. Latency and throughput do not automatically invert

In an ideal model of one worker executing identical operations sequentially:

\[
\mathrm{throughput} \approx \frac{1}{\mathrm{time/op}}
\]

However, with multiple workers, batching, pipelining, queues, I/O, or varying workloads, throughput and latency need not move in lockstep.

For instance, larger batches cut syscalls and raise `records/s` while forcing the first item to wait longer; P99 latency can degrade even as throughput climbs.

### 3.2. Units and operation names

A benchmark reporting:

```text
A: 10 ns/op
B: 8 ns/op
```

is incomplete if A processes 1 record and B processes 100 records. Specify:

```text
op = one full processing pass over N records
N = 80,000
input = same logical dataset
outputs = identical semantics and verified correctness
```

**The more explicit the denominator, the lower the risk of comparing apples to oranges.**

## 4. Variability enters from multiple layers

### 4.1. Variability within a single run

- OS CPU scheduler migrating threads across cores.
- GC pauses intruding between samples.
- Cache and TLB state shifts.
- JIT compilation, deoptimization, or uncommon traps.
- CPU frequency scaling due to temperature and power limits.
- Background processes sharing CPU and memory bandwidth.

### 4.2. Variability across JVM startups

- Code JIT-compiled at different points and profiles.
- Different memory allocations, heap layouts, and object placements.
- Class loading and static initialization occurring differently.
- Address-space randomization and NUMA placement differing.
- Different GC cycles and warm-up histories.

### 4.3. Variability across environments

- CPU architecture, core counts, cache hierarchy, SMT.
- JDK vendor/build/version and JVM flags.
- OS, kernel, scheduler, and container resource limits.
- BIOS/power policies or turbo boost.
- Memory bandwidth, NUMA, storage/network.
- Cloud instance noisy neighbors.
- Dataset size, skew, and hot-key frequencies.

### 4.4. Genuine workload variability

Not all variation is “noise to remove”. If production sees:

```text
80% small requests
15% medium requests
5% very large requests
```

then the cost of very large requests and P99 are **part of the reality to measure**, not outliers to delete so charts look prettier.

Distinguish:

**Measurement noise** — from the measurement process or environment.

**Workload variation** — real differences in inputs, load, and code paths.

**Systematic bias** — skew from experimental design, such as always running B after A once the CPU is hot.

## 5. Independent sample units: the *pseudoreplication* fallacy

Suppose inside a loop:

```text
for 1_000_000 times:
    run kernel A
```

You measure elapsed time once for the whole loop and divide by 1,000,000.

That is **one observation of one measurement window**, not 1,000,000 independent timing observations. Those iterations share:

- The same process.
- The same JIT state.
- The same caches and CPU frequency.
- The same GC/OS conditions.
- The same measurement clock.
- The same input.

Treating every iteration as an independent sample and plugging \(n=1{,}000{,}000\) into a confidence interval formula can **drastically underestimate uncertainty**.

### 5.1. Stratifying measurements

A sound hierarchy:

```text
Machine / environment
  └── JVM fork / process
       └── measurement block
            ├── A measurement window
            └── B measurement window
                 └── many repeated operations
```

Categories:

- **Operation:** work unit for reporting `ns/op`.
- **Measurement window:** multiple operations batched to reduce clock overhead.
- **Paired block:** an A/B comparison run under adjacent conditions.
- **Fork:** independent JVM process with its own warm-up and JIT.
- **Machine/run day:** higher level for testing cross-environment reproducibility.

Never treat operations inside the same window as **independent repetitions of the whole experiment**.

### 5.2. Autocorrelation

If samples speed up or slow down in consecutive streaks due to thermal shifts or GC, adjacent samples correlate.

Under positive correlation, applying:

\[
SE=\frac{s}{\sqrt n}
\]

as though n samples were independent can be **overly optimistic**. Mitigate at design time by using multiple independent forks, sensible block sizes, inspecting time series, or applying dependency-aware methods like block bootstrapping.

**Never treat statistical formulas as rubber stamps for confidence when their assumptions do not hold.**

## 6. Descriptive statistics: look at the whole distribution

Given timing samples:

```text
100, 101, 99, 100, 103, 98, 180  (µs)
```

One 180 µs sample pulls the mean up noticeably while the median stays near 100 µs. Both statistics answer different questions.

### 6.1. Mean and median

Arithmetic mean:

\[
\overline x=\frac{1}{n}\sum_{i=1}^n x_i
\]

Suited to discussing **expected cost per operation** or total work when distribution and sampling are well-defined.

Median splits the distribution at 50%. It resists a few extreme samples yet **hides the slow tail**. A service with a 10 ms median and 800 ms P99 can still deliver a terrible user experience.

### 6.2. Sample variance and sample standard deviation

\[
s^2=\frac{\sum_{i=1}^{n}(x_i-\overline x)^2}{n-1}
\]

\[
s=\sqrt{s^2}
\]

`n-1` is standard **sample variance** for estimating dispersion from observations under appropriate assumptions. Standard deviation \(s\) shares the metric's units, e.g., µs.

Do not confuse:

- **SD:** spread of individual samples.
- **SE:** uncertainty of an estimate such as the sample mean, under specific assumptions.

A large SD does not render every estimate useless; a small SE does not mean production workloads have low variance.

### 6.3. Coefficient of variation (CV)

\[
CV=\frac{s}{\overline x}
\]

CV helps compare relative spread for **positive ratio-scale metrics** such as time/op. When the mean is zero or near zero, CV becomes unstable or meaningless.

Never use CV across arbitrary metrics, especially when negative values exist or the zero point is not a true ratio origin.

### 6.4. IQR and percentiles

**IQR**:

\[
IQR=Q_{75}-Q_{25}
\]

is the interquartile range between the first and third quartiles; helpful for describing central spread without sensitivity to extremes.

**Percentiles P95/P99** describe observed distributions: roughly 95%/99% of requests have latency at or below that threshold, depending on quantile estimation rules.

For finite samples, libraries differ in **quantile calculation conventions** (nearest-rank, linear interpolation...). Document the exact method when exact numbers must be reproduced.

## 7. Summary tables should not contain only a “fastest” cell

Minimum report per variant:

| Field | Example |
| --- | --- |
| Workload | Scan 80,000 entities, `x`/`vx` fields only |
| JVM forks | 5 |
| Measurement blocks/fork | 20 |
| Operations/window | 40 scan passes |
| Mean ns/scan | With units and confidence interval |
| Median ns/scan | With units |
| SD/IQR | Describes dispersion |
| A/B comparison | Paired log-ratios by block/fork |
| Correctness | Kernel outputs verified |
| Limitations | Excludes conversion/GC startup |
| JDK/CPU/flags | Logged from manifest |

Numbers in this table are **illustrative experimental designs**, not real measured outputs.

### 7.1. Inspect time series before aggregating

If samples read:

```text
block 1..10:    ~120 ns/op
block 11..20:   ~95 ns/op
block 21..30:  ~150 ns/op
```

the JVM may still be warming up, the CPU throttling, or workload shifting. Collapsing everything into one mean obscures **state transitions**.

Plot or inspect samples in sequence, examine GC/JIT/CPU logs if available, and explain drift before drawing conclusions.

## 8. A confidence interval is not a 95% probability range for samples

Suppose we want to estimate the **mean** of a metric. With sufficiently independent blocks/forks and suitable assumptions, a t-based confidence interval can be written:

\[
CI_{\text{mean}}:
\quad
\overline x \pm
t_{1-\alpha/2,n-1}\,\frac{s}{\sqrt{n}}
\]

Conceptually, if an experiment is repeated infinitely often under identical procedures, intervals built this way cover the fixed parameter at the nominal rate **when statistical assumptions hold**.

Incorrect interpretation:

> “There is a 95% probability that the true mean lies inside this specific CI.”

Under standard frequentist interpretation, the true parameter is fixed while the interval computed from data is random. Safer phrasing:

> “This is a 95% confidence interval constructed under the stated method and assumptions.”

### 8.1. A narrow CI does not prove validity

A benchmark run 10,000 times on an **unrepresentative non-production workload** can produce a razor-thin CI whose numbers fail completely on large payloads or multi-tenant production traffic.

That is **bias / external validity failure**, which more samples never fix.

### 8.2. Mean CIs differ from P99 CIs

The t-formula above applies to means under appropriate conditions. **Never apply it directly to P99 percentiles**; quantile distributions, sample dependencies, tail counts, and sampling methods require dedicated approaches.

For tail latency, consider bootstrapping over **appropriate independent units** or quantile-specific estimation methods suited to the data, with explicit caveats.

## 9. Paired A/B comparison design

Two data layouts:

- **A:** AoS — `Point[]`, each element containing `x` and `vx`.
- **B:** SoA — `double[] xs`, `double[] vxs`.

An uncontrolled design:

```text
Run A all morning
Run B all afternoon
```

If the afternoon machine warms up or sees background traffic, the gap may reflect environment rather than code.

**Paired blocks** design:

```text
block 1: A, B
block 2: B, A
block 3: A, B
block 4: B, A
...
```

Within each block, inputs match and conditions are adjacent, alternating order to reduce **order-effect** bias.

### 9.1. Why analyze by pairs?

Suppose on the same day:

| Block | A (µs) | B (µs) | B/A | Speedup A/B |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 110 | 100 | 0.909 | 1.100 |
| 2 | 122 | 113 | 0.926 | 1.080 |
| 3 | 98 | 92 | 0.939 | 1.065 |
| 4 | 140 | 128 | 0.914 | 1.094 |

Each pair shares similar CPU frequency drift. Within-pair ratios **cancel much shared noise**, though not all, especially if A and B interact via caches and thermal state.

### 9.2. Pairing is invalid when variants differ in workload

If A processes 100,000 records and B processes 80,000 records, `ns/scan` ratios compare incompatible quantities unless normalized under explicitly defined semantics.

A valid pair requires:

- Identical logical inputs.
- Identical output/correctness contracts.
- Identical timing scope.
- State mutated by A must not become altered input for B, unless intentional to the workload.
- Matching quotas, loads, and relevant run conditions.

## 10. Speed ratios and log-ratios

When **lower latency is better**:

\[
r_i=\frac{T_{A,i}}{T_{B,i}}
\]

\(r_i>1\) means B was faster than A in block i.

To aggregate across pairs, use logarithms:

\[
d_i=\ln(r_i)
=\ln(T_{A,i})-\ln(T_{B,i})
\]

\[
\overline d=\frac{1}{n}\sum_{i=1}^{n}d_i
\]

**Geometric mean speedup**:

\[
G=\exp(\overline d)
\]

Why:

- Ratios are multiplicative; logs turn them into additive differences.
- `1.2x` and `1/1.2x` have symmetric logs.
- Geometric mean summarizes central multiplicative effects, **not** the ratio of summed times.
- Paired comparisons preserve A/B co-variation within each block.

### 10.1. Illustrative confidence interval for log-speedup

If \(d_i\) can be treated as **independent observational units** and mean log-difference is estimated under a suitable t-model:

\[
s_d=\sqrt{\frac{\sum(d_i-\overline d)^2}{n-1}}
\]

\[
SE_d=\frac{s_d}{\sqrt n}
\]

\[
CI_{95\%,G}
=
\left[
\exp(\overline d-t_{.975,n-1}SE_d),
\exp(\overline d+t_{.975,n-1}SE_d)
\right]
\]

This is a **simple estimation model** that does not automatically cure autocorrelation, cross-fork dependencies, or selection bias. With multiple forks and blocks, treat forks as independent replication units or use hierarchical modeling rather than assuming every block is independent.

### 10.2. Decision thresholds

Example outcome:

```text
Estimated geometric speedup: 1.12x
95% CI: [1.04x, 1.20x]
```

Under the chosen model and assumptions, data **supports B beating A** on this kernel; however, it **does not firmly establish the 10% minimum threshold**, since the 1.04x lower bound sits below 1.10x.

If:

```text
95% CI: [0.96x, 1.18x]
```

then evidence **cannot distinguish faster from slower**. Never interpret this as “A and B are equal”.

If:

```text
95% CI: [0.99x, 1.01x]
```

and the project defines differences within ±2% as practically equivalent, formulate an **equivalence/non-inferiority** test with that bound. That is a different statistical question from “failing to reject no difference”.

### 10.3. Throughput ratios must invert direction

When **higher throughput is better**, speedup is defined as:

\[
r_i=\frac{\mathrm{throughput}_{B,i}}
{\mathrm{throughput}_{A,i}}
\]

Never plug throughput into latency's ratio formula and label it “speedup” without checking metric polarity.

## 11. Reliability differs from “statistically significant”

**Effect size:** magnitude of impact, e.g., 1.12x speedup.

**Statistical uncertainty:** uncertainty due to sampling, methods, and assumptions; describable with CIs.

**Engineering significance:** whether the gain justifies code complexity, memory increase, risk, or operating cost.

**External validity:** whether findings carry over to real workloads, machines, JDKs, and worker counts.

A tiny p-value can accompany a trivial effect not worth shipping. Conversely, a huge effect across only two forks still carries high uncertainty.

### 11.1. Avoid choosing results after peeking at data

A self-deceiving habit:

```text
Run 20 benchmarks.
Pick the 3 benchmarks where B won most.
Publish only those 3 flattering results.
```

Running many comparisons inflates the chance of finding “pretty” gaps by luck alone. Instead:

- Pre-register primary metrics and comparisons.
- Report unfavorable results as well.
- Account for multiple comparisons when making statistical claims across hypotheses.
- Use holdout/replication runs after exploring many configurations.
- Never keep adding samples until the CI/p-value looks nice without a valid stopping rule.

### 11.2. A kernel gain does not guarantee a service gain

If a kernel is 10% of end-to-end time, speeding up the kernel 2x gives an Amdahl system speedup bound of:

\[
S_{\text{overall}}
=
\frac{1}{(1-f)+f/s}
\]

With \(f=0.10\), \(s=2\):

\[
S_{\text{overall}}=\frac{1}{0.90+0.05}
\approx 1.053
\]

Roughly **5.3%** in a simplified model ignoring interaction or overlap. If layout changes also add conversion and peak memory, net benefit can be smaller or negative.

## 12. Tail latency: P95/P99 are not decoration

An API might exhibit:

```text
P50 = 10 ms
P95 = 40 ms
P99 = 500 ms
```

A handful of very slow requests affect SLAs, timeouts, and end users. Never look solely at hot-loop `ops/s`.

### 12.1. P99 requires sufficient tail observations

Across 100 independent requests under nearest-rank, P99 sits right next to the maximum; the estimate is highly unstable.

Across 10,000 requests, the 1% tail contains roughly 100 observations **in expectation** if samples are representative and independent. Yet requests caught inside one GC or network incident **correlate**, lowering effective independent information.

There is no single “N requests is enough” rule for every P99. Factor in desired precision, tail shape, and dependency.

### 12.2. Never blend histograms arbitrarily

Taking precomputed percentiles:

```text
Server A's P99
Server B's P99
-> average the two numbers
```

does not produce the service-wide P99.

To compute combined P99, use **distributions/histograms or raw observations** weighted accurately by request volume, windows, and metric definitions.

### 12.3. Coordinated omission

A load generator structured as:

```text
send request
wait for response
send next request
```

**throttles its send rate whenever the service slows down**. It omits queueing delays users experience if real traffic keeps arriving at a scheduled rate.

In open-loop workloads, arrival schedules independent of completion times expose queueing latency. However, if load exceeds capacity, queues grow rapidly and require experiment safeguards to avoid crashing the environment.

**Always document the request arrival model:** closed-loop, open-loop, arrival rate, concurrency cap, and how unfinished requests are counted.

### 12.4. Timeouts and dropped requests

If you log latencies only for **completed successes**, dropping timed-out requests from histograms, P99 can look “better” right as the system collapses.

Report separately:

```text
completed successes
errors
timeouts
dropped/rejected
outstanding at test end
latency distribution of observed outcomes
```

For SLAs, error rates and timeout rates belong in the conclusion, never hidden from view.

## 13. Warm-up and JIT: measure the right system state

Java HotSpot may interpret bytecode before compiling/optimizing heavily invoked methods. Early and steady phases yield different latencies.

A microbenchmark on JDK 17 typically requires:

1. Allocating and initializing inputs **before** measurement if targeting only the kernel.
2. Warming up enough so hot methods compile and runtime approaches the intended steady state.
3. Never assuming a fixed 3 warm-up passes fits every benchmark.
4. Recording JDK build, VM flags, and GC.
5. Separating startup/cold-path tests into a **distinct experiment** when startup matters.

### 13.1. Hot paths and cold paths are two different problems

Long-lived server services care about steady-state throughput/P99. A CLI running 50 ms and exiting cares about startup + class loading, which must not be excluded.

If you need startup numbers, **warming up to skip startup** measures the wrong target rather than making a better benchmark.

### 13.2. JIT and dead-code elimination

Dangerous benchmark:

```java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    int x = i * 2; // x is unused.
}

long elapsed = System.nanoTime() - start;
```

The JIT can eliminate unobserved work. Very fast numbers fail to reflect the intended algorithm cost.

Force valid result usage via return values or JMH `Blackhole`. Note that **assigning a single `volatile` variable does not guarantee immunity to all compiler optimizations**; verify benchmark logic and outputs.

### 13.3. Constant folding and overly trivial inputs

If every input is zero or a compile-time constant, the JIT can specialize away real work. Build inputs at runtime with a fixed seed and representative distribution.

Deterministic inputs for reproducibility **do not mean** compile-time constants.

## 14. GC, memory pressure, and native resources

In DOP, a change may:

- Reduce Java objects via primitive arrays.
- Increase intermediate buffer sizes.
- Cut allocation rate while raising retained memory.
- Reduce GC frequency while holding long-lived snapshots longer.
- Shift heap allocations to direct/native memory without lowering total RSS.

Therefore measure in parallel:

```text
ns/op or records/s
heap allocated bytes/op
GC count / pause times
heap used / committed
direct buffer capacity
RSS / native memory
peak in-flight bytes
```

### 14.1. `gc.alloc.rate.norm` misses native allocations

With JMH's GC profiler, metrics reflect heap allocations per operation within profiler scope. Never assume direct `ByteBuffer`/JNI/FFM allocations missing from that metric carry “zero allocation cost”.

Use native memory / RSS tooling and check each tool's coverage scope.

### 14.2. Compare peak memory at the right instant

An AoS → SoA conversion pipeline might hold:

```text
AoS source:       50 MiB
SoA destination:  25 MiB
Temporary index:   8 MiB
```

Peak memory during conversion can exceed both steady-state before and after. Under multiple in-flight batches in production, multiply accordingly.

Checking only steady-state heap after GC can miss **allocation spikes** causing OOMs or latency outliers.

### 14.3. GC is part of the workload, not automatically an outlier

If GC pauses occur during production request serving, stripping all GC-affected samples from end-to-end latency hides the very phenomenon under study.

Isolate GC from kernel microbenchmarks **only when study scope explicitly says so**, while reporting real-GC performance separately.

## 15. Reproducibility: an experiment needs a “manifest”

To let others rerun, archive a manifest alongside reports:

```yaml
experiment: aos-vs-soa-x-projection
hypothesis: soa-reduces-scan-time
codeRevision: "git-commit-or-build-id"
datasetVersion: "generated-v1"
seed: 20261213
logicalEntityCount: 80000
recordFields: "x,vx"
operation: "one full scan"
scope: "kernel only; exclude layout conversion"
warmupWindows: 12
measurementBlocks: 40
repetitionsPerWindow: 40
order: "balanced AB/BA"
jdk: "exact vendor/build from run"
jvmFlags: "record all non-default flags"
gc: "record collector and heap config"
cpu: "model/core/cache info from run"
os: "name/version"
isolation: "record CPU affinity or sharing policy"
backgroundLoad: "record concurrent load"
measurementTool: "manual JDK17 harness; limitations recorded"
correctnessOracle: "AoS and SoA numeric result equality"
statisticalUnit: "paired block; within-process dependence noted"
primaryMetric: "ns/full-scan"
primaryEffect: "geometric speedup AoS/SoA"
acceptanceCriterion: "lower CI bound >= 1.10x"
```

This is a **manifest template**, not real run data; environmental fields must be populated from the actual host, never copied blindly from examples.

### 15.1. Store raw samples

Saving only:

```text
B is 12% faster than A
```

prevents anyone from auditing outliers, drift, ratios, or CI formulas.

Store:

```text
fork, block, order, seed,
A_ns_per_op, B_ns_per_op,
elapsed, correctnessStatus,
environmentMetadata
```

When using production request traces, enforce PII/secret sanitization, sampling policies, and access controls.

### 15.2. Repeatability, reproducibility, and replication

In many measurement guidelines:

- **Repeatability:** re-running under the same setup and nearly identical conditions.
- **Reproducibility:** another person or setup reproducing the effect following the documented method.
- **Replication:** conducting an independent experiment to verify whether conclusions still hold.

Exact terminology can vary by field; **state your report's definitions** to avoid ambiguity.

### 15.3. Keep logic and comparison conditions equivalent

When comparing AoS/SoA:

- Same `x`, `vx` data and same formula.
- Same entity count.
- Never let one side skip validation the other performs if targeting end-to-end.
- Keep input/preparation outside timing only for kernel-only; include them when real production pays that cost.
- Never change layout, algorithm, concurrency, and batch size in **one** experiment and credit everything to layout.

## 16. Running example design: AoS vs. SoA

Logical data:

```text
entity[i]:
  x   = position along one axis
  vx  = velocity along that axis

kernel:
  sum += x[i] + vx[i] * dt
```

Two representations:

**Array of Structures (AoS):**

```java
record Point(double x, double vx) {}

Point[] points;
```

**Structure of Arrays (SoA):**

```java
double[] xs;
double[] vxs;
```

Identical formula in identical index order. Therefore in this example, `double` results can be compared directly via **bitwise equality** on the same JDK since both kernels preserve order and operations; the code runs this check.

This is not a verdict that AoS is always slower than SoA:

- `Point[]` in Java is an array of references to record objects, while SoA holds contiguous primitive arrays.
- If all fields of an object are used together, AoS can make sense.
- If scanning only a couple of columns, SoA often helps locality.
- JIT, dataset size, caches, vectorization, object layout, and alignment all matter.
- If sources arrive as AoS and each request converts to SoA, **include conversion in end-to-end measurements**.

**What must be verified by measurement** is performance for the **specific workload, runtime, and scope**, without pre-declaring a winner.

## 17. Java 17: an auditable variability-measurement program

To make a reproducible experiment concrete, we build **`PerformanceVariabilityDemo.java`** in plain JDK 17. It measures AoS and SoA kernels on **the same logical data**, checks outputs, warms up, and runs paired comparisons.

Illustrative design:

```text
N = 80,000 entities
data seed = 20261213
warmup = 12 windows per variant
measurement = 40 A/B pairs
each window = 40 scan passes
AB/BA order = seeded shuffle, balanced 20/20
observation unit = ns / one full scan of all N entities
```

One scan computes:

\[
\mathrm{sum}=\sum_{i=0}^{N-1}(x_i+v_{x,i}\,dt)
\]

In the program, `dt` varies slightly per pass to limit constant-based optimizations; both variants receive the same `dt` sequence. Results flow into a `volatile` sink.

**Important:** this is a **teaching harness**, not JMH or independent multi-process trials. Printed confidence intervals are **illustrative assuming blocks are reasonably independent**, though same-JVM pairs can correlate.

### 17.1. Full Java code

```java
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Locale;
import java.util.SplittableRandom;

public final class PerformanceVariabilityDemo {
    private PerformanceVariabilityDemo() {}

    private static final long SEED = 20261213L;
    private static final int N = 80_000;
    private static final int WARMUP = 12;
    private static final int BLOCKS = 40;
    private static final int REPEATS = 40;

    private static volatile double observed;

    private record Point(double x, double vx) {}

    private record Data(
            Point[] aos, double[] xs, double[] vxs
    ) {}

    private record Stats(
            double mean, double median, double sd,
            double p95, double min, double max
    ) {}

    private static Data createData(int n, long seed) {
        SplittableRandom random =
                new SplittableRandom(seed);

        Point[] aos = new Point[n];
        double[] xs = new double[n];
        double[] vxs = new double[n];

        for (int i = 0; i < n; i++) {
            double x = random.nextDouble(
                    -1000.0, 1000.0
            );
            double vx = random.nextDouble(
                    -10.0, 10.0
            );

            aos[i] = new Point(x, vx);
            xs[i] = x;
            vxs[i] = vx;
        }

        return new Data(aos, xs, vxs);
    }

    private static double scanAos(
            Point[] points, double dt
    ) {
        double sum = 0.0;

        for (Point point : points) {
            sum += point.x() + point.vx() * dt;
        }

        return sum;
    }

    private static double scanSoa(
            double[] xs, double[] vxs, double dt
    ) {
        double sum = 0.0;

        for (int i = 0; i < xs.length; i++) {
            sum += xs[i] + vxs[i] * dt;
        }

        return sum;
    }

    private static void verifySameResult(Data data) {
        for (int i = 0; i < 8; i++) {
            double dt = 0.125 + i * 0.000001;

            double a = scanAos(data.aos(), dt);
            double b = scanSoa(
                    data.xs(), data.vxs(), dt
            );

            if (Double.doubleToLongBits(a)
                    != Double.doubleToLongBits(b)) {
                throw new AssertionError(
                        "Result mismatch at dt=" + dt
                );
            }
        }
    }

    private static double measureAos(
            Data data, int repetitions
    ) {
        double result = 0.0;
        long started = System.nanoTime();

        for (int k = 0; k < repetitions; k++) {
            double dt = 0.125 + (k % 8) * 0.000001;
            result += scanAos(data.aos(), dt);
        }

        long elapsed = System.nanoTime() - started;
        observed = result;

        if (elapsed <= 0L) {
            throw new AssertionError(
                    "Measurement window too short"
            );
        }
        return (double) elapsed / repetitions;
    }

    private static double measureSoa(
            Data data, int repetitions
    ) {
        double result = 0.0;
        long started = System.nanoTime();

        for (int k = 0; k < repetitions; k++) {
            double dt = 0.125 + (k % 8) * 0.000001;

            result += scanSoa(
                    data.xs(), data.vxs(), dt
            );
        }

        long elapsed = System.nanoTime() - started;
        observed = result;

        if (elapsed <= 0L) {
            throw new AssertionError(
                    "Measurement window too short"
            );
        }
        return (double) elapsed / repetitions;
    }

    private static boolean[] balancedOrders(
            int blocks, long seed
    ) {
        if (blocks < 2 || blocks % 2 != 0) {
            throw new IllegalArgumentException(
                    "Block count must be even and >= 2"
            );
        }

        boolean[] aosFirst = new boolean[blocks];

        for (int i = 0; i < blocks / 2; i++) {
            aosFirst[i] = true;
        }

        SplittableRandom random =
                new SplittableRandom(seed);

        // Fisher-Yates: seed determines order.
        for (int i = blocks - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            boolean temp = aosFirst[i];
            aosFirst[i] = aosFirst[j];
            aosFirst[j] = temp;
        }

        return aosFirst;
    }

    private static double percentile(
            double[] sorted, double fraction
    ) {
        if (sorted.length == 0
                || fraction <= 0.0
                || fraction > 1.0) {
            throw new IllegalArgumentException(
                    "Invalid percentile"
            );
        }

        // Nearest-rank convention.
        int index = (int) Math.ceil(
                fraction * sorted.length
        ) - 1;

        return sorted[index];
    }

    private static Stats summarize(double[] samples) {
        if (samples.length < 2) {
            throw new IllegalArgumentException(
                    "At least two samples required"
            );
        }

        double sum = 0.0;
        for (double sample : samples) {
            if (!Double.isFinite(sample)
                    || sample <= 0.0) {
                throw new IllegalArgumentException(
                        "Invalid sample"
                );
            }
            sum += sample;
        }

        double mean = sum / samples.length;
        double squares = 0.0;

        for (double sample : samples) {
            double d = sample - mean;
            squares += d * d;
        }

        double sd = Math.sqrt(
                squares / (samples.length - 1)
        );

        double[] sorted = samples.clone();
        Arrays.sort(sorted);

        int n = sorted.length;
        double median = n % 2 == 0
                ? (sorted[n / 2 - 1] + sorted[n / 2]) / 2
                : sorted[n / 2];

        return new Stats(
                mean, median, sd,
                percentile(sorted, 0.95),
                sorted[0], sorted[n - 1]
        );
    }

    private static void printStats(
            String name, Stats stats
    ) {
        System.out.printf(
                Locale.ROOT,
                "%s: mean=%.3f ns/scan, "
                + "median=%.3f, sd=%.3f, "
                + "p95=%.3f, min=%.3f, max=%.3f%n",
                name,
                stats.mean(), stats.median(),
                stats.sd(), stats.p95(),
                stats.min(), stats.max()
        );
    }

    public static void main(String[] args) {
        Data data = createData(N, SEED);

        // Correctness before benchmarking.
        verifySameResult(data);

        for (int i = 0; i < WARMUP; i++) {
            measureAos(data, REPEATS);
            measureSoa(data, REPEATS);
        }

        boolean[] aosFirst =
                balancedOrders(BLOCKS, SEED + 1L);

        double[] aNs = new double[BLOCKS];
        double[] bNs = new double[BLOCKS];
        double[] logRatios = new double[BLOCKS];

        System.out.println(
                "block,order,aos_ns_per_scan,"
                + "soa_ns_per_scan,log_speedup"
        );

        for (int block = 0; block < BLOCKS; block++) {
            if (aosFirst[block]) {
                aNs[block] = measureAos(data, REPEATS);
                bNs[block] = measureSoa(data, REPEATS);
            } else {
                bNs[block] = measureSoa(data, REPEATS);
                aNs[block] = measureAos(data, REPEATS);
            }

            logRatios[block] =
                    Math.log(aNs[block] / bNs[block]);

            System.out.printf(
                    Locale.ROOT,
                    "%d,%s,%.3f,%.3f,%.8f%n",
                    block,
                    aosFirst[block] ? "AB" : "BA",
                    aNs[block], bNs[block],
                    logRatios[block]
            );
        }

        printStats("AoS", summarize(aNs));
        printStats("SoA", summarize(bNs));

        double meanLog = 0.0;
        for (double d : logRatios) {
            meanLog += d;
        }
        meanLog /= BLOCKS;

        double squares = 0.0;
        for (double d : logRatios) {
            double deviation = d - meanLog;
            squares += deviation * deviation;
        }

        double sdLog =
                Math.sqrt(squares / (BLOCKS - 1));
        double seLog = sdLog / Math.sqrt(BLOCKS);

        // t(.975, 39) ~ 2.023: illustrative, requires
        // verifying block independence.
        double critical = 2.023;

        System.out.printf(
                Locale.ROOT,
                "Geometric speedup AoS/SoA: %.4fx%n",
                Math.exp(meanLog)
        );

        System.out.printf(
                Locale.ROOT,
                "Illustrative 95%% interval: "
                + "[%.4fx, %.4fx]%n",
                Math.exp(meanLog - critical * seLog),
                Math.exp(meanLog + critical * seLog)
        );

        System.out.println(
                "seed=" + SEED
                + ", N=" + N
                + ", warmupWindows=" + WARMUP
                + ", blocks=" + BLOCKS
                + ", repetitionsPerWindow=" + REPEATS
        );

        System.out.println(
                "java.version="
                + System.getProperty("java.version")
                + ", vm="
                + System.getProperty("java.vm.name")
                + ", os="
                + System.getProperty("os.name")
                + ", CPUs="
                + Runtime.getRuntime()
                        .availableProcessors()
        );

        System.out.println(
                "jvmArguments="
                + ManagementFactory.getRuntimeMXBean()
                        .getInputArguments()
        );

        System.out.println(
                "observed=" + observed
        );
        System.out.println(
                "Kernel correctness: passed"
        );
    }
}
```

### 17.2. Running the program

```bash
javac PerformanceVariabilityDemo.java
java PerformanceVariabilityDemo
```

Output looks like:

```text
block,order,aos_ns_per_scan,soa_ns_per_scan,log_speedup
0,AB,...,...,...
1,BA,...,...,...
...
AoS: mean=... ns/scan, median=..., sd=...
SoA: mean=... ns/scan, median=..., sd=...
Geometric speedup AoS/SoA: ...x
Illustrative 95% interval: [...x, ...x]
seed=20261213, N=80000, ...
Kernel correctness: passed
```

No `...` values are predicted upfront: actual measured numbers depend on JDK/CPU/load/JIT/GC.

### 17.3. How to read each unit

- **One operation** = one scan over all 80,000 entities.
- **One measurement window** = 40 operations, one elapsed duration divided by 40.
- **One paired block** = one A window and one B window.
- **One execution** = all 40 paired blocks within **the same JVM**.

Thus `P95` printed by the program is the P95 of **per-window average times**, not per-entity or production-request P95 latency.

### 17.4. Why does the code avoid `Thread.sleep()` or `System.gc()`?

Sleeping can reduce load in certain workloads yet does not cure sample bias or guarantee any specific JIT/cache/CPU state.

`System.gc()` does not guarantee immediate GC and can distort the process under test. To study GC effects, measure GC as part of the workload rather than turning every run into an arbitrary GC request.

### 17.5. Limitations of the example

- Does not use JMH forks: blocks have autocorrelation, time drift, and shared caches.
- Does not isolate CPUs or pin CPU affinity.
- Does not measure AoS/SoA creation or layout conversion costs.
- Does not measure end-to-end I/O, GC tail latency, or concurrent throughput.
- Does not eliminate all compiler/JIT benchmark optimizations.
- Checks equality only under identical expression and order; changing reduction order requires revisiting the numeric contract.
- The printed confidence interval is an **illustrative model**, not proving 95% population coverage when assumptions fail.
- Runs on **one seeded workload**; add representative distributions, sizes, and edge cases.

**The program teaches methodology**; never take its numbers directly to dictate production architecture.

## 18. JMH: structured tool for JVM microbenchmarks

**Java Microbenchmark Harness (JMH)** structures warm-up/measurement, JVM forks, parameterization, and measurement modes such as average time, throughput, and sampling.

It prevents many common pitfalls of custom harnesses, yet **does not automatically ensure representative workloads** and cannot replace end-to-end tests.

### 18.1. JMH example for both representations

This example requires **JMH Core and annotation processor dependencies configured in a Maven/Gradle project**, and cannot be compiled with JDK 17 `javac` alone.

Place `LayoutJmh.java` in package `demo`:

```java
package demo;

import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 10, time = 1)
@Fork(3)
public class LayoutJmh {
    @Param({"16384", "80000"})
    public int size;

    private record Point(double x, double vx) {}

    private Point[] aos;
    private double[] xs;
    private double[] vxs;

    @Setup(Level.Trial)
    public void prepare() {
        SplittableRandom random =
                new SplittableRandom(20261213L);

        aos = new Point[size];
        xs = new double[size];
        vxs = new double[size];

        for (int i = 0; i < size; i++) {
            double x =
                    random.nextDouble(-1000, 1000);
            double vx =
                    random.nextDouble(-10, 10);

            aos[i] = new Point(x, vx);
            xs[i] = x;
            vxs[i] = vx;
        }
    }

    // One benchmark op is one full scan.
    @Benchmark
    public double scanAos() {
        double sum = 0.0;

        for (Point point : aos) {
            sum += point.x() + point.vx() * 0.125;
        }

        return sum;
    }

    @Benchmark
    public double scanSoa() {
        double sum = 0.0;

        for (int i = 0; i < xs.length; i++) {
            sum += xs[i] + vxs[i] * 0.125;
        }

        return sum;
    }
}
```

`@Setup(Level.Trial)` separates initialization from the hot kernel. Return values let JMH observe results. This benchmark tests **scan cost**, not array creation, layout conversion, ingestion GC, or network costs.

### 18.2. JMH modes and units

| Mode | Question | Pitfall to avoid |
| --- | --- | --- |
| `AverageTime` | How long does each operation take? | Confusing one full scan with one entity |
| `Throughput` | How many operations per unit time? | Comparing directly against `ns/op` |
| `SampleTime` | What is the sampled timing distribution? | Mistaking it for real-request P99 |
| `SingleShotTime` | How long does one single execution take? | Ignoring startup/buffer prep when relevant |

Modes have distinct overheads and purposes; interpret results according to configuration.

### 18.3. Forks do not automatically create paired experimental designs

Two `@Benchmark` methods may run in different processes or warm-ups depending on runner settings. Never assume they automatically form 40 **AB/BA** pairs like the teaching harness.

To conclude paired speedup, structure fork/host/condition controls properly and analyze at the right sample unit. Archive raw results and runner configs.

## 19. Micro, meso, and end-to-end: three layers to distinguish

| Layer | Scope | Tells you | Leaves unanswered |
| --- | --- | --- | --- |
| Micro | AoS/SoA scan loop | Cache/JIT/local kernel | Whole service |
| Meso | Decode → transform → aggregate one batch | Conversion, intermediate buffers | Network/DB/off-process contention |
| End-to-end | Ingest → queue → process → persist → query | Throughput/SLA/P99/overload | Single instruction-level cause |

A solution can **win micro yet lose end-to-end** if it adds copies, encoding, queueing, or raises peak memory.

### 19.1. Amdahl as an intuition check

If the kernel is 10% of end-to-end latency and runs 2× faster:

\[
S_{\mathrm{overall}}=\frac{1}{(1-f)+f/s}
=\frac{1}{0.90+0.05}\approx1.053
\]

Ideal overall gain is ~5.3% if stages are sequential and everything else holds constant. If conversion/GC is added or stages overlap, actual gain can differ.

### 19.2. Do not map microbenchmarks directly onto SLAs

A stable `ns/op` in JMH does not guarantee stable request P99 when queues fill or the DB slows down.

SLAs must be measured at real business boundaries under representative load, error/timeout rates, and explicit request-outcome definitions.

## 20. Forks, blocks, and levels of replication

A multi-level plan:

```text
Machine / run day
  └── New JVM fork
       └── Warmup
            └── Paired AB/BA blocks
                 ├── Window A
                 └── Window B
                      └── many operations
```

An **Operation** is not a process-level independent statistical sample. Blocks within one fork still share JIT, GC, CPU power, caches, and autocorrelation.

When studying **run-to-run variability**, one option is computing a single log-speedup per fork and comparing across forks. When studying cross-machine differences, test multiple machines or use hierarchical models.

### 20.1. Forks do not eliminate all noise

Multiple JVM forks on the same host still share noisy neighbors, thermal throttling, or cgroup CPU quotas. They are **more independent in JVM state**, not necessarily independent in host environment.

### 20.2. Never use operation counts as n in CIs

One fork runs 40 blocks, each block times 40 scans, each scan touches 80,000 entities:

```text
40 * 40 * 80,000 = 128,000,000 entity visits
```

That does not justify saying “we have 128 million independent samples”. Entity visits measure **work volume**, not independent replications of the A/B effect.

### 20.3. When you only have one fork

You can report means/medians/SD, time series, and paired effects as **exploratory**. Avoid strong claims of generalization or narrow CIs as multi-process proof.

## 21. Choosing sample sizes and stopping rules

A pilot run can:

1. Verify semantics and operation sizing.
2. Estimate window duration so clock overhead is small.
3. Check whether warm-up stabilized.
4. Observe cross-block/cross-fork variance.
5. Choose fork count and desired precision.
6. Set minimum effect size worth acting on.
7. Lock evaluation criteria before the confirmation run.

### 21.1. Precision and statistical power

- **Precision:** Is the CI narrow enough to distinguish 1.08x from 1.12x?
- **Power:** How likely is the design to detect an assumed effect size?

Adding samples never fixes bias from wrong workloads, fixed ordering, or incomplete JIT warm-up.

### 21.2. Do not run until p-value looks “pretty”

A flawed pattern:

```text
Check p-value after every block.
If p < 0.05 then stop, otherwise keep running.
```

Without a proper sequential design and stopping rule, peeking alters actual error rates compared to fixed-sample tests.

If monitoring continuously, use a pre-chosen sequential method or label findings exploratory.

## 22. Outliers, drift, and valid reasons to exclude samples

An unusually slow sample may be:

- A GC pause.
- CPU preemption or throttling.
- A page fault.
- A genuinely expensive input.
- Network retransmission.
- A kernel bug or retry loop.

**Never delete a sample just because it makes B slow.**

### 22.1. Handling policy

- Store raw samples and run order.
- Cross-check GC/JIT/CPU events.
- Pre-define criteria for **instrumentally/experimentally invalid** data, never based on whether numbers look good or bad.
- Log excluded counts and reasons.
- Run sensitivity analyses with and without explained anomalies.
- For production latencies, keep genuinely slow requests in the distribution and count errors/timeouts.

### 22.2. Trimming can change the question

Dropping the top 1% of request latencies means you are no longer measuring P99 or mean latency of the full workload. Trimming/winsorizing fits only when the **estimand** is explicitly defined differently and disclosed.

### 22.3. Order effects and cache carryover

If B always follows A, B may inherit warm caches—or A may pollute caches B needs. Alternating AB/BA mitigates order bias without erasing all carryover.

Inspect ratios grouped by block/order; if B only wins when running second, run follow-up experiments.

## 23. Charts and logs reveal what summary numbers hide

A report can use:

1. **Time series** of `ns/op` by block, marking AB/BA order.
2. **Distribution plots** for A/B: median, IQR, tails, sample counts.
3. **Paired effect plots:** log-speedup per block/fork.
4. **CIs / effect sizes** with estimation methods stated.
5. **End-to-end P95/P99** alongside error/timeout rates.

Never take each server's P99 and **average those P99s** as the service-wide P99. Use raw observations or mergeable histograms with accurate weights and resolution.

### 23.1. Can you truncate the Y-axis?

Truncating axes helps expose small differences, provided scale is made explicit. An axis running from 99 to 101 ns makes a 1% gap look massive.

Show **absolute metrics, relative effects, and uncertainty** together to avoid misleading visuals.

## 24. Profiling to explain root causes

If SoA runs faster in the kernel, inspect:

- Cache/TLB misses and memory bandwidth.
- Instruction counts, branch mispredictions, vectorization.
- GC and allocation pressure.
- JIT compilation, inlining, deoptimization.
- CPU frequency, cgroup throttling, context switches.
- JFR or CPU profilers per environment.
- Native memory if direct buffers are used.

**Never conclude “caused by cache locality” solely because SoA won.** Gather supporting measurements and understand profiler/hardware counter accuracy.

### 24.1. Instrumentation overhead

Detailed allocation tracing or logging every method event alters latency. Typically separate:

```text
Low-overhead benchmark -> measure effect
Separate profiling run -> suggest mechanism
Cross-check            -> verify on same workload
```

### 24.2. Normalize counters by work volume

`cacheMisses=1000000` is unclear if one run processed 1 million records and another processed 100 million.

Compute `misses/record`, `CPU cycles/record`, `allocated bytes/op`, or other properly scoped metrics. Many hardware metrics are sampled estimates; never assume every count is exact.

## 25. Generalizing across sizes and hardware

A layout can win when the dataset exceeds LLC yet lose when everything fits in cache. Sweep a range of sizes:

```text
N = 1024
N = 16384
N = 80000
N = 1000000
```

Alongside measurements, document:

- JDK vendor/build and JVM flags.
- CPU model/caches, core count, SMT.
- OS/kernel/containers.
- Heap/GC.
- Memory bandwidth and NUMA.
- Input distribution and hot-key skew.
- Worker count or request concurrency.

**Never declare AoS/SoA/ECS/SIMD universally best** from one host and one dataset. A conditional conclusion (“SoA improved two-column scan kernels at large N in environment X”) is far more scientific and useful.

## 26. Variability with multiple workers

A single-threaded kernel may show stable numbers, whereas the real service runs multiple workers sharing caches and memory bandwidth.

Example:

```text
1 worker  -> 10,000 records/s, P99=20 ms
2 workers -> 18,000 records/s, P99=28 ms
4 workers -> 25,000 records/s, P99=85 ms
8 workers -> 24,000 records/s, P99=300 ms
```

These numbers are **hypothetical illustrations**. They show throughput peaking and falling while P99 spikes due to contention and queueing.

### 26.1. Concurrency is not load

- **Concurrency:** operations currently executing or waiting together.
- **Offered load:** rate at which requests arrive at the system.
- **Completed throughput:** rate at which requests finish.
- **Queue depth:** waiting unserved requests.
- **In-flight bytes:** memory retained by unfinished requests/batches.

Two benchmarks both using 8 threads yet differing in offered load, request mix, and queue policy **are not equivalent experiments**.

### 26.2. Oversubscription

If a host provides 4 logical CPUs yet spawns 64 CPU-bound workers, context switching and cache eviction climb. Some I/O-bound workloads need many concurrent waiting tasks, though concurrency limits still need measurement.

Never assume “more threads are always faster” or “more threads are always slower”. Evaluate via throughput–latency curves and resource saturation.

### 26.3. False sharing

Two workers writing **logically independent fields** on the same cache line trigger cache-coherence traffic.

This hurts performance even without a logical data race, when locations are distinct and synchronization is correct. To prove false sharing, use profiling or controlled layout experiments rather than merely seeing high CPU usage.

### 26.4. Concurrency experiments require correctness checks

Alongside speedup:

```text
expected total records processed
no lost updates
no duplicate commits
per-entity ordering
snapshot invariants
bounded queues and memory
```

If 8 workers are “faster” because they skip validation, drop events, or mis-handle retries, that is **not a valid performance improvement**.

## 27. Batch size: throughput and latency can move in opposite directions

A system sending batches of \(B\) records with per-call fixed cost \(F\) and per-record cost \(c\):

\[
T_{\mathrm{batch}}(B)\approx F+B\,c
\]

Dividing per record:

\[
T_{\mathrm{avg}}(B)\approx\frac{F}{B}+c
\]

This model shows larger batches amortize fixed per-call cost. Yet it **omits**:

- Waiting to accumulate records.
- Working sets spilling out of cache.
- Peak memory and in-flight batch counts.
- Copying and serialization.
- Lock hold durations.
- Whole-batch retries.
- Head-of-line blocking.
- CPU/GPU/device command constraints.

### 27.1. Metric suite to measure across batch sizes

| Batch size | Throughput records/s | P95/P99 item latency | Peak bytes | Errors/retries |
| ---: | --- | --- | --- | --- |
| 16 | Measure | Measure | Measure | Measure |
| 64 | Measure | Measure | Measure | Measure |
| 256 | Measure | Measure | Measure | Measure |
| 1024 | Measure | Measure | Measure | Measure |

This table is an **experiment template**, with no fixed numbers. Each size needs identical logical workloads and explicit flush/in-flight policies.

### 27.2. Flushing by item count, bytes, and time

A typical policy uses:

```text
maxItems = B
maxBytes = M
maxWait = D
```

A batch flushes upon hitting **any one limit**, so it does not always hold \(B\) items. When item sizes vary, measuring only “batch count” without actual bytes/batch misleads.

### 27.3. Separating transport batches from CPU tiles

A transport batch may hold 1,000 records while a cache-friendly compute tile holds 128 records. These two parameters optimize **two different layers**.

Forcing one `batchSize` across transport, vectorization, and DB writes creates hard-to-explain variance. Vary one dimension at a time or use factorial designs when intentionally probing interactions.

## 28. SIMD: verify both outputs and layout conversion cost

SIMD executes the same operation across multiple elements when supported by hardware, JIT, or APIs. SoA often favors scanning primitive columns, yet:

- Vectorization **does not happen automatically** for every loop.
- Bounds checks, branches, and aliasing can block vectorization.
- Converting AoS to SoA costs time.
- Kernels can become memory-bandwidth-bound.
- Floating-point reductions can reorder additions.
- `NaN`, `Infinity`, `-0.0`, and overflow obey specific contracts.

### 28.1. Comparing semantics accurately

If baseline computes:

```java
for (int i = 0; i < n; i++) {
    total += values[i];
}
```

while a candidate uses a different reduction tree, two `double` results can differ bitwise even without data races.

Depending on the domain, choose:

- **Bitwise reproducibility:** identical bit representation.
- **Numeric tolerance:** justified absolute/relative error bounds.
- **Exact arithmetic:** integer/decimal/wider accumulators when mandatory.

Never widen tolerances just to accept a faster benchmark.

### 28.2. Testing results on hard inputs

Test at least:

```text
all zeros
near overflow/underflow
mixed positive/negative
high dynamic range
NaN/Infinity if protocol permits
lengths not divisible by vector width
empty/tiny arrays
very large arrays
```

Array tails frequently expose remainder-loop bugs.

### 28.3. Conversion break-even

Suppose:

```text
AoS -> SoA conversion: 18 ms
AoS scan:             5 ms/pass
SoA scan:             2 ms/pass
```

Conversion pays off only when:

\[
18+2K<5K
\Rightarrow K>6
\]

or at least **7 scans** under this model. If production scans once, a faster SoA kernel alone does not justify switching layout.

Never dismiss conversion time as “noise” and omit it from end-to-end if real production pays that cost.

## 29. ECS, memory locality, and ID correctness

In Entity–Component–System (ECS), data can live in chunks or SoA:

```text
entityIds[]  positionX[]  positionY[]
velocityX[]  velocityY[]
```

When benchmarking ECS layouts:

1. Use **the exact same list of entity IDs**.
2. State which components are accessed.
3. Preserve `entityId -> slot/chunk` mappings accurately.
4. Never evaluate one layout on 90% of entities and another on 100%.
5. When using swap-remove or sorting, apply identical permutations across all columns.
6. Test snapshots and ownership before scaling workers.
7. Separate archetype migration time from hot-kernel time when measuring kernels.
8. Include migration in end-to-end tests when part of real workloads.

### 29.1. Output determinism

Two layouts may store entities in different orders. If the API promises only a **keyed result set by ID**, canonicalize by ID before comparing.

If the API promises a specific order, check exact order. Never switch to order-ignoring equality just to make tests pass.

### 29.2. Measuring locality vs. measuring algorithms

If AoS uses O(N²) search while SoA uses an O(N) index, benchmarks cannot separate **layout** gains from **algorithmic** gains.

To isolate layout impact, keep algorithms and semantics identical and change only representation, or explicitly label the test as evaluating a **new combined design** rather than crediting locality alone.

## 30. Off-heap, serialization, and memory copies

A pipeline might look like:

```text
Java records
  -> serialize
  -> heap byte[]
  -> copy direct ByteBuffer
  -> I/O
  -> decode
```

Moving data off-heap helps certain native I/O paths, yet does not automatically remove encoding, copies across disjoint regions, TLS/compression, or decoding.

When benchmarking, track:

- **Allocation:** heap vs. direct/native.
- **Preparation:** framing, encoding, conversion.
- **Transport:** I/O calls, bytes transmitted, partial writes.
- **Consumption:** decoding, materialization, validation.
- **Lifetime:** buffer retention and native RSS.
- **Retries:** bytes resent upon failure.

Measuring only `ByteBuffer.getDouble()` and claiming “zero-copy pipeline” overreaches far beyond the data.

### 30.1. Memory pressure can flip A/B rankings

A layout can scan fast due to minimal pointer chasing yet retain extra snapshots or queue buffers. Under load, it triggers GC/native pressure and raises P99.

**Measure memory footprint and concurrency at the same load level as performance claims.**

## 31. Reproducible performance evaluation workflow

A practical nine-step process.

### Step 1 — Lock down the contract

- Inputs, outputs, correctness, and numeric tolerances.
- Workload distribution.
- Primary metric and better/worse polarity.
- SLAs and memory limits.
- Minimum effect size worth implementing.

### Step 2 — Choose the baseline

Pin revision/build and settings for **A**; avoid mutating baseline logic mid-comparison.

### Step 3 — Fix the data

- Seed and generator version.
- Dataset size, hot-key skew, field distributions.
- Data generation method or hashed/canonical snapshots.
- Avoid all-zero inputs unless production is all zeros.

### Step 4 — Choose measurement boundaries

- Micro, meso, or end-to-end?
- Include or exclude allocation, conversion, I/O, GC, warm-up?
- Are operations and denominators equal?

### Step 5 — Control the environment

- JVM/JDK/GC/heap flags.
- OS/CPU/resources.
- Background load and cgroup quotas.
- CPU affinity if required by the experiment and supported.
- Measurement clocks and profiler overhead.

### Step 6 — Schedule measurements

- Warm-up.
- A/B order counterbalancing.
- N measurement blocks.
- JVM fork count.
- Pre-committed stopping rules.
- Retry, timeout, and failed-run policies.

### Step 7 — Collect raw samples

Save raw data by `fork/block/order`, correctness outcomes, and environment manifests; never archive only cherry-picked charts.

### Step 8 — Analyze

- Mean, median, SD/IQR, time-series drift.
- Paired log-ratios when pairing is valid.
- CIs/uncertainty at **appropriate independent units**.
- Effect size vs. practical threshold.
- Tail latencies and errors where relevant.

### Step 9 — Verify on realistic workloads

If a candidate looks worth shipping:

- Run meso/end-to-end regressions.
- Measure P95/P99, throughput, GC/RSS, and errors.
- Sweep concurrency and input sizes.
- Preserve both favorable and unfavorable findings.
- Document generalization limits and rollback triggers.

**An improvement is accepted when gains are meaningful and never break system correctness, latency, or memory contracts.**

## 32. Illustrative decision scenario

A team tests an SoA candidate:

```text
Kernel:
  estimated speedup = 1.12x
  illustrative 95% CI = [1.04x, 1.20x]

Whole service:
  P50 nearly unchanged
  P99 rises at high concurrency
  Peak memory increases due to conversion buffers

Pre-committed thresholds:
  kernel minimum 1.10x
  service P99 must not regress
```

These are **hypothetical numbers for practice reading**, not outputs from section 17's program.

### 32.1. Sound conclusions

- Kernel evidence suggests SoA is faster **on average** under the model, yet the 1.04x lower bound **does not firmly satisfy the 1.10x threshold**.
- That CI also needs verification of **sample unit and independence**; 40 blocks inside one JVM cannot prove gains across deployments.
- Worse service P99 is a **regression to investigate**, never to be brushed aside because the microbenchmark won.
- Higher peak memory may come from retaining both AoS and SoA in the pipeline; you may need to rework conversion/ownership or drop the layout switch.

### 32.2. Next experimental steps

1. Profile the service to locate the real bottleneck.
2. Measure layout conversion time and in-flight buffer counts.
3. Repeat across multiple forks/hosts per the agreed hypothesis.
4. Check P99 against offered load, not only completed throughput.
5. Consider storing SoA at the source instead of converting per request.
6. Test compute tiles/batches separately without changing every parameter at once.
7. Roll out only when correctness and latency/memory limits hold.

**Never use a faster low-level number to veto bad product-level data.**

## 33. Benchmark report template

A short, auditable report:

```text
Experiment:
  Clear name and objective

Hypothesis:
  Candidate B reduces primary metric >= X%
  while preserving correctness/SLAs.

Workload:
  N, dataset version/seed, input distribution,
  concurrency, request mix.

Environment:
  CPU/OS, JDK build, flags, GC, memory,
  resource quotas, background load.

Method:
  micro/meso/end-to-end scope,
  op definition, warmup, forks, blocks,
  order randomization, timeout policy.

Correctness:
  independent oracle / invariants,
  numeric tolerance / byte equality.

Raw results:
  location in research storage,
  fork/block/order/timestamps,
  sample values and diagnostics.

Analysis:
  effect size, mean/median/SD/IQR,
  paired comparisons/CI assumptions,
  tail latency/errors/memory.

Limitations:
  what was unmeasured, sample independence,
  platform/workload coverage.

Decision:
  ACCEPT / REJECT / INCONCLUSIVE,
  rationale, verification steps,
  rollback/monitoring plan.
```

### 33.1. Evidence is a multi-layered composite

A credible conclusion typically combines:

- **Correctness:** zero lost data, invariants intact.
- **Measurement validity:** accurate clocks, windows, sample units.
- **Statistical evidence:** uncertainty and effect sizes presented.
- **Causal explanation:** profiles supporting the improvement mechanism.
- **External validity:** representative workloads and runtimes.
- **Operational viability:** memory, tail latency, and reliability within limits.

Strength in one layer never makes the others automatically pass.

## 34. Common mistakes

**1 — Picking the fastest run.** That is selection bias, not typical performance.

**2 — One measurement and claiming “30% faster”.** Variability is unknown.

**3 — Treating one million iterations as one million independent samples.** Pseudoreplication shrinks SE artificially.

**4 — Running all A then all B, ignoring thermal/JIT drift.** Lacks counterbalancing.

**5 — Averaging raw ratios without stating methods.** Ratios are asymmetric; log-ratios behave differently.

**6 — Using `A/B` for throughput just like latency without inverting.** Wrong speedup direction.

**7 — Seeing CI cross 1 and claiming “no difference”.** Insufficient evidence does not prove equivalence.

**8 — Deciding by p-value instead of effect size/SLAs.** Statistical significance does not equal engineering value.

**9 — Running until the CI looks pretty.** Invalid stopping alters error coverage.

**10 — Publishing only cases where candidate won.** Multiple-comparisons / selection bias.

**11 — Dropping outliers without justification.** May delete real GC pauses or genuine tail latency.

**12 — Reporting only medians when P99 degrades.** Hides service tail behavior.

**13 — Averaging P99s across multiple servers.** Does not give overall traffic P99.

**14 — Recording only completed requests, ignoring timeouts.** Coordinated omission and survivorship bias.

**15 — Mixing closed-loop and open-loop loads.** Latencies and throughputs cannot compare directly.

**16 — Skipping JVM warm-up for steady-state tests.** Mixes JIT startup overhead.

**17 — Warming up past startup when testing short CLIs.** Measures the wrong goal.

**18 — Benchmarking unused outputs.** JIT can eliminate code.

**19 — Setting all inputs to zero.** Unrepresentative workload.

**20 — Omitting seed/generator versions.** Inputs become irreproducible.

**21 — Saving only means, dropping raw windows.** Cannot audit drift or outliers.

**22 — Treating samples in one JVM as cross-environment proof.** Wrong inference unit.

**23 — Assuming profiler counters have zero overhead.** Instrumentation alters workloads.

**24 — Assuming SoA is always faster.** Depends on accessed fields, working set, and JIT.

**25 — Measuring only kernels, ignoring AoS→SoA cost.** Can lose end-to-end.

**26 — Changing algorithm and layout together, crediting layout.** Confounding.

**27 — Benchmarking 1 worker and extrapolating to 32 workers.** Bandwidth and contention differ.

**28 — Growing batches indefinitely to cut fixed calls.** Accumulation wait, P99, and memory grow.

**29 — Using `gc.alloc.rate.norm` to deny native allocations.** Metric scope excludes native memory.

**30 — Comparing output hashes alone without correctness checks.** Collisions, canonicalization, or semantic bugs slip through.

**31 — Widening tolerance heavily to pass SIMD errors.** Fast but wrong optimization.

**32 — Omitting JDK/GC/CPU/flags in reproducibility reports.** Missing critical metadata.

**33 — Treating a JMH score as a production SLA.** Micro differs from end-to-end.

**34 — Testing only L1/L2-sized data.** Misses cache/DRAM cliffs.

**35 — Calling it “stable” because means match while tails and errors rise.** Incomplete definition of stability.

**36 — Declaring a benchmark sufficient with no pre-set acceptance criterion.** Hard to judge sufficiency of evidence.

## 35. Practice exercises

### 35.1. Exercise 1 — Defining metrics

An API updates 100 progress records per call. Two reports state:

```text
A: 4 ms/request
B: 10 µs/record
```

Convert both to the same scope/unit **assuming every request processes exactly 100 records**. Why must you still check request overhead, concurrency, and `records/request` distributions before concluding?

### 35.2. Exercise 2 — Mean and median

Latency samples (µs):

```text
100, 102, 101, 99, 198
```

1. Compute mean and median.
2. Explain why they differ.
3. Compute sample SD.
4. If 198 µs was a real request, may it be dropped from end-to-end SLA analysis?
5. If 198 µs came from a stalled profiler, what evidence is needed before excluding it?

**Hint:** mean is `120 µs`, median is `101 µs`.

### 35.3. Exercise 3 — Pseudoreplication

A measurement window executes 100,000 operations in 15 ms total.

1. What is the true sample unit?
2. Can you compute 150 ns/op?
3. Can you conclude you obtained 100,000 independent observations?
4. Propose how to structure windows/forks to measure variability.
5. When does clock overhead become significant?

### 35.4. Exercise 4 — Reading paired samples

Data (µs):

| Pair | AoS | SoA |
| ---: | ---: | ---: |
| 1 | 110 | 100 |
| 2 | 122 | 113 |
| 3 | 98 | 92 |
| 4 | 140 | 128 |

1. Compute ratios \(A_i/B_i\).
2. Compute per-pair log-ratios.
3. Compute geometric mean speedup.
4. Explain why both series slowing down together need not shift the ratio sharply.
5. Can you draw firm conclusions with n=4 in a single fork?

### 35.5. Exercise 5 — Confidence intervals and thresholds

Hypothetical outcome:

```text
Geometric speedup = 1.12x
95% CI = [1.04x, 1.20x]
minimum meaningful speedup = 1.10x
```

1. Is there evidence B is faster under the model?
2. Does the lower bound clear 1.10x?
3. Why must you not say “95% probability the true speedup is in this range” under frequentist interpretation?
4. If blocks correlate, how can the CI mislead?
5. What additional forks/experiments should be run?

### 35.6. Exercise 6 — Running Java 17

Using `PerformanceVariabilityDemo`:

1. Compile and run as instructed.
2. Save raw outputs, seeds, and JDK flags.
3. Vary `N` across 1024, 16384, and 80000.
4. Vary warm-up window counts and inspect drift.
5. Group paired ratios by AB vs. BA order.
6. Run independent JVM processes and compare effects across processes.
7. Explain why within-JVM CIs cannot serve as production CIs.

### 35.7. Exercise 7 — JMH and scope

Using `LayoutJmh`:

1. List dependencies needed to compile the benchmark.
2. What does each operation measure?
3. Which costs does `@Setup(Level.Trial)` exclude from timing?
4. If production always converts AoS to SoA per request, what else must be measured?
5. Why is `@Fork(3)` insufficient to prove results across all CPUs?

### 35.8. Exercise 8 — Tail latency and coordinated omission

A load generator issues the next request only after receiving the previous response. The server stalls for 2 seconds.

1. Does the generator send fewer requests during the stall?
2. What can the measured latency distribution omit?
3. How does an open-loop test differ?
4. If the system returns timeouts instead of successes, what else must be reported?
5. Why does P99 require documented sample counts and arrival models?

### 35.9. Exercise 9 — Batch size

Test batch sizes 16, 64, 256, and 1024.

1. Choose throughput, P99 per item, and peak memory metrics.
2. Describe batch-fill wait impact.
3. When item sizes vary, why is `maxBytes` needed?
4. With multiple batches in flight, how can peak memory grow?
5. Why does a compute tile not have to match transport batch size?

### 35.10. Exercise 10 — Floating-point and SIMD

A reduction uses:

```text
[1e16, -1e16, 1.0]
```

1. Compute both groupings.
2. Define bitwise vs. tolerance contracts.
3. Fix chunk boundaries/reduction trees.
4. Change worker counts without changing the reduction tree.
5. If SIMD runs fast yet breaks tolerance, is it acceptable?

### 35.11. Exercise 11 — ECS locality

An ECS stores 1 million entities. One kernel needs only Position and Velocity.

1. Compare AoS, SoA, and chunked archetypes.
2. Keep entity IDs and output semantics identical.
3. Measure hot loops and entity migration separately.
4. Test ID-to-slot mappings after swap-remove/sorting.
5. Propose cache-misses/record and memory-per-entity metrics.

### 35.12. Exercise 12 — GC and RSS

An optimization moves data from object graphs to direct buffers. Heap allocation drops while RSS rises.

1. Why are those two observations not contradictory?
2. Which intermediate copies might still exist?
3. How do you measure peak direct/native memory with appropriate tools?
4. Why cannot heap-only metrics prove RAM usage dropped?
5. Which end-to-end test checks P99 and memory budgets?

### 35.13. Exercise 13 — Creating an experiment manifest

Build a manifest containing:

- Code revision.
- Seed and dataset/generator version.
- JDK/flags/GC/CPU/OS.
- Workload scope and operation.
- Warm-up/forks/blocks/order.
- Raw samples and failure policy.
- Correctness oracle.
- Primary metric and acceptance criterion.
- Experimental limitations.

Explain which fields let **others rerun** and which assess **generalizability**.

### 35.14. Exercise 14 — Finalizing a deployment decision

A candidate shows:

```text
Kernel throughput: +25%
Service throughput: +2%
Service P99 latency: +30% (worse)
Heap allocation: -20%
Peak RSS: +40%
```

1. Is there sufficient basis to deploy immediately?
2. Which metrics hit SLAs?
3. Which causes need follow-up profiling?
4. If SoA can be kept at the source, which scope needs re-measuring?
5. Write an `ACCEPT`, `REJECT`, or `INCONCLUSIVE` decision with follow-up test conditions.

## 36. Self-check questions

1. Does the single fastest run represent typical performance?
2. Why can measurements in the same JVM correlate?
3. How does an operation unit differ from a statistical observation unit?
4. How does workload variation differ from measurement noise?
5. How does bias differ from variance?
6. How do means and medians differ when interpreting latency?
7. What two things do SD and SE reflect?
8. Why is CV unsuitable when the mean is near 0?
9. How can percentile calculations differ across libraries?
10. Why does P99 require sufficient tail observations?
11. Is a mean confidence interval a range holding 95% of samples?
12. When can a paired log-speedup CI be overly optimistic?
13. Why does AB/BA ordering reduce order bias?
14. In what factors must a valid A/B pair match?
15. When lower latency is better, what does an A/B speedup > 1 mean?
16. When higher throughput is better, how does the ratio formula flip?
17. Why use geometric mean speedup across paired ratios?
18. If a CI lies entirely above 1 yet below the practical threshold, what do you conclude?
19. If a CI crosses 1, does it prove the two variants are equal?
20. How does statistical significance differ from engineering significance?
21. How can multiple comparisons distort conclusions?
22. Why is stopping as soon as a p-value looks small flawed?
23. Which load generator type suffers from coordinated omission?
24. Why must timeout/error rates be reported alongside P99?
25. Why cannot you average P99 across servers?
26. Is warm-up appropriate when measuring short CLI cold starts?
27. Why can the JIT eliminate dead code in microbenchmarks?
28. Does a `volatile` sink guarantee a completely accurate benchmark?
29. Which costs does `@Setup(Level.Trial)` exclude from JMH timings?
30. Which forms of variability do JMH forks address?
31. Is one fork with 1 million iterations equal to 1 million independent trials?
32. Does SoA always beat AoS across every access pattern?
33. How do conversion costs shift break-even points?
34. Can SIMD change floating-point reduction order?
35. Can larger batches raise throughput and P99 simultaneously?
36. How does false sharing differ from data races?
37. Why does using direct buffers not imply zero copies?
38. Which invariants must SoA/ECS verify during sorting/swap-remove?
39. If the kernel is faster yet service P99 worsens, what should you do?
40. What can heap-GC-only metrics miss about native memory?
41. What information does an experiment manifest need for reruns?
42. When should you analyze fork-by-fork instead of pooling windows?
43. Are outliers always invalid measurement errors?
44. How does profiling overhead affect results?
45. What effect size, uncertainty, and caveats belong in a conclusion?
46. Why can a deterministic program still yield variable benchmarks?
47. What is the difference between repeatability and reproducibility?
48. Why does benchmark validity depend on correctness contracts?

## 37. Summary

**Assessing variability, reliability, and reproducibility** is the step that turns raw timings into engineering evidence. An `ns/op` or `records/s` figure means little without knowing the operation, sampling method, JVM warm-up, sample independence, environmental shifts, and whether correctness held.

Define **workloads and correctness**, gather structured **measurement windows**, use **paired A/B comparisons** where suitable, inspect mean/median/SD/IQR and log-speedups, and report confidence intervals **alongside assumptions**. Separate **within-JVM** effects from **cross-fork/host** variability; check time series, tail latency, timeout/error rates, GC, RSS, and bottlenecks before concluding. Archive raw samples, seeds, code revisions, JDK/CPU/flags, and manifests so results stay reproducible.

In **DATA_ORIENTED_PROGRAMMING**, AoS/SoA, ECS, batching, SIMD, and off-heap are all design choices with trade-offs. They become genuine optimizations only when they **solve the right workload, preserve semantics, respect memory/latency budgets, and hold up across properly designed repeated measurements**. A sound performance report states not merely **which option ran faster**, but **by how much, with what certainty, under what conditions, and how anyone else can verify it**.
