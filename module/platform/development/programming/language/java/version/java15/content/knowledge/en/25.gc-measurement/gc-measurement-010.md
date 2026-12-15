# Choosing a Minimal GC Configuration Based on Evidence — Java 15 and Modern JDKs

## Objectives

A Java application can carry dozens of JVM flags to tune garbage collection (GC). Yet **more flags do not mean faster execution, fewer GC pauses, or greater stability**. JVM default heuristics evolve across releases; a setting that once helped another workload or an older JDK may be ineffective, hurt performance, or no longer be supported.

This lesson belongs to the **GC Measurement** group in Java 15 and answers a practical question: **how do you select the configuration with the fewest options that still satisfies measured performance, memory, and reliability constraints?**

You will learn to:

1. Set measurable goals: **p99 latency, throughput, CPU, RSS, heap headroom, Full GCs, and allocation stalls**.
2. Capture a **default baseline**, rather than guessing which collector or heap size the JVM picked.
3. Use **unified GC logging, JFR, JMX, and OS/container metrics** to separate symptoms from root causes.
4. Run experiments changing **one small hypothesis/configuration at a time**, rather than tweaking batches of flags.
5. Distinguish **G1 pause-time goals** from hard latency guarantees, choosing ZGC only when evidence justifies its trade-offs.
6. Decide based on **multiple runs, all SLOs, and cost limits**, rather than looking at GC pause numbers alone.
7. Run a **Java 17+** example with full source code that evaluates policies on measured data and selects a compliant configuration with the **fewest flags**.

**Current knowledge scope:** This lesson recommends only measurement methods and GC flags applicable on modern JDKs. **From JDK 24 onward, ZGC is generational-only**; do not use legacy `ZGenerational` control options. Removed collectors/flags like CMS or archaic JDK-specific tricks are not options for new configurations. Java 15 is the module context; sample code compiles with `--release 17` and uses only stable Java APIs.

## 1. "Minimal" Does Not Mean "Least RAM" or "Lowest Pause"

In practice, a **minimal configuration** means:

> Among configurations backed by sufficient evidence that **simultaneously satisfy all mandatory constraints**, prefer the one with the fewest overrides of defaults—simplest to explain, maintain, and upgrade.

This is an operational principle, not a default algorithm applied automatically by the JVM.

An example set of criteria (**illustrative numbers**, not universal SLOs):

| Mandatory condition | Example threshold | Why it is needed |
| --- | ---: | --- |
| API p99 latency | ≤ 40 ms | Protects tail-latency user experience |
| Throughput at target load | ≥ 1,000 req/s | Must not sacrifice capacity solely to shorten GC pauses |
| Process CPU | ≤ 2.0 core-equivalents | Stays within the CPU budget |
| Peak process RSS | ≤ 1,024 MiB | Stays within the process memory budget |
| Abnormal Full GC | 0 in test window | Avoids long pauses or collection failures |
| Allocation stalls disallowed | 0 in test window | Catches threads blocking on allocation |

These conditions must be defined for a **specific load, duration, and environment**. For instance, Full GC count is not the same signal across all collectors: understand collector-specific logs and behaviors, and include OOMs, allocation stalls, or GC failures as appropriate.

**Never optimize a single metric in isolation:** ZGC may slash pauses while raising CPU or reducing throughput; a huge heap may lower GC frequency while inflating RSS. A configuration that misses the overall budget is not "best" merely because its GC pause is smallest.

### 1.1. What Does Having Fewer Flags Help With?

- Easier to explain: every added flag has a hypothesis and supporting measurement.
- Easier JDK upgrades: reduces reliance on internal heuristics that change across releases.
- Easier debugging: fewer interactions between flags obscuring root causes.
- Easier rollback: a harmful change can be reverted cleanly.
- Easier monitoring: clear visibility into active collector, heap bounds, and approved settings.

**Minimal does not mean leaving everything at defaults at all costs.** If a container has a memory limit, setting `-Xmx` to match the budget is an evidence-based choice even without changing collectors. If p99 targets are very strict, choosing ZGC may be the right minimal option.

## 2. Baseline: Measure Before Tuning

Current G1 guidance generally advises starting with **default settings**, setting heap bounds via `-Xmx` if needed, and adjusting pause goals only when measurements show it is necessary. ZGC guidance likewise highlights **heap max/headroom** as the primary tuning parameter.

### 2.1. Baseline Steps

1. Record **JDK vendor, version, build, OS, CPU quota, memory limit, and container/VM type**.
2. Run the application with its **current JVM configuration** without piling on experimental flags.
3. Confirm the active collector via startup logs rather than assuming every server JVM picks the same collector.
4. Record `-Xms/-Xmx` or effective heap max, heap used/committed, process RSS, CPU, and allocation rate.
5. Collect **GC logs** and request latencies with correlatable timestamps.
6. Run a **representative workload** long enough to cover warm-up, steady state, bursts, and recovery.
7. Keep the baseline reproducible: command line, image, config, application commit/version, test data, and environment state.

Example enabling logging **without changing the collector**:

```bash
java '-Xlog:gc*,safepoint=info:file=gc-baseline.log:time,uptime,level,tags:filecount=3,filesize=20m' \
  -jar service.jar
```

This is a Bash command, not a runnable Java command without a real `service.jar`. On PowerShell, enter it on **one line**. `-Xlog` only enables logging; it does not choose a GC.

Checking current default GC on HotSpot:

```bash
java -Xlog:gc -version
```

The `"Using ..."` line shows the collector for that invocation, yet **does not replace inspecting the actual command line and startup logs of your production service**. A container/service may pass different flags or run under different conditions than an ad-hoc `java -version` check.

### 2.2. A Baseline Must Include Business SLOs

Never build a baseline consisting solely of:

```text
GC pause p99 = 5 ms
GC count     = 200
```

That omits CPU, memory, throughput, and request latency. Include at least:

| Measurement group | Data |
| --- | --- |
| Workload | Actual req/s, concurrency, payload sizes, traffic mix, dataset |
| Application | p50/p95/**p99**/p99.9, max latency, error/timeout rate |
| JVM | Collector, JDK build, heap used/committed/max, allocation rate, GC cycles |
| GC | STW pause distribution, Full GCs, allocation stalls, concurrent phases |
| Operating system | Process CPU, RSS/working set, CPU quota/throttling |
| Container | Memory usage/limit, OOM kills, CPU throttling |
| Cost | Resource budget and throughput within SLO |

**GC pauses and request latency are two different time measurements.** High request p99 can stem from database, network, locks, CPU throttling, or queueing. Never tweak JVM flags to cure an unverified cause.

## 3. Experiments Must Test a Hypothesis, Not "Copy Flag Lists"

A well-structured experiment follows:

```text
Observation -> Hypothesis -> One purposeful change
            -> Run same workload -> Measure same metrics
            -> Meets all thresholds? -> Keep or roll back
```

Example:

- **Observation:** p99 spikes while heap sits near `-Xmx` and GC runs continuously.
- **Hypothesis:** insufficient heap headroom is causing GC pressure.
- **Small change:** raise `-Xmx` by one step **still within the container memory budget**.
- **Verification:** did p99/throughput improve? Are RSS and CPU still acceptable? Did Full GCs/stalls drop?
- **Decision:** keep only if all targets are met; otherwise roll back and investigate elsewhere.

Conversely:

- **Observation:** p99 spikes yet GC logs show no unusual pauses/stalls; tracing shows slow database calls.
- **Valid hypothesis:** DB/indexing/queueing issue.
- **Action:** investigate the database—do not blindly add `-XX:MaxGCPauseMillis` or enable ZGC.

### 3.1. Change One Meaningful Variable at a Time

When evaluating GC flags, hold other variables constant. A **collector candidate** may require flags to specify itself; comparing G1 and ZGC is a defined **collector-change experiment**, not a test of multiple independent flags at once.

An example matrix:

| Config | Changed flags | Hypothesis |
| --- | --- | --- |
| Baseline | No new GC/heap overrides | Check whether JVM defaults already suffice |
| Heap 768 MiB | `-Xmx768m` | Added headroom may reduce collection pressure |
| G1 with pause target | `-Xmx768m -XX:+UseG1GC -XX:MaxGCPauseMillis=80` | If p99 is dominated by G1 pauses, an 80 ms soft goal may help |
| Modern ZGC | `-Xmx768m -XX:+UseZGC` | If lower GC pauses are needed and CPU/throughput trade-offs are acceptable |

**All heap and pause numbers in the table are examples**, not standard recommended defaults. Before testing, verify `-Xmx768m` fits inside the truly available JVM heap budget. If the baseline already meets SLOs and cost targets, **do not change it just to "look modern"**.

## 4. Read the Evidence Before Choosing Flags

### 4.1. G1: Pause Target Is a Soft Goal, Not a Deadline

G1 is designed to balance throughput and pauses. A configuration might be:

```bash
java -Xmx768m -XX:+UseG1GC -XX:MaxGCPauseMillis=80 -jar service.jar
```

- `-XX:MaxGCPauseMillis=80` is a **soft goal** guiding JVM collection ergonomics, **not a guarantee that every pause is under 80 ms**.
- Lowering the pause goal can make G1 pick smaller young regions, raising GC frequency or overhead, which can hurt throughput.
- If the goal is too aggressive or heap headroom is tight, G1 may miss it and request p99 may not improve.

Current guidance recommends **against locking young generation size with `-Xmn`/`-XX:NewRatio` in typical G1 setups**, because doing so disables much of G1's ability to resize the young generation to meet its pause goal.

Add a pause target only when **evidence shows G1 pauses contribute to latency issues**, and always inspect its impact on all remaining constraints.

### 4.2. ZGC: Choose for Latency Needs, Not by Default

ZGC performs substantial concurrent work targeting low GC pauses. A simple starting configuration:

```bash
java -Xmx768m -XX:+UseZGC -jar service.jar
```

- ZGC can cut stop-the-world phases yet needs CPU and **heap headroom** to run concurrently.
- If allocation rate is high and heap is tight against the live set, **allocation stalls** can still happen, hurting request latency even with tiny STW pauses.
- Evaluating ZGC requires monitoring **throughput, CPU, RSS, p99, and stalls** alongside GC logs.
- On **JDK 24+**, ZGC is **generational-only**; never enable the removed `ZGenerational` flag.

Do not blindly treat `-XX:MaxGCPauseMillis` as a universal "pause knob" across collectors. Flag meanings depend on the GC algorithm and release docs; G1 and ZGC use different control mechanisms.

### 4.3. Heap Sizing Is Often Worth Testing Before Micro-Flags

- `-Xmx` sets the **heap ceiling**, not a limit on total JVM RSS.
- `-Xms` sets initial/minimum heap per VM mechanics; keeping `-Xms` below `-Xmx` can allow footprint adjustment when needed.
- Setting `-Xms=Xmx` can reduce heap resizing yet increases baseline footprint; with ZGC it also limits uncommitting below the minimum.
- `-XX:SoftMaxHeapSize` is a **ZGC soft goal**, not a hard cap: ZGC can still grow up to `-Xmx` to avoid stalls.
- Never set `-Xmx` equal to the container memory limit, because the JVM still needs metaspace, code cache, thread stacks, direct buffers, and native memory.

Flags like GC thread counts, region sizes, young generation sizes, tenuring thresholds, or parallel reference processing should be tuned **only after logs pinpoint a specific bottleneck** and **exact JDK release docs** confirm their current semantics.

## 5. Identify Which Measurements Are Meaningful

### 5.1. Percentiles

Request latency **p99** is the duration not exceeded by roughly 99% of observed requests per the measurement system's quantile method. It is neither GC pause p99 nor the arithmetic mean.

If one run reports p99=39 ms and another reports p99=43 ms, a single run cannot prove an improvement; check:

- Request/bucket counts, measurement duration, and sampling.
- Workload equivalence.
- Warm-up/JIT and outliers.
- Multiple runs, variance/confidence, and worst acceptable run.
- Error rates, retries, and timeouts: excluding failed requests from latency histograms makes p99 look deceptively better.

### 5.2. GC Logs and JFR

Enable rotated GC/safepoint logging:

```bash
java '-Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags:filecount=3,filesize=20m' \
  -jar service.jar
```

Distinguish:

- **Pause ...**: time application threads stopped for a GC phase.
- **Concurrent ...**: GC work running concurrently—**must not be counted wholly as stop-the-world**.
- **Garbage Collection ...** or cycle summaries: whole-cycle duration, which may include concurrent work.
- **Allocation Stall**, Full GC, evacuation failure, or collector/version-specific warnings: signals requiring root-cause analysis.

Never declare "lowest GC pause wins" when request p99, throughput, or RSS fails criteria.

For deeper investigation, use **Java Flight Recorder**:

```bash
java -XX:StartFlightRecording=filename=gc-evidence.jfr,settings=profile,dumponexit=true \
  -jar service.jar
```

JFR links CPU, allocations, GC, safepoints, locks, and thread scheduling. It does not replace OS-level process RSS measurement. Record overhead/log retention; never leave ultra-detailed recording enabled everywhere by default.

### 5.3. RSS and CPU Require the Right Measurement Targets

| Metric name | Common source | What not to infer |
| --- | --- | --- |
| Heap used/committed/max | `MemoryMXBean`/JMX, `jcmd GC.heap_info` | Not equal to process RSS |
| Process CPU time | OS, JDK management APIs | Does not isolate GC CPU |
| Process RSS / working set | `ps`/`/proc`/PowerShell `Get-Process` | Not equal to container memory |
| Cgroup memory usage | cgroup v2/Prometheus/cAdvisor | Not single-process only if shared/cached |
| CPU throttling | cgroup `cpu.stat` | Low CPU% does not guarantee spare CPU |
| Native memory categories | NMT/`jcmd` | NMT reserved/committed is not RSS |
| Application p99 | APM, tracing, load generator | Cannot be inferred from GC logs alone |

**Do not add heap used to RSS:** resident heap pages are already counted in OS resident memory. Do not treat `RSS - used` as an exact "native leak" figure because committed, reserved, and shared mappings differ.

### 5.4. Multiple Runs and Confidence Intervals

Three runs is an **illustrative minimum threshold** in the demo program below, not a sample size universally sufficient for production deployment. In production:

- Execute multiple runs, alternating/randomizing branch order where appropriate.
- Warm up long enough and measure steady state separately.
- Test peaks/bursts and recovery, not just average load.
- Report medians, dispersion, peaks, and request latency distributions with actual sample counts.
- When intervals overlap or variance is high, **do not claim improvement** from one good run.
- Never cherry-pick the best-looking run.

The demo algorithm **requires every run to pass every threshold** (conservative gating). In production, policies must rely on real SLOs and proper statistical methods rather than copying example thresholds verbatim.

## 6. From Logs to Decisions: A Compact Change Matrix

| Observation under load | Hypothesis to verify | First change worth testing |
| --- | --- | --- |
| Heap stays near max, frequent GC, stalls occur | Insufficient headroom | Try raising `-Xmx` within budget; measure RSS and p99 |
| G1 pauses coincide with p99 spikes | GC pauses contribute significantly | Test a G1 pause goal; measure p99 + throughput |
| GC pauses look normal, DB is slow | Bottleneck outside GC | Do not change GC; investigate DB/queues |
| ZGC pauses low yet CPU rises and RPS drops | Concurrent overhead / CPU quota | Check GC activity, CPU throttling, consider another collector |
| RSS nears container limit while heap used is low | Native/committed/other mappings | NMT/OS/cgroups; do not rush to raise `-Xmx` |
| G1 Full GC / evacuation failure | Heap pressure / live data / large objects | Inspect logs, object churn, heap headroom |
| OOM-killed before heap reaches `-Xmx` | Total cgroup memory exceeded limit | Rebalance native + heap memory budgets |
| High variance across runs | Unstable environment/workload | Stabilize test harness and re-measure before tuning |
| Baseline meets all SLOs | No reason to change collector | Keep defaults; simply monitor |

**Key point:** an experiment must have a **hypothesis upfront**, not a post-hoc story invented after seeing a favorable run.

## 7. Complete Java Program: Choosing the Fewest-Flag Configuration from Evidence

The program below implements a standalone **gating filter** runnable on **JDK 17+**. It accepts benchmark runs via CSV or falls back to a **completely synthetic invented dataset**.

**Mandatory boundary:** hardcoded fixture values **are not real measurements** and do not imply `-Xmx768m` is generally optimal. The fixture exists solely to **verify the decision algorithm**. When evaluating real systems, supply a CSV from your service's monitoring/load tests and QA data validity.

### 7.1. Example Policy

Suppose a configuration is accepted only if **all three runs** satisfy:

- p99 no higher than **40 ms**;
- throughput at least **1,000 req/s**;
- process CPU no higher than **2.0 core-equivalents**;
- peak process RSS no higher than **1,024 MiB**;
- zero abnormal Full GCs or allocation stalls logged in the measurement window.

Among PASSing configurations, pick the one with the **fewest JVM flags**. Ties preserve declaration order for determinism; real rollouts should also evaluate risk, maintainability, and statistical confidence. If none pass, print `selected=NONE`—**never force-pick a failing configuration**.

The CSV fields `fullGc` and `allocationStalls` require the benchmark author to **define and extract them from collector-appropriate logs**. When a collector lacks an event with that exact name, establish an equivalent policy for GC failures/stalls rather than blindly assuming "no log line = 0".

### 7.2. Full Code: `GcMinimalEvidenceDemo.java`

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class GcMinimalEvidenceDemo {
    private record Run(String config, double p99Ms, double rps,
                       double cpuCores, long rssMiB,
                       int fullGc, int allocationStalls) {}

    private static final LinkedHashMap<String, List<String>> OPTIONS =
            new LinkedHashMap<>();

    static {
        OPTIONS.put("baseline", List.of());
        OPTIONS.put("heap768", List.of("-Xmx768m"));
        OPTIONS.put("g1Pause", List.of(
                "-Xmx768m", "-XX:+UseG1GC", "-XX:MaxGCPauseMillis=80"));
        OPTIONS.put("zgc", List.of("-Xmx768m", "-XX:+UseZGC"));
    }

    private static List<Run> fixture() {
        // INVENTED data for learning only, NOT an actual benchmark.
        return List.of(
                new Run("baseline", 58, 1080, 1.25, 690, 0, 0),
                new Run("baseline", 56, 1090, 1.30, 700, 0, 0),
                new Run("baseline", 53, 1060, 1.28, 705, 0, 0),

                new Run("heap768", 36, 1080, 1.40, 860, 0, 0),
                new Run("heap768", 34, 1070, 1.35, 870, 0, 0),
                new Run("heap768", 35, 1060, 1.45, 890, 0, 0),

                new Run("g1Pause", 30, 1050, 1.55, 900, 0, 0),
                new Run("g1Pause", 31, 1040, 1.60, 905, 0, 0),
                new Run("g1Pause", 29, 1060, 1.55, 910, 0, 0),

                new Run("zgc", 9, 990, 1.70, 960, 0, 0),
                new Run("zgc", 10, 1001, 1.75, 965, 0, 0),
                new Run("zgc", 8, 985, 1.72, 970, 0, 0)
        );
    }

    private static List<Run> readCsv(Path path) throws IOException {
        List<String> lines = Files.readAllLines(path, StandardCharsets.UTF_8);
        if (lines.isEmpty() || !lines.get(0).trim().equals(
                "config,p99Ms,rps,cpuCores,rssMiB,fullGc,allocationStalls")) {
            throw new IllegalArgumentException("Unexpected CSV header");
        }
        List<Run> runs = new ArrayList<>();
        for (int i = 1; i < lines.size(); i++) {
            String line = lines.get(i).trim();
            if (line.isEmpty()) continue;
            String[] c = line.split(",", -1);
            if (c.length != 7 || !OPTIONS.containsKey(c[0].trim())) {
                throw new IllegalArgumentException("Bad row " + (i + 1));
            }
            runs.add(new Run(
                    c[0].trim(),
                    Double.parseDouble(c[1].trim()),
                    Double.parseDouble(c[2].trim()),
                    Double.parseDouble(c[3].trim()),
                    Long.parseLong(c[4].trim()),
                    Integer.parseInt(c[5].trim()),
                    Integer.parseInt(c[6].trim())));
        }
        return runs;
    }

    private static void validate(List<Run> runs) {
        for (Run r : runs) {
            if (!Double.isFinite(r.p99Ms) || r.p99Ms <= 0
                    || !Double.isFinite(r.rps) || r.rps <= 0
                    || !Double.isFinite(r.cpuCores) || r.cpuCores < 0
                    || r.rssMiB <= 0 || r.fullGc < 0
                    || r.allocationStalls < 0) {
                throw new IllegalArgumentException(
                        "Invalid measured data in " + r.config);
            }
        }
    }

    private static String gate(List<Run> runs) {
        if (runs.size() < 3) return "too-few-runs";
        for (Run r : runs) {
            if (r.p99Ms > 40) return "p99";
            if (r.rps < 1000) return "throughput";
            if (r.cpuCores > 2.0) return "cpu";
            if (r.rssMiB > 1024) return "rss";
            if (r.fullGc > 0) return "full-gc";
            if (r.allocationStalls > 0) return "allocation-stall";
        }
        return "PASS";
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 1) {
            throw new IllegalArgumentException("Usage: java GcMinimalEvidenceDemo [measurements.csv]");
        }
        boolean fromCsv = args.length == 1;
        List<Run> data = fromCsv ? readCsv(Path.of(args[0])) : fixture();
        validate(data);

        Map<String, String> results = new LinkedHashMap<>();
        System.out.println("source=" + (fromCsv ? "CSV" : "SYNTHETIC_FIXTURE"));
        for (String name : OPTIONS.keySet()) {
            List<Run> sample = data.stream()
                    .filter(r -> r.config.equals(name)).toList();
            String result = gate(sample);
            results.put(name, result);
            System.out.println(name + "=" +
                    (result.equals("PASS") ? "PASS" : "REJECT:" + result));
        }

        String selected = "NONE";
        for (String name : OPTIONS.keySet()) {
            if (results.get(name).equals("PASS")
                    && (selected.equals("NONE")
                        || OPTIONS.get(name).size() < OPTIONS.get(selected).size())) {
                selected = name;
            }
        }
        System.out.println("selected=" + selected);
        System.out.println("flags=" + (selected.equals("NONE")
                ? "N/A" : String.join(" ", OPTIONS.get(selected))));

        if (!fromCsv) {
            if (!selected.equals("heap768")) {
                throw new AssertionError("Fixture outcome unexpectedly changed");
            }
            System.out.println("fixtureDecision=PASS");
        }
    }
}
```

### 7.3. Compile, Run, and Expected Stdout

```bash
javac --release 17 -encoding UTF-8 GcMinimalEvidenceDemo.java
java GcMinimalEvidenceDemo
```

**Exact stdout with default synthetic data:**

```text
source=SYNTHETIC_FIXTURE
baseline=REJECT:p99
heap768=PASS
g1Pause=PASS
zgc=REJECT:throughput
selected=heap768
flags=-Xmx768m
fixtureDecision=PASS
```

Explanation:

- `baseline=REJECT:p99`: all three baseline runs exceed the 40 ms target, even though synthetic throughput/RSS/CPU pass.
- `heap768=PASS`: in the fixture, all three runs pass all thresholds with **one flag**.
- `g1Pause=PASS`: also passes yet requires **three flags**, so it is not preferred solely for slightly lower p99.
- `zgc=REJECT:throughput`: synthetic p99 is ~8–10 ms, **yet some runs miss 1,000 req/s**. Low latency does not override throughput requirements.
- `selected=heap768` applies **only to the synthetic data**, not a recommendation for every service to use `-Xmx768m`.
- `fixtureDecision=PASS` verifies the algorithm produces the expected choice when the fixture is unchanged.

This code **runs no load test and collects no GC logs**. It performs only **policy selection** on provided data—a clean separation of concerns: load tests/monitoring supply evidence, and the filter checks defined constraints.

### 7.4. Running with Measured CSV Data

Command:

```bash
java GcMinimalEvidenceDemo measurements.csv
```

`measurements.csv` schema:

```csv
config,p99Ms,rps,cpuCores,rssMiB,fullGc,allocationStalls
baseline,58,1080,1.25,690,0,0
baseline,56,1090,1.30,700,0,0
baseline,53,1060,1.28,705,0,0
heap768,36,1080,1.40,860,0,0
heap768,34,1070,1.35,870,0,0
heap768,35,1060,1.45,890,0,0
g1Pause,30,1050,1.55,900,0,0
g1Pause,31,1040,1.60,905,0,0
g1Pause,29,1060,1.55,910,0,0
zgc,9,990,1.70,960,0,0
zgc,10,1001,1.75,965,0,0
zgc,8,985,1.72,970,0,0
```

These CSV rows **are still the same synthetic fixture data**, intended solely to exercise file parsing. **In real work, replace them with metrics collected from your system**, documenting that each row represents a warmed-up run over its target load window.

Output with the sample CSV gives the same selection outcome, except the first line is `source=CSV` and **`fixtureDecision=PASS` is omitted**. This helps distinguish external CSV input mode from the built-in fixture.

### 7.5. Limitations of the Demo Algorithm

The filter is deliberately **simple and conservative** to teach principles:

- Each candidate needs **at least 3 runs**; that is **not** statistically sufficient for every real service.
- One run violating any threshold rejects the candidate.
- It prints only the **first failure reason** in order p99 → throughput → CPU → RSS → Full GC → stalls, not every violation.
- "Fewest flags" is a proxy for **simplicity**, not a complete measure of operational risk.
- It does not audit monitoring accuracy, CPU%/RSS collection methods, or load-test equivalence.
- It does not auto-detect which collector each run actually used; **collectors must verify** the JVM ran the intended flags/collector and archive artifacts.
- It cannot detect per-GC accounting errors if CSV values were computed inconsistently; standardize schemas by policy.

**Never wire this program's output directly into automated deployment without human review.** The filter is a post-QA helper, not a substitute for validating experimental rigor.

## 8. Collecting Real Data per Candidate

For a real service, every candidate must follow the same test protocol:

1. Deploy identical application binary/commit, JDK build, OS, dataset, and runtime limits.
2. Warm up long enough for JIT, caches, and connection pools to stabilize.
3. Run steady-state at target load and record successful/failed requests.
4. Test peak/burst if production experiences spikes, not steady-state alone.
5. Record application latency/throughput, process CPU/RSS, and GC logs/JFR over the same timeframe.
6. Repeat runs with sensible candidate order rotation to mitigate environmental drift.
7. Assemble `measurements.csv` with **explicit definitions for every column**.

A row must never be an arbitrarily cherry-picked "best number". For example, `p99Ms` is the p99 **of that specific run**, `rps` is throughput in that same window, `cpuCores` is core-equivalents from process CPU time, `rssMiB` is peak process RSS for that run, and `fullGc`/`allocationStalls` are defined event counts in that interval.

### 8.1. CPU Core-Equivalents

Derived from the delta of **process CPU time** over an interval:

```text
cpuCoreEquivalents =
    (processCpuTimeNs_end - processCpuTimeNs_start)
    / (monotonicWallTimeNs_end - monotonicWallTimeNs_start)
```

For example, a process consuming 1.7 CPU seconds in 1 wall second ⇒ **1.7 core-equivalents**, not 170% of the whole machine. In containers, also check CPU quotas and throttling; another dashboard may normalize % against total host cores.

Java exposes `com.sun.management.OperatingSystemMXBean.getProcessCpuTime()` on supporting JDKs, or use OS metrics. Document the exact measurement method to compare runs fairly.

### 8.2. Process RSS

Linux:

```bash
ps -o pid=,etime=,%cpu=,rss=,vsz= -p "$pid"
```

`ps`'s `rss` is typically in **KiB**; divide by 1024 to get MiB. Never use `vsz` (virtual size) instead of RSS. In cgroups/containers, `memory.current` is **cgroup** memory charge, not process RSS; collect both when assessing OOM risk.

Windows:

```powershell
Get-Process -Id 12345 |
    Select-Object Id, CPU, WorkingSet64, PrivateMemorySize64
```

`WorkingSet64` is Windows working set in bytes, **not strictly identical to Linux RSS**. When populating CSVs, document the source and convert units consistently.

### 8.3. Heap and Native Memory

- `MemoryMXBean.getHeapMemoryUsage()` reports heap used/committed/max.
- `jcmd <pid> GC.heap_info` reports JVM/collector heap details.
- Enable `-XX:NativeMemoryTracking=summary` when investigating native memory and accepting its overhead; then run `jcmd <pid> VM.native_memory summary scale=MB`.
- NMT `reserved` is virtual address space, not resident RAM; NMT does not cover all non-JVM library allocations.
- `-Xmx` caps **heap**, not total process RSS/memory. Never set `-Xmx` right against the container limit while forgetting non-heap/native memory.

### 8.4. Error Reporting and Invalid Runs to Discard

A run is **invalid** if:

- The load generator missed target traffic, or errors/timeouts were excluded to create artificially low p99.
- The JVM did not run the intended collector/flags; a flag was ignored or unrecognized.
- One host experienced background load, quota, or hardware differences.
- GC logs/JFR/OS metrics are missing data or clocks/windows are misaligned.
- Data was captured only while idle, or warm-up/JIT was skipped.
- RSS/CPU was sampled only once instead of throughout the run.

Never fill in `0` for Full GCs or stalls when **events were not collected**. "Not measured" does not mean "count is 0". Re-run the test or flag missing data before feeding the filter.

## 9. Selection and Rollback Rules

A decision flow can be stated transparently:

```text
A. Does Baseline PASS all SLOs?
   Yes -> keep baseline, add no flags.
   No  -> identify failing metrics.

B. Is there evidence the issue belongs to GC/heap?
   No  -> investigate app, I/O, DB, CPU quota.
   Yes -> state hypothesis and test one small change.

C. Does Candidate PASS all latency/throughput/CPU/RSS/stability checks?
   No  -> roll back; keep data for learning.
   Yes -> compare against other PASS candidates.

D. Is there a candidate with fewest overrides and sufficient safety margin?
   Yes -> select after review; validate on canary.
   No  -> gather more measurements or improve code/architecture.
```

When multiple candidates PASS:

- Prefer the **configuration with fewest overrides and simplest maintenance** given sufficient safety margin.
- Do not ignore p99.9, peaks, or variance just because p99 barely passed in three runs.
- Verify compatibility with the target deployment environment (JDK build, container limits, cloud instance size).
- Document **why each flag is kept**: which metric improved, on which workload, and what risks were accepted.
- Prepare a rollback plan for JVM upgrades, CPU quota shifts, load growth, or live-set changes.

If **no candidate PASSES**, the right answer is not "pick the best of the failing ones", but to **revisit resource budgets, workload, code, architecture, DB, or capacity scaling**.

### 9.1. What Should the Final Configuration Look Like?

Suppose a **real system** proved it needed only a larger max heap; the resulting configuration could look like:

```bash
java -Xmx768m \
  '-Xlog:gc*:file=gc.log:time,uptime,level,tags:filecount=3,filesize=20m' \
  -jar service.jar
```

Numbers and flags here are **illustrative syntax**, not a conclusion drawn from fixture data. Size `-Xmx` to your production budget; logging may have different retention rules. Never keep tested flags that failed to demonstrate clear benefit.

## 10. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| "More `-XX` flags = more optimal" | Harder JDK upgrades and root-cause analysis | Start with defaults; justify every flag with evidence |
| Copying flags from old blogs | Flags removed, changed meaning, or counterproductive | Use docs matching your exact JDK release |
| Treating G1 pause goal as a hard SLA | JVM cannot guarantee it in all cases | Treat as a **soft goal**; measure real GC/request latency |
| Seeing high p99 and immediately enabling ZGC | Cause may be DB/locks/CPU | Correlate traces with GC logs first |
| Optimizing only max GC pause | Ignores throughput, CPU, RSS, allocation stalls | Evaluate multi-metric SLOs |
| Drawing conclusions from one good run | Variance, warm-up, environmental noise | Multiple runs covering burst and steady states |
| Using GC p99 in place of request p99 | Two distinct metrics | Track both with aligned timestamps |
| Reading `heap used` as RSS | Misses native memory, mappings, committed space | Measure process RSS from OS |
| Setting `-Xmx` equal to container limit | OOM-killed due to native memory | Leave process-wide headroom |
| Changing 5 flags at once | Cannot isolate cause | One clear hypothesis/change per experiment |
| Forcing G1 young-gen size without evidence | Disables pause-goal adaptation | Let G1 adapt using defaults |
| Using `ZGenerational` on JDK 24+ | Unsupported/removed flag | Pass `-XX:+UseZGC` when ZGC is needed |
| Ignoring CPU quota for ZGC | Concurrent workers starve; stalls spike | Inspect cgroup throttling and CPU load |
| Checking only averages | Misses request tail latency | Track p95/p99/p99.9 and error rates |
| Ignoring throughput when ZGC lowers pauses | May miss target load capacity | Treat throughput as a hard constraint |
| Filling zero for unmeasured events | False-positive PASS | Discard incomplete runs |
| Comparing G1/ZGC across different JDKs/hosts | Cannot conclude about collectors | Hold test conditions constant |
| Calling synthetic fixtures real benchmarks | Invalid operational decisions | Collect real data and QA metric sources |
| Failing to save logs/commands/versions | Configuration becomes irreproducible | Archive measurement artifacts and rollback plans |
| Changing flags just because GC count rose | GC count is not an SLO | Inspect pauses, CPU, memory, and app behavior |

## 11. Exercises and Answers

**Exercise 1.** Baseline already meets p99, throughput, CPU, RSS, and has zero stalls. Should you always switch to ZGC because its GC pauses are shorter?

**Answer:** Not automatically. If the baseline meets all targets, keep the simpler configuration; choose ZGC only when it delivers meaningful value without breaching other budgets.

**Exercise 2.** G1 shows a few pauses exceeding `MaxGCPauseMillis=80`. Does that prove the JVM broke its contract?

**Answer:** No. It is a **soft goal**. Inspect logs, heap headroom, workload, and actual SLOs.

**Exercise 3.** A ZGC candidate achieves 9 ms p99, while heap-only achieves 35 ms. SLO is p99 ≤ 40 ms and throughput ≥ 1,000 req/s. ZGC hits only 990 req/s in one run. Which should be chosen if heap-only passes every threshold?

**Answer:** Under the exercise policy, heap-only PASSES while ZGC is rejected for missing throughput. "Smaller GC pause or p99" cannot override another mandatory constraint.

**Exercise 4.** Can raising `-Xmx` increase RSS?

**Answer:** Yes. `-Xmx` caps heap, not fixed process RSS, yet larger headroom can allow the JVM to use and commit more memory. Always measure actual footprint.

**Exercise 5.** Seeing a 200 ms GC cycle in logs, can you say the application stopped-the-world for 200 ms?

**Answer:** No. Concurrent phases may account for much of it. Inspect actual pause events.

**Exercise 6.** Why keep timestamped logs and identical workloads between baseline and candidate?

**Answer:** To align GC timing with request latency and CPU/RSS, avoiding false conclusions from load or environment shifts.

**Exercise 7.** The sample program prints `selected=heap768`. Should every Java 15+ service use `-Xmx768m`?

**Answer:** No. That output comes from a **completely synthetic fixture**. Real decisions require measuring your real application and sizing to container/host budgets.

**Exercise 8.** Some runs had no GC logs, yet the evaluator filled `allocationStalls=0`. Where is the error?

**Answer:** That is **missing data**, not confirmed zero. Re-measure or exclude the run from the filter.

**Exercise 9.** Three candidates PASS: baseline (0 extra flags), raised heap (1 flag), ZGC (2 flags). Which should be chosen under the minimal principle?

**Answer:** Baseline, provided it has adequate safety margin and reliable tests. Do not add flags solely to reduce a metric that already meets its SLO.

## Key Takeaways

**The best GC configuration is not the one with the most flags, but the one with the fewest overrides that meets all measured targets.** Start with a baseline on JVM defaults, identify the collector/heap, and record business p99, throughput, CPU, RSS, GC pauses, and stalls. When a metric misses target, formulate **one hypothesis**, make one purposeful change, run the same workload multiple times, and keep or roll back based on evidence. With G1, `MaxGCPauseMillis` is a **soft goal**; with ZGC, performance hinges on headroom and CPU for concurrent GC. On modern JDKs, apply only currently supported flags and leave legacy GC tricks behind.

### Official Documentation

- [Oracle JDK 25 — Garbage-First Garbage Collector Tuning: prefer defaults and Xmx](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html)
- [Oracle JDK 25 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/z-garbage-collector.html)
- [Oracle JDK 24 — ZGC generational only, SoftMaxHeapSize, headroom](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html)
- [Oracle JDK 25 — java command, UseG1GC/UseZGC, Xlog, JVM options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [OpenJDK JEP 377 — ZGC production (Java 15)](https://openjdk.org/jeps/377)
- [OpenJDK JEP 439 — Generational ZGC (JDK 21)](https://openjdk.org/jeps/439)
- [OpenJDK JEP 474 — Generational ZGC by Default (JDK 23)](https://openjdk.org/jeps/474)
- [OpenJDK JEP 490 — Remove Non-Generational ZGC (JDK 24)](https://openjdk.org/jeps/490)
- [Java SE 17 — MemoryMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Java SE 17 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html)
