# Measuring Application Startup with an AppCDS Archive on a Modern JDK

> **Java 10 — Comprehensive Hands-on Project.** **AppCDS** (Application Class-Data Sharing) was introduced in **JDK 10, JEP 310** to share application class data, reducing part of the class loading work in subsequent JVM launches. It is not a business-heap snapshot, does not guarantee faster startup for every application, and is not identical to the newer **AOT Cache**. This lesson focuses on the **dynamic AppCDS archive** workflow still documented by Oracle JDK 25: using `-XX:ArchiveClassesAtExit` to create `app.jsa` and `-XX:SharedArchiveFile` to use it; proving that the application class is loaded from the archive; and measuring **process-start-to-READY** across three arms: OFF / DEFAULT / APPCDS. The Java 17+ examples can run standalone and do not require the obsolete JDK 10.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **CDS**, **AppCDS**, the default/base CDS archive, and a dynamic AppCDS archive.
2. Explain **JDK 10 / JEP 310** and **JDK 13 / JEP 350** as two distinct milestones: AppCDS and dynamic archiving.
3. Understand `-Xshare:off`, `-Xshare:auto`, and why `-Xshare:on` is a testing mode rather than recommended as a production default.
4. Know the phases: create archive, verify archive usage, benchmark startup, and compare metrics.
5. Compile two Java 17+ files into a single JAR and use a consistent **JAR classpath** when creating and consuming the archive.
6. Use `-Xlog:class+load=info` to verify that the application class itself comes from `shared objects file (top)`.
7. Separate the three comparison arms **OFF / DEFAULT / APPCDS** so the benefit of default CDS is not attributed to AppCDS alone.
8. Measure the duration from launching the JVM process to the `APP_READY` marker without mixing in JVM exit time.
9. Build a benchmark harness using `ProcessBuilder`, `System.nanoTime`, a timeout watchdog, warmup, alternating run order, and multiple samples.
10. Compute p50, p95, min, max, and the percentage difference of APPCDS relative to DEFAULT.
11. Distinguish cold filesystem cache, warm OS cache, fresh JVM, Pod readiness, and JIT warmup.
12. Understand constraints involving JDK builds, classpaths, modified JARs, module flags, custom classloaders, Java agents, containers, and archive permissions.
13. Distinguish dynamic AppCDS `.jsa` from the **AOT cache `.aot` in JDK 24/25**.
14. Interpret startup success/failure, memory footprint, real-world applicability, and maintenance cost.
15. Answer the exercises and evaluate GO/NO-GO criteria.

## 2. How CDS and AppCDS Work

### 2.1. Why Does Class Loading Take Time?

A new JVM typically has to initialize the runtime, classloaders, and module layer, load bytecode from the runtime image/JAR, create metadata, perform verification/linking/initialization on demand, and only then enter application code. Frameworks also perform dependency injection, component scanning, proxy generation, opening connections, and loading configuration.

**CDS** pre-stores representations of class data so the JVM can **memory-map** and reuse them on subsequent launches. **AppCDS** extends sharing to application classes under compatible conditions. When multiple JVMs use the same shared archive, some read-only metadata pages can be shared at the OS level.

However:
- Not every class can or must be archived.
- AppCDS does not skip business startup logic, network calls, or database initialization.
- It does not preserve arbitrary runtime heap objects such as a `HashMap` from a previous run.
- It does not guarantee that all methods are already JIT-compiled from the training run.
- It does not recover a crashed JVM.
- Opening/mapping/verifying an archive has overhead, so the benefit can be small or negative for very small applications.

### 2.2. Default CDS Is Usually Already Enabled

Oracle JDK 25 notes that common HotSpot distributions typically ship with a **default CDS archive** bundled with the JDK. When run without specifying `-Xshare:off`, the JVM can load shared classes from the base archive.

| Measurement Arm | JVM Options | Direct Conclusion |
| --- | --- | --- |
| **OFF** | `-Xshare:off` | Does not attempt to use CDS |
| **DEFAULT** | `-Xshare:auto`, without specifying `SharedArchiveFile` | Uses default CDS if valid |
| **APPCDS** | `-Xshare:auto -XX:SharedArchiveFile=app.jsa` | Uses the prebuilt application archive if valid |

**The most important comparison is DEFAULT → APPCDS.** OFF → APPCDS reflects both default CDS and the app-specific archive; the entire difference must not be attributed solely to AppCDS.

### 2.3. Static and Dynamic Archives

- **Static archive:** can be created from a classlist via `-XX:DumpLoadedClassList` and `-Xshare:dump` per current documentation, suitable when strict control over the class list is needed.
- **Dynamic archive:** since JEP 350/JDK 13, can be written when the application exits using `-XX:ArchiveClassesAtExit`, storing only eligible loaded classes that are not already in the base archive.
- **Default archive:** typically pre-packaged by the JDK (and certain modes provide ways to regenerate it).
- A dynamic archive layers on top of the base/static archive; the class load source can appear as `shared objects file (top)`.

For today's goal of learning and measuring startup, a **dynamic archive** avoids an unnecessary manual classlist workflow. The static approach has not disappeared from HotSpot, but it is not a required step in this lab.

### 2.4. Do Not Confuse the Java Heap with CDS

An archive does not save database inputs, arbitrary object graphs, API call results, sockets, sessions, or thread states. Nor does it **replace** persistence or backups. To recover data after a restart/crash, you must use a storage system with the appropriate durability contract, not treat AppCDS as a database.

## 3. Use a Supported JDK, Do Not Mechanically Replicate Old Workflows

**JEP 310 in Java 10** is the origin of the feature. **Dynamic CDS via JEP 350 in Java 13** makes the workflow shorter. Oracle Java SE 25 still documents:

~~~bash
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar demo.appcds.StartupApp
java -XX:SharedArchiveFile=app.jsa -cp app.jar demo.appcds.StartupApp
~~~

These are **command templates** that only work after creating an appropriate `app.jar`, not a requirement to install a Java 10 runtime in production.

Oracle Java SE 25 also has `-XX:+AutoCreateSharedArchive` to automatically create/load archives in suitable cases. However, it can mix archive creation with the first run, distorting benchmarks. This lesson **separates archive creation from timing** and always records the exact JDK build used.

### 3.1. Differences from the JDK 24/25 AOT Cache

JEP 483 in JDK 24 adds an **AOT class loading/linking cache**; JEP 514 in JDK 25 simplifies cache creation. On JDK 25, there is a sample workflow:

~~~bash
java -XX:AOTCacheOutput=app.aot -cp app.jar demo.appcds.StartupApp
java -XX:AOTCache=app.aot -cp app.jar demo.appcds.StartupApp
~~~

The `AOTCacheOutput/AOTCache` options are **not equivalent** to `ArchiveClassesAtExit/SharedArchiveFile`. An `.aot` cache and a dynamic CDS `.jsa` archive differ in lifecycle, format, and optimization set, even though both target startup/warmup. Do not merge AOT results into the APPCDS arm or expect JDK 17 to understand JDK 25 AOT flags.

## 4. Defining the Measured Time

**Process-start-to-ready:**

\[
T_{\mathrm{ready}} = t(\mathrm{READY}) - t(\mathrm{before\ creating\ the\ JVM})
\]

The READY point in the lab is the **stdout line printed after the application finishes a deterministic amount of work**. In a real HTTP service, READY should represent the state where the port is bound, configuration is complete, and the service can handle traffic according to its readiness contract.

**Process-start-to-exit** is different: it includes post-READY work and shutdown hooks. Commands like `time java Main` or `Measure-Command` typically measure until **exit**, rather than readiness for a long-running service.

**Warm-OS-cache, fresh-JVM:** each measurement spawns a new JVM process, but the OS may still keep JDK/JAR/archive pages cached from the previous run. That is not a cold node boot or image pull. If you want to measure Kubernetes Pod scheduling-to-ready, you must include scheduling, image pull, container start, mounts, probes, and service initialization outside Java.

## 5. Environment and Project Structure

Use an up-to-date **full HotSpot JDK 17+** with `javac`, `jar`, `java`, and write permission in the lab directory. No Internet access, root privileges, Docker, or external libraries are required.

~~~text
appcds-lab/
├── src/
│   └── demo/
│       └── appcds/
│           ├── StartupApp.java
│           └── StartupBenchmark.java
├── out/
├── app.jar
└── app.jsa
~~~

Place the two source files with the exact names and package. All subsequent commands run from the **appcds-lab** directory.

Conditions:
- Use the **same JDK build** when creating and using the archive.
- Use the exact **same app.jar** during training and benchmarking.
- Do not switch `-cp app.jar` to `-cp out` between phases.
- Do not enable JVM logs/JFR on only one arm.
- If `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS`/`_JAVA_OPTIONS` are set, record them because they may inject flags or extra output.

## 6. File 1: `StartupApp.java`, a Program with a Deterministic READY Point

Create `src/demo/appcds/StartupApp.java`:

~~~java
package demo.appcds;

import java.io.IOException;
import java.time.LocalDate;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Pattern;
import java.util.stream.IntStream;

/** A small deterministic application with an observable readiness point. */
public final class StartupApp {
    private StartupApp() {}

    public static void main(String[] args) throws IOException {
        Map<String, Integer> values = new TreeMap<>();
        values.put("java", 10);
        values.put("cds", 3);
        values.put("archive", 1);

        long valid = values.keySet().stream()
                .filter(k -> Pattern.matches("[a-z]+", k)).count();
        int sum = IntStream.rangeClosed(1, 1000).sum();
        String date = LocalDate.of(2026, 1, 1)
                .plusDays(1).toString();

        System.out.println("APP_READY entries=" + values.size()
                + " keys=" + valid + " sum=" + sum + " date=" + date);

        // Only during benchmarks: keep the process alive until the
        // parent responds. Timing stops at the READY line.
        if (args.length == 1 && "--wait".equals(args[0])) {
            System.in.read();
        }
    }
}
~~~

Program contract:
- `TreeMap` has 3 keys, and every key matches the lowercase-letters-only pattern.
- `IntStream.rangeClosed(1,1000).sum()` equals **500500**.
- `LocalDate.of(2026,1,1).plusDays(1)` is **2026-01-02**, independent of the local timezone.
- Without the `--wait` argument: the app prints READY and exits normally so an archive can be written on exit.
- With `--wait`: the app prints READY and then reads one byte from stdin, allowing the harness to **stop the clock before shutdown**.

**Exact stdout when run normally, single line:**

~~~text
APP_READY entries=3 keys=3 sum=500500 date=2026-01-02
~~~

This output has been verified on JDK 24.0.2. On diagnostic runs with JVM logs, multiple extra log lines are expected; do not treat log lines as application stdout.

## 7. File 2: `StartupBenchmark.java`, the Real Measurement Harness

Create `src/demo/appcds/StartupBenchmark.java`. The code targets Java 17+ with no dependencies outside Java SE:

~~~java
package demo.appcds;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class StartupBenchmark {
    private static final String READY =
            "APP_READY entries=3 keys=3 sum=500500 date=2026-01-02";
    private static final List<String> MODES =
            List.of("off", "default", "appcds");

    private StartupBenchmark() {}

    static long measure(Path jar, Path archive, String mode,
                        ScheduledExecutorService watchdog)
            throws Exception {
        String exe = System.getProperty("os.name")
                .startsWith("Windows") ? "java.exe" : "java";
        Path java = Path.of(System.getProperty("java.home"),
                "bin", exe);

        List<String> cmd = new ArrayList<>();
        cmd.add(java.toString());

        switch (mode) {
            case "off" -> cmd.add("-Xshare:off");
            case "default" -> cmd.add("-Xshare:auto");
            case "appcds" -> {
                cmd.add("-Xshare:auto");
                cmd.add("-XX:SharedArchiveFile=" + archive);
            }
            default -> throw new IllegalArgumentException(mode);
        }

        Collections.addAll(cmd, "-cp", jar.toString(),
                "demo.appcds.StartupApp", "--wait");

        ProcessBuilder builder = new ProcessBuilder(cmd);
        builder.redirectError(ProcessBuilder.Redirect.INHERIT);

        long start = System.nanoTime();
        Process process = builder.start();
        ScheduledFuture<?> killer = watchdog.schedule(
                process::destroyForcibly, 15, TimeUnit.SECONDS);

        try {
            try (BufferedReader reader = process.inputReader(
                    StandardCharsets.UTF_8)) {

                String line = reader.readLine();
                long readyNanos = System.nanoTime() - start;

                if (!READY.equals(line)) {
                    throw new IOException("no READY marker in " + mode
                            + "; received: " + line);
                }

                try (OutputStream input = process.getOutputStream()) {
                    input.write('\n');
                    input.flush();
                }

                if (!process.waitFor(5, TimeUnit.SECONDS)
                        || process.exitValue() != 0) {
                    throw new IOException("child failed: " + mode);
                }

                return readyNanos;
            }
        } finally {
            killer.cancel(false);
            if (process.isAlive()) process.destroyForcibly();
        }
    }

    static double medianMillis(List<Long> nanos) {
        List<Long> sorted = new ArrayList<>(nanos);
        Collections.sort(sorted);
        int n = sorted.size();
        return n % 2 == 1
                ? sorted.get(n / 2) / 1_000_000.0
                : (sorted.get(n / 2 - 1) / 2.0
                        + sorted.get(n / 2) / 2.0) / 1_000_000.0;
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 2 || args.length > 3) {
            throw new IllegalArgumentException(
                    "usage: StartupBenchmark app.jar app.jsa [rounds]");
        }

        Path jar = Path.of(args[0]).toAbsolutePath().normalize();
        Path archive = Path.of(args[1]).toAbsolutePath().normalize();
        if (!Files.isRegularFile(jar)
                || !Files.isRegularFile(archive)) {
            throw new IllegalArgumentException("jar/archive missing");
        }

        int rounds = args.length == 3
                ? Integer.parseInt(args[2]) : 12;
        if (rounds < 3 || rounds > 200) {
            throw new IllegalArgumentException("rounds must be 3..200");
        }

        Map<String, List<Long>> samples = new LinkedHashMap<>();
        for (String mode : MODES) samples.put(mode, new ArrayList<>());

        ScheduledExecutorService watchdog =
                Executors.newSingleThreadScheduledExecutor(task -> {
                    Thread t = new Thread(task, "watchdog");
                    t.setDaemon(true);
                    return t;
                });

        try {
            for (int round = -2; round < rounds; round++) {
                for (int j = 0; j < 3; j++) {
                    String mode = MODES.get(Math.floorMod(round + j, 3));
                    long elapsed = measure(jar, archive, mode, watchdog);
                    if (round >= 0) samples.get(mode).add(elapsed);
                }
            }
        } finally {
            watchdog.shutdownNow();
        }

        System.out.println("mode,n,p50_ms,p95_ms,min_ms,max_ms");

        for (Map.Entry<String, List<Long>> entry :
                samples.entrySet()) {
            List<Long> copy = new ArrayList<>(entry.getValue());
            Collections.sort(copy);
            int n = copy.size();
            double p95 = copy.get((int) Math.ceil(0.95 * n) - 1)
                    / 1_000_000.0;

            System.out.printf(Locale.ROOT,
                    "%s,%d,%.3f,%.3f,%.3f,%.3f%n",
                    entry.getKey(), n, medianMillis(copy), p95,
                    copy.get(0) / 1_000_000.0,
                    copy.get(n - 1) / 1_000_000.0);
        }

        double baseline = medianMillis(samples.get("default"));
        double candidate = medianMillis(samples.get("appcds"));

        System.out.printf(Locale.ROOT,
                "appcds_vs_default_p50_improvement_pct=%.1f%n",
                100.0 * (baseline - candidate) / baseline);
    }
}
~~~

### 7.1. What Is Included in Each Sample?

- The parent is the JVM running `StartupBenchmark`.
- It uses the parent's `java.home` to invoke the **java executable from the same JDK**.
- `System.nanoTime` measurement starts **before** spawning the child JVM.
- It reads the first line printed by the child to stdout and requires an **exact match to `APP_READY`**.
- Upon receiving the marker, it stops the clock, sends a newline to stdin so the child completes, and verifies exit code 0.
- A watchdog daemon thread kills the child if it exceeds 15 seconds, preventing hangs on `readLine()`; failures are not recorded as valid samples.
- Child stderr inherits the terminal so JVM errors can surface; stdout stays dedicated solely to the marker.

The measured cost is **OS process launch + JVM init + application work before READY + parent pipe latency**. Do not label this as "pure class verification time" or the time-to-ready of an entire Kubernetes Pod.

### 7.2. Warmup and Measurement Order

The harness runs 2 warmup rounds whose results are discarded, followed by `rounds` measured rounds, each running all three arms. The rotated order is:

~~~text
Round 0: off → default → appcds
Round 1: default → appcds → off
Round 2: appcds → off → default
~~~

Rotation reduces bias from OS caching and from one arm always running last. However, it does not eliminate all variance from CPU power states, antivirus software, background work, and host load. For production benchmarks, use more trials/hosts and consider randomizing the order with a recorded seed.

### 7.3. Meaningful Statistics

The harness prints:
- `p50_ms`: median of the startup samples.
- `p95_ms`: nearest-rank percentile, index `ceil(0.95*N)-1`.
- `min_ms` and `max_ms`.
- p50 improvement: `100×(p50_default−p50_appcds)/p50_default`.

**N=12** is too small to estimate long-term p95/p99: nearest-rank p95 sits at index `ceil(0.95×12)=12`, which is the maximum of the 12 observations. Use more samples and trials when making operational decisions.

## 8. Building the JAR and Running the Three Modes

From the lab root directory:

~~~bash
javac --release 17 -d out src/demo/appcds/StartupApp.java src/demo/appcds/StartupBenchmark.java
jar --create --file app.jar -C out .
jar --list --file app.jar
~~~

The JAR must contain `demo/appcds/StartupApp.class` and `demo/appcds/StartupBenchmark.class`. Use the JAR classpath in every phase; do not switch to the non-empty `out` directory after creating the archive.

### 8.1. Baseline with CDS Disabled

~~~bash
java -Xshare:off -cp app.jar demo.appcds.StartupApp
~~~

The command prints the READY line and exits. A single run is not yet a benchmark.

### 8.2. Default CDS

~~~bash
java -Xshare:auto -cp app.jar demo.appcds.StartupApp
~~~

Auto mode enables default CDS when supported; **no application archive is specified**, making this the proper baseline for incremental benefit.

### 8.3. Creating the Dynamic AppCDS Archive

~~~bash
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar demo.appcds.StartupApp
~~~

After a successful exit, verify that `app.jsa` exists and has a non-zero size. **Do not measure the duration of this archive-creation command as a normal APPCDS startup**: it both runs the application and writes the archive to disk.

On Windows PowerShell, if you construct the archive path from a variable, pass it as a single argument `("-XX:ArchiveClassesAtExit="+$archivePath)`. Line-continuation syntax can vary across shells; the commands above are intentionally written on a single line.

### 8.4. Using the Archive

~~~bash
java -Xshare:auto -XX:SharedArchiveFile=app.jsa -cp app.jar demo.appcds.StartupApp
~~~

The application still prints the exact READY line. However, **this output alone does not prove** HotSpot actually used the top archive: a verification logging step is required.

## 9. Mandatory Verification That Classes Load from the Archive

Use a separate diagnostic run:

~~~bash
java -Xshare:auto -XX:SharedArchiveFile=app.jsa -Xlog:class+load=info -cp app.jar demo.appcds.StartupApp
~~~

Look specifically for the `demo.appcds.StartupApp` class with:

~~~text
demo.appcds.StartupApp source: shared objects file (top)
~~~

In testing on OpenJDK 24.0.2, the application class did indeed load from **shared objects file (top)**. Timestamp prefixes and exact log formatting are not fixed; this lesson specifies the text substring to inspect.

If you only see `java.lang.Object source: shared objects file`, that may come from the default/base archive and **does not confirm AppCDS for StartupApp**.

You can also use CDS diagnostics:

~~~bash
java -Xshare:auto -XX:SharedArchiveFile=app.jsa -Xlog:cds=info -cp app.jar demo.appcds.StartupApp
~~~

Or fail-fast to test in a non-production environment:

~~~bash
java -Xshare:on -XX:SharedArchiveFile=app.jsa -cp app.jar demo.appcds.StartupApp
~~~

According to Oracle JDK 25, `-Xshare:on` is only for testing/diagnostics; failing to load an archive can cause the process to exit. **Do not enable `-Xshare:on` unconditionally in production.**

**Do not include verbose logs in timing runs**, because class-load logging can print thousands of lines, increasing I/O and preventing `APP_READY` from being the first line of stdout.

## 10. Running the Actual Benchmark

Only after the archive is valid and logs confirm usage:

~~~bash
java -cp app.jar demo.appcds.StartupBenchmark app.jar app.jsa 12
~~~

With `rounds=12`, the harness runs 2 warmup rounds followed by 12 samples/arm, totaling 36 measured child JVMs and 6 warmup child JVMs. The output consists of a fixed header, three rows with floating-point numbers, and an improvement line.

**Fixed stdout header:**

~~~text
mode,n,p50_ms,p95_ms,min_ms,max_ms
~~~

Format example, **not literal output**:

~~~text
off,12,<p50_ms>,<p95_ms>,<min_ms>,<max_ms>
default,12,<p50_ms>,<p95_ms>,<min_ms>,<max_ms>
appcds,12,<p50_ms>,<p95_ms>,<min_ms>,<max_ms>
appcds_vs_default_p50_improvement_pct=<percent>
~~~

The angle-bracket tokens above are schema placeholders, **not literal strings printed by Java**. Milliseconds depend on JDK, OS, CPU, file cache, load, and filesystem permissions. This lesson does not promise a fixed speedup.

### 10.1. Computing the Percentage Improvement

\[
I = 100 \times \frac{p50_{\mathrm{default}} - p50_{\mathrm{appcds}}}{p50_{\mathrm{default}}}
\]

Suppose an **illustrative** set of numbers:

| Arm | p50 (ms) | p95 (ms) |
| --- | ---: | ---: |
| OFF | 115 | 150 |
| DEFAULT | 80 | 105 |
| APPCDS | 72 | 100 |

The difference **APPCDS vs. DEFAULT** is `(80−72)/80×100=10%`. Comparing OFF to APPCDS instead yields ~37%, but that is the **combined** effect of CDS + AppCDS, which is wrong when isolating AppCDS.

If APPCDS p50 is 90 ms, the improvement from DEFAULT 80 ms is **−12.5%**, meaning the application is slower on that metric. A negative result does not automatically prove a JVM bug; you must check archive usage, noise, working set, and environment.

### 10.2. Reading p50 and p95 Properly

A lower p50 can help CLI tools and autoscaling, but services also require:
- p95/p99 time-to-ready with sufficient samples;
- time to first successful request after READY;
- startup stability and error/timeout rate;
- startup CPU peaks;
- GC and post-ready warmup;
- memory footprint across multiple replicas;
- cost of building and distributing archives.

Do not draw conclusions from one lucky sample. Do not report p99 from 12 runs as a reliable tail SLO.

## 11. Why Might a Benchmark Produce Misleading Results?

### 11.1. Changing the JDK/JAR Between Arms

An archive is tied to the JDK/runtime/app configuration. If you swap a dependency or regenerate `app.jar` after creating the archive, AppCDS may become invalid; a JVM with `-Xshare:auto` can still launch the application, leading the tester to assume the archive is active.

**Fix:** pin the JDK build, keep the same JAR SHA-256, classpath/module flags; regenerate the archive when artifacts change and verify the class source.

### 11.2. Incompatible Classpath/Module Path

Oracle Java SE 25 lists restrictions for CDS:
- Non-empty directories on the classpath/module-path are not always supported.
- The classpath during training must be compatible with the runtime classpath.
- Modifying JAR files after archive creation can prevent the archive from loading.
- Certain module options must match for the archived module graph to work.
- Certain flags such as `--patch-module` can disable sharing.

This lab uses a JAR to avoid unnecessary discrepancies.

### 11.3. Java Agents / Custom Classloaders

Frameworks may generate proxy bytecode, custom classloaders, lazy classes, class redefinition, and instrumentation. There is no guarantee every class is eligible. An archive created from a workload that did not exercise the main startup path will have limited benefit.

**Fix:** train on a representative startup path, inspect class load sources and diagnostics, and follow the packaging guidance of your framework; do not assume a Spring Boot fat JAR with nested JARs behaves identically to this lab's simple JAR.

### 11.4. Fresh JVM Processes, Warm OS Caches

Each sample launches a new JVM, yet the page cache for the JDK image/JAR/`app.jsa` may still be warm. This models "warm filesystem cache, new JVM process", not a cold host boot.

If the target is latency when an autoscaler spins up a new Pod:
- Distinguish nodes that already have the image cached from nodes that must pull the image.
- Measure image pull, container create, service bind, readiness, and dependency connections.
- Keep resource limits, CPU quotas, and heap/GC/flags identical across arms.

### 11.5. Logging and Instrumentation Altering the Workload

Verbose class/CDS logging, JFR profiling, tracing, or stdout formatting all add overhead. On a small app, that overhead can be on the same order of magnitude as the AppCDS gain. Therefore, **diagnostic runs** and **timing runs** should be kept separate. If instrumentation is needed in a benchmark, keep it identical across all three arms.

### 11.6. Concurrency and Tail Statistics

Nearest-rank p95 with 12 samples is effectively the sample max; to evaluate p99, collect far more samples across multiple time windows. Balanced rotation reduces order bias but cannot replace randomized trials and background-load control.

### 11.7. Application Scale and Purpose

A short-lived CLI invoked thousands of times per day, a long-lived server restarted once a month, and a serverless function experiencing constant cold starts attach **different economic value to a few milliseconds**. Only adopt AppCDS when startup gains outweigh the costs of archive generation, deployment, versioning, and security.

## 12. Memory Footprint Is Not the Same as Startup Time

CDS/AppCDS can help share some metadata pages across multiple JVMs. However:
- Per-process **RSS** may double-count shared pages.
- **PSS** apportions shared pages per process, which helps when measuring aggregate memory.
- **cgroup `memory.current`** accounts across the whole cgroup rather than summing RSS.
- `Runtime.maxMemory()` or heap-used measures only a portion of memory.

If your goal is to reduce memory across 10 JVM replicas, measure **PSS/cgroup usage under the same workload**, rather than treating p50 startup improvement as proof of memory savings.

## 13. AOT Cache Is a Separate Experiment on JDK 25+

For JDK 25, `-XX:AOTCacheOutput=app.aot` and `-XX:AOTCache=app.aot` belong to a different AOT workflow. It can store additional data related to class loading/linking and version-prepared artifacts. It requires:
- an appropriate training workload;
- checking JDK/OS/CPU/app artifact compatibility;
- verifying cache loading (`-Xlog:aot`);
- comparing against DEFAULT without conflating it with dynamic CDS `app.jsa`.

**Do not** rename `-XX:SharedArchiveFile` to `app.aot` and pretend it creates an AOT cache, or claim that AppCDS guarantees JIT-compiled code is always ready at startup.

## 14. Bringing AppCDS into CI and Production

A sensible pipeline:

1. Pin the JDK distribution/build and application artifact SHA.
2. Build and test the application **independently** of AppCDS.
3. Run training with a representative workload and produce the archive file.
4. Verify the file is non-empty, check class sources from the archive, verify startup exit code, and check correctness.
5. Run an OFF/DEFAULT/APPCDS A/B test on the same infrastructure across multiple trials.
6. Collect raw samples + p50/p95, startup errors, CPU, and PSS/memory.
7. Package the archive alongside the compatible app JAR/JDK image, protecting permissions and integrity.
8. Use `-Xshare:auto`/a fallback policy if the archive fails; do not make `-Xshare:on` the production default.
9. When upgrading the app or JDK, **regenerate** and verify the archive, with a rollback plan.
10. Measure actual readiness/service SLOs after deployment.

### 14.1. Security and Operational Concerns

Untrusted users must not be able to modify the archive. When placing an archive in a container image/volume, ensure proper ownership, filesystem permissions, integrity, versioning, and rollback policy. On a read-only filesystem, runtime training may fail to write the file; in that case, create the archive during the build/initialization stage and distribute the protected artifact.

**Do not take an AppCDS archive built on a developer laptop and assume it can be reused across all production JDK images.**

### 14.2. GO/NO-GO

**GO to pilot** only when genuine class sharing, correctness, latency distribution, error rate, and archive lifecycle are all verified, and the startup benefit matters for the product. **NO-GO** when there is no reliable improvement or it introduces disproportionate cost/instability. Thresholds like "at least 5% improvement" are team policies, not Java guarantees.

## 15. Exercises with Answers

### Exercise 1 — History

**Prompt:** Was AppCDS introduced in JDK 10 or JDK 13?

**Answer:** AppCDS came in **JDK 10 / JEP 310**; JDK 13 / JEP 350 added **dynamic CDS archives**.

### Exercise 2 — Three Controls

**Prompt:** Why must DEFAULT be included alongside OFF and APPCDS?

**Answer:** Default CDS may already speed up JDK startup. DEFAULT→APPCDS isolates the **incremental** benefit of the application archive.

### Exercise 3 — Creating the Archive

**Prompt:** When is `-XX:ArchiveClassesAtExit=app.jsa` used?

**Answer:** During training; the JVM writes the archive on a clean exit. Do not include dump overhead in production startup latency.

### Exercise 4 — Using the Archive

**Prompt:** After creating `app.jsa`, does running `java -Xshare:auto -cp app.jar Main` use AppCDS?

**Answer:** No application archive is specified yet; `-XX:SharedArchiveFile=app.jsa` and log verification are required.

### Exercise 5 — Classes from Default CDS

**Prompt:** The log shows `java.lang.Object` loaded from `shared objects file`. Does that prove `StartupApp` used the top archive?

**Answer:** No. Check specifically for `demo.appcds.StartupApp source: shared objects file (top)`.

### Exercise 6 — Stdout

**Prompt:** What does the main app print on its READY line?

**Answer:** `APP_READY entries=3 keys=3 sum=500500 date=2026-01-02`.

### Exercise 7 — Readiness

**Prompt:** The app prints READY at 80 ms and exits at 120 ms. Which interval does the harness measure?

**Answer:** Around 80 ms plus parent/IPC overhead; it does not wait until the 120 ms exit to measure readiness.

### Exercise 8 — Improvement

**Prompt:** DEFAULT p50 is 80 ms and APPCDS p50 is 72 ms. What is the improvement?

**Answer:** `(80−72)/80×100=10%` on p50.

### Exercise 9 — Negative Result

**Prompt:** DEFAULT is 80 ms, APPCDS is 92 ms. What is the improvement?

**Answer:** `(80−92)/80×100=−15%`, 15% slower on p50 in that sample; check archive usage and measurement noise.

### Exercise 10 — P95 with 12 Samples

**Prompt:** Which sample does nearest-rank p95 hit at N=12?

**Answer:** `ceil(0.95×12)=12`, the last sorted sample (the maximum); far too few to infer long-term p95.

### Exercise 11 — JDK Mismatch

**Prompt:** Is an archive created on JDK 24 guaranteed to work on JDK 25?

**Answer:** No. Regenerate it on the exact JDK build used, verify logs, and test.

### Exercise 12 — Modified App JAR

**Prompt:** You rebuild `app.jar` after training. Do you need to recreate `app.jsa`?

**Answer:** Yes; a JAR content/classpath mismatch can invalidate the archive.

### Exercise 13 — Logs and Timing

**Prompt:** Is it fair to enable `-Xlog:class+load=info` only in APPCDS while measuring p50?

**Answer:** No. I/O and logging overhead skew results and prevent the marker from being the first stdout line. Keep diagnostics separate.

### Exercise 14 — Containers

**Prompt:** A 60 ms startup measured by the harness means Pod scheduling-to-ready is 60 ms?

**Answer:** No; Pod startup also includes image pull, container creation, mounts, probes, and other steps.

### Exercise 15 — Dynamic CDS vs. AOT

**Prompt:** Can you replace `SharedArchiveFile=app.jsa` with `SharedArchiveFile=app.aot` to use JDK 25 AOT?

**Answer:** No. The AOT workflow uses `AOTCache`, produces a different artifact, and must be tested separately.

### Exercise 16 — Persistence

**Prompt:** Is a `HashMap` populated during training automatically restored by AppCDS?

**Answer:** No; arbitrary heap state is not persisted in AppCDS.

### Exercise 17 — Multiple-JVM Footprint

**Prompt:** Why can summing the RSS of 10 JVMs misrepresent sharing savings?

**Answer:** Shared pages may be counted in each process; look at PSS/cgroup memory and CPU instead.

### Exercise 18 — Availability

**Prompt:** p50 improves by 20%, but one startup fails due to an archive mismatch. Should you deploy immediately?

**Answer:** No. You must address compatibility, fallback, correctness, error monitoring, release lifecycle, and rollback first.

## 16. End-of-Lab Checklist

- [ ] Understand that AppCDS was introduced in Java 10 and still applies on modern JDKs.
- [ ] Do not use EOL JDK 10 as a production runtime.
- [ ] Built the exact two Java 17+ files and packaged the JAR.
- [ ] Kept the same JDK/JAR/classpath between training and benchmarking.
- [ ] Created a non-empty `app.jsa` archive outside timing runs.
- [ ] Confirmed via `-Xlog:class+load` that `StartupApp` loads from `shared objects file (top)`.
- [ ] Tested OFF, DEFAULT, and APPCDS with the same workload.
- [ ] Understand that OFF→APPCDS is not the sole benefit of the app archive.
- [ ] Do not use `-Xshare:on` as a production default.
- [ ] Have an accurate READY marker and clearly defined measurement boundary.
- [ ] Harness includes watchdog, child exit check, warmup, and rotation across the three arms.
- [ ] Collected N samples per arm without discarding error samples.
- [ ] Interpret p50/p95 and sample size carefully.
- [ ] Do not enable verbose classload/CDS logs during timing runs.
- [ ] Distinguish warm filesystem cache from cold host/image startup.
- [ ] Account for container CPU quota/memory, Pod readiness, and background load.
- [ ] Collect PSS/cgroup memory metrics if footprint is the goal.
- [ ] Do not conflate dynamic CDS with a persistent Java heap or an AOT cache.
- [ ] Regenerate the archive whenever the JDK/build/JAR/module options change.
- [ ] Verify archive integrity, file permissions, and rollback readiness.
- [ ] Base adoption decisions on measured gains in the real app, not assumed numbers.

## 17. Conclusion

To evaluate startup with AppCDS accurately: **create the archive, prove the archive is actually used, then measure**. A meaningful result compares three groups—OFF/DEFAULT/APPCDS—using **DEFAULT as the baseline** for AppCDS's incremental contribution, spawns fresh JVM processes, and accurately reports time-to-ready, sample count, p50/p95, errors, and the test environment.

This remains a valid practice on HotSpot JDK 25 per Oracle documentation, while **AOT cache in JDK 24/25 is a separate complementary option**. No fixed speedup percentage is guaranteed; for a real service, decide only after verifying startup SLOs, correctness, archive lifecycle, and safe operations.

## 18. Official References

- [OpenJDK JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310): introduces AppCDS in JDK 10.
- [OpenJDK JEP 350 — Dynamic CDS Archives](https://openjdk.org/jeps/350): dynamic archiving since JDK 13.
- [Oracle Java SE 25 — The java Command, Application Class Data Sharing](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `ArchiveClassesAtExit`, `SharedArchiveFile`, classpath constraints, `-Xshare`, and logging.
- [Oracle Java SE 25 — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html): default CDS, AppCDS, and memory sharing.
- [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): JDK 24 AOT cache.
- [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simplified AOT workflow in JDK 25.
- [Oracle Java SE 25 — ProcessBuilder API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): child process invocation.
- [Oracle Java SE 25 — System.nanoTime API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#nanoTime()): monotonic elapsed time.