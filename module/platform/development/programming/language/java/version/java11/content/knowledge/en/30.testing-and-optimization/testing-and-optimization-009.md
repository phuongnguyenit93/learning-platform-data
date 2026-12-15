# Keeping Environments, Data, and Measurements Reproducible in Java 11+ Testing and Optimization

## 1. Why Is Reproducibility Needed?

A change that makes a program run faster on a developer's laptop yet slower in CI or production **is not automatically a JVM bug**. Usually there are uncontrolled variables: dataset, JDK version, caches, CPU, concurrency, GC, compiler, timezone, charset, or the measurement procedure itself.

**Reproducing an experiment** means others can tell exactly **what was tested**, **which conditions applied**, **which data was processed**, **which metric was reported**, **what calculation produced the conclusion**, and **the measurement error**.

Distinguish:

- **Functional determinism:** given the same inputs and contract, the program returns equivalent or byte-for-byte identical output as required.
- **Repeatability:** re-running under the same configuration yields consistent results within tolerance; for performance this is typically a **distribution**, not a fixed constant.
- **Reproducibility:** others can reconstruct the environment, data, and protocol and obtain verifiable results.
- **A/B comparability:** two versions differ only in the **target independent variable**, rather than changing JDK, dataset, collector, and workload simultaneously and crediting everything to the algorithm.
- **Auditability:** keeping commits, build logs, fixture SHA-256, exact commands, raw results, and outlier exclusion criteria so conclusions can be audited.

This lesson belongs to **Testing and Optimization**, applying to **Java 11** source/API baselines and current JDKs. All standalone examples were compiled with `javac --release 11`. **Use only knowledge valid today**: explicit UTF-8, injected `Clock`, seeded `Random`, data hashes, JMH, proper `nanoTime` measurement, JVM/GC control, and multi-run statistics.

> Demanding byte-for-byte identical functional output on a fixed fixture is reasonable. Demanding every benchmark run return exactly **292,200 ns** is unreasonable: schedulers, caches, frequencies, JIT, GC, and noise vary.

## 2. Define What Needs Proving Before Running

| Question | Appropriate Verification | Do Not Infer |
| --- | --- | --- |
| Does Parser B produce the same results as A? | Unit/property tests, golden fixtures, checksums | B is definitely faster |
| Is a calculation right at the expiry boundary? | `Clock.fixed`, boundary checks | Production latency is already good |
| Is a Java method faster? | JMH: warm-up, forks, multiple iterations | HTTP p99 is also faster |
| Does an end-to-end API meet its SLO? | Real load test, request latency/errors, resources | A microbenchmark proves it |
| Is GC causing spikes? | JFR/GC logs aligned against p99 timeline | GC is the sole cause |
| Can the same build reproduce the exact artifact? | Reproducible-build tooling, digests | Timings across runtimes are identical |
| Does Candidate improve by 10%? | A/B baseline, multi-trial distributions, variance | One 10% run is conclusive |

Before measuring, write a **hypothesis** and acceptance rule. For example: "On 100,000 JSON records with identical input hash, candidate B reduces median parse time by at least 10% across three JVM forks, without raising RSS over 15% or altering output." This figure is **a hypothetical target**, not real benchmark data.

Skipping correctness checks to "measure quickly first" is dangerous: B might look faster because it skips validation, reorders records, truncates data, or processes fewer records.

## 3. Matrix of Variables to Record

| Layer | Values to Know | Risk When Different |
| --- | --- | --- |
| Source | Git commit, dirty tree, generated code | Actually running different code |
| JDK | vendor, version/update/build, JVM implementation | Different JIT, GC, stdlib, tzdb |
| Build | Maven/Gradle wrapper, plugins, dependency lock | Dependencies drift by date |
| OS/CPU | OS/kernel, CPU architecture/model, core count | Different timers, CPUs, and schedulers |
| Container | Image digest, cgroup CPU/RAM quota, throttling | Different CPU/RSS and GC behavior |
| JVM | `-Xms`, `-Xmx`, GC, `-XX`, `-D` options | Different allocation/GC/latency |
| Input | Seed, dataset version/hash, schema, distribution | Workloads no longer equivalent |
| Locale/TZ | Locale, `ZoneId`, charset, tzdb | Different dates, decimal points, sorting |
| File system | Working directory, line endings, page cache | Different data and I/O latency |
| Concurrency | Thread count, task ordering, queue/backpressure | Different interleavings and contention |
| Test protocol | Warm-up, repetitions, forks, run order | JIT state and noise bias |
| Instrumentation | Logging, JFR, profiler, tracing agent | Different overhead |
| Metrics | Sample count, histogram/quantile algorithm | p99 definitions do not match |

Not everything must be **strictly identical** when the variable under study is the JDK or GC collector itself. **Explicitly identify the independent variable**, keep the remaining variables reasonably uniform, and note any uncontrollable conditions.

## 4. Save a Manifest for Every Experiment

A structured description helps others reconstruct the experiment:

```yaml
experiment_id: parser-comparison-2026-11-07
question: "Does B reduce p99 parse latency over A?"
source:
  git_commit: "<actual hash>"
  working_tree: clean
build:
  source_release: 11
  toolchain: "<vendor JDK version/build>"
  dependency_lock: "<actual file or digest>"
runtime:
  java_version: "<actual version>"
  image_digest: "<OCI digest if containerized>"
  jvm_args: ["-Xms512m", "-Xmx2g", "-XX:+UseG1GC"]
host:
  os_arch: "<actual OS/architecture>"
  cpu_limit: "<actual CPU quota>"
  memory_limit: "<actual limit>"
data:
  schema_version: 1
  seed: 20261107
  records: 100000
  charset: UTF-8
  newline: LF
  sha256: "<hash computed after generating fixture>"
measurement:
  mode: "JMH / end-to-end (pick one, unambiguously)"
  warmup: "<duration and iteration count>"
  forks: "<number of JVM processes>"
  trials: "<number of independent runs>"
  metric: "<p99, throughput, avg ns/op...>"
  rule: "<pre-registered acceptance rule>"
artifacts:
  results: "<raw results path>"
  gc_logs: "<path if present>"
  notes: "<known sources of noise>"
```

This is a **YAML reporting template**, not a file Java reads automatically. Replace `<...>` placeholders with **actually observed values**. **Never** store secrets (passwords, access tokens, API keys) in manifests or public files.

At minimum record: source commit, JDK/build, VM flags, dataset hash/seed, exact commands, protocol, raw results, measurement window, errors/timeouts, and assumptions.

## 5. Locking JDK/Toolchain and Dependencies Properly

### 5.1. `--release 11` Is Essential When Java 11 Is the Baseline

```bash
javac --release 11 Example.java
```

Per Oracle `javac`, `--release 11` enforces Java 11 language rules, class file target, and **public JDK API surface**. Passing only `-source 11 -target 11` on a newer JDK compiler **does not prevent** accidentally calling post-Java-11 APIs.

**Do not confuse compile target with runtime:** classes compiled with `--release 11` still run on JDK 17/21/25/27. Garbage collectors, JIT, default charsets, CPU detection, and runtime implementations are governed by **the actual JDK running the process**.

### 5.2. "Java 11" Alone Is Insufficient to Identify the Runtime

Two JDK 11 builds across vendors or update releases can differ in backported fixes, TLS, time zone data, native libraries, or ergonomics. Record vendor, feature/update/build, architecture, and JVM implementation; when benchmarking algorithms A vs. B, pin the actual runtime JDK.

### 5.3. Build Reproducibility Differs from Test Reproducibility

- Pin dependencies, plugin versions, and toolchains.
- Use Maven/Gradle Wrappers and versioned configurations.
- Enable dependency locking/verification if supported by the build tool.
- Record source digests and artifact digests; avoid floating `latest` tags.
- Never equate a tag like `latest` with an **immutable OCI digest**.
- For bit-for-bit reproducible JARs, also control file timestamps, entry ordering, generated UUIDs, build timestamps, and other metadata.

Bit-for-bit identical builds **do not guarantee identical performance** across two CPU hosts.

## 6. Generating Reproducible Fixtures from a Seed

`java.util.Random` in Java 11 is a pseudo-random generator with a specified algorithm. Per the Javadoc, two instances created with the same seed and invoked with **the exact same sequence of method calls** yield the exact same sequence.

```java
Random r = new Random(20261107L);
int value = r.nextInt(1000);
```

This does NOT mean:

- A fixed seed controls thread scheduling order across multiple threads.
- Every custom RNG library or version shares the same algorithm.
- `ThreadLocalRandom` can take a fixed seed like `Random`.
- `SecureRandom` should use fixed seeds for security tokens/keys.
- Generated data **matches production** merely because it has a hash and seed.

For fixtures, also log generation algorithm, call sequence, generator code version, size, schema, distribution, and **SHA-256 of bytes**.

### Control Data Distributions

Two datasets with 100,000 rows can behave completely differently:

- 80% small records vs. uniform sizes.
- Heavy duplicate keys vs. unique keys.
- Null percentages.
- Sorted keys vs. random order.
- Cache hit rates and locality.
- Unicode/non-ASCII and abnormal values.
- Payload compression ratios.

A parser or cache can flip performance rankings when data distributions shift. Thus "same record count" is insufficient for benchmark comparisons.

## 7. Complete Java 11 Demo: UTF-8 + Seed + SHA-256 Fixture

The program below **needs no network or external libraries**, generating eight CSV records from a fixed seed into a dedicated temp file with SHA-256, Unicode-safe UTF-8, `Locale.ROOT` numeric formatting, and UTC timestamps.

**Filename:** `ReproFixtureDemo.java`.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Arrays;
import java.util.Locale;
import java.util.Random;

public final class ReproFixtureDemo {
    private static byte[] fixture(long seed) {
        Random random = new Random(seed);
        StringBuilder csv = new StringBuilder("id,value\n");

        for (int id = 1; id <= 8; id++) {
            csv.append(id).append(',')
               .append(random.nextInt(1000)).append('\n');
        }
        return csv.toString().getBytes(StandardCharsets.UTF_8);
    }

    private static String sha256(byte[] bytes) throws Exception {
        byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(bytes);

        char[] digits = "0123456789abcdef".toCharArray();
        char[] hex = new char[hash.length * 2];

        for (int i = 0; i < hash.length; i++) {
            int value = hash[i] & 0xff;
            hex[i * 2] = digits[value >>> 4];
            hex[i * 2 + 1] = digits[value & 15];
        }
        return new String(hex);
    }

    public static void main(String[] args) throws Exception {
        long seed = 20261107L;
        byte[] first = fixture(seed);
        byte[] again = fixture(seed);
        byte[] changed = fixture(seed + 1);

        Path directory =
                Files.createTempDirectory("repro-fixture-");
        Path file = directory.resolve("fixture.csv");

        try {
            Files.write(file, first, StandardOpenOption.CREATE_NEW);

            System.out.println("sameSeedEqual=" +
                    Arrays.equals(first, again));
            System.out.println("differentSeedDifferent=" +
                    !Arrays.equals(first, changed));
            System.out.println("recordCount=" +
                    (Files.readAllLines(file,
                            StandardCharsets.UTF_8).size() - 1));
            System.out.println("readbackIdentical=" +
                    Arrays.equals(first, Files.readAllBytes(file)));
            System.out.println("fixtureSha256=" + sha256(first));
            System.out.println("numeric=" +
                    String.format(Locale.ROOT, "%.2f", 12.5));

            Instant instant =
                    Instant.parse("2026-11-07T10:15:30Z");
            System.out.println("timestamp=" +
                    DateTimeFormatter.ISO_INSTANT
                            .withZone(ZoneOffset.UTC)
                            .format(instant));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
    }
}
```

Compile and run:

```bash
javac --release 11 ReproFixtureDemo.java
java ReproFixtureDemo
```

**Verified stdout on JDK 24.0.2, compiled with `--release 11`:**

```text
sameSeedEqual=true
differentSeedDifferent=true
recordCount=8
readbackIdentical=true
fixtureSha256=4adc1819d08de95e2c733b9a49dd64e6cfc6b27afdeabe33367ea1b1e9beb33b
numeric=12.50
timestamp=2026-11-07T10:15:30Z
```

Re-run under two JVM environments:

```text
Run A: -Duser.language=fr -Duser.country=FR -Duser.timezone=Asia/Tokyo
Run B: -Duser.language=vi -Duser.country=VN -Duser.timezone=UTC
```

**Both runs produced identical output**, because file format, seed, UTC, and Locale are explicitly specified.

### Why Choose LF Explicitly?

Using `System.lineSeparator()` writes `\r\n` on Windows and `\n` on Unix. The text looks identical yet hashes differ. A fixture verified by checksum must specify line endings, encoding, BOM/Unicode normalization, and trailing newlines.

### Why Avoid the Default Charset?

`new String(bytes)` and `text.getBytes()` use the default charset. On Java 11, the default charset can vary by environment. Per **JEP 400**, starting in JDK 18 the default charset for Java SE APIs was standardized to UTF-8 (with documented compatibility properties). Using `StandardCharsets.UTF_8` explicitly guarantees control whether targeting Java 11 or newer JDKs.

**Nuance:** `Files.readString(Path)` and `Files.writeString(Path,...)` added in Java 11 **already default to UTF-8 per contract**. Do not overgeneralize that every Java 11 file API uses the OS default charset.

### Hashing Checks Bytes, Not Business Correctness

SHA-256 catches byte-level changes (record order, whitespace, charset, line endings). Yet a dataset that was **wrong from the start** still has a stable SHA-256. Verify schemas and expected answers separately.

## 8. Time: Inject `Clock` to Avoid Tests Depending on the Real Clock

### 8.1. Time Tests Should Not Wait on Wall Time

An expiry check written as:

```java
boolean expired = !Instant.now().isBefore(deadline);
```

can pass or fail near the boundary due to OS scheduling, CI delays, or when the test runs. Reading the system clock is fine in production, yet tests should inject `java.time.Clock`:

```java
static boolean expired(Instant deadline, Clock clock) {
    return !clock.instant().isBefore(deadline);
}
```

This is a snippet requiring `java.time.Clock` and `java.time.Instant`.

### 8.2. Standalone `Clock.fixed` Example

**Filename:** `FixedClockDemo.java`.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

public final class FixedClockDemo {
    public static boolean expired(
            Instant deadline, Clock clock) {
        return !clock.instant().isBefore(deadline);
    }

    public static void main(String[] args) {
        Instant deadline =
                Instant.parse("2026-11-07T10:15:30Z");

        Clock exact = Clock.fixed(deadline, ZoneOffset.UTC);
        Clock before =
                Clock.offset(exact, Duration.ofSeconds(-1));
        Clock after =
                Clock.offset(exact, Duration.ofSeconds(1));

        System.out.println(
                "beforeExpired=" + expired(deadline, before));
        System.out.println(
                "atBoundaryExpired=" + expired(deadline, exact));
        System.out.println(
                "afterExpired=" + expired(deadline, after));
        System.out.println(
                "fixedInstant=" + exact.instant());
    }
}
```

Run:

```bash
javac --release 11 FixedClockDemo.java
java FixedClockDemo
```

**Verified stdout:**

```text
beforeExpired=false
atBoundaryExpired=true
afterExpired=true
fixedInstant=2026-11-07T10:15:30Z
```

This tests the **boundary rule** cleanly: expired when `now >= deadline`. If the app defines another rule, update assertions per contract. No `Thread.sleep` or OS clock manipulation needed.

**Never** replace `Clock.fixed` by mutating global `Locale.setDefault`/`TimeZone.setDefault` across parallel tests: global state causes cross-test interference, and existing formatter/cache objects may have already captured earlier defaults.

## 9. Locale and Timezone: They Can Be Real Inputs

### 9.1. Decimal Separators

```java
String s = String.format(Locale.ROOT, "%.2f", 12.5);
// "12.50"
```

If output is a machine-readable protocol/CSV, specify the locale explicitly. If it is user-facing currency UI, the user's locale is a business input: test all supported locales rather than forcing every user onto `Locale.ROOT`.

### 9.2. Timezones and tzdb

For immutable timestamps, store `Instant`/ISO-8601 UTC. For local-time schedules, store a named `ZoneId` and test DST transitions and timezone database updates. Never conflate "10:00 AM local" with "10:00Z".

Across two JDK versions, tzdb/CLDR can alter calendar/formatting rules. A `java.time` API's `@since` does not mean time-zone rules stay frozen forever.

### 9.3. Console Encoding Differs from Files

Consoles have their own encoding/terminal behavior. To verify fixtures, hash **file bytes** directly rather than copy-pasting console output as proof of byte equality. For fixed JSON/CSV, use explicit UTF-8 and canonical formatting rules.

## 10. File Paths and Fixtures Must Not Depend on Working Directory

Code like:

```java
Path file = Path.of("test-data", "input.csv");
```

is a relative path resolved against the current working directory, which can differ across IDEs, Maven, containers, and CI.

Recommendations:

- Version fixture resources with source or track checksums.
- Give each test its own isolated temp directory cleaned up via `finally` or JUnit's temporary directory extension.
- Never overwrite production files or share a common temp file prone to races.
- If retaining artifacts on failure, write to an output directory with TTL/quotas.
- Use `try-with-resources` on streams/channels so leaked file handles do not break subsequent tests.
- Never assume identical case sensitivity, Unicode normalization, or path separators across OSes.
- File system benchmarks must state cold-cache vs. warm-cache and local disk vs. network storage.

`CREATE_NEW` in the demo prevents accidentally overwriting an existing file. `Files.readAllLines(...UTF_8)` keeps input encoding explicit, though large datasets should stream instead of loading everything into memory.

## 11. Standalone Example Recording Running JVM Metadata

The goal is recording the **actual environment** rather than hardcoding assumptions like "this machine always has eight processors". Using Java 11 APIs:

**Filename:** `EnvAuditDemo.java`.

```java
import java.lang.management.ManagementFactory;
import java.nio.charset.Charset;
import java.time.ZoneId;
import java.util.Locale;

public final class EnvAuditDemo {
    public static void main(String[] args) {
        System.out.println(
                "java.version=" +
                System.getProperty("java.version"));
        System.out.println(
                "java.vendor=" +
                System.getProperty("java.vendor"));
        System.out.println(
                "os.name=" + System.getProperty("os.name"));
        System.out.println(
                "os.arch=" + System.getProperty("os.arch"));
        System.out.println(
                "processors=" +
                Runtime.getRuntime().availableProcessors());
        System.out.println(
                "charset=" + Charset.defaultCharset().name());
        System.out.println(
                "locale=" + Locale.getDefault().toLanguageTag());
        System.out.println(
                "zone=" + ZoneId.systemDefault().getId());
        System.out.println(
                "vmArgs=" + ManagementFactory
                        .getRuntimeMXBean()
                        .getInputArguments());
    }
}
```

Compile:

```bash
javac --release 11 EnvAuditDemo.java
```

When running in **PowerShell**, quote JVM options so the shell passes arguments verbatim:

```powershell
java '-Duser.language=fr' '-Duser.country=FR' '-Duser.timezone=Asia/Tokyo' '-Dfile.encoding=UTF-8' '-XX:ActiveProcessorCount=2' EnvAuditDemo
```

**Observed output verified on Azul JDK 24.0.2 / Windows 11:**

```text
java.version=24.0.2
java.vendor=Azul Systems, Inc.
os.name=Windows 11
os.arch=amd64
processors=2
charset=UTF-8
locale=fr-FR
zone=Asia/Tokyo
vmArgs=[-Duser.language=fr, -Duser.country=FR, -Duser.timezone=Asia/Tokyo, -Dfile.encoding=UTF-8, -XX:ActiveProcessorCount=2]
```

This is **observed environment output**, not golden output for every machine. Use it to **record actual environment variables**, never asserting `os.name` or vendor must match a sample machine.

**Security warning:** `getInputArguments()` can include `-Dpassword`, tokens, or internal paths. In real products, **redact or allowlist** JVM options before writing logs/manifests; never send raw options to third parties.

**`ActiveProcessorCount=2` does not enforce a physical CPU quota.** On HotSpot it alters the processor count reported to JVM ergonomics, yet real cgroup limits, affinity, and CPU throttling still require direct measurement.

## 12. Concurrent Tests: A Fixed Seed Does Not Guarantee Execution Order

Suppose two threads read from a shared `Random(42)` instance. Calls advance the generator state sequentially, yet **which thread gets which value** depends on interleaving. Thus "same seed" alone does not guarantee each task/thread sees fixed inputs.

### Ways to Improve

- Seed by **logical task ID**, not native thread ID:
  
  ```java
  static Random randomForCase(long caseId) {
      return new Random(20261107L ^ (caseId * 1000003L));
  }
  ```
  
  This is a **method snippet**, not a full class. When tasks carry logical IDs, inputs become independent of thread scheduling.

- Use `CountDownLatch`, `CyclicBarrier`, or `Future` to coordinate phases instead of `Thread.sleep(500)` hoping races stay away.
- Do not group datasets by `HashMap` iteration order when deterministic ordering is required: sort explicitly or use `LinkedHashMap` with controlled insertion order.
- With `Collections.shuffle`, pass `Random(seed)` and an input list in a **fixed initial order**.
- Use concurrency tests to verify **invariants** and race freedom rather than asserting a non-contract interleaving.

**Never** force `SecureRandom` onto a public seed to make session token generation "reproducible". Data fixtures and cryptographic security are distinct goals.

## 13. Measuring Elapsed Time Correctly with `System.nanoTime()`

`System.nanoTime()` is a high-resolution elapsed-time source with an **arbitrary JVM origin**. It is **not a Unix timestamp**. The Javadoc notes that nanosecond units **do not guarantee** one-nanosecond timer resolution.

Proper usage:

```java
long start = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - start;
```

`doWork()` is an application-defined method (snippet). Subtract two readings within the same JVM to measure duration.

Do not do this:

```java
long timestamp = System.nanoTime(); // Not epoch nanos.
```

For timeouts, write:

```java
if (System.nanoTime() - started >= timeoutNanos) {
    // Timeout.
}
```

instead of comparing against `started + timeoutNanos`, which can overflow. `System.currentTimeMillis()` reports wall-clock milliseconds and can jump when adjusted; it should not be the primary microbenchmark timer.

### One Accurate Timing Reading Is Still Not a Benchmark

Computing `elapsedNanos` does not isolate:

- JIT compilation and inlining;
- dead-code elimination/constant folding;
- classloading/startup;
- GC/CPU scheduling;
- OS page cache;
- measurement overhead;
- CPU frequency and thermal throttling;
- benchmarks discarding output or doing unequal work.

## 14. Java 11 Demo: Timing Smoke Test with Correctness Verification

**Filename:** `TimingSmokeDemo.java`.

```java
public final class TimingSmokeDemo {
    private static volatile long sink;

    private static long sumSquares(int limit) {
        long sum = 0;
        for (int i = 1; i <= limit; i++) {
            sum += (long) i * i;
        }
        return sum;
    }

    public static void main(String[] args) {
        for (int i = 0; i < 4000; i++) {
            sink = sumSquares(1000 + i % 64);
        }

        long start = System.nanoTime();
        long checksum = 0;
        for (int i = 0; i < 1000; i++) {
            checksum ^= sumSquares(1000 + i % 64);
        }
        long elapsedNanos = System.nanoTime() - start;
        sink = checksum;

        System.out.println("referenceCorrect=" +
                (sumSquares(1000) == 333833500L));
        System.out.println("elapsedPositive=" +
                (elapsedNanos > 0));
        System.out.println("checksum=" + checksum);
        System.out.println("elapsedNanos=" + elapsedNanos);
    }
}
```

Run:

```bash
javac --release 11 TimingSmokeDemo.java
java TimingSmokeDemo
```

**Observed run output:**

```text
referenceCorrect=true
elapsedPositive=true
checksum=6593356
elapsedNanos=292200
```

**The first three lines reflect fixture logic and timing sanity; the last line varies across runs.** Never quote `292200` to claim "each run takes exactly 292,200 ns".

This is only a **smoke test**, lacking multiple JVM forks, A/B comparisons, distributions, or confidence intervals. `volatile sink` creates an observable side effect, yet does not replace a properly designed benchmark harness.

## 15. Using OpenJDK JMH for Serious Microbenchmarks

**JMH (Java Microbenchmark Harness)** is the OpenJDK-maintained tool for benchmarking JVM methods/operations. The official project recommends a dedicated JMH project, properly configured annotation processing, and studying JMH Samples before publishing results.

JMH provides:

- `@Benchmark`: measured code region.
- `@State`/`@Setup`: fixture data and lifecycle.
- Warm-up iterations and measurement iterations.
- JVM forks (independent processes).
- `@Param`: controlled dataset sizes.
- Throughput/average time/sample time/single-shot modes.
- `Blackhole` or return values to mitigate dead-code elimination.
- JSON/CSV export for scriptable post-processing.

### Seeded Fixture Benchmark Template

**This is a JMH class, not standalone Java SE code.** It requires JMH dependencies and annotation processor setup; it cannot compile with a bare JDK alone.

```java
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 10, time = 1)
@Fork(3)
public class SumBenchmark {
    @Param({"256", "8192"})
    public int size;

    private int[] data;

    @Setup(Level.Trial)
    public void setup() {
        Random random = new Random(20261107L);
        data = new int[size];
        for (int i = 0; i < data.length; i++) {
            data[i] = random.nextInt(1000);
        }
    }

    @Benchmark
    public long sumArray() {
        long sum = 0;
        for (int value : data) {
            sum += value;
        }
        return sum;
    }
}
```

**Design explanation:**

- Data is generated in `@Setup(Level.Trial)`, so the benchmark **excludes fixture creation cost**. If the question includes array allocation cost, move allocation inside the benchmarked method—those are two distinct questions.
- `@State(Scope.Thread)` avoids unintended shared mutable fixtures in concurrent benchmarks.
- `@Fork(3)` spawns three JVM forks, reducing sensitivity to a single process's JIT/heap history.
- `@Warmup`/`@Measurement` configure sample iterations. No single iteration count always suffices; confirm stabilization empirically.
- The benchmark method returns `long` so JMH consumes the result.
- `Random(seed)` builds a deterministic dataset; to test varied distributions, add parameters/generators while recording seeds/contracts.

In a Maven project created from the official JMH archetype, the typical workflow is:

```bash
mvn -B -DskipTests package
java -jar target/benchmarks.jar -f 3 -wi 5 -i 10 -w 1s -r 1s -rf json -rff results.json
```

These commands are **illustrative**—not a claim that any regular Java Maven project produces `target/benchmarks.jar`. Pick a **verified JMH version**, pin it, configure annotation processing properly, and run `java -jar target/benchmarks.jar -h` to inspect exact CLI flags.

**JMH cannot rescue a flawed benchmark design**: if the candidate drops work, uses unrepresentative workloads, or runs on a different dataset size, precise JMH numbers still answer the wrong question.

## 16. Benchmarking Real Services Requires End-to-End Load Tests

JMH measures methods/operations within the JVM. In HTTP/DB services, latency also depends on:

- DNS/network/TLS;
- connection pools;
- request queues/thread pools;
- serialization/deserialization;
- database queries/indexes;
- disk I/O;
- locks/contention;
- GC/JIT;
- the load generator itself.

When the goal is **API response time p99**, run load tests with a known traffic profile and observe end-to-end latency, throughput, errors/timeouts, CPU/RSS/GC together.

### Open-Loop vs. Closed-Loop

- **Closed-loop:** clients wait for a response before sending the next request. When the server slows down, clients throttle offered load, potentially masking tail latency under overload.
- **Open-loop:** arrival rates are scheduled independently of response completion, exposing queueing behavior under realistic arrival pressure.

Pick the model matching real traffic—neither is universally right. **Coordinated omission** is the risk of failing to account for delays experienced by requests that would have arrived while the system was stalled.

### Database Workloads Must Have Controlled State

When benchmarking DB-backed endpoints:

- Schema/migration versions and indexes.
- Row counts, distributions, and skew.
- Query plans and table statistics.
- Warm vs. cold cache and transaction states.
- Connection pool sizing and concurrency.
- Background jobs and replication lag.
- Data reset strategy between runs.

Run B hitting a warm DB cache while Run A hits a cold cache does not prove B's code is faster.

## 17. Warm-Up, Forks, and A/B Run Order

The **JIT compiler** needs execution profiles; applications need class loading and cache warming. Measuring the first requests reflects startup mostly. Yet no universal warm-up count fits all apps: choose based on workload state and stabilization metrics.

**A JVM process carries state**: code cache, heap, JIT profiles, static caches. Measuring candidate A followed immediately by B in the same JVM can introduce carry-over effects. For microbenchmarks, JMH forks mitigate this. For end-to-end services, plan clean restarts/resets.

### Run Order Can Introduce Bias

Always running A before B lets thermal warming, CPU throttling, or OS page cache shift between runs. Prefer designs like:

```text
Trial 1: A -> B
Trial 2: B -> A
Trial 3: A -> B
Trial 4: B -> A
```

When randomizing run order, log the seed and order plan. Avoid treating a single A/B pair of runs as sufficient evidence for small improvements.

### Keep Logging/Profiling Uniform

Enabling JFR or `-Xlog:gc*` on candidate A while disabling it on B creates asymmetric instrumentation overhead. Compare at equal instrumentation levels, or run a **separate** profiling pass for root-cause analysis.

## 18. How Much to Measure and Which Percentiles to Report?

For latency:

- **p50:** median.
- **p95/p99/p99.9:** distribution tail.
- **Mean:** heavily skewed by outliers.
- **Max:** highly sensitive to sample count and run duration.
- **Throughput:** work completed per unit time; specify whether errored requests are included.
- **RSS/CPU/GC:** reveals resource trade-offs.

Never average per-worker p99 values and call it the **overall request** p99; merge raw samples or proper histograms instead.

### Sample Size for p99.9

With just 100 requests, p99.9 lacks statistical reliability for decisions; collect far more observations over a representative duration. Histogram bucket widths, coordinated omission, retries, and timeouts all affect quantile reporting.

### Benchmark Claims Must Include Variance

A calculation like:

```text
A mean = 20 ms, B mean = 18 ms
relative latency reduction = (20 - 18) / 20 = 10%
```

is **arithmetically accurate** yet proves nothing stable if run-to-run noise is ±15%. Report trial counts, dispersion, uncertainty, and practical significance relative to SLOs. Never discard "outliers" simply because they look ugly; define outlier exclusion rules upfront.

**Do not treat a single p-value as a guarantee.** Repeated runs can still share host, cache, or traffic dependencies, and multiple comparisons distort interpretation.

## 19. Using JFR/GC Logs to Explain, Not Replace Application Metrics

Java 11 includes `jdk.jfr.Recording` and GC/allocation/thread events for JVM diagnostics. However, **not every JDK 25 JFR event exists in Java 11**; check event types and settings on the target runtime.

HotSpot GC logs:

```bash
java -Xms512m -Xmx2g -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
```

This command uses a single line independent of shell line-continuation quirks and needs file write permission. Log formats evolve across JDKs, so keep parsers aligned. Depending on workload, GC logs/JFR explain pause spikes, allocation pressure, or heap retention, yet do not replace response-time histograms.

Keep constant:

- GC collector/config when comparing **code**.
- `-Xms/-Xmx` and container memory.
- CPU quotas/available processors.
- JFR recording settings.
- Log levels and exporters.
- Warm-up and measurement durations.

**Never** invoke `System.gc()` before every operation to "make measurements clean": it is only a hint, perturbs behavior, and may not even trigger the expected collection.

## 20. CI: Deterministic Gates Differ from Performance Alarms

### Deterministic Hard Gates

Well suited for continuous runs:

- `javac --release 11` or builds enforcing target API compliance.
- Unit/integration tests with seeded fixtures.
- Golden file checksums.
- Fixed clocks, charsets, locales, and explicit timezones.
- API contract/edge cases.
- Dependency integrity and reproducible data generation.
- Avoiding uncontrolled external services unless specifically testing integration.

### Performance Gates

Shared CI runners suffer noisy neighbors and CPU throttling. A 1% ns/op uptick in one run is not necessarily a regression. Separate performance checks onto dedicated runners/benchmark labs requiring:

- sufficient trials and forks;
- baseline history;
- variance thresholds/confirmation re-runs;
- raw result artifacts;
- alerts only when exceeding the noise budget;
- dedicated service load tests when needed.

**Performance regression tests do not require an unrealistic "0% variance threshold"**; instead use statistical methodology and clear SLO budgets.

### Artifact Retention

Archive source commit, exact commands, wrapper/lock files, fixture hashes, raw CSV/JSON results, GC logs/JFR traces, plots generated from raw data, and notes. **JFR/heap dumps/VM args can hold sensitive data**: enforce access controls, scrub credentials, and apply TTLs.

## 21. Common Situations That Break Reproducibility

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| CSV differs between Windows/Linux | CRLF/LF or charset | Explicit UTF-8 + LF |
| Expiry tests flake near midnight/DST | Environment clock/zone | Explicit `Clock.fixed`/`ZoneId` |
| Hash changes with same seed | Different input order/call sequence | Sort, pin generator version, log seed |
| Threads A and B get different random values | Scheduling interleaving | Seed per logical task, not shared stream |
| CI pulls newer dependency | Floating version/cache | Pin and verify artifacts |
| Test reads wrong file | Relative working directory | Explicit test root directory |
| Benchmark runs suspiciously fast | JIT eliminated dead work / constant folding | JMH, consume outputs, realistic data |
| Benchmark latency spikes inexplicably | GC, CPU throttling, caches | Capture JVM/environment metrics |
| Run B consistently beats A due to caches | Run order bias | Reset/warm up, alternate order |
| p99 fluctuates wildly across re-runs | Too few samples/coarse histogram | More trials, sufficient samples |
| High app RAM despite small heap | Native/direct memory | Track RSS/non-heap and quotas |
| Runtime behaves differently from baseline | Compile target vs. runtime JDK mismatch | Log `java -version` of actual process |
| Tests contend on temp files | Shared path | Per-test temp directory |
| Logs differ by console language | Default locale/charset | Explicit formatting and UTF-8 |
| Concurrent test passes only with `sleep` | Races/timeouts | Synchronization + invariants |
| Pretty latency yet errors climbed | Measuring only successful requests | Report errors/timeouts with throughput |
| Higher CPU when profiler is on | Asymmetric instrumentation | Match settings or separate profiling pass |

### Why Increasing `sleep` Does Not Fix Flaky Concurrency Tests

`Thread.sleep(2000)` never guarantees Thread B is ready or finished under CI overload. Use `CountDownLatch`, `Future.get(timeout)`, barriers, and contract-driven event loops. For async timeouts, test boundaries via clock/executor controls instead of endlessly lengthening sleeps.

## 22. Step-by-Step Reproducible A/B Process

1. **Hypothesis:** define the question and practical acceptance threshold.
2. **Correctness contract:** ensure outputs, exceptions, ordering, mutability, and Unicode match where required.
3. **Source:** pin commit, clean working tree, locked dependencies.
4. **Runtime:** pin JDK vendor/build, image digest, and GC/JVM flags.
5. **Data:** generator code + seed, schema, distribution, size, and SHA-256.
6. **Environment:** CPU/OS/container limits, charset, locale, zone, and file system state.
7. **Measurement protocol:** pick JMH or load test, warm-up, forks/trials, operation boundary.
8. **Verify correctness first:** contract tests must pass.
9. **Run A/B:** multiple trials, alternating or logged randomized order.
10. **Collect metrics:** raw latency/throughput, CPU/RSS/GC/errors.
11. **Analyze statistics:** medians/quantiles/variability, no cherry-picking.
12. **Conclude:** state proven scope, resource trade-offs, and limitations; archive artifacts for re-runs.

Proper conclusion template:

```text
On runtime <vendor/version/build>, source <commit>,
dataset SHA-256 <hash>, traffic <profile>, resource budget
<CPU/RAM>, with protocol <warmup/forks/trials>,
candidate B improved <metric> by ~<value> over baseline A,
variability <interval>. Correctness tests passed.
Results remain unverified on <unmeasured workloads>.
```

Angle brackets `<...>` are **report template placeholders** to fill with real numbers and sources. Never present hypothetical templates as actual benchmark data.

## 23. 25 Self-Practice Questions with Answers

**1. Unit tests expect exact outputs; should benchmarks expect exact nanoseconds every run?**

No. Functional output can be deterministic; timings form a noisy distribution.

**2. Is recording "Java 11" enough to specify the runtime?**

No. You also need vendor/update/build, JVM/architecture, and flags.

**3. Are identical source and seed enough?**

No. Data generation call order, locale/TZ, dependencies, scheduling, platform, and I/O can still vary.

**4. Is `Random(42)` safe for generating security tokens?**

No. It is a reproducible PRNG, not a cryptographic secret source.

**5. If two threads share one seeded `Random`, does each thread get the same values every run?**

No; call assignment across threads depends on scheduling.

**6. Why are fixture SHA-256 hashes useful?**

They catch byte-level differences, though they do not replace correctness or representativeness checks.

**7. Why should Java 11 declare charsets explicitly?**

The default charset can depend on OS/locale. JEP 400 changed defaults to UTF-8 in JDK 18; explicit charsets prevent drift.

**8. Which charset does `Files.readString(Path)` default to in Java 11?**

UTF-8 per API contract, even when the JVM's default charset differs.

**9. Why use `Locale.ROOT` for numeric CSV formatting?**

It keeps decimal points and protocol formatting independent of user locales.

**10. Why do local date/time tests easily flake?**

They depend on system clocks, zones, DST, and run timing; inject `Clock` and test boundary inputs.

**11. Is `System.nanoTime()` a Unix timestamp?**

No; only subtract two readings within the same JVM to measure elapsed time.

**12. Why does `nanoTime` not guarantee 1-nanosecond accuracy?**

Nanosecond units differ from the underlying hardware/OS timer's actual resolution and accuracy.

**13. How is `--release 11` better than `-source 11 -target 11`?**

It checks Java 11's public platform API surface, not just language syntax and bytecode target.

**14. Does compiling with `--release 11` on JDK 24 prove Java 11 runtime compatibility?**

No; test directly on your oldest supported Java 11 runtime and dependencies.

**15. When should you use JMH?**

When microbenchmarking JVM operations needing warm-up, forks, state lifecycle, and a generated harness.

**16. Does JMH guarantee two benchmarks do equivalent work?**

No; the author must verify equivalent work and realistic data.

**17. Why put setup outside `@Benchmark`?**

To exclude fixture initialization cost when measuring only the operation cost.

**18. What does `@Fork(3)` accomplish?**

Reduces sensitivity to one JVM's JIT/heap history by running more independent processes.

**19. Can service p99 be inferred from JMH ns/op?**

No; services also incur queues, network, DB, locks, errors, and concurrency.

**20. Should global p99 be computed by averaging the p99s of 5 workers?**

No. Combine raw samples or histograms properly.

**21. Why alternate A/B run order?**

To reduce bias from time, CPU thermals, shared caches, and background activity.

**22. Does `-XX:ActiveProcessorCount=2` guarantee 2 physical CPU cores for the test?**

No; host quotas, affinity, throttling, and noisy neighbors still apply.

**23. Does calling `System.gc()` before every run make GC/memory strictly stable?**

No; it may not trigger GC as hoped and distorts realistic workload state.

**24. Can multi-threaded flaky tests be solved reliably by sleeping longer?**

Not reliably. Use coordination primitives/contract invariants and test races directly.

**25. What makes a performance report credible?**

Baseline/candidate, commit/JDK/toolchain, fixture hash, workload, warm-up/forks/trials, raw results, distributions, uncertainty, resource trade-offs, correctness, and explicit scope limits.

## 24. Official, Currently Applicable Technical Sources

- [Oracle Java SE 11 — `Random`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Random.html): seed and specified pseudo-random algorithm.
- [Oracle Java SE 11 — `SplittableRandom`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/SplittableRandom.html): seeded sequences and splitting.
- [Oracle Java SE 11 — `Clock`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/time/Clock.html): `fixed`, `offset`, and `systemUTC`.
- [Oracle Java SE 11 — `System.nanoTime`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/System.html): elapsed-time source, arbitrary origin, resolution, and overflow.
- [Oracle Java SE 11 — `Files`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): UTF-8 text read/write, file resource handling.
- [Oracle Java SE 11 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html): UTF-8.
- [Oracle Java SE 11 — `Locale`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Locale.html): locale-sensitive APIs.
- [Oracle Java SE 11 — `ZoneId`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/time/ZoneId.html): timezone data.
- [Oracle Java SE 11 — `MessageDigest`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/security/MessageDigest.html): SHA-256.
- [Oracle Java SE 11 — `RuntimeMXBean`](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/RuntimeMXBean.html): Java process arguments.
- [Oracle JDK 25 — `javac`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release` and Java platform API.
- [OpenJDK JEP 247 — Compile for Older Platform Versions](https://openjdk.org/jeps/247): rationale behind the compiler release flag.
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset since Java 18.
- [Oracle JDK 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/migrating-jdk-8-later-jdk-releases.html): charset/timezone/locale when upgrading JDKs.
- [OpenJDK JMH official project](https://github.com/openjdk/jmh): benchmark harness, Maven archetype, annotation processing, design.
- [OpenJDK JMH Samples](https://github.com/openjdk/jmh/tree/master/jmh-samples/src/main/java/org/openjdk/jmh/samples): forks, warm-up, Blackhole, state, and measurement modes.
- [OpenJDK JMH Blackhole sample](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_09_Blackholes.java): preventing dead-code elimination.
- [Oracle JDK 25 — `java` tool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): JVM flags/unified logging.
- [Oracle Java SE 11 — `Recording`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): JFR events/profiling and lifecycle.

**Summary:** Lock source/toolchain, fixtures/seeds/hashes, and contextual inputs (UTF-8, Locale, timezone, working directory, `Clock`) so **correctness tests** remain reproducible. For **performance measurements**, require warm-up, forks, multiple trials, controlled A/B comparisons, and variance analysis; JMH suits microbenchmarks while load testing suits end-to-end systems. Always preserve raw results, JVM flags, and environment details so others can verify findings rather than publishing a single pretty number.