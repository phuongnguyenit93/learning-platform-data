# Validating Impact on the Target JDK, Data, and Deployment Environment

## Objective

A JVM performance change can only be evaluated reliably when tested on the exact target JDK version, realistic data, and an environment close to where the application will run. Results on a developer laptop do not automatically represent production: JDK vendor/build, JIT, garbage collector, CPU, container limits, heap size, data, and load patterns can all alter outcomes.

The goal of validation is to answer:

- Does the change improve the metric that users or the system actually care about?
- Is the improvement reproducible on the target JDK and deployment configuration?
- Does it degrade tail latency, allocation, GC, memory, errors, or stability?
- Does the outcome stem from the tested change or from differences in data, cache, background load, or environment?
- Can the measurement be reproduced to verify after a JDK upgrade or deployment?

A performance conclusion must be accompanied by measurement conditions, workload, runtime version, and guardrail metrics. A single throughput figure is insufficient for a decision.

## 1. Start with a hypothesis and measurement criteria

Before running benchmarks, state the change and expected impact. For example:

- Reduce temporary objects allocated per request.
- Reduce CPU time of a data transformation.
- Lower allocation rate and garbage collection pressure.
- Improve p95/p99 latency under concurrent requests.
- Reduce startup time or required heap size.
- Maintain throughput while reducing CPU to save resources.

Select metrics aligned with the hypothesis:

| Category | Metrics | Question |
|---|---|---|
| Latency | p50, p90, p95, p99, max | How long does a request take, especially in the tail? |
| Throughput | requests/second, operations/second | How much work does the system process per unit of time? |
| CPU | CPU time, utilization, cycles if profiler available | Does the change reduce CPU work or merely shift load elsewhere? |
| Memory | heap used/committed/max, RSS, allocation bytes/op | How much memory is needed and how many objects are allocated? |
| GC | GC count, pause duration, concurrent GC time | Does GC cause significant pauses or CPU consumption? |
| I/O | disk/network throughput, wait, queue depth | Is the application I/O-bound or CPU-bound? |
| Reliability | error rate, timeout, retry, rejected tasks | Do performance gains come with errors or overload? |
| Cost | CPU/memory per request, instance count | Does it reduce resources to achieve the same quality of service? |

Define acceptance thresholds up front. For example: p95 must drop by at least 5%, error rate must not increase, p99 must not regress beyond 2%, heap must stay within container limits. These numbers must derive from SLA/SLO requirements and application characteristics, not universal thresholds across projects.

Do not optimize a single metric if it harms a more critical one. Higher throughput coupled with a sharp rise in p99 or error rate can be a regression.

## 2. Verify the exact JDK and runtime executing

Two programs compiled from the same source can exhibit different performance behaviors on different JDKs. JIT compilers, garbage collectors, class libraries, default flags, and internal implementations can vary by version, vendor, and update build.

Before every measurement, record at least:

- JDK vendor and full version, including build number.
- Version of javac used to compile and Java version used to run.
- Runtime VM name/version and CPU architecture.
- JVM flags affecting heap, GC, JIT, and threads.
- Number of CPUs visible to the JVM and actual CPU limits.
- Max heap, process/container RAM limits.
- Operating system, kernel, image, and relevant native libraries.
- Artifact, commit, and dependency versions being measured.

Basic commands:

~~~bash
java -version
javac -version
~~~

For a running process, use `jcmd` from the matching JDK:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
jcmd <pid> GC.heap_info
~~~

`VM.flags` confirms the flags actually in effect; `VM.command_line` verifies launch arguments; `GC.heap_info` provides heap info at inspection time. Be careful when sharing command-line output because launch arguments may contain sensitive information.

### Distinguish compile target from runtime

`javac --release N` controls the target API and bytecode at compile time. It does not ensure the application runs on runtime N, nor does it simulate JDK N's performance.

Example:

~~~bash
javac --release 9 -Xlint:all MyApplication.java
java MyApplication
~~~

The command above only proves the code was compiled targeting Java 9 API/bytecode; the runtime is selected by the `java` binary in PATH. When testing performance on JDK 17, 21, or another JDK release, run the artifact on that exact runtime and record its full version.

When comparing two JDKs:

1. Keep source, dependencies, data, and application configuration identical.
2. Build artifacts using a consistent build process.
3. Run separately on each JDK; do not mix results across runtimes.
4. Record full vendor, patch/build, and JVM flags for each run.
5. Verify both correctness and performance on each runtime.

Do not assume two JDK builds with the same vendor or same major version share identical default GC, JIT behavior, or container handling.

## 3. Programmatically record runtime configuration

Some runtime information can be logged directly inside the application. The example below uses APIs available since Java 9 without external dependencies.

File `RuntimeEnvironmentSnapshot.java`:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;
import java.time.ZoneId;
import java.util.Locale;

public class RuntimeEnvironmentSnapshot {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        RuntimeMXBean vm = ManagementFactory.getRuntimeMXBean();

        System.out.println("pid=" + ProcessHandle.current().pid());
        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.runtime.version=" + Runtime.version());
        System.out.println("java.vendor=" + System.getProperty("java.vendor"));
        System.out.println("vm.name=" + vm.getVmName());
        System.out.println("vm.version=" + vm.getVmVersion());
        System.out.println("os.name=" + System.getProperty("os.name"));
        System.out.println("os.version=" + System.getProperty("os.version"));
        System.out.println("os.arch=" + System.getProperty("os.arch"));
        System.out.println("availableProcessors=" + runtime.availableProcessors());
        System.out.println("maxHeapBytes=" + runtime.maxMemory());
        System.out.println("locale=" + Locale.getDefault().toLanguageTag());
        System.out.println("timezone=" + ZoneId.systemDefault());
    }
}
~~~

Compile and run:

~~~bash
javac --release 9 -Xlint:all RuntimeEnvironmentSnapshot.java
java RuntimeEnvironmentSnapshot
~~~

Sample output looks like:

~~~text
pid=<process-id>
java.version=<major.minor.patch>
java.runtime.version=<full-runtime-build>
java.vendor=<JDK-vendor>
vm.name=<VM-name>
vm.version=<VM-build>
os.name=<operating-system>
os.version=<operating-system-version>
os.arch=<architecture>
availableProcessors=<processors-visible-to-JVM>
maxHeapBytes=<maximum-heap-bytes>
locale=<default-locale>
timezone=<default-time-zone>
~~~

Values depend on the host machine. `availableProcessors()` is the number of processors visible to the JVM at call time; in containers, cross-check this number against platform CPU quota/cpuset. `maxMemory()` is the JVM heap limit, not total process RAM or the container memory limit.

Do not dump all system properties or environment variables into diagnostic logs. They may contain passwords, tokens, internal paths, or sensitive data. Log only selected, controlled fields.

## 4. Use data representative of real workloads

Benchmarking with data unlike production can lead to wrong conclusions. An algorithm may be fast on small arrays yet slow when data exceeds CPU caches; a cache may perform well with uniformly distributed keys yet degrade sharply under hot keys or skew.

Before measuring, characterize the dataset:

| Property | What to control |
|---|---|
| Size | Record count, object count, total bytes, payload size |
| Distribution | Common values, rare values, outliers, skew, hot keys |
| Data types | Nulls, empty strings, long strings, Unicode, large numbers, nested objects |
| Repetition | Duplicate data, duplicate keys, cache hit/miss |
| Ordering | Is it sorted, random, or chronological? |
| Compressibility | Is the payload compressible or near-random? |
| Locality | Does data reside in heap/cache, on disk, or across the network? |
| Mutability | Is data modified during the benchmark? |

Use a fixed snapshot or dataset across A/B runs. If data is generated automatically, fix the random seed for reproducibility. If using production data, redact or anonymize sensitive data per organizational policy.

Test multiple sizes and distributions:

- Small dataset fitting within heap/cache.
- Dataset large enough to exercise allocation and GC.
- Dataset near production scale.
- Common cases matching real traffic.
- Valid boundary and worst-case inputs.
- Warm cache and cold cache if the application depends on caching.

Do not rely solely on average data. Tail latency is often dominated by outliers, large object graphs, hot keys, lock contention, or slow I/O.

## 5. Load patterns must match how the system is used

Beyond the dataset, simulate how requests arrive at the application:

- Proportions of each operation type.
- Number of concurrent clients or workers.
- Request rate and bursts.
- Payload sizes and cache hit/miss ratios.
- Think time between requests.
- Error, retry, and timeout rates.
- Read/write ratios and data contention levels.
- Sustained run duration and behavior during ramp-up/ramp-down.

Distinguish two load models:

- **Closed-loop:** a client sends the next request after the previous one completes. When the system slows down, request emission rate also drops.
- **Open-loop:** requests are issued on a predetermined schedule/rate regardless of whether previous requests have completed. This model is useful when testing the ability to sustain a fixed arrival rate.

Using a closed-loop model on an overloaded system causes send rates to drop with latency, masking the severity of overload. With open-loop models, verify the load generator has enough capacity to drive load and record delayed or dropped requests. Avoid coordinated omission: measuring only requests actually sent can underestimate latency during system stalls.

Separate the load generator from the application host whenever possible. If both compete for CPU, memory, or network, measurements no longer isolate the application.

## 6. Microbenchmarking: use JMH instead of custom loops

For measuring a single method or small code block, JMH is the appropriate benchmarking tool for the JVM. JMH handles warmup, forks, measurement iterations, and JIT optimization pitfalls that hand-written `System.nanoTime()` loops frequently miss.

A custom loop can be distorted by:

- JIT not yet optimized or still compiling during measurement.
- Dead-code elimination if results go unused.
- Constant folding if inputs/results are overly predictable.
- Escape analysis and inlining altering executed code.
- Garbage collection occurring outside the measured window or unaccounted for.
- Data setup costs leaking into the measured operation's time.

### JMH example

Measuring HashMap hit/miss across multiple data sizes:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.annotations.Mode;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class MapLookupBenchmark {
    @Param({"100", "10000"})
    public int size;

    private Map<Integer, Integer> values;
    private int hitKey;

    @Setup(Level.Trial)
    public void setup() {
        values = new HashMap<>();
        for (int i = 0; i < size; i++) {
            values.put(i, i * 2);
        }
        hitKey = size / 2;
    }

    @Benchmark
    public Integer lookupHit() {
        return values.get(hitKey);
    }

    @Benchmark
    public Integer lookupMiss() {
        return values.get(-1);
    }
}
~~~

The example requires JMH dependencies and annotation processing per JMH project guidelines; this is not a standalone Java program runnable with dependency-free `javac`. After packaging the benchmark into an executable JMH jar, run with corresponding options:

~~~bash
java -jar target/benchmarks.jar MapLookupBenchmark -wi 5 -i 8 -f 3
~~~

JMH's built-in profilers can be used when appropriate:

~~~bash
java -jar target/benchmarks.jar MapLookupBenchmark -prof gc
~~~

`@Warmup` gives the JVM time to stabilize before measuring; `@Measurement` defines sampling iterations; `@Fork` runs in separate JVM processes to reduce state carryover from prior benchmarks. `@Param` allows measuring multiple data sizes in the same benchmark.

JMH does not replace full-system load testing. Microbenchmarks answer questions about small operations under controlled conditions; they do not fully predict network, database, thread pool, queue, distributed cache, or production behavior.

## 7. Warmup, forks, and repeating measurements

The JVM is a runtime with a JIT compiler. Initial execution may involve class loading, bytecode interpretation, profiling, and compilation. Thus, a measurement right after startup usually does not represent steady state.

Separate scenarios:

| Scenario | How to measure |
|---|---|
| Cold startup | Start a fresh process and measure time until ready |
| Warmup | Send representative workload so JVM, caches, and connection pools stabilize |
| Steady state | Measure after warmup over a sufficiently long window |
| Burst | Ramp load quickly to measure spike absorption |
| Soak test | Run for an extended period to detect leaks, heap growth, queue growth, and degradation |
| Recovery | Reduce load or restore dependencies and measure time to return to normal |

For A/B testing:

1. Run baseline and record full configuration.
2. Run candidate with the exact same workload and dataset.
3. Repeat multiple times, ideally on the same hardware under comparable background load.
4. If possible, alternate run order to avoid always measuring one version on a cold machine or warm cache.
5. Report result distributions, not just a single best value.
6. Verify whether results repeat across processes/forks.

Do not discard a bad run simply because it looks unfavorable. If there is a valid cause such as a background job consuming CPU, note the reason and re-run both baseline and candidate under matching conditions.

## 8. Analyzing results and reliability

For latency, report at least p50, p95, and p99. For throughput, record request/operation rate alongside error rate. For memory, check allocation rate, heap occupancy, and RSS. For GC, check both pauses and CPU time of concurrent phases.

When comparing:

- Report both absolute numbers and percentage changes.
- Record run counts, durations, and request/sample counts.
- Compare the same percentile against the same percentile.
- Do not average percentiles across multiple runs and treat that as an overall percentile.
- Where possible, compute confidence intervals or apply appropriate statistical methods.
- Check variance; wide swings indicate an uncontrolled measurement.
- Distinguish practically meaningful improvements from differences smaller than measurement noise.

Example report table:

| Metric | Baseline | Candidate | Change | Threshold |
|---|---:|---:|---:|---|
| Throughput | 8,000 req/s | 8,600 req/s | +7.5% | Increase |
| p95 latency | 120 ms | 112 ms | -6.7% | Do not increase |
| p99 latency | 260 ms | 275 ms | +5.8% | Must not degrade |
| CPU | 72% | 70% | -2 percentage points | No significant increase |
| Error rate | 0.02% | 0.02% | Unchanged | Do not increase |

These numbers merely illustrate formatting. In the example, throughput and p95 improve while p99 worsens; the candidate cannot yet be concluded superior if p99 is a service guardrail metric.

Do not compare numbers from two machines with different CPUs, different container limits, or different datasets and attribute the entire difference to code. If two different environments must be used, design controls and clearly state the limitations of the conclusion.

## 9. Using JFR, jcmd, and GC logging for root-cause analysis

Benchmarks tell you what changed; profilers help explain why.

### Java Flight Recorder

On modern JDKs with JFR support, record a profile of a running process:

~~~bash
jcmd <pid> JFR.start name=performance settings=profile duration=120s filename=performance.jfr
~~~

Once finished, open the file with Java Mission Control or an appropriate JFR analysis tool. Useful event groups include CPU samples, allocation, lock contention, thread parking, exceptions, class loading, I/O, and GC.

JFR is a low-overhead diagnostic tool in many scenarios, yet recording configuration and overhead should still be verified under the specific workload. Do not assume enabling a profiler has zero impact on results.

### GC and safepoint logging

Java 9 and later include unified JVM logging. Enable GC and safepoint logs at startup:

~~~bash
java '-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags' -jar app.jar
~~~

Logs help analyze GC timing, collector event types, before/after heap sizes, and pauses. Examine trends over time rather than a single GC event.

### Useful jcmd commands

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print
jcmd <pid> JFR.check
~~~

Only run commands compatible with the JDK/runtime and environment permissions. Thread dumps or JFR files can contain thread names, class names, file paths, and internal data; manage access permissions and store diagnostic files as sensitive operational data.

## 10. Validating the exact deployment environment

A benchmark on a laptop or build agent can differ from production across several layers:

### CPU and resource limits

- CPU model, core count, SMT, and architecture.
- CPU quota, cpuset, throttling, and frequency scaling.
- NUMA placement and CPU contention with other processes.
- Physical RAM, container memory limit, and swap.
- JVM heap limit relative to the total container memory limit.

In containers, `Runtime.availableProcessors()` and heap limits can depend on runtime/container settings. Check the CPU count visible to the JVM against actual CPU quota/cpuset. A container may see many CPUs yet have a lower quota; CPU throttling causes latency jitter.

### Operating system and infrastructure

Record:

- OS/kernel, architecture, and native libraries.
- Container image and base image.
- Filesystem, volume type, and disk speed.
- Network path, DNS, TLS, proxies, and service mesh.
- Database/cache/queue versions and deployment topology.
- Replica count, autoscaling, readiness/liveness probes.
- Sidecars, monitoring agents, and background processes.

If the application uses native libraries, crypto providers, compression, or filesystem behavior, OS/architecture differences can directly affect performance.

### JVM and container

Record heap min/max, GC, thread count, direct memory, stack size, and flags affecting the runtime. Do not copy an old set of JVM flags to a new JDK without verifying the flags are still supported and appropriate.

Compare on the same container image and the same CPU/memory limits when evaluating code/JDK changes. Changing JDK, image, GC, and heap sizing simultaneously makes it impossible to tell which factor caused the effect.

### Cold cache and warm cache

Production may start with an empty cache after deploy, or operate with a warm cache during normal operation. Measure separately:

- Startup with an empty cache.
- Cache warmup phase.
- Steady state with a warm cache.
- Sudden spikes in cache misses or cache evictions.

Do not compare a baseline with a warm cache against a candidate with a cold cache.

## 11. Validating correctness alongside performance

A faster change that produces wrong results is not a valid optimization.

Every measurement run must confirm:

- Identical business output for identical inputs.
- No dropped or duplicated records.
- No ordering changes if ordering is required.
- No increase in exceptions, timeouts, or retries.
- No introduced race conditions or deadlocks.
- No increased memory leaks, queue growth, or thread growth.
- Compatibility preserved with supported JDKs and dependencies.

If the candidate alters an algorithm, use boundary-case tests and property-based tests where appropriate. Benchmarks should only run after correctness tests confirm both implementations are equivalent under the business contract.

## 12. Repeatable A/B workflow

A practical workflow:

1. **Lock down the question:** define the change, hypothesis, and primary metrics.
2. **Freeze inputs:** commit, artifact, dependencies, dataset, random seed, and workload profile.
3. **Lock down runtime:** JDK vendor/build, JVM flags, OS/image, CPU and memory limits.
4. **Run correctness tests:** verify outputs and invariants match.
5. **Run baseline:** warmup, measurement, forks/repetitions, and save raw results.
6. **Run candidate:** keep conditions identical; change only the factor under evaluation.
7. **Collect profiles:** JFR, GC logs, CPU/allocation/lock data when explanations are needed.
8. **Compare:** latency percentiles, throughput, resource usage, error rate, and variance.
9. **Run soak/recovery:** if the change affects memory, GC, caching, or concurrency.
10. **Decide:** accept, reject, or design follow-up measurements; archive configuration and results.

Each run should have an identifier and metadata. A benchmark report can store fields such as:

~~~text
change-id
git-commit
artifact-sha256
jdk-vendor
jdk-runtime-version
os-and-architecture
container-image
cpu-limit
memory-limit
jvm-flags
dataset-version-and-seed
workload-profile
warmup-duration
measurement-duration
forks-or-repetitions
throughput
latency-p50-p95-p99
cpu-and-memory
allocation-and-gc
error-rate
raw-result-location
~~~

Do not store secrets or personal data in benchmark metadata.

## 13. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Measuring on a JDK different from production | JIT, GC, class library, and defaults can differ | Run on the exact target JDK vendor/build |
| Thinking `--release` selects the runtime | `--release` only controls compile target | Verify with `java -version` and active runtime |
| Using a dataset that is too small | Fails to reflect real heap, cache, allocation, and GC | Use multiple representative sizes and distributions |
| Measuring only average data | Misses hot keys, outliers, and tail latency | Measure distributions and edge cases |
| Measuring right after startup | JIT and caches have not stabilized | Separate cold-start, warmup, and steady-state |
| Writing custom nanoTime loops for microbenchmarks | Easily skewed by JIT, dead-code elimination, and constant folding | Use JMH |
| Running baseline and candidate under different loads | Difference cannot be attributed to the change | Fix workload and measurement conditions |
| Reporting only throughput | Can mask p99, error rate, and CPU cost | Report latency percentiles and guardrails |
| Measuring only once | Results may be noise or luck | Repeat, use forks, and analyze variance |
| Load generator bottlenecked | Application does not receive expected load | Isolate load generator and verify load-driving capacity |
| Ignoring CPU quota/container limits | JVM may suffer throttling or different limits | Measure under identical deployment limits |
| Enabling profiler then comparing against unprofiled baseline | Overhead makes the two measurements non-equivalent | Keep profiling identical or measure separately |
| Changing multiple flags at once | Cannot tell which factor caused the effect | Change one factor at a time and keep config logs |
| Treating GC logs as complete performance analysis | Does not fully explain CPU, locks, I/O, and allocation | Combine JFR/profilers and workload metrics |
| Picking candidate due to better average | Tail latency or error rate may have degraded | Use predefined acceptance criteria |

## 14. Checklist before concluding

- [ ] Recorded JDK vendor, full runtime build, and compiler version.
- [ ] Verified actual JVM flags, GC, heap, and runtime.
- [ ] Recorded OS, architecture, CPU quota/cpuset, RAM, and container limits.
- [ ] Artifact, commit, and dependencies match between baseline and candidate.
- [ ] Dataset has defined size, distribution, and random seed.
- [ ] Workload mix, concurrency, and arrival rate represent reality.
- [ ] Separated cold startup, warmup, and steady-state.
- [ ] Microbenchmarks use JMH; load tests use a capable load generator.
- [ ] Multiple runs performed and variance/percentiles reported.
- [ ] Checked throughput, p95/p99, CPU, memory, GC, and error rate.
- [ ] Checked correctness, timeouts, retries, and long-term resource usage.
- [ ] Collected JFR/GC logs when root-cause analysis was needed.
- [ ] Results are reproducible from saved metadata and raw outputs.
- [ ] Conclusion meets SLA/SLO and does not violate guardrails.

## 15. References

- [JMH — OpenJDK Code Tools](https://openjdk.org/projects/code-tools/jmh/)
- [Java Flight Recorder — Oracle Documentation](https://docs.oracle.com/en/java/javase/17/jfapi/flight-recorder-api-programmers-guide.pdf)
- [jcmd — Java SE 17 Tools Reference](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html)
- [Unified JVM Logging — Java Virtual Machine Guide](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [Runtime.version() — Java SE API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html#version())

Performance evaluation is trustworthy only when runtime, data, workload, and infrastructure are controlled. Use JMH for small measurements, load tests for full-system behavior, JFR/GC logs for root causes, and save complete metadata so measurements can be reproduced on the target JDK and deployment environment.