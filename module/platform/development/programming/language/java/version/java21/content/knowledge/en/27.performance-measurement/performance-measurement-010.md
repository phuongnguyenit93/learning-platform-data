# Setting Acceptance Criteria and Running Performance Regression Checks in CI

Performance checks in CI need to answer two questions: does the new version meet the product's performance goals, and does it slow down significantly compared to an accepted reference version? To answer reliably, the development team must define a representative workload, metrics to measure, measurement environment, baseline, and acceptance thresholds before turning benchmark results into pass/fail gates.

For Java 21 applications, you can combine JMH for microbenchmarks, load tests for end-to-end behavior, and JFR and GC logs for root-cause investigation. Do not use a single timing run on a shared CI runner as the sole gate: noise from CPU, scheduling, JIT, GC, and the environment can exceed the regression size you want to detect.

## 1. Distinguishing Acceptance Criteria and Regression Checks

These two goals are related yet distinct:

- **Acceptance criteria:** what performance level must be met to satisfy product requirements or SLAs/SLOs.
- **Regression check:** has the current version's performance degraded significantly compared to an accepted baseline?

For example, an API may still keep p99 under 200 ms yet be 25% slower than the previous version. It meets the current SLO, yet has a regression worth investigating. Conversely, a change might be 10% faster than baseline while p99 still exceeds the 200 ms limit; it shows relative improvement but does not yet meet product criteria.

Therefore, CI should evaluate both:

1. Check absolute limits against product requirements.
2. Compare relatively against a stable baseline.
3. Verify measurement reliability before drawing conclusions.

## 2. Choosing Metrics That Match the Workload

No single metric represents all of performance. Select metrics according to application type and user objectives.

| Metric group | Examples | When useful |
|---|---|---|
| Latency | p50, p95, p99, p999, processing time per operation | APIs, interactive user flows, tasks with deadlines |
| Throughput | requests/s, operations/s, records/s | Batch jobs, high-volume request services |
| Error rate | errors, timeouts, rejected requests | Ensures speed is not achieved by dropping requests |
| CPU | CPU time, utilization, throttling | Detects increased compute or GC cost |
| Memory | heap, RSS, allocation rate, live set | Controls memory footprint and allocation pressure |
| GC | pauses, allocation stalls, GC CPU | Identifies GC impact on latency or throughput |
| Concurrency | concurrent requests, queue depth, active threads | Checks load capacity and saturation points |
| I/O | connection pool wait, disk/network throughput | Separates application limits from external dependency limits |

For APIs, you usually need at least throughput, p95/p99 latency, and error rate. Measuring only average latency can hide a group of very slow requests. For batch processing, records/second and total completion time may matter more than per-record p99.

Always record both input load and actual completed work. A system can exhibit artificially low latency if requests are rejected or time out before entering the success sample.

## 3. Defining Representative Workloads Before Setting Thresholds

Benchmarks are meaningful only if they reflect real work. Before writing benchmarks or pipelines, describe the workload with concrete attributes:

- Data sizes and distributions: small, medium, large; typical cases and edge cases.
- Operation mix: reads/writes, cache hits/misses, parsing/serialization, queries.
- Concurrency levels: worker counts, concurrent requests, and request sending rate.
- Durations: warm-up, steady-state, burst, and soak when needed.
- Dependencies: databases, HTTP services, filesystems, message brokers.
- Correctness invariants to preserve: outputs, side effects, processed record counts, and error rates.

Do not build a workload using only small data or warm caches if production typically processes large payloads and cache misses. Nor should you benchmark with purely uniform random data if production distributions differ, such as repeated keys or heavily skewed string lengths.

Keep datasets and data generation stable between baseline and candidate. If the workload changes, create a new versioned baseline and document why it changed.

## 4. Distinguishing Microbenchmarks and Load Tests

A **microbenchmark** measures a small code snippet or operation under controlled conditions—such as a parsing algorithm, data structure, object transformation, or math function. JMH is well suited for the JVM because it supports warm-up, measurement iterations, JVM forks, and multiple measurement modes.

A **load test or end-to-end performance test** measures the application under near-operational conditions: requests pass through routing, serialization, databases, caches, and networks. It reflects system-wide latency and throughput, though isolating root causes is harder.

| Test type | Question answered | Tool/approach |
|---|---|---|
| Microbenchmark | How fast/slow is this function or algorithm? | JMH |
| Component benchmark | Does one component meet target load and latency? | Dedicated harness, mocked dependencies, or controlled environment |
| Load test | How many requests does the service handle at what p99 and error rate? | Load generator and production-like environment |
| Soak test | Do performance and memory degrade over time? | Sustained steady load over long duration, monitoring memory/GC |
| Stress test | What are the saturation point and overload behavior? | Controlled load ramp until reaching limits |

Do not use JMH results to claim production API p99. Conversely, full-system load tests are usually not sensitive enough to conclude how much faster a small change inside one method is.

## 5. Designing Microbenchmarks with JMH

JMH (Java Microbenchmark Harness) is a separately maintained JVM benchmarking tool, not a built-in JDK API. Use JMH rather than wrapping a simple loop with `System.nanoTime()`, because the JIT compiler, dead-code elimination, constant folding, warm-up, and GC can distort hand-rolled measurements.

Example comparing two ways to count tokens in a string:

```java
package com.example.bench;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class TokenizeBenchmark {
    @Param({"128", "4096"})
    public int tokenCount;

    private String input;

    @Setup(Level.Trial)
    public void setUp() {
        StringBuilder builder = new StringBuilder();

        for (int i = 0; i < tokenCount; i++) {
            if (i > 0) {
                builder.append(',');
            }
            builder.append("token").append(i);
        }

        input = builder.toString();
    }

    @Benchmark
    public int regexSplit() {
        return input.split(",").length;
    }

    @Benchmark
    public int scanCharacters() {
        int count = 1;

        for (int i = 0; i < input.length(); i++) {
            if (input.charAt(i) == ',') {
                count++;
            }
        }

        return count;
    }
}
```

Key points to understand:

- `@State(Scope.Thread)` creates dedicated state per benchmark thread.
- `@Param` runs the benchmark across multiple data sizes.
- `@Setup(Level.Trial)` prepares data outside the measured section.
- `@Warmup` gives the JVM time for JIT compilation and behavior stabilization.
- `@Measurement` defines iterations used to gather results.
- `@Fork(3)` launches multiple independent JVM processes to reduce single-JVM state effects.
- Return values from benchmarks are consumed by JMH to prevent certain forms of dead-code elimination.

This example only illustrates JMH structure. In real benchmarks, ensure both methods produce business-equivalent results and data has a representative distribution. To measure structures shared across multiple threads, choose the appropriate scope and benchmark thread count instead of defaulting to per-thread state.

## 6. Warm-Up, Measurement, and Forks

A JVM benchmark must separate warm-up time from measurement time.

- **Warm-up:** executes code so the JIT compiler can compile hot paths and the runtime reaches steady state.
- **Measurement:** collects results after warm-up.
- **Fork:** runs the benchmark in a fresh JVM process, isolating runs from previous JIT/heap state.

A JMH command can specify configuration explicitly and export JSON:

```bash
java -jar target/benchmarks.jar '.*TokenizeBenchmark.*' \
  -f 3 -wi 5 -i 8 -w 1s -r 1s -t 1 \
  -rf json -rff target/tokenize-results.json
```

Where:

- `-f 3`: three JVM forks.
- `-wi 5`: five warm-up iterations.
- `-i 8`: eight measurement iterations.
- `-w 1s`: each warm-up iteration lasts one second.
- `-r 1s`: each measurement iteration lasts one second.
- `-t 1`: one benchmark thread.
- `-rf json` and `-rff`: exports results as JSON to a file.

These numbers are illustrative settings, not optimal settings for every benchmark. Short benchmarks may need longer warm-up if code has many hot branches or complex allocations. Concurrency benchmarks should choose thread counts matching real usage.

JMH supports multiple modes:

| Mode | Meaning | Example units |
|---|---|---|
| `Throughput` | Operations per unit time | ops/s |
| `AverageTime` | Average time per operation | ns/op, us/op |
| `SampleTime` | Samples individual operation times to see distribution | ns/op, percentiles |
| `SingleShotTime` | Measures a single execution of an operation or batch | ms/op |

Choose the mode matching the question to answer. Do not use average time to infer tail latency of a multi-tier service; microbenchmark modes and workloads do not fully simulate queueing, networks, and dependencies.

## 7. Avoiding Common Pitfalls When Writing JMH Benchmarks

A benchmark can produce attractive numbers without measuring the actual work to optimize. Check for these mistakes:

- **Measuring unintended setup:** generating data or initializing objects inside the benchmark method when production does not, or omitting costs production actually pays.
- **Dead-code elimination:** computing results without using them; JMH supports consuming return values or using `Blackhole` when needed.
- **Constant folding:** benchmarking a constant lets the JIT optimize away most of the work.
- **Unrepresentative data:** testing only one size or a favorable case.
- **No warm-up/forks:** results skewed by JIT and heap state.
- **Benchmark too tiny:** harness, timer, or scheduling overhead outweighs the measured work.
- **Mixing multiple goals:** one method parsing, reading files, and calling networks makes it impossible to tell which part changed.

When using `Blackhole`, place it where results need consumption; do not add extra operations absent in production inside the measured block. When using `@Setup(Level.Invocation)`, mind invocation setup cost and how JMH separates it from the benchmark; use it only when every invocation genuinely needs fresh state.

## 8. Defining Acceptance Criteria in Clear Tables

Each criterion should specify metric, workload conditions, threshold, aggregation method, and action when breached.

Illustrative example for an API (numbers are examples only and must be replaced with real SLOs and baselines):

| Metric | Product criterion | Regression tolerance | When breached |
|---|---:|---:|---|
| p95 latency | ≤ 120 ms | Max 5% increase over baseline | Fail if SLO breached or meaningful regression |
| p99 latency | ≤ 200 ms | Max 5% increase over baseline | Fail when agreed limit exceeded |
| Throughput | ≥ 2,000 req/s | Max 3% drop vs. baseline | Investigate CPU, GC, locks, and dependencies |
| Error/timeout rate | ≤ 0.1% | Must not exceed statistical bound | Fail if SLO breached |
| Process memory | ≤ memory budget | Must not grow beyond allowed budget | Investigate heap, native memory, and retention |

No 3% or 5% threshold fits every project. If runner noise is 4%, a 2% threshold creates frequent false positives. If an application has very strict SLAs, a 5% increase may be too permissive. Measure the noise floor first, then select tolerances based on product impact and reliable detection capability.

Every criterion should have an owner and rationale: customer SLA, infrastructure budget, operating cost, or processing-time requirement. Avoid creating thresholds simply because a past benchmark once hit a nice number.

## 9. Establishing a Reliable Baseline

A baseline is the result of an accepted version in a controlled measurement environment. It must include enough metadata for future comparison:

- Application commit or version.
- JDK vendor, version, and build.
- JMH version and benchmark configuration.
- CPU model, core count, memory, OS, and container quota.
- JVM flags, heap size, and GC used.
- Dataset, workload, concurrency, and run duration.
- Raw results, score, error/uncertainty, and timestamp.

Do not automatically update the baseline from every build. If a candidate slowed down, automatically promoting it to baseline erases regression visibility. Update the baseline only after results are reviewed, causes of change are understood, and the new version is accepted.

When comparing pull requests, ideally run base commit and candidate on the same runner class, configuration, and dataset. You can run multiple times or interleave base/candidate order to reduce effects from CPU temperature, background load, and machine state drift.

## 10. Controlling CI Environment Noise

JVM performance is sensitive to the environment. Before using results as a merge gate, control:

- **Runner:** prefer dedicated machines or runners with stable characteristics; avoid multiple jobs competing for CPU/RAM.
- **CPU:** keep the same model, available cores, quota, and frequency policy if possible.
- **Container:** use identical CPU/memory limits; record throttling.
- **JDK:** keep identical vendor, version, build, and JVM flags.
- **GC/heap:** keep identical collector and heap settings when comparing a code change.
- **OS/dependencies:** keep OS, library, and dependent service versions equivalent.
- **Dataset:** use identical data, seeds, and request distributions.
- **Warm-up:** run long enough for JIT and caches to reach comparable states.
- **Background activity:** avoid backups, scans, other builds, or competing workloads on the runner.

Do not compare benchmarks from a developer's laptop against a CI runner with a different CPU and use that ratio as a regression gate. Relative comparisons are meaningful only when environments and workloads are sufficiently similar.

If shared runners must be used, treat results as warning signals or rerun on a stable runner before blocking merges. Do not retry a benchmark until it passes and discard failures; retain all run results to see variance.

## 11. Comparing Candidate Against Baseline

For lower-is-better metrics such as latency or processing time:

`Regression (%) = (candidate / baseline - 1) × 100`

For higher-is-better metrics such as throughput:

`Regression (%) = (1 - candidate / baseline) × 100`

Examples:

| Metric | Baseline | Candidate | Change |
|---|---:|---:|---:|
| p99 latency | 100 ms | 112 ms | 12% slower |
| Throughput | 10,000 req/s | 9,500 req/s | 5% decrease |
| Average operation time | 20 us | 19 us | 5% faster |

Do not compare two scores if they use different units, modes, inputs, or configurations. With JMH, keep benchmark parameters, forks, warm-up, measurement, and JVM flags identical when comparing.

JMH reports scores and error/uncertainty metrics. CI should apply consistent statistical methods to evaluate changes—such as aggregating multiple forks and comparing variance intervals alongside practical effect thresholds. If results sit near thresholds or noise is high, mark as inconclusive and rerun under controlled conditions rather than automatically declaring a regression.

## 12. Defining Pass, Warning, and Fail

CI outcomes can be divided into three tiers:

| Status | Example condition | Action |
|---|---|---|
| Pass | Meets SLO and has no regression exceeding tolerance | Allow pipeline to proceed |
| Warning | Results near threshold, high noise, or small change needing tracking | Save artifacts, notify owning team |
| Fail | Breaches SLO or meaningful regression confirmed in a stable environment | Block merge/release per policy |

An anomalous run caused by runner throttling or another job hogging CPU should be flagged as an environment error/inconclusive rather than automatically blamed on code. However, preserve logs and metadata for verification; never silently discard failed results.

Have clear rules on confirmation counts and who can approve exceptions. If overrides are allowed, record reason, scope, and expiration; avoid letting warnings turn into a permanent bypass mechanism.

## 13. Organizing Performance Checks in CI

You do not need to run every heavy benchmark on every pull request. You can tier them:

| Stage | Content | Goal |
|---|---|---|
| Every pull request | Small, stable microbenchmark suite; component smoke tests | Catch large regressions cheaply and quickly |
| Merge to main branch | Representative benchmarks with multiple forks and stable runners | Validate candidate before release |
| Nightly or periodic | Load tests, soak tests, multiple datasets/concurrencies | Detect trends, memory growth, and saturation |
| Before release | Full benchmarks in a production-like environment | Confirm SLOs and capacity |

A general pipeline:

```text
Build
  |
Unit / integration tests
  |
Correctness checks
  |
Performance smoke
  |-- insufficient samples or noisy runner --> Inconclusive
  |-- regression exceeds threshold ----------> Fail
  |-- within bounds -------------------------> Pass
  |
Artifact + report
  |
Merge / release policy
```

Performance smoke checks should focus on benchmarks with stable signals and reasonable runtime. Long load/soak tests should run on more controlled runners and environments, scheduled periodically or before releases.

## 14. Example CI Job Structure

Step names and YAML syntax depend on the CI platform. Logically, a job needs to check out the candidate, fetch the approved baseline, verify the environment, run the exact same benchmarks, save results, and invoke a comparator.

Example benchmark command:

```bash
java -jar target/benchmarks.jar '.*CriticalPathBenchmark.*' \
  -f 3 -wi 5 -i 8 -w 1s -r 1s \
  -rf json -rff artifacts/candidate.json
```

The comparison job should:

1. Download the right baseline version and metadata.
2. Verify compatible JDK, CPU class, JVM flags, and benchmark parameters.
3. Run the candidate on the same runner class.
4. Parse JSON against configured metrics and tolerances.
5. Save JSON, GC logs, JFR, and reports as CI artifacts.
6. Return an exit code following the pass/warning/fail policy.

Do not hard-code expected benchmark scores directly inside unit tests. Separating benchmarks, baselines, and the comparator allows controlled threshold updates without modifying functional test logic.

## 15. Combining JFR and GC Logs on Regressions

When a benchmark catches a regression, the next step is finding the cause. JFR and unified GC logging help explain changes:

- Rising allocation rate may come from extra temporary objects or data copying.
- Rising GC CPU/pauses may come from higher allocation pressure or a larger live set.
- Rising CPU with stable allocation may stem from algorithms, contention, or JIT differences.
- Rising p99 with low CPU may come from I/O, queueing, lock contention, or slow dependencies.
- Rising RSS with stable heap may relate to native memory, direct buffers, or thread stacks.

You can run the candidate with JFR in a separate profiling pass:

```bash
jcmd <pid> JFR.start name=PerformanceInvestigation \
  settings=profile duration=60s filename=performance.jfr
```

And enable GC logging during benchmark runs:

```bash
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
```

Profiling can add overhead; you do not need every detailed event enabled during the run used for score comparison. Separate standard regression-confirmation runs from profiling runs used to find root causes. Keep workloads similar enough so diagnostic findings remain relevant.

## 16. Updating Baselines and Handling Exceptions

Baselines should change when there is an accepted reason, such as:

- Intentional algorithmic or architectural changes.
- Upgrading JDK, changing vendor/build, or modifying JVM flags.
- Updating datasets or workloads to match new product behavior.
- Changing runner hardware or CI quotas.

When updating, run both old and new baselines in compatible environments if possible, store before/after results, and document the reason. Do not bundle baseline changes with optimization code changes if you want to measure each factor's impact.

Performance exceptions should have an owner, rationale, and review expiration date. If a regression is accepted in exchange for a feature, record impact magnitude, affected metrics, and remediation plans; avoid open-ended exceptions.

## 17. Checklist Before Enabling a Performance Gate

- [ ] Workload reflects realistic data and concurrency levels.
- [ ] Metrics and better/worse directions are clearly defined.
- [ ] SLOs or acceptance thresholds exist based on product needs.
- [ ] Baseline comes from an accepted version and includes metadata.
- [ ] Candidate and baseline run on the same runner class/JDK/configuration.
- [ ] JMH uses appropriate warm-up, measurement, and forks.
- [ ] Results include uncertainty and are compared via consistent statistical rules.
- [ ] Runner noise is measured and an inconclusive status exists.
- [ ] Raw artifacts, logs, and reports are archived.
- [ ] Pass/warning/fail and exception policies are agreed upon.
- [ ] Long load/soak tests run at appropriate stages.
- [ ] Baselines are updated only after review.

## 18. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using a single run's timing as a gate | False positives from JIT, scheduling, and CPU noise | Warm-up, forks, repetition, and stable runners |
| Measuring only average latency | Hides tail latency | Monitor p95/p99 and error rate |
| Comparing results from differently configured machines | Cannot separate hardware influence | Use identical runner classes and metadata |
| Using JMH to represent end-to-end APIs | Omits network, queues, DB, and serialization | Supplement with production-like load tests |
| Using a load test to measure a tiny method | System noise masks small changes | Use JMH for microbenchmarks |
| Auto-updating baseline on every build | Regressions gradually become the new baseline | Update only after review and approval |
| Setting thresholds below the noise floor | CI triggers frequent false alarms | Measure variance first and choose realistic tolerances |
| Retrying benchmarks until they pass | Hides bad results and corrupts history | Save all runs, classify environment errors explicitly |
| Looking only at throughput without error rate | System may drop requests to achieve speed | Measure successful throughput alongside errors/timeouts |
| Enabling heavy profiling in every run | Observation tools distort results | Separate standard measurement runs from investigative runs |

## 19. Adoption Workflow for a Java 21 Project

1. Pick critical workloads and define metrics tied to user experience or SLAs.
2. Use JMH for small operations and load tests for end-to-end service behavior.
3. Build a baseline with metadata on commit, JDK, hardware, flags, and data.
4. Run candidate and baseline on the same runner class with equivalent configuration.
5. Collect multiple samples, aggregate results, and consider both error margins and regression tolerances.
6. Apply pass/warning/fail; never turn noisy results into hard conclusions.
7. When regressions occur, use JFR, GC logs, and application metrics to find causes.
8. Update the baseline only after results are reviewed and the new version is accepted.
9. Run periodic load/soak tests to check long-term behavior and saturation points.

With Java 21, JMH is the right choice for JVM microbenchmarks; JFR and unified logging aid runtime investigation; load tests reflect end-to-end performance. A reliable performance gate combines SLOs, baselines, representative workloads, stable environments, and proper handling of uncertainty. The goal is detecting meaningful regressions without blocking development due to measurement noise.

## References

- [OpenJDK JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh)
- [JMH Samples](https://github.com/openjdk/jmh/tree/master/jmh-samples)
- [Oracle Java SE 21 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Oracle Java SE 21 — Unified Logging](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework)
- [Oracle Java SE 21 API — Management and Monitoring](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/module-summary.html)
