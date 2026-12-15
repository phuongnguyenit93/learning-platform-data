# Comparing Equivalent Workloads Before Drawing Conclusions on Parallel G1 Full GC Performance (Java 10+)

## 1. Goal: Measuring the Right Thing Under Truly Equivalent Load

When evaluating Java 10's **Parallel Full GC for G1** improvement, a tempting yet flawed conclusion is: "after upgrading the JDK, one Full GC was shorter, so the application is faster." There is not enough basis. If the before/after environments process **different request counts, data sizes, heap occupancy levels, or CPU thread counts**, the numbers are not measuring the same problem.

**Problem to solve:** design an **equivalent-load** experiment to separate:

1. **Effectiveness of a single Full GC:** application pause duration during `Pause Full (G1 Compaction Pause)` events.
2. **Overall impact on the application:** throughput, percentile latency, total GC time, CPU, and memory usage.
3. **Likelihood of Full GC occurring:** Full GC count per unit time or per unit of work.
4. **Resource cost of parallelization:** CPU consumed, contention, memory pressure, and impact on other GC types.

**Draw performance conclusions only when both configurations process an equivalent workload in a controlled environment with sufficiently reliable data.** If no Full GC occurred in a test run, **you cannot use that run to assert parallel Full GC is faster**.

Examples use Java 17+ and current HotSpot/G1. Java 10 is cited as the milestone introducing the enhancement, **not advice to run Java 10—which is past standard support—in production**.

## 2. Background: What Did JEP 307 Change, and What Did It Not Change?

G1 (Garbage-First) is a garbage collector balancing throughput and latency, typically dividing the heap into **regions** and prioritizing reclamation via incremental collections:

- **Young GC:** reclaims young regions, usually a shorter stop-the-world (STW) pause than Full GC.
- **Mixed GC:** reclaims young regions alongside selected old regions after marking.
- **Concurrent marking:** performs part of its work while the application keeps running.
- **Full GC:** collects/compacts the entire heap as a **last-resort fallback** when normal reclamation cannot keep pace with memory pressure.

Before Java 10, G1's Full GC approach had critical work running single-threaded. **OpenJDK JEP 307 — Parallel Full GC for G1**, introduced in **Java 10**, parallelized the Full GC algorithm to cut long pause times when whole-heap compaction is required.

**Points to remember firmly:**

- "**Parallel**" here means multiple GC workers can handle the work together, **not that the application keeps running during Full GC**: G1 Full GC remains a **stop-the-world pause**.
- G1 is designed to **avoid Full GC**; a good target is usually preventing the system from hitting Full GC rather than just shortening a Full GC event.
- `-XX:ParallelGCThreads` can influence parallel worker counts in **Young/Mixed and Full GC pauses**, so changing that flag **does not isolate the Full GC mechanism alone**.
- A newer JDK also brings changes to JIT, G1 ergonomics, heap/region defaults, Java APIs, class loading, and libraries; comparing two JDKs and attributing the entire difference to JEP 307 is wrong.
- G1 is the default garbage collector on many current HotSpot setups; it can be selected explicitly with `-XX:+UseG1GC` for measurements.

**Proper study rule:** JEP 307 is the **historical milestone of a feature still present in modern G1**. When evaluating newer versions, focus on **production workloads and current GC logs**, rather than reusing outdated assumptions that G1 Full GC today runs single-threaded.

## 3. Why Doesn't a Faster Full GC Automatically Mean a Better Application?

Suppose two systems are measured under different conditions:

| Run | Requests/sec | Observed Full GC Pause | Context |
| --- | ---: | ---: | --- |
| A | 300 | 600 ms | Lighter input, fewer requests |
| B | 100 | 200 ms | Fewer requests, smaller live set |

**You cannot conclude B is better** just because 200 ms is less than 600 ms. Doing less work, B's heap may hold fewer live objects and have less data to compact.

The opposite also happens often: B handles more requests, causing **Full GC to happen many times**; even though each pause is shorter, total STW time can grow.

Example of **hypothetical figures for explanation only**, not benchmark results:

| Metric Over the Same 10 Minutes | A | B |
| --- | ---: | ---: |
| Full GC count | 2 | 8 |
| Duration per Full GC, e.g., uniform | 400 ms | 180 ms |
| Total Full GC pause | 800 ms | 1,440 ms |

B has **shorter individual pauses**, yet **greater total Full GC downtime**. And if p99 request latency worsens, a single isolated improvement in GC is not enough to declare a win.

An evaluation must hold **inputs and test conditions equal** first, then analyze trade-offs across latency, throughput, and resource cost.

## 4. Defining "Equivalent Load" by System Type

No single number like "equal thread count" describes every workload. Equivalent load means **the same business work to complete, the same arrival pattern, and the same resource limits**.

### For HTTP Services

Keep identical:

- **Actively offered load:** requests/second or transactions/second under a defined scenario.
- **Request type distribution:** GET/POST ratio, read/write endpoints, fast/slow requests.
- **Payloads:** request/response sizes, input data, record counts, cache hit/miss ratios.
- **Concurrency:** connection counts, independent clients, request arrival schedule, queue policies.
- **State:** DB data, cache warming, sessions, user count, persistence.
- **Duration:** warm-up, measurement window, cool-down between runs.

Fixing **100 virtual users** does not guarantee equivalent load: if app B responds faster, 100 closed-loop users can send **more requests per second**, changing work volume and object allocation rate. To compare latency at the **same offered load**, use a request distribution with a **target send rate independent of response time**, within the load tool's capabilities.

### For Batch/CLI

Keep identical:

- **Same input dataset**, sizes, and processing order.
- **Same task counts**, item sizes, error rates, and I/O operations.
- **Same application worker count** and business-layer parallelism.
- **Same retry, timeout, cache, and checkpoint policies**.
- **Same storage/network conditions**, or controlled simulation thereof.

If A processes 1 million records and B processes 500 thousand, do not directly compare "GC time" and draw conclusions about the collector.

## 5. Variables to Hold Constant vs. Variables Allowed to Vary

Checklist for a **controlled A/B experiment**:

| Variable Group | What Must Stay Equivalent | Why It Affects GC |
| --- | --- | --- |
| Application code | Same commit, JAR, dependencies, and business config | Alters allocation and object retention |
| JDK/runtime | Same vendor and build when comparing a single VM flag | Changes JIT, G1 ergonomics, implementation |
| Collector | `-XX:+UseG1GC` on both if evaluating G1 configs | Different collectors have different mechanisms |
| Heap | Same `-Xms`/`-Xmx`, region settings if configured | Alters footprint and live-set headroom |
| CPU | Same real cores, cgroup CPU quota, contention | Alters mutator and GC worker speeds |
| RAM/container | Same memory limit, swap, page size, host conditions | Alters OS/memory pressure |
| Request mix | Same endpoint proportions and payloads | Alters allocation rate and survival |
| Data state | Same data/caches/dependencies | Alters live object count and request time |
| Rate and duration | Same offered load and measurement window | Cannot compare GC counts across different loads |
| Other GC flags | Change only **one defined experimental variable** | Prevents confounding from multiple changing options |
| JVM warm-up | Same JIT, cache, and class-loading warm-up | Prevents startup from skewing steady state |
| Logging/profiling | Same `-Xlog`/JFR and sampling settings | Prevents uneven observation overhead |
| Host/time | Same machine class or randomized/alternating A/B runs | Mitigates noisy neighbors, thermals/CPU frequency |

**Important note on `-XX:ParallelGCThreads`:** if test A uses `1` and B uses `4`, keep **all other flags** identical. However, this flag alters GC parallelism generally; **it does not only affect Full GC**. Thus you can evaluate the effect of the **worker setting**, yet cannot automatically attribute every change in throughput or young pauses to "Java 10's Parallel Full GC."

Some defaults are auto-tuned by the JVM based on CPU/heap. Never assume two containers with "4 vCPUs on paper" receive the same real CPU quota or use the exact same worker count in the JVM. Check startup logs and environment.

## 6. Choosing the Measurement Question Before Running Benchmarks

Before capturing logs, write down a testable question.

**Example of a sound question:**

> At 1,000 requests/second with the same endpoint mix, on the same runtime and resources, does configuration B lower p99 latency without increasing Full GC frequency, GC pause time, and CPU to unacceptable levels?

Or:

> On the same heap/live set, when Full GC actually occurs, does configuration B shorten `Pause Full (G1 Compaction Pause)` duration across enough events for confidence, without degrading overall throughput?

**Example of an unclear question:** "Is newer Java faster?" because it fails to specify where it is faster: single operations, requests/second, p99, startup time, a single pause, or CPU cost?

Define **acceptance criteria** before seeing results. For example: p99 below SLO and throughput dropping no more than policy allows. Never pick criteria after seeing measurements just to declare B the winner.

## 7. Fixed Load or Peak Load?

Distinguish two test styles:

### A. Fixed Offered Load — For Comparing Latency and GC at Equal Demand

For example, a driver sends a steady `500 req/s` with the same request distribution regardless of whether A or B responds quickly or slowly. While both sustain **500 req/s** over an equal window, you can compare:

- p50/p95/p99 latency;
- Full GC count over an identical measurement interval;
- total STW time, CPU, and heap behavior;
- request error/timeout rate.

If one setup fails to sustain the load, record backlogs, queueing, timeouts, and drops — **do not only sample successful requests**. Load tools must avoid **coordinated omission** errors (skipping requests that should have arrived while the system was stalled).

### B. Maximum Sustainable Throughput — For Comparing Processing Capacity

Ramp offered load in structured steps and observe saturation throughput while still meeting error-rate and latency SLOs. The outcome is **capacity**; here configurations intentionally process different requests/sec.

**Do not mix A/B results:** if in a throughput test B processed more requests, directly comparing raw Full GC counts between A and B **without normalizing for work done and live set** can lead to false conclusions.

Both test styles are valuable yet answer **two different questions**.

## 8. Live Set, Allocation Rate, and Promotion Drive GC Pressure

Especially when studying G1 Full GC, "same operation count" is sometimes insufficient:

- **Allocation rate:** bytes allocated per second. The same 100,000 requests can produce different object volumes if inputs differ.
- **Live set:** data still referenced after GC. A heap holding more live objects forces compaction to process more data.
- **Object lifetime:** ratio of short-lived vs. long-lived objects drives promotion and old-generation occupancy.
- **Humongous objects:** objects large relative to a G1 region follow special allocation/handling rules and can raise fragmentation/Full GC pressure.
- **Heap occupancy at GC start:** two Full GCs starting at different occupancies are not equivalent cases.
- **Allocation bursts:** sudden traffic spikes alter concurrent marking cadence and evacuation demand.

To compare the duration of **a single Full GC**, record at least **before/after memory, old occupancy, humongous region count, and Full GC cause**. If A compacts 2 GiB of live objects while B compacts 200 MiB, shorter duration in B proves neither a better algorithm nor a better configuration.

Do not force every benchmark to "achieve a Full GC at all costs" by allocating endlessly, as the program may OOM or distort what is being measured. You can run stress tests in an isolated environment if evaluating **failure/recovery paths**, yet keep them separate from benchmarks guiding production decisions.

## 9. Metrics to Collect Together

| Metric | Interpretation | Note |
| --- | --- | --- |
| Throughput | Requests/sec, transactions/sec, records/sec | Must know work volume and error rate |
| p50 latency | Typical request experience | Does not represent tail latency |
| p95/p99/p99.9 | Tail latency and long-pause impact | Needs enough samples and timeout/queue accounting |
| Full GC count | Frequency of hitting the fallback mechanism | Normalize by equal time/load |
| Full GC pause duration | Pause time of Full GC events | Include only `Pause Full`, not Young |
| Full GC total pause | Cumulative pause time from Full GC | Count × pauses, from real logs |
| All GC STW total | Total pause time across Young/Mixed/Full and other GC pauses | Do not inspect Full GC alone |
| Old/heap occupancy | Pressure, live data, and reclaimability | Same heap with different live set is still unfair |
| Humongous regions | Large-object pressure/fragmentation | Track via suitable logs |
| CPU utilization | Mutator and GC worker cost | Parallel GC work can consume more CPU |
| RSS/container memory | Process and container memory level | `-Xmx` is not total RSS |
| Allocation/promotion rate | Why GC happens | Needs appropriate telemetry/profiler/JFR |
| Error/timeout rate | Did the service finish the work? | Do not drop failed requests from comparisons |

**Do not look only at average GC pause.** A single multi-second Full GC can hurt request p99/p99.9 while the average across hundreds of young pauses stays tiny.

**Do not look only at request p99** without checking Full GC logs: if zero Full GCs occurred during the test window, p99 differences come from other causes and cannot automatically be credited to JEP 307.

## 10. Capturing GC Logs with Current Unified Logging

With HotSpot/JDK 17+, Unified Logging `-Xlog` is the proper tool for viewing G1 events and phases. Example running the same program under two configs:

```bash
java -XX:+UseG1GC -Xms128m -Xmx128m \
     -XX:ParallelGCThreads=1 \
     -Xlog:gc*,gc+phases=debug:file=gc-A.log:uptime,level,tags \
     G1ComparableLoadDemo
```

```bash
java -XX:+UseG1GC -Xms128m -Xmx128m \
     -XX:ParallelGCThreads=4 \
     -Xlog:gc*,gc+phases=debug:file=gc-B.log:uptime,level,tags \
     G1ComparableLoadDemo
```

These two commands illustrate shells supporting `\` line continuation, after compiling `G1ComparableLoadDemo.java`. They use the **same workload and heap**, varying only `ParallelGCThreads`.

**Important warning:** this tests **the impact of worker-count settings on the same JDK**, **not** an exact reproduction of Java 9 → 10 improvements. `-XX:ParallelGCThreads` also affects **Young/Mixed pauses**, so when differences appear, inspect each event type individually.

In GC logs, you may encounter:

```text
GC(17) Pause Young (Normal) (G1 Evacuation Pause) ...
GC(18) Pause Young (Mixed) (G1 Evacuation Pause) ...
GC(19) Pause Full (G1 Compaction Pause) ...
```

These are **recognition patterns** with parameter fields omitted, **not standard stdout of the demo program**. Inspect the actual log lines: each carries timestamp, tags, GC ID, cause, before/after heap, and duration per JDK version.

Distinctions:

- `Pause Young` is not Full GC.
- `Pause Young (Mixed)` is also not Full GC, even though it reclaims old regions too.
- `Pause Full (G1 Compaction Pause)` is the event to isolate when evaluating the Full GC path.

The current Oracle G1 Tuning Guide instructs using `-Xlog:gc*=debug` when diagnosing and identifying Full GC via **`Pause Full (G1 Compaction Pause)`**.

### Checking Worker Configuration in the JVM

You can inspect flags on a running process with the JDK's `jcmd` tool:

```bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
```

`<pid>` in both commands is a **placeholder for the real process ID** at runtime, not a literal string to copy verbatim. `jcmd` attach requires appropriate permissions and environment; containers/CI may restrict it.

To check final flags at startup, run:

```bash
java -XX:+UseG1GC -XX:+PrintFlagsFinal -version
```

Output is large; filter for `UseG1GC`, `ParallelGCThreads`, `MaxGCPauseMillis`, and heap sizes. **The `ParallelGCThreads` value is a worker cap/setting; you must never infer that exactly N threads always do useful work in every phase.** Actual workers may be tuned by G1 per pause/heap conditions.

## 11. Java Flight Recorder (JFR) Helps Correlate Pauses and App Activity

Besides GC logs, **Java Flight Recorder (JFR)** on modern JDKs records GC events, allocations, CPU, threads, and many diagnostics.

Example starting a recording at launch:

```bash
java -XX:+UseG1GC -Xms128m -Xmx128m \
     -XX:StartFlightRecording=filename=sample-A.jfr,settings=profile \
     G1ComparableLoadDemo
```

This is a **command template**; it requires file write permissions and a JDK supporting JFR. Recording a profile adds overhead, so both A and B setups must use **identical JFR settings**, and a baseline should be measured when quantifying monitoring cost.

Use the `jfr` command or **JDK Mission Control** to inspect:

- GC events, GC IDs/causes, and total pauses.
- Allocation rates, heap/old generation, and GC-related events.
- CPU and thread behavior during pause windows.
- Event chains leading up to Full GC: allocation bursts, evacuation failures, humongous pressure.

**Distinction:** JFR and GC logs complement each other; high GC-worker CPU % does not imply lower latency, and short Full GC duration does not guarantee good throughput. Place them alongside request/transaction metrics from the same timeframe.

## 12. Warm-Up, Run Count, and A/B Ordering

Java involves **JIT compilation**, class loading, code cache, application caches, and JVM ergonomics. The first run rarely represents steady state. A good measurement plan:

1. Ensure identical environments with no competing heavy background jobs.
2. Run a **warm-up** with the same scenario and enough duration to exercise main code paths.
3. Open the **measurement window** only after defined warm-up, or clearly label startup if startup itself is the target.
4. Run an **A–B–B–A** block or randomized order to curb bias from machine thermals, CPU throttling, and timing.
5. Repeat multiple independent blocks with clearly defined state/cache resets.
6. Save all raw measurements and per-run configurations, not just a cherry-picked best snapshot.
7. Compute medians and spread across runs, along with percentiles of **request latency per run** and sample sizes.

**No fixed run count fits every system.** If Full GC is rare, a 30-second run may see zero events. Do not alter workload A or B independently until a Full GC appears, because that destroys equivalence.

**Minimum requirement: report sample counts:** a p99 of two Full GC events is not statistically reliable. Without enough observations, conclude "insufficient Full GC data," rather than forcing an improvement percentage.

## 13. Formula and Example Result Interpretation

Under identical workload/conditions, percentage time change can be computed as:

```text
change_pct = (B - A) / A × 100%

A: p99 Full GC pause = 800 ms
B: p99 Full GC pause = 600 ms
change_pct = (600 - 800) / 800 × 100% = -25%
```

**This is a hypothetical example for practicing the calculation**, not a measured result of G1 or JEP 307.

Before stating "B reduced p99 Full GC pause by 25%," also ask:

- Were there enough Full GC observations for p99 to be meaningful?
- Were live set, pre-GC occupancy, cause, and fragmentation comparable between A and B?
- Did total Full GC count and total STW time change?
- Did throughput and p99 request latency stay within SLO?
- Did CPU usage jump excessively from extra GC workers?
- Was run-to-run variance smaller than the observed effect?

If A had 0 Full GCs and B had 1 Full GC, **you cannot set A's p99 Full GC to 0 to compute an "infinite increase."** Comparing **Full GC duration** when A has zero samples is **undefined**. Report event frequency and application latency separately.

Nor should you divide total Full GC pause by request count and call it p99 request latency: stop-the-world pauses and request latency are related distributions, not a 1-to-1 transform.

## 14. Complete Java 17+: Identical Allocation Workload, Deterministic Checksum

This example is designed to **verify identical logical load inputs across JVM invocations**. It allocates fixed-size byte arrays, modifies a few bytes, keeps references to the latest 256 arrays so everything does not vanish as dead code, and prints a checksum plus total payload bytes **requested for allocation**.

**This is not a Full GC benchmark for immediate performance claims.** It does not intentionally trigger `System.gc()`, creates no memory leak, and **does not guarantee Full GC**. Its purpose is to demonstrate holding operation count and payload constant across runs. For real services, substitute an equivalent business request mix/load.

Create file `G1ComparableLoadDemo.java`:

```java
import java.util.Arrays;
import java.util.Objects;

public final class G1ComparableLoadDemo {

    // Keep results observable after the loop finishes.
    static volatile byte[][] keepAlive;
    static volatile long sink;

    public static void main(String[] args) {
        final int operations = 240_000;
        final int bytesPerObject = 1_024;
        final int ringSlots = 256;

        byte[][] recent = new byte[ringSlots][];
        long checksum = 0;
        long start = System.nanoTime();

        for (int i = 0; i < operations; i++) {
            byte[] data = new byte[bytesPerObject];
            data[0] = (byte) i;
            data[bytesPerObject - 1] = (byte) (i >>> 8);

            // Each new object occupies one ring slot.
            // Older references are replaced by newer ones.
            recent[i % ringSlots] = data;

            checksum += (data[0] & 0xff)
                    + (data[bytesPerObject - 1] & 0xff);
        }

        long elapsed = System.nanoTime() - start;

        keepAlive = recent;
        sink = checksum;

        long live = Arrays.stream(keepAlive)
                .filter(Objects::nonNull)
                .count();

        if (live != ringSlots || checksum != sink) {
            throw new AssertionError("Unexpected workload state");
        }

        System.out.println("operations=" + operations);
        System.out.println("payloadBytes=" + bytesPerObject);
        System.out.println("requestedPayloadBytes="
                + ((long) operations * bytesPerObject));
        System.out.println("liveSlots=" + live);
        System.out.println("checksum=" + checksum);
        System.out.println("elapsedPositive=" + (elapsed > 0));
        System.out.println("tests=PASS");
    }
}
```

Compile and run standalone:

```bash
javac --release 17 G1ComparableLoadDemo.java
java -XX:+UseG1GC -Xms128m -Xmx128m G1ComparableLoadDemo
```

Stdout **verified on JDK 24**:

```text
operations=240000
payloadBytes=1024
requestedPayloadBytes=245760000
liveSlots=256
checksum=59315136
elapsedPositive=true
tests=PASS
```

**How to read the output:**

- `operations=240000`: identical count of logical loop work across all configs.
- `payloadBytes=1024`: requested payload size per byte array.
- `requestedPayloadBytes=245760000`: `240000 × 1024`, **not the exact total heap bytes allocated by the JVM**; object headers, alignment, ring array, class metadata, and JIT optimizations also apply.
- `liveSlots=256`: all final ring slots hold references, confirming expected state.
- `checksum=59315136`: deterministic business output to detect altered inputs or tasks.
- `elapsedPositive=true`: simple check that `System.nanoTime()` advanced, **not** a standard speed measurement for comparing JDKs.
- `tests=PASS`: work and state assertions passed.

Why not print a fixed `elapsedMs` number? Because wall time depends on CPU, JIT, OS scheduling, GC, and experimental noise. Recording a fake benchmark number as "expected stdout" teaches bad performance habits. In real benchmarks, **measure actual duration and work on each run**, store results separately, and never treat timing numbers as Java constants.

**Limitations of this workload:** uniform byte arrays in a single-threaded loop do not simulate full lifetime distributions, networking, DBs, caches, concurrency, or service tail latency. It may trigger Young GCs, yet **does not guarantee G1 hits Full GC**. Never cite it to claim parallel Full GC benefits when logs contain no matching events.

## 15. Running A/B on the Same Workload After Compiling

With JDK 17+ and compiled `G1ComparableLoadDemo.class`, try:

**A — one configured GC worker:**

```bash
java -XX:+UseG1GC -Xms128m -Xmx128m \
     -XX:ParallelGCThreads=1 \
     -Xlog:gc*,gc+phases=debug:file=gc-one.log:uptime,level,tags \
     G1ComparableLoadDemo
```

**B — four configured GC workers:**

```bash
java -XX:+UseG1GC -Xms128m -Xmx128m \
     -XX:ParallelGCThreads=4 \
     -Xlog:gc*,gc+phases=debug:file=gc-four.log:uptime,level,tags \
     G1ComparableLoadDemo
```

Do this properly:

1. Run A and B on the **same JDK build, OS, CPU limit, and RAM limit**.
2. Verify the **same workload stdout** as in Section 14; if checksum or operation count differs, do not compare performance.
3. Inspect `gc-one.log` and `gc-four.log`; verify G1 was used.
4. Compare Young, Mixed, and Full pauses separately; do not lump all GC events as "Full GC."
5. Run multiple iterations and alternate A/B order; very short demos suffer heavily from startup/JIT noise.
6. If there are **no Full GCs**, the right conclusion is that the measurement **produced no Full GC observations**. Do not say "Full GC B beat A."
7. If Full GCs occurred, compare **pre-pause conditions and causes**, not duration alone.

**Emphasis:** `-XX:ParallelGCThreads=1` deliberately restricts GC parallelism in a test on a current JDK; it **does not faithfully recreate pre-Java-10 G1 Full GC**. `=4` also does not prove four workers actually stayed busy in every phase. Replace assumptions with GC phase logs and accurate event classification.

## 16. What If No Full GC Appears?

In healthy workloads, **zero Full GCs** is usually a positive sign: G1 reclaimed memory without needing the whole-heap fallback path.

When Full GC events are absent:

- Report **Full GC count = 0** during the observation window, along with operations/requests and load level.
- Report **Full GC pause duration: no samples**, without assigning mean/p99 = 0 ms as a measured number.
- You can still compare throughput, latency, and Young/Mixed GC pauses if A/B conditions are equivalent.
- If you need to study a **problematic production Full GC path**, run an incident-representative workload/heap pattern in **isolated staging**, analyze the cause, and ensure safe test termination.
- Confirm Full GC events came from **allocation/evacuation pressure**, not accidentally from `System.gc()`, tools, or heap inspection actions.

**Do not call `System.gc()` repeatedly in application benchmarks to force Full GCs** and treat that as normal throughput. Javadoc and Oracle's GC Tuning Guide show explicit GC behavior depends on config/collector; an event from `System.gc()` is not equivalent to a Full GC triggered by running out of allocation space.

Similarly, never deliberately OOM a JVM in a production cluster to "get more samples." If stress/chaos testing is needed, run it in a strictly resource- and permission-bounded environment with safety procedures.

## 17. Reading Full GC Causes Rather Than Only Optimizing Duration

Oracle's current G1 Tuning Guide advises searching logs for `Pause Full (G1 Compaction Pause)` and examining preceding events, such as **evacuation failures**, allocation pressure, and old-region occupancy.

Sample signals to inspect:

| Signal | What It May Suggest | Analysis Action |
| --- | --- | --- |
| Full GC after `Evacuation Failure` | Not enough space to move live objects | Check heap occupancy, old regions, free regions |
| Rising humongous regions | Large objects pressuring contiguous regions | Check object sizes, heap regions, fragmentation |
| Very high promotion | Many long-lived objects | Check lifetimes/caches, allocation stats |
| Unfinished concurrent marking | GC not reclaiming old in time | Check allocation rate, IHOP, marking CPU time |
| `System.gc()` in GC cause | App code or tool explicitly requested GC | Find caller; avoid treating as normal load |
| Sharp rise in Full GC count | System frequently entering fallback | Find root cause before tuning worker count |

Improvement paths may include **reducing long-lived objects**, **reducing humongous objects**, picking an appropriate heap size, checking marking behavior, and adjusting GC flags only once evidence exists. Oracle's guide recommends starting with G1 defaults, tuning pause goal and heap with justification, and avoiding prematurely fixing young generation size via `-Xmn` or similar flags that impair G1's ability to self-tune toward the pause target.

**Good optimization can prevent Full GC from occurring at all**; that is usually worth far more than merely trimming overly frequent Full GCs.

## 18. Comparing Old vs. New JDKs: Why Is Attribution to JEP 307 Alone Hard?

JEP 307 arrived in Java 10. Comparing **Java 9 and Java 10** changes more than one Full GC path: the runtime also updated JIT, VM optimizations, APIs, and more. That is a textbook example of **confounding variables**.

In study, you can read JEP 307 to grasp the parallelization concept, yet **never deploy obsolete Java 9/10 into production to benchmark modern features**. If historical behavior must be studied, do it in an isolated lab, record exact JDK builds, and scope conclusions tightly.

For current operational projects, a more valuable evaluation is usually:

- Same application, same data, same workload.
- Supported and patched production JDK runtime.
- Comparing **one configuration change** or **one JDK upgrade** in an equivalent environment.
- When changing JDKs, describe results as the **overall effect of the JDK upgrade**, **not automatically credited to JEP 307**.
- If focusing on Full GC, require **enough comparable Full GC events** and GC-phase evidence.
- With zero Full GCs, state accurately there is **no basis to compare Full GC duration**, while still evaluating the overall operational gains of the upgrade.

The Java 9/10 release order provides only **feature history**. What matters in practice today is current G1 and current measurement tools.

## 19. Decision-Ready Results Report Template

A minimal A/B report should include these fields:

| Section | Values to Report |
| --- | --- |
| Runtime | JDK vendor, build, architecture, container image |
| VM configuration | G1 enabled, `-Xms`, `-Xmx`, `ParallelGCThreads`, other flags |
| Software | Commit, JAR/dependencies, config, dataset |
| Load | Offered RPS, concurrency, payload mix, time window, warm-up |
| Outcomes | Completed requests, errors, timeouts, backlog |
| Latency | p50/p95/p99/p99.9, sample count, timeout handling |
| Throughput | Measured throughput per run |
| GC | Young/Mixed/Full counts, total STW, Full pause distribution |
| Memory | Heap/old live set, allocation rate, humongous regions, RSS |
| CPU | CPU limit, GC/user CPU usage, throttling |
| Experiment | Run count, A/B order, reset conditions |
| Conclusion | Is the change meaningful per SLO? What data is still missing? |

Not every cell is mandatory in every report, yet **at least enough workload and context must be present to reproduce the test**. Two screenshots of GC pause charts are never enough.

Example of **a sound conclusion**:

> "Across three A/B blocks under identical load, configuration B showed lower p99 request latency, lower total STW pause, and no throughput regression beyond measurement noise. Enough comparable Full GC events occurred to examine Full GC impact separately. However, this compares `ParallelGCThreads` settings on a current JDK, not an isolated proof of JEP 307."

Example of **a sound conclusion when samples are lacking**:

> "Neither A nor B had any Full GC during the measurement window. The benchmark shows both configurations completed the defined workload and provides throughput/Young GC figures; no conclusion can be drawn about parallel Full GC performance."

These are **templates for phrasing conclusions**, not real measurements from the demo program.

## 20. Checking Logs and Results with Command-Line Tools

If you ran the commands in Section 15 and created `gc-one.log`/`gc-four.log`, on Unix-like systems you can search for Full GCs:

```bash
grep 'Pause Full' gc-one.log
grep 'Pause Full' gc-four.log
```

With PowerShell:

```powershell
Select-String -Path gc-one.log -Pattern 'Pause Full'
Select-String -Path gc-four.log -Pattern 'Pause Full'
```

Zero matches **does not mean GC was disabled**: only Young/Mixed GCs may have occurred; also verify logs were actually written, logging level was sufficient, and the window matched.

To compare workers/phases, enable `gc+phases=debug` during the test window and inspect events by GC ID. For automated analysis, use a parser matching your JDK log version; never assume all JDKs/vendors emit identical immutable text.

For Full GC events, export a table containing:

```text
run_id, gc_id, cause, pause_ms,
heap_before_mb, heap_after_mb, old_live_mb,
humongous_regions, process_cpu_load,
offered_rps, successful_requests, error_requests
```

This list is a **suggested data-collection schema**, not field names Java GC logs print on one line. Many fields must be aggregated from metrics/JFR/GC logs; they must be **aligned by timestamp and run ID**.

A context-rich measurement table explains why one Full GC took longer instead of merely adding/subtracting numbers.

## 21. Common Mistakes When Claiming "Parallel G1 Is Faster"

| Wrong Practice | Consequence | Fix |
| --- | --- | --- |
| Comparing logs at 100 req/s vs. 1,000 req/s | Different object creation, live set, heap pressure | Apply identical offered load/request mix |
| Fixing 100 virtual users and assuming equal RPS | Closed-loop yields different RPS if latency differs | Measure actual RPS; use open-loop for fixed arrival |
| Comparing one Full GC in A vs. one Full GC in B | Huge variance and differing occupancy | Gather enough samples; verify cause/live set |
| Comparing Young GC pauses and calling them Full GC | Wrong event type | Filter for `Pause Full (G1 Compaction Pause)` |
| Measuring only throughput, no GC logs | Unknown whether Full GC happened | Capture synchronized logs/JFR |
| `Full GC count = 0` yet reporting "Full GC p99 = 0 ms" | Zero samples is not a 0 ms pause | Report "insufficient data to estimate" |
| Calling `System.gc()` repeatedly to mimic production | Different GC cause, distorts workload | Use representative load; test explicit GC separately |
| Changing `-Xmx`, JDK, and worker count together | Impossible to isolate which factor helped | Control variables; vary one at a time |
| Raising `ParallelGCThreads` and assuming only Full GC changes | Young/Mixed also change | Analyze each pause type separately |
| Taking `ParallelGCThreads=4` as proof 4 workers stayed effective | Actual threads and CPU quota may differ | Inspect GC phase logs/CPU |
| Running on one busy host and one idle host | OS scheduling/CPU contention shifts | Same host or ABBA/randomized runs |
| Measuring only initial startup as steady state | JIT/class loading/cache skew results | Warm up and define measurement window |
| Checking only average latency | Misses tail latency from long STW pauses | Report p95/p99/p99.9 and timeouts |
| Concluding from the single fastest run | Selection bias | Repeat runs and report distributions |
| Ignoring CPU/memory footprint | Parallelism can carry resource costs | Report resources alongside latency |
| Comparing Java 9 vs. Java 10 and crediting all gains to JEP 307 | JDK changed many features | State correlation only; isolate with proper evidence |
| Forcing OOM in production to generate Full GCs | Outage risk | Stress test in an isolated lab |
| Locking young generation prematurely | G1 loses pause-target self-tuning | Start with G1 defaults per Oracle docs |

## 22. Self-Check Exercises

### Exercise 1: Same User Count, Same Load?

A system runs 50 virtual users. A responds in 200 ms, B responds in 100 ms, and clients send the next request immediately upon receiving a response.

**Answer:** Not necessarily the same requests/second. B may receive **more requests** due to the faster closed loop. When comparing GC at identical offered load, hold send rate and request mix constant or normalize results explicitly.

### Exercise 2: No Full GC in Either Run

Both A and B complete 1 million operations. GC logs show only Young/Mixed events.

**Answer:** You can compare overall throughput and Young/Mixed pauses under equivalent conditions. **You cannot conclude** whether parallel Full GC is faster or slower because zero Full GC observations exist.

### Exercise 3: `ParallelGCThreads=1` vs. `=4`

Set A to 1 and B to 4 on the same JDK. B finishes faster.

**Answer:** The valid initial conclusion is **configuration B performed better in this benchmark under the test conditions**. Do not immediately claim JEP 307 improved it, because `ParallelGCThreads` also affects Young/Mixed GC, and the app may not have run Full GC at all.

### Exercise 4: Fewer Full GCs Yet Worse p99

B reduces Full GC count, yet p99 request latency and error rate climb.

**Answer:** You cannot declare B better. Evaluate against the application's SLO: B may have caused CPU contention, lengthened other pauses, lowered throughput, or raised queueing. Inspect both request metrics and GC details.

### Exercise 5: Unequal Live Data

A and B both have a 4 GiB heap. When Full GC runs, A has 3 GiB of live objects and B has 1 GiB.

**Answer:** Even though `-Xmx` matches, compaction work is not equivalent. Inspect live-object distribution, input mix, caches, and occupancy before using pause duration to draw conclusions.

### Exercise 6: An Improvement Calculation

A has p99 Full GC 800 ms; B has 600 ms across enough samples and equivalent load. What is the percent change?

**Answer:** `(600 - 800) / 800 × 100% = -25%`: B has a 25% lower p99 Full GC pause. Still check total Full GC count, total STW, application latency/throughput, and resources before calling B better overall.

### Exercise 7: Forcing Full GC to Gather Data?

A tester wants to insert `System.gc()` every 100 requests in production source code just to generate GC logs.

**Answer:** Inappropriate. It alters operational behavior and can cause unrepresentative pauses. Use an incident/workload reproducer in an appropriate test environment; let production run normally and measure real behavior.

## 23. Checklist Before Finalizing a Performance Conclusion

1. **Measurement question** clearly stated: throughput, tail latency, or Full GC pause?
2. **A/B same workload**: offered load, endpoint mix, payloads, data state, operation count.
3. **A/B same resources**: heap, CPU quota, RAM limit, JDK/vendor/build if testing a VM flag.
4. **Only one variable changed** in the primary experiment; all other flags held constant.
5. **Closed-loop concurrency not confused with fixed RPS**; actual RPS and backlog tracked.
6. **Sufficient warm-up**, measurement duration, and repetitions; ABBA order tried to curb order bias.
7. **Real GC logs/JFR**, identical settings on both sides, filtering exact `Pause Full` events.
8. **Enough Full GC samples?** If not, report insufficient data rather than forcing a conclusion.
9. **Pre-Full-GC heap/live set and cause** equivalent between sides?
10. **Total Full GC and total STW** reviewed together with request p99/p99.9?
11. **CPU, RSS, GC workers, throttling** checked for performance distortion?
12. **Results across multiple runs** consistent beyond noise?
13. **No `System.gc()` used to simulate natural Full GC** in regular benchmarks.
14. **Java 10 JEP 307 gains not conflated with all other JDK changes**.
15. **Conclusion grounded in SLOs** with explicit scope, never a lone pause number.

## Conclusion

**Parallel G1 Full GC (Java 10+)** parallelizes Full GC tasks that can cause **long stop-the-world pauses**, yet **one faster Full GC does not automatically mean a faster overall application**.

A valid comparison must keep **load truly equivalent** — request volume, business mix, data sizes, allocation rate, live set, heap, CPU limits, warm-up, and measurement setup — and then weigh **Full GC count/duration against total STW, throughput, p95/p99 latency, and resource cost**. If logs contain zero Full GCs, report **insufficient data to evaluate Full GC**; never turn missing events into a 0 ms pause.

On modern Java/HotSpot, prioritize **preventing Full GC** by understanding and relieving heap pressure rather than merely raising GC workers. Lock in performance claims only when results repeat and satisfy application criteria.

## Current Official References

- [OpenJDK JEP 307 — Parallel Full GC for G1](https://openjdk.org/jeps/307): Java 10 milestone, goal of parallelizing Full GC, risks, and measurement scope.
- [Oracle Java SE 26 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html): G1 structure, Young/Mixed/Full, parallelism, Full GC fallback, and latency goals.
- [Oracle Java SE 26 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html): observing `Pause Full (G1 Compaction Pause)`, Full GC causes, and tuning recommendations.
- [Oracle Java SE 26 — JVM Unified Logging (`-Xlog`)](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): capturing gc/phase logs and worker/heap settings.
- [Oracle Java SE 26 — Troubleshooting Guide](https://docs.oracle.com/en/java/javase/26/troubleshoot/): GC logs, JFR, pause causes, and investigation workflows.
- [OpenJDK JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh): benchmarking tool for controlled nano/microbenchmarks with warm-up and forking; **does not replace full-system service load testing**.
- [Dev.java — The Garbage-First (G1) Garbage Collector](https://dev.java/learn/jvm/tool/garbage-collection/g1gc-overview/): G1 model and throughput/latency trade-offs on modern JVMs.
