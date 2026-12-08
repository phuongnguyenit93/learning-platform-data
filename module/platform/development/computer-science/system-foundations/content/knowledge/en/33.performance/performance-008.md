# Repeatability, Noise, Variability, and Evidence-Based Comparisons

A program running faster in a single run is not enough to conclude it is faster overall. That run might have benefited from warm caches, CPU turbo boost, data already resident in RAM, or a quiet machine with few background processes. On the next run, the scheduler, garbage collector, I/O, or another thread could inflate execution time. Picking only the best number easily leads to false conclusions.

Performance evaluation requires a repeatable process: define the question and workload, hold comparison conditions equivalent, run multiple times, record the distribution of results, quantify variability, and assess whether the improvement is practically meaningful. **A good benchmark is an explainable and reproducible measurement**, not merely a single number.

This lesson belongs to the **Performance** chapter in the Computer Science System Foundations track. You will design measurements, identify noise sources, distinguish latency from throughput, pick appropriate statistics, read confidence intervals, compare paired runs, and write reports detailed enough for others to verify.

## 1. Start with the Question to Measure

Before running a benchmark, write the question as a testable statement:

- Does build B reduce per-request processing time compared to build A?
- Does the data structure change raise throughput at a fixed load?
- Does a local NUMA configuration lower p95 latency compared to the default configuration?
- Does the new version consume less CPU for the same amount of work?

Each question must specify:

1. **Subjects under comparison:** which version, algorithm, configuration, or hardware.
2. **Workload:** input data, sizes, distribution, and execution path.
3. **Metrics:** wall-clock latency, throughput, CPU time, cycles, memory footprint, or another indicator.
4. **Conditions:** machine, operating system, compiler, background load, thread count, and CPU/memory policies.
5. **Decision criteria:** how large an improvement matters and what acceptable trade-off bounds apply.

If the question and metrics are unclear, more repetitions will not rescue the measurement. You can measure the wrong quantity with extreme precision without answering the real problem.

## 2. Define a Representative Workload

A workload is the specific work fed into the system. It can be a request, query, file, dataset, event stream, or sequence of operations.

A workload should specify at least:

- Input size and item count.
- Data distribution: uniform, skewed, hot/cold, random, or sequential.
- Read/write mix and operation types.
- Client count, thread count, and concurrency.
- Cache state: cold, warm, or normal operating state.
- Duration or total completed work.

For example, a benchmark searching a 1,000-element array does not represent a system handling 100 million records. A benchmark reading only cache-hot data does not represent a workload suffering frequent cache misses.

Synthetic workloads are helpful for isolating a property, provided they are cross-checked against real workloads. A microbenchmark might precisely measure an operation the application executes only rarely.

## 3. Choose Appropriate Metrics

No single metric captures all aspects of performance:

| Metric | What It Measures | Question Answered |
|---|---|---|
| Latency | Time to complete a single operation | How long does one request take? |
| Throughput | Operations completed per unit time | How many requests/s does the system process? |
| CPU time | CPU execution time consumed | How much processing time does the work use? |
| CPU cycles/instructions | Hardware counters | Did cycle count or instruction count change? |
| Memory footprint | Resident or peak RAM used | How much memory does it cost? |
| Energy/power | Energy or power draw | What is performance per joule? |
| Error rate | Fraction of errors or timeouts | Does the system preserve quality under load? |

A change can boost throughput while increasing latency. For example, batching groups multiple requests to cut overhead, yet the first request must wait for the batch to fill. Track both primary metrics and guardrail metrics like p99 latency, error rate, and memory usage.

## 4. Latency and Throughput Are Not Interchangeable

**Latency** measures the duration of one operation. **Throughput** measures the rate at which the system completes work. The two relate, yet neither substitutes for the other.

Example:

- System A completes one request in 10 ms with a single client.
- System B completes one request in 15 ms under the same single-client condition.
- With 100 concurrent clients, B handles 8,000 requests/s while A handles only 3,000 requests/s.

B has higher single-request latency but higher throughput under concurrent load. No single measurement lets you declare B superior in all scenarios.

~~~mermaid
flowchart TD
    Q["Performance question"] --> L["Latency: time per operation"]
    Q --> T["Throughput: work per second"]
    Q --> R["Reliability: errors and timeouts"]
    L --> P["Distribution and percentiles"]
    T --> LOAD["Load, concurrency, and saturation"]
    R --> ERR["Error rates and deadlines"]
~~~

## 5. Units and Time Scope

Units must be explicit and consistent:

- Time: ns, µs, ms, s.
- Throughput: requests/s, operations/s, MB/s, or records/s.
- CPU: CPU-seconds, cycles, instructions.
- Memory: bytes, KiB, MiB, GiB.
- Energy: joules; power: watts.

Distinguish per-request time from whole-batch time. If 1,000 operations take 2 seconds, the batch-averaged time is 2 ms/operation, which does not mean each individual operation had a 2 ms latency. To measure per-operation latency, timestamp each request/response boundary.

## 6. Repetition — Why Measure Multiple Times?

A single run yields only one observation. That run can be swayed randomly by:

- The scheduler migrating threads across cores.
- Background processes consuming CPU or I/O.
- CPU frequency shifting with load and temperature.
- Caches, TLB, or page cache starting in different states.
- Garbage collection or JIT compilation.
- Page faults, memory reclaim, or storage activity.

Repeating runs produces a sample distribution to observe stability and dispersion. However, 100 back-to-back iterations sharing the exact same thermal or cache state do not necessarily equal 100 independent experiments. Consider both repetition count and how runs are structured.

## 7. Warm-Up and Cold-Start

Some systems need startup time before reaching representative performance:

- JVM/.NET or JIT runtimes need to compile hot paths.
- Caches need to populate.
- Connection pools need to open connections.
- Databases need to load metadata or page caches.
- Allocators and thread pools need to initialize internal structures.

**Warm-up** executes initial iterations before recording samples to exclude startup effects when asking about steady-state performance. Conversely, if real users typically invoke a program once and exit, cold-start itself is the metric to measure.

Never strip startup costs mechanically. Decide whether to measure cold-start or steady-state based on your goal, and state it explicitly in the report.

## 8. Noise in Measurements

Noise is variation unrelated to the change under study, or uncontrolled by the measurement design. Noise can scatter samples, skew distributions, or create false differences.

Common noise sources:

- CPU frequency scaling, turbo boost, and thermal throttling.
- Context switches, interrupts, and background processes.
- Cache state, TLB misses, and memory placement.
- I/O queues, page cache, and filesystem activity.
- Network congestion, retransmissions, and route changes.
- GC, JIT, allocators, and runtime background threads.
- Hypervisor scheduling, noisy neighbors, and CPU steal time.
- Room temperature, power delivery, and power caps.

~~~mermaid
flowchart LR
    W["Fixed workload"] --> M["Measurement"]
    S["Scheduler / background load"] --> M
    F["CPU frequency / temperature"] --> M
    C["Cache / TLB / memory"] --> M
    I["I/O / network"] --> M
    V["Virtualization / noisy neighbor"] --> M
    M --> O["Observed result"]
~~~

Not every fluctuation is noise to strip out. If the live environment routinely experiences background load or thermal shifts, those factors may be part of the operating environment you need to model.

## 9. Controlling Variables and Keeping Conditions Equivalent

When comparing A with B, vary only the factor under investigation. Hold other factors constant or document them:

- Same machine, CPU affinity, and NUMA policy.
- Same OS, kernel, drivers, and firmware.
- Same compiler, flags, libraries, and build type unless those are the test variable.
- Same inputs, dataset, and iteration count.
- Same concurrency and warm-up duration.
- Same cache state or identical cache-preparation procedure.
- No mismatched background workloads running during one version and not the other.

If A runs on an idle machine while B runs while the machine compiles a project, the comparison has no valid basis. If complete control is impossible, record that variable and repeat sufficiently to understand its impact.

## 10. Randomization — Randomizing Execution Order

Always running A before B exposes results to time-correlated drift:

- The machine heats up, throttling B's clock speed.
- Caches warm up, giving B an advantage.
- Background load rises or falls over time.
- An external service's load shifts during the test.

Randomizing A/B execution order spreads the impact of time trends. A practical method forms paired trials and randomly picks A→B or B→A for each pair.

~~~mermaid
flowchart TD
    START["Start measurement"] --> PAIR["Create pair"]
    PAIR --> ORDER{"Pick random order"}
    ORDER -->|"A then B"| AB["Measure A, then B"]
    ORDER -->|"B then A"| BA["Measure B, then A"]
    AB --> RECORD["Save both samples in pair"]
    BA --> RECORD
    RECORD --> NEXT{"Enough pairs?"}
    NEXT -->|"No"| PAIR
    NEXT -->|"Yes"| ANALYZE["Analyze paired differences"]
~~~

Randomization does not eliminate noise, but it reduces the risk that one version consistently runs under more favorable conditions than the other.

## 11. Paired Measurement

When A and B run close together under matching conditions, pair the two observations. For pair \(i\):

\[
d_i=T_{B,i}-T_{A,i}
\]

If \(d_i<0\), B was faster than A in that pair. Analyzing paired differences cancels out shared drift across pairs, such as gradual heating/cooling or shifting background load.

You can also compare ratios:

\[
r_i=\frac{T_{B,i}}{T_{A,i}}
\]

A ratio below 1 means B took less time than A in that pair. Because performance is often compared in percentages, analyzing log-ratios \(\ln(r_i)\) is convenient since a 10% speedup and a 10% slowdown map symmetrically on a log scale.

Paired design is valid only when both samples in a pair run the same workload under sufficiently similar conditions. If A and B receive different inputs or markedly different system states, pairing cannot fix a flawed design.

## 12. Result Distributions Matter More Than a Single Number

Across multiple runs, results form a distribution. A distribution may be:

- Tightly clustered around a narrow band.
- Right-skewed with occasional very slow runs.
- Multimodal due to CPU frequency states.
- Long-tailed due to GC, page faults, or I/O.
- Clustered separately due to mixing cold-start and steady-state runs.

~~~mermaid
flowchart TD
    S["Measurement runs"] --> DIST["Result distribution"]
    DIST --> CENTER["Central tendency"]
    DIST --> SPREAD["Dispersion"]
    DIST --> TAIL["Distribution tail"]
    CENTER --> REPORT["Report mean / median"]
    SPREAD --> REPORT2["Report SD / IQR / CV"]
    TAIL --> REPORT3["Report p95 / p99"]
~~~

Two versions can share the same median while one has a far higher p99, creating very different user experiences. Inspect the distribution and tail latency whenever metrics involve requests or response times.

## 13. Mean — Arithmetic Average

Given \(n\) samples \(x_1,\ldots,x_n\), the mean is:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

The mean uses every observation and works nicely for additive quantities. However, it is sensitive to outliers. A single stalled run caused by a system update can pull the mean upward sharply.

For example, five runs take 10, 11, 10, 12, and 27 ms:

\[
\bar{x}=\frac{10+11+10+12+27}{5}=14\text{ ms}
\]

The 14 ms mean exceeds most individual observations. When distributions are right-skewed, report median and percentiles alongside the mean rather than relying on one number.

## 14. Median

The median is the middle value after sorting samples. With an even sample count, the median is typically the average of the two middle values.

For samples 10, 11, 10, 12, 27 ms, sorting gives 10, 10, 11, 12, 27; the median is 11 ms.

The median resists single outliers better than the mean. It describes the center of the distribution, but does not convey dispersion or slow tails. Thus, the median cannot replace p95/p99 when tail latency matters.

## 15. Min, Max, and Range

- **Minimum:** smallest observation.
- **Maximum:** largest observation.
- **Range:** max minus min.

Range is simple to calculate, yet depends heavily on the two extreme samples. As run counts grow, the chance of encountering an extreme value rises, so range can widen even if the system did not change.

Never use the minimum to represent typical performance. Minimums usually capture unusually favorable conditions rather than ordinary behavior. They can indicate a floor in low-noise settings, but never serve as the sole conclusion.

## 16. Variance and Standard Deviation

Variance measures squared dispersion around the mean. For a sample, sample variance is:

\[
s^2=\frac{\sum_{i=1}^{n}(x_i-\bar{x})^2}{n-1}
\]

Standard deviation (SD) is its square root:

\[
s=\sqrt{s^2}
\]

SD shares units with the raw data. Small SD means observations cluster closer to the mean; large SD means wider spread. SD does not prove normality and does not fully describe tails.

Using \(n-1\) in the denominator gives an unbiased estimator of population variance under independent, identically distributed sampling assumptions.

## 17. IQR and Robust Statistics

The interquartile range (IQR) is:

\[
IQR=Q_3-Q_1
\]

Where \(Q_1\) is the 25th percentile and \(Q_3\) is the 75th percentile. IQR spans the middle 50% of data and is far less sensitive to outliers than range.

Median and IQR are useful when data is skewed or long-tailed. A report might state:

**median = 11 ms; IQR = 10–12 ms**

Percentile interpolation rules can vary between tools, especially with small samples. For exact comparisons, stick to one tool and document the percentile method.

## 18. Coefficient of Variation

The coefficient of variation (CV) normalizes SD by the mean:

\[
CV=\frac{s}{\bar{x}}\times100\%
\]

CV expresses relative variability, useful when comparing measurements across different scales or units. For example, a 2 ms SD is huge if the mean is 5 ms, yet tiny if the mean is 500 ms.

CV is unsuitable when the mean is near zero, can turn negative, or lacks ratio meaning. For strictly positive latencies with means well above zero, CV helps compare relative stability.

## 19. Percentiles and Tail Latency

The \(p\)-th percentile is the value at or below which roughly \(p\%\) of observations fall under the chosen percentile rule:

- p50 is the median.
- p90 is the threshold within which ~90% of requests finish.
- p95 highlights the slowest 5% tail.
- p99 highlights the slowest 1% tail.

For instance, p99 = 250 ms means roughly 99% of latency samples do not exceed 250 ms under the calculation used. It does not guarantee every request completes within 250 ms.

High percentiles need many samples for stable estimation. With only 100 requests, p99 effectively hinges on a single observation near the top and is highly unstable. Measuring p99 typically requires thousands or tens of thousands of samples depending on target precision and tail rarity.

When you need uncertainty bounds for p95/p99, you can bootstrap: resample with replacement from appropriate observation units, compute the percentile per bootstrap draw, and take quantiles of the bootstrap distribution as a CI. If requests within a batch/run are correlated, resample by batch or block rather than treating individual requests as independent.

## 20. Outliers — Unusual Observations

An outlier is a sample markedly different from the rest. It may stem from:

- A background process grabbing CPU.
- An unusual page fault or I/O stall.
- A GC pause.
- CPU throttling.
- A measurement glitch or clock jump.
- A request with unusual yet valid inputs.

Do not delete outliers merely because they worsen results. Before excluding one, determine the cause and apply pre-defined exclusion rules. If the event can happen in production, it may be a crucial part of real-world performance.

Save raw samples and metadata so analyses can be audited later. If excluding samples due to a confirmed environmental fault, report how many were excluded, why, and results both with and without them.

## 21. Confidence Intervals

A sample mean need not equal the true mean across all possible runs. A confidence interval (CI) expresses the uncertainty of the estimate.

For independent samples roughly normally distributed or satisfying appropriate approximation conditions, the t-interval for the mean is:

\[
\bar{x}\pm t_{n-1,\,1-\alpha/2}\frac{s}{\sqrt{n}}
\]

Where:

- \(\bar{x}\) is the sample mean.
- \(s\) is the sample standard deviation.
- \(n\) is the number of independent samples.
- \(t_{n-1,\,1-\alpha/2}\) is the t-distribution quantile with \(n-1\) degrees of freedom.

A 95% CI does not mean 95% of requests fall inside that interval. Nor does it mean there is a 95% probability that a fixed true mean lies inside a specific computed interval under a frequentist interpretation. Rather, if you repeated the sampling and CI construction procedure many times, roughly 95% of intervals built this way would cover the true parameter under model assumptions.

For heavily skewed, time-dependent, or outlier-heavy data, a t-CI for the mean may be inappropriate. You can use bootstrapping or another statistical model, provided the resampling reflects the data's dependence structure.

Illustrative example with 8 independent measurements (ms): 98, 100, 101, 99, 102, 100, 99, 101. Mean is 100 ms; sum of squared deviations is 12, so sample SD is:

\[
s=\sqrt{\frac{12}{7}}\approx1.309\text{ ms}
\]

Standard error:

\[
SE=\frac{1.309}{\sqrt{8}}\approx0.463\text{ ms}
\]

With 7 degrees of freedom, the two-sided 95% t-quantile is approximately 2.365:

\[
CI_{95\%}=100\pm2.365\times0.463
\approx[98.9,101.1]\text{ ms}
\]

This example assumes independent runs and approximately normal errors. With heavily skewed latency, inspect the distribution and consider bootstrapping or robust statistics instead of applying the t-formula mechanically.

## 22. Standard Error vs. Standard Deviation

Standard deviation (SD) describes the spread of individual observations. Standard error (SE) describes the uncertainty of an estimate such as the mean:

\[
SE_{\bar{x}}=\frac{s}{\sqrt{n}}
\]

As independent sample count grows, SE shrinks roughly with the square root of \(n\), even though system SD stays constant. Taking more measurements estimates the mean more precisely, yet does not make the underlying system more consistent.

If samples are strongly correlated, \(s/\sqrt{n}\) can underestimate SE because the effective sample size is smaller than the recorded observation count.

## 23. Comparing A and B Using Confidence Intervals

Do not merely eyeball two separate CIs to decide whether a difference exists. The quantity to test is the **difference or ratio between B and A**.

With paired measurements, compute \(d_i=B_i-A_i\) per pair and build a CI for the mean difference. If the difference CI lies completely below 0, the data supports B taking less time than A under the measured conditions and model.

When interested in proportional improvements, analyze log-ratios:

\[
z_i=\ln\left(\frac{T_{B,i}}{T_{A,i}}\right)
\]

Compute the mean and CI on \(z_i\), then exponentiate back to interpret the geometric ratio. This suits multiplicative differences (e.g., 5% faster or 5% slower) when log-model assumptions are reasonable.

## 24. Statistical Significance vs. Practical Significance

A difference can be statistically significant yet operationally trivial. For example, B runs 0.2% faster than A with a tiny CI thanks to millions of runs; if normal operational noise is 5%, that gain may not justify deployment cost.

Conversely, a 20% gain may matter enormously yet appear inconclusive if too few runs produced a wide CI.

Before measuring, set a **minimum practically important difference**, such as cutting p95 by at least 10% without raising error rate. Then assess:

- Direction and magnitude of the effect.
- Confidence intervals.
- Consistency across workloads and runs.
- Impact on tail latency, throughput, CPU, RAM, and errors.
- Cost, complexity, and deployment risk.

Never treat a standalone p-value as a measure of improvement quality.

## 25. Sample Size and Repetition Count

No single run count fits every benchmark. Required sample size depends on:

- Measurement variability.
- Effect size you need to detect.
- Desired confidence and statistical power.
- Sample independence.
- Cost per run.
- Stability of the target percentile.

When estimating a mean with standard deviation \(s\), standard error falls roughly as \(1/\sqrt{n}\). Halving SE requires roughly four times as many independent samples. Yet adding repetitions never fixes bias caused by always running A cold and B warm.

For p99 latency, sample count must be large enough to capture plenty of observations in the slowest 1% tail. Choose sample counts based on the question and required precision, not by stopping as soon as one number looks favorable.

## 26. Avoid Many Runs That Are Not Independent

Repetitions can depend on each other:

- Caches and page cache retain state from earlier runs.
- CPU temperatures climb across iterations.
- JIT optimizes code after initial iterations.
- Database caches accumulate warm pages.
- Background jobs introduce periodic load cycles.

Treating every loop iteration inside one process as an independent sample understates uncertainty. Split runs into independent batches/processes, interleave A/B ordering, and record metadata per batch.

The sampling unit must match the question. If deploying a new binary, the independent unit may be a process run or deployment, not individual requests inside the same process.

## 27. Coordinated Omission in Latency Measurement

A closed-loop load generator sends a new request only after the prior request finishes. When the server stalls, the generator slows its sending rate right when the server is slowest. Requests that should have arrived during that stall are never issued, causing latency histograms to underestimate the tail.

This effect is **coordinated omission**. It is especially critical when measuring systems serving real-time traffic.

To prevent it:

- Pick an appropriate load model: open-loop or rate-controlled arrivals when modeling independent traffic.
- Record intended scheduled send times, not just actual send times.
- Use tools/histograms supporting coordinated-omission correction when appropriate.
- Report offered load, achieved throughput, dropped requests, and queueing.

Open-loop is not always right; it can create unbounded queues if offered load exceeds capacity. Cap load safely and track rejected or dropped requests.

## 28. Clock Accuracy and Timing

Measuring durations requires a monotonic clock, never a calendar wall clock that can jump due to time sync. In Python, `perf_counter_ns()` suits measuring short application-level intervals.

Principles:

- Measure exact boundaries of the target operation.
- Use the same clock for start and end timestamps.
- Avoid heavy formatting or logging inside the timed region.
- Choose suitable resolution; a nanosecond API does not guarantee nanosecond hardware precision.
- Record harness overhead if significant compared to the operation.

For operations lasting tens of nanoseconds, clock-read and loop overhead can rival the work itself. Time large batches, subtract calibrated overhead carefully, or use hardware performance counters.

## 29. Instrumentation Overhead and the Observer Effect

Measurement alters the system:

- Per-request logging adds I/O and lock contention.
- Tracing/metrics add allocations and CPU work.
- Debug builds alter code generation.
- Sampling profilers add overhead.
- Packet captures raise CPU and memory bandwidth usage.

This is the observer effect: observation tools perturb the observed system. Use minimal instrumentation for main benchmarks, then run separate profiling to diagnose causes. Never compare one build running a profiler against another build without one.

## 30. CPU, Cache, and System State

For CPU benchmarks:

- Record CPU model, core/logical CPU count, and microcode if relevant.
- Record governor, turbo/frequency behavior, and temperatures where relevant.
- Keep CPU affinity consistent when comparing on identical cores.
- Record NUMA policy and memory placement for NUMA-sensitive workloads.
- Run adequate warm-up for steady state.
- Monitor context switches, migrations, page faults, and cache misses to explain results.

Locking CPU frequencies is not mandatory for every measurement. If targeting real user performance, DVFS/turbo is part of the system. If isolating a microarchitectural change, tighter frequency and thermal control may be needed. What matters is stating the conditions clearly.

## 31. I/O, Filesystem, and Network Noise

I/O benchmarks can be dominated by caches:

- First reads may fetch from the physical device.
- Subsequent reads may hit page cache.
- Writes may buffer in cache and flush later.
- Filesystem journals, TRIM, background compaction, and device queues shift latency.

Network benchmarks are affected by:

- RTT, packet loss, retransmissions, and queueing.
- Routes, Wi-Fi, congestion, and peer load.
- TLS handshakes, connection reuse, and DNS.
- Socket buffers and scheduling on both endpoints.

Decide whether you are measuring cold I/O, warm-cache I/O, durable writes, or buffered writes. For networking, separate DNS/connect/TLS time from request time if your question targets application processing only.

## 32. Fair Software Version Comparisons

When comparing two versions:

1. Use the same compiler/runtime and dependencies unless those are the test variable.
2. Record commit/build IDs and build flags.
3. Use identical datasets and configurations.
4. Apply equivalent warm-up.
5. Interleave or randomize A/B ordering.
6. Measure across multiple independent batches.
7. Save raw samples and metadata.
8. Compare both primary metrics and guardrails.
9. Re-test on other representative workloads before generalizing broadly.

If B was built with a newer compiler while A used an older compiler, measured differences combine code and toolchain effects. Never credit the entire difference solely to source changes.

## 33. Benchmarking Tools on Linux

Useful tools include:

| Tool | Purpose |
|---|---|
| `hyperfine` | Repeated command execution, warm-up, and timing summaries |
| `/usr/bin/time` | Measures elapsed time, user CPU, and system CPU of a command |
| `perf stat` | Collects cycles, instructions, cache events, and other counters |
| `taskset` | Pins CPU affinity |
| `numactl` | Controls CPU/memory NUMA policy |
| `vmstat`, `iostat` | Observes system load and I/O |
| `ss`, `sar` | Observes sockets/networking and system stats |

Example running repeated commands with `hyperfine`:

~~~bash
hyperfine --warmup 5 --runs 30 './program --input data.bin'
~~~

Comparing two versions:

~~~bash
hyperfine --warmup 5 --runs 30 \
  './version-a --input data.bin' \
  './version-b --input data.bin'
~~~

`hyperfine` times process-level command execution, including process startup overhead. If measuring an in-process function or per-request latency, use an appropriate benchmark harness.

## 34. Using `perf stat` to Spot CPU Changes

`perf stat` can run a workload multiple times and collect counters:

~~~bash
perf stat -r 10 -e cycles,instructions,branches,branch-misses,cache-misses ./program
~~~

Derived ratios include:

\[
CPI=\frac{cycles}{instructions}
\]

\[
IPC=\frac{instructions}{cycles}
\]

Generic counters may map differently across CPUs and kernels; some events are unsupported or multiplexed. Read warnings and the percentage of time counters were actually enabled. `perf stat` explains CPU behavior but does not replace wall-clock latency or throughput.

## 35. Python Example: Repeated and Paired Measurement

The example below times two commands A and B in pairs, warms up first, randomizes order, and preserves raw samples. It uses `time.perf_counter_ns()` to measure each process's elapsed time:

~~~python
import csv
import random
import statistics
import subprocess
import time

COMMANDS = {
    "A": ["./version-a", "--input", "data.bin"],
    "B": ["./version-b", "--input", "data.bin"],
}

def run_once(command):
    start = time.perf_counter_ns()
    subprocess.run(command, check=True)
    end = time.perf_counter_ns()
    return (end - start) / 1_000_000  # milliseconds

# Equivalent warm-up; randomize order to avoid fixed bias.
rng = random.Random(2026)
warmup_order = ["A", "B"]
rng.shuffle(warmup_order)
for name in warmup_order:
    run_once(COMMANDS[name])

samples = {"A": [], "B": []}
paired_ratios = []
pair_rows = []

for pair_index in range(30):
    order = ["A", "B"]
    rng.shuffle(order)
    pair = {}
    for name in order:
        pair[name] = run_once(COMMANDS[name])
        samples[name].append(pair[name])
    paired_ratios.append(pair["B"] / pair["A"])
    pair_rows.append({
        "pair": pair_index + 1,
        "order": "->".join(order),
        "A_ms": pair["A"],
        "B_ms": pair["B"],
        "B_over_A": pair["B"] / pair["A"],
    })

with open("benchmark_samples.csv", "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=pair_rows[0].keys())
    writer.writeheader()
    writer.writerows(pair_rows)

for name in ("A", "B"):
    values = samples[name]
    print(
        name,
        "n=", len(values),
        "mean_ms=", statistics.mean(values),
        "median_ms=", statistics.median(values),
        "sd_ms=", statistics.stdev(values),
    )

print("median paired B/A ratio=", statistics.median(paired_ratios))
~~~

This is an educational example, not a complete statistical harness. It includes process startup and command output; if the command prints large outputs, that I/O is included in the duration. `benchmark_samples.csv` records each pair, execution order, and B/A ratio for further analysis. Back-to-back pairs may still correlate; 30 pairs do not guarantee sufficient sample size for p99 or detecting tiny improvements. Check distributions, add batches if needed, and verify with representative workloads.

## 36. How to Read a Benchmark Report

A report might present:

| Metric | Version A | Version B | Change |
|---|---:|---:|---:|
| Median latency | 20 ms | 18 ms | down 10% |
| p95 latency | 45 ms | 39 ms | down 13.3% |
| p99 latency | 90 ms | 110 ms | up 22.2% |
| Throughput | 4,000 req/s | 4,300 req/s | up 7.5% |
| Error rate | 0.01% | 0.20% | up |

In this example, B improves median latency and throughput, yet degrades p99 and error rate. If service objectives constrain p99 or error rate via SLOs, you cannot declare B an overall win based solely on median latency.

Conclusions should state:

- Primary metrics and guardrails.
- Sample size, source, and observation count.
- Central tendency and dispersion statistics.
- A/B effect sizes with uncertainty intervals if applicable.
- Benchmark conditions and generalization limits.

## 37. Reproducibility — Enabling Others to Reproduce Measurements

A reproducible measurement records:

- Source revision, binary hash, or build ID.
- Compiler, runtime, dependencies, and flags.
- CPU, RAM, storage, network, and OS/kernel.
- Workload, input hash, size, and data generation method.
- Warm-up, repetition count, execution order, and cooldown intervals.
- CPU affinity, NUMA policy, governor, and load state where relevant.
- Raw samples, timestamps, logs, and measurement tool versions.
- Sample exclusion rules and statistical methods.

Saving only a final table of means prevents others from inspecting outliers, distributions, or recomputing CIs. Store raw data in structured formats with explicit units.

## 38. Evidence-Based Benchmarking Workflow

~~~mermaid
flowchart TD
    Q["Define question and metrics"] --> W["Select representative workload"]
    W --> E["Fix environment and conditions"]
    E --> H["Warm-up or prepare cold-start"]
    H --> R["Repeat runs, randomize, save raw samples"]
    R --> D["Inspect distribution and noise sources"]
    D --> S["Compute mean/median/SD/percentiles/CI"]
    S --> C["Evaluate effect size and practical significance"]
    C --> P["Save config and report for reproducibility"]
~~~

Concrete steps:

1. Define question, workload, metrics, and minimum meaningful improvement.
2. Select a representative environment and record configs.
3. Decide between cold-start and steady-state.
4. Design warm-up, run counts, batches, and A/B ordering.
5. Collect raw samples with metadata.
6. Check errors, outliers, distributions, and sample independence.
7. Choose matching statistics: mean/CI, median/IQR, percentiles, or paired differences.
8. Evaluate effect size, uncertainty, and guardrails.
9. Repeat across other critical workloads or environments.
10. Archive scripts, data, and reports.

## 39. Common Misconceptions

1. **Picking the fastest run:** minimums reflect favorable conditions, not typical performance.
2. **Reporting only the mean:** the mean hides skewed distributions and tail latency.
3. **Assuming median tells the whole story:** median reveals neither spread nor p99.
4. **Assuming many loop iterations equal independent samples:** caches, heat, and JIT create correlation.
5. **Always discarding warm-up:** cold-start itself may be the metric of interest.
6. **Assuming always running A before B has no impact:** time drift can introduce bias.
7. **Thinking a 95% CI contains 95% of requests:** a CI bounds an estimated parameter, not request percentiles.
8. **Thinking SD drops with sample size:** SD describes variance; SE of the mean drops with the square root of sample size under proper assumptions.
9. **Treating every outlier as bad data:** outliers can capture vital production events.
10. **Thinking a tiny p-value means a major improvement:** consider effect size and practical significance.
11. **Assuming higher throughput is always better:** tail latency and error rates may worsen.
12. **Assuming command benchmarks measure only core logic:** timings can include startup, I/O, and setup.
13. **Thinking profilers never affect results:** instrumentation perturbs workloads.
14. **Assuming an idle host represents production:** live systems face contention and variance.
15. **Assuming one workload covers everything:** test multiple workloads if the application has varied paths and traffic patterns.

## 40. Self-Check Exercises

**Exercise 1.** Five runs measure 10, 11, 10, 12, and 27 ms. Compute the mean and median. Why do they differ?

**Exercise 2.** A benchmark has mean 100 ms and SD 5 ms. Compute CV.

**Exercise 3.** A measurement shows p50 = 20 ms and p99 = 200 ms. What does this reveal about the distribution tail?

**Exercise 4.** Why can running A 30 times followed by B 30 times be less fair than paired runs in random order?

**Exercise 5.** Version B boosts throughput 15%, yet p99 latency jumps 40% and error rate rises from 0.01% to 0.5%. Can we conclude B is better? List metrics to inspect under SLOs.

**Exercise 6.** A load generator sends a new request only after the old request finishes. Why can this underestimate tail latency when the server pauses?

### Suggested Answers

1. Mean = 14 ms; median = 11 ms. The 27 ms value pulls the mean upward while barely affecting the median.
2. \(CV=(5/100)\times100\%=5\%\).
3. Roughly 1% of requests are slower than the p99 threshold per the percentile rule; the distribution tail is much wider than the center.
4. A and B may run under different thermal, cache, or background load states. Pairing and randomizing spreads time-based drift.
5. You cannot conclude B is better if SLOs constrain p99 or error rate. Evaluate throughput, tail latency, error rate, and service targets together.
6. When the server pauses, the generator waits too and skips requests that would have arrived during the pause; latency samples omit delayed arrivals, causing coordinated omission.

## 41. Key Takeaways

Performance measurement must begin with a clear question, workload, metrics, and fair comparison conditions. Repetitions, proper warm-up, variable control, and randomized ordering reduce bias. Save raw samples and metadata, because a single mean or minimum cannot describe an entire distribution.

Mean and SD help when statistical assumptions hold; median and IQR resist outliers better; p95/p99 describe tail latency; confidence intervals convey estimate uncertainty. Paired measurements compare closely matched conditions. Statistical significance must be weighed alongside effect size, practical significance, tail latency, throughput, and error rates.

**A trustworthy performance conclusion explicitly states what was measured, under what conditions, how results varied, and what the improvement means for real workloads.**
