# Evaluating Performance Improvements Alongside Stability and Correctness

A change in a build script can make builds faster yet still be a bad change if it produces wrong outputs, skips required checks, or yields intermittent pass/fail results. For example, enabling parallel execution can cut build time while introducing race conditions across tasks; enabling the build cache can reduce compile time while returning stale outputs if a task under-declares inputs; skipping integration tests can speed up a pipeline while reducing defect detection.

Therefore, evaluating a performance improvement requires examining three dimensions together:

- **Performance:** the build or application finishes faster, uses less CPU/RAM/I/O, or handles more work.
- **Stability:** results and execution times do not fluctuate abnormally; the build does not develop random failures, race conditions, or machine-state dependencies.
- **Correctness:** outputs, behaviors, and mandatory checks still satisfy requirements after optimization.

Do not accept an optimization solely because one run was faster. You need a baseline, repeated measurements, equivalent comparison conditions, and evidence that both correctness and stability remain intact.

## 1. Distinguishing Build Performance and Application Performance

In a Java project, the word "performance" can refer to two different targets.

**Build performance** is the time and resources Gradle/Maven consumes to compile, test, package, and produce artifacts. Examples: `compileJava` duration, Gradle configuration time, tasks restored from cache, or total CI duration.

**Application performance** is the speed and resource consumption of the running program. Examples: API latency, throughput, JVM startup time, service CPU/RAM, or database query duration.

The two can relate, yet neither substitutes for the other. A faster build does not prove the application runs faster; optimizing runtime code does not necessarily speed up the build.

| Target | Measurement Question | Common Metrics |
|---|---|---|
| Build | How long does it take to produce artifacts and run verification? | Wall-clock time, task duration, configuration time |
| Incremental build | How much work must re-run after a small change? | Duration after edit, `UP-TO-DATE`/`FROM-CACHE` task counts |
| CI pipeline | How long until a commit gets a result? | Job duration, queue time, cache hits, retry/failure rate |
| Application | How long does one request take and how many requests can the system handle? | Latency p50/p95/p99, throughput, error rate |
| Resources | How many resources do the build or application consume? | CPU, peak memory, GC, disk/network I/O |

Before attempting optimizations, identify the right target. If the goal is shortening developer feedback loops, measure incremental builds and test feedback. If the goal is shortening release cycles, measure the entire CI pipeline and verification/release steps.

## 2. Three Conditions for a Successful Improvement

An improvement should be accepted only when all required conditions are met simultaneously.

| Condition | Required Evidence | Failing Example |
|---|---|---|
| Faster or more resource-efficient | Comparative measurement against baseline under equivalent conditions | A single run looks faster due to an accidentally warm cache |
| Stable | Multiple runs show acceptable variance with no intermittent errors | Parallel tasks intermittently pass and fail |
| Correct | Tests, outputs, artifacts, and build contracts remain valid | Dropping integration tests speeds up builds while hiding bugs |

For example, a code generation task drops from 40 seconds to 8 seconds. If the new task fails to declare its schema as an input, Gradle may reuse stale outputs when the schema changes. The timing looks better, yet correctness is broken; that optimization is unacceptable.

## 3. Establishing a Baseline Before Making Changes

A baseline is a measurement of the system before applying an optimization. Without a baseline, it is hard to know whether a change truly improved performance or merely coincided with a fast machine run.

Before measuring, record:

- Commit or revision being built.
- Gradle/Maven Wrapper version, JDK, and toolchain.
- OS, CPU, RAM, and runner/agent type.
- Dependency lock state and repositories used.
- Build flags, environment variables, and profiles.
- Whether caches are enabled or disabled; whether the daemon is warm.
- Exact command, such as `./gradlew clean build` or `./gradlew test`.
- Which test suites ran and whether any tasks were skipped.

Do not compare a cold build on machine A with a warm build on machine B and claim code changes caused a speedup. Environment and cache state are part of measurement conditions.

### 3.1. Choosing Representative Scenarios

A project typically has multiple build types:

| Scenario | What Does It Simulate? | Example Gradle Command |
|---|---|---|
| Clean build | Building from clean project outputs | `./gradlew clean build` |
| Warm build | Re-running when outputs and daemon are prepared | `./gradlew build` |
| Incremental build | Editing a subset of sources/resources and rebuilding | Edit one class then run `./gradlew classes` |
| Test feedback | Time from change to test results | `./gradlew test` |
| CI verification | Flow matching the verification pipeline | `./gradlew clean check` |
| Cache restore | Restoring outputs from the build cache | `./gradlew build --build-cache` in an appropriate workspace |

Not every scenario needs measuring on every project. Pick the flows directly affecting build users or CI costs.

### 3.2. Measuring Cold and Warm Separately

Cold builds can include daemon startup, dependency downloads, project configuration, and first-time output creation. Warm builds leverage the daemon, dependency cache, configuration cache, or build cache.

The two results answer different questions. Do not merge them into a single average.

Example recording table:

| Run | Clean Build | Incremental Build | Cache State |
|---|---:|---:|---|
| Baseline 1 | 92 s | 18 s | Cold / warm per scenario |
| Baseline 2 | 89 s | 17 s | Same conditions |
| Baseline 3 | 95 s | 19 s | Same conditions |

These numbers illustrate recording format only, not standard thresholds for every project.

## 4. Choosing the Right Performance Metrics

Total duration is the easiest metric to grasp, though not always sufficient to explain root causes.

### 4.1. Wall-Clock Time

Wall-clock time is the elapsed real time from command start to completion. This is usually the primary metric for developers and CI because it reflects actual wait time.

Measure with `time` on Linux/macOS:

```bash
time ./gradlew clean build
```

PowerShell can measure with `Measure-Command`:

```powershell
Measure-Command { .\gradlew.bat clean build }
```

When measuring, use the same shell, command, and cache conditions. Ensure measurements are not distorted by another heavy job sharing the machine.

### 4.2. Task Duration and Configuration Time

Total build time can be dominated by a single task or by the configuration phase. Looking only at wall-clock tells you the build is slow without showing where to optimize.

With Gradle, generate a profile:

```bash
./gradlew build --profile
```

Gradle writes a profile report in the project's reports directory, typically under `build/reports/profile/`. Reports show configuration time, task execution, and related build details.

Use Build Scan if organization policy allows:

```bash
./gradlew build --scan
```

Build Scans provide detailed task, dependency, cache, and environment data. Uploading scan data must follow organizational data policies; do not enable casually if builds hold sensitive internal data.

### 4.3. CPU, Memory, Disk, and Network

A change can reduce duration while sharply spiking peak memory or I/O. That can destabilize CI when multiple jobs run concurrently.

Metrics to consider:

- CPU utilization and CPU time.
- Peak heap/non-heap memory or total process RSS.
- Garbage collection count/time under JVM load.
- Disk reads/writes and created file counts.
- Network bytes and dependency/cache download durations.
- Concurrent worker/process count.

For instance, raising `max-workers` can shorten builds on multi-core hosts while pushing RAM past runner limits. Pipelines can then fail with OOMs or slow down due to resource contention.

### 4.4. Cache Effectiveness

When evaluating build cache or configuration cache, track:

- Count of `FROM-CACHE` tasks.
- Count of `UP-TO-DATE` tasks.
- Which tasks are non-cacheable and why.
- Cache misses caused by input changes vs. unstable task implementations.
- Remote cache download duration vs. task execution duration.

A high cache hit rate does not automatically mean faster builds. For very small outputs, fetching from remote cache can take longer than executing the task. Measure both restore latency and actual execution time.

## 5. Repeated Measurements and Handling Variance

A single run cannot evaluate an improvement. Build times vary due to CPU scheduling, antivirus, filesystem cache, network, background processes, daemon state, and CI load.

Run multiple times following the same procedure. Given sample measurements:

```text
Baseline:  92, 89, 95, 91, 90 seconds
Candidate: 74, 76, 73, 75, 77 seconds
```

Compare medians, min/max, and spread. The median is generally less skewed by one anomalous run than the mean. Still, inspect the entire distribution to spot outliers and variance.

| Statistic | Meaning |
|---|---|
| Minimum | Fastest run; easily skewed by unusually favorable conditions |
| Mean | Average; sensitive to outliers |
| Median (p50) | Middle value; useful for describing a typical run |
| p90/p95 | Captures slow tail runs in the distribution |
| Standard deviation | Spread around the mean |
| Failure rate | Proportion of failed runs |

In CI, p95 or the rate of jobs missing deadlines can matter more than minimum time. An improvement that lowers median yet spikes p95 can worsen developer or pipeline experience.

### 5.1. Using Equal Sample Counts for Baseline and Candidate

A practical approach:

1. Pick one baseline commit and one candidate commit.
2. Use the same runner class, JDK, Gradle/Maven version, and cache policy.
3. Run each configuration multiple times.
4. Interleave baseline/candidate runs if possible to reduce CPU thermal drift or time-varying machine load.
5. Record every run, including failures and timeouts.
6. Compare median, p95, and spread.

Do not discard slow runs just to make numbers look cleaner. If there is a valid reason to exclude a run, document it explicitly, such as runner interruption or another job starving CPU.

## 6. Designing A/B Experiments for Build Changes

When changing a mechanism such as parallel execution, configuration cache, build cache, or incremental tasks, vary one primary factor at a time if your goal is causal attribution.

Example evaluating configuration cache:

| Variant | Setting | Metrics to Measure |
|---|---|---|
| A | Configuration cache disabled | Configuration time, total time |
| B | Configuration cache enabled | Configuration time, total time, cache reuse/failures |

Ensure both A and B run the same tasks, source revision, and dependency state. Enabling configuration cache, remote build cache, parallelism, and swapping JDKs simultaneously makes it hard to tell which change caused improvements or bugs.

### 6.1. Controlling Confounding Variables

Variables that can skew results:

- Whether the Gradle daemon is warm.
- Whether the dependency cache is populated.
- Whether the remote cache already holds data.
- Whether builds run in a container or on bare host.
- Whether runners share identical CPU/RAM quotas.
- Whether antivirus or indexing services are active.
- Whether network or repository manager load differs.
- Whether tests retry or tasks are skipped.

Record the state of these variables in measurement logs. If they cannot be held identical, group metrics by scenario rather than comparing directly.

## 7. Evaluating Incremental Builds and Task Avoidance

Incremental builds are central to developer experience. After a small edit, the build tool should perform only required work.

For instance, editing a Java file unrelated to other modules lets Gradle recompile only affected parts and run relevant tests per configuration. If a custom task misdeclares inputs/outputs, it may re-run constantly or worse, skip running when inputs changed.

When evaluating incremental build improvements, measure:

- Time after modifying one class.
- Time after modifying a resource.
- Time after modifying a dependency/build script.
- Count of re-executed tasks.
- Count of `UP-TO-DATE`/`FROM-CACHE` tasks.
- Whether outputs accurately reflect the new edit.

Do not measure time alone. Verify the source change actually appears in compiled classes or updated artifacts.

### 7.1. Inspecting the Task Graph

You can use:

```bash
./gradlew build --dry-run
```

`--dry-run` shows which tasks are scheduled without executing task actions. It is useful for inspecting the graph, not for timing real builds.

To observe task outcomes and caching behavior, run the real command with logging:

```bash
./gradlew build --info
```

### 7.2. Never Optimize by Removing Required Dependencies

If a task is slow, dropping its dependency from a lifecycle can shorten builds while causing missing outputs or skipped checks. Before removing a task, verify whether it is part of the build contract and whether a lighter check can satisfy the exact requirement.

## 8. Evaluating Parallel Execution

Running in parallel can cut wall-clock time when tasks are independent and hardware has spare capacity. Yet it also exposes race conditions when tasks share unmanaged files or state.

Gradle can run tasks concurrently across projects when parallel execution is enabled:

```properties
org.gradle.parallel=true
```

Or via appropriate Gradle CLI flags. Measure before/after and monitor peak memory, CPU, I/O, and failure rates.

A parallel-safe task should:

- Have an isolated output directory or non-conflicting output files.
- Never rely on another task's ordering without a declared dependency.
- Never mutate a shared file across multiple tasks.
- Never use unsynchronized mutable global state.
- Declare accurate inputs/outputs and task relationships.
- Avoid uncontrolled side effects outside task boundaries.

If parallelism speeds up builds by 15% yet occasionally produces corrupted outputs, the change fails evaluation. Fix races or bound parallelism for specific tasks, then re-measure.

## 9. Evaluating Build Cache Without Compromising Correctness

The build cache can substantially reduce build durations, but only safely when task outputs are deterministically derived from declared inputs.

A cacheable task must:

- Declare all files, properties, and classpaths affecting outputs.
- Declare explicit outputs.
- Never read hostnames, current timestamps, or arbitrary environment variables.
- Normalize paths if the task is relocatable.
- Produce deterministic outputs for identical inputs.
- Have no side effects that cannot be restored from outputs alone.

When testing cache enablement, verify both cache misses and cache hits:

```bash
./gradlew clean build --build-cache --info
```

Then re-run or build in another workspace to verify which tasks restore from cache. Validate restored outputs with tests or checksum/content comparisons.

### 9.1. Verifying Correctness After Cache Restore

A verification sequence might be:

1. Build from input A to produce output O.
2. Record expected checksum or contents of O.
3. Rebuild with identical inputs and confirm cache restore.
4. Compare restored output against O.
5. Change one critical input to B.
6. Confirm the cache key changes or the task re-executes.
7. Verify the new output reflects B.

If a task reads an undeclared environment variable, step 5 can catch the cache returning stale output. That is a correctness bug regardless of how fast timings look.

## 10. Evaluating Configuration Cache

The configuration cache lowers configuration phase costs by storing reusable configuration state. It is not the build cache and does not replace task output caching.

You can test:

```bash
./gradlew build --configuration-cache
```

Run once to store the configuration cache, then re-run the same build to measure configuration reuse duration. Verify Gradle reports reusing the cache rather than re-configuring.

A change can appear faster while breaking configuration cache if plugins/tasks access incompatible state. Do not simply suppress warnings or disable the feature to hide issues when configuration caching is a project goal.

When evaluating:

- Measure store runs and reuse runs separately.
- Run identical task graphs and arguments.
- Check task/plugin compatibility.
- Verify outputs remain correct after reuse.
- Monitor invalidation when build scripts or configuration inputs change.

## 11. Checking Test Stability After Optimization

A build optimization can alter task ordering, worker counts, or how tests run. This can expose flaky tests or introduce new bugs.

Stability should be measured via:

- Test pass/fail rates across repeated runs.
- Retry counts.
- Whether tests time out or hang.
- Test p50/p95 durations.
- Differences between parallel and sequential execution.
- Differences between local and CI runs.

If tests pass only sequentially, locate shared state, ports, files, or databases. Do not assume raising timeouts or adding retries fixes root causes.

### 11.1. Distinguishing Flaky Tests from Real Regressions

When a test fails after an optimization:

1. Preserve logs and test reports from the failing run.
2. Re-run on the exact commit and environment to check reproducibility.
3. Check whether the change altered task ordering, threads, processes, or caches.
4. Verify test data and external resources start in a clean state.
5. Inspect build outputs for unexpected changes.

If the failure reproduces consistently, treat it as a regression. If intermittent, investigate flakiness/races; never strip failing runs from performance datasets.

## 12. Artifact Correctness After Optimization

After modifying a build pipeline, verify artifacts still satisfy contracts:

- Required classes and resources are present.
- Manifest/`Main-Class` or module metadata are accurate.
- Dependencies/runtime classpaths resolve accurately.
- Version, classifier, and extension match expectations.
- No generated sources/resources are missing.
- Mandatory tests and static analysis still execute.
- Artifacts start up or work for consumers.

For libraries, test a consumer sample project compiling and exercising public APIs against artifacts published to a test repository. For applications, run smoke tests against the packaged JAR/WAR/distribution.

This catches cases where a build speeds up by accidentally skipping a packaging, resource generation, or verification task.

## 13. Measuring Application Performance After Code Changes

When an improvement targets the Java application runtime rather than the build pipeline, measure runtime metrics instead.

### 13.1. Latency and Throughput

- **Latency:** time to handle a single request or operation.
- **Throughput:** requests/operations completed per unit of time.
- **Error rate:** proportion of failed or incorrect responses.
- **Resource usage:** CPU, memory, GC, threads, connection pools, and I/O.

Never rely solely on average latency. A change can improve average latency while degrading p99 due to blocked requests or long GC pauses.

### 13.2. Microbenchmarks and JMH

For small JVM code snippets, do not wrap an arbitrary loop in `System.nanoTime()` and draw conclusions. JIT compilation, dead-code elimination, warm-up, GC, and other JVM effects distort naive timing loops.

JMH (Java Microbenchmark Harness) is built for JVM microbenchmarking. It manages warm-up, measurement iterations, forks, and result consumption (`Blackhole`) to avoid common pitfalls.

Abbreviated benchmark example:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;

@State(Scope.Thread)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class ParserBenchmark {
    private final String input = "order-2026-001";

    @Benchmark
    public int parseLength() {
        return input.length();
    }
}
```

This illustrates benchmark structure only; real benchmarks need JMH plugin/dependency setup, warm-up, measurement iterations, forks, and representative inputs. Never predict full service latency directly from microbenchmark numbers.

### 13.3. Load Testing Under Realistic Load

For APIs/services, test under realistic load profiles:

- Low load to establish baseline latency.
- Target load to measure throughput and p95/p99.
- High load to observe saturation and error rates.
- Soak tests to catch memory leaks or degradation over time.

Keep comparison conditions equivalent: identical data, configuration, hardware quotas, and load levels. Always verify response correctness, not just response speed.

## 14. Evaluating Performance and Resource Trade-Offs

Not every change that cuts wall-clock time improves every dimension.

| Change | Potential Benefit | Risks to Measure |
|---|---|---|
| Increasing parallel workers | Shorter wait times | Higher RAM/CPU contention, race conditions |
| Enabling build cache | Less task execution | Cache misses, slow remote downloads, stale outputs if inputs missing |
| Enabling configuration cache | Lower configuration time | Plugin incompatibility, frequent invalidation |
| Raising heap | Fewer GC pauses or OOMs in some cases | Consumes runner RAM, starves other jobs |
| Increasing test parallelism | Faster test runs | Shared state, port/data conflicts, flaky tests |
| Shrinking test suite | Faster builds | Lost behavioral coverage and quality gates |
| Using unpinned dynamic dependencies | Automatic pickup of new releases | Non-reproducible builds, shifting caches over time |
| Disabling a check step | Shorter pipeline | Reduced defect detection |

When deciding, weigh total cost: time, resources, reliability, and release risk. Shaving a few seconds off builds while raising failure rates or causing rework is rarely a net gain.

## 15. Setting Performance Thresholds and Quality Gates

Do not apply one rigid threshold across every project. Base thresholds on baselines, internal SLAs, and the real cost of slowness.

Policy examples:

- Incremental compilation must not regress beyond a defined percentage above baseline.
- CI verification p95 must stay below an allowed duration.
- Test failure rate must remain 0 for mandatory tests.
- Flaky tests or retry counts must not increase.
- Peak memory must remain within runner limits.
- Artifact checksums/reproducibility or smoke tests must pass per contract.

When tracking performance regressions, include tolerance bands to avoid false alarms from minor noise. With stable metrics and repeated samples, statistical tests or confidence intervals can help. With small sample counts, report uncertainty clearly rather than claiming minor differences are significant improvements.

## 16. Reporting Experiment Results

An optimization report should let reviewers answer:

1. What was the initial problem?
2. Under which scenario and environment was it measured?
3. How do baseline and candidate differ?
4. How many runs were executed and which statistics were used?
5. How did duration, CPU, RAM, cache hits, and failure rates change?
6. Were tests, outputs, and artifacts verified for correctness?
7. What trade-offs or limitations exist?
8. How can the measurement be reproduced?

Example report table:

| Metric | Baseline | Candidate | Change |
|---|---:|---:|---:|
| Clean build median | 120 s | 98 s | -18.3% |
| Incremental build median | 24 s | 15 s | -37.5% |
| Build p95 | 132 s | 106 s | -19.7% |
| Peak memory | 2.1 GB | 2.4 GB | +14.3% |
| Test pass rate | 100% | 100% | Unchanged |
| Flaky/retry count | 0 | 0 | Unchanged |
| Artifact smoke test | Pass | Pass | Unchanged |

These numbers illustrate table formatting only. Real reports must list exact sample counts, machine/runner specs, cache state, and exact commands. If peak memory rises, assess whether the increase fits resource limits.

## 17. Common Mistakes When Evaluating Optimizations

| Observation | Common Cause | How to Address |
|---|---|---|
| One build looks much faster | Warm caches, low machine load, or cached dependencies | Run baseline/candidate multiple times under identical conditions |
| Median drops yet CI still feels slow | p95/p99 or queue time increased | Track distributions and queue times, not median alone |
| Build is faster yet artifacts are wrong | Tasks skipped or cache keys missing inputs | Inspect task graph, inputs/outputs, and artifact contents |
| Enabling parallel makes tests intermittent | Shared state or race conditions | Isolate resources, declare dependencies, test repeatedly |
| High cache hit rate yet no speedup | Remote cache download slower than task execution | Measure restore time, task duration, and output sizes |
| Local speedup fails to improve CI | Different runners, cache policies, or environments | Benchmark on representative CI and control environmental differences |
| Turning off tests makes pipeline green fast | Quality gates dropped from graph | Restore mandatory tests and optimize test execution properly |
| JVM benchmark yields bizarre numbers | Missing warm-up, dead-code elimination, or GC | Use JMH with representative workloads |
| Retries boost pass rate | Flaky tests masked rather than fixed | Track retries separately and resolve root causes |
| Checking only build exit code | Artifact contents/behavior left unverified | Add tests, checksums, consumer tests, or smoke tests |

## 18. Workflow for Evaluating a Performance Improvement

Apply the following sequence to a build or runtime change:

1. **Define the goal:** shorten clean builds, incremental builds, test feedback, CI, or application latency.
2. **Choose metrics:** wall-clock, p50/p95, CPU, memory, cache hits, throughput, or error rate.
3. **Record baseline:** commit, toolchain, machine, cache state, command, and test suite.
4. **Create a scoped candidate:** vary one primary factor for clean causal attribution.
5. **Run repeatedly:** record every run, failure, timeout, and retry.
6. **Compare statistics:** median, p95, spread, and resource consumption.
7. **Check stability:** re-run tests, check for races/flakiness, and compare local vs. CI.
8. **Verify correctness:** confirm mandatory tests, task graph, outputs, and artifacts.
9. **Assess trade-offs:** review RAM, I/O, network, cache costs, and operational complexity.
10. **Document:** commands, environment, raw data, and outcomes sufficient for reproduction.
11. **Roll out carefully to CI:** monitor for regressions after broad adoption.

## 19. Example: Evaluating Gradle Build Cache Enablement

Suppose a project has many compile and code generation tasks. The goal is cutting CI duration on commits touching only a subset of sources.

### Step 1: Record Baseline

```bash
./gradlew clean build --no-build-cache
```

Run multiple times in a standardized environment, saving total duration, task durations, and test reports. This establishes the baseline for current build behavior.

### Step 2: Enable Cache

```bash
./gradlew clean build --build-cache --info
```

Record which tasks are stored or restored. If a task is not cacheable, investigate why and whether inputs/outputs can be modeled completely.

### Step 3: Verify Incremental and Cache Restore

Run an initial build to populate entries, then re-run or check out the same revision in another workspace. Verify `FROM-CACHE` outcomes and compare outputs.

### Step 4: Verify Input Changes

Modify a critical source file, resource, or schema. Confirm affected tasks re-run and new outputs reflect the edit. This step catches missing input declarations.

### Step 5: Verify Tests and Artifacts

Run `check`, inspect reports, inspect JAR contents, and run smoke tests. Do not record build time alone.

### Step 6: Decide

Accept the improvement only when time/cost drops, cache restores accurately, tests remain stable, and artifacts remain valid. If a task is unsafe to cache, keep it uncached and optimize other tasks.

## 20. Example: Evaluating Test Parallelism

Suppose unit tests take 8 minutes. A candidate increases forks from 1 to 4.

Before/after measurements:

| Metric | 1 fork | 4 forks |
|---|---:|---:|
| Test duration median | 480 s | 190 s |
| Peak memory | 1.0 GB | 2.8 GB |
| Test failures | 0/10 | 1/10 |
| Retries needed | 0 | 1 |

These figures are illustrative only. Despite the major speedup, the candidate suffered one test failure and nearly tripled memory usage. Do not declare success until identifying the failure's root cause, verifying runner headroom, and achieving stable repeated runs.

If the failure stemmed from tests sharing a port, switch to dynamic ports or isolate fixtures. If a test database was shared, assign dedicated schemas/databases per worker. Once fixed, re-measure with the same fork count and conditions.

## 21. Distinguishing True Optimization from Weakened Guarantees

Some changes cut duration simply by dropping work:

- Removing integration tests from `check`.
- Passing `-x test` in CI.
- Marking tasks permanently `UP-TO-DATE` even when inputs change.
- Disabling checksum/dependency verification.
- Skipping post-package smoke tests.
- Caching tasks with undeclared inputs.
- Raising timeouts or removing assertions so tests pass.

These changes do not optimize performance for the same build contract; they alter the contract. If a project needs both fast checks and thorough checks, define explicit entry points, such as `fastCheck` for rapid feedback and `check` for full verification. CI and releases must still run the committed verification suite.

## 22. Principles to Remember

- Measure the right target: build performance differs from application runtime performance.
- Record baselines before making changes and hold measurement conditions equivalent.
- Run multiple iterations; track median, p95, spread, and failure rates instead of cherry-picking the fastest run.
- Monitor CPU, RAM, disk/network, and caching behavior alongside wall-clock time.
- Distinguish clean, warm, incremental, cache restore, and CI builds.
- Use Gradle profiles/Build Scans or appropriate logs to locate bottlenecks; never use `--dry-run` as an execution benchmark.
- Inspect task graphs and inputs/outputs so incremental builds and caches never miss edits.
- Re-run tests and inspect artifacts after enabling parallelism, caching, or configuration caching.
- Never accept increased retries or flaky tests as a default price for faster builds.
- Weigh trade-offs across time, resources, stability, and correctness.
- Save commands, environments, and results so others can reproduce measurements.

A performance improvement is valuable only when it cuts time or resource usage under reproducible conditions while keeping builds stable and products correct. Baselines, repeated runs, output checks, and test reports form the evidence required to decide whether a change should be adopted.
