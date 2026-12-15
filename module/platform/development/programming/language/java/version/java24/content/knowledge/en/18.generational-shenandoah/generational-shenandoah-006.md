# Reading GC Logs and Evaluating Pause Time, Throughput, and Memory Usage

> **Chapter:** Generational Shenandoah · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** 29/11/2026.  
> The goal of this lesson is to read indicators of **young/old collection, stop-the-world pauses, concurrent work, collection failures, and heap usage** in Generational Shenandoah logs; design controlled comparisons; and choose a GC according to the application's **latency SLO, throughput, CPU, and memory limits**. Scope prioritizes knowledge still applicable on **JDK 25–27**, while accurately distinguishing the experimental status of **JDK 24**.

## 1. Current Status and Correct Flags per JDK

**Generational Shenandoah is no longer experimental starting in JDK 25**, yet it **is not Shenandoah's default mode on JDK 27**. Three milestones must be kept distinct:

| JDK | JEP | Status of Generational Shenandoah | Usage |
| --- | --- | --- | --- |
| **24** | [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404) | **Experimental**, opt-in; JDK 24 non-LTS | `-XX:+UnlockExperimentalVMOptions -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **25 (LTS)** | [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521) | **Product feature**, opt-in; no experimental unlock needed | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` |
| **26–27** | Continues JEP 521 | **Product feature**, opt-in | Same as JDK 25 |
| **28 — unreleased as of 11/2026** | [JEP 535 — Generational Mode by Default](https://openjdk.org/jeps/535) | Planned to change default and deprecate non-generational | **Do not treat as behavior already active on JDK 27** |

[Oracle Java Command JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) states that `ShenandoahGCMode` has two values:

- `satb`: **single-generation** mode using snapshot-at-the-beginning; **default on JDK 27** if Shenandoah is selected without specifying a mode.
- `generational`: **two-generation young/old** mode, still collecting mostly concurrently with the application; must be chosen **explicitly** to use.

**Caution:** The default GC of many common HotSpot builds is **G1**, not Shenandoah. `java -jar app.jar` does not automatically use Shenandoah; `java -XX:+UseShenandoahGC -jar app.jar` picks Shenandoah, yet on JDK 27 **it is still `satb`**. Always verify **both collector and mode** before interpreting numbers.

`ShenandoahGCHeuristics=adaptive` is the default heuristic and **the only supported option when `ShenandoahGCMode=generational`** on JDK 27. Do not copy Shenandoah `satb` tips using `static`/`compact` onto generational mode. Nor should `-XX:MaxGCPauseMillis` be treated as a hard pause-time guarantee; SLOs must be verified with real measurements.

Sources: [Oracle JDK 27 `java` manual](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), [Red Hat OpenJDK 25 release notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html-single/release_notes_for_red_hat_build_of_openjdk_25.0.1/index), [JEP 404](https://openjdk.org/jeps/404), [JEP 521](https://openjdk.org/jeps/521), [JEP 535 — JDK 28 plan](https://openjdk.org/jeps/535).

## 2. Mechanism: Two Generations While Still Prioritizing Short Pauses

Shenandoah is a **concurrent garbage collector**: steps such as marking and evacuation run concurrently with Java application threads (*mutators*), reducing the need to pause the entire application for long phases. Generational mode adds classification by **object age/lifetime**, matching the reality that most newly allocated objects die early.

```mermaid
flowchart TD
    A["Application allocates objects"] --> B["Young generation: new objects"]
    B --> C{"Object survives young GCs?"}
    C -- "No" --> D["Reclaim short-lived memory"]
    C -- "Yes, old enough" --> E["Promoted to old"]
    E --> F["Old generation: long-lived objects"]
    F --> G["Old/global collection when needed"]
    B --> H["Concurrent GC phases + brief STW pauses"]
    F --> H
    H --> I["Mutators share CPU with GC except during pauses"]
```

**Why throughput can improve:** When most allocations are temporary, the GC can clean up the young generation without repeating the same volume of work over the entire heap on every cycle. However, generational mode carries **write barriers, remembered-set/cross-generation tracking, and promotion costs**; it is not automatically faster than single-generation on every workload.

| Component | Meaning for logs and performance |
| --- | --- |
| **Young** | Reclaims many short-lived objects; there may be many young cycles in a measurement window |
| **Old** | Holds long-lived objects; steady old growth calls for inspecting retention, promotion, fragmentation, and old/global cycles |
| **Global** | Collects across a wider scope than young; check triggers and causes |
| **Concurrent marking** | Marks reachable objects while the application continues running; **its duration is not total STW pause time** |
| **Concurrent evacuation/update references** | Relocates objects/updates references concurrently; can consume CPU and memory bandwidth |
| **Pause Init/Final ...** | **Stop-the-world** synchronization points; read durations at the end of the line in `ms` |
| **Degenerated GC** | Fallback when a normal concurrent cycle cannot be sustained; typically causes longer pauses |
| **Full GC** | Whole-heap rescue/collection path, potentially heavy stop-the-world; worth investigating even if rare |

**Do not equate** “many young GCs” with “very slow”: you can have many brief young phases, lower total GC CPU, fewer full GCs, and higher throughput. Conversely, do not assume “few full GCs” is automatically good: high concurrent CPU or poor p99 latency remains a problem.

## 3. Enabling the Right Mode and Verifying the JVM Actually Uses It

### 3.1. Java 25–27: Recommended Configuration for Trials

Example on JDK 25 LTS or JDK 27 with Shenandoah included:

```bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xms1g -Xmx1g \
  -Xlog:gc*:file=gc-gen.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

On **Windows PowerShell**, place it on a single line or use PowerShell line-continuation syntax instead of POSIX shell backslashes:

```powershell
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms1g -Xmx1g "-Xlog:gc*:file=gc-gen.log:time,uptime,level,tags:filecount=5,filesize=20M" -jar app.jar
```

`-Xlog:gc*` captures messages having at least the `gc` tag at `info` level, including combinations like `gc,heap`/`gc,ergo`; output rotates across up to five files of ~20 MiB each. Use `time` and `uptime` to correlate timestamps with application logs. `app.jar` is only an example: substitute an artifact runnable on your target JDK.

### 3.2. Java 24: Only to Reproduce the Experimental Feature

```bash
java \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xms1g -Xmx1g \
  -Xlog:gc*:file=gc-gen24.log:time,uptime,level,tags \
  -jar app.jar
```

This is the **historical JDK 24 configuration**; `UnlockExperimentalVMOptions` is unnecessary when using **product mode from JDK 25**. Do not stay on non-LTS JDK 24 for new production deployments in late 2026 just to try Generational Shenandoah.

### 3.3. Checks Before Comparing Performance

```bash
java -version
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational \
  -Xlog:gc -version
java -Xlog:help
```

Running `-version` above only proves the VM **accepts the flags and includes the collector**, not that GC will be faster. Some vendors, runtime images, or platforms lack Shenandoah; if you get errors like `Unrecognized VM option` or `Shenandoah GC is not supported`, pick a supported build and check permissions/configuration rather than forcing other flags.

While the application is running:

```text
jcmd <PID> VM.version
jcmd <PID> VM.command_line
jcmd <PID> VM.flags -all
jcmd <PID> GC.heap_info
```

Replace `<PID>` with the actual process ID, only on processes you are permitted to attach to; check `ShenandoahGCMode`, `UseShenandoahGC`, heap/GC sizing, and JDK version. Some container setups disable attach; in those cases rely on startup GC logs and centrally managed launch flags.

**Log warning:** Phase names, log levels, `Young`/`Old` markers, and verbosity differ among JDK 24, 25, and 27. **Do not grep only for “Shenandoah” and assume generational is active**, because `satb` mode uses Shenandoah too. Cross-check active flags and young/old events.

## 4. Unified GC Logging: Reading Syntax and Detail Levels Accurately

JDK 24–27 use HotSpot **Unified Logging**, with the general format:

```text
[time][uptime][level][tags] GC(n) <description / phase> <elapsed>
```

| Field | Practical meaning |
| --- | --- |
| `time` | Wall-clock timestamp; correlate with request latency and CPU/cgroup metrics |
| `uptime` | Seconds since JVM start; handy for ordering events within one process |
| `level` | `info`, `debug`, `trace`...; higher verbosity can alter overhead |
| `tags` | `gc`, `gc,start`, `gc,heap`, `gc,ergo`, `safepoint`...; one line may have multiple tags |
| `GC(n)` | ID of the GC cycle/event group, linking related phases |
| `Pause` | Indicates a full pause of Java mutators (*STW*) in Shenandoah; count duration only on completed lines |
| `Concurrent` | Collector running alongside the application; its duration **is not an STW pause** |
| `xxxM->yyyM(zzzM)` | Before→after occupancy (out of capacity); **scope may be whole-heap or per-generation depending on the line** |

### 4.1. Recommended Log Levels

```bash
# Baseline sufficient to compute most GC pauses/cycles:
-Xlog:gc:file=gc-simple.log:time,uptime,level,tags

# Observe the full gc tag group, suited for load tests:
-Xlog:gc*:file=gc-detailed.log:time,uptime,level,tags:filecount=5,filesize=20M

# Add heuristic decisions, heap, and safepoints during investigation:
-Xlog:gc*=info,gc+ergo=debug,gc+heap=debug,safepoint=info:file=gc-debug.log:time,uptime,level,tags:filecount=5,filesize=20M
```

The lines above are **JVM options**—use **one configuration per run**, not standalone shell commands. If a particular tag combination does not exist in your JDK build, check `java -Xlog:help` and adjust. Enabling `debug/trace` on hot workloads increases log size, I/O, and overhead; keep logging identical across comparison runs.

**Do not use legacy Java 8 logging flags** such as `-XX:+PrintGCDetails`, `-XX:+PrintGCTimeStamps`, or `-XX:+PrintTenuringDistribution` as your standard on modern JDKs. Use `-Xlog` and verify tags against the VM. Sources: [Oracle Java 27 — Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), [Oracle Java 27 — Migration GC Logging](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html).

### 4.2. Log-Reading Example — **Illustrative, Not Measured Output**

```text
[0.025s][info][gc] Using Shenandoah
[3.120s][info][gc] GC(7) Pause Init Mark (Young) 0.45ms
[3.167s][info][gc] GC(7) Concurrent marking (Young) 220M->245M(512M) 46.50ms
[3.170s][info][gc] GC(7) Pause Final Mark (Young) 0.90ms
[3.194s][info][gc] GC(7) Concurrent evacuation (Young) 240M->173M(512M) 23.40ms
[3.195s][info][gc] GC(7) Pause Final Update Refs (Young) 0.50ms
```

The lines above are a **synthetic sample for conceptual reading**; exact phase names, heap numbers, ordering, and log levels **do not represent exact output across all JDK builds**. In real systems, rely only on logs written by your target JVM, and never validate parsers against illustrative examples.

How to interpret:

- `GC(7)` links the phases of one cycle (e.g., young).
- `Pause Init Mark 0.45ms`, `Pause Final Mark 0.90ms`, and `Pause Final Update Refs 0.50ms` are **three separate STW pauses**. Illustrative total = **1.85 ms** (for those three lines alone).
- `Concurrent marking ... 46.50ms` and `Concurrent evacuation ... 23.40ms` are work running in parallel with mutators. **Do not add 46.50 + 23.40 into STW pause time**.
- `220M->245M(512M)` does not mean “GC broke because heap grew”: the application can **keep allocating during the concurrent phase**, and this line reports occupancy at two points in time.
- `(Young)` in the phase label illustrates the **generational scope**; if the log says `Old`/`Global`, do not apply the same assumption about which object set was processed.

Do not sum **a cycle summary line** and **sub-phases of that same cycle** as independent durations; doing so frequently corrupts GC duration charts.

## 5. Distinguishing Pause Time, GC Cycle Duration, and Request Latency

For low-latency GCs, there are at least **three distinct quantities**:

1. **STW pause duration**: how long mutators are paused at a specific GC safepoint. Lines with `Pause ... <ms>` or JFR `jdk.GCPhasePause` help measure this.
2. **Concurrent GC duration**: how long a GC activity runs alongside the application. It can consume CPU and memory bandwidth over longer spans **without completely stopping Java threads**.
3. **Application response latency**: time from request arrival to completion; affected by GC, CPU, locks, thread scheduling, I/O, and downstream resources.

**Do not say “p99 request latency = p99 GC pause”**. A 1 ms GC pause may coincide with a request waiting 100 ms on a DB; a long concurrent GC phase can also indirectly raise tail latency via CPU contention. SLO analysis requires combining **GC logs + request metrics + CPU/network/DB**.

### 5.1. Meaningful Pause Statistics

| Metric | Formula / interpretation | Usage |
| --- | --- | --- |
| **Pause count** | Number of **completed STW pause events** in the window | Compare frequency over equal test lengths |
| **Maximum pause** | `max(pause_ms)` | Worst-case check; sensitive to single outliers |
| **p50/p95/p99 GC pause** | Percentiles of properly filtered **pause events** | Not synonymous with request percentiles |
| **Total STW wall time** | Sum of **non-overlapping/non-double-counted** STW pause durations in the window | Fraction of time the JVM was paused |
| **STW fraction** | `total_stw_ms / wall_elapsed_ms` | Measures time lost to STW, **not total GC overhead** |
| **Concurrent cycle duration** | From cycle/phase start to finish | Analyzes GC progress; do not add into STW |
| **Degenerated/Full count & time** | Number of fallbacks and associated pause lengths | Signal of insufficient heap/headroom or GC falling behind |

Suppose you observe **4 pauses**: `[0.4, 0.7, 1.2, 6.0] ms`. Here `max=6.0ms` and `total=8.3ms`. With only four samples, **p99 is unstable** and depends on a tool's percentile/interpolation rule: do not commit to a strict p99 GC SLO based on just a few dozen events.

**Data selection cautions:**

- Do not count `[gc,start]` lines announcing a phase start as a completed pause; many lines carry only a phase name **without a duration**.
- Do not add `gc,phases` subphases on top of their parent total pause; that **double-counts**.
- Do not treat `Full GC` as a normal event when targeting a concurrent collector; analyze its cause and impact separately.
- If GC logs rotated or lost files, do not compute metrics over incomplete data while still labeling it “the full period”.

### 5.2. Computing Application p95/p99 Latency Properly

An application SLO might be: *“99% of HTTP requests finish under 80 ms at 2,000 req/s”*. Measure this via a client/load generator or end-to-end telemetry, not from `Pause Final Mark` numbers in GC logs. Correlate timestamps of latency spikes with `Pause` events, `Full/Degenerated`, CPU throttling, DB pool waits, and network errors.

One observation window should capture:

```text
wall_clock:     2026-11-29 09:00:00 -> 09:10:00 (+0700)
workload:       2,000 rps target, 100 concurrent clients
application:    p50 / p95 / p99 / max latency, errors, actual completed rps
GC:             Pause count, p95/p99/max, total STW, Degenerated/Full
CPU/system:     user/sys CPU time, throttling, RSS, GC worker utilization
memory:         heap used after GC, heap committed, old occupancy, OOMs
```

Even with short GC pauses, if **application p99 misses the SLO**, never conclude a configuration is good just because a few GC log lines look clean.

## 6. Throughput: Concurrent GC Can Still Slow the Application Down

**Useful throughput** is normally completed business work per unit time (*requests/s*, transactions/s, records/s), not “lowest total GC time”.

```text
throughput = successful requests / actual measurement duration (seconds)
error_rate = failed requests / total requests (same window)
```

For an illustrative example:

| Configuration | Completed rps | Request p99 | Max STW pause | Process CPU | Degenerated/Full |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shenandoah `satb` | 1,850 | 92 ms | 7 ms | 75% quota | 0 |
| **Shenandoah generational** | **1,970** | **79 ms** | 8 ms | 77% quota | 0 |
| G1 | 2,010 | 103 ms | 45 ms | 70% quota | 0 |

**Numbers in this table are completely hypothetical to illustrate decision-making, not a benchmark executed here.** If the requirement is p99 under 80 ms, generational meets it in this example while G1 does not; if the SLO allows 120 ms and prioritizes CPU cost efficiency, the conclusion may reverse.

### 6.1. Why Taking “GC Time / Wall Time” Is Wrong

In purely STW collectors, people sometimes estimate *mutator utilization* from the fraction of non-GC time. Because Shenandoah has many **concurrent phases**, however:

- Concurrent phases **overlap with application runtime**.
- Computing `1 - (sum of all GC phase durations) / wall time` can yield wrong or even negative numbers due to summing concurrent intervals.
- **STW fraction** measures only full application stops; it does not capture CPU taken by the collector **while running in parallel**.
- Estimating GC cost requires **CPU time**, cgroup quota/throttling status, GC worker time if available, alongside measuring **actual throughput**.

A configuration with a 1 ms max pause can still hurt throughput if GC threads saturate CPU frequently. Conversely, a modest CPU cost may be a worthwhile tradeoff to achieve low p99 latency and avoid full GCs.

## 7. Analyzing Memory Usage at the Right Level

**Java heap occupancy is not process RSS**. In Generational Shenandoah, you must also distinguish **young**, **old**, **free/reserve/headroom**, **committed**, and **live**.

| Concept | Interpretation | Common pitfalls |
| --- | --- | --- |
| `-Xmx` | Maximum heap limit | Does not mean the JVM has committed or used all of it |
| `-Xms` | Configured initial heap | Setting `Xms=Xmx` can mask RSS differences when comparing GCs |
| **Used heap** | Space in use at a measurement point | With concurrent GC active, this can rise between log lines |
| **Live heap after collection** | Reachable object volume after a suitable GC phase | Must be sampled at consistent post-GC points, not arbitrary lines |
| **Young occupancy** | Objects in young and regions assigned to the young generation | Changes rapidly; understand event labels and GC mode |
| **Old occupancy** | Long-lived objects, promotions, large objects per collector rules | Steady growth can mean retention, insufficient old reclamation, or a leak |
| **Committed heap** | Memory committed by the VM | Can be substantially larger than live heap |
| **RSS / cgroup memory** | Resident memory of the entire process/container | Includes heap + metaspace + threads + code cache + native memory |
| **Allocation rate** | Bytes allocated per unit time | High rate alone does not prove a leak; inspect survival rate |

### 7.1. Reading Numbers Like `220M->173M(512M)`

A `before->after(capacity)` figure describes an occupancy snapshot; scope may be the total heap or a specific generation depending on tags and message type. **Do not** compute `220-173=47M` and claim “47M was freed from young” if the log line reports **whole-heap occupancy** for a concurrent phase.

Nor is `before > after` guaranteed. During concurrent marking/evacuation, the application keeps allocating, so `after` can actually increase. Look further at `[gc,heap]`, generation names, collection completion timestamps, and snapshots after a qualifying GC.

### 7.2. Headroom Determines Whether Fallbacks Are Avoided

Shenandoah needs sufficient **headroom** to finish concurrent cycles **while mutators continue allocating**. If the heap is too tight or an allocation spike arrives too fast, GC may fail to reclaim/evacuate in time, triggering a **Degenerated** or **Full** fallback. Generational mechanics improve the odds of reclaiming short-lived garbage, yet **do not turn an under-provisioned heap into infinite headroom**.

Read GC logs to trace the causal chain:

```text
Allocation surges
    ↓
Available/free heap or generation reserve drops low
    ↓
Heuristics trigger Young/Old/Global cycle
    ↓
Can GC reclaim in time and leave headroom?
    ├─ Yes: returns to normal cycles
    └─ No: Degenerated / Full GC → large pauses, SLO impact
```

Investigate signs such as `Allocation Failure`, `Degenerated GC`, `Full GC`, `OutOfMemoryError`, promotion volumes, old growth, and post-collection heap ratios. Seeing **one** full GC during startup/diagnostics does not carry the same severity as **repeated full GCs under steady load**; analyze root causes and frequency.

### 7.3. Memory Metrics in Containers

Keep cgroup limits, `-Xms/-Xmx`, JVM update level, GC, CPU quota, and native memory usage identical when measuring. **Lower heap used does not automatically mean lower RSS**, especially when `Xms=Xmx`, pre-touch, or page retention keeps committed memory similar. In production, track `container_memory_working_set` / cgroup `memory.current` and OOM kills separately from Java `OutOfMemoryError`.

When native memory growth is suspected, enable **Native Memory Tracking** mindful of its overhead (`-XX:NativeMemoryTracking=summary`) and inspect `jcmd <PID> VM.native_memory summary`; **NMT is not enabled by default**, and NMT does not account for all memory allocated by native libraries outside VM tracking.

## 8. JFR to Verify GC Pauses and Causes of Latency Spikes

Text GC logs are fast for quick inspection, while **JFR (Java Flight Recorder)** provides structured event data that can be correlated with CPU, allocations, and safepoints.

```bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xms1g -Xmx1g \
  -XX:StartFlightRecording=filename=shenandoah.jfr,settings=profile,dumponexit=true \
  -Xlog:gc*:file=shenandoah.log:time,uptime,level,tags \
  -jar app.jar
```

Inspect using `jfr` if your JDK includes the tool:

```text
jfr summary shenandoah.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause shenandoah.jfr
```

Event names and fields depend on the JDK and JFR configuration; if an event is absent, check recording settings, event thresholds, and build version. `jdk.GarbageCollection` represents collection summary data and **does not automatically mean a single stop-the-world pause**; `jdk.GCPhasePause` captures pause phases. Do not sum a summary event together with phase pauses from the same cycle.

For production analysis:

- Find long GC pauses and align them with **p99 latency spikes**.
- Inspect `GCPhasePause` alongside **CPU load, allocation rate, thread states, and class loading**.
- If GC pauses do not align with tail latency, investigate **concurrent CPU saturation, I/O, lock contention, and throttling**.
- Run recordings with **identical configuration** across A/B branches and verify profiler overhead does not skew results.

Sources: [Oracle JDK 27 — JFR & Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html), [Oracle Java 27 — Flight Recorder](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 9. Designing a Fair A/B Test on the Same JDK

Scientific goal: evaluate **whether Generational Shenandoah improves your system's workload**, not merely find pretty GC logs. You need at least **two Shenandoah configurations on the same JDK binary**; optionally add G1/ZGC when selecting a collector.

| Branch | GC mode | Specific flags | Purpose |
| --- | --- | --- | --- |
| **A — baseline** | Single-generation Shenandoah `satb` | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb` | Compare against Shenandoah's pre-generational algorithm |
| **B — treatment** | Generational Shenandoah | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` | Measure two-generation benefits on the same JVM |
| **C — optional** | G1 | `-XX:+UseG1GC` | Understand tradeoffs against the default collector |
| **D — optional** | ZGC | `-XX:+UseZGC` | Compare latency/CPU/memory with another low-latency collector |

On **JDK 25–27**, **A/B** require no `UnlockExperimentalVMOptions`. On **JDK 24**, add unlock **only for B** since B is experimental; release 24 is only for historical study. Do not compare **JDK 24 A vs JDK 27 B** to conclude Generational Shenandoah is better: different JDKs also change JIT, GC, CDS, compact object headers, compiler, and libraries.

### 9.1. Factors That Must Stay Fixed

- **JDK vendor/build/update, OS/arch, CPU model, CPU quota/vCPU, cgroup limit**; use identically configured images/containers.
- **Application artifact**, classpath/module path, request distribution, read/write ratio, payload sizes, live set, and warm-up steps.
- **`-Xms/-Xmx`**, compact headers, compressed oops, large pages, memory pre-touch, GC log/JFR settings; if a GC option does not support a specific flag, document the difference clearly.
- **Client concurrency, request arrival rate, duration**, and data seeds; repeat multiple runs and randomize A/B order to reduce cache/host bias.
- **Downstream** conditions: DB connection pools, API rate limits, I/O, network, and auxiliary services; if those are the bottleneck, throughput cannot reflect GC differences.

### 9.2. Test Multiple Workload Shapes

| Workload | What to verify |
| --- | --- |
| Heavy **short-lived allocations** | Young reclamation, allocation throughput, and GC CPU |
| **Large live set** / long-lived caches | Old cycles, old occupancy, promotion, memory overhead |
| Sudden **allocation bursts** | Ability to avoid Degenerated/Full GCs, p99 latency spikes |
| **Heap near limits** | Headroom, OOM, degraded GC, throughput |
| **Steady throughput** for 15–30 minutes or longer | Post-warmup GC ergonomics, steady state |
| **Cold startup/scale-up** | Startup, CDS/AOT, and JIT (measure separately from steady state) |
| **Production-like read/write/thread mix** | Cross-generation references and write-barrier costs |

Run long enough for **both young and old/global cycles to appear** if evaluating old footprint; drawing conclusions from a few-second test does not reflect sustained collector behavior. If no events appear, do not assume “no GC means faster”; inspect allocation volume and the measurement window.

### 9.3. Decision Metrics Framework

```mermaid
flowchart TD
    A["A/B on same JDK and same workload"] --> B["Read GC log/JFR"]
    B --> C["GC: max/p99 pause, Full/Degenerated, concurrent CPU"]
    B --> D["Heap: live set, young/old occupancy, headroom"]
    A --> E["Application: completed rps, p99 latency, error rate"]
    A --> F["System: CPU, cgroup RSS, throttling, OOM"]
    C --> G{"SLO + resources + stability all met?"}
    D --> G
    E --> G
    F --> G
    G -- "Yes" --> H["Canary and monitored rollout"]
    G -- "No" --> I["Diagnose bottlenecks before tuning"]
```

**The decision must be a data-backed tradeoff**. For example, if generational raises throughput by 9% while raising RSS by 12% inside a container already near OOM, weigh the cost/stability risk before choosing it. Conversely, if request p99 and allocation failures improve markedly at the same footprint, that evidence matters far more than young cycle counts.

## 10. Controlled Experimental Load Example in Standard Java

The example below allocates **many short-lived objects** alongside a set of **temporarily retained objects**. It is useful for producing GC logs in a learning environment, **not as a replacement for real service benchmarks**.

Create `ShenandoahLoad.java`:

```java
import java.util.concurrent.TimeUnit;

public class ShenandoahLoad {
    // Kept alive until the end of the run to observe a steady live set.
    static volatile byte[][] retained;
    static volatile long sink;

    public static void main(String[] args) {
        int seconds = args.length == 0 ? 60 : Integer.parseInt(args[0]);
        if (seconds <= 0) throw new IllegalArgumentException("seconds > 0");

        byte[][] ring = new byte[4096][];
        long started = System.nanoTime();
        long deadline = started + TimeUnit.SECONDS.toNanos(seconds);
        long operations = 0;
        long checksum = 0;

        while (System.nanoTime() < deadline) {
            int size = 256 + (int) (operations & 511);
            byte[] temporary = new byte[size];
            byte[] surviving = new byte[2048];
            surviving[0] = (byte) operations;

            ring[(int) (operations % ring.length)] = surviving;
            checksum += temporary.length + surviving[0];
            operations++;

            if ((operations & 8191L) == 0) {
                // Observable write to reduce risk of JIT eliminating the workload.
                sink = checksum;
            }
        }

        retained = ring;
        sink = checksum;
        double elapsed = (System.nanoTime() - started) / 1e9;
        System.out.printf("operations=%d elapsed=%.3fs ops_per_sec=%.1f checksum=%d%n",
                operations, elapsed, operations / elapsed, checksum);
    }
}
```

Compile on JDK 25/27:

```bash
javac ShenandoahLoad.java

# A: Single-generation Shenandoah, explicit mode
java -Xms256m -Xmx256m \
  -XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb \
  -Xlog:gc*:file=run-satb.log:time,uptime,level,tags \
  ShenandoahLoad 60

# B: Generational Shenandoah, same JDK/heap/input
java -Xms256m -Xmx256m \
  -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational \
  -Xlog:gc*:file=run-gen.log:time,uptime,level,tags \
  ShenandoahLoad 60
```

This experiment exhibits variability from JIT, runtime, and CPU scheduler; `ops_per_sec` is only **internal throughput of the synthetic loop**, not HTTP requests or real application capacity. The `ring` array holds roughly 8 MiB of live data plus sub-array overhead; `temporary` may be optimized away by the JIT in some cases. To measure actual allocation behavior, use **JFR allocation samples/GC logs** instead of assuming allocated bytes equal a theoretical multiplication of Java source lines.

**Do not intentionally trigger `OutOfMemoryError` in production** to force full GCs. If using a test program to explore heap pressure, run it in a test environment with bounded cgroup/heap limits and capture full logs/traces.

## 11. Aggregating GC Log Results Without Misreading Them

### 11.1. Proper Processing Steps

1. **Identify config**: JDK/vendor/VM version, `ShenandoahGCMode`, GC heuristics, `-Xms/-Xmx`; confirm young/old events exist.
2. **Select the steady-state window**: exclude JVM startup/warm-up and shutdown; align timestamps with the load test.
3. **Group by `GC(n)`** without assuming one line equals an entire cycle.
4. **Filter completed STW pauses**: events with `Pause` and an `ms` duration; exclude `gc,start` and nested subphases when summing.
5. **Separate concurrent phases**: compute durations separately to inspect GC progress/CPU work; do not include them in STW p99.
6. **Count fallbacks**: Degenerated, Full GC, allocation failures, OOMs; note timestamps and preceding heap pressure.
7. **Compute distributions**: count, max, p50/p95/p99, and total STW with an adequate sample size.
8. **Read heap at consistent points**: clear before/after collection and generation scope; do not treat every `M->M` as live set.
9. **Combine request throughput/latency + CPU + RSS** to judge results.
10. **Archive raw logs, parser config, and JDK version** for reproducibility; cross-check analysis tool outputs against JFR and log labels.

### 11.2. Example Summary Table After Analysis

The table below is a **report template to populate from measured data**, not numbers produced by a run in this lesson:

| Metric | Shenandoah `satb` | Shenandoah `generational` | Evaluation direction |
| --- | --- | --- | --- |
| Actual completed rps | … | … | Higher without increasing error rate |
| HTTP p99 latency (ms) | … | … | Must stay below SLO threshold |
| GC STW p99 / max (ms) | … | … | Lower is helpful, though not sufficient alone |
| Total STW / 10 min (ms) | … | … | Avoid double-counting phases |
| Young cycle count | N/A | … | Compare mechanisms properly; more cycles is not inherently bad |
| Old/global cycle count | … | … | Inspect old reclamation and causes |
| Degenerated GC count | … | … | Usually expected to be very low / 0 |
| Full GC count | … | … | Usually expected to be very low / 0 |
| Live heap after GC (MiB) | … | … | Under identical input data |
| Process RSS / cgroup peak (MiB) | … | … | Reflects total operational RAM |
| Process CPU / GC CPU | … | … | Cost/performance |
| OOM, errors, timeouts | … | … | No correctness regressions acceptable |

### 11.3. Notes on GCViewer/GCEasy and Custom Parsers

Not every GC log parser understands **Generational Shenandoah in JDK 25–27**. A parser written for single-generation Shenandoah `satb` may:

- Fail to recognize `Young`/`Old` and classify everything as global.
- Count `Concurrent` durations as `Pause`, artificially inflating max GC pause.
- Fail to distinguish a `gc,start` line from a completed line.
- Sum subphase durations with parent phase totals, causing double-counting.
- Fail to recognize or misclassify `Degenerated` / `Full`.

When writing a custom parser, use test inputs **from your exact JDK build**; rely on **tags/levels, GC IDs, event types, and JFR metadata** rather than a naive regex grabbing the trailing number on every line. A dashboard failing to recognize Generational Shenandoah **is not proof that GC isn't working**.

## 12. Diagnosing Critical Cases

| Observed symptom | Proper interpretation | Next action |
| --- | --- | --- |
| Startup logs `Using Shenandoah` with no Young/Old | Likely running in **`satb`** mode | Check `ShenandoahGCMode` in `VM.flags -all` |
| `ShenandoahGCMode=generational` rejected on JDK 24 | Forgot `UnlockExperimentalVMOptions` or build lacks mode | Use proper JDK 24 flags; avoid non-LTS JDK 24 for new production |
| Many short `Pause ... (Young)` events | Young cycles are doing their job; not inherently a problem | Check total STW, allocation rate, and request throughput |
| Concurrent marking/evacuation takes long | Collector is working concurrently; duration is not STW | Check CPU quota, GC workers, allocations, and application behavior |
| Heap occupancy rises while concurrent GC runs | Mutators keep allocating; line is a phase snapshot | Read post-complete-collection heap, old live set, and headroom |
| Old occupancy climbs steadily over hours | Long-lived cache growth, promotion, leak, or insufficient old collections | Heap dump/JFR in staging; check allocation-retention |
| Repeated `Degenerated GC` | Concurrent collection cannot keep pace with pressure | Inspect `-Xmx`, allocation bursts, CPU contention, free reserve |
| `Full GC` causes p99 spikes | Expensive fallback; prioritize investigation | Analyze root causes, heap/live set, scaling, and GC logs |
| Very low GC pauses yet high request p99 | Likely I/O, locks, CPU throttling, or concurrent GC CPU contention | Correlate JFR, request traces, CPU, and DB metrics |
| Throughput rises, yet RSS/cgroup peak rises sharply | Memory-versus-CPU/time tradeoff | Evaluate RAM budget, OOM risk, deployment density |
| Gen mode with `ShenandoahGCHeuristics=compact` fails | Generational supports only `adaptive` per JDK 27 man page | Remove incompatible heuristics |
| GC log parser reports 1 s p99 pause while JFR shows a few ms | Probably counting concurrent cycles as STW or double-counting | Verify `Pause`/`Concurrent` labels and JFR phase pauses |
| Benchmark on default Java 27 shows no Shenandoah | Default collector is not Shenandoah | Enable `-XX:+UseShenandoahGC`, verify collector/mode |
| Java 24 vs Java 27 results shift dramatically | Many non-GC changes across versions | Run A/B on the **same JDK** before comparing versions |

### Should You Immediately Switch to G1 or ZGC?

No single GC wins every workload. **G1** is often a solid baseline for general applications; **ZGC** also targets low latency; **Generational Shenandoah** can be attractive with high allocation rates, short pause goals, and improved throughput under bounded heaps. Comparisons must rest on **request SLOs, RAM/cgroup limits, CPU quotas, and cost**, not a blanket claim that “Shenandoah is a low-pause GC so it's always best”.

When comparing logs, remember: **G1 uses Young/Mixed STW evacuation terminology**, whereas **Generational Shenandoah combines many concurrent parts**. Parsers and “GC time” formulas must respect each collector's design. **Since JDK 24, ZGC no longer has a non-generational mode** (JEP 490), so do not carry over old ZGC flags when comparing on JDK 25/27.

## 13. Operations and Upgrade Checklist

- [ ] Use a **currently updated JDK vendor/binary**, preferring JDK 25 LTS where LTS policy applies; do not keep non-LTS JDK 24 for new production.
- [ ] Remember **JEP 404 experimental in JDK 24** and **JEP 521 product from JDK 25**; omit legacy unlock flags on JDK 25–27.
- [ ] Confirm **JDK 27 defaults to `ShenandoahGCMode=satb`**; JEP 535 targets JDK 28 and is not stable JDK 27 behavior.
- [ ] Explicitly enable **`-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational`** and verify flags via `VM.flags -all`; do not infer from collector name.
- [ ] Keep `ShenandoahGCHeuristics=adaptive` in generational mode unless newer JDK docs confirm a change.
- [ ] Log with `-Xlog:gc*` including timestamp and uptime; manage rotation count, overhead, and access permissions.
- [ ] Separate `Pause` vs `Concurrent`, young/old/global, and normal vs Degenerated/Full; avoid double-counting phases/cycles.
- [ ] Separate **GC pause p99** from **HTTP p99**, and **GC CPU time** from **GC wall-clock duration**.
- [ ] Evaluate throughput by **successful completed requests/s** at comparable error rates and arrival rates.
- [ ] Track live heap, young/old occupancy, allocation/promotion, RSS/cgroup memory, and OOMs independently.
- [ ] Test allocation bursts, large live sets, heap pressure, and steady state long enough to observe old cycles.
- [ ] Run A/B **on the same JDK, workload, heap, CPU quota, and GC log/JFR settings**, repeating runs and reporting dispersion.
- [ ] When full/degenerated cycles happen, address headroom/CPU/retention shortfalls before tweaking obscure tuning flags without evidence.
- [ ] Do not assume legacy GC log parsers understand Generational Shenandoah; cross-check with JFR and raw logs.
- [ ] Canary in production, alert on p99 latency, full/degenerated rate, cgroup memory, and CPU throttling; keep a collector rollback plan.
- [ ] When later upgrading from JDK 25/27 to JDK 28, re-verify the default Shenandoah mode under JEP 535 rather than assuming the default switch already occurred in 27.

## 14. Review Questions

**1. On JDK 27, does enabling only `-XX:+UseShenandoahGC` activate generational mode?** No. The default mode remains `satb`; add `-XX:ShenandoahGCMode=generational` and verify effective flags.

**2. Should `Concurrent marking 60ms` be added to `total STW pause time`?** No. That reflects a concurrent phase. Count only completed STW `Pause` events; use JFR to verify event types.

**3. Why does a log entry `180M->200M` during a concurrent phase not prove a memory leak?** Mutators continue allocating while the collector runs. Confirming a leak requires showing live-set/retention growth across multiple completed collections over real time.

**4. If you see many young cycles yet throughput rises, request p99 improves, and full GCs drop, what should you conclude?** Many young cycles by themselves are not bad. Evaluate overall throughput, latency, memory, CPU, and cost.

**5. When are `Degenerated` or `Full GC` events most concerning?** When they repeat under steady load, degrade p99 latency, or lead to OOM; investigate headroom, CPU, old occupancy, and allocation spikes.

**6. Why can't you compute mutator utilization as `1 − total concurrent GC seconds / wall seconds`?** Because GC runs **concurrently** with the application; summing concurrent durations and subtracting from wall-clock time mismodels the execution.

**7. Should you use `ShenandoahGCHeuristics=static` when running generational mode on JDK 27?** No. The JDK 27 `java` documentation supports only **`adaptive`** for generational mode.

**8. Did JEP 535 already make generational the default in JDK 27?** No. That change is targeted for **JDK 28** and does not apply retroactively to shipped JDK 27 releases.

## 15. Still-Valid References

1. [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): design and opt-in usage in **JDK 24**.
2. [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): promotion to a **product feature in JDK 25**, targeting throughput, memory, and resilience.
3. [JEP 535 — Shenandoah GC: Generational Mode by Default](https://openjdk.org/jeps/535): **plan for JDK 28**, not to be used to assume defaults on JDK 27.
4. [Oracle — The java Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `UseShenandoahGC`, `ShenandoahGCMode=satb/generational`, `ShenandoahGCHeuristics=adaptive`, Unified Logging/rotation.
5. [Red Hat — OpenJDK 25 Release Notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html-single/release_notes_for_red_hat_build_of_openjdk_25.0.1/index): confirms generational mode as product in JDK 25 and removal of the `UnlockExperimentalVMOptions` requirement.
6. [Oracle — JDK 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/): principles for choosing collectors and evaluating throughput, pauses, and heap.
7. [Oracle — JDK 27 Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xlog:gc*`, levels, decorators, file rotation, legacy parser limitations.
8. [Oracle — Migrating from JDK 8 to Later Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): replacing `PrintGCDetails` and legacy logging flags.
9. [Oracle — JDK 27 Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): JFR, jcmd, heap diagnostics, and troubleshooting methodologies.
10. [OpenJDK JEP 271 — Unified GC Logging](https://openjdk.org/jeps/271): standard logging structure still used in current JDKs.
11. [Red Hat Developer — A Beginner's Guide to Shenandoah GC](https://developers.redhat.com/articles/2024/05/28/beginners-guide-shenandoah-garbage-collector): **conceptual reference for concurrent Shenandoah**, though that article describes the **older single-generation mode** and must not be used to deny generational mode in JDK 25–27.

> **Takeaway:** Reading Generational Shenandoah logs must start with a **confirmed JDK + GC mode**, then **separate stop-the-world pauses from concurrent phases** and evaluate **application throughput, request p99, CPU, live heap, RSS, and Degenerated/Full events** on the same workload. Starting in **JDK 25**, generational mode is a product feature yet remains **opt-in through JDK 27**; the new default under JEP 535 belongs to future JDK 28.
