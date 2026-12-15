# Combining Thread Dumps, JFR, and Unified Logging to Find Bottlenecks

> **Chapter:** Runtime Tools and Observability · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** 29/11/2026.  
> This lesson builds a **workflow for investigating performance incidents on a running JVM** using three complementary data sources: **thread dumps** to see where threads are, **Java Flight Recorder (JFR)** to view events occurring over a time interval, and **JVM Unified Logging (`-Xlog`)** to identify GC, safepoints, class loading, or internal runtime activity. The approach applies across **JDK 24–27** and pays special attention to virtual threads, since **JEP 491** changed how `synchronized` interacts with carrier threads starting in JDK 24. The content prioritizes actively maintained tools and avoiding false conclusions from a single snapshot.

## 1. Why Must Three Data Sources Be Combined?

When API p99 latency spikes, CPU hits 100%, or thousands of requests fail to complete, three questions require **different** kinds of evidence:

1. **Where is it stuck?** Thread dumps show stack traces, thread states, locks/monitors, and thread names **at the instant of collection**. That is a snapshot, not history.
2. **How long did it take and how often?** JFR records **timestamped/duration events**, CPU samples, and activities such as monitor contention, I/O, GC, and thread parking—depending on recording settings.
3. **What was the JVM doing during that interval?** `-Xlog` logs GC phases, safepoints, class/thread/compilation activity, and runtime decisions by **tags and levels**.

| Source | Strengths | Cannot conclude alone | Main overhead |
| --- | --- | --- | --- |
| **`jcmd Thread.print`** | Quick view of platform threads, mounted virtual threads, stacks/locks | Does not show **all** unmounted virtual threads; a `RUNNABLE` stack does not prove CPU usage | Depends on thread count/lock info; may impact the app |
| **`jcmd Thread.dump_to_file`** | Lists platform **and virtual threads**, JSON for analysis, suitable for systems with many virtual threads | **Not a consistent/stop-the-world snapshot**, no automatic deadlock detection, omits some traditional VM info | Large dumps with thread count, I/O/metadata |
| **JFR** | Event distribution over time, CPU samples, monitor/park/I/O/GC and virtual-thread events | Disabled/high-threshold events **do not mean the activity never happened**; samples are not exact CPU measurements | Buffer/disk/CPU overhead depends on settings |
| **Unified Logging** | JVM lifecycle, GC/safepoints, tags, timestamps, GC IDs, VM causes | Lacks business request context or all Java stacks | I/O, log volume, CPU; `debug/trace` can be expensive |
| **App/OS metrics** | Request throughput/errors/p99, process CPU, cgroup memory, I/O, DB waits | Does not directly pinpoint Java stack/VM phase causing slowness | Depends on instrumentation and telemetry stack |

**Diagnostic model:** **application symptom** → **specific time window** → **thread state/stack** → **related JFR events** → **JVM logs/OS metrics confirm or refute hypothesis**.

```mermaid
flowchart TD
    A["High p99 / high CPU / throughput drop"] --> B["Identify PID, JDK build, and incident window"]
    B --> C["Thread dump: which threads, which stacks, which states?"]
    B --> D["JFR: CPU samples, monitor, park, I/O, GC timeline"]
    B --> E["Unified log: GC, safepoint, runtime events"]
    C --> F["Correlate timestamps, thread IDs, GC IDs, stacks, and app data"]
    D --> F
    E --> F
    F --> G{"Hypothesis supported by multiple sources?"}
    G -- "Yes" --> H["Fix root cause, A/B test, and verify SLOs"]
    G -- "No" --> I["Widen window / enable targeted events"]
```

**Avoid** tuning based on a single `BLOCKED` line, a single flame graph image, or a single `Pause Young`. Only when all three sources tell a consistent story is there sufficient basis to roll out a change.

Sources: [Oracle JDK 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html), [Oracle JDK 27 — jcmd](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html), [Oracle JDK 27 — java/-Xlog](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 2. Prerequisites Before Collection: Correct PID, JDK, Clocks, and Permissions

### 2.1. Identifying the Real JVM Process

```bash
java -version
jcmd -l

# After selecting the real service PID (replace <PID> with the number):
jcmd <PID> VM.version
jcmd <PID> VM.command_line
jcmd <PID> VM.flags -all
jcmd <PID> GC.heap_info
```

`jcmd` must connect to the JVM **on the same machine**, with the **appropriate effective user/group**; attaching may be restricted by container namespaces, OS ACLs, or JVM flags. If the target JVM runs in a container, `jcmd -l` on the host **is not guaranteed** to see it; run diagnostics **inside the right container/namespace** or via approved tooling.

Record at a minimum: **PID, process start time, JDK version/vendor/build, `java.home`, OS/arch, GC, heap limits, CPU quota, JVM flags, application commit, and deployment ID**. PIDs can be **reused** after restarts; do not use PID as a unique identifier on historical dashboards.

```text
Investigation ID: case-2026-11-29-001
JVM:              JDK 25.0.x / vendor / linux-amd64
Process:          PID 12345 / started at 2026-11-29T09:00:00+07:00
Service:          orders-api / deployment sha-...
Window:           2026-11-29T09:25:00+07:00 -> 09:30:00+07:00
Symptom:          HTTP p99 rose 40ms -> 900ms (illustrative numbers)
Workload:         1000 rps target; actual completed rps + error rate
Evidence:         three dumps, JFR window, VM logs, CPU/cgroup/DB metrics
```

The information above is **entirely an example**, not the investigation results of a specific system.

### 2.2. Synchronizing Clocks to Correlate Multiple Sources

- **JFR**: events include timestamp and duration; can be exported as JSON via `jfr print --json`.
- **Unified Logging**: enable both `time` (wall clock) and `uptime` (elapsed time since JVM start), along with `pid`/`level`/`tags`.
- **Thread dumps**: record the exact **wall time of each dump capture**. On JDK 27, `Thread.dump_to_file` also records each thread's timestamp.
- **Application logs/traces**: use timestamps with explicit timezones, UTC or offset, plus request/trace IDs.
- **CPU, container, DB, network**: ensure metrics use the same timezone and window/bucket boundaries.

Do not compare `[45.200s]` in a GC log with `14:25:32.741` in JFR without first aligning them onto **a single timeline of the same process**. After a JVM restart, `uptime` resets to 0, so separate data by process start time.

**JDK 24-specific note:** virtual threads have existed since Java 21 (JEP 444), but **JDK 24 (JEP 491)** changed pinning behavior under `synchronized`; pre-JDK 24 debugging rules must not be reused verbatim.

## 3. Thread Dumps: Choosing Between the Two Tool Types

### 3.1. Traditional HotSpot Dump: `Thread.print`

```text
jcmd <PID> Thread.print
jcmd <PID> Thread.print -l
jcmd <PID> Thread.print -e -l
```

`Thread.print` shows **platform threads** and **mounted virtual threads**. Depending on options, it displays:

- Thread names, Java thread IDs, OS/native IDs, priority, and state.
- Java stack traces, and native/VM stack annotations in some cases.
- `-l`: information on supported `java.util.concurrent` locks.
- `-e`: additional extended thread information.
- `locked` / `waiting to lock` markers, monitor owners, or stack order to locate contention.

**Important limitation:** `Thread.print` **does not list all unmounted/parked virtual threads**. It is a HotSpot dump with different overhead and semantics than the dump below. If a logical thread pool has hundreds of thousands of virtual threads waiting on sockets, **you cannot use `Thread.print` as a complete inventory**.

### 3.2. Modern Dump Including Virtual Threads: `Thread.dump_to_file`

**JDK 27** command documentation:

```text
jcmd <PID> Thread.dump_to_file -format=json /var/tmp/threads-01.json
jcmd <PID> Thread.dump_to_file -format=plain /var/tmp/threads-02.txt

# To overwrite an existing file, you must allow it explicitly:
jcmd <PID> Thread.dump_to_file -overwrite -format=json /var/tmp/threads-current.json
```

**The two valid values per JDK 27 `jcmd` are `plain` or `json`**; the default is `plain`. Some virtual threads guides mention `-format=text`, so when automating prefer **`jcmd <PID> help Thread.dump_to_file` on the target JVM** and use **`json`** to avoid format-label discrepancies across docs; do not force `text` if the specific CLI only accepts `plain`.

Key differences highlighted by the [Oracle JDK 27 Virtual Threads Guide](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html):

- The dump **does not stop the entire JVM**, and **is not a consistent snapshot of all threads at a single instant**.
- Includes **per-thread timestamps**, Java stacks, states, and some `java.util.concurrent` lock info.
- **Does not automatically detect deadlocks** and lacks object addresses, JNI stats, or heap stats found in traditional HotSpot dumps.
- Writes to a file on the **target JVM process's filesystem**, where the JVM has write permission. Paths must follow system policies.

**When JSON is needed:** use tools to aggregate virtual thread counts by top Java frame, state, or request labels; JSON is far better than parsing text formats with brittle regexes. Verify the JSON schema on the actual JDK in use rather than assuming keys/stack depths never change across releases.

### 3.3. Capture Multiple Dumps Instead of One

For "application freeze" issues, capture **3–5 thread dumps a few seconds apart** within the same incident window (depending on thread count and overhead), alongside **JFR** and **VM logs**.

```text
T1: 09:25:01 — threads-01.json
T2: 09:25:06 — threads-02.json
T3: 09:25:11 — threads-03.json
JFR: 09:23:00 -> 09:28:00
VM log: same window 09:23 -> 09:28
```

A `RUNNABLE` thread at the same Java method across all 3 dumps is a **clue worth investigating for a CPU loop**, not proof by itself. Follow up with JFR `ExecutionSample`/`ThreadCPULoad` or OS CPU counters. A thread in `WAITING` across 3 dumps might be completely healthy if waiting on an empty work queue.

### 3.4. Do Not Treat Thread State as Root Cause

| State or stack | Possible hypothesis | Data needed to verify? |
| --- | --- | --- |
| `RUNNABLE` + same Java frame | CPU hot loop, spin, JIT work; could also be native I/O | JFR CPU samples, OS per-thread CPU, profiler |
| `BLOCKED` on monitor | Lock contention | Lock owner/duration, JFR `JavaMonitorEnter`, concurrent request count |
| `WAITING` at `LockSupport.park` | Waiting on queue/condition; may be normal | JFR `ThreadPark`, producer/consumer counters, queue depth |
| `TIMED_WAITING` at `Thread.sleep` | Backoff/idle/timer, not necessarily a bug | Business latency, frequency, and stack context |
| `SocketInputStream` or network read | Waiting on downstream DB/HTTP | JFR `SocketRead`, connection pool, network/DB metrics |
| Many unmounted virtual threads | Likely waiting on I/O as designed | Scheduler/pollers + request traces, carrier CPU |
| One thread holding a monitor long | Lock owner is in a CPU loop or blocking I/O | JFR monitor duration + **owner** and waiter stacks |
| Many `ForkJoinPool` carriers busy | Scheduler overloaded or CPU-bound Java code | JFR samples + `Thread.vthread_scheduler` + CPU quota |

**Do not strip `synchronized` everywhere** merely because you see `BLOCKED`. You must determine whether lock contention actually violates SLOs, which lock object is hot, and whether concurrency changes would break correctness.

## 4. JFR: Data Across Time

JFR is built into the JDK and collects **CPU samples, GC, monitor contention, thread parking, socket/file I/O, allocations**, and many runtime events. You no longer need the old `-XX:+FlightRecorder` flag; it has been unnecessary for a long time. Use **`default.jfc`** for continuous low-overhead recordings, and **`profile.jfc`** for short investigations needing more events at higher cost.

### 4.1. Starting JFR with the Application

```bash
java \
  -XX:StartFlightRecording=filename=service.jfr,settings=default,dumponexit=true,maxsize=256M \
  -Xlog:gc*=info,safepoint=info:file=service-vm.log:time,uptime,pid,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

This is a **JDK 24–27 startup template**; replace `app.jar` and paths for your real deployment. `settings=default` suits longer observation; when diagnosing issues in test/staging, switching to `settings=profile` increases CPU/allocation/I/O data.

**Keep in mind:** `dumponexit=true` only writes the file when the application **exits cleanly enough for the JVM to execute shutdown hooks**, and is not guaranteed if the process receives `SIGKILL`, the host crashes, or the container is OOMKilled. For long-running services, use `JFR.dump` **while the incident is happening**, rather than relying solely on shutdown.

### 4.2. Enabling JFR on a Running JVM

```text
jcmd <PID> JFR.check

# Start a 2-minute recording at profile level:
jcmd <PID> JFR.start name=incident settings=profile duration=2m filename=/var/tmp/incident.jfr

# Inspect recording name/ID and settings:
jcmd <PID> JFR.check verbose=true

# If a continuous recording is already running:
jcmd <PID> JFR.dump name=incident filename=/var/tmp/incident-snapshot.jfr

# To stop an active recording manually:
jcmd <PID> JFR.stop name=incident
```

**Do not run `JFR.stop` after a recording has already finished its `duration`** and mistake the "recording not found" error for lost data. For a recording configured with `filename`, JFR writes the file when it ends normally. `JFR.dump` **does not stop** the recording and is especially useful to capture live incident data.

To maintain a rolling history buffer, you can run `JFR.start name=continuous settings=default maxage=1h maxsize=256M`, then dump on alerts, provided I/O/disk quotas have been evaluated. Setting `maxage/maxsize` **bounds retention**, not sensitive data protection.

### 4.3. Reading `.jfr` Files with JDK Tools

```text
jfr summary incident.jfr

# Print only event groups relevant to a hypothesis:
jfr print --events jdk.ExecutionSample,jdk.ThreadCPULoad incident.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.ThreadPark incident.jfr
jfr print --events jdk.SocketRead,jdk.FileRead incident.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause incident.jfr

# Increase stack frames shown and export JSON:
jfr print --json --stack-depth 64 --events jdk.JavaMonitorEnter incident.jfr

# Statistical "views" supported on newer JDKs:
jfr view types incident.jfr
jfr view all-views incident.jfr

# Inspect metadata for event names and fields in the recording:
jfr metadata incident.jfr
```

Events appear only when **enabled in `.jfc`, meeting the threshold, actually triggered by the workload, and retained in the recording**. Not seeing `SocketRead` does not mean the service never performed I/O; the recording threshold might be too high, the event disabled, the buffer too short, or requests might not have hit that code path.

For deeper exploration, use **JDK Mission Control (JMC)** or viewers supporting the matching JFR version. `jfr print` suits quick checks/raw evidence, while JMC helps visualize event distributions, flame graphs, threads, and timelines.

Sources: [Oracle JDK 27 — jcmd JFR commands](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html), [Oracle JDK 27 — jfr command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html), [Oracle JDK 27 — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html).

## 5. Which JFR Event Answers Which Question?

| Bottleneck category | Events to inspect | How to read properly |
| --- | --- | --- |
| **CPU hotspot** | `jdk.ExecutionSample`, `jdk.NativeMethodSample` (if enabled), `jdk.ThreadCPULoad`, `jdk.CPULoad` | High stack sample count is only a **statistical signal**; cross-check OS CPU and work rate |
| **Monitor contention** | `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait` | Contender duration and stack, monitor details; do not infer from count alone |
| **Thread parking** | `jdk.ThreadPark`, `jdk.ThreadSleep` | Waiting on queues, futures, semaphores, or timers; wait time is not necessarily "CPU wasted" |
| **Socket/file I/O** | `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.FileRead`, `jdk.FileWrite` | Duration + peer/path if present; inspect connection pool/downstream |
| **GC pauses** | `jdk.GarbageCollection`, `jdk.GCPhasePause`, `jdk.GCHeapSummary` | `GarbageCollection` is a cycle event, **not synonymous with a single STW pause** |
| **Allocation pressure** | `jdk.ObjectAllocationSample`, `jdk.AllocationRequiringGC`, TLAB allocation events when enabled | Sampling/truncation is not exact total allocated bytes of every object |
| **Virtual thread pinning** | `jdk.VirtualThreadPinned` | Carrier not released during a blocking operation; check `pinnedReason`/stack |
| **Virtual thread scheduling** | `jdk.VirtualThreadSubmitFailed`; `VirtualThreadStart/End` when explicitly enabled | Failures suggest resource exhaustion; Start/End adds overhead with millions of VTs |
| **JVM safepoints** | `jdk.SafepointBegin/End` (config-dependent), `jdk.GCPhasePause` | Cross-check VM `-Xlog:safepoint` to isolate causes of JVM pauses |
| **Container throttling** | JFR container/CPU metrics **if present in build**, OS/cgroup telemetry | CPU quota can bottleneck even when threads appear RUNNABLE |

**Do not assume every event is enabled in `default.jfc` or `profile.jfc`.** Check `jcmd <PID> JFR.check verbose=true`, `jfr metadata`, and settings on the target JDK. For deep stacks or higher sampling rates, create a **custom `.jfc` with JMC or `jfr configure`** (from bundled templates) rather than enabling all events indiscriminately.

### 5.1. CPU Samples Are Not Request CPU Usage

A Java method frequently appearing in `ExecutionSample` could be:

- A real CPU hotspot needing deep profiling.
- A method called by many requests but executing very briefly.
- Sampled during warmup/JIT, differing from steady state.
- Part of a stack incurring native cost not fully visible in Java frames.

Therefore, correlate **event thread**, time window, `ThreadCPULoad`, process/system CPU, actual throughput, and OS-native profiling if needed. Do not sum "durations of stack samples" as if every sample were an exact measured operation duration.

### 5.2. Monitor Contention Can Originate Outside the Contending Call

`JavaMonitorEnter` describes the time a thread waited for a lock. If the stack tops at `synchronized(cache)`, the real culprit may be the **lock owner** performing I/O or CPU work inside the critical section. Use repeated thread dumps to locate the owner, JFR lock duration events, and request traces; fix by **shortening the critical section**, not simply adding threads.

### 5.3. GC and Safepoints Must Be Read Using Collector Semantics

- **`jdk.GCPhasePause`** or VM log lines with **Pause ...** represent corresponding STW phases.
- **Concurrent phases** of ZGC/Shenandoah can last long and consume CPU **without being full STW pauses**.
- `GarbageCollection` / `GC(n)` may encompass multiple subphases; do not add cycle duration and subphase durations together as total pause time.
- `safepoint` logs can report **time to reach safepoint and time at safepoint**; do not blame GC for all of it if the cause was thread dumps, deoptimization, class redefinition, etc.
- Request p99 can spike due to **GC CPU contention**, OS throttling, locks, or downstream I/O even when GC STW p99 is low.

## 6. Unified Logging: Correlating GC, Safepoints, and JVM Internals

### 6.1. Syntax and Tag Selection

`-Xlog` is the standard JVM logging mechanism on modern JDKs:

```text
-Xlog:[tag-selection]:[output]:[decorators]:[output-options]
```

Example when starting a service:

```bash
java \
  -Xlog:gc*=info,safepoint=info:file=service-vm.log:time,uptime,pid,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

- `gc*=info` selects tag sets containing `gc`; the `*` is important because `gc` alone may exclude combinations such as `gc,heap`.
- `safepoint=info` selects messages carrying **exact** tag `safepoint` at info level (no `*`). If sub-tags are needed, check `safepoint*=info` per `-Xlog:help`.
- `file=...` writes to a log file; `time,uptime,pid,level,tags` includes wall clock, uptime, PID, log level, and tag list.
- `filecount=5,filesize=20M` configures **rotation**; collect all rotated files so you do not lose the start or end of an incident.
- `info/debug/trace` levels vary in data volume and overhead. Do not leave `trace` enabled JVM-wide long term.

```text
java -Xlog:help
```

Run this command to inspect **available tags/levels** on the exact JDK vendor/build. Tags in one Java release must not be assumed identical in every other release.

### 6.2. Choosing Log Levels Based on the Question

| Symptom | Suggested tags | What to inspect |
| --- | --- | --- |
| **Rising GC pauses** | `gc*=info`; deeper investigation with `gc+phases=debug` if supported | GC IDs, pause times, allocation/heap occupancy |
| **Safepoint spikes** | `safepoint=info`; `safepoint*=debug` when needed | Operation/cause, time to reach, time at safepoint |
| **Slow class-loading/startup** | `class+load=info`, `class+init=info` if supported | Class load/init bursts, classloader paths, startup timing |
| **JIT/code cache** | `compilation=info`, `codecache=debug` if build supports | Compilation backlog, code cache pressure, JIT events |
| **Monitor inflation** | `monitorinflation=debug` during investigation | Hot monitors/lock inflation; not equal to lock contention duration |
| **OS threads** | `os+thread=info` if supported | Thread creation/failure context |
| **JFR infrastructure** | `jfr*=info` (watch log volume) | Recording/repository/write warnings |
| **Native/FFM diagnostics** | Tags per `java -Xlog:help` and JFR; separate native crash logs | Do not treat native logs as Java thread blocking |

**Additional tag** examples must be confirmed with `java -Xlog:help`. If the JVM rejects a tag or combination, omit it or use a supported tag on that build—**do not** turn on `all=trace` as a workaround.

**Avoid legacy flags** `-XX:+PrintGCDetails`, `-XX:+PrintGCApplicationStoppedTime`, and `-Xloggc` as new defaults. They have been replaced/mapped by `-Xlog`, and many flags have been removed or deprecated in recent JDKs.

### 6.3. Enabling Logging While the JVM Is Running

When you cannot restart to add `-Xlog`, use `jcmd VM.log` **if the build and attach permissions allow**:

```text
jcmd <PID> help VM.log
jcmd <PID> VM.log list

# Example temporary logging change in a test environment:
jcmd <PID> VM.log output=/var/tmp/diagnostic-vm.log what=gc*=info,safepoint=info decorators=time,uptime,level,tags
```

`VM.log` syntax differs from startup `-Xlog`, and each output has its own configuration. **Always run `jcmd <PID> help VM.log`** on the target JVM first, record the prior configuration, and **restore it after the investigation**. Do not run `VM.log disable` indiscriminately, as it can silence critical JVM warnings/errors.

Sources: [Oracle JDK 27 — java command, Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), [Oracle JDK 27 — jcmd VM.log](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html).

## 7. Timeline: Combining Thread Dumps + JFR + Unified Logs

### 7.1. A Hypothetical Example with Three Pieces of Evidence

A request-handling service suddenly experiences a 20-second p99 spike. The data below is **illustrative**, **not logs measured on a JVM in this lesson**:

```text
APP metrics:
09:25:00.000 +07:00 — p99 850ms, actual rps dropped

THREAD DUMP #1 (09:25:02.000):
"payment-worker-17" WAITING at java.util.concurrent.locks.LockSupport.park
"payment-worker-18" BLOCKED at com.example.PaymentCache.get(PaymentCache.java:82)
"payment-updater" RUNNABLE at com.example.PaymentCache.refresh(PaymentCache.java:119)

JFR events:
09:25:01.820 — JavaMonitorEnter, duration=420ms,
               class=com.example.PaymentCache, contender=payment-worker-18
09:25:01.900 — ThreadPark, duration=600ms,
               eventThread=payment-worker-17
09:25:02.050 — ExecutionSample in PaymentCache.refresh

UNIFIED LOG:
[2026-11-29T09:25:02.050+0700][...][info][gc] GC(51) Pause Young ... 2.1ms
[2026-11-29T09:25:02.080+0700][...][info][safepoint] ... Total: 2.8ms
```

**Analysis:** A 2.1 ms GC pause **does not directly explain** an 850 ms p99; a 420 ms JFR monitor enter and threads waiting on the lock form a much stronger hypothesis that `PaymentCache.refresh` holds the monitor too long. The JFR CPU sample in `refresh` **adds** the possibility that the owner is running CPU work; next, measure the critical section and check repeated owner stacks. There is **not yet enough evidence** to claim 100% of requests were slowed solely by the cache lock.

### 7.2. Reproducible Data Correlation Workflow

1. **Mark the incident window**: wall start/end, timezone, request IDs, deployment, and process start time.
2. **Capture 3 thread dumps** within the window; mark each dump's wall timestamp.
3. **Dump JFR** covering both before and after the incident (to see cause/effect), not just the exact second of the p99 peak.
4. **Find GC/safepoint/other VM events** in logs with nearby wall timestamps.
5. **Group by Java thread ID and event thread** where available; virtual-to-carrier mappings **can change** over time, so do not pin an investigation to a single carrier name.
6. **Compare stacks/monitors/parks/CPU** across dumps and JFR; correlate with throughput, queue depth, DB pool, and cgroup throttling.
7. **Distinguish correlation from causation**: a GC occurring near a spike does not prove GC is the cause if pauses are tiny and lock waits are huge.
8. **Formulate a falsifiable hypothesis**: "if we reduce refresh work inside the lock, `JavaMonitorEnter` p95 and request p99 must drop."
9. **Fix on staging/branch**, A/B test with the same JDK/workload, then canary with rollback.

**Note:** When an event has `startTime + duration`, inspect **the time span it covers** rather than comparing only `startTime` to the millisecond. JFR timestamps, GC log timestamps, and request metrics often differ in resolution and aggregation method.

## 8. Self-Contained Demo: Generating CPU Hotspots, Monitor Contention, and Allocation

The following example creates **a CPU worker**, **a platform thread holding a monitor**, many **virtual threads waiting on that monitor**, a parking thread, and allocation churn. The goal is to produce **three types of evidence** for practicing investigation; this is **not a throughput benchmark** and not a recommendation to induce bottlenecks in production.

Create `ObservabilityLab.java` (Java 24 or newer):

```java
import java.lang.management.ManagementFactory;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.locks.LockSupport;

public final class ObservabilityLab {
    private static final Object MONITOR = new Object();
    private static volatile byte[][] retainedBatch;
    private static volatile long sink;

    private static void marker(String phase) {
        long uptime = ManagementFactory.getRuntimeMXBean().getUptime();
        System.out.println("MARK " + phase + " time=" + Instant.now()
                + " uptimeMs=" + uptime
                + " thread=" + Thread.currentThread().getName());
    }

    public static void main(String[] args) throws Exception {
        int seconds = args.length == 0 ? 90 : Integer.parseInt(args[0]);
        if (seconds < 30) {
            throw new IllegalArgumentException("Run for at least 30 seconds");
        }
        AtomicBoolean running = new AtomicBoolean(true);

        Thread cpu = Thread.ofPlatform().name("lab-cpu-hotspot").start(() -> {
            long x = 7;
            while (running.get()) {
                for (int i = 0; i < 100_000; i++) {
                    x = x * 1_664_525L + 1_013_904_223L;
                }
                sink = x;
            }
        });

        Thread lockOwner = Thread.ofPlatform().name("lab-lock-owner").start(() -> {
            synchronized (MONITOR) {
                marker("monitor-held");
                try {
                    Thread.sleep(12_000);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
                marker("monitor-release");
            }
        });

        Thread allocator = Thread.ofPlatform().name("lab-allocator").start(() -> {
            while (running.get()) {
                byte[][] batch = new byte[128][];
                for (int i = 0; i < batch.length; i++) {
                    batch[i] = new byte[2048];
                    batch[i][0] = (byte) i;
                }
                // A strong root so allocation is not completely eliminated by JIT.
                retainedBatch = batch;
                try {
                    Thread.sleep(10);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
        });

        Thread parker = Thread.ofPlatform().name("lab-parker").start(() -> {
            while (running.get()) {
                LockSupport.parkNanos(TimeUnit.MILLISECONDS.toNanos(500));
            }
        });

        // VThreads will contend for the monitor held by the platform thread for ~12 seconds.
        try (ExecutorService tasks = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<?>> futures = new ArrayList<>();
            for (int i = 0; i < 200; i++) {
                futures.add(tasks.submit(() -> {
                    synchronized (MONITOR) {
                        sink += 1;
                    }
                    LockSupport.parkNanos(TimeUnit.MILLISECONDS.toNanos(30));
                }));
            }
            marker("ready-to-observe");
            System.out.println("PID=" + ProcessHandle.current().pid());
            TimeUnit.SECONDS.sleep(seconds);
            running.set(false);
            for (Future<?> future : futures) {
                future.get();
            }
        }

        cpu.join();
        lockOwner.join();
        allocator.join();
        parker.join();
        marker("finished");
        System.out.println("sink=" + sink);
    }
}
```

**Meaning of the example:** `lab-cpu-hotspot` is designed to generate CPU samples, `lab-lock-owner` holds `MONITOR` while virtual threads contend for it, and `lab-allocator` induces GC activity. Because JDK 24 improved pinning under `synchronized`, seeing virtual threads **waiting on a monitor does not mean they are pinning carrier threads**. Read actual JFR `VirtualThreadPinned` events before blaming pinning.

### 8.1. Running the Demo with JFR and VM Logs

In terminal A on Linux/macOS:

```bash
javac ObservabilityLab.java

java \
  -Xms256m -Xmx256m \
  -XX:StartFlightRecording=filename=lab.jfr,settings=profile,dumponexit=true \
  -Xlog:gc*=info,safepoint=info:file=lab-vm.log:time,uptime,pid,level,tags:filecount=3,filesize=20M \
  ObservabilityLab 90
```

In **Windows PowerShell**, put all JVM flags on **one line** or use PowerShell backticks for line continuation, **not** bash trailing `\`.

### 8.2. Capturing Evidence While the Program Runs

In terminal B, replace `<PID>` with the PID printed by the demo:

```text
jcmd <PID> Thread.print -l
jcmd <PID> Thread.dump_to_file -format=json lab-threads-01.json

# After a few seconds, capture again to see if states repeat:
jcmd <PID> Thread.dump_to_file -format=json lab-threads-02.json

jcmd <PID> Thread.vthread_scheduler
jcmd <PID> JFR.check
jcmd <PID> JFR.dump filename=lab-snapshot.jfr
jcmd <PID> VM.log list
```

**Ensure the target JVM has write permission to the dump directory** and no colliding filenames already exist. If you do not see virtual threads contending on the monitor, the 12-second window may already have passed; re-run the demo in the test environment and capture dumps as soon as the `monitor-held` marker appears.

### 8.3. After the Demo Ends: Reading All Three Sources

```text
jfr summary lab.jfr
jfr print --events jdk.ExecutionSample,jdk.JavaMonitorEnter,jdk.ThreadPark lab.jfr
jfr print --events jdk.GCPhasePause,jdk.GarbageCollection lab.jfr

# Use jfr view types to see which views can be analyzed.
jfr view types lab.jfr
```

Expected observations (**not measurements taken here**):

- `Thread.print` may show `lab-cpu-hotspot` as RUNNABLE, `lab-lock-owner` sleeping in synchronized, and virtual threads waiting on the monitor or already finished.
- JSON thread dumps may also contain unmounted virtual threads, though **order and counts depend on timing**.
- JFR may record `JavaMonitorEnter` longer than the profile threshold, samples from `lab-cpu-hotspot`, `ThreadPark` events from `lab-parker`, and GC events from the allocator.
- Unified logging may record GC/safepoint events occurring during the measurement window.

**Do not expect** every event to appear with certainty: sampling, thresholds, JIT optimizations, CPU load, and capture timing will vary the data. The demo teaches **evidence correlation**, not production benchmarking or SLOs.

## 9. Virtual Threads: Specific Pitfalls After JEP 491

JDK 24 introduced **JEP 491 — Synchronize Virtual Threads without Pinning**, eliminating a common cause of carrier pinning when virtual threads execute `synchronized` and hit blocking operations. This change is **standard in the JVM**, requiring no preview flag.

**However, do not infer that "pinning has disappeared completely."** On JDK 25–27, pinning can still happen when a virtual thread blocks with **native/foreign/VM frames** on its stack, or under other VM conditions. JFR `jdk.VirtualThreadPinned` fires when a carrier is not released longer than a threshold (typically **20 ms**, per Oracle documentation). The event can report `blockingOperation`, `pinnedReason`, carrier, and event thread.

```text
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed recording.jfr
```

`VirtualThreadStart` and `VirtualThreadEnd` events are usually **disabled by default** because they can generate huge data volumes when workloads spawn many virtual threads. If lifecycle measurement is needed, enable them deliberately in `.jfc`, limit duration, and monitor overhead.

### 9.1. Never Bind a Virtual Thread to a Fixed Carrier

A virtual thread can **mount/unmount** repeatedly and later resume on a **different carrier thread**. A traditional thread dump might show the virtual thread mounted on a `ForkJoinPool` carrier at T1; a JFR I/O event for the same virtual thread at T2 need not belong to the same carrier. **Correlate by virtual thread ID/event thread** and timeline, not by a single carrier name.

### 9.2. Complementary Scheduler Tooling

On **JDK 27**, `jcmd` provides:

```text
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
```

`Thread.vthread_scheduler` shows scheduler info, parallelism, and task queues; `Thread.vthread_pollers` reflects pollers and virtual threads blocked on network I/O. JMX `jdk.management.VirtualThreadSchedulerMXBean` is another option for continuous monitoring systems.

A large number of virtual threads waiting on I/O **is not a bug by itself**; they are designed to park/unmount without holding dedicated OS threads. When throughput drops, inspect **scheduler queue bottlenecks, carrier CPU saturation, native pinning, DB connection pools, downstream latency, and request backlogs** before increasing virtual thread counts.

### 9.3. Do Not Use Old JDK 21–23 Pinning Assumptions

On JDKs prior to 24, a virtual thread blocking inside `synchronized` could pin its carrier. After JEP 491, **do not recommend replacing every `synchronized` with `ReentrantLock` just to avoid pinning**. You still need to analyze lock contention/performance and correctness; if JFR `VirtualThreadPinned` occurs, read **`pinnedReason` and the actual stack** to identify the source.

Sources: [JEP 491](https://openjdk.org/jeps/491), [Oracle JDK 27 — Virtual Threads, Debugging and JFR](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html).

## 10. Diagnostic Matrix: From Symptom to Evidence to Collect

| Symptom | Thread dump | JFR to inspect | Unified log / metrics | Next decision |
| --- | --- | --- | --- | --- |
| **High CPU, lower throughput** | Many `RUNNABLE` on same hot stack | `ExecutionSample`, `ThreadCPULoad` | `compilation`/`codecache` if suspecting JIT, OS CPU/throttling | Confirm CPU hotspot before optimizing |
| **Requests stuck on lock** | `BLOCKED`, monitor owner, lock-holding stack | `JavaMonitorEnter` duration/stack | Few safepoints yet high p99 | Shorten critical section, compare before/after |
| **Thousands in WAITING** | `LockSupport.park`/queue | `ThreadPark`, vthread scheduler | Queue depth, actual rps | Distinguish idle state from real backlog |
| **Slow DB/HTTP** | Socket read / waiting futures | `SocketRead/Write`, `ThreadPark` | DB p95/p99, pool connections, network errors | Investigate downstream/pool before JVM tuning |
| **Rising GC pauses** | Threads paused, unclear from one dump | `GCPhasePause`, `GCHeapSummary` | `gc*=info,safepoint=info` | Evaluate occupancy/GC causes, allocation |
| **Concurrent GC using CPU** | Carriers/GC workers RUNNABLE | `CPULoad`, execution samples, GC cycles | GC logs, OS CPU | Do not confuse concurrent duration with STW |
| **Slow startup** | Stacks in class initialization/reflection | JFR ClassLoading/ExecutionSample | `class+load`, `class+init`, `compilation` | Inspect class-init/JIT/CDS/AOT |
| **Virtual threads lack progress** | JSON dump, parked VTs, carriers | `VirtualThreadPinned` / `SubmitFailed` | Scheduler/pollers, CPU quota | Separate pinning/native from normal I/O |
| **Native memory / RSS growing** | Thread counts/native stacks | `NativeMemoryUsage` if NMT enabled, allocation events | NMT, RSS/cgroup, `GC.heap_info` | Do not conclude heap leak from RSS |
| **Container OOMKilled** | May not capture dump in time | Continuous JFR if data remains | cgroup memory/GC logs/kernel events | Distinguish OS OOM kill from Java OOME |
| **Deadlock** | Repeated dumps, monitor owner/wait cycle | Contention/park events | SLO and thread counts | Verify cycle/owners; JSON dump does not auto-detect |
| **High p99 latency with low GC pause** | I/O/locks/park | Monitor, I/O, CPU samples | Small GC pauses, DB/cgroup metrics | Do not blame GC when evidence disagrees |

### 10.1. Example of a Verifiable Hypothesis

> "Between 09:25 and 09:30, over 60% of slow requests stalled at `PaymentCache` due to monitor contention, not GC. If we move data loading outside synchronized, JFR `JavaMonitorEnter` p95 should drop and HTTP p99 should be lower at the same load."

**Verification steps:** compare 3 thread dumps + JFR monitor durations + GC logs + HTTP traces; test the change in staging with the **same JDK/vendor/CPU quota/workload**, measuring multiple runs rather than cherry-picking a favorable measurement. If JFR shows lock waits are gone yet p99 stays high, revise the hypothesis toward DB/CPU/scheduler instead of claiming the fix solved the problem.

## 11. Measurement Principles: Correlation Is Not Causation

### 11.1. Three Different Kinds of Time

| Quantity | Where to read | Must not be equated with |
| --- | --- | --- |
| **GC STW pause** | `GCPhasePause`/`Pause` in VM log | Total concurrent GC duration |
| **Thread waiting/blocking duration** | JFR `ThreadPark`/`JavaMonitorEnter`/I/O | CPU consumed by the thread |
| **Application request latency** | Tracing/load tester | A single JFR event or Java stack frame |

A thread in `WAITING` for 100 ms does not mean it **burned 100 ms of CPU**. A concurrent GC phase lasting 100 ms does not mean the JVM **paused for 100 ms**. A 5 ms GC pause near a 400 ms request p99 is insufficient to conclude GC is the culprit.

### 11.2. Statistical Windows and Sampling

- Do not take **1–2 dumps** to extrapolate across hours; capture multiple points during an incident.
- JFR `ExecutionSample` is sampling; do not calculate "method sampled 20 times = 20 ms" without considering sampling period and missing events.
- JFR event thresholds cause short waits **not to be recorded**; "0 events" only means **0 events met the recording criteria**.
- Percentiles of a few dozen GC/lock events are **unstable**; report **count, window, min/max, p50/p95/p99**, and thresholds.
- During A/B tests, hold **JDK build, GC, `-Xmx`, virtual-thread scheduling config, CPU/cgroup quota, load level, and JFR/Xlog settings** constant.
- Separate **warmup/JIT compilation/CDS startup** from steady state when tuning service throughput.
- Track **actual completed rps, error rate, request p95/p99, CPU, and memory**; never optimize technical counters as the end goal instead of user-facing metrics.

### 11.3. Watch Out for Differences Between JDK 24 and JDK 27

| Area | Key point to remember |
| --- | --- |
| **Virtual threads** | JDK 24 introduced JEP 491; pinning interpretation differs from JDK 21–23 |
| **Thread dumps** | `Thread.dump_to_file` supports JSON/vthreads; check schema/options via `jcmd help` for the exact release |
| **JFR events** | Event names, settings, and thresholds may vary by JDK/vendor; verify with `jfr metadata`/`JFR.check verbose` |
| **JDK 24 → 25 → 27** | GC/JIT/runtime image/AOT/compact object headers can alter behavior; do not attribute every delta to one API |
| **Unified logging** | `-Xlog` is the supported mechanism; check `java -Xlog:help` for tag sets/levels |
| **Production choice** | Non-LTS JDK 24 is no longer suitable for new production; JDK 25 LTS/supported JDKs are better suited |

Do not rely on `-XX:+PrintGCDetails` or legacy GC parsers as a foundation; do not use `Thread.getAllStackTraces()` to conclude the JVM has "few virtual threads," since the legacy API does not cover unmounted vthreads.

## 12. Safety and Overhead When Capturing Production Evidence

Runtime diagnostics can affect performance or expose sensitive data.

### 12.1. Intervention Impact Tiers

| Operation | Typical impact level | Warning |
| --- | --- | --- |
| `jcmd VM.version`, `JFR.check`, `VM.log list` | Low | Still requires attach permissions and auditing |
| `jcmd Thread.print` | Depends on thread count, lock flags | May briefly pause/impact the application |
| `Thread.dump_to_file` | Medium; scales with thread count | Very large JSON on JVMs with many virtual threads |
| `JFR.start settings=default` | Generally low with default settings | Disk retention; stacks/metadata may be sensitive |
| `JFR.start settings=profile` | Higher than `default`, should be time-bounded | Event/sampling volume may impact workload |
| `-Xlog:gc*,safepoint` | Usually fine for testing/observability with rotation | Log volume and parsing overhead |
| `-Xlog:all=trace` | Can be very high | Never use as first choice in production |
| `GC.class_histogram` / `GC.heap_dump` | **Can be very high**, including GC and pauses | Use only for heap investigations after risk assessment |
| `JFR.dump path-to-gc-roots=true` | May cause pauses | Do not enable by default during latency-sensitive incidents |

**Do not repeatedly run heap dumps** for p99 incidents without evidence of a memory leak. Heap dumps can contain customer data, tokens, PII, and secrets.

### 12.2. Permissions and Sensitive Data

Thread stack traces, JFR events, and JVM logs can expose **endpoint names, file paths, class names, hostnames, JDBC URLs, configs, thread names, or arguments containing sensitive data**. You should:

- Collect only on systems/processes where you have operational authorization; never bypass attach security.
- Write files to volumes restricted to the diagnostics group, with bounded retention and appropriate encryption.
- Use artifact names with PID/time/deployment ID, without access tokens.
- Never upload `.jfr`, stack dumps, or VM logs directly to public trackers/CI artifacts.
- Follow a **redaction** procedure before sharing and delete data on schedule.
- When container disk is tight, use **rotation + maxsize** to avoid filling the volume.
- Verify clocks/IDs are consistent to avoid miscorrelating data across different pods.

## 13. 10-Minute Runbook When p99 Spikes Suddenly

**Goal:** gather enough evidence **before restarting or changing JVM flags**, without making the incident worse.

| Relative mark | Action | Evidence |
| --- | --- | --- |
| **T0** | Confirm real failure: p95/p99, rps, errors, CPU, RSS/cgroup, DB/network | Incident window + deployment |
| **T0+1m** | Identify PID/JDK/GC/flags and align clocks | `VM.version`, `VM.command_line` |
| **T0+2m** | `Thread.print -l` + JSON dump #1 | Snapshot #1 |
| **T0+3m** | 1–2 more JSON dumps, prioritizing peak | Snapshot #2/#3 |
| **T0+4m** | `JFR.check` then `JFR.dump`, or 2-minute `JFR.start` if none active | `incident.jfr` |
| **T0+5m** | Collect `-Xlog` GC/safepoint and JVM logs (including rotated files) | VM timeline |
| **T0+7m** | Inspect JFR monitor/park/CPU/I/O/GC, correlate app spans | Hypothesis table |
| **T0+9m** | Choose lowest-risk intervention, archive artifacts/decisions | Action plan and rollback |

This is an **illustrative schedule**, not a rigid mandate or guarantee that everything completes in exactly 10 minutes. If the system risks data loss or OOM, prioritize protecting the service and capturing low-cost evidence.

### Questions to Close an Incident with Evidence

1. **In which specific time window** did which metric breach its SLO?
2. Which thread stacks repeated, and are there corresponding **owners/waiters**?
3. Which JFR events recorded **durations and threads** matching those stacks?
4. Did GC/safepoint logs show pauses **large enough** to explain the spike?
5. Are there **CPU throttling, DB/network latency, or queue backlogs** supporting another hypothesis?
6. Was the fix A/B tested on the **same JDK and workload** and verified to improve SLOs?
7. Going forward, what low-overhead evidence should stay enabled so recurring incidents are not missed?

## 14. Operational Errors and How to Fix Them

| Observed error | Reasonable cause | Resolution |
| --- | --- | --- |
| `jcmd -l` does not list JVM | Container PID namespace, permissions, service user, or JVM exited | Check in matching namespace/user, inspect `ps`/orchestrator |
| `jcmd <PID> ...` reports attach failed | JVM disallows attach, missing permissions, dead process | Do not bypass; verify policy and startup recording options |
| `Thread.print` "misses" virtual threads | Shows only platform and mounted virtual threads | Use `Thread.dump_to_file -format=json` |
| `Thread.dump_to_file -format=text` rejected | JDK 27 `jcmd` manual specifies `plain/json` | Use `plain` or `json` per `jcmd help` |
| JSON dump does not detect deadlock | This dump **does not perform automatic deadlock detection** | Analyze owner/wait cycles and gather additional evidence |
| Dump file not created | Container path differs from host, permissions, file exists | Choose target-JVM-writable path, new name, or controlled `-overwrite` |
| `JFR.check` shows no recording | Not started or recording already ended | Start recording if allowed; check saved file |
| `jfr print --events ...` empty | Event disabled, threshold, window, or no activity | `JFR.check verbose`, `jfr metadata`, custom `.jfc` |
| `jfr view` rejects view name | View availability varies by JDK | Use `jfr view types <file>` or `jfr --help view` |
| `-Xlog` rejects tag | Tag unavailable on target JVM or invalid combination | `java -Xlog:help`, choose valid tags |
| GC log shows only some GC phases | Used `gc=info` without wildcard | Use `gc*=info` and check level |
| No JFR `VirtualThreadPinned` seen | No pin above threshold or event disabled | Do not assume all synchronized blocks pin; check JEP 491 and event settings |
| JFR records full GC cycle 300ms, log pause 3ms | Concurrent GC accounts for most of the cycle | Do not treat 300ms as STW; inspect GCPhasePause and CPU |
| High CPU yet thread dumps mostly WAITING | Sampling missed hot threads, native/JIT/GC workers, cgroup | Take more dumps, JFR CPU samples, and OS counters |
| JFR dashboard p99 differs from HTTP p99 | Measuring GC/lock events, not request latency | Use traces/load tests matching request distribution |
| Log/JFR files too large | `debug/trace` or excessive virtual-thread lifecycle events | Bound `maxsize/rotation/threshold`, enable only needed events |

## 15. Checklist for Operational Procedures

- [ ] Select an **actively maintained JDK/vendor/build**; record alongside app version, GC, JVM flags, and OS/container limits.
- [ ] Identify **actual PID, process start time, timezone, and incident window**.
- [ ] Capture at least a few **thread dumps** while symptoms occur (considering overhead).
- [ ] Use `Thread.dump_to_file -format=json` when virtual thread coverage is needed; do not treat it as an atomic/STW snapshot.
- [ ] Supplement with `Thread.print -l` when platform and mounted virtual thread stacks/locks are needed.
- [ ] Maintain a **`default` JFR recording** fitting storage limits; use time-bounded `profile` when more events are needed.
- [ ] Run `JFR.dump` during incidents; know `dumponexit` may not run if the process is killed.
- [ ] Check `JFR.check verbose` / `jfr metadata` before concluding an event is absent.
- [ ] Filter JFR by CPU/monitor/park/I/O/GC and **calculate durations only with proper semantics**.
- [ ] Enable `-Xlog:gc*=info,safepoint=info` with timestamps, PID, and rotation; avoid legacy GC flags as primary guidance.
- [ ] Use `java -Xlog:help` to confirm tags; use `VM.log` for runtime investigation when appropriate.
- [ ] Avoid confusing **concurrent GC wall time** with **STW pauses** or thread waiting time with CPU time.
- [ ] Do not blame GC/locks/virtual-thread pinning from **a single** log line or dump.
- [ ] On **JDK 24+**, understand `synchronized` no longer pins under the old JDK 21–23 model; inspect native/VM frames if `VirtualThreadPinned` appears.
- [ ] Correlate with request traces/p99, actual rps/errors, OS CPU, DB/network, RSS/cgroup, and queue metrics.
- [ ] In systems with many virtual threads, watch scheduler/pollers without treating large thread counts as errors.
- [ ] Control **collection permissions, sensitive data, log rotation, JFR retention, and artifact deletion**.
- [ ] A/B test with the same JDK, workload, heap, CPU quota, and JFR/Xlog settings across enough runs before rolling out fixes.
- [ ] Document conclusions with **corroborating evidence and falsified hypotheses**, not a single flame graph screenshot.

## 16. Review Questions

**1. Why take multiple thread dumps?** A single dump is only an instant. If the same stack/lock wait repeats and JFR records corresponding durations, the bottleneck hypothesis is much stronger.

**2. Are `Thread.print` and `Thread.dump_to_file` the same?** No. `Thread.print` is a HotSpot dump mainly for platform and mounted vthreads; `dump_to_file` can record all virtual threads, but is a non-STW snapshot and performs no automatic deadlock detection.

**3. Seeing 10,000 virtual threads `WAITING`, is the JVM definitely hung?** No. Many virtual threads wait on I/O/queues by design; check request backlog, scheduler, downstream, and throughput.

**4. Why does JFR `GarbageCollection duration=200ms` not mean the JVM paused for 200ms?** The collector may have concurrent phases; only corresponding STW `GCPhasePause` events contribute to application pause time.

**5. Does `ExecutionSample` appearing in the same method 100 times prove it used 100ms of CPU?** No. Samples are statistical data depending on sampling rate/conditions; correlate with CPU counters.

**6. Why did Java 24 change how virtual-thread pinning is investigated?** JEP 491 eliminated ordinary pinning when blocking inside `synchronized`; native/VM frames can still pin, so inspect the actual `pinnedReason`.

**7. Does seeing no `JavaMonitorEnter` in JFR mean there is no monitor contention?** Not necessarily. The event could be disabled or durations below threshold; check settings and thread dumps.

**8. When `jcmd Thread.dump_to_file -format=text` is rejected on JDK 27, what should you do?** Use `-format=plain` or `-format=json` according to `jcmd <PID> help Thread.dump_to_file` on the target JVM.

**9. Why does `-Xlog:gc` differ from `-Xlog:gc*`?** `gc*` matches tag combinations containing `gc`, whereas without the wildcard it may match only the exact `gc` tag set.

**10. Should `-Xlog:all=trace` be left enabled continuously in production?** No. Data volume and overhead are very high; narrow tags/levels and configure rotation.

**11. Why is a 3ms GC pause right before a 600ms request insufficient to blame GC?** There is a huge duration mismatch and lock/DB/CPU bottlenecks may exist; inspect JFR/traces/dumps for the true cause.

**12. Which evidence must be protected as sensitive data?** Thread dumps, JFR, VM logs, and heap dumps: they can contain hostnames, paths, request contexts, argument values, or secrets; restrict permissions and retention.

## 17. Applicable Official Documentation

1. [Oracle JDK 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): JFR, thread analysis, JDK Mission Control, and runtime diagnostics.
2. [Oracle JDK 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `Thread.print`, `Thread.dump_to_file`, `Thread.vthread_scheduler/pollers`, `JFR.start/check/dump/stop`, `VM.log`.
3. [Oracle JDK 27 — The jfr Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html): `summary`, `print`, `view`, `metadata`, and JSON export.
4. [Oracle JDK 27 — Virtual Threads, Debugging](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): non-STW virtual-thread dumps, JFR pinned/submission events, scheduler/pollers.
5. [Oracle JDK 24 — Virtual Threads, Debugging](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): baseline behavior and tools introduced in Java 24.
6. [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): `synchronized` pinning changes since JDK 24.
7. [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): official virtual threads foundation since JDK 21.
8. [Oracle JDK 27 — The java Command, Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xlog` syntax, tags/levels, decorators, rotation, and legacy flag mapping.
9. [Oracle JDK 27 — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html): `default.jfc`/`profile.jfc` and overhead impact.
10. [Oracle JDK 27 — JFR API Programmer's Guide](https://docs.oracle.com/en/java/javase/27/jfapi/): JFR settings/event recording, streaming, and creating custom recording configurations.
11. [Oracle JDK 27 — Troubleshoot Process Hangs and Loops](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshoot-process-hangs-and-loops.html): process/thread dump and loop analysis.
12. [Oracle JDK 27 — JFR Events Documentation](https://docs.oracle.com/en/java/javase/27/troubleshoot/flight-recorder.html): profiling/GC/I/O events and checking recording settings.

> **Remember:** **Thread dumps answer "where is it?", JFR answers "what happened, when, and for how long?", and unified logging answers "what was the JVM doing?".** Correlate all three via process identity and timestamps alongside request metrics, then use **converging evidence** to locate CPU, lock, I/O, GC, or virtual-thread scheduling bottlenecks. On **JDK 24–27**, use modern `jcmd`, JFR, and `-Xlog`; do not copy pre-JEP 491 pinning conclusions unchanged, do not mistake concurrent GC for STW pauses, and do not turn a single snapshot into a causal conclusion.
