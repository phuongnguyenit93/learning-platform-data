# Distinguishing GC Pause Time from End-to-End Request Latency (Java 11+)

## 1. Learning Objectives

In Java applications, **GC pause** and **request latency** may both be measured in milliseconds, yet they **do not share the same scope, do not share the same denominator, and are not interchangeable**.

For instance, a service might record a maximum GC pause of just 12 ms during an observation window while p99 HTTP request latency hits 400 ms. There is no contradiction: a request also waits on queues, thread scheduling, databases, networks, downstream services, locks, retries, response transfers, and many other steps.

This lesson belongs to the **Low-Latency GC** track and focuses on the question: *When does GC time actually contribute to user-experienced latency, and how do you prove it?*

After this lesson, you should be able to:
- Distinguish stop-the-world (STW) pauses, concurrent GC, GC cycles, safepoints, and end-to-end latency.
- Know why GC pause histograms differ from request latency histograms; the p99s of two sets cannot be arbitrarily subtracted or added.
- Use Java Flight Recorder (JFR) `jdk.GCPhasePause`, GC logs, and request spans with clear time windows.
- Compute the **union of overlapping intervals** between pauses and requests, avoiding double-counting nested phases.
- Understand that **temporal overlap alone does not prove causal impact**.
- Know that G1's `-XX:MaxGCPauseMillis` is a soft goal, **not a request SLO or hard guarantee**.
- Create and read a real JFR recording in Java 11, verifiable with `javac --release 11`.

The APIs and tools presented remain applicable in modern Java. No deprecated collector settings or legacy commercial unlock flags are used.

## 2. Three Measurements Most Easily Confused

### 2.1. GC Stop-The-World Pause

An **STW GC pause** is an interval during which the JVM suspends affected application threads to perform a GC phase requiring a safepoint. The JVM may record start/end timestamps or durations in events and logs.

With G1, much collection work occurs in pauses that are typically relatively brief; there are also phases running concurrently with the application. **G1 is not a real-time collector**: the pause goal is a target, not an absolute guarantee.

### 2.2. End-to-End Request Latency

Depending on where it is measured, request latency can be:
- **Client-side:** from when the client initiates the request until it receives the complete response per contract; includes network, proxies, server, and transfer.
- **Gateway-side:** from when the gateway receives the request until it finishes sending the response; includes certain queues and proxies.
- **Server-side:** from when a handler or middleware records a timestamp until completion per instrumentation; may **exclude** pre-handler queueing, DNS, TLS, or full client response transfer time.

When reporting p99, always state **where it was measured**. A 20 ms handler span does not contradict a 300 ms client request, because considerable time occurs outside the handler span.

### 2.3. Elapsed Time Differs from CPU Time

**Elapsed/wall-clock time** includes time a thread spends blocked, sleeping, or waiting on the scheduler. **Thread CPU time** reflects only the thread's CPU execution time from a suitable measurement source.

If a custom JFR `Event` calls `begin()`, `Thread.sleep(40)`, and `end()`, the event duration may be ~40 ms while actual thread CPU time is tiny. Nor can GC pauses be inferred solely from CPU samples.

| Quantity | Denominator | What Does It Measure? |
| --- | --- | --- |
| GC pause duration | A pause phase | Duration of the instrumented pause |
| GC cycle duration | A GC cycle | May include both concurrent and STW phases |
| Request latency | A request in a defined scope | Time experienced by the request at the measurement point |
| CPU time | Thread/process | Time actively using CPU |
| Safepoint sync time | A VM/safepoint operation | Time to reach the safepoint, with distinct semantics |
| p99 GC pause | Observed set of GC pauses | Percentile of pause durations |
| p99 request latency | Observed set of requests | Percentile of request durations |

**Bottom line:** GC pause is measured at the **JVM**, while end-to-end request latency is measured at the **business/HTTP flow**. They may be related, but they are not identical.

## 3. A GC Cycle Does Not Mean All Threads Were Stopped

G1 can execute certain operations **concurrently** while application threads keep running. A 250 ms GC cycle **does not mean the JVM was STW for 250 ms**.

When inspecting JFR or logs:
- Pick an appropriate pause event, such as **`jdk.GCPhasePause`**.
- Do not substitute the duration of `jdk.GarbageCollection` if that event spans the entire GC cycle including concurrent work.
- Distinguish subphases that may nest inside a parent pause; summing all durations typically double-counts.
- When inspecting `safepoint` logs, understand that time spent bringing threads to a safepoint differs from the pause inside the safepoint.
- Record the collector and JDK build, because event definitions can vary across JDKs and runtimes.

**Nor should you conclude concurrent GC is “free”.** Concurrent GC threads can contend with the application for CPU and memory bandwidth, slowing requests even without long STW pauses. Low-pause does not automatically mean low-latency.

## 4. Request Latency Has Many Components and Depends on Load

A hypothetical 220 ms request might contain these stages:

```text
0 ms                                                   220 ms
|-----------------------------------------------------------|
 [network] [queue] [handle requests / DB wait] [response]
                     |-------- GC pause ------|
```

This is a **conceptual diagram**, not enough data to simply add step times together. Operations can overlap or run asynchronously across multiple threads or hops.

A request waiting on a database during a 10 ms GC pause **does not necessarily get delayed by a full 10 ms**. If the database has not yet responded when the JVM resumes, the GC pause may not even lie on the request's critical path.

Conversely, a 20 ms pause can interrupt **many concurrent requests at once**, lengthening queues; when load is near processing capacity, the p99 impact can exceed the single pause's duration.

### 4.1. Why Do Queues Matter?

When arrival rate approaches processing capacity:
- A small interruption can push many requests into a queue.
- After the pause, the thread pool may struggle to drain the backlog.
- Timeouts and retries can amplify traffic.
- Concurrent GC work can reduce available capacity during recovery.

Therefore, track **RPS, concurrency, queue depth, thread pool saturation, and CPU throttling** alongside GC pauses.

### 4.2. Why Are Both Client and Server Timings Needed?

A server handler only measures from when execution begins. If a request sits in a load balancer or executor queue for 100 ms before the handler starts, low handler duration can still coexist with high client p99.

Instrument:
- Client total request.
- Gateway queue/upstream processing if present.
- Server request arrival → handler start.
- Handler start → response commit/complete.
- Outbound calls, DB pool acquisition, lock waits, and retries.

These spans help identify **which latency segment was blocked by a GC pause**, rather than staring at a single global p99.

## 5. Time Overlap: A Valid Calculation, Insufficient for Causality

### 5.1. Interval Definition

Use half-open intervals:
- Request window: `[R_start, R_end)`.
- GC pause window: `[P_start, P_end)`.

Intersection length:

```text
overlap(R, P) =
    max(0, min(R_end, P_end) - max(R_start, P_start))
```

To compute the total time a request **overlaps with pause windows**, merge overlapping pause intervals before summing.

### 5.2. Concrete Example

```text
Request:          [100, 220)          120 ms
GC pause A:       [160, 175)           15 ms
GC pause A-child: [168, 172)            4 ms (nested inside A)
GC pause B:       [205, 215)           10 ms
```

A-child lies completely inside A, so do **not** sum 15 + 4 + 10. The union of pause intervals is:

```text
[160,175) UNION [168,172) = [160,175)
[160,175) UNION [205,215) = 2 disjoint intervals

Union overlap = 15 + 10 = 25 ms
Request interval = 220 - 100 = 120 ms
Outside specified pause windows = 120 - 25 = 95 ms
```

**Valid conclusion:** 25 ms is the overlap between the request window and the merged **hypothetical** pause windows.

**Invalid conclusion:** “GC definitely caused exactly 25 ms out of 120 ms,” or “the remaining 95 ms was CPU time unrelated to GC.”

Reasons:
- The request might have been waiting on network, DB, or a future during the overlap.
- The request might have been processed by a different JVM.
- GC might have exerted indirect impact via queueing or concurrent CPU outside STW intervals.
- It is not yet known which thread was paused or at which stage of the request.
- Timestamps might originate from hosts with clock skew.

**Union overlap is an investigative signal, not causal attribution.**

### 5.3. Interval Merging Algorithm

1. Collect pause intervals with timestamps on the **same reliable timeline**.
2. Clip them to the request window.
3. Discard empty intervals.
4. Sort by start time.
5. Merge overlapping intervals.
6. Sum the lengths of the merged intervals.

Do not blindly add `jdk.GCPhasePause` together with every `GCPhasePauseLevel*` event if they represent nested phases; that can count one interval multiple times. Do not mix pauses from different JVMs inside a single local overlap calculation.

## 6. GC Percentiles and Request Percentiles Are Not Interchangeable

Suppose in one minute there are:
- 10 GC pauses, lasting 2–15 ms.
- 15,000 requests, lasting 5–600 ms.

The p99 of 10 pause events and the p99 of 15,000 request events belong to **two different distributions**. Even though both use ms, they **do not share the same denominator**.

Common false conclusions:
- “p99 pause is 10 ms, so p99 request should be 10 ms.”
- “p99 request is 500 ms and max pause is 10 ms, so GC is unrelated.”
- “p99 GC + p99 database + p99 network = p99 request.”

Even for a sum of two components A and B:

```text
Latency = A + B
```

in general **p99(Latency) does not equal p99(A) + p99(B)**. Percentiles are not linearly additive, especially when distributions correlate and components overlap.

To attribute causes:
- Use **per-request spans**, not solely aggregate percentiles.
- Select exact incident time windows.
- Correlate request timelines with GC pause events on the right JVM/hop.
- Check whether requests that did **not overlap** GC were similarly slow.
- Inspect traffic, CPU, queues, and downstream metrics.

## 7. G1 and MaxGCPauseMillis: A Soft Target, Not an SLA

In Java 11, G1 is the default GC choice on common server-class configurations. G1 tries to meet its pause-time goal by adjusting how much work it includes in each collection.

Example of **valid CLI syntax**, not a universal configuration for every application:

```bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=50 -jar app.jar
```

`-XX:MaxGCPauseMillis=50` tells G1 to aim for a **50 ms pause-time goal**. This is a **soft** target; it does not mean:
- Every GC pause is guaranteed under 50 ms.
- HTTP request p99 is guaranteed under 50 ms.
- Lowering the target from 50 to 10 always improves p99.
- The system cannot be slowed by concurrent GC or queueing.

An overly tight target can make GC run more often, spend more CPU, or reduce throughput. Measure throughput, p95/p99, allocation, GC frequency, and memory footprint.

### 7.1. Do Not Tune G1 by Arbitrarily Pinning the Young Generation

G1 dynamically resizes the young generation to pursue its pause goal. Pinning young-generation size with `-Xmn` can disable G1's adaptability, so **do not use it as a general optimization** for low latency.

Start with sensible G1 defaults, sufficient heap headroom, and real data. Change one parameter at a time against a control baseline rather than copying multiple JVM flags from outdated guides or different environments.

### 7.2. Other Collectors May Fit Depending on the JDK—No Absolute Answer

Other latency-oriented collectors can be considered when a **specific JDK/vendor/version** supports them and satisfies production requirements. A collector's availability and maturity in Java 11 can differ markedly from modern JDKs.

Do not take benchmark numbers from a different JDK and apply the configuration verbatim. Always use request-level SLOs and total resource budgets to select a collector, not just a pause histogram.

## 8. Using JFR to Measure GC Pauses on a Real JVM

### 8.1. The `jdk.GCPhasePause` Event

JFR provides the **`jdk.GCPhasePause`** event type to record corresponding GC pause intervals. On Java 11, it can be enabled by name:

```java
recording.enable("jdk.GCPhasePause")
         .withThreshold(Duration.ZERO);
```

This is an **illustrative snippet** inside a method having `Recording recording` and importing `Duration`. Inspect the actual file and metadata to see whether the event was recorded and which fields it carries.

When reading events:

```java
if ("jdk.GCPhasePause".equals(event.getEventType().getName())) {
    Instant begin = event.getStartTime();
    Instant end = event.getEndTime();
    Duration duration = event.getDuration();
    // Identify the exact GC pause and time window before analyzing.
}
```

The snippet assumes `RecordedEvent event` and imports `Instant`/`Duration`. Do not treat a whole-cycle `jdk.GarbageCollection` event as if it were always a single STW pause. Check the actual schema before reading GC ID/name fields.

**A 2-second recording with 0 `GCPhasePause` events does not prove GC never occurs.** There may simply have been no matching GC activity in that window, the event may be disabled, retention may have discarded data, or the dump may have occurred at the wrong time.

### 8.2. Measuring Request Spans on the Same Timeline

Instrument requests at a well-defined scope, such as a handler:

```java
RequestSpan event = new RequestSpan();
event.begin();
try {
    doWork();
} finally {
    event.end();
    if (event.shouldCommit()) {
        event.operationGroup = "catalog";
        event.status = 200;
        event.commit();
    }
}
```

This is an **illustrative snippet**, not standalone: `RequestSpan` and `doWork()` must be defined. In real production code, status/error fields must reflect actual execution outcomes rather than hardcoding HTTP 200. This snippet only illustrates begin/end placement.

To capture **end-to-end client latency**, instrument the client/gateway side as well. Do not expect a server handler span to include pre-handler queueing or network delivery of the response to the client.

### 8.3. Timestamp Pitfalls

- `System.nanoTime()` is suited for **monotonic elapsed durations within the same JVM**; it is not an epoch timestamp across hosts.
- `RecordedEvent.getStartTime()/getEndTime()` returns an `Instant` for comparing events within the same recording.
- Clock skew, timer resolution, and async boundaries make aligning events across multiple hosts imprecise.
- Distributed trace/span context, properly scoped request IDs, and local per-hop durations are required.

Do not report microsecond-accurate pause overlap numbers if the data relies on unsynchronized timestamps across multiple machines.

## 9. GC Logs and Safepoint Logs Aid Correlation

In Java 11, **unified logging `-Xlog`** provides GC and safepoint diagnostics:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
```

The syntax has been verified on an available JVM. `gc.log` is just an example path, requiring appropriate permissions and retention. Do not enable overly verbose logging in production without budget.

Distinguish among:
- GC STW phase duration.
- GC cycle duration (which may include concurrent phases).
- Synchronization time to reach a safepoint.
- Time spent by the JVM inside the safepoint.
- Log lines describing subphases or concurrent work.

**Do not sum all GC + safepoint + phase durations** to report “total request delay”, since intervals can overlap/nest or measure distinct concepts.

### 9.1. `jcmd` and the `jfr` Tool

Examples for a JVM you are authorized to manage:

```bash
jcmd -l
jcmd <PID> help JFR.start
jcmd <PID> JFR.start name=gc-window settings=profile disk=true maxage=10m maxsize=128m dumponexit=false
jcmd <PID> JFR.check
jcmd <PID> JFR.dump name=gc-window filename=/secure/jfr/gc-window.jfr
jcmd <PID> JFR.stop name=gc-window
jfr summary /secure/jfr/gc-window.jfr
jfr print --events jdk.GCPhasePause /secure/jfr/gc-window.jfr
```

`<PID>` and `/secure/jfr` are placeholders. Target the right process, verify options with `jcmd <PID> help JFR.start`, and use secure paths. The `profile` configuration can add overhead; run it only when genuinely needed.

`.jfr` files can contain stack traces, class names, hosts/paths, and sensitive custom payloads. Enforce ACLs, TTLs, encryption, and approved sharing procedures; never attach raw JFR files to public tickets.

## 10. Complete, Compiled, and Verified Java 11 Program

The self-contained program `GcPauseVsRequestDemo` combines **real JFR** with **mathematical interval simulation**:

1. Creates a recording from `Configuration.getConfiguration("default")`.
2. Enables custom duration event `lesson.RequestSpan` and `jdk.GCPhasePause`.
3. Uses `setToDisk(true)`, repository limits of 5 minutes / 32 MiB, and disables dump-on-exit.
4. Produces two request spans via `Thread.sleep(40)` and `Thread.sleep(20)`. Positive duration reflects elapsed time, **not continuous CPU execution**.
5. Dumps `.jfr`, reads it back with `RecordingFile`, and verifies the two request spans and safe custom schema fields.
6. Reads any `jdk.GCPhasePause` events if present, validating start/end; **a GC is not required to occur during this brief test**.
7. Computes union overlap across three **hypothetical pause windows**, including a nested interval, yielding 25 ms.
8. Deletes the demo file and prints verified stdout.

Note: Numbers `100`, `160`, `220`, etc. are **hypothetical** mathematical data, not measurements of the running JVM. The program does not call `System.gc()` to force collection.

### 10.1. Source Code `GcPauseVsRequestDemo.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import jdk.jfr.Category;
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.StackTrace;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class GcPauseVsRequestDemo {
    @Name("lesson.RequestSpan")
    @Category({"Application", "Latency"})
    @StackTrace(false)
    public static class RequestSpan extends Event {
        public String operationGroup;
        public String phase;
        public int status;
    }

    private static void request(String phase, int sleepMillis)
            throws InterruptedException {
        RequestSpan e = new RequestSpan();
        e.begin();
        Thread.sleep(sleepMillis);
        e.end();
        if (e.shouldCommit()) {
            e.operationGroup = "synthetic-catalog";
            e.phase = phase;
            e.status = 200;
            e.commit();
        }
    }

    // Union of intervals overlapping the request; not a causal estimate.
    private static long unionOverlap(long requestStart, long requestEnd,
            long[][] pauses) {
        long[][] intervals = new long[pauses.length][2];
        for (int i = 0; i < pauses.length; i++) {
            intervals[i] = pauses[i].clone();
        }
        Arrays.sort(intervals, (a, b) -> Long.compare(a[0], b[0]));
        long result = 0;
        long mergedStart = -1;
        long mergedEnd = -1;
        for (long[] pause : intervals) {
            long start = Math.max(requestStart, pause[0]);
            long end = Math.min(requestEnd, pause[1]);
            if (end <= start) {
                continue;
            }
            if (mergedStart < 0) {
                mergedStart = start;
                mergedEnd = end;
            } else if (start > mergedEnd) {
                result += mergedEnd - mergedStart;
                mergedStart = start;
                mergedEnd = end;
            } else {
                mergedEnd = Math.max(mergedEnd, end);
            }
        }
        if (mergedStart >= 0) {
            result += mergedEnd - mergedStart;
        }
        return result;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Give a new temporary .jfr path");
        }
        Path dump = Path.of(args[0]);
        boolean gcPhasePauseEnabled;
        try (Recording recording =
                new Recording(Configuration.getConfiguration("default"))) {
            recording.setToDisk(true);
            recording.setMaxSize(32L * 1024 * 1024);
            recording.setMaxAge(Duration.ofMinutes(5));
            recording.setDumpOnExit(false);
            recording.enable(RequestSpan.class)
                    .withThreshold(Duration.ZERO).withoutStackTrace();
            recording.enable("jdk.GCPhasePause")
                    .withThreshold(Duration.ZERO);
            gcPhasePauseEnabled = "true".equals(
                    recording.getSettings().get("jdk.GCPhasePause#enabled"));
            recording.start();
            request("db-wait", 40);
            request("serialize", 20);
            recording.stop();
            recording.dump(dump);
        }

        int requests = 0;
        int pauses = 0;
        boolean requestDurationsPositive = true;
        boolean safePayload = true;
        boolean requestStacksAbsent = true;
        try (RecordingFile file = new RecordingFile(dump)) {
            while (file.hasMoreEvents()) {
                RecordedEvent event = file.readEvent();
                String name = event.getEventType().getName();
                if ("lesson.RequestSpan".equals(name)) {
                    requests++;
                    requestDurationsPositive &=
                            event.getDuration().toNanos() > 0;
                    safePayload &= "synthetic-catalog".equals(
                            event.getString("operationGroup"));
                    safePayload &= event.getInt("status") == 200;
                    Set<String> fields = new HashSet<>();
                    event.getEventType().getFields()
                            .forEach(f -> fields.add(f.getName()));
                    safePayload &= !fields.contains("authorization");
                    safePayload &= !fields.contains("requestBody");
                    requestStacksAbsent &= event.getStackTrace() == null;
                } else if ("jdk.GCPhasePause".equals(name)) {
                    pauses++;
                    if (event.getEndTime().isBefore(event.getStartTime())) {
                        throw new AssertionError("Invalid GC pause window");
                    }
                }
            }
        }

        long requestMs = 220 - 100;
        long overlapMs = unionOverlap(100, 220, new long[][]{
            {160, 175}, {168, 172}, {205, 215}
        });
        System.out.println("requestSpans=" + requests);
        System.out.println("requestDurationsPositive=" + requestDurationsPositive);
        System.out.println("requestPayloadSafe=" + safePayload);
        System.out.println("requestStacksAbsent=" + requestStacksAbsent);
        System.out.println("gcPhasePauseEnabled=" + gcPhasePauseEnabled);
        System.out.println("hypotheticalRequestMs=" + requestMs);
        System.out.println("hypotheticalPauseWindowOverlapMs=" + overlapMs);
        System.out.println("hypotheticalOutsidePauseWindowsMs=" +
                (requestMs - overlapMs));
        System.out.println("overlapIsCausalityProof=false");
        System.out.println("recordingFileCreated=" + (Files.size(dump) > 0));
        Files.delete(dump);
        System.out.println("demoFileDeleted=" + !Files.exists(dump));
        if (requests != 2 || !requestDurationsPositive
                || !safePayload || !requestStacksAbsent
                || !gcPhasePauseEnabled || requestMs != 120 || overlapMs != 25) {
            throw new AssertionError("Demo validation failed");
        }
        // Pause count in a short recording is non-deterministic.
        if (pauses < 0) {
            throw new AssertionError("Invalid count");
        }
    }
}
```

### 10.2. Compiling and Running

Run inside a test directory using a **new** `sample.jfr` path that does not collide with important files, since the code deletes the file at that path after reading it:

```bash
javac -encoding UTF-8 --release 11 GcPauseVsRequestDemo.java
java GcPauseVsRequestDemo sample.jfr
```

**Verified stdout when compiled with `--release 11` and run on JDK 24:**

```text
requestSpans=2
requestDurationsPositive=true
requestPayloadSafe=true
requestStacksAbsent=true
gcPhasePauseEnabled=true
hypotheticalRequestMs=120
hypotheticalPauseWindowOverlapMs=25
hypotheticalOutsidePauseWindowsMs=95
overlapIsCausalityProof=false
recordingFileCreated=true
demoFileDeleted=true
```

### 10.3. Interpreting Each Result

- `requestSpans=2`: exactly two custom duration events were emitted and read back.
- `requestDurationsPositive=true`: the request spans have positive elapsed duration; since the code uses sleep, duration **does not equal CPU time**.
- `requestPayloadSafe=true`: custom events use a synthetic group, status 200, and the schema lacks the two checked sensitive fields. **Does not prove every built-in event in the file contains no sensitive data.**
- `requestStacksAbsent=true`: stack traces for custom events were disabled by design.
- `gcPhasePauseEnabled=true`: `jdk.GCPhasePause` was enabled in the recording; **does not claim a GC pause was recorded**. If no GC occurs during the very short run, `pauses` can be 0.
- `hypotheticalRequestMs=120`: mathematical request window, not the measured duration of the two custom events.
- `hypotheticalPauseWindowOverlapMs=25`: union of `[160,175)` and `[205,215)`, absorbing nested `[168,172)`.
- `hypotheticalOutsidePauseWindowsMs=95`: time outside the hypothetical pause windows, **not 95 ms of “non-GC CPU”**.
- `overlapIsCausalityProof=false`: measuring overlap does not by itself establish root cause.
- `recordingFileCreated=true`: the `.jfr` file contains data.
- `demoFileDeleted=true`: the test file was removed via `Files.delete`; not a guarantee of secure disk/backup erasure.

This test program does not measure real end-to-end HTTP traffic, run a load test, or compute pause overlap from measured GC events. It **demonstrates two separate steps**: reading real JFR events and verifying the interval-union algorithm on synthetic data.

## 11. Applying the Overlap Algorithm to Production Data

To apply this calculation to real requests:
1. Collect `jdk.GCPhasePause` start/end times on the right JVM instance.
2. Collect server request spans or phase spans with timestamps on the same reliable timeline.
3. If a client request spans multiple services, **separate per hop/JVM**; never use a pause on host A to attribute latency on host B.
4. Exclude nested GC event levels or use the union algorithm to prevent double-counting.
5. Compute union overlap for each request.
6. Check request/trace state during the overlap: running Java code, blocked on a lock, waiting on network, or waiting for a thread?
7. Correlate with p99, queues, CPU quota, downstream latency, retries, and concurrent GC work.
8. State the confidence level of attribution rather than emitting an unqualified “GC cost per request” table.

Across multiple hosts, clock synchronization is a major hazard. `Instant` values from two machines can drift, especially with NTP adjustments, virtualization, and log collection delays. Trace propagation and per-hop local durations are far more reliable than aligning raw timestamps without offset compensation.

### 11.1. Does Zero Overlap Prove GC Was Uninvolved?

No. Concurrent GC work can compete for resources, or an STW pause prior to the request could have built a backlog that queued the request afterward. The overlap model only answers “how much time overlapped these pause windows?”, **not** every cascading effect.

### 11.2. Does Positive Overlap Prove GC Caused the Delay?

No. If the request was waiting on a DB call, the pause and DB latency can overlap without necessarily extending completion. Stronger attribution requires thread state, data-path context, queue state, and controlled intervention.

## 12. Four Investigation Scenarios

### 12.1. Small GC Pauses, Large Request p99

Check:
- Network/gateway latency.
- Pre-handler queueing and thread pool saturation.
- DB/downstream latency and connection pool acquisition.
- Lock contention and blocking.
- CPU throttling or retries.
- Concurrent GC overhead, even with small STW pauses.

Do not rush to raise heap size or change collectors when most latency sits downstream.

### 12.2. A 100 ms STW Pause Coincides with a Request Spike

This is a strong signal, yet you still need to check which request spans overlapped and their thread states. One pause can block many Java threads simultaneously, hurting tail latency or queues. However, **do not automatically add the full 100 ms to all request durations**.

### 12.3. Lowering MaxGCPauseMillis Yet p99 Increases

GC may be running more frequently, sacrificing CPU/throughput, or another factor may be acting concurrently. Compare pause histograms, pause frequency, total pause time, concurrent work, allocation rate, heap pressure, and p99 under equivalent workloads. Low pauses are one KPI, not the final KPI.

### 12.4. No GC Events in JFR

Verify recording settings and time-window coverage rather than treating count=0 as proof that “GC is blameless”. There may have been no pauses in the window, the event may not have been enabled, or data may have been dropped by retention. Cross-check GC logs/metrics, and avoid inferring conclusions from missing-data gaps.

## 13. Controlled Diagnostic Process

### Step 1 — Define the SLO

Clarify whether it is client p99, gateway p99, or server handler p99. Select target endpoints/request groups and load windows.

### Step 2 — Collect Synchronized Baselines

Collect GC pause events, GC/safepoint logs, request traces, CPU, heap, allocations, queues, network/downstream metrics, and traffic. Record JDK build, collector, GC flags, JFR settings, and recording duration.

### Step 3 — Form a Specific Hypothesis

Example: “During the spike, the request handler on JVM X was runnable when the GC pause began, was suspended, and backlog subsequently grew.”

### Step 4 — Look for Counter-Evidence

Are there slow requests that do not overlap GC? Are there requests overlapping GC that stay fast? Did downstream latency or CPU quota pressure spike at the same time? If so, refine the hypothesis or isolate the scope.

### Step 5 — Test One Change

Adjust heap size or GC pause goal **one variable at a time** in a safe environment while keeping traffic mix, CPU quota, caches, and downstream behavior comparable. Measure repeatedly, using rollback or A/B/A testing when appropriate.

### Step 6 — Conclude According to Confidence Level

| Level | Statement to Use |
| --- | --- |
| Observation | “An 18 ms GC pause overlapped a 200 ms server request span on the same JVM.” |
| Hypothesis | “GC may be contributing partly to tail latency.” |
| Mechanistic evidence | “Request threads were suspended at a safepoint; queues grew after the pause.” |
| Controlled test | “A controlled change reduced pauses and improved p99/throughput across repeated trials.” |
| Limitation | “Network jitter and downstream behavior across all production traffic were not checked.” |

Only escalate the strength of your conclusion when matching evidence exists.

## 14. Common Mistakes

| Misconception | Fact |
| --- | --- |
| GC pause and end-to-end request latency are the same metric. | They measure two different scopes. |
| A 10 ms p99 pause means request p99 is at most 10 ms. | Requests also include queues, I/O, network, locks, and retries. |
| MaxGCPauseMillis is a hard SLA. | In G1 it is a soft goal. |
| A 300 ms GC cycle means 300 ms STW. | A cycle can contain concurrent phases. |
| Concurrent GC does not affect requests. | It can contend for CPU and memory bandwidth. |
| Every child GCPhasePause event adds to the total. | They can nest; merge/deduplicate them. |
| 25 ms pause overlap = GC caused 25 ms delay. | Overlap is not causal attribution. |
| 95 ms outside overlap = 95 ms of CPU. | Threads may still be blocked or waiting. |
| Zero overlap means GC had zero effect. | Indirect effects occur via concurrent work and queueing. |
| p99 GC + p99 DB + p99 network = request p99. | Percentiles do not add linearly. |
| GC pause histogram and request histogram have the same N. | One counts pauses; the other counts requests. |
| Handler duration equals client latency. | Handlers may exclude network and queueing. |
| Missing GCPhasePause in JFR means JVM has no GC. | Recording coverage, settings, and retention have limits. |
| Lowering the pause goal always improves p99. | Trades off against throughput, CPU, and GC frequency. |
| Enable every event to capture full evidence. | Increases overhead and sensitive-data exposure. |
| Timestamps from two hosts are always comparable. | Clock skew and instrumentation delays exist. |

## 15. Exercises and Answers

**Q1.** A 200 ms request overlaps a 10 ms GC pause; did GC definitely add 10 ms of latency?

**Answer:** No. You need thread/request state and the critical path; overlap only shows coincidence in time.

**Q2.** GC pause is 5 ms while request p99 is 400 ms—is there a contradiction?

**Answer:** No. Requests involve queues, I/O, network, downstream calls, and many other mechanisms.

**Q3.** Does `-XX:MaxGCPauseMillis=20` guarantee all pauses stay under 20 ms?

**Answer:** No. The G1 pause target is a soft goal.

**Q4.** Can a 300 ms GC cycle have only a 15 ms STW pause?

**Answer:** Yes, because the cycle includes concurrent phases; inspect specific events/logs to verify.

**Q5.** Why shouldn't you add a 15 ms parent pause and a 4 ms child pause?

**Answer:** The child lies within the parent, so adding them double-counts. You must merge intervals.

**Q6.** Request `[100,220)`, pauses `[160,175)`, `[168,172)`, `[205,215)`. Union overlap?

**Answer:** **25 ms**.

**Q7.** Is the 95 ms outside the pause windows equal to 95 ms of CPU?

**Answer:** No. It can include sleep, locks, network, and scheduling.

**Q8.** Can you add p99 GC + p99 DB to get p99 HTTP?

**Answer:** No. Percentiles across different distributions do not add that way.

**Q9.** Why do client p99 and server handler p99 differ?

**Answer:** Different measurement points and scopes; client latency includes network, proxies, queueing, and response transfer.

**Q10.** No `GCPhasePause` event appeared in a 1s recording—does that prove no GC occurs all day?

**Answer:** No. The recording window is too short and depends on event settings.

**Q11.** Is `RecordedEvent.getDuration()` CPU time?

**Answer:** No. It is the elapsed duration of the instrumented event.

**Q12.** Can concurrent GC cause latency even with very short pauses?

**Answer:** Yes, because it consumes CPU and memory bandwidth.

**Q13.** Does a 100 ms pause guarantee every request has a full 100 ms added?

**Answer:** No. Impact depends on where the request sits on its critical path and what its thread is doing.

**Q14.** What is `System.nanoTime()` for?

**Answer:** Measuring monotonic durations **within the same JVM**; do not use it as an epoch timestamp across hosts.

**Q15.** Besides GC pauses, what must you measure when tuning G1?

**Answer:** Request p95/p99, throughput, CPU, GC frequency, heap/allocation, queues, and downstream latency.

**Q16.** When is the conclusion “GC is the root cause” more credible?

**Answer:** When you have same-JVM timelines, clear thread/queue mechanisms, independent corroborating data, and repeatable controlled experiments.

## 16. Summary and Official Documentation

- **GC pause** is a JVM pause interval; **request latency** is a request's duration within a client/gateway/server scope. They are not the same quantity.
- **GC cycles** can have concurrent phases; **safepoint sync** must not be carelessly added on top of pauses.
- **`jdk.GCPhasePause`**, JFR, and unified GC/safepoint logs are useful Java 11 tools for measuring and correlating.
- **Union overlap** only gives overlapping time coverage, not causal GC impact on a request.
- **G1 `MaxGCPauseMillis` is a soft goal**, not an application p99 guarantee.
- Low-latency investigation must combine request SLOs, queues, CPU, throughput, downstream calls, and GC metrics.
- The Java 11 runnable example verifies two custom request spans and the 25 ms union-pause calculation over a hypothetical 120 ms request.
- Only claim root cause with adequate data coverage, grounded mechanisms, and controlled testing.

Applicable official documentation:

- [Oracle Java SE 11 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/11/gctuning/garbage-first-g1-garbage-collector3.html).
- [Oracle Java SE 11 — G1 Tuning](https://docs.oracle.com/en/java/javase/11/gctuning/garbage-first-garbage-collector-tuning1.html).
- [Oracle Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html).
- [Oracle Java SE 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html).
- [Oracle Java SE 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html).
- [Oracle Java SE 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html).
- [Oracle Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html).
- [Oracle Java SE 11 — jfr tool](https://docs.oracle.com/en/java/javase/11/tools/jfr.html).
- [Oracle Java SE 11 — jcmd](https://docs.oracle.com/en/java/javase/11/tools/jcmd.html).
- [Oracle Java SE 11 — java -Xlog options](https://docs.oracle.com/en/java/javase/11/tools/java.html).
- [OpenJDK — JEP 328 Flight Recorder](https://openjdk.org/jeps/328).