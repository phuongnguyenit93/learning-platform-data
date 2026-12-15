# Measuring Startup Time and Memory Across Multiple Processes with AppCDS

> **Java 10 — AppCDS Operations.** AppCDS (Application Class-Data Sharing), introduced by **JEP 310 in Java 10**, can help Java applications start up faster and share part of class metadata across **multiple JVM processes** using a compatible archive. To evaluate effectiveness, measure **from process spawn to READY**, **when the entire process group is ready**, and the **group's actual memory footprint**, rather than inspecting a single JVM or summing RSS mechanically. This lesson covers a controlled procedure, tools active on modern JDKs, a tested computational Java example, and a Linux harness collecting real measurements. Content does not rely on options, licensing policies, or legacy behaviors specific only to old JDK 10.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **default CDS**, **AppCDS application archive**, and CDS disabled via `-Xshare:off`.
2. Explain why multiple JVMs memory-mapping an archive can save physical memory even when summed **process RSS** does not drop proportionally.
3. Define **per-process startup**, **group readiness**, and memory sampling points precisely when N JVMs launch together.
4. Read Linux `Rss`, `Pss`, `Private_Clean`, and `Private_Dirty` in `/proc/<PID>/smaps_rollup` accurately and understand each metric's limits.
5. Structure a fair baseline: **default CDS** vs. **CDS + application archive** on identical JDK, application, heap, GC, CPU quota, and JVM count.
6. Create a dynamic archive with `-XX:ArchiveClassesAtExit`, load it with `-XX:SharedArchiveFile`, and verify with `-Xlog:cds=info` on supported HotSpot.
7. Capture startup with an **external monotonic clock outside the JVM**, without confusing `main` start time with process spawn time.
8. Distinguish measuring **per-JVM** startup, **N JVMs starting concurrently**, and **N JVMs starting sequentially**.
9. Know when to use `jcmd VM.native_memory` for diagnostics, and why Native Memory Tracking (NMT) **does not replace OS PSS/RSS**.
10. Report medians, p95, variance, aggregate PSS, and file cache/cgroup/permission caveats instead of concluding from a single run.
11. Run the standalone Java lab with **22 deterministic stdout lines** and use the Linux empirical harness with machine-dependent output.
12. State **startup/footprint** gains clearly without claiming AppCDS increases steady-state throughput.

## 2. How AppCDS Shares Data Across JVMs

### 2.1. What Is Class Metadata Archiving?

**Class Data Sharing (CDS)** lets HotSpot create/use an archive holding data for Java classes. The JVM can **memory-map** eligible data regions from the archive instead of repeating all class reading and metadata processing. Read-only pages mapped from the same compatible archive can be **shared across multiple processes** via OS memory management.

**AppCDS** expands scope to archived application classes. Key motivations in **JEP 310**:
- reduce part of class loading/processing work at startup;
- lower memory footprint when multiple JVMs run the same class set;
- especially effective when processes share the archive and classes genuinely load from it.

**This is not:** a heap snapshot, a database backup, native compilation of the whole app, automatic sharing of heap objects across JVMs, or a guarantee of instant readiness.

### 2.2. One Shared Archive Does Not Turn Multiple JVMs into One JVM

```text
                        app.jsa (compatible archive)
                                 |
             +-------------------+-------------------+
             |                   |                   |
          JVM A                JVM B                JVM C
       class maps          class maps          class maps
       private heap        private heap        private heap
       threads/stack       threads/stack       threads/stack
       code cache          code cache          code cache
       app objects         app objects         app objects

           Eligible metadata pages can be shared
           Heap, thread stacks, connections, and most runtime
           state remain isolated per process.
```

If four JVMs each use a 500 MiB heap, AppCDS does not collapse those four heaps into one 500 MiB heap. Memory savings come mainly from eligible class metadata/shared mappings, while private regions remain required per process.

### 2.3. Default CDS Is Already Enabled in Many Modern JDKs

Per **Oracle JDK 25** docs, Oracle JDK distributions since JDK 12 bundle a **default CDS archive**; the JVM can use the default archive when compatible, and `-Xshare:off` disables CDS.

To measure the **incremental benefit of AppCDS**, compare:

| Group | How to Run | Meaning |
| --- | --- | --- |
| **A — Baseline** | Run application normally with default CDS | Current production state |
| **B — Candidate** | Same JDK, application, and flags, adding application archive | Difference attributable to AppCDS when noise is controlled |
| **C — Diagnostic** | `-Xshare:off` | Disables **all CDS** to inspect total class-sharing impact; **not equivalent to baseline A** |

Do not compare **C against B** and claim the entire gap as the standalone benefit of the application archive. Configuration B also benefits from CDS for platform classes, already present in baseline A.

## 3. Defining "Faster Startup" Precisely

### 3.1. Three Distinct Timestamps

A sound measurement defines:

- **`t_launch`:** when the harness instructs the OS to spawn the Java process, recorded via an **external monotonic clock outside the JVM**.
- **`t_ready_i`:** when the i-th JVM is confirmed ready to serve via a readiness marker/probe.
- **`t_all_ready`:** when the **last JVM** in the group is confirmed READY.

Let:

\[
T_i = t_{\mathrm{ready},i}-t_{\mathrm{launch},i}
\]

\[
T_{\mathrm{group}} =
\max_i(t_{\mathrm{ready},i})-\min_i(t_{\mathrm{launch},i})
\]

`T_i` is **startup time of process i**. `T_group` is **time from first spawn until the whole group is ready**, useful when scaling from 0 to N replicas.

**Do not conflate these two metrics:** a group of four JVMs can have a fast median startup while one slow JVM keeps `T_group` high. Conversely, if spawned sequentially, `T_group` includes the harness's own inter-process spawn intervals.

### 3.2. READY Must Reflect the Application Contract

For an HTTP microservice, READY may mean:
- socket listening;
- health/readiness endpoint succeeding;
- essential dependencies like database/cache initialized;
- one minimal business request served cleanly.

For CLI/batch jobs, READY may mean "first task begins processing" or "entire batch completed." **Pick one milestone matching your measurement goal upfront.**

`System.nanoTime()` at the start of `main` **does not** measure full process launch → ready because JVM bootstrap before `main` already elapsed. Pre-`main` work is precisely where CDS/AppCDS acts, making external timers essential.

### 3.3. Monotonic Clocks and Resolution

In Python, `time.perf_counter_ns()` or `time.monotonic_ns()` provides a monotonic clock suitable for intervals. In Java, `System.nanoTime()` measures elapsed time **within the same process**; it cannot observe the instant before the JVM starts.

A harness polling READY over HTTP every 500 ms introduces huge error when expected gains are 20–50 ms. Use tight polling or synchronous pipe markers if the test application supports them, and record timer resolution.

**Note:** if a process prints `READY` and the harness reads that line via a pipe, `t_ready` reflects when **the harness receives the message**, not the exact nanosecond the print executed. Scheduling/pipe latency is part of measurement error and must stay consistent between A and B.

### 3.4. Concurrent Startup vs. Sequential Startup

With N=4, two scenarios are informative:

**Concurrent scale-out:** spawn four JVMs in rapid succession so each starts while others are also starting. Measure:
- median/max `T_i`;
- `T_group`;
- CPU quota/throttling across the burst;
- disk/page-cache bandwidth and contention reading the archive;
- failure or timeout rate.

**Sequential startup:** wait for JVM i to reach READY before spawning JVM i+1. This reduces CPU/IO contention while accumulating total group READY time, so it cannot be compared directly with concurrent scale-out.

Clarify the operational question: **rolling one pod at a time, autoscaling multiple pods simultaneously, or launching bursts of short-lived workers?** Different scenarios yield different AppCDS benefits.

## 4. Multi-JVM Memory Measurement: RSS, PSS, and Private Memory

### 4.1. Why Does Summing RSS Double-Count?

**RSS (Resident Set Size)** of a process covers resident memory pages currently mapped by that process, including both private and shared pages. If four JVMs map one page from `app.jsa`, that page can appear in the RSS of **all four**.

Therefore:

\[
\sum_i RSS_i
\]

can **count shared physical pages multiple times**, rather than reporting unique RAM used by the JVM group.

**PSS (Proportional Set Size)** splits each resident page's cost across all processes sharing it. If a page is shared equally by four processes, each records **1/4 of that page in its PSS**. Aggregate group PSS is a more realistic metric for comparing multi-JVM footprints **under controlled conditions**.

Note: if pages are also shared with **processes outside the group**, group aggregate PSS captures only the **group's proportional share**; it is not a counter of all physical RAM allocated on the node. State measurement boundaries clearly.

### 4.2. Example Sharing 80 MiB Across Four JVMs

Assume:
- 4 JVM processes.
- Each JVM has **100 MiB private resident**.
- **80 MiB of shared resident pages** are shared strictly among these 4 JVMs.
- Ignore all other regions for illustration.

Per JVM:

\[
RSS_{\mathrm{per\ JVM}}=100+80=180\ \mathrm{MiB}
\]

\[
PSS_{\mathrm{per\ JVM}}=100+\frac{80}{4}=120\ \mathrm{MiB}
\]

Group totals:

| Metric | Value |
| --- | ---: |
| Total private resident | 4 × 100 = **400 MiB** |
| Actual shared resident | **80 MiB** |
| Aggregate RSS across 4 JVMs | 4 × 180 = **720 MiB** |
| Aggregate PSS across 4 JVMs | 4 × 120 = **480 MiB** |
| Shared MiB double-counted in aggregate RSS | **240 MiB** |

This example assumes **no external processes share those pages**. It illustrates how RSS/PSS accounts for shared pages, **not an actual JDK measurement**.

### 4.3. USS and Private Regions

**USS (Unique Set Size)** generally refers to a process's private resident pages. On Linux, it can be approximated by `Private_Clean + Private_Dirty` in `smaps`/`smaps_rollup` at read time; watch swap fields and kernel/tool version differences.

- `Private_Clean`: unmodified private pages.
- `Private_Dirty`: modified private pages.
- `Shared_Clean`, `Shared_Dirty`: shared pages categorized by the kernel at sampling time.

**Do not treat USS as total JVM memory cost.** It excludes shared portions the process actively uses and does not measure heap capacity. For multi-JVM groups, report at least **RSS, PSS, private resident**, and **aggregate group PSS**.

### 4.4. `/proc/<PID>/smaps_rollup` on Linux

The Linux kernel exposes:

```text
/proc/<PID>/smaps
/proc/<PID>/smaps_rollup
```

`smaps` breaks down per memory mapping; `smaps_rollup` sums metrics across **all mappings of the process**, usually faster and ideal for multi-JVM checks.

Common fields:

```text
Rss:           <number> kB
Pss:           <number> kB
Private_Clean: <number> kB
Private_Dirty: <number> kB
```

Here `kB` is the label the kernel prints for memory metrics, measured in 1024-byte units. In reports, stay consistent with **MiB = KiB / 1024**, never mixing decimal `MB` labels with numbers divided by 1024.

On Linux, inspect with:

```bash
cat /proc/12345/smaps_rollup
grep -E '^(Rss|Pss|Private_Clean|Private_Dirty):' /proc/12345/smaps_rollup
```

**Replace `12345` with the real PID** of a live JVM. Reading these fields requires appropriate permissions; containers or security policies may restrict access. If unreadable, report missing permissions/data rather than substituting 0.

### 4.5. Snapshots vs. Peaks

`smaps_rollup` captures state **at one instant**. It does not directly provide:
- peak RSS since process creation;
- cumulative memory allocations over the process lifetime;
- disk space of a JSA file;
- transient memory used between startup and sample time.

To measure **memory at READY**, sample right when the group reaches READY; for **warm-state memory**, wait per policy before sampling; for peak, poll periodically or use cgroup peak counters. **Never mix warm-state snapshots with startup peaks** as if they were the same metric.

## 5. Does Native Memory Tracking (NMT) Help Evaluate AppCDS?

Yes, **but only as a supporting diagnostic tool**.

HotSpot supports NMT, enabled via:

```text
-XX:NativeMemoryTracking=summary
```

Then inspect a running JVM:

```bash
jcmd 12345 VM.native_memory summary
jcmd 12345 VM.native_memory baseline
jcmd 12345 VM.native_memory summary.diff
```

Per Oracle Java SE 25 docs:
- NMT is **disabled by default**; must be enabled at startup.
- NMT tracks parts of HotSpot internal memory structures, **not all third-party native libraries**.
- **NMT does not provide a complete picture of CDS archives**, so never substitute `VM.native_memory summary` for aggregate PSS.
- Enabling NMT incurs performance overhead—Oracle docs note roughly **5–10%** in some cases; control for this in benchmarks.
- `reserved` differs from `committed`, and neither **equals resident physical memory**.

Practical rules:
- If the main KPI is **startup**, measure with **NMT off in both A and B** to avoid noise, running NMT in a separate diagnostic pass if needed.
- If comparing NMT in A/B, **enable identical NMT levels in both groups** and document the overhead.
- When the KPI is **multi-JVM memory footprint**, prioritize OS-level PSS/private/cgroup metrics and use NMT to explain internal VM deltas.

Never enable NMT on the candidate while leaving it off on the baseline and attribute the difference to AppCDS.

## 6. Designing Comparable A/B Experiments

### 6.1. Keep All Conditions Uniform

| Condition Group | Keep Consistent |
| --- | --- |
| JVM | JDK distribution, version/build, CPU architecture, non-CDS JDK flags |
| Application | Identical bytecode/JARs, libraries, classpath/module path, config |
| Runtime memory | `-Xms`, `-Xmx`, metaspace/GC flags if set |
| Resources | CPU quota, real cores, RAM, cgroup limits, swap policy |
| Multi-process | Same N, same spawn schedule, same shared archive, same isolation |
| Readiness | Identical marker/probe and timeout, identical dependencies |
| Workload | Same startup path, class loading path, dataset, and traffic |
| Cache | Record OS page cache/JIT warmup state; repeat and interleave order |
| Instrumentation | Same timers, poll intervals, snapshot tools, and permissions |
| Errors | Report startup failures, timeouts, archive rejections; never silently drop from distributions |

If baseline runs on JDK 21 and candidate runs on JDK 25, you altered multiple variables (JIT, GC, archive/AOT mechanics) and cannot attribute the delta solely to Java 10 AppCDS.

### 6.2. Measure Two Separate Workloads

**Experiment A — Startup/restart:**
1. Spawn N JVMs from a known state.
2. Measure launch → READY per JVM.
3. Measure time until all are READY.
4. Repeat many trials across both baseline and candidate, interleaving or randomizing order.
5. Compute median, p95, or distribution metrics, plus fail/timeout counts.

**Experiment B — Memory at stable state:**
1. Spawn N JVMs and wait for **all to reach READY**.
2. Run identical workloads long enough to reach the target state.
3. Capture RSS/PSS/private for all N PIDs **within a tight, consistent window**.
4. Aggregate and record JVM count, process age, and cgroup/host data where available.
5. Repeat across multiple trials to gauge variance, cache, and GC effects.

Measuring **one JVM** misses sharing benefits across four, eight, or dozens of JVMs. Conversely, measuring **total node memory** while unrelated workloads run on the node introduces heavy noise.

### 6.3. Do Not Compare Snapshots Taken in Different States

If the candidate reaches READY sooner than baseline, sampling both "at 1 second after launch" may catch:
- candidate already executing app logic and filling caches;
- baseline still loading classes.

Those are not equivalent business states. Specify whether snapshots are **at READY**, **N seconds after READY**, or **after steady warmup**, applying the exact same rule to both groups. Typically **multiple snapshots** give a clearer profile than one isolated sample.

### 6.4. Statistics to Avoid Concluding from Noise

For each trial, record:
- Requested N JVMs, count READY, and count failed.
- `median(T_i)` and `max(T_i)` of the N processes.
- `T_group`, time from first launch to last READY.
- Aggregate RSS, PSS, private resident (MiB), and PSS per replica.
- CPU/time, error messages, page faults, and archive coverage if measured.
- Trial ID, JDK version, flags, A/B order, and resource limits.

With N=4, **median startup within a single trial** reflects only those four processes in that run; it is not a reliable distribution for p95 startup across deployments. Run many trials and compute p95 over the full sample set, reporting exact sample counts.

## 7. AppCDS Workflow on Modern HotSpot

The examples below target **HotSpot** using options documented in Oracle JDK 25, not a contract across all JVM providers.

### 7.1. Prepare a Small Example Application

Create **`CdsWorker.java`**:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.HashMap;
import java.util.Map;

public final class CdsWorker {
    private static void loadRepresentativeClasses() {
        String formatted = LocalDate.of(2030, 1, 2)
                .format(DateTimeFormatter.ISO_LOCAL_DATE);

        Map<String, Integer> data = new HashMap<>();
        data.put(formatted, 1);
        if (data.get(formatted) != 1) {
            throw new IllegalStateException("wrong data");
        }
    }

    public static void main(String[] args) throws Exception {
        loadRepresentativeClasses();

        // Training must exit normally so the JVM writes the archive.
        if (args.length > 0 && "--train".equals(args[0])) {
            return;
        }

        System.out.println("READY");
        System.out.flush();

        // Keep JVM alive so the harness can take a memory snapshot.
        Thread.sleep(60_000L);
    }
}
```

Compile on the exact JDK used for the experiment:

```bash
javac CdsWorker.java
```

`CdsWorker` is intentionally simple so learners can see the workflow clearly. **A tiny app's archive may offer little or no measurable gain**, since most used classes already live in default CDS; the goal here is practicing measurement, not promising dramatic gains on 4 toy JVMs.

### 7.2. Create the Dynamic Application Archive

In the directory containing `CdsWorker.class`:

```bash
java -XX:ArchiveClassesAtExit=app.jsa -cp . CdsWorker --train
```

The training run exercises the sample code path and exits normally so HotSpot can write `app.jsa`. Do not count this **training/dump** duration as part of every production startup **when** the archive is pre-built in a build pipeline.

Verify archive usage with a diagnostic run:

```bash
java -Xlog:cds=info -XX:SharedArchiveFile=app.jsa -cp . CdsWorker --train
```

Inspect logs to confirm the archive was mapped/accepted; if rejected due to JDK, classpath, app contents, options, or platform mismatch, the candidate experiment is invalid. Use class-load tags in diagnostics to check which classes loaded from the archive; never rely on `app.jsa` existing on disk to claim it was used.

**Do not enable verbose logging in only one branch of the main benchmark:** logging adds I/O and overhead. Keep it in a separate diagnostic pass or match logging levels across A and B.

### 7.3. Baseline and Candidate Commands

```bash
# Baseline: standard JVM with default CDS.
java -Xms64m -Xmx256m -cp . CdsWorker

# Candidate: identical JVM/heap/app, adding the application archive.
java -Xms64m -Xmx256m \
  -XX:SharedArchiveFile=app.jsa \
  -cp . CdsWorker
```

Trailing `\` line continuations follow **POSIX shell** syntax. In PowerShell, put the entire command on one line or use PowerShell's line continuation.

**Do not use `-Xshare:off` as the baseline for incremental AppCDS measurement.** Depending on the JDK distribution, dynamic archives rely on compatibility with the static default archive; follow the `java` launcher docs for your active version.

### 7.4. Archive Compatibility and Security

CDS archives are tightly bound to the JDK and application:
- Do not change JDK major/minor/update, classpath, or class binaries assuming old archives remain valid.
- Build archives using the exact runtime and class-loading paths representative of the real app.
- Store archives with provenance/checksums and block untrusted users from modifying archive contents.
- Re-verify archive usage on every JDK/JAR update.
- Have fallback/rollback procedures ready if an archive is incompatible or fails to load.
- If relying on JDK 24/25 **AOT Cache** features, state the exact mechanism and flags rather than calling everything Java 10 AppCDS.

**`-Xshare:on` is primarily for testing**; Oracle warns it can cause the JVM to exit if the archive is unusable, so avoid broad production usage.

## 8. Linux Harness Measuring N Real JVMs with Standard Python 3

This section is **Linux-only**, as it reads `/proc/PID/smaps_rollup`. It is a runnable operational example when the host has Java, Python 3, `/proc` read access, and the `CdsWorker.class`/`app.jsa` files prepared above. **Output depends entirely on the machine and run**; there is no fixed "exact" stdout for live measurements.

### 8.1. Design

- Launch **N** child JVMs nearly concurrently from a Python parent.
- Parent captures `perf_counter_ns()` **right before** spawning each JVM.
- Each child prints a single `READY` line and stays alive.
- Parent uses `selectors` to collect READY from every child, avoiding ordered waits that skew later children's READY timestamps.
- Once all are READY, wait a fixed delay before taking snapshots.
- Read `smaps_rollup` per PID for RSS/PSS/private (KiB), sum across the group, and display MiB.
- Clean up all JVMs in `finally`, even on timeout or error.
- Keep NMT and verbose CDS logging disabled during measurement.

### 8.2. Code `bench_multi.py`

```python
#!/usr/bin/env python3
"""Linux-only demonstration: startup and /proc memory for N JVMs."""
import pathlib
import selectors
import statistics
import subprocess
import sys
import time

TIMEOUT_SECONDS = 30.0
MEMORY_SAMPLE_DELAY_SECONDS = 1.0


def read_memory_kib(pid):
    """Return RSS, PSS and private resident KiB from Linux smaps_rollup."""
    path = pathlib.Path(f"/proc/{pid}/smaps_rollup")
    required = {"Rss", "Pss", "Private_Clean", "Private_Dirty"}
    found = {}

    for line in path.read_text(encoding="ascii").splitlines():
        key, colon, tail = line.partition(":")
        if colon and key in required:
            found[key] = int(tail.strip().split()[0])

    missing = required.difference(found)
    if missing:
        raise RuntimeError(
            f"missing /proc fields for PID {pid}: {sorted(missing)}"
        )

    found["Private"] = (
        found["Private_Clean"] + found["Private_Dirty"]
    )
    return found


def run(mode, replicas):
    if mode not in ("baseline", "archive"):
        raise ValueError("mode must be baseline or archive")
    if replicas < 1:
        raise ValueError("replicas must be >= 1")
    if mode == "archive" and not pathlib.Path("app.jsa").is_file():
        raise RuntimeError("app.jsa is missing; run the training step")

    vm_flags = ["-Xms64m", "-Xmx256m"]
    if mode == "archive":
        vm_flags.append("-XX:SharedArchiveFile=app.jsa")

    children = []
    launched_ns = {}
    ready_ns = {}
    selector = selectors.DefaultSelector()

    try:
        for _ in range(replicas):
            command = [
                "java", *vm_flags, "-cp", ".", "CdsWorker"
            ]
            started = time.perf_counter_ns()
            child = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0,
            )
            children.append(child)
            launched_ns[child.pid] = started
            selector.register(
                child.stdout, selectors.EVENT_READ, child
            )

        deadline = time.perf_counter() + TIMEOUT_SECONDS
        while len(ready_ns) < replicas:
            remaining = deadline - time.perf_counter()
            if remaining <= 0:
                raise TimeoutError("not all JVMs became READY")

            events = selector.select(remaining)
            for key, _ in events:
                child = key.data
                line = key.fileobj.readline()
                received = time.perf_counter_ns()

                if line != b"READY\n":
                    detail = line[:200].decode(
                        "utf-8", errors="replace"
                    )
                    raise RuntimeError(
                        f"PID {child.pid} did not say READY: {detail!r}"
                    )

                ready_ns[child.pid] = received
                selector.unregister(key.fileobj)

        # Snapshot at a specified offset after last READY, not at peak.
        time.sleep(MEMORY_SAMPLE_DELAY_SECONDS)
        memory = [read_memory_kib(p.pid) for p in children]

        startup_ms = [
            (ready_ns[p.pid] - launched_ns[p.pid]) / 1e6
            for p in children
        ]
        group_ms = (
            max(ready_ns.values()) - min(launched_ns.values())
        ) / 1e6

        total_rss_kib = sum(m["Rss"] for m in memory)
        total_pss_kib = sum(m["Pss"] for m in memory)
        total_private_kib = sum(m["Private"] for m in memory)

        print(f"mode: {mode}, replicas: {replicas}")
        print(
            f"per-JVM startup median ms: "
            f"{statistics.median(startup_ms):.2f}"
        )
        print(f"per-JVM startup max ms: {max(startup_ms):.2f}")
        print(f"group all-ready ms: {group_ms:.2f}")
        print(f"aggregate RSS MiB: {total_rss_kib / 1024:.2f}")
        print(f"aggregate PSS MiB: {total_pss_kib / 1024:.2f}")
        print(
            f"aggregate private resident MiB: "
            f"{total_private_kib / 1024:.2f}"
        )

    finally:
        selector.close()
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
            if child.stdout:
                child.stdout.close()
            if child.stderr:
                child.stderr.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python3 bench_multi.py baseline|archive N")
    run(sys.argv[1], int(sys.argv[2]))
```

### 8.3. Running the Experiment

With Linux and Python 3:

```bash
# Preparation:
javac CdsWorker.java
java -XX:ArchiveClassesAtExit=app.jsa -cp . CdsWorker --train

# Control A:
python3 bench_multi.py baseline 4

# Candidate B:
python3 bench_multi.py archive 4
```

Example output format—**numbers after the colons are ILLUSTRATIVE ONLY**:

```text
mode: baseline, replicas: 4
per-JVM startup median ms: 245.70
per-JVM startup max ms: 272.13
group all-ready ms: 290.82
aggregate RSS MiB: 284.90
aggregate PSS MiB: 214.32
aggregate private resident MiB: 183.21
```

In the archive group, the format matches while numbers may be higher, lower, or close to baseline. The figures above are **not an actual executed measurement** and must never be presented as real AppCDS results.

### 8.4. Limitations of the Harness

1. Parent reads `READY` over a pipe; scheduling/pipe latency adds noise and does not match HTTP readiness of a real service.
2. The harness spawns JVMs in a tight loop, **not at the exact same nanosecond**. `T_group` includes sequential process spawn overhead.
3. Each child only runs `loadRepresentativeClasses` and sleeps; there is no real request traffic or JIT warmup.
4. Memory is captured **1 second after the last READY**; this is a static snapshot, not startup peak.
5. Runs only on Linux with `smaps_rollup` and read permissions; if unreadable, **raise an error** rather than faking 0.
6. The 4 children may share pages with other JVMs on the host; group PSS is affected by processes outside the experiment.
7. The Python parent also consumes memory/CPU not included in JVM totals; when measuring **whole-system** cost, measure the node/container/pod per contract.
8. Kernel page cache, NUMA, CPU throttling, AV/scanning, background load, and JDK flags can vary across trials.
9. `stderr` is piped to avoid cluttering stdout, though the demo does not dump full logs on child failure; in production tooling, write per-trial stderr to bounded files.
10. One baseline run and one candidate run are insufficient. Run **many trials and interleave order** to evaluate variance.
11. If a JVM finishes `Thread.sleep(60_000L)` before sampling, reading `/proc` fails; experiments must keep processes alive through sampling.
12. Never run demo benchmarks on a production host handling live traffic; use isolated test environments and dedicated resource limits.

If `smaps_rollup` access is unavailable, you can still measure startup and use another OS memory tool, yet **never label RSS as PSS**. On Windows/macOS, use native tools and interpret units per OS docs; `/proc/PID/smaps_rollup` is not portable.

### 8.5. Upgrades for a Serious Benchmark

A production-grade harness should:
- Repeat 20–50 trials (or enough per variance/statistics), alternating A/B.
- Persist raw per-trial measurements: each PID, launch/ready timestamps, RSS/PSS, exit status.
- Enforce a shared deadline, catch errors, and **never silently drop failed trials from distributions**.
- Warm up with realistic workloads, not just a 1-second sleep.
- Sample memory as a time series to capture both peak and steady states.
- Collect cgroup memory (inside containers), CPU throttling, page faults, and NUMA stats when needed.
- Publish JDK version, artifact/archive SHA, all JVM flags, and hardware configuration.

This exercise clarifies measurement methodology; do not treat a demo harness as an official benchmark tool without accounting for noise and failure modes.

## 9. Standalone Java Lab: Multi-JVM Analysis Using Synthetic Data

Before running live measurements, understand how metrics should be calculated and reported. This program uses a **synthetic dataset** to produce deterministic stdout on any JDK 17+; it **does not load or benchmark AppCDS**.

### 9.1. Java Source Code

Save as **`MultiJvmAppCdsMetricsLab.java`**:

```java
import java.util.Arrays;
import java.util.Locale;

public class MultiJvmAppCdsMetricsLab {
    record Observations(
            long[] readyMs,
            long rssMiBEach,
            long pssMiBEach) {
    }

    static double median(long[] values) {
        if (values.length == 0) {
            throw new IllegalArgumentException("empty samples");
        }
        long[] sorted = values.clone();
        Arrays.sort(sorted);
        int middle = sorted.length / 2;

        return sorted.length % 2 == 1
                ? sorted[middle]
                : sorted[middle - 1] / 2.0
                        + sorted[middle] / 2.0;
    }

    static double decrease(long before, long after) {
        if (before <= 0 || after < 0) {
            throw new IllegalArgumentException("invalid inputs");
        }
        return (before - after) * 100.0 / before;
    }

    public static void main(String[] args) {
        Observations baseline = new Observations(
                new long[]{1230, 1170, 1290, 1250},
                186,
                150);

        Observations appcds = new Observations(
                new long[]{910, 870, 960, 900},
                183,
                136);

        long replicas = baseline.readyMs().length;

        long baseRss =
                Math.multiplyExact(baseline.rssMiBEach(), replicas);
        long cdsRss =
                Math.multiplyExact(appcds.rssMiBEach(), replicas);
        long basePss =
                Math.multiplyExact(baseline.pssMiBEach(), replicas);
        long cdsPss =
                Math.multiplyExact(appcds.pssMiBEach(), replicas);

        System.out.println("workers: " + replicas);
        System.out.printf(Locale.ROOT,
                "baseline median startup ms: %.1f%n",
                median(baseline.readyMs()));
        System.out.printf(Locale.ROOT,
                "appcds median startup ms: %.1f%n",
                median(appcds.readyMs()));
        System.out.printf(Locale.ROOT,
                "median startup saved ms: %.1f%n",
                median(baseline.readyMs())
                        - median(appcds.readyMs()));
        System.out.printf(Locale.ROOT,
                "median startup reduction percent: %.1f%n",
                (median(baseline.readyMs())
                        - median(appcds.readyMs()))
                        * 100.0 / median(baseline.readyMs()));

        System.out.println("baseline aggregate RSS MiB: " + baseRss);
        System.out.println("appcds aggregate RSS MiB: " + cdsRss);
        System.out.println("baseline aggregate PSS MiB: " + basePss);
        System.out.println("appcds aggregate PSS MiB: " + cdsPss);
        System.out.println("aggregate PSS saved MiB: "
                + (basePss - cdsPss));
        System.out.printf(Locale.ROOT,
                "aggregate PSS reduction percent: %.1f%n",
                decrease(basePss, cdsPss));

        long privateMiB = 100;
        long sharedMiB = 80;
        long perProcessRss = privateMiB + sharedMiB;
        long perProcessPss = privateMiB + sharedMiB / replicas;

        System.out.println(
                "illustrative private per-process MiB: " + privateMiB);
        System.out.println(
                "illustrative shared physical MiB: " + sharedMiB);
        System.out.println(
                "illustrative per-process RSS MiB: " + perProcessRss);
        System.out.println(
                "illustrative per-process PSS MiB: " + perProcessPss);
        System.out.println(
                "illustrative aggregate RSS MiB: "
                        + perProcessRss * replicas);
        System.out.println(
                "illustrative aggregate PSS MiB: "
                        + perProcessPss * replicas);
        System.out.println(
                "RSS shared double-count MiB: "
                        + (perProcessRss - perProcessPss) * replicas);
        System.out.println(
                "closed-group shared counted once: "
                        + (perProcessPss * replicas
                            == privateMiB * replicas + sharedMiB));

        System.out.println(
                "steady throughput proven higher: false");
        try {
            median(new long[0]);
        } catch (IllegalArgumentException ex) {
            System.out.println("empty sample rejected: true");
        }
        System.out.println(
                "synthetic data, not measured AppCDS: true");
    }
}
```

### 9.2. Compile and Run

```bash
javac MultiJvmAppCdsMetricsLab.java
java MultiJvmAppCdsMetricsLab
```

### 9.3. Deterministic Stdout (22 Lines)

```text
workers: 4
baseline median startup ms: 1240.0
appcds median startup ms: 905.0
median startup saved ms: 335.0
median startup reduction percent: 27.0
baseline aggregate RSS MiB: 744
appcds aggregate RSS MiB: 732
baseline aggregate PSS MiB: 600
appcds aggregate PSS MiB: 544
aggregate PSS saved MiB: 56
aggregate PSS reduction percent: 9.3
illustrative private per-process MiB: 100
illustrative shared physical MiB: 80
illustrative per-process RSS MiB: 180
illustrative per-process PSS MiB: 120
illustrative aggregate RSS MiB: 720
illustrative aggregate PSS MiB: 480
RSS shared double-count MiB: 240
closed-group shared counted once: true
steady throughput proven higher: false
empty sample rejected: true
synthetic data, not measured AppCDS: true
```

The **100/80/120/180 MiB** sharing figures are a separate example from the **600/544 MiB aggregate PSS** dataset above. Both are **synthetic**, and must not be cross-combined as measurements from the same JVM group.

### 9.4. Interpreting the Results Accurately

**Startup:** baseline median 1,240 ms, candidate 905 ms—a **335 ms** or ~**27.0%** reduction in this synthetic dataset. This measures **median process READY time**, not whole-group READY time; computing `T_group` requires individual launch and ready timestamps for every process.

**RSS:** baseline sum 744 MiB, candidate 732 MiB. That is **aggregate RSS**, which can double-count shared pages; never equate the 12 MiB gap with total physical memory saved.

**PSS:** baseline sum 600 MiB, candidate 544 MiB; saved **56 MiB**, or **9.3%**. Only under controlled JVMs/OS/windows does this serve as footprint evidence. Never extrapolate that percentage to other JDKs.

**Shared-page model:** four JVMs sharing 80 MiB shared resident with 100 MiB private each yield aggregate RSS = 720 MiB and aggregate PSS = 480 MiB. The 240 MiB difference is the portion double-counted when summing RSS.

**Throughput:** none of these calculations involve real requests, so `steady throughput proven higher: false` reminds us that startup/PSS gains do not prove higher requests/second.

## 10. Reading Measurements and Making Decisions

### 10.1. Reports Must Separate Quantities

An experimental table should resemble:

| Metric | Baseline (Default CDS) | Candidate (AppCDS) | Notes |
| --- | --- | --- | --- |
| Replica count N | N | N | Same spawn timing/method |
| Median per-JVM startup | ms | ms | Launch → readiness |
| P95 per-JVM startup | ms | ms | Multiple trials, sample count stated |
| Group all-ready | ms | ms | First launch to last READY |
| Startup failures/timeouts | count | count | Never omit failures |
| Aggregate RSS | MiB | MiB | May double-count shared pages |
| Aggregate PSS | MiB | MiB | More realistic for JVM groups |
| Aggregate private resident | MiB | MiB | `Private_Clean+Private_Dirty` on Linux |
| Host/container memory | MiB | MiB | May include page cache/sidecars |
| Steady RPS/P99 (if measured) | separate metric | separate metric | Not inferred from startup/PSS |
| Archive verified | default | yes/no | Independent diagnostic logs |

Sample **qualified conclusion**:

> "Across N=4 JVMs with identical JDK/configuration, the application archive reduced median startup by X ms (Y%) and post-READY aggregate PSS by Z MiB compared to default CDS. Aggregate RSS differed by W MiB, though it may double-count shared pages. No claim is made about steady-state throughput because no sustained load test was run."

Never fill in X/Y/Z/W without measuring; never cite numbers from the **synthetic Java lab** as product benchmarks.

### 10.2. When Is AppCDS Genuinely Useful?

Value depends on the system:
- **CLIs and short jobs:** saving hundreds of milliseconds at startup can dominate end-to-end runtime.
- **Serverless/scale-to-zero:** lower cold starts reduce first-request latency and scale-out cost.
- **High-replica microservices:** memory sharing can lower node footprint and boost packing density.
- **Long-lived services (days):** startup amortizes away, though multi-JVM footprint may still justify it.
- **CPU-bound batch jobs:** if post-warmup processing dominates total runtime, startup savings barely register.

**Never promise higher peak requests/second** from CDS alone. Proving throughput/latency requires a dedicated load test with identical dataset, concurrency, GC, and CPU quota.

### 10.3. Archive Operational Costs Count Too

Applications may incur:
- running training to build the archive;
- storing `.jsa` or AOT cache files;
- rebuilding when JDK, classpath, or app version changes;
- ensuring trusted archive provenance;
- verifying archive loading on every deployment;
- handling rollback/fallback if an archive mismatches.

Especially for **very small applications**, archive maintenance effort may outweigh measured startup/memory savings. Base decisions on data and SLOs, not mere feature availability.

## 11. JDK 24/25 and AOT Cache: Credit the Right Technology Measured

JDK 24/25 added **Ahead-of-Time (AOT) cache** improvements alongside CDS/AppCDS:
- **JDK 24 / JEP 483:** Ahead-of-Time Class Loading & Linking.
- **JDK 25 / JEP 514:** simplified AOT cache creation commands.
- **JDK 25 / JEP 515:** Ahead-of-Time Method Profiling.

Modern AOT mechanisms can save **more pre-startup work** than traditional class-data archives and improve warmup. You cannot switch from JDK 21 default CDS → JDK 25 AOT cache and attribute the entire gain to **Java 10 AppCDS**.

If isolating AppCDS alone:
1. Keep the **same JDK**.
2. Change **only** whether the application archive is used.
3. Verify archive acceptance.
4. Measure group JVM startup and PSS under identical conditions.

If optimizing with CDS/AOT on JDK 25:
- Explicitly state the AOT cache and flags per JDK docs;
- report separate trials for startup and warmup improvements;
- do not credit all gains solely to JEP 310.

## 12. Common Operational Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Measuring one JVM and extrapolating RAM savings for 10 JVMs | Sharing scales with process count and class set | Test with exact replica count |
| Summing RSS and calling it total physical memory | Shared pages get counted multiple times | Use PSS, private, and host/cgroup metrics |
| Reading `/proc/PID/status` and calling `VmRSS` PSS | `VmRSS` is resident, not proportional share | Use `smaps_rollup` when permitted |
| Treating reserved heap as resident RAM | Reserved, committed, and resident differ | Pick the right metric |
| Reading NMT alone for total CDS memory | NMT is incomplete for CDS archives | Use OS-level PSS and verify maps/archive |
| Enabling NMT in B but not in A | Introduces asymmetric overhead | Match NMT state or diagnose separately |
| Omitting default CDS from baseline | Overstates incremental AppCDS benefit | Compare default CDS vs. custom archive |
| Comparing a warmed app against a freshly started app | States are non-equivalent | Synchronize snapshots at READY/warm state |
| Measuring from start of `main` | Misses JVM bootstrap time | Use an external process timer |
| Starting N JVMs sequentially but reporting all-ready as concurrent | Group time reflects different scheduling | Document spawn strategy |
| Dropping failed/timed-out JVMs | Biases results toward successful samples | Report all trials |
| Failing to verify the archive loaded | Candidate may actually fall back | Diagnose with `-Xlog:cds=info` |
| Training loads too few classes | Archive misses real app classes | Run representative startup and load paths |
| Running only one benchmark pass | OS cache/CPU noise dominates | Repeat, interleave A/B, report distributions |
| Changing JDK/GC/heap/CPU quota simultaneously | Fails to isolate cause | Vary one experimental variable at a time |
| Inferring higher steady throughput from faster startup | Different metrics | Benchmark steady throughput separately |
| Treating `smaps` MiB values as decimal MB | Unit mismatch (1000 vs 1024) | Report KiB/MiB accurately |
| Assuming every OS has `smaps_rollup` | Linux-specific and permission-gated | Use native OS tools and state scope |
| Assuming group PSS covers whole node RAM | External processes/cgroup/page cache exist | State measurement boundaries and extra metrics |
| Skipping archive rebuild after JDK update | Archive may reject or mismatch | Regenerate and re-verify |
| Seeing `app.jsa` and assuming it was used | File existence does not prove JVM loaded it | Inspect CDS and class-loading logs |

## 13. Exercises with Answers

### Exercise 1 — Meaning of AppCDS

**Question:** Does Java 10 AppCDS primarily reduce startup/memory or increase steady-state throughput?

**Answer:** Primarily reduces part of class loading/startup cost and metadata footprint when multiple JVMs share an archive. It does not automatically increase steady-state throughput; proving higher RPS requires a dedicated benchmark.

### Exercise 2 — Total RSS of Four JVMs

Four JVMs each have 100 MiB private resident and share 80 MiB resident. What are group aggregate RSS and aggregate PSS?

**Answer:** Each RSS = 180 MiB, aggregate RSS = 720 MiB. Each PSS = 100 + 80/4 = 120 MiB, aggregate PSS = 480 MiB (assuming shared pages belong exclusively to these four JVMs).

### Exercise 3 — Group Readiness

Three JVMs have `t_launch` of 0, 20, 40 ms and `t_ready` of 700, 650, 900 ms. What is `T_group`?

**Answer:** `max(700,650,900)−min(0,20,40)=900 ms`. Separate this from median `T_i` because the JVMs launched at different times.

### Exercise 4 — Per-Process Startup

Using Exercise 3's data, what is each JVM's startup time?

**Answer:** `700−0=700 ms`, `650−20=630 ms`, `900−40=860 ms`. Median is `700 ms`; group all-ready is `900 ms`.

### Exercise 5 — CDS Baseline

Why does comparing `-Xshare:off` against `-XX:SharedArchiveFile=app.jsa` fail to isolate AppCDS's standalone benefit?

**Answer:** `-Xshare:off` also disables default CDS. The candidate uses the application archive and can benefit from base platform data. Compare **default CDS** vs. **default CDS + app archive** to observe the incremental gain.

### Exercise 6 — Meaning of PSS

Two JVMs map the same 4 KiB page with no other processes using it. How much PSS does that page contribute to each JVM?

**Answer:** Each JVM gets 2 KiB PSS for that page; both sum to 4 KiB. Each JVM's RSS may count the full 4 KiB, causing summed RSS to be 8 KiB.

### Exercise 7 — USS

Can PSS be treated as exact "private memory" of a JVM?

**Answer:** No. PSS includes private resident **plus a proportional share of shared pages**. USS/private resident is typically approximated via `Private_Clean + Private_Dirty` on Linux; confirm exact semantics per kernel/tool.

### Exercise 8 — NMT and CDS

Does `jcmd VM.native_memory summary` replace multi-JVM total CDS memory measurement?

**Answer:** No. NMT does not report complete CDS archive memory and adds overhead when enabled. Use OS-level PSS/RSS/private for group footprint and NMT as a supporting JVM internals view.

### Exercise 9 — Time-to-Ready

Why is `System.nanoTime()` in `main` not whole-process wall startup time?

**Answer:** It begins after part of JVM initialization has already run. Use an external monotonic clock from process spawn to READY, or equivalent synchronized tracing.

### Exercise 10 — Memory Snapshot

Baseline is measured 5 minutes after READY while candidate is measured right at READY. Should you conclude candidate uses less memory?

**Answer:** No. Both apps are in different runtime states with differing caches/heaps/threads. Sample at identical states—ideally both at READY and after warmup—before comparing.

### Exercise 11 — Archive Exists Yet Fails to Load

`app.jsa` sits on disk; the JVM reports a mismatch and falls back. Is the candidate run a valid AppCDS test?

**Answer:** No. Confirm the archive actually ran via logs, class loading/diagnostics, and smoke tests. If unusable, candidate comparisons are invalid.

### Exercise 12 — External Processes Outside the Group

A shared page used by a benchmark JVM is also mapped by two unrelated JVMs on the host. Does the benchmark group's aggregate PSS capture the whole page?

**Answer:** No. PSS divides cost across **all** sharing processes, including ones outside the group. State measurement boundaries or isolate workloads to minimize skew.

### Exercise 13 — Should Archive Creation Count Toward Startup?

If the archive is built **once in the build pipeline**, should training time be added to **every** production startup?

**Answer:** No. Report training/build overhead separately; measure production startup with the pre-built archive. Only include creation time if the system actually rebuilds the archive on every launch.

### Exercise 14 — Reading Synthetic Java Metrics

The lab shows baseline median startup 1240 ms and AppCDS 905 ms. What is the percentage reduction?

**Answer:** `(1240−905)/1240×100≈27.0%`. These are synthetic practice figures, not a standard AppCDS reduction on JDK 25.

### Exercise 15 — Group Aggregate PSS

Four baseline JVMs use 150 MiB PSS each; candidate uses 136 MiB each. How many MiB and what % did the group save?

**Answer:** Baseline 600 MiB, candidate 544 MiB; saved 56 MiB, roughly 9.3% of baseline aggregate PSS.

### Exercise 16 — Changing CPU Quota

Baseline ran under 1 CPU quota, candidate under 4 CPU quota, reaching READY 40% faster. Can all 40% be credited to AppCDS?

**Answer:** No. CPU quota changed, so rerun under identical CPU quota and conditions to isolate archive impact.

### Exercise 17 — Steady-State Metric

AppCDS gets 4 JVMs READY sooner, yet after 10 minutes of warmup both setups sustain 1000 RPS. What improved?

**Answer:** Startup/time-to-ready and possibly early request handling in the cold-start window; **no** data proves peak/steady RPS increased. State conclusions strictly by metric.

### Exercise 18 — `smaps_rollup` Read Permissions

The harness throws `PermissionError` opening `/proc/PID/smaps_rollup`. Can you substitute 0 MiB to finish the report?

**Answer:** No. That is missing data due to access permissions, not zero memory. Grant valid permissions, use authorized tooling, or report the memory measurement as unavailable.

## 14. Pre-Conclusion Checklist for AppCDS Performance

- [ ] Identified the supported modern JDK version, exact HotSpot flags, and application artifacts.
- [ ] Aware AppCDS arrived in Java 10 while default CDS may already be active in modern JDKs.
- [ ] Set baseline to default CDS and candidate to identical config + application archive.
- [ ] Ran a diagnostic pass proving the application archive loaded.
- [ ] Defined READY by application contract, not just `main`.
- [ ] Measured each JVM with an external monotonic timer.
- [ ] Reported per-JVM median/max startup and group all-ready separately.
- [ ] Tested with production replica count and spawn strategy.
- [ ] Ran multiple trials, alternating A/B order, under identical CPU/memory limits.
- [ ] Reported startup failures/timeouts, not just successful runs.
- [ ] Read `smaps_rollup` on Linux where permitted; never called RSS PSS.
- [ ] Reported aggregate RSS, aggregate PSS, and private resident in MiB.
- [ ] Understood shared pages may be double-counted in RSS.
- [ ] Documented memory sample timing, snapshots vs. peaks, and warmup state.
- [ ] Recognized group PSS is affected if external processes share pages.
- [ ] Avoided treating NMT as a complete CDS archive measurement.
- [ ] When using NMT, accounted for overhead and enabled equally across A/B.
- [ ] Excluded training/dump cost from per-startup latency unless deployment actually rebuilds per run.
- [ ] Avoided attributing JDK 25 AOT profiling gains solely to Java 10 AppCDS.
- [ ] Avoided assuming AppCDS increases post-warmup throughput.
- [ ] Made final decision based on SLOs: startup, cold latency, memory density, and ops cost.
- [ ] Ran `MultiJvmAppCdsMetricsLab.java` to verify **22 synthetic stdout lines** before inspecting live Linux harness results.

## 15. Conclusion

**With AppCDS, measure at least two independent dimensions: spawn-to-READY latency per JVM/group and multi-JVM memory footprint.** AppCDS can speed up class loading and enable shared archive mappings, yet **summing RSS can double-count shared pages**; on Linux, aggregate PSS and private metrics better reflect a process group's footprint.

Valid experiments compare **default CDS** against **AppCDS** on the same JDK and workload, confirm the archive actually loaded, measure repeatedly with monotonic clocks, record `smaps_rollup` timing, and document OS/sharing/cgroup boundaries. **Never infer higher steady-state throughput** from better startup or PSS. This methodology remains sound across modern JDKs even as CDS/AOT capabilities continue to evolve.

## 16. Official References

- [OpenJDK JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310): startup and memory footprint goals, sharing application class metadata from Java 10.
- [Oracle Java SE 25 VM Guide — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html): default CDS, memory-mapped archives, multi-JVM metadata sharing, `-Xshare:off`, and `-Xshare:on`.
- [Oracle Java SE 25 — The java Command, Application Class Data Sharing](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#application-class-data-sharing): `-XX:ArchiveClassesAtExit`, `-XX:SharedArchiveFile`, dynamic archives, logging options.
- [Oracle Java SE 25 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html): `-XX:NativeMemoryTracking`, `jcmd VM.native_memory`, tracking overhead, and limits regarding CDS archives.
- [Linux Kernel Documentation — The /proc Filesystem](https://docs.kernel.org/filesystems/proc.html): `/proc/PID/smaps`, `smaps_rollup`, PSS/RSS, shared/private, and field semantics.
- [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): JDK 24 AOT class loading and linking.
- [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): JDK 25 streamlined cache creation.
- [OpenJDK JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): JDK 25 storing method profiles in the AOT cache for warmup.
