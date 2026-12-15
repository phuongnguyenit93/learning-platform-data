# Isolating Experiments, Measuring Benefits, and Setting Criteria for Promotion to Official Features in Java 27

Java continuously introduces improvements across the language, libraries, and JVM. Some improvements arrive as **preview** or **incubator** features so the community can experiment before designs stabilize. These features help engineering teams evaluate new directions, yet **do not carry the same compatibility commitments** as official Java SE APIs and features.

The key engineering questions are not merely "should we try the new feature?", but:

1. **Where to isolate it** so unstable features do not leak into the main release?
2. **How to measure benefits** so accidental benchmark results are not mistaken for genuine improvements?
3. **Which criteria** permit promoting an experiment into an official choice within the project?
4. **Who has authority to declare a Java feature final?** That is a JEP/JDK status decision, not something an application team can name on its own.

This lesson belongs to the **Controlled Experimental Features** chapter of the **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge** module. Following the requirement to use only **currently applicable** knowledge, the baseline code in this lesson **uses only stable Java SE 27 APIs**; preview/incubator flags appear solely in **instructions for running isolated experiments**, not as default production configuration.

> **Principle:** an experiment has value when it has a **hypothesis**, **baseline**, **isolation boundary**, **measurement criteria**, **stop rules**, and **rollback capability**. "It ran faster once on my laptop" is not enough to ship a feature to production.

## 1. Distinguishing stable, preview, incubator, and internal experiments

| Group | Who defines status? | Stability level | Approach |
| --- | --- | --- | --- |
| **Java SE final/permanent** | Officially released Java SE/JDK specification and JEPs | Platform compatibility commitments apply | Can be evaluated for mainline per compatibility/support policy |
| **Preview language/API** | Current release JDK and corresponding JEP | Fully designed/implemented for feedback, **not permanent** | Use only in experimental modules/runners with explicit opt-in |
| **Incubating API/module** | JEPs and JDK modules marked incubating | API may undergo major changes or removal | Use only in isolated measurement environments, not product defaults |
| **Internal experiment** | Project team | Depends on team contract; may use entirely stable Java APIs | Has feature flag, owner, measurements, and acceptance criteria |
| **Experimental VM/diagnostic option** | JDK/tooling docs for each flag | May require opt-in and vary across JVM builds | Enable only in test JVMs when exact effect is understood |

**Do not equate:** an "internal experiment" is a **team engineering workflow**, whereas "preview/incubator" is a **JDK feature status**. A new algorithm using stable `List` and `ExecutorService` can still be an internal experiment; conversely, a preview API does not become final simply because a team benchmarked it successfully.

### 1.1. Features still non-final in Java 27

According to **Oracle Java SE 27** documentation, examples in the Java 27 release include:

| Feature | Status in JDK 27 | Reference | Appropriate experiment direction |
| --- | --- | --- | --- |
| **Primitive Types in Patterns, instanceof, and switch** | **Fifth Preview** | **JEP 532** | Evaluate clarity and correctness of pattern matching |
| **Lazy Constants** | **Third Preview** | **JEP 531** | Compare lazy initialization cost, state structure, race/initialization |
| **Structured Concurrency** | **Seventh Preview** | **JEP 533** | Evaluate task lifecycle, failure/cancellation, semantic clarity |
| **PEM Encodings of Cryptographic Objects** | **Third Preview** | **JEP 538** | Evaluate mapping/round-trip, key/certificate compatibility |
| **Vector API** | **Twelfth Incubator** | **JEP 537**, `jdk.incubator.vector` | Benchmark SIMD across multiple CPUs/data types |

This list establishes **current status**, not a recommendation to use those APIs in products. Additional final changes may exist in Java 27; do not assume every new feature is preview. On every JDK upgrade, check the **release JEPs**, `Preview API` Javadoc, and modules marked incubating.

### 1.2. Example of an already final feature

**Virtual threads** became an official feature in **Java 21** (JEP 444). In Java 27, `Executors.newVirtualThreadPerTaskExecutor()` is a stable API. An experiment replacing platform threads with virtual threads in an internal system is a **product experiment using a final feature**, not a preview API trial.

This draws an important distinction: the Java *final* criterion is already met, yet the team must still measure scalability, memory, request latency, and database limits before making that implementation the default path.

## 2. Opt-in conditions for preview and incubator

### 2.1. Preview: must match the exact release

To compile code **using a JDK 27 preview feature**, run JDK 27's `javac` with:

```text
javac --enable-preview --release 27 -d out-experiment PreviewExample.java
```

Run preview-dependent code on JDK 27:

```text
java --enable-preview -cp out-experiment PreviewExample
```

`PreviewExample.java` is a placeholder filename for **code written on an experimental branch**; these commands do not ask learners to copy preview APIs into main source code. Per Oracle documentation, compiler `--enable-preview` pairs with `--release 27` or `--source 27`; **do not** use `--release 21 --enable-preview` to try Java 27 preview features.

Points easily missed:

- Preview is **disabled by default**; the compiler/runtime does not permit it merely because JDK 27 is installed.
- `--enable-preview` **does not selectively enable individual preview features** of the same release. To isolate a single experiment, isolate code/build/process rather than relying on the flag alone.
- Class files **depending on preview features** may carry version **71.65535** (Java 27 major 71, minor `65535`), bound to that exact release. JVMs of **other releases** are not guaranteed to load them, even with preview enabled.
- Upgrading from JDK 27 to JDK 28 does not guarantee legacy preview code compiles/runs unchanged; APIs/syntax may change or vanish.
- If a project must support multiple Java runtimes, **do not let preview-dependent artifacts leak into shared libraries**.

Check class-file version when needed:

```text
javap -verbose -classpath out-experiment PreviewExample
```

Look for `major version` and `minor version`; **do not** use a single class-file scan as certification that zero code references preview APIs. Combine dependency/API checks with compiling mainline **without** preview enabled.

### 2.2. Incubator: separate module, different flag from preview

The Java 27 Vector API lives in an **incubating module**:

```text
jdk.incubator.vector
```

*Experimental* code using this module must declare the module at compile/run time:

```text
javac --add-modules jdk.incubator.vector -d out-vector VectorExperiment.java
java --add-modules jdk.incubator.vector -cp out-vector VectorExperiment
```

Do not replace `--add-modules jdk.incubator.vector` with `--enable-preview`: they are **two separate mechanisms**. `VectorExperiment.java` is an illustrative filename for a dedicated experiment, not a pre-existing file in this lesson.

**Warning:** incubator modules carry no long-term compatibility commitment. If a module disappears or changes APIs in a newer JDK, the team must update/drop the prototype; do not let the main application depend on a module meant solely for evaluation.

### 2.3. Preview differs from `enable-native-access`

Some stable Java APIs include **restricted operations** requiring separate permission configuration, such as native access. The `--enable-native-access` option is **not** another name for `--enable-preview`. Do not turn on every flag "just to be safe": each flag has a distinct permission model, risk, and scope.

## 3. Designing experiments from falsifiable hypotheses

A good experiment defines both the **expected benefit** and **conditions under which we conclude it is not worth adopting**.

Template description:

```text
Hypothesis:
  Replacing independent task coordination with a new approach
  will reduce p99 request latency by >= 15% at 500 req/s load.

Baseline:
  Current stable implementation on Java 27.

Candidate:
  An experimental adapter, separated from production artifacts.

Constraints:
  Identical business outputs.
  Error rate does not exceed published threshold.
  No task leaks, no DB concurrency increase beyond quota.
  CPU/RSS within budget.

Experiment:
  Same JDK build, workload, data, CPU quota, GC, network conditions.
  Multiple iterations, warmup, and metrics collection.

Decision:
  Continue research / stop / wait for final JDK / develop stable fallback.
```

### 3.1. Four common hypothesis categories

| Category | Question | Metrics / verification methods |
| --- | --- | --- |
| **Correctness** | Does candidate produce identical outputs and valid side effects? | Differential tests, property-based tests, fuzzing, invariants |
| **Performance** | Is the operation faster or lower resource? | Throughput, p50/p95/p99, CPU/op, bytes/op, GC pressure |
| **Design quality** | Is code clearer / less error-prone? | Review checklist, cancellation bugs, maintenance time, coverage |
| **Operations** | Are deployment, rollback, security, and observability safe? | Canary criteria, failure injection, dependency audit, runbook |

An API that shortens source code yet increases timeout bugs or operational difficulty **is not automatically an improvement**. Conversely, a feature that reduces tail latency while increasing CPU may be worth choosing when latency SLOs outweigh throughput, **if** the CPU budget permits.

## 4. Isolating across source, dependencies, artifacts, and processes

Adding `if (experimental)` in code and calling it "isolation" is usually insufficient. Isolation depth must match risk.

### 4.1. Recommended project structure

```text
java27-workspace/
├── core-stable/
│   ├── src/main/java/...        (Java SE 27 final only)
│   └── src/test/java/...
├── experiments/
│   ├── structured-scope-jdk27/
│   │   ├── src/main/java/...    (preview, JDK27 only)
│   │   └── src/test/java/...
│   ├── vector-jdk27/
│   │   ├── src/main/java/...    (incubator)
│   │   └── src/test/java/...
│   └── BENCHMARK_SPEC.md        (parameters/metrics)
└── distribution/
    └── stable-artifact-only/
```

This is an **illustrative diagram**, not a requirement to modify files outside this assignment. Rules to enforce:

1. `core-stable` **must not import** preview `StructuredTaskScope`, preview `LazyConstant`, or `jdk.incubator.vector`.
2. Only experimental modules declare experimental flags/dependencies.
3. Default release builds **must not depend** on experimental modules, including transitively.
4. Do not publicly export preview types through `core-stable` APIs.
5. Prototype code and tests have an owner, branch, expiry date, and a clear removal path.
6. Do not bundle preview classes into a library loaded on the classpath by other systems "for convenience".

### 4.2. Separating processes/containers for non-final features

Because `--enable-preview` enables preview features across the **entire JVM**, a single classloader or feature-flag boolean cannot guarantee the main process stays unaffected regarding enablement state.

If a JDK preview feature must be tested under near-real workloads, prefer:

```text
Production process (Java 27, without --enable-preview)
        │
        ├─ receives real requests
        ├─ stable processing path
        └─ exports anonymized/bounded data
                         │
                         ▼
Isolated experiment process / container
 (Java 27 --enable-preview or --add-modules)
                         │
              replays reproducible workload
                         │
              outputs metrics/reports only
                         ▼
                  Comparison table
```

In **shadow** experiments using copied traffic, **never let the prototype write** to real databases, queues, payments, or email systems. Use stubs, sandbox endpoints, snapshot/test data, read-only credentials, and separate quotas. Also review **privacy/legal policy**: do not put personal data or secrets into recordings or copied requests outside authorized boundaries.

**A feature flag is not a security boundary.** If preview code is still loaded into a production process, having the flag off does not eliminate risks of class loading, dependency resolution, or runtime flag requirements.

### 4.3. Isolating by risk level

| Level | Example | Appropriate isolation |
| --- | --- | --- |
| Low | Changing Collection sorting with stable APIs | Branch/source set, unit tests, feature flag |
| Medium | Changing parallel execution with stable APIs | Adapter + staging load test + quota limits |
| High | Preview Structured Concurrency | Separate JDK 27, separate module/artifact, non-production process |
| High | CPU-dependent Vector incubator | Separate JDK 27/module, multi-CPU benchmark, scalar fallback |
| Very high | Crypto/secret-related prototype | Test vectors, security review, dummy keys, sandbox with no real secrets |

Per this module's **SPECIAL_NOTE**, this lesson does not propose production deployments built on preview/incubator features. Production canaries should happen only after the underlying feature is **final** or when the entire candidate uses stable APIs and passes appropriate approvals.

## 5. Defining a stable boundary: core code knows no preview types

One isolation strategy is defining an interface in **stable Java**, using simple types and a clear contract:

```java
public interface WorkCoordinator {
    Result execute(Request request)
            throws InterruptedException, WorkFailedException;
}
```

This is an **interface template**, with `Result`, `Request`, and `WorkFailedException` as domain types defined in a real project. Both the stable implementation and candidate adapter (if tested) must return identical result types and handle errors under the same contract.

Separation of responsibilities:

```text
Stable application
    │
    ├── stable interface (imports no preview APIs)
    │     ├── Stable adapter: ExecutorService/Future
    │     └── Experiment adapter: preview API [isolated build]
    │
    └── timeout, rollback, validation, observability contracts
```

**Caution:** the preview adapter must never be loaded accidentally in production. Block it at **dependency/build artifact selection** and process/runtime configuration, not merely with an `if`.

## 6. Self-contained Java 27 example: an experiment gate using only stable APIs

This example illustrates **toggling a candidate with a safe-by-default flag** and **verifying correctness equivalence**. The candidate uses a different algorithm but **uses no preview or incubator features**; thus it compiles and runs normally on JDK 27. When testing an actual non-final API, isolate that adapter in a separate module/process as in section 4.

Save as `ControlledExperimentDemo.java`:

```java
import java.util.Arrays;

public final class ControlledExperimentDemo {
    private ControlledExperimentDemo() {}

    interface Aggregator {
        long sum(long[] values);
    }

    // Baseline: direct loop, overflow-checked addition.
    static final class Baseline implements Aggregator {
        @Override
        public long sum(long[] values) {
            long total = 0L;
            for (long value : values) {
                total = Math.addExact(total, value);
            }
            return total;
        }
    }

    // Candidate: an alternative implementation using stable Stream API.
    static final class Candidate implements Aggregator {
        @Override
        public long sum(long[] values) {
            return Arrays.stream(values)
                    .reduce(0L, Math::addExact);
        }
    }

    static Aggregator choose(String setting) {
        if (setting == null || setting.equals("off")) {
            return new Baseline(); // No experiment by default.
        }
        if (setting.equals("on")) {
            return new Candidate();
        }
        throw new IllegalArgumentException(
                "EXPERIMENT_AGGREGATOR must be 'on' or 'off'");
    }

    static void verifyEquivalent() {
        Aggregator baseline = new Baseline();
        Aggregator candidate = new Candidate();

        long[][] samples = {
            {},
            {0L},
            {1L, 2L, 3L},
            {-8L, 5L, 3L},
            {1_000_000L, 2_000_000L},
            {Long.MAX_VALUE - 1L, 1L}
        };

        for (long[] sample : samples) {
            long expected = baseline.sum(sample);
            long actual = candidate.sum(sample);
            if (expected != actual) {
                throw new AssertionError(
                    "Mismatch: " + Arrays.toString(sample));
            }
        }

        // Both must reject long overflow instead of silently wrapping.
        long[] overflow = {Long.MAX_VALUE, 1L};
        try {
            baseline.sum(overflow);
            throw new AssertionError("Baseline missed overflow");
        } catch (ArithmeticException expected) {
            // Contract preserved.
        }
        try {
            candidate.sum(overflow);
            throw new AssertionError("Candidate missed overflow");
        } catch (ArithmeticException expected) {
            // Contract preserved.
        }
    }

    public static void main(String[] args) {
        verifyEquivalent();
        Aggregator selected = choose(
            System.getenv("EXPERIMENT_AGGREGATOR"));

        long[] input = {10L, 20L, 30L, 40L};
        System.out.println("Result = " + selected.sum(input));
        System.out.println("Correctness checks = PASS");
    }
}
```

Compile and run on JDK 27 **without preview flags**:

```text
javac --release 27 ControlledExperimentDemo.java
java ControlledExperimentDemo
```

Expected output when no environment variable is set:

```text
Result = 100
Correctness checks = PASS
```

You can try the candidate by setting `EXPERIMENT_AGGREGATOR=on` per your shell/CI environment syntax; running without the variable selects the baseline.

**Intentional limitations of this example:**

- Makes no claim that Streams are faster than loops. **Benchmarking is required**.
- Sample inputs are a small sanity check, not a substitute for property-based/randomized tests.
- With mixed negative/positive values, `Math.addExact` can report overflow on an intermediate sum even if the final mathematical sum fits in `long`; both implementations here add **in the same order**.
- This flag only demonstrates **dispatching a stable candidate**. It does **not** make a preview class safe to embed in the main artifact.
- In real services, do not use arbitrarily mutable environment flags as authorization controls; require a release owner, configuration audit, and fallback policy.

## 7. Differential testing: correct before fast

Two implementations should be benchmarked against each other only when their **business contracts are equivalent**. Required test suites:

### 7.1. Golden tests

Prepare verified inputs/outputs: empty inputs, boundary values, Unicode, null policies, timezones, overflow, duplicates, stable ordering, and exception errors.

```text
Given   : input X, conditions C
Baseline: output Y, state S
Candidate:
  output must be Y (or within a defined tolerance)
  state must also satisfy invariant I
```

For floating-point algorithms, do not always use `==` on `double`; define policies for absolute/relative tolerance, `NaN`, infinity, summation order, and reproducibility. For monetary calculations, check precision, `BigDecimal`/minor units, and rounding rules.

### 7.2. Property-based, randomized, and fuzz tests

Generate diverse inputs across valid domains:

- Empty / single-element / very long lists.
- Min/max values, negative/positive values, overflow cases.
- Duplicate data, reversed ordering, data skew.
- Concurrent requests, timeouts, and mid-flight task cancellations.
- Network/DB anomalies, partial failures, retries.
- Invalid inputs must be **rejected with the right type** by both paths.

If the candidate changes error semantics, record that explicitly as a **contract change**, not a pure performance improvement.

### 7.3. Failure injection

For concurrency experiments:

```text
Task A success, Task B failure
Task A blocks forever / deadlock simulation
Caller interrupted while waiting
One task timeout, another still running
External service slow, retry backlog
Partial result and cleanup
Request cancelled before submit completes
Shutdown while tasks remain active
```

Also measure remaining live tasks after cancellation, cleanup duration, connection leaks, and late side effects. Looking only at success-path p99 latency easily misses the biggest risks of concurrency changes.

## 8. Choosing the right metrics: faster where?

Before benchmarking, choose the **unit of work** and **optimization target**.

| Metric | Unit | Appropriate when |
| --- | --- | --- |
| **Throughput** | ops/s, requests/s, MiB/s | Batch, data processing, serving capacity |
| **Mean latency** | ms/op | Understanding average cost; insufficient for tail behavior |
| **p95/p99 latency** | ms/request | Services with tail-latency SLOs |
| **CPU cost** | CPU-ms/op, % CPU at same throughput | Resource/cost efficiency |
| **Allocation rate** | MiB/s, bytes/op | Churn, GC pressure |
| **GC pause distribution** | ms/event and pause frequency | Assessing collector impact |
| **RSS/heap/native memory** | MiB/GiB | Container memory budgets |
| **Error/timeout/cancel rate** | % or events/1000 req | Reliability |
| **Startup/warmup time** | ms/s | CLI, serverless, short-lived jobs |
| **Artifact size** | MB | Packaging, cold-start, distribution |

### 8.1. Calculating improvement

For throughput, higher values are generally better:

```text
throughput uplift (%)
  = (candidateOpsPerSec - baselineOpsPerSec)
    / baselineOpsPerSec × 100
```

**Hypothetical** example, not a measured run:

```text
Baseline  : 8.000 ops/s
Candidate : 9.200 ops/s
Uplift    : (9200 - 8000) / 8000 × 100 = +15%
```

For latency, **lower** values are generally better:

```text
latency reduction (%)
  = (baselineLatency - candidateLatency)
    / baselineLatency × 100
```

Illustrative example: p99 drops from `240 ms` to `192 ms`: a `20%` reduction. Do not call that "a 20% throughput increase": they are distinct metrics and not inversely proportional across all workloads.

### 8.2. Measuring multi-dimensional trade-offs

| Innovation | Expected benefit | Possible downside |
| --- | --- | --- |
| SIMD/Vector | Higher throughput on CPUs with matching instructions | Low benefit on small inputs, conversion overhead, CPU-specific |
| Structured concurrency | Clearer lifetime/cancellation reasoning | Preview API, migration changes, behavioral differences |
| Lazy initialization | Reduced startup or eager allocation | Slower first access, contention/init failures |
| Changing scheduling | Lower latency for one task class | Higher CPU, connection concurrency, or tail latency |
| Changing parser/encoding | Lower allocation or parse time | Semantic differences, security/compatibility bugs |

No single metric determines a decision. Prioritize SLOs, correctness, and risk; then evaluate whether performance gains have **practical significance**.

## 9. JVM benchmarking: measure accurately before interpreting

The JVM has JIT, adaptive compilation, garbage collection, and many runtime dynamics. Wrapping a loop once in `System.nanoTime()` and comparing durations **is not** a reliable microbenchmark.

### 9.1. Factors that must be controlled

- **Warmup:** JIT needs time to compile/optimize hot paths.
- **Dead-code elimination:** unused computations may be optimized away.
- **Constant folding:** constant inputs can cause the program to "measure" precomputed results.
- **Escape analysis:** object allocations may be eliminated or scalar-replaced.
- **GC and allocation:** differ between test cases; must be logged/profiled.
- **CPU throttling/thermal:** CPU frequency, container quotas, and noisy neighbors heavily affect runs.
- **OS/architecture:** the Vector API is especially sensitive to CPU SIMD support.
- **Dependencies/JDK builds:** the same "Java 27" label can have differing patches/vendors/JIT flags.
- **Dataset:** element counts, value distributions, and cache hit/miss rates drive outcomes.
- **Measurement bias:** always running candidate after baseline without alternating order can introduce drift.

### 9.2. Using JMH for microbenchmarks

**JMH (Java Microbenchmark Harness)** is a benchmarking project maintained in the OpenJDK ecosystem, not a built-in Java SE API. Use a JMH version supported by your build tool; configure dependencies/annotation processors per JMH documentation.

Example JMH comparison of **two algorithms using stable APIs**, without preview:

```java
import java.util.Arrays;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 10)
@Fork(3)
public class AggregationBenchmark {
    @Param({"32", "1024", "16384"})
    public int length;

    private long[] data;

    @Setup(Level.Trial)
    public void setup() {
        data = new long[length];
        for (int i = 0; i < data.length; i++) {
            data[i] = i % 100;
        }
    }

    @Benchmark
    public long baseline() {
        long total = 0L;
        for (long value : data) {
            total = Math.addExact(total, value);
        }
        return total;
    }

    @Benchmark
    public long candidate() {
        return Arrays.stream(data).reduce(0L, Math::addExact);
    }
}
```

This snippet **requires JMH dependencies** and the JMH runner per official docs; it does not compile with a bare JDK alone. JMH consumes return values to reduce dead-code elimination risk; `@Fork` runs separate JVMs to reduce cross-measurement state interference.

**Do not conclude in advance** that candidate is faster. On a simple integer summation loop, streams can be **slower**; only measurement decides.

### 9.3. Microbenchmarks do not replace end-to-end load tests

A `30% ns/op` improvement in a tiny helper method might not lower response latency if that operation accounts for only `2%` of total request time. Therefore you need:

1. Microbenchmarks to characterize component performance.
2. Service load/soak tests to measure requests/s, p99, error rates, and resource footprint.
3. JFR/JMC profiling to confirm the bottleneck actually shifted.
4. Failure/cancellation scenarios to verify unhappy paths.

Do not promote a candidate to default based solely on pretty microbenchmarks.

## 10. Collecting metrics with JFR, GC logs, and observability

Java 27 includes **Java Flight Recorder (JFR)**, unified GC logging, and tools like `jcmd`. These tools illuminate *why* behavior changed rather than yielding only a "faster" number.

Example for an experimental app running up to one minute:

```text
java -XX:StartFlightRecording=duration=60s,filename=experiment.jfr,settings=profile -Xlog:gc:file=experiment-gc.log:time,uptime,level,tags -cp out-experiment ExperimentRunner
```

This is a **command template**; `ExperimentRunner` must be built in the experiment workspace. If the runner uses preview APIs, add `--enable-preview`; if it uses an incubator, add appropriate `--add-modules`. Do not enable those flags unconditionally in production.

Inspect the recording:

```text
jfr summary experiment.jfr
jfr print --categories GC experiment.jfr
```

For a running service, `jcmd` can start a recording under policy:

```text
jcmd <PID> JFR.start name=controlled settings=profile duration=60s filename=controlled.jfr
```

Process attach permissions and overhead/storage must be considered. JFR recordings can contain stack traces, class names, endpoint metadata, or sensitive information depending on events/settings; apply appropriate redaction policies and access controls.

### 10.1. Reproducible collection table

| Metadata | Baseline | Candidate |
| --- | --- | --- |
| Commit and JDK vendor/update | Record specifically | Record specifically |
| Flags/GC/heap/container quota | Identical or note intentional diffs | Equivalent |
| OS/CPU architecture | Pinned | Pinned |
| Dataset/traffic seed | Same input | Same input |
| Warmup/measurement/forks | Defined upfront | Same as baseline |
| Median and confidence interval | Data present | Data present |
| p95/p99 end-to-end latency | Data present | Data present |
| CPU/op, alloc/op, RSS | Data present | Data present |
| Errors/cancellations/timeouts | Data present | Data present |
| Regression/correctness suite | PASS/FAIL | PASS/FAIL |

A single run lacking sample count and environmental conditions **is insufficient** to justify an upgrade. If the system experiences variable load, run multiple trials and report variance—for example median ± confidence interval per a defined statistical method.

## 11. Designing A/B, shadow traffic, and preventing side effects

Candidates can be tested on **representative yet controlled data**:

### 11.1. Offline replay

Collect an authorized test dataset, strip or anonymize sensitive fields, then run **baseline and candidate on the exact same snapshot**.

Advantage: easily reproducible, zero user impact. Limitation: does not reflect all network jitter, concurrency, or live system states.

### 11.2. Shadow traffic

A secondary worker receives a copy of requests **solely to read/measure**, returning nothing to users and creating no side effects in real environments.

```text
                 Real request
                     │
          ┌──────────┴──────────┐
          ▼                     ▼
Stable production         Shadow experiment
(read/write allowed)      (read-only/sandbox)
          │                     │
     response user          metrics only
```

If a request initiates a payment or sends an email, **do not replay it verbatim** to live endpoints. Use mocks, sandbox endpoints, or replay only the non-side-effecting computation.

With preview/incubator features, shadow execution should run in an **isolated research process/container separate from production**, rather than simply loading preview JARs into the live process.

### 11.3. Canary only after meeting deployment criteria

Once the implementation relies solely on **final APIs** and passes security/compatibility review, limited production rollout can be considered:

```text
0% (off) -> 1% -> 5% -> 25% -> 100%
              │
              └─ monitor SLOs with a kill switch
```

This is an **illustrative progression**, not a fixed schedule for every product. Define observation windows, rollback triggers, and traffic splits for each stage. If p99 latency, error rate, CPU, or business data crosses thresholds, automatically or manually revert to baseline per the runbook.

## 12. Criteria to recognize meaningful gains

Before starting, write down explicit **acceptance gates**. Without pre-set criteria, it is easy to cherry-pick the best-looking metric after seeing results.

**Hypothetical thresholds for a service**—must be calibrated to real SLOs:

| Gate | Illustrative threshold | Method |
| --- | --- | --- |
| **Correctness** | 100% critical tests PASS; zero unexplained business discrepancies | Golden tests, property-based, integration tests |
| **Performance** | p99 reduced by >= 15% **or** throughput increased by >= 15% per registered goal | Load tests and multi-round JMH where appropriate |
| **CPU budget** | CPU/op increases by no more than 5% | Profile under identical workload |
| **Memory budget** | Peak RSS increases by no more than 10%; no new leaks | GC/JFR/soak tests |
| **Reliability** | Error/cancellation rate no worse than baseline per SLO | Fault injection, load tests |
| **Compatibility** | Runs on all declared runtimes/OSes/CPUs | CI matrix and smoke tests |
| **Observability** | Tracing/metrics available and able to distinguish candidate | Dashboards, alarms/runbooks |
| **Rollback** | Can disable/redeploy older version within organizational SLA | Rollback drills |
| **Upstream status** | JDK feature officially released as **final**, if preview/incubator previously used | JEP/Javadoc/JDK release notes |

Do not treat `15%` or `5%` as **industry standards**: these are merely numbers illustrating how to document acceptance criteria before measuring. For crypto modules, security and correctness typically outweigh any speed gain.

### 12.1. Numbers must include variance and sample size

Suppose across multiple runs:

```text
Measured throughput across runs:
  8.0k, 8.1k, 7.9k, 8.0k ops/s

Experimental:
  8.2k, 8.3k, 8.0k, 8.1k ops/s
```

Even though the candidate's mean is slightly higher, the difference **may be insignificant relative to noise**. Report confidence intervals/variance, test under representative workloads, and repeat in a controlled environment before concluding.

**Avoid p-hacking:** do not keep altering datasets, warmups, metrics, and thresholds until one run looks like a "pass". Record all runs, including runs that fell short of expectations.

## 13. Two decision gates: Java final and product mainline

"Promoting to an official feature" has **two distinct meanings**:

1. **Java platform:** the feature is declared **final/permanent** by OpenJDK/Java SE in a release via JEP/spec/Javadoc. An application team **cannot unilaterally make** a preview API final.
2. **Project:** only after upstream is final and the candidate passes acceptance criteria does the team promote prototype code into the **default execution path**.

```text
Research
   │
   ▼
Isolated experiment [preview/incubator may be present]
   │
   ├── insufficient benefit / wrong semantics -> STOP / REWORK
   ├── API still preview/incubator             -> HOLD, keep tracking JEP
   └── API became final                        -> REASSESS on final JDK build
                                                  │
                                      re-run tests/benchmarks
                                                  │
                                       ┌──────────┴───────────┐
                                       ▼                      ▼
                                   FAIL -> STOP        PASS -> CANDIDATE
                                                                 │
                                                 rollout with kill switch
                                                                 │
                                                            MAINLINE
```

**Crucial point:** when a preview API becomes final, the final API **may differ** from the preview version tested earlier. You must update code to the official Javadoc/spec and re-run correctness/performance/security tests. Benchmark results on a preview build **do not carry over verbatim** as proof for the final release.

### 13.1. Upstream signals to verify

- Feature JEP: **Preview/Incubator/Final** status in each release.
- Java SE release notes and API documentation for the target release.
- `PREVIEW` annotations/notes in Javadoc and `preview-list.html`.
- Remaining existence and API status of incubator module names.
- Compatibility matrices for build plugins/IDEs/static analyzers/bytecode tools.
- Organizational support policy for JDK releases and update cadence.

Do not assume "it has previewed many times so it will definitely be final in the next JDK". A feature can preview again, change, or be withdrawn.

### 13.2. Suggested internal statuses

| Status | Meaning | Allowed in default product? |
| --- | --- | --- |
| **PROPOSED** | Idea, hypothesis, and owner exist | No |
| **ISOLATED** | Separate prototype/runner, outside main artifact | No |
| **MEASURED** | Has reproducible correctness + benchmarks | No |
| **HOLD_UPSTREAM** | Beneficial, yet JDK feature remains preview/incubator | No |
| **READY_FOR_STABLE_REVIEW** | JDK final, code migrated and re-tested | Not yet; awaiting review |
| **CANARY** | Limited rollout, kill switch, observability | Depends on approval and policy |
| **MAINLINE** | Default execution path, with owner and tests | Yes |
| **RETIRED** | Failed criteria, expired, or superseded | No |

This is a **recommended workflow**, not an official status set defined by the JDK.

## 14. Reusable decision record template

```text
Experiment ID: EXP-027-STRUCTURED
Owner: Platform Team
JDK: 27.x (vendor + build)
Upstream status: Structured Concurrency, JEP 533, seventh preview

Hypothesis:
  Improve cancellation semantics and tail latency of fan-out requests.

Baseline:
  Stable ExecutorService + Future + explicit deadline/cancel.

Candidate:
  Structured concurrency implementation in isolated runner.

Correctness:
  Same response schema, same timeout policy, same external side effects.
  Tests: success, partial failure, interrupt, timeout, shutdown.

Metrics:
  p50/p95/p99, rps, CPU/op, alloc/op, open connections,
  task lifetime after cancellation, error rate.

Control:
  Same dataset, same CPU quota, same JDK build/GC/heap,
  warmup, >= N repeated runs, JFR/JMH methodology.

Decision criteria:
  No correctness/security regression.
  Measured benefit meets pre-registered threshold.
  Upstream feature FINAL before production adoption.
  Code review + rollback test PASS.

Status: HOLD_UPSTREAM / REWORK / REJECT / APPROVE_AFTER_FINAL
Review date: next JDK feature release or project milestone
Rollback owner: Platform Team
```

When reporting to decision-makers, do not merely state "candidate is 20% faster". Include **measurement baseline**, **dataset**, **confidence/variance**, **CPU/memory cost**, **limitations**, and **upstream feature status**.

## 15. Case study A: Structured Concurrency vs. ExecutorService

In Java 27, `StructuredTaskScope` remains a **preview API** (**JEP 533**). A fitting evaluation pattern is a fan-out operation: one request concurrently reading profile and inventory from two services.

The baseline can use finalized APIs:

```java
import java.time.Duration;
import java.util.concurrent.*;

public class StableFanOut {
    record Result(String profile, String stock) {}

    static Result fetch()
            throws InterruptedException, ExecutionException, TimeoutException {

        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            Future<String> profile = executor.submit(() -> {
                Thread.sleep(Duration.ofMillis(20));
                return "profile";
            });
            Future<String> stock = executor.submit(() -> {
                Thread.sleep(Duration.ofMillis(30));
                return "stock";
            });

            try {
                String p = profile.get(100, TimeUnit.MILLISECONDS);
                String s = stock.get(100, TimeUnit.MILLISECONDS);
                return new Result(p, s);
            } finally {
                profile.cancel(true);
                stock.cancel(true);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(fetch());
    }
}
```

This is a **simple baseline example** using stable JDK 27 APIs. Two `get(100ms)` calls do not enforce a **shared 100ms deadline**; in business benchmarks, enforce one monotonic deadline across all subtasks and I/O timeouts. `ExecutorService.close()` can also wait on uncooperative tasks, so lifecycle must be evaluated too.

For the preview candidate:

- Implement the `StructuredTaskScope` prototype **only in an experimental module**.
- Compile/run with `--enable-preview` on the exact JDK 27.
- Align input/output contracts and deadlines with the baseline.
- Test `InterruptedException` handling, single subtask failure, both completing, timeouts, caller cancellation, and shutdown.
- Measure tasks still running post-request, connection usage, and cancellation latency.
- Do not place preview classes into main libraries until upstream is final and the team **re-reviews** the final API.

**An improvement in code clarity is worth noting**, yet if tail latency does not improve or cleanup has bugs, do not discard the baseline based solely on feeling that "the code looks cleaner".

## 16. Case study B: Vector API vs. scalar algorithm

In Java 27, the Vector API **remains an incubator** (**JEP 537**, module `jdk.incubator.vector`). A prototype can measure computation over large numeric arrays on compatible SIMD hardware.

Evaluation contract:

| Factor | What to check |
| --- | --- |
| **Data types** | `int`, `long`, `float`, `double`; overflow/rounding policy |
| **Array lengths** | Small, medium, very large; tails shorter than vector lanes |
| **CPU** | x64/ARM64 and actual supported instruction sets |
| **Workload** | Compute-bound vs. memory-bandwidth-bound |
| **Correctness** | Exact equality or explicit tolerance for floating point |
| **Performance** | Throughput, ns/op, CPU/op, alloc/op |
| **Fallback** | Verified scalar implementation |
| **Upstream state** | No incubator usage in main release per lesson policy |

Do not "measure" solely by running large inputs on a machine with strong SIMD hardware and concluding every device will accelerate identically. Possible outcomes:

- Inputs are too small, making setup overhead larger than the gain.
- The bottleneck is memory bandwidth rather than arithmetic.
- Vector code exhibits float rounding differences due to summation order.
- Runtime/hardware lacks matching vector instructions, yielding no speedup.

The report may conclude **"worth continuing research investment"**, which does not mean **"finalized and ready for release"**.

## 17. Rollback rules and concluding experiments

Every experiment must have an **end point**. Otherwise, an experimental module can linger for years and turn into an unowned hidden dependency.

### 17.1. When to stop early?

Stop/close an experiment if:

- Correctness exhibits serious discrepancies with no controllable mitigation.
- Security or sensitive-data risks exceed policy limits.
- Minimum target benefits are not achieved.
- The JDK/JEP changed or withdrew the feature.
- Maintenance/CI costs exceed expected value.
- Candidate speeds up only synthetic benchmarks without improving real workloads.
- Ownership is lost or the review deadline expired.

### 17.2. Rollback before and after API finalization

**Before finalization:** rollback = stop running the prototype, remove the experiment from published distributions/test runtimes, and archive benchmark reports for future review.

**After finalization and canary:** rollback = turn off the candidate flag / shift traffic back to baseline and redeploy the previous version if necessary. If the change involved data migrations, prepare **backward-compatible schemas/dual reads** or a recovery plan; a simple kill switch cannot reverse an incompatible migration.

### 17.3. Keep production code clean

When research concludes:

1. Decide whether to keep experimental code in a separate repository, archive it, or delete it per policy.
2. Remove unnecessary flags from default CI/runtime.
3. Verify dependencies no longer pull preview/incubator modules.
4. Confirm stable artifacts build **without `--enable-preview` or incubator flags**.
5. Record the reason for stopping/keeping, measured data, and next review checkpoint.

## 18. Common mistakes and fixes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| "Preview was used in a PoC so treat it as stable" | JEP/JDK is not final | Keep module isolated, wait for upstream final |
| "Enabling `--enable-preview` enables only one API" | Flag enables all preview features of the release | Isolate by build/process, not just flags |
| "Incubator uses `--enable-preview`" | Incubator uses separate module resolution | Use `--add-modules` per Javadoc |
| "Java 27 preview code will run on Java 28" | Preview class files are tied to release | Recompile/migrate per new JDK |
| "Flag is off so a preview JAR in production is harmless" | Class loading, dependencies, and JVM options still pose risks | Keep preview artifacts out of production |
| "Faster microbenchmark means lower HTTP p99" | Other bottlenecks may dominate | Measure end-to-end workloads |
| "A single `System.nanoTime()` proves the point" | JIT/GC/OS noise | Use JMH, warmups, forks, repetitions |
| "No baseline needed" | Relative benefit is unknown | Keep a reference implementation |
| "Minor result differences from candidate are fine" | Can cause business logic bugs | Define explicit tolerances/semantics, test thoroughly |
| "Vector is fast on my CPU so it's fast everywhere" | Hardware-dependent | Benchmark across CPU matrix and keep fallback |
| "JDK made it final so the app is automatically approved" | Compatibility, SLO, and security issues remain | Conduct separate review/testing/canary |
| "CPU optimization doesn't need RAM checks" | Candidate may raise allocations/GC | Measure CPU/op, bytes/op, RSS |
| "Shadow requests can write to real DBs" | Causes side effects, duplicates | Read-only/sandbox/stubs |
| "Shorter code means fewer bugs" | Error/cancel semantics may worsen | Differential/failure tests |
| "Finalized feature matches preview identically" | API may change upon finalization | Port and re-measure |
| "Canary needs no rollback because traffic is small" | Can still cause side effects | Kill switch/runbook and blast-radius limits |
| "Stopping an experiment requires no CI cleanup" | Flags/dependencies can leak back | Verify artifact/CI reproducibility |

## 19. Checklist before promoting an experiment to mainline

1. **Is the JDK feature final?** Verify JEP/spec/Javadoc for the **exact Java release**; if still preview/incubator, keep isolated.
2. **Is there a stable baseline?** Understand current functionality and behavior.
3. **Are owner and measurable hypothesis defined?** Avoid open-ended prototypes.
4. **Is the correctness contract verified?** Error cases, nulls, overflow, cancellation, timeouts, side effects.
5. **Is there a rollback path?** Fall back to the stable implementation when candidate is disabled.
6. **Is core free of preview imports?** Stable builds must compile without preview/incubator flags.
7. **Is the dependency graph clean?** No unfinalized module JARs or types entering artifacts.
8. **Are diverse test types present?** Golden, property-based, integration, fault injection, soak tests.
9. **Are the right workloads measured?** Microbenchmarks + end-to-end where needed; no cherry-picked metrics.
10. **Were warmup/repeats/forks applied?** Control JIT/GC and measurement environment.
11. **Was variance analyzed?** Do not conclude from one lucky run.
12. **Were all resource dimensions measured?** CPU, heap/RSS, allocation, GC, connection quotas.
13. **Was the OS/CPU/JDK matrix tested?** Especially critical for Vector API and native integration.
14. **Was a security review conducted?** Shadow data, secrets, crypto semantics, environment permissions.
15. **Were maintenance costs evaluated?** Framework/plugin support, code clarity, docs, training.
16. **Did the final feature differ from preview?** Port and re-run all tests/benchmarks.
17. **Were acceptance thresholds pre-registered?** Do not "tune" criteria after viewing results.
18. **Does rollout have observability and a kill switch?** Canary only when production policy allows.
19. **Is there an audit trail?** Decision record, dataset, build info, results, and approvers.
20. **Is there a prototype retirement plan?** Never leave preview flags lingering forever.

## 20. Applied exercises

### Exercise 1 — Write a hypothesis

Choose a data-reading or array-processing workload. Write a hypothesis with concrete metrics: throughput, p99, or allocations/op; one baseline, one candidate; five environmental controls and two early-stop criteria.

### Exercise 2 — Run stable code with a feature flag

Save `ControlledExperimentDemo.java` and run both default and candidate modes. Add at least 100 randomized inputs and verify both implementations produce identical outputs/exceptions. Explain why this comparison **is not enough** to prove the candidate is faster.

### Exercise 3 — Design a JMH benchmark

Based on `AggregationBenchmark`:

- Compare three input sizes.
- Run multiple forks/warmups/measurements.
- Report results **with variance**, not just peak values.
- Combine bytes/op or JFR allocation profiling as needed.
- Record JDK build, OS/CPU, and GC options.

Explain why a candidate faster on 16,384-element arrays might still **not** win on 32-element arrays.

### Exercise 4 — Make a decision for a Java 27 preview

Suppose a prototype using `StructuredTaskScope` (JEP 533) cut p99 by 20% with zero correctness regressions. Currently in Java 27 the JEP remains **preview**. State the appropriate conclusion under this lesson's policy: **HOLD_UPSTREAM**, keep code in research; track the next JDK release, and once finalized, port/test/benchmark again.

### Exercise 5 — Design a rollback

Imagine that after a feature became final and passed approval, a 5% traffic canary raised error rates. Write a procedure to halt rollout, revert to baseline, inspect side effects, and record root cause; do not just write "flip the flag off" if schema migrations occurred.

## 21. Official references

- [Java SE 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — nature of preview, compiling and running with `--enable-preview`.
- [Java SE 27 — Preview API List](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html) — APIs still in preview in Java 27.
- [Java SE 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — JEP 532, 531, 533, 538, 537 and status in JDK 27.
- [Java SE 27 — javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release`, `--enable-preview`, and warnings.
- [Java SE 27 — java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — runtime flags and class loading.
- [Java SE 27 — JVMS Chapter 1](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-1.html) — preview class-file minor 65535 and release binding.
- [Java SE 27 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — Javadoc confirming preview status.
- [Java SE 27 — Vector API Module](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html) — incubator module and status warning.
- [OpenJDK JEP 12 — Preview Features](https://openjdk.org/jeps/12) — purpose, opt-in requirement, lifecycle.
- [OpenJDK JEP 11 — Incubator Modules](https://openjdk.org/jeps/11) — goal of trialing APIs in incubating modules.
- [OpenJDK JEP 533 — Structured Concurrency](https://openjdk.org/jeps/533) — preview status of Structured Concurrency in JDK 27.
- [OpenJDK JEP 537 — Vector API](https://openjdk.org/jeps/537) — incubator status and SIMD capabilities.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444) — example of a feature finalized since Java 21.
- [OpenJDK Java Microbenchmark Harness](https://github.com/openjdk/jmh) — microbenchmarking harness, warmups, and forks.
- [Java SE 27 — JFR Tool](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) — analyzing recordings.
- [Java SE 27 — jcmd Tool](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — starting JFR recordings and diagnostics.
