# Distinguishing Startup Cost Reduction From Post-Startup Throughput Optimization With AppCDS

> **Java 10 — AppCDS Foundations.** Application Class-Data Sharing (**AppCDS**, JEP 310) helps the JVM reuse processed class data and potentially share part of metadata across multiple processes. **Its direct goal is reducing class loading work, startup time, and memory footprint; there is no automatic guarantee that requests/second once the application has warmed up will increase.** This lesson guides separating **startup**, **warmup**, **steady-state throughput**, **latency**, and **memory sharing**, designing controlled measurements, and evaluating on modern JDKs. Do not rely on guidance valid only on obsolete Java 10.

## 1. Learning Objectives

After this lesson, you can:

1. Explain `CDS` and `AppCDS`, the archive mechanism holding class data, and startup and memory sharing goals.
2. Clearly distinguish three easily confused quantities: **time to ready**, **time to peak performance**, and **steady-state throughput**.
3. Show why reducing class loading time does not equate to speeding up code already optimized by the JIT.
4. Understand how a faster-starting application can complete **more tasks within a short window** even when steady throughput is unchanged.
5. Structure A/B comparisons between **default CDS** and an **application AppCDS archive**, without inadvertently altering JDK, heap, garbage collector, or workload.
6. Use still-documented HotSpot options such as `-XX:ArchiveClassesAtExit`, `-XX:SharedArchiveFile`, `-Xshare:off`, and `-Xlog:cds=info` for their proper purposes.
7. Understand the difference between **traditional AppCDS** and **Ahead-of-Time cache capabilities on JDK 24/25**, avoiding extrapolating warmup/JIT effects of one technology onto another.
8. Correctly read RSS, PSS, USS, or shared mappings when examining memory footprint, especially across multiple JVMs.
9. Write benchmark reports with clear units, conditions, and measurement boundaries.
10. Run a standalone Java program with **16 deterministic stdout lines** to verify calculations and distinguish startup impact from throughput.

## 2. Core Summary Before Diving Deep

| Question | What Does AppCDS Typically Target? | What Must Not Be Assumed |
| --- | --- | --- |
| How long does the JVM take to start the app? | Can reduce processing/loading time for many archived classes | Every application gets faster by the same percentage |
| How soon can the app receive its first request? | Can reduce part of time before readiness | All init, DB connection, and network time is eliminated |
| How long until peak performance under load? | Can indirectly affect class loading/warmup portion | All hot code is already pre-JIT-compiled |
| After 30 steady minutes, how many requests/sec? | **Not the direct goal** of archiving class metadata | QPS rises proportionally with startup reduction |
| How much memory do multiple identical JVMs need? | Read-only metadata pages can be memory-mapped/shared | Sum of process RSS equals actual physical RAM used |
| How many tasks does a few-second batch complete? | Can benefit due to less initialization overhead | Steady-state throughput increased |
| Do GC/JIT/SQL and network still need tuning? | Yes: AppCDS does not replace every tuning area | AppCDS can fix all runtime bottlenecks |

**Rule to remember:** "**Fast startup**" measures a **point in time or duration before taking full load**; "**High throughput**" measures **successful work units per unit of time while actively processing load**. Two different questions; one number cannot stand in for the other.

## 3. What Is AppCDS in the Context of Java 10 and Modern JDKs?

### 3.1. From CDS to AppCDS

**Class Data Sharing (CDS)** is a HotSpot feature preparing class data in a **shared archive**. At startup, the JVM can memory-map eligible parts of the archive, saving repeated metadata processing steps compared to starting from originally packaged classes. Read-only metadata regions can also be **page-shared** across multiple JVM processes using compatible archives.

**Application Class-Data Sharing (AppCDS)** extends that idea to **application classes** beyond base classes. **JEP 310** brought AppCDS into Java 10 to improve application startup and multi-JVM memory.

A conceptual path:

```text
Without application archive:
JVM start
  -> locate classes on classpath/module path
  -> read class/JAR data
  -> parse/process needed metadata
  -> link/initialize on demand
  -> initialize framework and services
  -> READY
  -> app takes load and JIT/GC continue operating


With matching archive:
JVM start
  -> access class form stored in shared archive
  -> reduce part of class preparation/loading work
  -> link/initialize parts still needed
  -> initialize framework and services
  -> READY sooner if remaining costs do not dominate
  -> app takes load and JIT/GC continue operating
```

This diagram is a **conceptual model**, not a list of steps the JVM is required to run in strict sequence on every JDK build. Individual classes may load at different times and the archive may omit or be unable to use certain classes.

### 3.2. Bounded mechanism: the archive does not replace all of startup

Consider a service whose time before READY consists of:

| Time Component | Without Application Archive | With Application Archive | Does AppCDS Directly Control All of It? |
| --- | ---: | ---: | --- |
| JVM start, class processing/loading | Yes | Can decrease | Only partially; depends on archive and VM |
| Object creation, dependency injection | Yes | Yes | No |
| Running static initializers and app logic | Yes | Yes, barring other JDK optimizations | Does not automatically convert all initializers into archive data |
| Reading config/files/secrets | Yes | Yes | No |
| Connecting to DB/cache/other services | Yes | Yes | No |
| Building indexes, warming business caches | Yes | Yes | No |
| Starting server and readiness | Yes | Yes | No |
| JIT compiling hot methods | Yes during execution | Remains runtime/JIT's job if using traditional AppCDS only | Not equivalent to AOT compiled code |

If opening database connections accounts for most of startup, reducing class loading work may save only a small fraction of total time. Hence **benefit percentage depends on workload**; there is no "AppCDS always reduces x%."

### 3.3. Capabilities present on modern JDKs

Per **Oracle Java SE 25** documentation, CDS is enabled by default under compatible conditions; Oracle JDK since JDK 12 ships a packaged default CDS archive. AppCDS remains documented in the `java` launcher and JVM guide; mechanisms for creating **dynamic CDS archives** via `-XX:ArchiveClassesAtExit` and using archives via `-XX:SharedArchiveFile` remain documented.

Therefore:
- Do not use labs relying on license/flag requirements valid only in Java 10's era.
- Do not recommend always manually dumping all JDK base classes before running an application.
- If no application archive is configured, the JVM **may still be using the default CDS archive**; do not call that "CDS completely disabled."
- On newer JDKs, **AOT cache (Project Leyden)** added capabilities beyond traditional class archives; clearly state which technology/flags are being evaluated.

## 4. Four Performance Phases That Must Be Separated

### 4.1. JVM and application startup

Concepts:
- **Process launch → main:** from when the OS spawns the JVM process until `main` executes. Measure this with a clock **outside the process**; it cannot be captured completely with `System.nanoTime()` inside `main`.
- **Process launch → application ready:** from process launch until the app can serve useful work per contract, e.g., health/readiness endpoint up, listener active, and mandatory dependencies OK.
- **Time to first successful request:** from launch until the first successful response under a defined scenario. May differ from READY if the request still triggers lazy initialization.

AppCDS often has a chance to help when **class loading/processing** is substantial across those stages. Do not look only at a framework's "started" log line while ignoring that the service is not yet ready to accept traffic.

**Good definition example:** "cold start time = wall-clock from spawning the process until HTTP readiness returns 200 and a business query verifying DB/cache connectivity succeeds."

### 4.2. Warmup (from READY to steady state)

The JVM may begin serving requests while some methods still run in the interpreter or unoptimized compiled code. Workload profiles let the JIT compile hot methods, inline profitable calls, and perform other runtime-conditioned optimizations. Simultaneously:
- Frameworks may lazy-load remaining classes.
- Connection pools are created and populated.
- Memory/business caches gradually warm up.
- The garbage collector stabilizes with allocation patterns.

**Time to peak throughput** is the duration until the application reaches and sustains near-steady throughput under a measurement definition. Do not equate it with **time to ready**.

Traditional AppCDS is not a command saying "all methods are pre-JIT-compiled." Still, by reducing class loading overhead in early bursts, it **can indirectly shift warmup observations**. Measure rather than assuming warmup is unchanged or guaranteed improved.

### 4.3. Steady-state throughput

Throughput is typically measured as:

\[
\mathrm{Throughput}=\frac{\text{number of successful tasks}}{\text{observed seconds}}
\]

Examples:
- **HTTP service:** successful requests/second (RPS/QPS), accompanied by error codes and concurrency limits.
- **Message processor:** messages/second processed and ACKed successfully.
- **Batch compute:** items/second after warmup, per item definition.
- **CPU task:** operations/second with controlled workload.

Measure throughput after sufficient warmup, under identical input load, concurrency, dataset, and resource limits. Measuring **more requests within 5 seconds of launch** does not automatically prove **steady RPS increased**: earlier readiness time may be the cause.

Factors typically dominating steady-state throughput:
- Algorithms and processing complexity.
- JIT optimizations, compiler/code cache.
- GC, allocation rate, heap, and memory locality.
- CPU quota, CPU throttling, contention.
- Database/query plans, connection pools, caches.
- Network, disk I/O, backpressure, and client concurrency.
- Batching, synchronization/lock contention, and external systems.

CDS stores class metadata; **it does not automatically fix slow algorithms or missing SQL indexes**.

### 4.4. Latency and tail latency

A system may have identical throughput yet differ in:
- Better first-request latency.
- Different steady-state P50/P95/P99.
- Different timeout or retry counts.
- Different CPU/heap/memory footprint.

**QPS does not replace latency.** At the same offered load, one configuration may lower p99 by eliminating early initialization work without changing peak throughput. Conversely, a higher-QPS configuration can still exhibit bad tail latency near saturation.

Reports should separate:
- cold startup p50/p95/p99 (across multiple launches),
- first-request latency,
- warmup duration,
- steady throughput,
- steady p50/p95/p99 latency,
- error rate,
- CPU/memory.

Do not mix percentiles of cold requests with post-warmup percentiles and present them as one combined latency metric.

## 5. Quantitative Example: Faster Startup Yet **Unchanged** Throughput

Suppose two configurations run the same application on the same machine:

| Hypothetical Metric | Baseline: Default CDS | AppCDS Application Archive |
| --- | ---: | ---: |
| Time launch → READY | 1,200 ms | 780 ms |
| Post-warmup throughput | 1,000 requests/sec | 1,000 requests/sec |
| Post-warmup P95 latency | 20 ms | 20 ms |
| Counting window from launch | 5,000 ms | 5,000 ms |
| Time remaining serving requests in window | 3,800 ms | 4,220 ms |
| Maximum requests under ideal model | 3,800 | 4,220 |

**These are illustrative figures, not an actual AppCDS benchmark.** The model assumes load is ready immediately when the app is READY, steady-state capacity is achieved instantaneously, and no errors, queueing, warmup, or capacity variations occur during the observation window.

### 5.1. Startup time reduction

\[
\mathrm{StartupReduction} =
\frac{1200-780}{1200}\times 100\%=35\%
\]

That means the app is **READY 420 ms sooner**, equivalent to a **35% reduction in startup time**.

### 5.2. Steady-state throughput change

\[
\mathrm{SteadyQpsChange} =
\frac{1000-1000}{1000}\times100\%=0\%
\]

Steady processing rate **is unchanged**. AppCDS helped startup in this example, yet **did not make a CPU-bound request run faster** in steady state.

### 5.3. Why were there 420 more requests in the first 5 seconds?

With baseline:
- 5,000 ms window.
- First 1,200 ms app is not READY.
- Remaining 3,800 ms × 1,000 requests/s = **3,800 requests**.

With archive:
- Only 780 ms spent before READY.
- Remaining 4,220 ms × 1,000 requests/s = **4,220 requests**.

The extra requests are **420**, about **11.1%** more within the **window measured from launch**. Yet **steady throughput remains 1,000 requests/s**.

More accurately, this is **cumulative serving capacity from startup**, not an increase in steady processing speed. When the workload is a lambda-like short-lived job, small batch, CI task, or scale-to-zero server, total time savings can be significant. When a service runs for weeks, startup cost is amortized over a long period and steady speed may matter more.

### 5.4. An honest report must use accurate metric names

**Do not write:** "AppCDS increases throughput by 11.1%."

**Write:** "Under a 5-second window model from launch, completed tasks increased by 11.1% due to reaching READY 420 ms earlier; post-warmup throughput was unchanged at 1,000 req/s."

If real benchmarks include warmup and queueing, report additional assumptions: a single launch cannot establish a distribution, and **the % ratio depends on the measurement window**. Over 60 minutes of steady execution, a 420 ms difference contributes very little to total requests if steady QPS is truly equal.

## 6. Standalone Java 17+ Program Illustrating the Math

This lab **does not pretend to activate AppCDS automatically**. It verifies the logic of interpreting two configurations' metrics using an **explicitly hypothetical dataset**, avoiding printing incidental benchmark numbers from one JVM. Actual measurements and AppCDS flags are in Sections 7–9.

### 6.1. Save file and compile

Use a supported JDK 17+ (such as JDK 21/25 per organizational policy). Create **`AppCdsPhasesLab.java`**:

```java
import java.util.Locale;

public class AppCdsPhasesLab {
    record Measurements(
            long readyMs,
            long steadyQps,
            long steadyP95Ms) {
    }

    static double reductionPercent(long before, long after) {
        if (before <= 0 || after < 0) {
            throw new IllegalArgumentException(
                    "invalid measurements");
        }
        return (before - after) * 100.0 / before;
    }

    static long completedRequestsInWindow(
            long windowMs, Measurements m) {
        if (windowMs < 0 || m.readyMs() < 0
                || m.steadyQps() < 0) {
            throw new IllegalArgumentException(
                    "invalid inputs");
        }

        long operatingMs = Math.max(0, windowMs - m.readyMs());
        return (operatingMs * m.steadyQps()) / 1_000L;
    }

    public static void main(String[] args) {
        // HYPOTHETICAL illustrative data, not measured results.
        Measurements baseline =
                new Measurements(1200, 1000, 20);
        Measurements archive =
                new Measurements(780, 1000, 20);

        long windowMs = 5000;
        long before =
                completedRequestsInWindow(windowMs, baseline);
        long after =
                completedRequestsInWindow(windowMs, archive);

        System.out.println(
                "startup baseline ms: " + baseline.readyMs());
        System.out.println(
                "startup archive ms: " + archive.readyMs());
        System.out.printf(Locale.ROOT,
                "startup reduction percent: %.1f%n",
                reductionPercent(
                        baseline.readyMs(), archive.readyMs()));

        System.out.println(
                "steady baseline qps: " + baseline.steadyQps());
        System.out.println(
                "steady archive qps: " + archive.steadyQps());
        System.out.printf(Locale.ROOT,
                "steady qps change percent: %.1f%n",
                (archive.steadyQps() - baseline.steadyQps())
                        * 100.0 / baseline.steadyQps());

        System.out.println("steady baseline p95 ms: "
                + baseline.steadyP95Ms());
        System.out.println("steady archive p95 ms: "
                + archive.steadyP95Ms());

        System.out.println("fixed window ms: " + windowMs);
        System.out.println("fixed window baseline requests: "
                + before);
        System.out.println("fixed window archive requests: "
                + after);
        System.out.printf(Locale.ROOT,
                "fixed window gain percent: %.1f%n",
                -reductionPercent(before, after));

        System.out.println("steady throughput unchanged: "
                + (baseline.steadyQps() == archive.steadyQps()));
        System.out.println(
                "cold window improves despite same steady qps: "
                + (after > before
                        && baseline.steadyQps()
                            == archive.steadyQps()));

        try {
            reductionPercent(0, 0);
            System.out.println(
                    "invalid baseline rejected: false");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "invalid baseline rejected: true");
        }

        System.out.println(
                "sample is modeled, not benchmark: true");
    }
}
```

Compile and run:

```bash
javac AppCdsPhasesLab.java
java AppCdsPhasesLab
```

### 6.2. Exact stdout (16 lines)

```text
startup baseline ms: 1200
startup archive ms: 780
startup reduction percent: 35.0
steady baseline qps: 1000
steady archive qps: 1000
steady qps change percent: 0.0
steady baseline p95 ms: 20
steady archive p95 ms: 20
fixed window ms: 5000
fixed window baseline requests: 3800
fixed window archive requests: 4220
fixed window gain percent: 11.1
steady throughput unchanged: true
cold window improves despite same steady qps: true
invalid baseline rejected: true
sample is modeled, not benchmark: true
```

Calculations were verified on a modern JDK, using `Locale.ROOT` for stable decimal formatting. Numbers are **fixtures** in code, not claims of real AppCDS speed on the reader's machine.

### 6.3. What the lab proves and does not prove

**Proves about the math:**
- Launch-to-READY time drops by 35%.
- Steady QPS and P95 stay unchanged.
- Request count in the hypothetical window from launch rises by ~11.1% due to more serving time.
- Cannot compute percentage reduction when baseline is 0; helper rejects that input.

**Does not prove about the VM:**
- By default, the lab does not create a `.jsa` archive.
- It does not measure class loading time on hardware.
- It does not measure real JIT, GC, or CPU.
- It does not prove any specific application will see a 35% reduction.
- It does not rule out AppCDS affecting warmup/steady metrics on other real workloads.

To answer empirical questions, run a real AppCDS benchmark with a fair baseline.

## 7. Setting Up a Real AppCDS Experiment on Modern JDKs

### 7.1. Choosing the right baseline

On many modern HotSpot distributions, the JVM runs with the **default CDS archive** unless configured otherwise. Thus at least three states must be distinguished:

1. **CDS off:** `-Xshare:off`. Useful as a diagnostic control to observe **overall CDS** benefit, but not the best baseline for isolating **AppCDS's** specific impact.
2. **Default CDS:** running the app normally without specifying an application archive; uses the runtime's bundled archive when compatible.
3. **Application archive:** keeping runtime/application identical while loading an archive containing eligible application classes.

**To measure AppCDS's incremental benefit:** compare **2 ↔ 3**. Comparing **1 ↔ 3** combines the effect of re-enabling core-class CDS and application classes, making it hard to attribute how much came from AppCDS.

### 7.2. Creating and using a dynamic CDS archive

On a **HotSpot JDK supporting documented options** (such as JDK 21 per `java` launcher docs, and compatible newer JDK configurations), you can use the template workflow below. Commands require a **real application** having `app.jar` on the classpath and main class `com.example.App`; `--train`/`--one-shot` are **example application-defined arguments**, not built-in JVM options:

```bash
# Step 1: run the app long enough to load representative classes,
# then exit normally so the archive is written.
java -XX:ArchiveClassesAtExit=app.jsa \
     -cp app.jar com.example.App --train

# Step 2: run once to DIAGNOSE whether the archive is used.
java -Xlog:cds=info \
     -XX:SharedArchiveFile=app.jsa \
     -cp app.jar com.example.App --one-shot

# Step 3: baseline with default CDS, no extra app archive.
java -cp app.jar com.example.App --one-shot

# Step 4: candidate with application archive.
java -XX:SharedArchiveFile=app.jsa \
     -cp app.jar com.example.App --one-shot
```

**Note that multi-line commands with `\` are POSIX shell syntax**; in Windows PowerShell write each command on **one line** or use PowerShell's own line continuation. Do not paste trailing `\` into PowerShell expecting Bash behavior.

Cross-shell single-line form once files exist:

```text
java -XX:ArchiveClassesAtExit=app.jsa -cp app.jar com.example.App --train
java -Xlog:cds=info -XX:SharedArchiveFile=app.jsa -cp app.jar com.example.App --one-shot
java -cp app.jar com.example.App --one-shot
java -XX:SharedArchiveFile=app.jsa -cp app.jar com.example.App --one-shot
```

These commands are **integration templates for real apps**, not part of `AppCdsPhasesLab.java`. Replace main class, args, and artifacts with your project's own. If your app uses a fat JAR/nested JAR framework, modular launch, or custom class loaders, follow the workflow supported by that framework and HotSpot version; **do not assume copying `-cp app.jar` will archive all classes**.

### 7.3. Avoid counting archive creation time as production startup time

Archive creation is **training/dump**. It may:
- Load extra classes.
- Consume CPU/I/O/memory.
- Create the archive file.
- Depend on JAR paths and runtime.

If production deployment **creates the archive at build time**, training time **is not part of every production startup**. If a system **creates the archive on every startup**, amortization and cost must be accounted separately. Do not use training run times to claim fast production startup.

### 7.4. Verify the archive is actually used

A sound check goes beyond checking "the command had the flag":
- Inspect `-Xlog:cds=info` / appropriate class load tags for your JVM version.
- Confirm the archive was mapped and target classes came from the archive where expected.
- Watch for warnings on classpath, JDK mismatch, or rejected archives.
- Compare classes present in the archive against classes loaded on typical paths.
- Run smoke tests ensuring behavior is unchanged.

**Do not enable voluminous diagnostic logging during primary timing runs** if logging adds I/O and alters the baseline. Keep a separate verification phase, then disable or balance logging for primary benchmarks.

`-Xshare:on` can help test that CDS must activate, yet Oracle docs note **it is for testing only, not production**: if the archive cannot be used, the JVM may halt startup. For normal operations, pick fallback configs and error policies suited to the JDK version.

### 7.5. Archives are artifacts tied to the application and environment

Do not ship an archive built on a different JDK/OS/architecture into production assuming reuse is safe. Many archive/AOT cache forms carry compatibility conditions on JDK release, app artifacts, paths/classpath, platform, and JVM flags.

A sound build/deploy workflow:
- Create the archive from the exact app and JDK used for deployment.
- Automatically rebuild when changing JARs/libraries/JDK.
- Store archive checksum and provenance.
- Place the archive in a read-only location with proper access permissions.
- Have fallback/rollback if the candidate causes startup issues.
- Verify the archive is actually used, not merely passed on the command line.

## 8. Benchmark Procedure to Avoid Confusing Startup With Steady-State

### 8.1. Define the question before running

Example of a valid objective:

> "On the same container image, CPU quota, and heap, does AppCDS reduce P95 time from process launch → successful HTTP readiness, without degrading throughput or P99 latency after 10 minutes of warmup?"

This question specifies:
- **Primary metric:** P95 startup.
- **Guardrail metrics:** steady RPS and p99 latency.
- **Conditions:** identical image, JDK, CPU/memory, workload, and warmup strategy.
- **Clear measurement point:** readiness endpoint meeting application criteria.

Do not start benchmarking with "which config is faster?" without defining whether "fast" means launch time, full run completion time, or QPS.

### 8.2. Minimum trio of runs

| Run | JVM Options | Role |
| --- | --- | --- |
| A — Normal | Standard config, default CDS may be active | **Realistic baseline** |
| B — AppCDS | Same config A + verified application archive | **Candidate to measure AppCDS** |
| C — CDS off (optional) | Same app/JDK but `-Xshare:off` | Control exploring broader CDS effect, **does not replace A** |

Do not alter GC, `-Xms`, `-Xmx`, JDK distribution, container CPU limit, or classpath in run B if the goal is measuring **solely** the archive impact. If those change, record it as a different experiment and do not attribute all differences to AppCDS.

### 8.3. Measuring startup with an external clock

A shell harness might spawn the process and poll readiness:

```text
t0 = monotonic clock right before spawning process
spawn java <flags> ...
repeat probing readiness at bounded sampling interval
tReady = monotonic clock at first successful readiness
startupDuration = tReady - t0
if timeout or process died -> mark STARTUP_FAILED
```

This is **test harness pseudocode**, not Java code to type in. Using a monotonic clock avoids system clock jumps, and poll intervals must be small enough relative to target differences. For example, polling once per second makes it hard to verify a 100 ms shift.

When a service has warm caches or external DB dependencies, ensure dependency states across runs are fair. Application "cold start" **does not necessarily** mean OS page cache is also cold: disclose whether cache state was controlled.

Do not use `System.nanoTime()` at the top of `main` alone as end-to-end startup because it **misses JVM bootstrap and pre-`main` work**. Time-to-ready must be measured externally or via coordinated tracing anchored at launch.

### 8.4. Measuring warmup separately

After READY, apply representative load:
1. Keep dataset and request mix fixed.
2. Issue requests across consecutive windows, e.g., every 1–5 seconds.
3. Record throughput, CPU, GC, latency, and errors for each window.
4. Predefine the **stability** condition, e.g., 5 consecutive windows within ±5% of reference throughput with zero errors.
5. Report `time-to-stable` from a clear anchor (launch or READY).

The ±5%/5-window rule is an **example benchmark harness policy**, not an AppCDS property or a JDK technical definition of "warmup done." If workloads drift, use a more appropriate stability detector.

### 8.5. Measuring steady-state throughput properly

After warmup:
- Run the load generator at one or more defined offered load levels.
- Record **successful response count** and measurement duration (seconds).
- Record concurrency, errors/timeouts, CPU utilization, GC pauses, and DB latency.
- Exclude cold requests/lazy initialization from the steady window.
- Compare P50/P95/P99 latency at the **same offered load** or across the full load curve, not on a few random requests.
- Do not drive the load generator into CPU saturation and conclude the server failed to improve.
- Do not measure QPS by **sent** requests if many timed out; count successfully completed requests.

If baseline/candidate throughput are closer than run-to-run noise, the reasonable conclusion is "**no reliable improvement observed** under test conditions," rather than claiming "the two builds are always equal for every app."

### 8.6. Repeat and report distributions

Startup is influenced by file cache, JIT thread scheduling, CPU throttling, I/O, and external services. Perform **multiple launches** per configuration, alternating or randomizing A/B order to prevent later-run advantages.

Report:
- Iteration count `N`.
- Median, p95, min/max if appropriate, spread/variance, and failure count.
- Tool/harness, timeout, polling frequency.
- JDK build, vendor, OS, CPU quota, memory limit, GC, JVM flags.
- Archive coverage, paths exercised during training.
- Dataset, load generator, and concurrency.

**Never** use a single sample `900 ms vs 850 ms` as strong proof of a 5.6% gain if system noise exceeds that gap.

## 9. Example Report Separating Metrics Correctly

The table below is a **hypothetical sample result** for practicing interpretation, not measurements from a real project:

| Metric | Baseline A | AppCDS B | Interpretation |
| --- | ---: | ---: | --- |
| Startup median | 1,200 ms | 780 ms | B is 420 ms faster (35%) |
| Startup p95 | 1,380 ms | 930 ms | P95 startup dropped; need N and measurement conditions |
| Time from READY to steady | 6.0 s | 5.9 s | Nearly equivalent; cannot claim peak JIT speedups |
| Steady throughput | 1,000 RPS | 995 RPS | 0.5% diff, check noise |
| Steady P95 latency | 20 ms | 20 ms | Unchanged in sample |
| Steady error rate | 0.0% | 0.0% | No errors observed |
| PSS of a 4-JVM group | 1,600 MiB | 1,460 MiB | Potentially less physical memory; understand shared-page measurement |
| 5-second cold window | 3,800 requests | 4,220 requests | Count can rise because pre-READY time decreased |

With this hypothetical dataset, a sound conclusion is:

> "AppCDS improved startup time and may reduce multi-JVM memory footprint; in steady-state measurements, there is no evidence of significant throughput gain. The request count gain in the 5-second window stems from reaching READY earlier, not from increased request-processing speed."

Do not declare "AppCDS speeds up the entire application by 35%," since 35% is only the **reduction rate of one metric**: startup.

### 9.1. Why record CPU and GC as well?

If the candidate uses less CPU during startup, a Kubernetes cluster may start multiple replicas concurrently while hitting quotas less often. That can indirectly improve total rollout completion time. Yet if steady-state CPU is saturated by SQL or algorithms, the app may gain no additional QPS.

Conversely, differing heap or GC between A/B can impact steady throughput far more than CDS. Without holding them constant, causal attribution is lost.

### 9.2. Workload priorities determine value

| Workload | How Valuable Is Startup Benefit? | How Valuable Is Steady Throughput? |
| --- | --- | --- |
| CLI tool running hundreds of ms to seconds | Very worthwhile | Often less critical due to short runtime |
| Serverless/scale-to-zero | Usually critical for cold starts | Still important for long/high-request invocations |
| Microservice with frequent pod churn | Important for rollouts/autoscaling | Important under sustained load |
| Service running continuously for weeks | Startup cost is heavily amortized | Usually the primary KPI alongside latency and cost |
| Batch job processing 10,000 records | Depends on job length; time-to-first-work may matter | Dominates when record processing is most of total time |
| Many JVMs on the same node | Startup and shared metadata help | Depends on CPU/GC and node-wide concurrency |

Proper optimization decisions follow the application's **SLOs** rather than blindly applying the same JVM flag to every project.

## 10. Shared Memory: Signals to Measure and Common Pitfalls

### 10.1. What does CDS share?

An archive contains class data that can be memory-mapped into read-only pages or metadata regions shareable across compatible JVMs. When multiple JVMs share an archive, the system can save physical memory compared to each process holding all identical metadata itself.

However:
- Each JVM still has private heap, stacks, JIT code cache, native allocations, connection pools, and runtime data.
- An application may allocate far more heap than the metadata saved.
- Not every class resides in the archive.
- Not every memory mapping is physically shared in all circumstances.

### 10.2. RSS, PSS, USS must be understood correctly

- **RSS (Resident Set Size):** resident pages attributed to a process; shared pages can be counted in **each** process's RSS, so summing RSS across multiple JVMs can double-count physical memory.
- **PSS (Proportional Set Size):** divides shared page costs proportionally; often useful on Linux when evaluating total physical-memory footprint of sharing processes.
- **USS (Unique Set Size)/private pages:** approximates pages belonging solely to that process; useful when needing to know non-shared resource usage per JVM.

Metric names/availability vary by OS/tool; no single standard Java API guarantees a portable PSS/USS table. Windows Task Manager, Linux `/proc`, cgroup memory, and container tools can report differing scopes. Read the tool's definition rather than staring at a single "memory" number.

### 10.3. Why might RSS fail to drop even when AppCDS helps?

When an archive is memory-mapped, many pages can enter each process's working set. Total displayed RSS across processes may **appear not to drop much**, or even rise, even while shared pages require only one physical copy.

Therefore, to evaluate multi-JVM footprint reduction targets:
1. Run the same number of replicas on the same node/OS.
2. Measure total actual memory from OS/cgroup and PSS/USS if available.
3. Record shared/private pages and archive mappings.
4. Keep heap, load, GC, thread count, and app caches identical.
5. Never compare one AppCDS JVM against four baseline JVMs and draw conclusions.

## 11. JIT, GC, and AOT Cache: Do Not Lump Everything Into AppCDS

### 11.1. Traditional AppCDS is not an AOT native-image or JIT compiler

AppCDS focuses on reusing pre-prepared class information; it **does not replace** the JIT mechanism optimizing hot code at runtime. Other techniques have distinct goals:

| Technology/Lever | Primary Target | Do Not Confuse With |
| --- | --- | --- |
| CDS/AppCDS | Class data, startup, and metadata sharing | Optimized machine code of all hot paths |
| JIT tiered compilation | Profile-guided method optimization | Loading classes from an archive |
| GC tuning | Adjusting throughput, pauses, heap behavior | Speeding up class parsing via archive |
| Algorithm/SQL/cache improvements | Reducing per-request business cost | JVM startup |
| JDK 24+ AOT cache (Leyden) | Saving extra ahead-of-time work, can reduce startup/warmup | Automatically equivalent to traditional AppCDS flags or native-image |
| JDK 25 AOT method profiling | Feeding training profiles to JIT earlier, improving warmup | Guaranteeing steady QPS rises by a fixed percentage |

These are differences in **mechanism**, not claims that two technologies never influence each other's metrics. Together they can affect early latency, memory, CPU, and cluster serving capacity.

### 11.2. Modern capabilities of JDK 24/25

Per published JDK documents:
- **JDK 24 — JEP 483:** *Ahead-of-Time Class Loading & Linking* builds upon CDS technology, saving loaded/linked class state in an **AOT cache** to further cut pre-startup work.
- **JDK 25 — JEP 514:** simplifies cache creation via `-XX:AOTCacheOutput=...` in eligible scenarios.
- **JDK 25 — JEP 515:** AOT method profiling carries training method profiles into the cache so JIT can optimize earlier, especially helpful for **warmup**.
- Future JDK releases may keep improving mechanisms; consult the exact deployed JDK when picking flags.

Example template **for JDK 25 with AOT Cache**, distinct from traditional `ArchiveClassesAtExit` commands:

```text
# Training run creating AOT cache on app exit:
java -XX:AOTCacheOutput=app.aot -cp app.jar com.example.App --train

# Deployment run using cache:
java -XX:AOTCache=app.aot -cp app.jar com.example.App --one-shot
```

These two lines **are not standalone** because they need `app.jar` and user-defined arguments. They illustrate the workflow documented for JDK 25, not syntax guaranteed on JDK 17/21. Check specific JDK/GC/OS documentation and regenerate the cache when JDK or application build changes.

**Key takeaway when reading results:** if using AOT Cache with **method profiles**, a warmup improvement may stem from **AOT profiling** rather than purely from AppCDS class metadata. Benchmark reports must list all flags and JDK version so readers know the likely causes.

### 11.3. Do not compare AppCDS/JDK 21 against AOT/JDK 25 and attribute the gap to the archive

If you compare:
- Baseline Java 21, default CDS.
- Candidate Java 25, AOT cache.

you changed simultaneously:
- JDK version, JIT, GC, and other JVM optimizations.
- Archive/cache mechanism.
- Runtime/library capabilities and class path behavior.

When the candidate is faster, **you cannot attribute the entire difference to AppCDS**. To isolate effects:
- Compare two states with/without one optimization on the **same JDK**.
- Run a separate experiment for the JDK upgrade itself.
- If combining CDS/AOT, design a factorial matrix across valid JDK-supported configs.

## 12. Common Benchmarking Pitfalls

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Running a 5-second batch and calling jobs/5s "steady throughput" | Beginning includes startup | Separate startup and post-warmup windows |
| Claiming AppCDS "boosts throughput 35%" from 35% startup reduction | Two different quantities | Report startup reduction and steady QPS separately |
| Measuring only from start of `main` | Misses JVM bootstrap before `main` | Use an external process timer |
| Using framework "started" log as READY before DB/health is ready | Wrong milestone chosen | Define readiness with required functional checks |
| Comparing `-Xshare:off` to custom archive as "AppCDS's sole gain" | Baseline disables default CDS too | Compare default CDS against custom app archive |
| Not knowing whether JVM used the archive | JVM may fall back or skip | Check `-Xlog:cds=info` and class load logs |
| Enabling `-Xlog:class+load=trace` on only one side of primary benchmark | Logging adds asymmetric overhead | Diagnose separately or match logging evenly |
| Creating archive with workload calling only `main` without main flow | Insufficient coverage, low benefit | Representative training of startup/request paths |
| Counting archive creation time into every startup | Wrong cost model if built at build time | Report training cost and deployment startup separately |
| Changing JDK, GC, or heap alongside archive | Fails to isolate cause | Hold controls equivalent |
| Single run only | CPU/page cache/load scheduling noise | Multiple iterations, alternate A/B, report distributions |
| Comparing RPS below both configs' capacity | Fails to reveal limits | Measure load curve, p95/p99, and error rate |
| Counting total sent requests, ignoring successes | Timeouts/5xx skew numbers | Count successful completions |
| Using `System.currentTimeMillis()` for monotonic timers | Wall clock can jump | Harness monotonic clock |
| Claiming JIT code is AOT-compiled just because AppCDS is used | AppCDS is not AOT compiled code | Distinguish JIT, CDS, and modern AOT cache |
| Summing process RSS as true physical RAM cost | Shared pages are double-counted | Inspect PSS/USS and cgroup totals |
| Using old archive after updating JAR/JDK | Archive/cache may be incompatible | Regenerate and verify on every build |
| Enabling `-Xshare:on` in production to force archive | JVM may halt if archive unusable | Use policy-appropriate mode; `-Xshare:on` for testing |
| Treating old benchmark numbers as permanent performance promises | JVM/app/workload change | Re-benchmark on actual release builds |

## 13. Self-Check Questions

### 13.1. Can AppCDS reduce launch → READY time while leaving steady RPS unchanged?

**Yes.** AppCDS can eliminate part of initial class loading overhead, yet post-warmup execution speed may remain bounded by the same optimized code, CPU, GC, or I/O. No invariant forces steady throughput to scale up correspondingly.

### 13.2. If an application lives only 3 seconds, can AppCDS be beneficial?

**Potentially very beneficial**, because startup represents a large share of its entire lifecycle. Still, measure end-to-end task completion; do not claim every operation speeds up due to the archive.

### 13.3. If steady-state P99 improved, is it definitely due to AppCDS?

**Not necessarily.** It could stem from GC differences, load, CPU count, caches, cgroup throttling, or scheduling shifts. Run A/B under identical conditions and check repeatability for stability.

### 13.4. If RSS did not drop, does AppCDS have zero memory effect?

**Insufficient evidence.** Shared pages may be counted in multiple processes' RSS. When targeting host physical memory, inspect PSS/USS, private/shared mappings, cgroup totals, and tool documentation.

### 13.5. If the JVM already has a default CDS archive, is an AppCDS archive still needed?

Depends on need. Default CDS already helps JDK classes; an application archive can cover additional application classes, further reducing startup work. Archive build/operational costs and compatibility must be weighed. Not every app gets big enough gains.

### 13.6. Should `-Xshare:off` be used in production to measure "without AppCDS"?

It can be used in controlled benchmark environments, yet `-Xshare:off` disables **all CDS**, shifting the baseline across more components. When the goal is measuring incremental AppCDS, compare default CDS against the custom application archive. Never silently alter production policy for a test.

### 13.7. Does 35% faster startup mean long-term CPU cost drops 35%?

**No.** Startup CPU may be saved while steady CPU cost per request stays unchanged. Measure startup CPU-seconds and steady resource cost separately.

### 13.8. Can warmup shorten even when peak throughput stays unchanged?

**Yes.** The app reaches peak sooner while the peak ceiling remains identical. AOT method profiling in JDK 25 illustrates why time-to-peak must be measured separately from peak QPS.

## 14. Practical Exercises With Solutions

### Exercise 1 — Analyzing startup and throughput

Baseline reaches READY after 1,200 ms, AppCDS reaches READY after 780 ms. Both reach 1,000 RPS after warmup. What are the startup reduction and steady QPS gain percentages?

**Answer:** Startup drops `(1200−780)/1200×100=35%`. Steady QPS rises `0%`. There is no reason to treat the two quantities as one.

### Exercise 2 — Window measured from launch

Under an ideal no-warmup model, within 5 seconds of launch how much serving time exists if READY occurs after 1.2 seconds versus 0.78 seconds?

**Answer:** 3.8 seconds and 4.22 seconds. At 1,000 RPS, at most 3,800 and 4,220 requests respectively, a 11.1% increase within the window, **not steady-state RPS**.

### Exercise 3 — Distinguishing two measurement methods

One benchmark starts counting when the app receives its first request and ends 30 seconds after warmup. Another starts when spawning the process and ends after 30 seconds. Do they measure the same quantity?

**Answer:** No. The second mixes startup with processing time; both must explicitly state start/end boundaries. The resulting number must not be casually labeled "steady throughput."

### Exercise 4 — Wrong baseline

An engineering team compares `java -Xshare:off ...` against `java -XX:SharedArchiveFile=app.jsa ...` and reports "net AppCDS gain." What is wrong?

**Answer:** A disables default CDS too; B can use both default and app archives. The difference does not isolate the incremental effect of application classes. Use default CDS on the same JVM/app as the baseline to measure the application portion.

### Exercise 5 — Time-to-ready from `main`

Why does calling `System.nanoTime()` on the first line of `main` and subtracting at the end of init fail to equal launch-to-READY?

**Answer:** It excludes pre-`main` time like process creation and JVM bootstrap. You need an external timer or tracing/harness anchored at launch.

### Exercise 6 — Throughput and p95

A candidate shows better first-request P95 latency while steady RPS is unchanged. Should AppCDS be considered useless?

**Answer:** No. For cold-start-sensitive workloads, first-request improvement is valuable. Still, report the accurate metric and verify the gap across repeated runs.

### Exercise 7 — JIT and CDS

AppCDS stored many classes in the archive. Does that mean the hottest compute method is compiled to optimized native code before the app starts?

**Answer:** Not a feature guaranteed by **traditional AppCDS**. JIT and newer AOT profiling/cache mechanisms serve different roles; identify the exact version and flags actually in use.

### Exercise 8 — Memory sharing

Four JVMs share an archive; total RSS drops little while total PSS drops clearly. Is there a contradiction?

**Answer:** No. Shared pages can be counted in each process's RSS, whereas PSS apportions shared pages. Read the tool's accounting method and observe host/cgroup totals.

### Exercise 9 — Archive not used

The app ran with `-XX:SharedArchiveFile=app.jsa`, yet logs show the archive was rejected. Should you record "tested AppCDS successfully"?

**Answer:** No. Before interpreting benchmarks, confirm the archive was genuinely used, not merely passed on the command line. If rejected, fix config/training within permitted scope and rerun as a fresh experiment.

### Exercise 10 — JDK change test

Baseline uses JDK 21, candidate uses JDK 25 with AOT method profiling. Can better warmup be attributed to Java 10 AppCDS?

**Answer:** No. JDK/JIT/GC and cache technology all changed simultaneously. You need a same-JDK control, and if comparing JDKs, label it a runtime upgrade test.

### Exercise 11 — Effect in a long-lived service

A service runs for 7 days, saving 400 ms at startup while peak QPS is unchanged. Where is the largest improvement expected?

**Answer:** Mainly on restarts/rollouts/cold starts and potentially shared-memory footprint. Over 7 days of steady load, 400 ms of startup is a tiny fraction. Still measure to decide whether archive operational overhead pays off.

### Exercise 12 — Different configurations

AppCDS B was given a 4-core CPU quota, while baseline A had only 2 cores. Result: B increased peak RPS by 30%. What can be concluded?

**Answer:** You cannot attribute the gain to AppCDS. CPU quota is a confounding variable. Hold CPU quota and major conditions equal and re-measure.

### Exercise 13 — The 11.1% increase in the model example

Why does 4,220 requests vs 3,800 requests in the same launch-to-5s window not prove steady throughput increased?

**Answer:** Because pre-READY time differed. Both configs processed at 1,000 RPS once active; only total active serving seconds within the window differed.

### Exercise 14 — Checking current documentation

When running on JDK 25 and aiming to optimize warmup under Project Leyden, should you confuse `-XX:AOTCacheOutput` with `-XX:ArchiveClassesAtExit`?

**Answer:** No. They belong to mechanisms/workflows documented across different stages of CDS/AOT. Use exact flags supported by your HotSpot version, verify compatibility, and document exact configs in reports.

## 15. Code Review and Performance Review Checklist

- [ ] Chosen the right metric for the problem: startup, first response, warmup, steady QPS, tail latency, or footprint.
- [ ] Remembered AppCDS from Java 10 primarily supports class archives, startup, and memory sharing.
- [ ] Never promised steady-state throughput rises merely because class loading got faster.
- [ ] Used time-to-ready measured from **process launch**, not only from the start of `main`.
- [ ] If warmup matters, defined how reaching steady state is confirmed.
- [ ] If throughput matters, measured successful operations/second post-warmup with offered load and error rate.
- [ ] Never mixed cold-window completed requests with steady QPS.
- [ ] Compared **default CDS** baseline against **AppCDS archive** candidate when isolating application benefit.
- [ ] Used `-Xshare:off` only as a clearly noted control when needed.
- [ ] Kept JDK, vendor, application artifact, classpath, CPU quota, GC, heap, OS, and dependencies identical.
- [ ] Verified archive usage via logs in a diagnostic run; never inferred solely from flags.
- [ ] Built archive with a representative training workload, not just loading unused classes.
- [ ] Excluded archive creation time from each startup if the archive is built at build time.
- [ ] Regenerated archive/cache when changing JDK, application build, or key compatibility conditions.
- [ ] Measured multiple launches, alternated A/B order, reported distributions and variance.
- [ ] Never measured steady throughput on a saturated load generator.
- [ ] Reported CPU, GC, p95/p99 latency, error rate, and memory alongside primary metrics.
- [ ] Evaluated PSS/USS/shared mappings when caring about multi-JVM footprint, not just summed RSS.
- [ ] Distinguished traditional AppCDS from JDK 24/25 AOT Cache and JEP 515 AOT profiling.
- [ ] Avoided `-Xshare:on` in production just to force the archive to activate.
- [ ] Used `AppCdsPhasesLab.java` to verify the 16 **modeled result** lines, not as a real benchmark.
- [ ] Based final conclusions on **SLOs and measured data** of the specific application.

## 16. Conclusion

**AppCDS can help the JVM start up and become ready to serve sooner, while sharing part of class metadata across JVMs. That does not equate to optimizing throughput once code has warmed up.** Gains in a short time window can rise from spending less time waiting on startup, even while **steady-state requests/second remain unchanged**.

When evaluating, separate startup → warmup → steady state, control against default CDS, verify the archive is actually used, and measure repeatedly in the same environment. On newer JDKs, **AOT class loading/linking and AOT method profiling** also exist — mechanisms that can reduce warmup differently from traditional AppCDS. Do not collapse everything into "AppCDS increases throughput"; state **which metric improved, by how much, and under what measurement conditions**.

## 17. Official and Practical References

- [OpenJDK JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310): motivation and scope of AppCDS from Java 10.
- [Oracle Java SE 25 — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html): CDS/AppCDS, startup, footprint, default archive, and `-Xshare`.
- [Oracle Java SE 25 — The java Command / Application Class Data Sharing](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#application-class-data-sharing): `-XX:ArchiveClassesAtExit`, `-XX:SharedArchiveFile`, CDS archive, classpath restrictions, and logging.
- [Oracle Java SE 25 — The java Command / Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#ahead-of-time-cache): AOT cache mechanism and JDK/platform/application compatibility conditions.
- [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): loaded/linked classes in AOT cache since JDK 24.
- [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simplifying AOT cache creation in JDK 25.
- [OpenJDK JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): transferring early profiles to AOT cache to improve warmup.
- [Inside Java (Oracle, 2026) — Run Into the New Year with Java’s AOT Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/): training/assembly/deployment workflow and notes on measuring startup/warmup.
- [Oracle Java SE 25 — JVM Performance Tuning Examples](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#performance-tuning-examples): distinguishing throughput and response-time goals in HotSpot.
- [Red Hat Developer — Speed up Java application startup time with AppCDS](https://developers.redhat.com/articles/2024/01/23/speed-java-application-startup-time-appcds): practical example of potential startup improvements; figures apply only to the measured workload.