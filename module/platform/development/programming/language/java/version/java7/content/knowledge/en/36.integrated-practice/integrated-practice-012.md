# Recording Functional, Resource, and Performance Results in Java Practice

## 1. Objective: Not Just "It Works", But Evidence

When completing an integrated Java practice exercise, concluding "the program runs fine" is insufficient. You need **reproducible evidence** across three independent dimensions:

1. **Functional correctness:** what inputs does the program accept, what outputs does it produce, and how does it handle errors and edge cases? Do verified behaviors match acceptance criteria?
2. **Resources:** how does the program open/close files, streams, sockets, threads, and executors? How do heap, native memory, CPU, thread count, file descriptors, and GC behave? Are there signs of leaks or operational limit breaches?
3. **Performance:** under a defined workload and environment, what are processing times, latency, throughput, resource consumption, and run-to-run variance?

This lesson uses **Java 17+** and tools still supported in modern JDKs: `try-with-resources`, `java.lang.management`, **Java Flight Recorder (JFR)**, `jcmd`, **unified logging `-Xlog`**, and **JMH** when rigorous microbenchmarking is needed. It avoids obsolete logging tools and flags replaced long ago.

**Foundational principle:** measurements carry meaning only with **context, units, methodology, timestamp, and raw outputs**. Never turn a single measurement into a universal performance claim.

## 2. Before Running: Defining Criteria and Test Configuration

A minimal test record must answer:

| Group | Specifics to record | Example record |
| --- | --- | --- |
| Run identity | App version, commit/build, compile command, config | Java 17 bytecode (`javac --release 17`), main class name |
| JVM | Vendor, version, VM, heap and GC flags | Save `java -version` output, JVM flags |
| Host/runtime | OS/architecture, CPU/vCPU, RAM, container limits, filesystem | Linux x64, 4 vCPU, 8 GiB, container limits if any |
| Workload | Inputs, file sizes, concurrency, request counts, duration | 10,000 ops/trial, 3 warmups and 5 measured runs |
| Functionality | Expected, actual, PASS/FAIL counts, boundary inputs, exit codes | Never just write "OK"; save assertions and failure details |
| Resources | Closable objects, heap, native memory, threads, handles, CPU/GC | Separate "stream closed cleanly" from "no memory leak" |
| Performance | Duration, latency percentiles, throughput, variance, units | ms, ops/s, req/s, MiB; sample count and aggregation method |
| Evaluation | Pass/fail thresholds, baseline, variance, acceptance rules | Thresholds derived from system requirements, never fabricated SLAs |
| Evidence | Standard logs, JFR, GC logs, test reports, timestamps | Tie every claim to exact files/outputs and run ID |

**Acceptance criteria** must be written before measuring: e.g., the task requires normalized output and **never dropping I/O errors**, while resource/latency budgets come from product requirements or verified baselines. Never invent an arbitrary rule like "every Java service must be under 100 ms" without a concrete workload.

Run at least two checks:
- **Smoke/functional check**: fast feedback, correctness verified on fixed data, failures clearly surfaced.
- **Resource/performance observation**: repeated under representative load, recording **actually measured** metrics while recognizing some values vary across JVMs and hosts.

## 3. Axis 1 — Recording Functional Results

A functional result should be structured as **Arrange–Act–Assert**:

1. **Arrange:** prepare input data and required state.
2. **Act:** invoke the behavior under test.
3. **Assert:** verify **expected values** and side effects; fail explicitly on mismatch rather than merely printing a notice.

Relevant case categories:
- **Happy path:** valid inputs produce expected output.
- **Boundary:** empty input, min/max sizes, Unicode characters, final line without trailing newline.
- **Failure path:** read errors, permission denied, timeouts, malformed data.
- **Recovery/cleanup:** resources still release if mid-operation throws an exception.
- **Determinism:** identical inputs under identical conditions yield identical functional results regardless of JIT/GC.

You can use **JUnit Jupiter (JUnit 5)** if your project already has a test framework and CI; for the standalone practice below, a self-written assertion helper compiles and runs on JDK 17 with **zero dependencies**. Self-written assertions fit small demonstrations, not replacing dedicated project test suites.

**Never count printed `PASS` lines as coverage.** Two passing checks may leave hundreds of edge cases untested. Explicitly document covered and missing cases.

## 4. Axis 2 — Recording Resource Usage and Release

### 4.1. Lifecycle-bound resources must be closed

Objects commonly requiring explicit lifecycle management: `InputStream`, `OutputStream`, `BufferedReader`, `FileChannel`, `ZipFile`, sockets, `WatchService`, `ExecutorService`, and database connections. For `AutoCloseable`/`Closeable` objects, prefer **try-with-resources** when the method owns the resource.

```java
try (InputStream input = Files.newInputStream(path)) {
    // Read / process data.
} // Auto-closes even if body throws IOException.
```

The above is a **snippet**, not a standalone runnable program. In project APIs, clearly specify **who owns the stream**: does a method accepting `InputStream` close it or leave management to the caller? Never silently close a caller-owned resource unless the API contract specifies it.

A test proving "stream closed" is evidence of **one cleanup path**, **not proof the entire application is leak-free**. Tests must cover both normal and exception paths.

### 4.2. Heap, threads, native memory, and handles are distinct

| Metric | Supported observation methods | Do not conclude |
| --- | --- | --- |
| Heap used/committed/max | `MemoryMXBean`, JFR/GC logs, `jcmd <pid> GC.heap_info` | Higher heap used at one instant **does not prove** a leak |
| Live thread count | `ThreadMXBean.getThreadCount()`, `jcmd <pid> Thread.print`, JFR | A single thread-count snapshot does not diagnose deadlocks or leaks |
| CPU, allocations, GC pauses | JFR, GC unified logging, JVM metrics | One fast function call does not equal service p99 latency |
| HotSpot native memory | `-XX:NativeMemoryTracking=summary` and `jcmd <pid> VM.native_memory summary` | NMT **does not cover all native allocations** from third-party libraries |
| File descriptors/handles | OS tools, handle count / process metrics | No single core portable JVM metric covers all OSes |
| Closed resources | Tests with `CloseProbe`, lifecycle logs | Closing two streams cleanly does not prove all error paths are clean |

To detect real leaks, run repeated workloads long enough, compare **across equivalent GC cycles**, inspect retained objects/heap dumps (when appropriate), track native memory and thread/handle trends, and pinpoint causes with a profiler. Never force `System.gc()` to "tidy up numbers" in regular benchmarks: it alters workload behavior and undermines valid comparisons.

## 5. Axis 3 — Recording Reproducible Performance

### Time, throughput, and latency

- **Elapsed time:** duration between two points, using `System.nanoTime()` for intra-process *durations*. Never use `System.currentTimeMillis()` for benchmark timing because wall-clock time can jump.
- **Throughput:** completed operations per second (`ops/s`, `req/s`), explicitly defining what one *operation* means.
- **Latency:** completion time per request/operation; report median, p95, p99 with enough samples computed over an appropriate distribution. **Never derive p99 from 5 batch durations**.
- **CPU/GC/resource cost:** higher ops/s achieved by consuming excessive CPU or heap may violate real budgets.
- **Warm-up and steady state:** early runs can reflect class loading, JIT compilation, caches, GC, and connection setup. Document warmup steps and measurement windows.

Keep runs consistent: JVM flags, datasets, concurrency, CPU limits, host load/thermals, I/O, and deployment setup. When results fluctuate, repeat across independent **process forks**; report variance instead of cherry-picking the fastest run.

**Note:** HotSpot microbenchmarks are easily skewed by **dead-code elimination, constant folding, loop optimizations, and JIT profiling**. Use **JMH (Java Microbenchmark Harness)** for serious method-level benchmarking with proper warmup, measurement, forks, state, and `Blackhole`. Self-timed `nanoTime` loops in the example below are **data-recording/observation exercises**, not rigorous benchmarks for production performance claims.

## 6. Java 17+ Example: Recording Functionality, Resource Closure, and Actual Metrics

`EvidenceDemo` performs a word-count task (zero external dependencies) with two modes:

- `--check`: verifies word-count accuracy on sample and empty inputs, then verifies stream closure on both success and read throwing `IOException`. Inputs and outputs are deterministic.
- `--measure`: runs 3 warmup rounds and 5 measured rounds, each running 10,000 word counts; prints median/min/max of **total batch duration per round**, estimated ops/s, and heap/thread snapshots. Timings and memory figures **depend on environment**.

Create UTF-8 file **`EvidenceDemo.java`**:

```java
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public class EvidenceDemo {
    private static final byte[] SAMPLE =
            "Java java\nNIO JFR\n".getBytes(StandardCharsets.UTF_8);
    private static volatile long checksum;

    static Map<String, Long> countWords(InputStream source) throws IOException {
        Map<String, Long> counts = new TreeMap<>();
        // This method takes ownership of source and always closes it.
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(source, StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                for (String token : line.strip().split("\\s+")) {
                    if (!token.isEmpty()) {
                        counts.merge(token.toLowerCase(Locale.ROOT), 1L, Long::sum);
                    }
                }
            }
        }
        return counts;
    }

    private static final class CloseProbe extends FilterInputStream {
        boolean closed;

        CloseProbe(InputStream source) {
            super(source);
        }

        @Override
        public void close() throws IOException {
            try {
                super.close();
            } finally {
                closed = true;
            }
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void check() throws IOException {
        Map<String, Long> expected = Map.of("java", 2L, "nio", 1L, "jfr", 1L);
        require(countWords(new ByteArrayInputStream(SAMPLE)).equals(expected),
                "Wrong word counts");
        require(countWords(new ByteArrayInputStream(new byte[0])).isEmpty(),
                "Empty input must have zero words");

        CloseProbe success = new CloseProbe(new ByteArrayInputStream(SAMPLE));
        countWords(success);
        require(success.closed, "Stream not closed on success");

        CloseProbe failure = new CloseProbe(new InputStream() {
            @Override
            public int read() throws IOException {
                throw new IOException("Simulated read failure");
            }
        });
        boolean sawFailure = false;
        try {
            countWords(failure);
        } catch (IOException expectedFailure) {
            sawFailure = true;
        }
        require(sawFailure && failure.closed, "Stream not closed on failure");

        System.out.println("FUNCTION PASS cases=2");
        System.out.println("RESOURCE PASS closedStreams=2");
    }

    private static void measure() throws IOException {
        int warmup = 3;
        int measured = 5;
        int operations = 10_000;
        long[] timesNanos = new long[measured];

        for (int round = 0; round < warmup + measured; round++) {
            long sum = 0;
            long start = System.nanoTime();
            for (int i = 0; i < operations; i++) {
                sum += countWords(new ByteArrayInputStream(SAMPLE)).get("java");
            }
            long elapsed = System.nanoTime() - start;
            checksum = sum; // Observable sink, not a JMH Blackhole replacement.
            if (round >= warmup) {
                timesNanos[round - warmup] = elapsed;
            }
        }
        Arrays.sort(timesNanos);
        double medianMs = timesNanos[measured / 2] / 1_000_000.0;
        double minMs = timesNanos[0] / 1_000_000.0;
        double maxMs = timesNanos[measured - 1] / 1_000_000.0;
        double opsPerSecond = operations * 1_000_000_000.0
                / timesNanos[measured / 2];
        long heapUsed = ManagementFactory.getMemoryMXBean()
                .getHeapMemoryUsage().getUsed();
        int threads = ManagementFactory.getThreadMXBean().getThreadCount();

        System.out.printf(Locale.ROOT,
                "BENCH runs=%d opsPerRun=%d medianMs=%.3f minMs=%.3f maxMs=%.3f opsPerSec=%.0f%n",
                measured, operations, medianMs, minMs, maxMs, opsPerSecond);
        System.out.println("CHECKSUM " + checksum);
        System.out.println("RESOURCE_SAMPLE heapUsedBytes=" + heapUsed
                + " liveThreads=" + threads);
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].equals("--check")) {
            check();
        } else if (args.length == 1 && args[0].equals("--measure")) {
            measure();
        } else {
            System.out.println("Usage: java EvidenceDemo --check|--measure");
        }
    }
}
```

### 6.1. Verifying Correctness and Cleanup

```bash
javac --release 17 -encoding UTF-8 EvidenceDemo.java
java EvidenceDemo --check
```

**Exact stdout** (compiled and run on a modern JDK):

```text
FUNCTION PASS cases=2
RESOURCE PASS closedStreams=2
```

Exact meaning:
- `FUNCTION PASS cases=2`: two assertions check the word map `{java=2, jfr=1, nio=1}` and empty input.
- `RESOURCE PASS closedStreams=2`: two `CloseProbe` instances verify the stream closed on success **and** when `read()` threw `IOException`.
- A failing assertion throws `AssertionError`, exiting the Java command unsuccessfully. Never swallow failures and print `PASS`.
- `countWords` **takes ownership of `source` and closes it**; that is this example's API contract, not a universal rule for every method accepting a stream.

Coverage remains limited: the program does not test complex Unicode, real OS files, permissions, or multithreaded throughput. Claims apply strictly to **the executed cases**.

### 6.2. Observing Machine-Dependent Measurements

```bash
java EvidenceDemo --measure
```

Output format (bracketed placeholders denote **variable values**, not promised numbers):

```text
BENCH runs=5 opsPerRun=10000 medianMs=<float> minMs=<float> maxMs=<float> opsPerSec=<int>
CHECKSUM 20000
RESOURCE_SAMPLE heapUsedBytes=<int> liveThreads=<int>
```

Placeholders above are **format descriptions**, not literal stdout strings. When run, the JVM prints real numbers. `CHECKSUM 20000` is deterministic: 2 occurrences of `java` per `countWords` call times 10,000 ops. The `volatile` field creates an observable sink, yet **cannot replace JMH `Blackhole`**.

Explaining the measurements:
1. `timesNanos` records **5 batch durations** of 10,000 ops each (not 50,000 individual per-op latencies).
2. `medianMs` is the middle value after sorting the 5 durations; `minMs/maxMs` show spread across rounds.
3. `opsPerSec` = `10000 × 1e9 / medianNanos`. This is an **estimated throughput from batch medians**, not request p95/p99.
4. `heapUsedBytes` comes from `MemoryMXBean` at **a single instant** and may appear high due to uncollected garbage; never conclude a leak from it.
5. `liveThreads` from `ThreadMXBean` includes JVM internal threads and can vary across runs.

Never compare `--measure` numbers across two hosts with different CPUs/JDKs and claim the faster host's code is "better". Run consistent workloads on the same environment and archive raw data.

## 7. Collecting JVM Evidence: JFR and GC Logging

### 7.1. Recording Java Flight Recorder

**JFR** is the JDK's built-in profiling/diagnostics event collector. On HotSpot JDK 17+, run:

```bash
java -XX:StartFlightRecording=filename=evidence.jfr,settings=profile,dumponexit=true EvidenceDemo --measure
jfr summary evidence.jfr
```

Startup syntax and `jfr summary` have been verified on modern JDKs. `settings=profile` captures finer detail with higher overhead than `default`; use only when needed. `evidence.jfr` is a **binary recording**, not a text log.

Inspect when needed:

```bash
jfr print --events jdk.CPULoad,jdk.GarbageCollection evidence.jfr
```

Present events depend on profile, recording duration, and JDK. Because the demo exits very quickly, there may **not be enough CPU/GC samples** for analysis; record JFR **over a sufficiently long workload** before drawing trends.

**Long-running Java applications:** find the PID and run diagnostic commands under matching user/privileges:

```bash
jcmd -l
jcmd 12345 JFR.start name=practice settings=profile duration=60s filename=practice.jfr
jcmd 12345 GC.heap_info
jcmd 12345 Thread.print
```

`12345` is an **illustrative PID**; substitute the actual Java PID. Check supported commands and options for your JVM with `jcmd 12345 help`. A 60-second JFR does not prove an issue from one isolated event; correlate the timeline with workload and application metrics.

### 7.2. GC logging via unified logging

On modern HotSpot, use unified logging—never legacy `PrintGCDetails` flags from older Java versions when designing new practices:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags EvidenceDemo --measure
```

This writes logs to `gc.log`. When analyzing, inspect the active collector, GC count, pause durations, heap before/after, and allocations/promotions where relevant tags exist. A low-allocation run may **contain very few GC events**. Never report "GC pause = 0" merely because a short log had no events.

In reports, pause stats (count, max, p95/p99 if sample size permits) must derive from **real events** with timestamps and clearly stated collection windows. Crucially, never infer **request latency** directly from GC pause times: requests also incur CPU, I/O, locking, scheduling, and other costs.

### 7.3. Native Memory Tracking when suspecting native growth

**NMT** is a **HotSpot** tool tracking internal VM native memory. NMT is typically **off by default** and must be enabled at **JVM startup**; it cannot be turned on later via `jcmd`:

```bash
java -XX:NativeMemoryTracking=summary EvidenceDemo --measure
```

For a process running long enough to observe:

```bash
jcmd 12345 VM.native_memory summary
jcmd 12345 VM.native_memory baseline
jcmd 12345 VM.native_memory summary.diff
```

Commands use the same illustrative PID. `summary.diff` shows changes from baseline, yet **NMT does not track all third-party native allocations**, does not equal total OS RSS, and incurs overhead (Oracle docs warn of ~5–10% in certain scenarios). Never leave NMT enabled during baseline performance runs when minimizing skew; run a **separate diagnostic** session.

## 8. Compiling an Auditable Test Report

A useful results table **never collapses all three axes into one `PASS`**. Keep criteria, observations, evidence, and conclusions separate.

Example table **accurately interpreting `--check`** (not a claim about an entire application):

| Axis | Item | Expected | Certain observation from demo | Bounded conclusion |
| --- | --- | --- | --- | --- |
| Functionality | Basic word count | `java=2, jfr=1, nio=1` | Assertion passed; printed `FUNCTION PASS cases=2` | PASS for this case |
| Functionality | Empty string | Empty map | Assertion passed | PASS for this case |
| Resources | Stream success | `close()` invoked | `CloseProbe.closed == true` | PASS for this execution path |
| Resources | Stream throws `IOException` | Stream still closed | `CloseProbe.closed == true` | PASS for this error path |
| Resources | Heap/threads | Record real values | `RESOURCE_SAMPLE ...` under `--measure` | Snapshot only; no leak conclusion |
| Performance | Batch parsing | Save 5 measured runs with units | `BENCH ...` under `--measure` | Smoke measurement only; not an SLA |

### Fields to store per run

Can be stored as Markdown/JSON/CSV in test artifacts:

```text
run_id       : practice-java17-001
test_scope   : word-count functional/resource/performance smoke
jdk          : vendor + version from java -version
environment  : actual CPU, RAM, OS, container limits
command      : exact compile and run commands used
input        : Java java\nNIO JFR\n (UTF-8), 10,000 ops / batch
correctness  : FUNCTION PASS cases=2
resource     : RESOURCE PASS closedStreams=2; measured heap/thread snapshot
performance  : 3 warmup + 5 measured batches; measured median/min/max ms, ops/s
evidence     : stdout/stderr, exit code, JFR/GC log if enabled
limitations  : no performance SLA, no request p99, no leak-free proof
```

Fields stating `vendor + version` and `measured` mean **you must record data from that specific run**. Never copy logs from another host and treat them as evidence for a new run.

### Recording results in CI and comparisons

- Functionality: **non-zero exit code on test failure**, attaching stderr and stack traces to CI artifacts. Printing `PASS` and exiting 0 when errors occur destroys pipeline trust.
- Resources: emit timestamped metrics/logs, compare at equivalent loads, and alert on leaks by **trend**, not a single data point.
- Performance: store baselines by commit, JDK, machine type, and workload; compare across multiple runs. **Set regression thresholds** once real variance distributions are known; never pick thresholds from one run.
- Artifacts containing JFR, heap dumps, or logs may expose paths, filenames, queries, or sensitive data. **Restrict access, bound retention, and scrub sensitive details**.

## 9. Common Mistakes and Prevention

| Mistake | Consequence | Proper practice |
| --- | --- | --- |
| Writing only "runs OK" | Unclear which inputs/expectations passed | Save test cases, expected/actual, and exit codes |
| Testing only the happy path | Misses cleanup bugs and edge inputs | Test negative paths and exceptions |
| Merging correctness and performance into one PASS | Conflates correctness with latency | Report all three axes separately |
| Calling one heap snapshot "no leaks" | Wrong conclusions due to GC/JIT/heap ergonomics | Compare trends under repeated load and inspect retained objects |
| Calling one `nanoTime` loop a benchmark | Skewed by JIT, GC, scheduling, noise | Use JMH or multi-sample, multi-fork app benchmarks |
| Reporting p99 from 5 batch timings | Lacks request-level distribution | Collect per-request latencies, define measurement windows and percentiles |
| Comparing numbers across changed configs | Cannot isolate cause of change | Record JVM flags, input, JDK, host, and load |
| Enabling heavy profilers during baseline runs | Instrumentation adds overhead | Separate baseline and diagnostic runs |
| Discarding raw outputs/logs | Results cannot be audited | Archive artifacts, timestamps, checksums, and parameters |
| Using obsolete JDK flags | Commands fail or differ in semantics | Use `-Xlog`, JFR, and docs matching your JVM version |
| Confusing steady-state runtime with startup | "Benchmark" mainly measures class loading/JIT | Separate warmup, steady state, and startup measurements |

## 10. Integrated Practice Completion Checklist

A sound sign-off must answer:

1. **Correctness:** did all specified assertions/tests PASS? On FAIL, are case, expected, actual, and stack trace clear?
2. **Errors:** were empty inputs, exceptions, and cleanup paths tested? Who owns closing each resource?
3. **Environment:** are `java -version`, CPU/RAM/OS, heap, GC, build ID, and exact commands recorded?
4. **Resources:** were heap/threads/CPU/GC or handles recorded **as needed**? Is a snapshot ever mistaken for leak proof?
5. **Performance:** are workload, warmup rounds, measured runs, units, ops/s, or latency percentiles defined accurately?
6. **Comparison:** were baseline and current runs executed under equivalent conditions? Are variance, limits, and observer overhead noted?
7. **Evidence:** are stdout/stderr, exit codes, JFR/GC logs, or JMH reports (where applicable) archived and linked to the run ID?
8. **Conclusions:** do conclusions separate what was **proven by tests**, what was **merely observed**, and what **remains unproven**?

**Summary:** Recording Java practice results means generating **correctness evidence**, **resource-management evidence**, and **contextualized performance metrics**. Functional checks need real assertions, resource cleanup must test failure paths, performance measurements must be repeated and interpreted carefully, and JFR/GC/NMT serve as targeted diagnostic tools per question. A good report never claims the app is "universally fast"; it states **what was tested, how it was measured, what was observed, and what limits remain**.

### Still-Supported Official Sources

- [Java SE 25 — JFR API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
- [Java SE 25 — jcmd diagnostic command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Java SE 25 — Performance troubleshooting with JFR](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Java SE 25 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html)
- [Java SE 25 — java command and unified logging](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [OpenJDK — JMH project](https://openjdk.org/projects/code-tools/jmh/)
