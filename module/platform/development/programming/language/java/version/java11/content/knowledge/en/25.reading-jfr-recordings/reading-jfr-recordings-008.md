# Reading JFR Recordings: Sampling Data Limits and Causal Evidence (Java 11+)

## 1. Why Must JFR Be Interpreted Cautiously?

**Java Flight Recorder (JFR)** is a diagnostic and profiling event-recording mechanism built into the JVM. In Java 11, the `jdk.jfr` module records events, while `jdk.jfr.consumer` provides `RecordingFile`, `RecordedEvent`, and `RecordedStackTrace` to read `.jfr` files. This remains valuable technology in modern Java.

A JFR recording can help engineers spot CPU hotspots, GC pauses, lock contention, socket/file I/O, and certain application behaviors. However, distinguish clearly among:

- **Observation:** "In 100 collected CPU samples, method A appears in 45 samples."
- **Estimate:** "A may be a code area frequently using CPU within this recording scope and filter."
- **Hypothesis:** "A might be contributing to increased latency."
- **Causal evidence:** "Under a controlled intervention on A, the symptom changes as predicted, repeatedly, with confounders checked."

Only the first line comes directly from counting samples. Subsequent lines require additional context and verification methods.

**Lesson objectives:**
1. Recognize instant events, duration events, periodic events, and sampled events.
2. Properly read start/end times, duration, thread, and stack in the Java 11 API.
3. State statistical limits of sampling, thresholds, missing data, stacks, and windows.
4. Do not confuse `CPU time` with `wall-clock latency` or wait time.
5. Distinguish **correlation, temporal ordering, happens-before, and causation**.
6. Combine JFR with metrics, structured logs, tracing, and controlled experiments.
7. Run a Java 11 program writing/reading JFR events and draw conclusions strictly scoped to the evidence.

This lesson focuses on still-applicable knowledge; it does not use commercial Flight Recorder flags or obsolete APIs.

## 2. JFR Data Sources Are Not All Alike

| Data Group | Nature | Example | What Must Not Be Inferred |
| --- | --- | --- | --- |
| **Instant event** | A signal recorded at a specific timestamp | Custom outcome event | Does not measure total processing time. |
| **Duration event** | Has start/end interval | I/O, lock, custom `Event.begin/end` | Duration is not automatically CPU time. |
| **Periodic event** | A periodic observation | `jdk.CPULoad` | Does not prove state between two sample points. |
| **CPU/method sample** | Snapshot of thread/stack at sample instant | `jdk.ExecutionSample` | Not a counter of every method call. |
| **Allocation/sample-based telemetry** | Observes only allocations per event mechanism | Certain allocation events | Does not automatically equal total objects or bytes. |
| **Custom application event** | Application emits events in code | `lesson.OperationStep` | Coverage depends on code, threshold, and configuration. |

A duration event can also carry a stack trace, while a sample can lack a stack. Thus **do not classify events solely by whether they have a stack trace**.

Do not treat a JFR file as a complete historical log of every request, function call, or thread state; it is a **selective observation system with overhead**.

### 2.1. Example of Event Semantics

```java
recording.enable("jdk.FileWrite")
         .withThreshold(Duration.ofMillis(20));
```

This is an illustrative code snippet inside a method assuming `Recording recording` and `import Duration`.

If the file contains 50 `jdk.FileWrite` events, that does not mean the application performed only 50 file writes. Writes shorter than the threshold, outside the recording span, or uncaptured will not appear. **Filtered event count is not total business count.**

## 3. Statistical Limits of Sampled Data

### 3.1. Sample Share Is Not Exact CPU Time

Suppose within one window and filter you have:

| Leaf method in CPU samples | Sample count | Share in 100-sample set |
| --- | ---: | ---: |
| `PriceEngine.calculate()` | 45 | 45% |
| `JsonSerializer.write()` | 35 | 35% |
| Other methods | 20 | 20% |

Valid interpretation:

> "In 100 valid CPU samples analyzed, leaf method `PriceEngine.calculate()` appeared in 45 samples (45%)."

Invalid interpretation without additional evidence:

> "`PriceEngine.calculate()` consumes exactly 45% of the entire system's CPU and slows down 45% of requests."

Formula:

```text
observedSampleShare(method)
    = count(samples attributed to method) / count(relevant samples)
```

The **denominator** here is the collected/filtered sample set. It is not 100 requests, 100 CPU milliseconds, or a strictly randomized statistical population.

### 3.2. Small Sample Counts Have High Uncertainty

Two observations are both 40%:

- Method A appears in **2/5** samples.
- Method A appears in **2,000/5,000** samples.

The first case has huge uncertainty. The second has more data, yet **representativeness must still be examined**, because samples can be strongly correlated over time, threads, workload phases, and scheduler behavior.

Do not automatically treat CPU samples as **i.i.d. (independent, identically distributed)** samples and apply binomial confidence intervals to claim precision. With time-sampled data, dependence and bias can be substantial.

Reports should state clearly:
- Raw sample count N and analyzed sample count N after filtering.
- Time window, JFR event type, sampling configuration.
- Threads/hosts/endpoints included and excluded.
- Count of missing/unresolved stack traces.
- Whether the result repeats across equivalent windows.

### 3.3. A Method's Absence Does Not Prove It Did Not Run

Code executing for a few microseconds may not coincide with sampling ticks. A brief CPU burst can also be missed. Other causes:
- Event disabled or sampling interval too coarse.
- Recording too short or did not cover the incident window.
- Thread was waiting on I/O/locks/sleep, outside CPU method sampling.
- Stack depth capped or filtered.
- JIT/inlining or stack mapping prevented the method name from appearing as expected.
- Data evicted from the repository before dumping.
- Event filtered by threshold or collection condition not met.

**Not seeing an event != confirming the event never occurred.**

## 4. CPU Time, Elapsed Time, and Blocked Time Are Three Different Things

A slow 120 ms request can break down into:

```text
Request 120 ms (illustrative figures)
   |
   +-- Java CPU work                15 ms
   +-- Waiting for downstream       85 ms
   +-- Lock/scheduler wait          20 ms
```

CPU sampling may highlight `Serializer.encode` as hot within the 15 ms of CPU. Yet it fails to explain the 85 ms waiting on a remote service. Optimizing the serializer solely from hot methods may yield no p99 improvement.

| What to Find | Data to Inspect |
| --- | --- |
| Where CPU is running | `jdk.ExecutionSample`, CPU metrics, hot-method profiling |
| Whether process/JVM is near CPU quota | `jdk.CPULoad`, `jdk.ThreadCPULoad`, OS/container metrics |
| Whether I/O waits exist | File/socket duration events, client spans, network telemetry |
| Whether contention exists | Monitor/park/blocking events, lock owners, thread states |
| Whether GC affects requests | GC pause events, response latency, thread evidence |
| How many retries a request had | Application metrics/tracing/structured logs |
| How many times a business op ran | Counters or coverage-verified instrumentation |

`RecordedEvent.getDuration()` measures **event elapsed span**, not CPU time automatically. In a span calling `Thread.sleep(30)`, duration can still be 30 ms even though the thread used almost no CPU.

## 5. Observation Biases That Skew Conclusions

### 5.1. Configuration Selection Bias

The `default` and `profile` templates have different event settings. Sample-count differences can stem from `enabled`, `period`, `threshold`, stack depth, recording duration, or JVM version rather than workload.

If recording A has 1,000 samples in 10 minutes and B has 500 samples in 2 minutes, you **cannot** say A used twice as much CPU as B. Normalize for duration, sampling, and inspect absolute CPU.

### 5.2. Thresholds Create a Truncated Distribution

When capturing only duration events ≥20 ms:
- Shorter events are absent.
- Median and mean computed on the file **do not represent** all operations.
- Count is not total invocation count either.
- If A uses a 1 ms threshold and B uses 20 ms, comparing mean/median directly is wrong.

Keep identical thresholds or use complete metric sources to measure the true distribution.

### 5.3. Window Bias and Warm-Up

Startup, JIT, class loading, cold caches, deployments, background jobs, and traffic bursts make data differ from steady state. A 30-second file right after deployment does not represent the entire day.

Repeat across equivalent load phases, noting traffic mix, input size, cache state, and cluster conditions.

### 5.4. Lost Events or History

Events may be disabled, below threshold, unsampled, dropped from data retention, or absent from the selected dump file. If an incident happened before recording began, the file cannot be used to deny the incident.

### 5.5. Missing Stack Trace Does Not Mean the Thread Had No Stack

`RecordedEvent.getStackTrace()` returns `null` when no stack trace was recorded. `@StackTrace(false)` or `EventSettings.withoutStackTrace()` produces this intentionally. In addition, stack depth, JIT/inlining, native frames, and async boundaries affect caller identification.

A flame graph built from discrete stacks **is not a complete log of every invocation**.

### 5.6. Observer Effect

Enabling too many events, very low thresholds, heavy stack capture, or continuous dumping can let the measurement tool impact the very CPU, GC, I/O, and latency under investigation. Thus, do not assume turning on more JFR automatically yields better evidence.

Maintain an overhead budget and test on realistic workloads. Use `profile` short-term during investigations instead of leaving full detail on indefinitely.

## 6. Reading `RecordedEvent` per the Java 11 Contract

`jdk.jfr.consumer.RecordedEvent` provides:

| Method | Return Type | Interpretation |
| --- | --- | --- |
| `getEventType().getName()` | `String` | Event type name; check before reading custom fields. |
| `getStartTime()` | `Instant` | Event start timestamp. |
| `getEndTime()` | `Instant` | Event end timestamp; instant events have equal start/end. |
| `getDuration()` | `Duration` | Event interval, not automatically CPU time. |
| `getThread()` | `RecordedThread` or null | Thread metadata if captured. |
| `getStackTrace()` | `RecordedStackTrace` or null | Stack may be absent per event/settings. |
| `getFields()` | `List<ValueDescriptor>` | Event type schema. |
| `getString("field")`, `getInt("field")` | Typed value | Use only when field exists and matches type. |

Example **code fragment inside a method**, requiring imports and an established `Path path`:

```java
try (RecordingFile input = new RecordingFile(path)) {
    while (input.hasMoreEvents()) {
        RecordedEvent e = input.readEvent();
        String eventType = e.getEventType().getName();
        Instant start = e.getStartTime();
        Duration duration = e.getDuration();

        // Access specific fields only after checking eventType/schema.
        // Do not infer root cause from start/duration alone.
    }
}
```

`RecordingFile.readAllEvents(path)` can be convenient for small files, yet loads the entire list of events into memory. For large files, use `hasMoreEvents()/readEvent()` to keep memory bounded. Java 11 documentation advises reading `.jfr` files only from **trusted sources**.

### 6.1. Timestamp Pitfalls

A duration event may start at T1, end at T3, and commit after T3. An instant event B starts at T2. Sorting by end/commit time yields a different order from start time. Therefore, specify clearly which timestamp is used.

Across multiple threads, `Instant` ordering does not automatically establish **happens-before**. Across multiple hosts, clock skew and clock corrections also exist. Recovering causal ordering across request/queue tasks requires additional evidence such as message send/receive, trace/span semantics, and synchronization.

### 6.2. Pattern Without Fixed Stdout

Example counting CPU samples:

```java
long executionSamples = 0;
try (RecordingFile input = new RecordingFile(path)) {
    while (input.hasMoreEvents()) {
        RecordedEvent e = input.readEvent();
        if ("jdk.ExecutionSample".equals(e.getEventType().getName())) {
            executionSamples++;
        }
    }
}
System.out.println("Observed samples: " + executionSamples);
```

This is an **illustrative code fragment**. Fixed stdout cannot be provided because values depend on JDK, duration, workload, CPU sampling period, and profile. It is **not requests/s**.

If counting samples by method, explicitly define leaf/inclusive stack-frame attribution, missing-stack handling, and filters, and publish the matching denominator.

## 7. Temporal Ordering and Causal Evidence

### 7.1. Hierarchy of Evidence

| Level | Data | Justifiable Conclusion |
| --- | --- | --- |
| 1. Co-occurrence | CPU hotspot A and p99 spike B in same recording span | Temporally associated; mechanism unclear. |
| 2. Observed order | A precedes B on a clearly scoped timeline | A was recorded before B; insufficient for causal link. |
| 3. Repeated correlation | When A rises, B often rises across comparative windows | A is a hypothesis needing confounder checks. |
| 4. Mechanism | Trace/code shows A holds lock R, B waits on R | Explanatory mechanism exists; verify data and other sources. |
| 5. Controlled intervention | Changing A alone under comparable load changes B | Stronger causal evidence. |
| 6. Control and replication | Repeated, A/B/A rollback, consistent result | Higher confidence within test scope. |

There is no universal `RecordedEvent.getCause()` call in JFR that identifies root cause from an event.

### 7.2. Confounder Example

```text
              Traffic spike C
                /        \
               v          v
        CPU hotspot A    Timeout B
```

Increased traffic can make A appear frequently in CPU samples **and** cause B to time out, even if A does not directly cause B. Distinguish common cause C from relationship A → B.

Common confounders: JVM warm-up, cache misses, input size, retry rates, remote service latency, CPU quotas, GC, disk saturation, and background jobs.

### 7.3. Happens-Before Differs from Timestamp Order

The **Java Memory Model** defines happens-before via program order, lock/unlock, volatile, thread start/join, and synchronization rules. Two timestamps from two threads do not automatically prove this relationship.

A multi-executor pipeline requires further evidence such as enqueue/dequeue, message IDs, span parents, executing code, and synchronization data. Otherwise, joining events by timestamp can fabricate **non-existent causal stories**.

### 7.4. Correlation IDs Do Not Prove a Causal Chain Either

Events sharing a `correlationGroup` may belong to a batch or request, yet could be mis-tagged, reused, or missing steps. A shared key is merely an **application-declared association**. Proving step B originated from A requires link semantics, key/parent-span propagation, and verifying the actual execution path.

Do not put raw user IDs, emails, tokens, or request bodies into custom JFR events for easy correlation. Use synthetic/ephemeral keys with proper scope, access control, and TTL.

## 8. Analyzing CPU Samples and Profiler Charts

- **Hot method:** a method appearing frequently at the leaf or counted position in stack samples. Know whether the tool computes **self/leaf** or **inclusive**.
- **Call tree:** aggregation of observed stack paths; not a complete call trace of all invocations.
- **Flame graph:** widths reflect sample counts/weights as constructed by the tool; they do not automatically represent per-call duration.
- **Blocked time:** may be absent from CPU method sampling; inspect I/O, lock, park events, and tracing.
- **Sample share:** must always state a clear denominator; do not convert into percentage of requests.

Proper report:

> In 1,200 valid CPU samples over a 10-minute window, `Parser.parse` appeared in 480 leaf samples (40%). Cross-check CPU metrics, workload, and p99 before concluding cause.

Wrong report:

> 40% of requests were slowed down by Parser.

These are **illustrative** numbers, not representative of any specific application.

## 9. Investigation Workflow Linking Evidence to Hypotheses

### Step 1 — Formulate a Testable Question

Example: "After release, request p99 rose from 200 to 350 ms under comparable traffic; did CPU serialization increase or did downstream wait increase?"

### Step 2 — Verify Coverage

Record JDK/JVM version, JFR `default/profile`, event names, `enabled`, `period`, `threshold`, `stackTrace` settings, recording start/end, retention limits, total samples, and filters.

### Step 3 — Separate Symptom Types

- CPU hotspot → `jdk.ExecutionSample`, CPU/Thread CPU metrics.
- GC pause → GC events, latency timeline.
- Lock contention → Java monitor/park events.
- I/O wait → socket/file events, client/request spans.
- Business outcome/retries → custom instrumentation and structured logs.

### Step 4 — Build a Scoped Timeline

```text
T0: request received
T1: outbound call starts
T2: GC pause observed
T3: outbound call finishes
T4: serializer runs
T5: response emitted
```

A timeline shows only ordering and overlap, not proof that GC slowed the whole request. Inspect individual durations and thread/request scope.

### Step 5 — Cross-Check Independent Sources

Compare JFR against p95/p99/throughput, CPU quotas, lock contention, GC time, downstream p99, retry rates, and tracing. When they conflict, check sampling windows, missing data, clock skew, and workload before choosing a conclusion.

### Step 6 — Small Controlled Experiment

Hold traffic mix, CPU quota, JDK, data size, cache, and downstream constant; change one factor, measure repeatedly, with rollback ready. Observe whether p99/CPU/throughput shift as predicted.

### Step 7 — Three-Layer Report

1. **Observations:** event/sample counts, timestamps, durations, and scope.
2. **Hypotheses:** possible causes, confidence levels, and confounders.
3. **Verification:** supporting or refuting experiments/metrics/tracing, and remaining limitations.

Do not write "JFR proves A causes B" from a single flame graph or timeline.

## 10. Complete Java 11 Example: Recording, Reading, and Inference Limits

The program creates a real JFR recording, three duration events in sequence `load`, `validate`, `respond`, and one instant event `OutcomeSignal`.

The events carry a **synthetic correlation key** containing no customer data. The program reads the file back and checks:
- Exact custom event count created by the code.
- Field values and positive durations.
- Same correlation group.
- Stack traces disabled on custom events.
- Start timestamp ordering within one thread.
- **No causation inferred from timing alone.**

Because it uses the `default` configuration, the file may contain various other JVM events; verification **filters only for the demo's two event types**. Do not treat the demo's event counts as CPU samples or assume every JVM event was recorded.

### 10.1. `JfrEvidenceDemo.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import jdk.jfr.Category;
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.StackTrace;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrEvidenceDemo {
    @Name("lesson.OperationStep")
    @Label("Bounded operation step")
    @Category({"Application", "Diagnostics"})
    @StackTrace(false)
    public static class OperationStep extends Event {
        public String correlationGroup;
        public String phase;
        public String status;
        public int units;
    }

    @Name("lesson.OutcomeSignal")
    @Label("Outcome signal")
    @Category({"Application", "Diagnostics"})
    @StackTrace(false)
    public static class OutcomeSignal extends Event {
        public String correlationGroup;
        public String result;
    }

    private static void step(String phase, int units)
            throws InterruptedException {
        OperationStep event = new OperationStep();
        event.begin();
        Thread.sleep(12);
        event.end();
        if (event.shouldCommit()) {
            event.correlationGroup = "synthetic-demo";
            event.phase = phase;
            event.status = "OK";
            event.units = units;
            event.commit();
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Expected new temporary .jfr path");
        }
        Path dump = Path.of(args[0]);

        try (Recording r =
                new Recording(Configuration.getConfiguration("default"))) {
            r.setName("causal-evidence-demo");
            r.setToDisk(true);
            r.setMaxSize(32L * 1024 * 1024);
            r.setMaxAge(Duration.ofMinutes(5));
            r.setDumpOnExit(false);
            r.enable(OperationStep.class)
                    .withThreshold(Duration.ZERO)
                    .withoutStackTrace();
            r.enable(OutcomeSignal.class).withoutStackTrace();

            r.start();
            step("load", 6);
            step("validate", 6);
            step("respond", 6);

            OutcomeSignal signal = new OutcomeSignal();
            signal.correlationGroup = "synthetic-demo";
            signal.result = "OK";
            signal.commit();

            r.stop();
            r.dump(dump);
        }

        Map<String, Instant> phases = new HashMap<>();
        int steps = 0, signals = 0;
        boolean sameGroup = true;
        boolean durationsPositive = true;
        boolean stacksAbsent = true;

        try (RecordingFile input = new RecordingFile(dump)) {
            while (input.hasMoreEvents()) {
                RecordedEvent e = input.readEvent();
                String type = e.getEventType().getName();

                if ("lesson.OperationStep".equals(type)) {
                    steps++;
                    sameGroup &= "synthetic-demo".equals(
                            e.getString("correlationGroup"));
                    durationsPositive &= e.getDuration().toNanos() > 0;
                    stacksAbsent &= e.getStackTrace() == null;

                    if (!"OK".equals(e.getString("status"))
                            || e.getInt("units") != 6) {
                        throw new AssertionError("Unexpected phase payload");
                    }
                    phases.put(e.getString("phase"), e.getStartTime());

                } else if ("lesson.OutcomeSignal".equals(type)) {
                    signals++;
                    sameGroup &= "synthetic-demo".equals(
                            e.getString("correlationGroup"));
                    stacksAbsent &= e.getStackTrace() == null;

                    if (!"OK".equals(e.getString("result"))) {
                        throw new AssertionError("Unexpected signal payload");
                    }
                }
            }
        }

        boolean ordered = phases.size() == 3
                && phases.get("load").isBefore(phases.get("validate"))
                && phases.get("validate").isBefore(phases.get("respond"));

        System.out.println("operationSteps=" + steps);
        System.out.println("outcomeSignals=" + signals);
        System.out.println("correlationGroupMatches=" + sameGroup);
        System.out.println("positiveDurations=" + durationsPositive);
        System.out.println("customStacksDisabled=" + stacksAbsent);
        System.out.println("startTimesOrdered=" + ordered);
        System.out.println("causality=" + "notProvenByTimingAlone");
        System.out.println("fileCreated=" + (Files.size(dump) > 0));

        Files.delete(dump);
        System.out.println("demoFileDeleted=" + !Files.exists(dump));

        if (steps != 3 || signals != 1 || !sameGroup
                || !durationsPositive || !stacksAbsent || !ordered) {
            throw new AssertionError("Demo verification failed");
        }
    }
}
```

### 10.2. Run Commands and Verified Output

Run in an **isolated test directory** with a new `evidence-demo.jfr` path; the program deletes the target file after verification, so **do not point it at an important existing file**:

```bash
javac -encoding UTF-8 --release 11 JfrEvidenceDemo.java
java JfrEvidenceDemo evidence-demo.jfr
```

**Actual stdout on JDK 24, with Java 11 compiler target:**

```text
operationSteps=3
outcomeSignals=1
correlationGroupMatches=true
positiveDurations=true
customStacksDisabled=true
startTimesOrdered=true
causality=notProvenByTimingAlone
fileCreated=true
demoFileDeleted=true
```

### 10.3. Meaning of the Output

- `operationSteps=3`: three custom duration events were recorded/read, not the total Java calls of the process.
- `outcomeSignals=1`: one custom instant event.
- `correlationGroupMatches=true`: shared synthetic key; **not proof of a causal chain**.
- `positiveDurations=true`: three positive elapsed intervals; `Thread.sleep(12)` explains most of the duration, which does not equal CPU time.
- `customStacksDisabled=true`: custom events lack stacks by design, not because the thread had no call stack.
- `startTimesOrdered=true`: one thread executed three sequential steps in the test, so start timestamps reflect ordering.
- `causality=notProvenByTimingAlone`: methodological conclusion, not a root-cause computation.
- `fileCreated=true` and `demoFileDeleted=true`: the file was dumped and then deleted via `Files.delete`. Logical deletion does not prove secure erasure or deletion of every backup.

**Example limitations:** does not measure CPU method samples, does not verify hitting retention limits, does not instrument cross-service async calls, and does not prove completeness of all JFR events or root cause in a real application.

## 11. Comparing Multiple JFR Recordings Properly

| Condition | Must Keep Equivalent or Explain Difference |
| --- | --- |
| JDK/JVM version | Class/event definitions, stack/JIT behavior |
| Template and settings | `default/profile`, enabled, period, threshold, stackTrace |
| Recording duration | A 2-minute window cannot compare raw samples against 20 minutes |
| Workload | RPS, input size, endpoint mix, cache state |
| Infrastructure | CPU quota, cores, memory, OS contention |
| Context | Startup/steady state/incident, dependency health |
| Filters | Same sample types, thread subset, missing-stack policy |
| Data completeness | Retention, dropped/filtered events, timestamp scope |
| Denominator | Raw N samples, valid N samples after filter |

A **hypothetical** table:

| Metric | Baseline | After Change |
| --- | ---: | ---: |
| Valid CPU samples | 1,000 | 2,000 |
| Leaf sample share of `Parser.parse` | 30% | 55% |
| p99 request latency | 200 ms | 350 ms |
| Throughput | 800 rps | 1,200 rps |
| Remote service p99 | 70 ms | 180 ms |

From this you cannot assert "Parser caused the entire p99 increase". Workload and downstream also changed, acting as major confounders. Evaluate under equivalent traffic and remote behavior.

A 40% share of CPU samples when the process uses only 10% of its CPU quota also differs from 40% when near 100% quota; to understand **absolute magnitude**, combine CPU metrics.

## 12. Choosing Tools According to the Question

| Tool | Strength | Limitation |
| --- | --- | --- |
| JFR CPU samples | Finding CPU-consuming code areas | Does not count all calls or prove cause |
| JFR duration/GC/lock/I/O events | Analyzing specific JVM phenomena | Filter, threshold, and co-occurrence bias |
| Metrics | Tracking throughput, p99, CPU, errors | Lacks full per-stack/request detail |
| Structured logging | Request outcomes, retries, error categories | Can drop data and contain sensitive info |
| Distributed tracing | Request paths and parent-child spans | Sampling/propagation errors, missing spans |
| Controlled experiments | Testing suspected mechanisms | Requires good design and confounder control |

A reliable chain:

```text
JFR indicates a hotspot
     |
Metrics confirm CPU saturation / p99 change
     |
Trace indicates affected request path
     |
Mechanism in code is identified
     |
Controlled change + repeat + rollback
     |
Scoped conclusion with uncertainty
```

Do not state conclusions beyond what the evidence supports.

## 13. Reading Files with the CLI and Protecting Data

JDK 11 provides the `jfr` tool. For an authorized file:

```bash
jfr summary recording.jfr
jfr print --events jdk.ExecutionSample recording.jfr
jfr print --events jdk.CPULoad recording.jfr
```

If an event was disabled or unrecorded, filtered output may be empty. Do not infer CPU equals 0. Use `RecordingFile.readEventTypes()` to inspect event types present in the file and check schemas before accessing custom fields.

Safety rules:
- Parse recordings only from trusted sources.
- For large files, stream instead of calling `readAllEvents()`.
- Do not print or share raw stacks/paths/hostnames, request bodies, tokens, session IDs, or user data.
- Do not put customer IDs/emails into correlation keys unnecessarily.
- Apply ACLs, encryption, TTL, ownership, and access auditing to `.jfr` files.
- State time windows, filters, and sample counts before interpreting results.

## 14. Common Reasoning Fallacies

| Wrong Conclusion | Why It Is Wrong | Proper Action |
| --- | --- | --- |
| A has 8/10 samples so it uses exactly 80% CPU. | N is too small; sample share is not absolute CPU. | Report N and independent CPU metrics. |
| No `ExecutionSample` means CPU=0. | Disabled/unsampled/missing recording. | Check event config and CPU metrics. |
| No `SocketRead` means no network activity. | Threshold/event type/coverage. | Check instrumentation and tracing. |
| 100 ms duration means 100 ms CPU. | Includes blocked/sleep/I/O. | Separate elapsed and CPU. |
| Stack contains A proves A caused error B. | Stack is a snapshot. | Check mechanism and logs/traces. |
| A happened before B so A caused B. | Post hoc fallacy. | Look for confounders, use controls. |
| Same correlation ID means same causal chain. | Key may just be a grouping tag. | Define parent-child semantics. |
| 50% of samples equals 50% of requests. | Different denominators. | Count requests with metrics/counters. |
| Function absent from samples never ran. | Sampling misses very short functions. | Use other instrumentation. |
| Flame graph is a complete call trace. | Aggregates only sampled stacks. | Do not assign per-invocation durations. |
| `default` and `profile` raw counts are directly comparable. | Different sampling settings. | Normalize or state differences. |
| More samples means degraded performance. | Different duration/workload/period. | Compare p99, throughput, CPU. |
| One successful A/B run is solid proof. | Noise and confounding. | Repeat, rollback, measure thoroughly. |
| Timestamps on two hosts prove absolute order. | Clock skew and lack of propagation. | Use proper tracing/correlation. |
| Readable JFR means all events are complete and safe. | May miss events and hold sensitive data. | Audit schema, source, time window. |

## 15. Self-Check Exercises (with Answers)

**Question 1.** 5/10 CPU samples in method A means A uses 50% of the JVM's CPU?

**Answer:** No. That is only 50% of the inspected samples; sample size is small and does not measure absolute CPU time.

**Question 2.** `jdk.FileWrite` has a 20 ms threshold; is the mean duration read from the file the mean of all file writes?

**Answer:** No. Events shorter than the threshold are excluded, introducing truncation bias.

**Question 3.** Will a request waiting 100 ms on the network necessarily appear prominently in CPU samples?

**Answer:** No. CPU sampling does not adequately capture blocked I/O.

**Question 4.** Can `getDuration()` increase during `Thread.sleep`?

**Answer:** Yes, if sleep occurs inside an instrumented span; it measures elapsed duration.

**Question 5.** Does `getStackTrace()==null` prove the thread had no call stack?

**Answer:** No. Stack recording may have been disabled by settings.

**Question 6.** Event A started before B. Is that enough to say A caused B?

**Answer:** No. You need a mechanism and confounder checks.

**Question 7.** Do two events with the same key prove happens-before?

**Answer:** No. Happens-before relies on program order/synchronization under the Java Memory Model.

**Question 8.** Can `jdk.ExecutionSample` counts serve as requests/s?

**Answer:** No. A single request may have 0 or many CPU samples.

**Question 9.** How should two recordings using different templates (`default`/`profile`) compare raw sample counts?

**Answer:** You must inspect event settings, duration, and workload; do not compare raw numbers directly.

**Question 10.** Why must denominator and sample count N be stated?

**Answer:** To know which population percentages refer to and the level of uncertainty.

**Question 11.** Older data was evicted by retention, leaving no event for an incident. Can you say the incident never occurred?

**Answer:** No. The recording did not cover the evicted time span.

**Question 12.** In the demo, do positive durations prove high CPU?

**Answer:** No. The demo slept 12 ms in each span, so duration is mostly waiting.

**Question 13.** Are `startTimesOrdered=true` plus a shared group key causal proof?

**Answer:** No. They only confirm observed order and a synthetic data grouping.

**Question 14.** What else is needed to verify a hypothesis that GC pauses caused rising p99?

**Answer:** GC/p99 timeline, affected threads, CPU/remote metrics, tracing, and controlled experiments.

**Question 15.** Does enabling every event/stack trace infinitely improve evidence quality?

**Answer:** No. It can raise overhead, data loss/privacy risks, and distort the workload.

**Question 16.** If JFR has no CPU samples, what is the best first step?

**Answer:** Check `enabled/period`, recording window, JDK template, and independent CPU metrics.

**Question 17.** Should conclusions be drawn from a flame graph without looking at throughput and load?

**Answer:** No. Consider confounding from workload and quotas.

**Question 18.** What should a trustworthy intervention experiment control?

**Answer:** Traffic mix, input, cache, JDK, CPU quota, remote dependencies, measurement duration, repeated runs, and rollback when needed.

## 16. Conclusion and Standard Documentation

- JFR is a selective observation tool, not a complete execution history.
- **Sampling produces hotspot candidates**, without automatically proving total call counts or actual CPU milliseconds.
- **Duration events** can measure wait time, not just CPU.
- Templates, thresholds, sampling periods, stack settings, and retention affect what data is visible.
- `RecordingFile`/`RecordedEvent` in Java 11 remain applicable and must be interpreted properly.
- Correlation, timestamps, and shared correlation keys are not yet proof of a causal chain.
- Causal conclusions become more reliable when combining JFR, metrics, tracing, code mechanisms, controlled experiments, and replication.
- The tested Java example proves events and metadata are recorded/read while transparently demonstrating that **timing alone does not prove causation**.

**Official documentation:**
- [Oracle Java SE 11 — RecordedEvent](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html).
- [Oracle Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html).
- [Oracle Java SE 11 — RecordedStackTrace](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedStackTrace.html).
- [Oracle Java SE 11 — RecordedThread](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedThread.html).
- [Oracle Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html).
- [Oracle Java SE 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html).
- [Oracle Java SE 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html).
- [Oracle Java SE 11 — Configuration](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Configuration.html).
- [Oracle Java SE 11 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/11/troubleshoot/troubleshoot-performance-issues-using-jfr.html).
- [Oracle Java SE 11 — jfr command](https://docs.oracle.com/en/java/javase/11/tools/jfr.html).
- [OpenJDK — JEP 328 Flight Recorder](https://openjdk.org/jeps/328).
