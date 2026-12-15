# Reading JFR Pinning Events and Diagnostic Changes to `jdk.tracePinnedThreads`

## 1. Objectives and current technical status

After this lesson, you will be able to:

1. Explain **carrier threads**, *mount/unmount*, and **pinning** of virtual threads; understand why prolonged pinning can reduce concurrency capacity.
2. Distinguish the **legacy detection approach via `-Djdk.tracePinnedThreads`** from **current diagnostics using Java Flight Recorder (JFR)** on JDK 24 and later.
3. Record a `.jfr` file using `java -XX:StartFlightRecording` or `jcmd`, filter `jdk.VirtualThreadPinned`, and read key fields.
4. Distinguish **monitor contention**, **I/O waiting**, **actual pinning**, and **missing events due to JFR thresholds**, avoiding mechanical edits to `synchronized`.
5. Read JFR programmatically in Java via the `jdk.jfr.consumer` API and build a testing workflow when upgrading JDKs.

> **Knowledge valid as of November 2026:** Virtual threads have been a standard feature since **Java 21 (JEP 444)**. **Java 24 (JEP 491 — Synchronize Virtual Threads without Pinning)** improved virtual thread waiting inside `synchronized`/`Object.wait()` so carriers can be released; no preview flag is needed. From Java 24 onward, the system property **`-Djdk.tracePinnedThreads=full|short` was removed from the diagnostic mechanism**; do not use that property to find pinning. Instead, use **JFR `jdk.VirtualThreadPinned`**, which remains Oracle's guidance on JDK 25/26/27. JDK 24 is non-LTS and past its normal update cycle; for new projects, choose a vendor-supported JDK such as JDK 25 LTS.

This lesson belongs to the **Virtual threads and synchronized** chapter of the `JAVA_VERSION_JAVA24` module. When exploring Java 24 capabilities such as Stream Gatherers, the Class-File API, AOT, or post-quantum cryptography, it is necessary to accurately assess application concurrency limits; however, JFR and JEP 491 are observation/optimization mechanisms for **virtual threads**, not affecting the correctness of those other APIs directly.

## 2. Properly understanding pinning, carriers, and JEP 491's change

A virtual thread still runs on a **platform thread** temporarily assigned by the Java scheduler, called a **carrier**. During a JDK-supported I/O wait, a virtual thread can **unmount** from its carrier so the carrier serves another virtual thread.

```text
Unmount-capable waiting scenario:

Virtual thread A --mount--> Carrier-1 --run Java-->
         |                                     |
         +--- invoke waiting operation --------+
         |                   unmount A; Carrier-1 free
         v
      A waits          Carrier-1 --> Virtual thread B

When A can resume, the scheduler puts A onto a suitable carrier.
```

If a virtual thread **is pinned** during a potentially blocking operation, the JVM cannot detach that virtual thread from its carrier. The carrier must wait along with it; available carrier count decreases. Pinning itself **does not make a program incorrect**. Performance problems arise when events occur **frequently, last long, or hold many carriers concurrently**, especially under high I/O load.

### Before and after Java 24

| Situation | JDK 21–23 | JDK 24+ after JEP 491 |
|---|---|---|
| `Thread.sleep`/I/O can unmount when unobstructed | Yes | Yes |
| Virtual thread calls blocking operation inside pure-Java `synchronized` | Usually **pins carrier** | **No longer pins solely for holding monitor**; can still unmount |
| Virtual thread waits to enter `synchronized` held by another thread | May hold carrier | JDK can unmount instead of holding carrier |
| `Object.wait()` in normal Java execution | Had limitations/did not unmount as desired | Supports unmounting and proper monitor restoration |
| Active **native frame, JNI, foreign function**, or certain **VM frames** when blocking | May pin | **May still pin** |
| Certain **class initialization** or internal JVM wait situations | May pin | **May still pin** |
| `-Djdk.tracePinnedThreads=full|short` | Printed stack traces for some pinning cases | **No longer a supported diagnostic tool** |
| `jdk.VirtualThreadPinned` in JFR | Present | **Still present**, set of causes changed |

JEP 491's biggest change is to the **monitor** mechanism. Thus, old advice like “if you see `synchronized`, replace it with `ReentrantLock` to avoid pinning” **is no longer valid as a general rule on JDK 24+**. Synchronization tools should still be chosen based on correctness, maintainability, lock scope, and real contention.

Nor should you conclude that **nowhere using `Object.wait` or `synchronized` can ever emit an event**: if a native/VM frame prevents unmounting at the blocking point, a pinning event can still appear, with the cause being the **native/VM frame**, not merely the `synchronized` syntax.

## 3. Why did `jdk.tracePinnedThreads` become obsolete?

In **Java 21–23** guides, two options were previously used:

```text
-Djdk.tracePinnedThreads=full
-Djdk.tracePinnedThreads=short
```

In those older releases, they made the JVM print stack traces to stderr when a virtual thread blocked while pinned; `full` was more verbose than `short`. That capability primarily helped find pre-JEP 491 monitor-related pinning, and did not cleanly cover all possible pinning cases.

**Starting in JDK 24, JEP 491 removed this diagnostic mechanism.** Passing `-D...` may still be accepted by the JVM as an **arbitrary system property**, yet it **does not re-enable the old stack-trace output**. Therefore, silence on stderr when passing that property on JDK 24/25/26 **does not prove** the program has no pinning.

| Problem to solve | Before Java 24 | Java 24+ and current releases |
|---|---|---|
| Finding pinning and stack traces | `-Djdk.tracePinnedThreads=full|short`, JFR | **JFR `jdk.VirtualThreadPinned`**, JDK Mission Control, Java JFR consumer API |
| Controlling how long an event must last to be stored | Hard to tune with old property | Adjust JFR **threshold**, typically **20 ms** by default |
| Knowing where it blocked, why, and which carrier | Old stack traces were limited | JFR fields such as `blockingOperation`, `pinnedReason`, `carrierThread`, `eventThread`, `stackTrace` |
| Inspecting waiting virtual threads | Thread dumps or other tools | `jcmd <PID> Thread.dump_to_file -format=json ...` combined with JFR |
| Long-term analysis and filtering across runs | Plain stderr text hard to aggregate | `.jfr` files, `jfr summary`, `jfr print`, or analysis tools |

**Version boundary to remember:** if investigating a system pinned to **JDK 21/23**, older docs still accurately describe **that JDK's** behavior. In new programs running JDK 24+, follow current guidance instead of copying pinning workarounds verbatim from pre-JEP 491 systems.

## 4. What does JFR record when a virtual thread is actually pinned?

JFR is the diagnostic event-recording system built into the JDK. The **`jdk.VirtualThreadPinned`** event is recorded when a virtual thread is **actually held on a carrier** for longer than the configured threshold. On standard Oracle JDK 24+ configurations it is usually **enabled**, with a default **20 ms** threshold.

Fields to read:

| Field | Meaning and usage |
|---|---|
| `startTime` | Event start timestamp; correlate with latency, request IDs, service logs/traces. |
| `duration` | Duration pinned/blocked per the event; **not** total request completion time or CPU time. |
| `eventThread` | Virtual thread encountering the event; ID is more useful than name if the virtual thread is unnamed. |
| `carrierThread` | Platform thread held while pinned; helps assess impact on the carrier pool. |
| `blockingOperation` | Method/kind of waiting operation, e.g. `LockSupport.park`, `Object.wait`, `Contended monitor enter`. |
| `pinnedReason` | Reason unmounting was impossible, e.g. native/VM frame or waiting on class initialization. |
| `stackTrace` | Associated stack trace, used to locate application code and library call paths. |

**Version note:** extended fields `blockingOperation`, `pinnedReason`, and `carrierThread` appear in events on modern post-JEP 491 JDKs. When building tools reading multiple JFR versions (including JDK 21–23), inspect actual schemas via `jfr metadata` and check field presence before accessing; do not assume every JDK release has an identical field set.

Simplified structural example of an event for reading field meaning (illustrative only; **not** output generated from a code example below):

```text
jdk.VirtualThreadPinned {
    duration = 72.3 ms
    blockingOperation = "LockSupport.park"
    pinnedReason = "Native or VM frame on stack"
    carrierThread = "ForkJoinPool-1-worker-2" (...)
    eventThread = "request-42" (..., virtual)
    stackTrace = [
        ...
        app.SomeWorker.blockingCall(...) ...
    ]
}
```

Here, `pinnedReason` indicates the **reason unmounting failed**, while `blockingOperation` indicates **what it was waiting on**. From the stack trace, trace back to application/library code and inspect frequency and duration. **Do not conclude that `LockSupport.park` or `Object.wait` itself always causes pinning**: the same operation unmounts normally when no native/VM frame blocks it.

Other helpful event types when analyzing:

- `jdk.VirtualThreadStart` / `jdk.VirtualThreadEnd`: track virtual thread lifecycle, **usually disabled by default** to limit overhead.
- `jdk.VirtualThreadSubmitFailed`: reflects submit/unpark failures, usually **enabled by default**; it **does not mean a thread was pinned**.
- `jdk.JavaMonitorEnter` / `jdk.JavaMonitorWait`: help observe monitor contention/waits; distinguish **waiting on a monitor** from **carrier pinning**.
- `jdk.SocketRead`, `jdk.ThreadSleep`, `jdk.ThreadPark`: provide blocking context without necessarily meaning pinning.

## 5. Capturing JFR at application startup

First verify the tools belong to the right JDK:

```bash
java --version
javac --version
jfr --help
```

Use **JDK 24+** to capture and analyze under JEP 491 semantics. For a compiled application named `App`:

```bash
java -XX:StartFlightRecording=filename=pinning.jfr,settings=profile,dumponexit=true App
```

Or with a runnable JAR:

```bash
java -XX:StartFlightRecording=filename=pinning.jfr,settings=profile,dumponexit=true -jar app.jar
```

`settings=profile` selects the JFR profile for performance recording; `filename` specifies the output file and `dumponexit=true` requests writing when the JVM stops. JFR files can contain stack traces and information about class names, threads, paths, or application metadata, so manage read permissions and retention like any diagnostic artifact.

Once the JVM exits and `pinning.jfr` is created, view a summary and filter events:

```bash
jfr summary pinning.jfr
jfr print --events jdk.VirtualThreadPinned pinning.jfr
jfr print --events jdk.VirtualThreadPinned --stack-depth 30 pinning.jfr
```

Depending on your goal, open the same file in **JDK Mission Control (JMC)** to inspect timelines, thread views, and call stacks, or export JSON for analysis:

```bash
jfr print --json --events jdk.VirtualThreadPinned pinning.jfr
```

**Seeing no `jdk.VirtualThreadPinned` events is not automatically an error:** the application may not be pinning at all, no occurrence may have exceeded the threshold, the workload may not hit pinning code, or the event may be disabled by JFR config. Verify capture duration, thresholds, and test load before concluding.

## 6. Capturing JFR on a running JVM using jcmd

If the application is already running without JFR enabled from startup:

```bash
jcmd -l
```

Identify the PID of the right Java process. **Replace `<PID>`** with the real number in the following commands:

```bash
jcmd <PID> JFR.start name=VirtualPinning settings=profile duration=60s filename=pinning.jfr
jcmd <PID> JFR.check
```

After 60 seconds elapse and the file is written:

```bash
jfr summary pinning.jfr
jfr print --events jdk.VirtualThreadPinned --stack-depth 30 pinning.jfr
```

If you need to record for an arbitrary interval, start a recording without `duration`, let the application keep running, and dump manually:

```bash
jcmd <PID> JFR.start name=OnDemand settings=profile
jcmd <PID> JFR.dump name=OnDemand filename=pinning-on-demand.jfr
jcmd <PID> JFR.stop name=OnDemand
```

The `JFR.dump` and `JFR.stop` commands above must run **after the target workload has executed**, without needing a long sleep command in the terminal. `jcmd` requires appropriate access/attach permissions to the target JVM; in containers or attach-restricted environments, choose **starting the JVM with JFR** instead of assuming `jcmd` always works.

To supplement with a snapshot of thread states:

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Thread dumps are useful for checking what state threads are in, yet **do not replace** JFR recording pinning over time. Thread dump data is a point-in-time snapshot; very short-lived virtual threads may have vanished before capture.

## 7. Lowering the threshold in a diagnostic session when needed

By default, `jdk.VirtualThreadPinned` is only recorded if duration exceeds the threshold, typically 20 ms. To catch shorter events during a controlled test, generate a custom `.jfc` file using the JDK tool:

```bash
jfr configure --output pinning-1ms.jfc jdk.VirtualThreadPinned#enabled=true jdk.VirtualThreadPinned#stackTrace=true jdk.VirtualThreadPinned#threshold=1ms
```

Then run:

```bash
java -XX:StartFlightRecording=filename=pinning-1ms.jfr,settings=pinning-1ms.jfc,dumponexit=true App
jfr print --events jdk.VirtualThreadPinned pinning-1ms.jfr
```

**Why not always set 0–1 ms?** Lower thresholds increase event/stack-trace volume, which can affect recording size and diagnostic overhead. Only adjust for test environments or targeted investigations. Keep `enabled=true`, `stackTrace=true`, and verify **which configuration file the JVM actually uses**.

If you need to verify the JFR schema in a recording:

```bash
jfr metadata --events jdk.VirtualThreadPinned pinning-1ms.jfr
```

Metadata output shows field names and types; this is also useful when comparing files from JDK 21/23 against JDK 24+.

## 8. Practice: waiting inside synchronized on JDK 24+

The following experiment simulates several virtual threads accessing one monitor. In **JDK 21–23**, long waits **inside `synchronized`** could hold carriers under the legacy limitation. On **JDK 24+**, holding a monitor like this **is no longer an inherent cause of pinning**.

Create `MonitorDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class MonitorDemo {
    private static final Object LOCK = new Object();

    static void callUnderLock() {
        synchronized (LOCK) {
            try {
                Thread.sleep(120);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted", e);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        List<Future<?>> tasks = new ArrayList<>();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 8; i++) {
                tasks.add(executor.submit(MonitorDemo::callUnderLock));
            }
            for (Future<?> task : tasks) {
                task.get();
            }
        }

        System.out.println("Completed on JDK " + Runtime.version());
    }
}
```

Compile with JDK 24:

```bash
javac MonitorDemo.java
java -XX:StartFlightRecording=filename=monitor.jfr,settings=profile,dumponexit=true MonitorDemo
jfr print --events jdk.VirtualThreadPinned monitor.jfr
```

**Expected:** the program prints `Completed...`; on JDK 24+, sleeping inside the monitor **does not inherently emit `jdk.VirtualThreadPinned` due to the monitor**, even though threads still **wait for one another due to mutual exclusion**. Seeing no pinned events is a **reasonable** outcome, not a missing feature.

This experiment **does not guarantee producing a real pinning event**: observing remaining pinning requires a workload passing through a **native/foreign frame** or a pinnable VM condition such as waiting on class initialization. Do not add JNI/FFM just to “force” the lesson to emit an event, unless you have an isolated test environment and understand the conditions.

**Two signals to distinguish:** if `jfr print` shows no pinned events while `jdk.JavaMonitorEnter` appears with large wait times, the application may be **experiencing lock contention** without pinning. The fix then is shrinking lock scope, reducing shared state, or adjusting workload—**not merely** switching from `synchronized` to `ReentrantLock`.

## 9. Reading JFR files in Java: structured event filtering

For monitoring pipelines or multi-JDK comparison suites, you can read JFR using **`jdk.jfr.consumer.RecordingFile`**, a public API available prior to JDK 24. The following example reads **event by event** (without loading the entire file at once) and checks for the presence of fields added across versions.

Create `PinningReport.java`:

```java
import java.io.IOException;
import java.nio.file.Path;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedThread;
import jdk.jfr.consumer.RecordingFile;

public class PinningReport {

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("Usage: java PinningReport <file.jfr>");
            return;
        }

        long count = 0;
        double totalMillis = 0.0;

        try (RecordingFile file = new RecordingFile(Path.of(args[0]))) {
            while (file.hasMoreEvents()) {
                RecordedEvent event = file.readEvent();
                if (!"jdk.VirtualThreadPinned".equals(
                        event.getEventType().getName())) {
                    continue;
                }

                count++;
                double millis = event.getDuration().toNanos() / 1_000_000.0;
                totalMillis += millis;

                String operation = event.hasField("blockingOperation")
                        ? event.getString("blockingOperation") : "(not available)";
                String reason = event.hasField("pinnedReason")
                        ? event.getString("pinnedReason") : "(not available)";

                RecordedThread carrier = event.hasField("carrierThread")
                        ? event.getThread("carrierThread") : null;
                String carrierName = carrier == null
                        ? "(unknown)" : carrier.getJavaName();

                System.out.printf(
                        "at=%s duration=%.2fms operation=%s reason=%s carrier=%s%n",
                        event.getStartTime(), millis,
                        operation, reason, carrierName);
            }
        }

        System.out.printf("Pinned events=%d; total recorded duration=%.2fms%n",
                count, totalMillis);
    }
}
```

Compile/run:

```bash
javac PinningReport.java
java PinningReport pinning.jfr
```

Because it uses `RecordedObject`'s `hasField`, `getString`, and `getThread` methods, the program does not assume every JFR file has `carrierThread` and `pinnedReason`. However, `totalMillis` is the **sum of durations of recorded events**, not an exact measure of total lost application wall time; multiple events can overlap across carriers. For statistical analysis, group by `blockingOperation`, `pinnedReason`, carrier ID, and stack trace, then correlate with load/throughput.

When needing deeper stack traces, use `jfr print --stack-depth 30`. To compute statistics and plot trends, export JSON with `jfr print --json` or use the JFR consumer API directly to filter by time, event type, and call site.

## 10. Workflow for diagnosing remaining pinning on modern Java

**Step 1 — Verify JDK and workload:** check `java --version` of the actual process, including container images/CI/servers. Verify that the test workload adequately represents I/O and concurrency, since not every code path causes pinning.

**Step 2 — Capture JFR:** use `profile` or an appropriate `.jfc` config, starting recording **before** the problematic period. Check the generated JFR file, enabled events, and suitable thresholds.

**Step 3 — Read `jdk.VirtualThreadPinned`:** prioritize `duration`, `pinnedReason`, `blockingOperation`, `carrierThread`, and stack trace. Locate application and library call sites, distinguishing native/FFM, class initialization, and other JVM conditions.

**Step 4 — Cross-check other signals:** if pinned events are low yet latency stays high, check monitor contention (`jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`), socket I/O, connection pools, rate limits, thread scheduling, GC, CPU, and backends. JEP 491 fixes one source of lost carriers; it **does not remove every throughput bottleneck**.

**Step 5 — Fix only according to the real cause:**

| Signal | Recommended action |
|---|---|
| `pinnedReason` shows native/VM frame | Locate native/FFM library or code calling through native; evaluate non-blocking calls, conditions for returning to Java, or upgrading/switching to a virtual-thread-friendly library. |
| Long wait on class initialization | Audit static initialization, lock holding during init, and I/O/blocking in `<clinit>`; move heavy initialization to controlled startup if appropriate. |
| High `synchronized` contention without pinning | Optimize contention via lock/critical section scope and reduced shared state; do not automatically swap locks solely to avoid pinning. |
| Heavy blocking I/O without pinned events | Virtual threads may be unmounting as designed; measure connection pools, timeouts, backend latency, and waiting task counts. |
| `jdk.VirtualThreadSubmitFailed` appears | Investigate scheduler errors, resource exhaustion, submit pressure; this is **not** proof of pinning. |
| JFR shows only a few brief events | Assess frequency and actual carrier impact; avoid optimization without evidence. |

**Step 6 — Re-verify after changes:** run the same workload and JFR config, comparing duration distributions, occupied carriers, throughput, p95/p99 latency, and CPU. You can monitor the virtual-thread scheduler via tools/JMX on supporting JDKs; do not treat pinned event count alone as a comprehensive system KPI.

## 11. Common confusions and mistakes

| Symptom or claim | Proper understanding / fix |
|---|---|
| “There is `synchronized`, so it definitely pins the carrier.” | **False on Java 24+** for ordinary monitors after JEP 491. Verify with JFR under load. |
| “Passed `-Djdk.tracePinnedThreads=full` and saw no stack trace, so no pinning.” | Old property **no longer works on JDK 24+**. Use JFR. |
| “JFR has no `jdk.VirtualThreadPinned`, so definitely no requests pin.” | Load may be insufficient, recording window wrong, or events below the 20 ms threshold; check `.jfc`, threshold, and workload. |
| “Seeing `jdk.JavaMonitorEnter` means the virtual thread is pinned.” | Monitor contention events and pinning are two separate concepts; check `jdk.VirtualThreadPinned`. |
| “Replacing all `synchronized` with `ReentrantLock` makes Java 24 faster.” | No guarantee; must benchmark and weigh semantics and contention. |
| “`Object.wait` is a pinning cause just like Java 21.” | JEP 491 handles ordinary cases; only certain native/VM frame conditions can still pin. |
| “Seeing `LockSupport.park` in the stack trace is a bug.” | That is a valid waiting operation; inspect `pinnedReason` and the stack portion blocking unmount. |
| “Old and new JFR have identical fields.” | Schemas can evolve. Use `jfr metadata` and `RecordedObject.hasField`. |
| “Sum of event durations equals total latency lost.” | Events can overlap concurrently; correlate with requests/throughput and carrier counts. |
| “Captured JFR yet `jfr print` says file missing.” | File has not been dumped/written after `duration`, wrong `filename`, or wrong path. Use `jcmd ... JFR.check`, dump, and verify location. |

## 12. Hands-on exercises

1. On JDK 24+, run `MonitorDemo` with a JFR recording. Observe that total runtime still approximates the sum of sequential monitor entries yet **monitor-related pinning is no longer the default mechanism**. Explain the difference between contention and pinning.
2. Use `jfr configure` to create two configs with **20 ms** and **1 ms** thresholds. Re-run a realistic workload with native/VM blocking (if available) and compare events; do not expect pinning solely from the `synchronized` demo.
3. Run `jfr summary`, `jfr print --stack-depth 30`, and `jfr metadata` on the same file and explain the role of each tool.
4. Use `PinningReport.java` to read a `.jfr` file. If there are no events, explain why `count=0` is not a program bug.
5. Inspect the structure of `jdk.VirtualThreadPinned` in a JFR file from JDK 21/23 (if available) and one from JDK 24+, comparing `hasField("pinnedReason")` and `hasField("carrierThread")`.
6. With a slow I/O backend, compare `jdk.SocketRead` and `jdk.VirtualThreadPinned`. Why can a long-waiting socket still **not** cause pinning?
7. Evaluate an older article recommending replacing all `synchronized` with `ReentrantLock`. Explain which conditions must be re-verified on Java 24+.

**Completion checklist:**

- [ ] Can distinguish virtual threads, carriers, mount/unmount, and pinned state.
- [ ] Know that Java 24's JEP 491 eliminates **ordinary monitor-related pinning**, while native/VM-related pinning remains.
- [ ] Know that `jdk.tracePinnedThreads` is a **Java 21–23 diagnostic legacy** and no longer a solution on JDK 24+.
- [ ] Can capture a `.jfr` file via startup flags or `jcmd`.
- [ ] Can filter `jdk.VirtualThreadPinned`; understand `duration`, `blockingOperation`, `pinnedReason`, `carrierThread`, `eventThread`, `stackTrace`.
- [ ] Know the typical 20 ms default threshold and how to create custom JFR configurations for investigation.
- [ ] Can distinguish `jdk.JavaMonitorEnter`/`jdk.VirtualThreadSubmitFailed` from pinning events.
- [ ] Can read JFR using the Java consumer API, even when event schemas change.
- [ ] Optimize only after gathering evidence linking pinning to latency, load, and resource limits.

## Official and currently valid references

1. [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — core monitor implementation changes from Java 24 and legacy diagnostics.
2. [Oracle Java 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html) — definition of pinned, JFR events, thresholds, and thread dumps.
3. [Oracle Java 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html) — `jdk.VirtualThreadPinned` example with `blockingOperation`, `pinnedReason`, `carrierThread`; remaining pinning cases.
4. [Oracle Java 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — confirms JFR and diagnostic guidance continue to apply.
5. [Oracle Java 24 — `jfr` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html) — `print`, `summary`, `configure`, `metadata`, `--stack-depth`.
6. [Oracle Java 24 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/24/troubleshoot/diagnostic-tools.html) — `jcmd` and commands controlling JFR on a running JVM.
7. [Oracle Java 24 — `RecordedObject`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedObject.html) — `hasField`, `getString`, `getThread`.
8. [Oracle Java 24 — `RecordingFile`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html) — reading each `RecordedEvent` from a file.
9. [Oracle Java 24 — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — confirms JEP 491 and the status of the runtime improvement.
10. [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444) — foundation of virtual threads standardized in Java 21 for accurate cross-version comparison.
