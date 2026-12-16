# Reading Execution Profiles to Find Costly Loops and Transformations

## Learning Objectives

After this lesson, you can:

- Explain what an **execution profile** is, what it can measure, and why a list of slow functions does not by itself reveal the root cause.
- Distinguish **CPU time, wall-clock time, wait time, allocations, GC, I/O, lock contention**, and memory-bandwidth limits.
- Read **flame graphs, call trees, top methods, timelines, and allocation profiles**, identifying the difference between **self time** and **inclusive/total time**.
- Trace a **hot path** down to the loop, filter, type conversion, parse, copy, sort, group, or intermediate object creation that actually incurs the cost.
- Use appropriate JVM/Java tools such as **Java Flight Recorder (JFR)**, **Java Mission Control (JMC)**, sampling profilers, and controlled measurements to form and test hypotheses.
- Recognize **measurement noise**, inlined methods, sampling intervals, GC, CPU throttling, unrepresentative data, and pitfalls of inferring causality from profiles.
- Connect profile findings to **DATA_ORIENTED_PROGRAMMING** decisions: AoS/SoA, hot/cold splitting, batching, ECS, SIMD, reducing intermediate objects, and moving processing to where the data resides.
- Design an iterative optimization loop — **measure baseline → read evidence → change one hypothesis → verify correctness → re-measure end-to-end** — rather than optimizing by intuition.

This lesson belongs to the **Diagnostics** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Data-oriented thinking aims for clear contracts, minimizing hard-to-control mutable state, and separating transformations from data representation. At the same time, the module examines how data sits in memory, cache locality, ECS, batching, and SIMD. However, **a clean layout does not guarantee a fast program**; you must first gather evidence of which loops and transformations are actually consuming resources.

## 1. Scenario: Optimizing a `for` Loop Yet the Report Stays Slow

A Java service processes 5 million learner progress records. Each night, a job runs:

~~~text
Database rows
    |
    v
ORM/JDBC mapping
    |
    v
Normalize records
    |
    v
Filter progress < 40
    |
    v
Group by courseId
    |
    v
Serialize report
    |
    v
Object storage
~~~

The team suspects the **`for` loop** filtering progress is slow. They replace it with a loop using vector operations, yet total job duration barely changes.

A proper profile might reveal:

- Most **CPU samples** are in String parsing/conversion, not the numeric comparison.
- Most allocated bytes come from building intermediate lists and DTOs.
- **Wall-clock time** is mostly spent waiting on the database/network or sink.
- Some tasks wait on locks or queues while the hot kernel uses very little CPU.

Without distinguishing cost categories, you can spend days improving a function that represents only a tiny fraction of completion time.

**The core question is not "which function looks complicated?" but "where are time and resources being spent, why, and on what data and load?"**

### 1.1. Symptoms are not causes

| Symptom | Some plausible causes | What to check next |
|---|---|---|
| Long job duration | CPU, DB wait, network, locks, GC, I/O | Wall time + CPU + timeline |
| High CPU | Parsing, encoding, sorting, numeric loops, GC, spinning | CPU samples and CPU usage |
| Frequent GC | Many temporaries, small heap, retained objects | Allocation and GC events |
| Stable heap yet high RSS | Native/direct buffers, mappings, stacks | JVM/native/OS memory |
| Thread is RUNNABLE | May be computing or waiting on native I/O depending on state/tool | Stacks over time, CPU samples |
| Adding threads does not speed up | Contention, memory bandwidth, DB limits, queues | Thread states, locks, throughput |
| SoA kernel is fast yet job is not | Conversion, parsing, I/O dominate | End-to-end profile, Amdahl |

These are **hypotheses**, not final diagnoses. A profile only makes sense in the context of the workload and the sample type collected.

## 2. How Execution Profiling Differs from Timing

### 2.1. Total timing answers "how long?"

Example:

~~~text
Job A:
  started 01:00:00
  finished 01:03:20
  elapsed = 200 seconds
~~~

This is **wall-clock elapsed time**. It tells you how long the job took on the clock, but not whether those 200 seconds were spent computing, waiting, or paused.

### 2.2. Profiling answers "where, and what kind of cost?"

Profilers collect samples or events covering stacks, methods, object allocations, locks, I/O, and timing. A CPU profile can show stacks frequently executed by the CPU; an allocation profile shows call paths creating memory; a wall-clock profile can also include waiting states depending on tool and configuration.

A sound profile pairs with:

- **Summary metrics:** wall time, CPU time, throughput, latency.
- **Context:** JDK, data size, OS, traffic.
- **Stacks:** call paths leading to costly sections.
- **Timeline:** which phase incurs the cost.
- **Component counts:** rows, bytes parsed, allocations, network I/O.

### 2.3. Sampling vs. instrumentation

**Sampling profiling:** periodically captures stacks/thread states or events under a sampling policy. Typically has lower overhead than tracing every call, but estimates by sampling and may miss rare or brief activity.

**Instrumentation/tracing:** places observation hooks at entry/exit or specific operations/events. Can provide detailed durations and call relationships, but overhead and data volume can be large, especially for very short functions called millions of times.

Do not treat:

~~~text
100 samples in method X
~~~

as proof that method X was called exactly **100 times**. Sample count is not invocation count.

### 2.4. Sampling window and scope

A 30-second profile captured mid-job describes only **what happened during those 30 seconds**. If a job has load, process, and write phases, sampling only the process phase does not support conclusions about the entire job.

Before capturing a profile, determine:

1. Is the problem **CPU**, **wall-clock latency**, **allocation**, or **blocking**?
2. Do we need to observe **startup**, **steady state**, or a batch phase?
3. Is the data truly representative?
4. How many threads/workers exist, and which threads matter?
5. How long will the profile run, and what sensitive data needs protection?

## 3. CPU Time, Wall-Clock, Blocked Time, and Waiting Time

### 3.1. Wall-clock time

**Wall-clock** is real-world elapsed time from start to end of an operation.

~~~text
T0 ---- CPU ---- wait DB ---- CPU ---- wait sink ---- T1

Wall time = T1 - T0
~~~

Wall time is typically what users experience, though the CPU is not running during all of it.

### 3.2. CPU time

**CPU time** approximates the time a CPU actually spent executing instructions for a thread or process per the active counter. It does not count time spent waiting on network/locks in the same way.

If four workers run in parallel for 10 seconds of wall time, their combined **CPU time** can exceed 10 seconds. Therefore, never take total CPU time across multiple threads and compare it directly against wall time expecting them to match.

### 3.3. Blocked and waiting

A worker may be:

- **BLOCKED** waiting on a Java monitor lock.
- **WAITING/TIMED_WAITING** waiting on a condition, future, sleep, or queue.
- Waiting on socket, disk I/O, or native syscalls under varying states depending on JVM/OS.

Thread state is a **supporting signal**, not a complete taxonomy of every CPU/I/O/lock bottleneck. An OS-runnable thread may not actually hold a CPU at the sampling instant.

### 3.4. When to choose a CPU profile?

Use a CPU profile when:

- CPU utilization is high.
- You want to find call paths executing the most machine code.
- You want to inspect computation, parsing, encoding, loops, or serialization.

A CPU profile may **barely show** 15 seconds spent waiting on a database if no CPU ran during that wait.

### 3.5. When to choose wall-clock/off-CPU?

Use wall-clock or off-CPU profiling (when properly supported by the tool on your platform) when:

- Requests take a long time yet CPU is low.
- You suspect queues, locks, I/O, or sleep.
- You need to see waiting call paths and where time is held up.

Note that **wall-clock sampling, OS off-CPU event tracing, and JVM thread-state sampling are not identical techniques**; choose the right tool and verify that stacks cover the expected waiting interval.

### 3.6. Example: same 10 seconds, two different causes

~~~text
Case A:
  CPU busy:  9.5 s
  Wait:      0.5 s
  Wall:     10.0 s

Case B:
  CPU busy:  1.0 s
  Wait:      9.0 s
  Wall:     10.0 s
~~~

Looking only at wall time, both cases appear identical. In A, optimizing the CPU kernel is worth trying; in B, look for waiting conditions.

These illustrative numbers assume a sequential execution path for clarity, not a multi-thread CPU sum in a parallel workload.

## 4. Before Profiling: Setting a Baseline and Diagnostic Metrics

A solid baseline captures:

| Group | Metrics to record |
|---|---|
| **Workload** | Rows, bytes, filter ratio, tenant count, batch size |
| **Correctness** | Output count/checksum, schema, duplicate/missing rows |
| **Latency** | Total duration, p50/p95/p99 for requests |
| **Throughput** | Rows/s, bytes/s, operations/s |
| **CPU** | User/system CPU, CPU utilization, throttling |
| **Memory** | Live heap, allocation rate, GC count/pauses, RSS |
| **I/O** | DB query time, network bytes, disk bytes, queue lag |
| **Concurrency** | Active workers, blocked threads, queue depth |
| **Profiler** | Tool, mode, sample interval/frequency, duration |
| **Environment** | JDK/JVM, CPU, OS, build, input revision |

### 4.1. Output metrics are part of the baseline

Never optimize a transformation while forgetting to verify outputs. Example:

~~~text
Input: 5,000,000 enrollments
Expected: 5,000,000 checked
Behind-threshold: 1,240,000
Checksum: per actual data contract
~~~

If new code runs faster because it dropped 200,000 rows, that is not a valid performance improvement.

### 4.2. Defining a bottleneck

A **bottleneck** is the resource or portion of work limiting the performance goal at a specific time and workload.

- A CPU profile shows high CPU in a method; it does not yet prove optimizing that method will cut wall time proportionally.
- High allocation can trigger GC, yet if GC takes very little time, cutting allocations may barely affect latency.
- A query accounting for 90% of request latency can be the bottleneck even if the Java caller appears in only a few CPU samples.

### 4.3. Using the baseline to frame the question

Example:

> "In the 5-million-row job, 60% of CPU samples are in String parsing and object construction. If we eliminate intermediate list creation, do allocated B/row and end-to-end wall time drop while keeping results identical?"

This question is testable. "Java Streams are slow" is too broad and lacks defined scope.

## 5. Three Common Views: Top Methods, Call Tree, and Flame Graph

### 5.1. Top methods

Hypothetical data example:

| Method | CPU samples | Sample share |
|---|---:|---:|
| String parsing path | 4,200 | 42% |
| Serialization path | 2,500 | 25% |
| Sort/aggregation path | 1,500 | 15% |
| Other | 1,800 | 18% |
| **Total** | **10,000** | **100%** |

Top methods help frame follow-up questions, but do not guarantee equal invocation counts or self execution time. Check whether the table shows **self samples**, **inclusive samples**, or another counter.

### 5.2. Call tree

~~~text
runReport()
  |
  +-- loadRows()
  |     +-- executeQuery()
  |     +-- decodeRow()
  |           +-- parseNumber()
  |
  +-- transform()
  |     +-- filterRows()
  |     +-- groupByCourse()
  |
  +-- writeReport()
        +-- serialize()
        +-- sendToStorage()
~~~

A call tree shows **where a method was called from**. A method consuming heavy CPU when called via path A but rarely via path B may need optimization specific to A.

With recursion or multiple callers, profilers can display multiple nodes representing the same method under different branches.

### 5.3. Flame graph

A classic flame graph stacks call frames into rectangles:

~~~text
                +----------- parseNumber ----------+
      +------------ decodeRow -----------+         |
+--------------------- loadRows --------------------+
|                     runReport()                    |
+----------------------------------------------------+
~~~

Depending on the tool and mode:

- **Horizontal axis** represents proportion of samples or weight aggregated by stack; it is not by default a left-to-right timeline.
- **Vertical axis** represents stack depth / call relationship.
- A **wider** frame appears in more samples or carries more profile weight.
- Colors usually aid visual distinction and **do not necessarily** mean hot/cold under a universal convention.

**A flame graph does not show call counts**, and a wide frame at the bottom does not prove that method's own lines burn CPU: the cost may reside in descendants.

### 5.4. Flame chart vs. flame graph

A **flame chart** may use a horizontal time axis showing chronological order of activity. A **flame graph** merges stack samples to show weight distribution.

Do not infer "further right happened later" when looking at an aggregated flame graph.

### 5.5. Tracing a hotspot through the stack

Reading procedure:

1. Confirm whether the profile measures **CPU, wall, allocation, or locks**.
2. Pick a wide region or high-sample node.
3. Walk down from root/caller to the **business processing path**.
4. Locate where loops, parsing, copying, sorting, or temporary allocations occur.
5. Check **self vs. inclusive** to separate the method's own cost from its callees.
6. Relate it to input size, row count, and call frequency.
7. Write a re-measurable hypothesis.

Do not start by changing code in the very first method name you spot.

## 6. Self Time and Inclusive Time: Do Not Confuse the Caller with the Consumer

**Self time** (exclusive) approximates time/samples attributed directly to that method frame, excluding descendants per profiler definition.

**Inclusive time** includes time/samples of all calls beneath that method in the call stack.

### 6.1. Hypothetical example

~~~text
report()
  transform()                    inclusive 70%
    parsePayload()               inclusive 55%
      decodeUtf8()               self      40%
    aggregate()                  self      10%
  publish()                      inclusive 25%
  other()                        inclusive 5%
~~~

From this:

- **transform()** appearing in 70% of samples does not mean transform()'s own statements use 70%.
- The deeper focus should be **decodeUtf8()** or the parsing path wrapping it.
- Converting a small calculation in aggregate() from scalar to SIMD has a narrower ceiling on total job impact than expected.

### 6.2. Two ways of displaying the same cost

A call tree may report:

~~~text
transform()  70% inclusive
parse()      55% inclusive
decode()     40% self
~~~

Never add **70 + 55 + 40 = 165% CPU** and conclude the profiler is broken. Inclusive numbers **overlap along ancestor–descendant chains**. Only sum **mutually exclusive groups using the same method and same denominator**.

### 6.3. Zero self time does not mean a method is unimportant

An orchestration method may have minimal self CPU yet govern:

- How many times the parser is invoked.
- Batch size.
- Whether intermediate lists are created.
- Order of transformations.

Optimizing **the call structure and data flow** in orchestration can eliminate an entire cost branch even when its self time is near zero.

### 6.4. Inlining and stack representation

The JIT can **inline** methods, so call trees/profiles represent frames depending on tool support and JVM metadata. Stacks may omit expected frames or attribute cost to the caller.

Before concluding "method X no longer exists," account for inlining, sampling mode, native frames, symbol resolution, and the specific profiler.

### 6.5. Different profilers use different conventions

Some tools display **samples**, some **estimated CPU time**, and some **allocated bytes**. Read "self" and "total" alongside the **exact unit and denominator** reported by the tool.

Never mix **42% CPU samples** with **42% allocated bytes** as if they meant the same thing.

## 7. Timeline: Find the Right Phase Instead of Lumping Everything Together

Suppose a job has three phases:

~~~text
Time:   0s             20s           65s             90s
        |---------------|-------------|---------------|
        Load            Transform     Publish

CPU:      low               high           low
I/O:      high              low            high
Alloc:    moderate          high           moderate
~~~

A CPU profile of **transform** helps locate hot loops. Yet if the SLA goal is cutting total job duration from 90 to 60 seconds, optimizing **load** or **publish** may matter more, depending on real limits.

### 7.1. Sampling by phase

In tools with a timeline, filter windows for:

- **Startup/loading:** class loading, DB connections, parsing, data conversion.
- **Kernel:** filtering, mapping, aggregation, sorting.
- **Output:** serialization, network, disk, transactions.
- **GC/pauses:** allocation spikes and pause windows.

An aggregated profile without timeline filtering can hide the fact that a method is only hot during preparation and cold during computation.

### 7.2. Waiting between batches

A queue may leave workers idle 80% of the time because the producer feeds data too slowly. Adding SIMD to workers will not raise throughput.

Conversely, a producer may block on a full bounded queue because the sink is slow; the producer's CPU profile will look quiet even while the system is stalled.

Measure **queue depth, wait time, and throughput per stage** to locate the true rate limiter.

### 7.3. Inspect peaks, not just averages

Small batches may run smoothly, while batches containing large records can cause:

- Unusually slow parsing.
- Allocation spikes.
- Triggered GC or sort/spill.
- Exceeding byte limits before hitting row-count limits.

Sample multiple representative batches, recording both **row counts and bytes**; never collapse disparate batches into one average.

## 8. Capturing JVM Execution Profiles with Java Flight Recorder

**Java Flight Recorder (JFR)** is a built-in event/observation mechanism in compatible JDKs. With **JDK 17**, you can use JFR and the **jfr** CLI tool, paired with **Java Mission Control (JMC)** for visual analysis.

JFR is suited to observing many event categories:

- Execution samples and thread details.
- GC, heap, class loading, and JIT compilation per config.
- Allocation events, synchronization events, and I/O events when enabled.
- Timelines for correlating job phases.

**Not every event is captured under every setting.** Recorded metrics depend on the JDK, event settings, duration, and how the workload runs.

### 8.1. Recording from launch

Example for a packaged JAR:

~~~text
java -XX:StartFlightRecording=filename=diagnostics.jfr,settings=profile,dumponexit=true -jar application.jar
~~~

Prerequisites:

- Application runs on a JDK/JVM with JFR.
- Appropriate file path, write permissions, and disk space.
- `profile` settings permitted in the environment.
- Startup flags and launch path match the real program.

**settings=profile** typically enables richer observation than lower-detail presets, so assess overhead. Never assume the same settings file is safe for every latency-sensitive service.

### 8.2. Starting a recording on a running process

On a host with a compatible **jcmd** and permission to attach to the target JVM, for example:

~~~text
jcmd <pid> JFR.start name=diagnostics settings=profile duration=60s filename=diagnostics.jfr
~~~

**`<pid>`** is a placeholder for the real Java process PID, **not a literal shell string**. Use **`jcmd -l`** in authorized environments to list Java processes.

Attach permissions, container PID namespaces, and security policies can prevent `jcmd` from working in some environments.

### 8.3. Reading with `jfr`

On a JDK providing the **`jfr`** tool:

~~~text
jfr summary diagnostics.jfr
~~~

This displays event types, counts, and file info. To inspect a specific event type:

~~~text
jfr print --events jdk.ExecutionSample diagnostics.jfr
~~~

With many samples, output can be huge; use filters or a visual analyzer. If an event does not appear, **do not conclude it never happened**: it may have been disabled, missed by sampling, or outside the recording window.

### 8.4. Opening in JMC

With Java Mission Control installed and compatible with the JFR file:

1. Open **diagnostics.jfr**.
2. Inspect **overview/timeline** for abnormal CPU, GC, I/O, or thread-state windows.
3. Inspect **method profiling / execution samples** and call stacks.
4. Filter by threads or time windows relevant to the job.
5. Check allocation/GC events if recorded.
6. Document hotspots and hypotheses before changing code.

Tab/menu names in JMC can change across versions. JMC helps display data; it does not guarantee profiling captured enough evidence for a hot method.

### 8.5. Strengths and limitations

JFR integrates naturally with the JVM ecosystem and combines multiple event types on one timeline. However:

- **CPU sampling** does not directly show all I/O waits.
- It may lack granularity to tell whether a tight CPU loop is cache-bound or instruction-pipeline-bound.
- Allocation/sampling events may not record every small object accurately.
- Recordings add overhead and can contain sensitive info in stacks, classes, exceptions, or event context.

For subtle hotspots, you may need other profilers, controlled benchmarks, or hardware performance counters; do not force JFR to answer every question.

## 9. Sampling Profilers, async-profiler, and Event Mode Semantics

Beyond JFR, sampling profilers can generate flame graphs and support different data types. **async-profiler** is widely used on Java/HotSpot applications, offering CPU, allocation, lock, and wall modes depending on version and OS.

### 9.1. CPU sampling

A CPU-mode profile targets stacks where CPU is executing. When **StringLatin1.indexOf**, **HashMap.putVal**, a sort, or application code appears in many samples, trace back callers to learn **why the workload invokes that path so often**.

Never infer that a method sampled 40% of the time accounts for 40% of request wall time.

### 9.2. Allocation profiling

An allocation profile focuses on **where memory/objects are allocated**; an allocation flame graph may display **allocated bytes**, not CPU time.

Example:

~~~text
runJob()
  normalizeRows()
    createDto()          many allocated bytes
    createTemporaryList()
~~~

If each row creates three intermediate objects, allocations can scale with N. However:

- High allocation does not automatically mean GC is the bottleneck.
- Low allocated bytes does not automatically mean low RAM/RSS.
- One small long-lived object causes a different retention problem than many short-lived objects.

### 9.3. Lock profiling

Lock/monitor profiling helps locate contention call paths and timing within the tool's supported scope.

A method suffering lock contention need not burn high CPU. Optimizing arithmetic inside a method while threads mostly **wait for the lock** may not improve throughput.

### 9.4. Wall/off-CPU sampling

When wall latency is high yet CPU is low, wall or off-CPU modes help find stacks where threads wait.

Collection mechanisms differ greatly among:

- Sampling all threads by wall clock.
- Capturing OS context-switch/off-CPU events.
- Observing Java monitors or virtual-thread events.

Always read the exact definition of the mode in use, because visually similar charts with identical colors/widths can represent **completely different quantities**.

### 9.5. Operation and risks

Depending on the async-profiler version, launch flags, attach permissions, perf events, kernel settings, and option names vary. Follow documentation for the **exact tool version** rather than copying unverified commands from another environment.

Never aggressively crank up sampling frequency in production before evaluating CPU overhead, recording size, and data policies.

### 9.6. Cost attributed to native/JIT runtime

Stacks can include JIT-compiled frames, GC, native methods, or drivers. Do not assume all Java costs appear under application class names. Missing symbols or inlining can leave unresolved frames.

Combine:

- Profiler stacks and source line numbers when available.
- Row/byte/call counts.
- GC/JIT events.
- Small benchmarks verifying transformations.

## 10. From Call Stack to Costly Loops

A hotspot named **processBatch** is only a starting point. To know which loop to change, identify the **unit of work** being repeated and the data flowing through it.

### 10.1. A typical call path

~~~text
ReportJob.run()
  -> EnrollmentRepository.load()
  -> ProgressMapper.normalize()
  -> ProgressService.process()
       -> Stream.filter()
       -> Stream.map()
       -> Collectors.groupingBy()
  -> JsonSerializer.write()
~~~

If CPU profiling is wide at **Collectors.groupingBy**:

- How many rows?
- What is the cardinality of `courseId`?
- How many objects are created per row?
- Are hash keys or string conversions repeated?
- Are we regrouping from scratch on every request?
- Could a database **GROUP BY** query replace this processing path?

If allocation profiling is wide at **Stream.map**, check whether `map` allocates intermediate objects whose materialization can be avoided.

### 10.2. Counting work with formulas

For a loop over N rows where each row parses K fields:

\[
W_{\mathrm{parse}}\approx N\times K
\]

if each field is parsed once.

If code accidentally re-parses 5 fields on **every** comparison between two rows during a sort, parse count grows substantially, potentially scaling like:

\[
O(N\log N)\times K
\]

for a standard comparison sort, depending on distribution and implementation.

Profilers show where code is hot; **counting units of work** explains why it is hot and reveals opportunities to eliminate work.

### 10.3. Loop fusion: avoiding unnecessary extra passes

Suppose you need **sum** and **count of progress < 40**.

Two-pass approach:

~~~text
Pass 1: scan N elements to compute sum
Pass 2: scan N elements to count low progress
~~~

One-pass approach:

~~~text
Pass 1:
  sum += progress
  if progress < 40: behind++
~~~

Both are **O(N)**, yet read counts and loop coordination costs differ. One pass is not universally faster because vectorization, branch/cache effects, or data reuse needs can differ; always measure.

### 10.4. Avoiding intermediate collections

~~~text
Input rows
  -> filter to List A
  -> map to List B
  -> group to Map C
  -> serialize
~~~

If only the final aggregate is needed, List A and List B may be unnecessary temporaries. However, if another reader or audit requirement depends on them, dropping them must respect usage contracts.

### 10.5. Tracing back expensive conversions

A CPU hotspot in **Integer.parseInt** can come from:

1. Numeric data stored as Strings.
2. Each transformation re-parsing Strings from scratch.
3. Multi-stage pipelines parsing the same field multiple times.

Options worth testing:

- Parse/validate **once at the ingestion boundary**.
- Keep canonical numeric data as int/long/float as appropriate.
- Avoid serializing then re-parsing between internal stages.
- Read numeric columns directly from JDBC rather than via String when the schema is numeric.

**Never switch to a faster parser if malformed data or bounds/overflow checks are silently skipped.**

### 10.6. Call count vs. cost per call

A method called 20 million times at 50 ns each can burn more CPU than a method called 5 times at 5 ms each. Sampling shows distribution, whereas profilers with invocation counts/tracing or counters help distinguish the two.

When inspecting a hotspot, write:

\[
\text{Total cost}\approx\text{Call count}\times
\text{Cost per call},
\]

remembering this is an **approximation**: JIT, caches, data, and concurrency can change cost per call.

## 11. Java 17 Example: Finding and Eliminating an Intermediate List

To illustrate a testable experiment, we use in-memory progress data, excluding database and I/O time.

### 11.1. Business contract

Input is a valid collection of `Enrollment` records, each having:

- **courseId**: course identifier.
- **progress**: integer from 0 to 100.
- **notes**: cold metadata, unused by this calculation.

Output includes:

- Enrollment count.
- Total progress.
- Number of enrollments with progress **less than 40**.

Computations treat input data as immutable for the duration of the operation; source state is never modified.

### 11.2. Program with alternative implementations

File **ProgressDiagnosticsDemo.java**, using standard Java 17 APIs:

~~~java
import java.util.List;

public final class ProgressDiagnosticsDemo {
    public record Enrollment(int courseId, int progress, String notes) {}
    public record Summary(long count, long total, long behind) {
        public double average() {
            return count == 0 ? Double.NaN : (double) total / count;
        }
    }

    // First option: build a temporary List to count items below threshold.
    public static Summary withIntermediateList(List<Enrollment> rows) {
        List<Enrollment> behind = rows.stream()
            .filter(e -> e.progress() < 40)
            .toList();

        long total = rows.stream()
            .mapToLong(Enrollment::progress)
            .sum();

        return new Summary(rows.size(), total, behind.size());
    }

    // Alternative: sum and count in a single scan.
    public static Summary onePass(List<Enrollment> rows) {
        long total = 0L;
        long behind = 0L;

        for (Enrollment e : rows) {
            int p = e.progress();
            total += p;
            if (p < 40) {
                behind++;
            }
        }
        return new Summary(rows.size(), total, behind);
    }

    // SoA option: progress values already stored in int[].
    public static Summary fromPrimitiveColumn(int[] progress) {
        long total = 0L;
        long behind = 0L;

        for (int p : progress) {
            total += p;
            if (p < 40) {
                behind++;
            }
        }
        return new Summary(progress.length, total, behind);
    }

    public static void main(String[] args) {
        List<Enrollment> rows = List.of(
            new Enrollment(10, 0, "a"),
            new Enrollment(10, 20, "b"),
            new Enrollment(11, 39, "c"),
            new Enrollment(11, 40, "d"),
            new Enrollment(12, 100, "e")
        );

        int[] progress = {0, 20, 39, 40, 100};
        Summary baseline = withIntermediateList(rows);
        Summary fused = onePass(rows);
        Summary soa = fromPrimitiveColumn(progress);

        if (!baseline.equals(fused) || !fused.equals(soa)) {
            throw new AssertionError("Implementations are not equivalent");
        }
        if (baseline.count() != 5L ||
                baseline.total() != 199L ||
                baseline.behind() != 3L) {
            throw new AssertionError("Sample metrics are incorrect");
        }

        System.out.println(baseline);
        System.out.println("Average: " + baseline.average());
    }
}
~~~

With **JDK 17**, learners can save and run:

~~~text
javac ProgressDiagnosticsDemo.java
java ProgressDiagnosticsDemo
~~~

Expected logical output:

~~~text
Summary[count=5, total=199, behind=3]
Average: 39.8
~~~

This is a **correctness verification** example. It is not a reliable benchmark because the dataset is tiny and lacks warm-up/forks.

### 11.3. Hypotheses to profile

With millions of elements and repeated calls to the first path:

- **withIntermediateList** may allocate a temporary `List` holding references to below-threshold `Enrollment`s.
- It executes two Stream terminal operations, potentially scanning the data twice.
- **onePass** eliminates the temporary `List` and sums/counts in one pass.
- **fromPrimitiveColumn** avoids `Enrollment` object indirection in the hot loop, though it **excludes the cost of building `int[]` from `List`**.

Never claim which option is fastest before measuring. The JIT may optimize Streams, the temporary `List` might be small, and caches can shift differences away from expectations.

### 11.4. Where should profiles show signals?

If sample/allocation profiles confirm the suspicion, you may observe traces like:

~~~text
withIntermediateList()
  stream/filter/toList
  mapToLong/sum
~~~

or Java library frames under other names depending on JDK, JIT, and profiler. Tools are not guaranteed to show this exact call sequence because of inlining and optimizations.

To verify:

1. Check **row counts and outputs** across all three options.
2. Capture CPU and allocation profiles on representative input.
3. Use **JMH** to benchmark hot kernels on prepared data rather than a single `main()` run.
4. Also measure `List → int[]` conversion if the app must convert per request.
5. Measure the full pipeline from data source to output before shipping to production.

### 11.5. Separating two kinds of optimization

**Removing unnecessary transformations:** replacing two-pass + temporary `List` with one pass while keeping `List<Enrollment>`. This is a **compute-flow** change.

**Changing representation:** using `int[]` or SoA instead of an object list. This is a **data-layout** change with conversion cost, lifecycle, and API compatibility implications.

Measure both changes independently before combining them so you know whether gains come from **fewer passes** or **less indirection/memory traffic**.

## 12. Reading Allocation Profiles to Find Garbage-Generating Transformations

Allocation profiles are especially informative when pipelines use Streams, lambdas, DTOs, boxing, parsers, or serializers.

### 12.1. Objects per row

Suppose each row creates:

~~~text
1 DTO
1 intermediate String
1 boxed Integer
1 collection Node
~~~

For N rows, object creations can scale as **O(N)**. Yet this is an **illustrative model**, not a rule that the JVM allocates four objects per row: escape analysis, String handling, caching, and runtime optimizations alter actual allocations.

Measure with an allocation profiler and report **allocated bytes/row or B/op** matching the work scope.

### 12.2. Boxing/unboxing on the hot path

~~~java
List<Integer> scores = new java.util.ArrayList<>();
for (int p : progress) {
    scores.add(p);
}
~~~

This path can trigger boxing and store many references, though exact allocations depend on values, collection implementation, and optimizations. An **`int[]`** holds primitive payloads with far less per-element object overhead, while requiring explicit null/presence rules if missing values are allowed.

Never conclude from profiling a **pre-built `List` scan** that building the `List` had zero allocation cost. Measurement boundaries must cover the work you intend to evaluate.

### 12.3. Intermediate strings

Example:

~~~text
CSV input
  -> split row into Strings
  -> parse numeric field
  -> format same value as String
  -> parse again
  -> aggregate
~~~

Repeated split/format/parse steps burn CPU and allocate. A canonical numeric representation at ingestion helps cut redundant conversions.

However, production CSV parsers must still handle escaping/quotes/encoding properly; **never replace them with unchecked manual `String.indexOf` hacks just to shave nanoseconds**.

### 12.4. Allocation hotspots vs. retention hotspots

Short-lived objects allocated heavily may have little effect on post-GC heap. A cache holding 50,000 objects long-term can cause high retained heap even when current allocation rate is low.

| Question | Tool type |
|---|---|
| Which objects are created often? | Allocation profiler |
| Which objects remain alive and retain others? | Heap dump / heap analyzer |
| Is GC consuming time? | GC logs, JFR GC events |
| How much native/RSS memory does the process use? | JVM/OS/native memory metrics |

Do not conclude there is a memory leak from an allocation table alone; examine **retained objects and lifecycle**.

### 12.5. GC and pauses

If GC takes significant wall time, inspect allocation sources and object lifetimes. Reducing intermediates, tuning batch sizes, or shortening retention helps, whereas blindly tweaking GC flags before understanding the workload does not.

A profile with GC events helps relate:

~~~text
Large batch -> allocation spike -> GC pause -> p99 rises
~~~

Treat this as a hypothesis to verify on a timeline, not an automatic explanation for every pause.

## 13. Reading Hotspots to Distinguish Sort, Hash, Parse, and Copy

In data systems, profiler signatures commonly suggest different questions.

### 13.1. Hotspots in sort/comparator

If most CPU sits in a comparator:

- Is it calling parse/regex/string normalization inside the comparator?
- Is it recomputing sort keys repeatedly?
- Do we need a **full sort** or only top-k?
- Is the data already ordered/indexed at the source?
- Does the comparator uphold its contract and total ordering?

A general comparison sort costs **O(N log N)**. If you only need the top 20 of one million items, a top-k structure or source `ORDER BY/LIMIT` query can cut work, subject to measurement.

### 13.2. Hotspots in HashMap/grouping

If CPU sits in hash/equals/put:

- What is the key cardinality?
- Is a new String key constructed per row?
- Can `courseId` be encoded as a stable integer?
- Can we group over pre-sorted/partitioned data?
- Is a shared Map causing thread contention?

Never switch blindly to array indexing by ID if IDs span a huge or sparse domain, as that wastes memory or introduces mapping bugs.

### 13.3. Hotspots in parsing

If parsing burns heavy CPU:

- Can typed values be read directly from the driver?
- Is the same field parsed multiple times?
- Are null/encoding/version policies clear?
- Should text JSON/CSV move to an appropriate binary/columnar format?

Do not rush to change system-wide formats when one redundant parse call is the culprit.

### 13.4. Hotspots in copy/arraycopy

If profiling highlights **`System.arraycopy`** or copying paths:

- Are collections resizing repeatedly?
- Are batches copied before every stage?
- Is a true immutable snapshot needed, or just a read-only view?
- If converting AoS → SoA once, how long is it reused?
- Do data-race/ownership rules actually require the copy?

**Never delete a copy merely because it uses CPU** if that copy enforces an independent snapshot boundary or thread-safe lifetime across threads.

### 13.5. Hotspots in serialization

If outputs are huge, the serializer can consume more CPU or allocations than the compute kernel. Check:

- Are unused fields being serialized?
- Are full results returned when the client only needs top-k?
- Can output be streamed in batches?
- Are format/encoding/compression suitable?
- Is the network or sink the actual bottleneck?

Changing the compute loop without shrinking serialized bytes may leave latency unchanged.

### 13.6. Hotspots in loggers/metrics

Logging one line per row in a hot loop builds strings, locks queues, and triggers I/O. Aggregating logs per batch is often worth trying if audit contracts allow it.

Never disable required audit/security logging just to make benchmarks look fast; separate mandatory logs from excessive debug noise.

## 14. CPU Hotspots Do Not Automatically Mean Arithmetic Bottlenecks

A **`for`** loop can accumulate many CPU samples while performing just a few additions. The limiter may be **memory access**, not arithmetic operation count.

### 14.1. Arithmetic intensity

One way to reason is useful operations per byte transferred across memory levels:

\[
I=\frac{\text{useful operations}}
        {\text{bytes transferred}}
\]

A kernel summing elements of a large **`float[]`** has low arithmetic intensity. If memory bandwidth is saturated, adding SIMD instructions or threads may not raise throughput.

This is a roofline reasoning framework, **not an actual bandwidth measurement**. Check real data movement, cache levels, memory bandwidth, and CPU counters with appropriate tooling.

### 14.2. Cache misses and locality

~~~text
AoS object references:
  rows[] -> object A -> progress
         -> object B -> progress
         -> object C -> progress

SoA primitive:
  progress[] [p0 p1 p2 p3 p4 ...]
~~~

A primitive array lets the CPU read values contiguously. A scattered object graph can increase pointer chasing and cache misses. However:

- Contiguous C/C++ struct AoS differs from Java 17 arrays of object references.
- If a kernel reads **most fields of every record**, AoS may fit well.
- JVM/JIT and heap layout can shift actual results.
- Converting layouts also costs CPU and memory.

Only profiling on representative inputs shows whether locality gains justify the tradeoff.

### 14.3. Signs potentially tied to memory bandwidth

- Throughput scanning large arrays barely scales with added threads.
- CPU usage is high while the loop performs minimal math per byte.
- Performance shifts sharply with working-set size.
- Hardware counters, when available, show high cache misses or bandwidth.

**Never conclude memory-bound from a wide method in a CPU flame graph alone.** Flame graphs show where the CPU executes; confirming hardware limits can require `perf`/hardware counters, size-sweep experiments, or bandwidth modeling.

### 14.4. Layout conversions must be measured at both boundaries

~~~text
Path A: Object graph -> object kernel

Path B: Object graph -> convert SoA -> SoA kernel
~~~

If SoA is reused thousands of times, conversion cost amortizes. If used once, conversion can exceed scan savings.

Profile **convert** and **kernel** separately, then measure **end-to-end**, never reporting kernel-only speed as if conversion were free.

### 14.5. False sharing risk

Two workers writing distinct variables on the same cache line can trigger inter-core cache-coherence traffic. If profiling shows throughput degrading as threads increase, investigate false sharing alongside lock contention.

Proving it requires controlled data structures and experiments. Never sprinkle padding everywhere on pure guesswork.

## 15. Hot Loops in SoA, ECS, and Batch Processing

### 15.1. SoA: check which columns are actually touched

An SoA layout has:

~~~text
entityId[]     [id0 id1 id2 ...]
positionX[]    [x0  x1  x2  ...]
positionY[]    [y0  y1  y2  ...]
velocityX[]    [vx0 vx1 vx2 ...]
velocityY[]    [vy0 vy1 vy2 ...]
displayName[]  [s0  s1  s2  ...]
notes[]        [n0  n1  n2  ...]
~~~

`MovementSystem` only reads **positionX/Y** and **velocityX/Y**. If profiling shows it also:

- Deserializes `displayName` per entity,
- Looks up `notes` by ID inside the inner loop, or
- Builds a full DTO per element,

then **hot/cold data splitting** or **column-only projection** matters more than optimizing the addition itself.

### 15.2. Chunk-based processing

~~~text
Chunk 0 -> 4,096 entities -> process
Chunk 1 -> 4,096 entities -> process
Chunk 2 -> remaining entities -> process
~~~

When tuning chunk size, profiles may show:

- Too small chunks: high scheduler/call overhead or large queues.
- Too large chunks: higher cache pressure, latency, and peak memory.
- Too many workers: contention or memory-bandwidth limits.

There is no single optimal chunk size across all entity types or hardware. Real data and kernels decide.

### 15.3. ECS: tracing work outside the system kernel

In Entity–Component–System, a profile may widen at:

~~~text
World.update()
  -> query matching archetypes
  -> gather chunks
  -> MovementSystem.processChunk()
  -> publish structural changes
~~~

If **query matching archetypes** burns heavy CPU recomputing conditions every frame, optimizing `processChunk` loops will barely help.

If **structural changes** dominate because entities constantly switch archetypes, measure component migration/chunk-move cost rather than only steady-state kernel loops.

### 15.4. ID mapping and generation

An optimization might cache physical offsets/addresses to avoid lookups, yet when entities move or chunks are reused, stale offsets break.

**Never use a performance profile as an excuse to drop generation checks or ownership** if stale handles could read the wrong entity. Before accepting any speedup, preserve ID mapping and lifecycle integrity.

### 15.5. SIMD and hotspot metrics

A multiply/add loop over contiguous data may be vectorized by the JIT under certain conditions. However:

- Flame graphs do not prove SIMD instructions are running.
- Scalar loops can already be heavily JIT-optimized.
- Masks/tail handling for remainders add overhead.
- Cache/memory bandwidth may dominate once math speeds up.

Verifying real SIMD requires tools inspecting generated machine code/counters for the target runtime plus controlled benchmarks. Conclusions must separate **vectorization hypotheses** from **observed evidence**.

### 15.6. Fusing transformations must preserve contracts

Before fusing filter/map/group:

1. Check whether ordering matters.
2. Do stages have side effects?
3. Must validation run before emitting any output?
4. Does another consumer rely on an intermediate stage?
5. Are error-handling / partial-success semantics different?

A fused pipeline may run faster yet be harder to roll back if it computes and writes side effects to a target sink simultaneously. Never change semantics for a prettier score.

## 16. Distinguishing Algorithmic Heat from Representation Heat

A hotspot can stem from an algorithm with unsuitable complexity, or a layout forcing the same algorithm to touch too many bytes.

### 16.1. O(N²) algorithms

~~~java
for (Enrollment a : rows) {
    for (Enrollment b : rows) {
        if (a.studentId().equals(b.studentId())) {
            // Process items sharing the same studentId.
        }
    }
}
~~~

This illustrates all-pairs matching. For large N, comparisons grow as **O(N²)**.

An index by `studentId`, sort + group, hash join, or partitioning can cut pairs examined, depending on ordering and data constraints.

**Never ignore algorithmic complexity just to optimize inner-loop cache locality.** Switching to SoA does not fix comparing every pair.

### 16.2. O(N) algorithms with high read amplification

A scan over N records may touch large unused metadata. SoA or hot/cold splitting can improve bandwidth and cache locality.

To evaluate whether it helps:

- Count fields actually needed.
- Measure working set and bytes touched.
- Profile CPU/caches if tools are available.
- Account for normalization, layout conversion, updates, and snapshots.

### 16.3. Calling services inside a loop

~~~text
for each enrollment:
    query student by ID
    query course by ID
    compute progress
~~~

This can be **N+1** or worse in network/database round-trips. Java CPU profiles may look cool while wall time is huge.

Fixes may include SQL projections, proper joins, batch lookups, caching, or reading exact key sets. Before writing SIMD, measure **query count and I/O wait time**.

### 16.4. Re-sorting on every top-k request

If an API needs the top 20 learners by score and sorts a million records in app memory each time, a source `ORDER BY/LIMIT` index, top-k selection, or event-updated projection can cut work.

Preserve tie-break order, snapshot consistency, and tenant authorization; never optimize by returning a different top-k.

### 16.5. Inference table

| Profile evidence | Hypothesis worth testing | Re-measure |
|---|---|---|
| Inner loop executes too often | Algorithmic complexity, N+1 | Call count, query count, wall time |
| `HashMap` key creation hot | Redundant key allocation, high cardinality | CPU, allocated B/row, correctness |
| Primitive array scan dominates CPU | Cache/bandwidth or multiple passes | N, bytes, counters, throughput |
| `Stream.toList` allocations high | Unnecessary intermediate collection | B/op, GC, kernel latency |
| Sort/comparator hot | Recomputing sort keys, full sort vs. top-k | Result ordering, CPU, memory |
| Network wait dominates wall | N+1, large payloads, slow sink | Round-trips, bytes, p95 |
| Lock contention | Shared state / critical sections | Blocked time, scaling, correctness |
| GC pauses coincide with p99 | Object churn / retention | GC/JFR, allocations, live heap |

This is a **hypothesis matrix**, not a guaranteed one-to-one mapping. Validate every change against concrete data.

## 17. Controlled Measurement: Before and After Optimization

### 17.1. Lock the baseline

Keep constant:

- Same source commit or explicit diff.
- Same JDK/JVM flags.
- Same input size, distribution, and schema.
- Same worker/thread count and batch policy.
- Same database/network setup or reproducible test harness.
- Same output correctness criteria.

### 17.2. Change one hypothesis at a time

For example, Step A only removes the intermediate `List` while keeping the object list.

Step B then converts to primitive SoA.

If you change layout, sorting algorithm, Java version, and thread count all at once, post-change profiles cannot tell which variable drove the difference.

### 17.3. Using JMH in the right place

**JMH** helps measure an isolated Java hot method with warm-up, measurement iterations, and multiple JVM forks. Use JMH to test loop/operation cost relatively free of external I/O.

However:

- JMH measurements exclude setup costs inside **`@Setup(Level.Trial)`**.
- Microbenchmark CPU cache/JIT behavior can differ from production.
- A batch-processing method reports **`ns/op`** per batch, not per row.
- If the benchmark fails to consume outputs, the JIT may eliminate the computation.

**Profiling finds where to ask; JMH tests a mechanism; end-to-end benchmarks verify real value.** All three serve distinct roles.

### 17.4. Amdahl's Law and ceiling of gains

Suppose the target kernel takes **p = 20%** of sequential pipeline wall time and speeds up **s = 2x**.

By Amdahl's model:

\[
S_{\mathrm{total}}=
\frac{1}{(1-p)+p/s}
=\frac{1}{0.8+0.1}
\approx1.11.
\]

Under these simplified assumptions, the whole pipeline speeds up by only ~11%, not 2x.

In systems with overlapping pipeline stages, multi-threading, queues, and shared resources, the formula is only a reasoning guide. **CPU sample share does not automatically equal wall-clock fraction p in Amdahl's formula.**

### 17.5. Repeated runs and interpreting noise

For JVM benchmarks, check:

- Enough warm-up so JIT stops visibly drifting.
- Long enough measurement iterations.
- Multiple JVM forks for microbenchmarks.
- Scores, error bounds, units, and run-to-run variance.
- CPU scaling, thermal throttling, background activity, and container quotas.

A 1–2% difference inside large variance is not enough to declare a reliable win.

### 17.6. Comparing bytes processed

Do not just report "took 100 ms." Report:

~~~text
5,000,000 rows
140 MB input
140 MB output
CPU profile window: 60 s
End-to-end: 180 s
~~~

These figures are **illustrative format examples**, not lesson measurements. Real bandwidth/throughput must come from real data and matching time denominators.

### 17.7. Prioritizing the slowest remaining path

After optimizing parsing, another hotspot such as serialization may become the new limiter. Diagnostics is **iterative**:

~~~text
Baseline -> Profile -> Hypothesis -> Change
     ^                                  |
     |                                  v
     +---- Correctness + New profile + Benchmark
~~~

Stop optimizing a method once it is no longer the bottleneck or end-to-end gains fall below maintenance cost.

## 18. Reading Profiles of Multi-Threaded Applications

### 18.1. Process-wide samples vs. a single worker

A JVM-wide CPU chart merges many threads. If it includes:

~~~text
10 data-processing threads
2 network threads
GC threads
JIT compiler threads
other runtime threads
~~~

filter by thread group/stack to distinguish business logic from runtime activity.

A method appearing wide because all workers run it can be **normal healthy utilization** when CPUs are busy doing useful work, not automatically a bug.

### 18.2. Throughput and wall latency

When raising workers from 2 to 8:

- Total kernel CPU samples may rise.
- Throughput may rise, stay flat, or fall.
- Per-request p95 wall latency may worsen if contention/queueing grows.

Never judge from sample counts alone. Compare **rows/s, p95/p99, queue depth, CPU utilization, and memory bandwidth**.

### 18.3. Shared mutable state

Multiple workers aggregating into an unsynchronized shared **`HashMap`** can introduce data races. Heavy locking may be correct yet cause contention.

Options:

- Per-worker private accumulators merged afterward.
- Key partitioning/sharding.
- Concurrent containers when contracts match.
- Batch aggregation to reduce lock acquisitions.

However, **reordering floating-point reductions** can change rounding error. Check tolerances or use appropriate arithmetic.

### 18.4. Producer/consumer with bounded queues

A pipeline:

~~~text
Reader -> bounded queue -> Workers -> Sink
~~~

can stall at any stage. Measure **per-stage service time** and **queue wait time** rather than reading CPU flame graphs alone.

If the reader blocks on a full queue, speeding up the reader fills the queue even faster; optimize the consumer/sink or tune concurrency instead.

### 18.5. Long GC pauses and coordinated omission

If a load generator sends a new request only after the previous one completes, it sends fewer requests during slow periods and **underestimates latency distributions** compared to an independent schedule.

When diagnosing service p99, understand how the load generator drives traffic and whether it omits unresponsive intervals. JVM profiling alone cannot fix flawed end-to-end latency measurement.

## 19. Diagnosing Without Harming the System

Production profiles are valuable because data and load are real, yet operational safety comes first.

### 19.1. Profiling overhead

Short sampling intervals, heavy event sets, or overly detailed stacks can:

- Raise CPU usage.
- Increase allocations and JFR disk writes.
- Hurt latency.
- Generate excessive log/recording volume.

Before increasing detail, test in staging or on a single canary instance under representative traffic, measure overhead, and bound recording duration.

### 19.2. Privacy and security

Recordings can contain:

- Class/method/stack names.
- File paths and thread names.
- Exception messages, labels, and event contexts.
- Plugin/custom event payloads.

Never upload production recordings to public sharing services. Enforce read permissions, retention windows, encryption, and deletion policies per organizational standards.

### 19.3. Never perform unsafe "environment cleanup"

Never disable security logging, pause GC, flush OS caches in production, or turn off data validation just to produce nicer benchmark numbers.

If you need a low-noise environment, use an **isolated test environment** instead of stripping protections in production.

### 19.4. Capturing the incident window

A peak-traffic incident may not reproduce late at night. When profiling:

- Record timestamps, input sizes, version, and traffic.
- Capture with appropriate tooling during the symptom window.
- Correlate against metrics and traces.
- Restrict conclusions to the data actually collected.

### 19.5. Stopping recordings and cleanup

Configure explicit durations, storage paths, and quotas. Ensure recordings stop, files move to authorized storage, and profiler resources are released. A recording left running indefinitely creates ongoing overhead unrelated to the original issue.

## 20. Case Study 1: CPU Hotspot Caused by Repeated Data Parsing

### 20.1. Symptom

A job ingests 3 million CSV rows with columns:

~~~text
enrollmentId,courseId,progressPercent,updatedAt
~~~

It groups by `courseId` and computes average `progressPercent`. Total elapsed time scales steeply with file size; CPU utilization is high during transform.

### 20.2. Hypothetical evidence

CPU profiling highlights hot paths such as:

~~~text
ReportJob.transform
  -> GroupingHelper.process
       -> parseCourseId
       -> parseProgress
       -> createKeyString
       -> HashMap.computeIfAbsent
~~~

Allocation profiling also shows many temporary Strings and wrappers.

**This is a hypothetical analysis example**, not real profiler output. Exact frame names vary by JDK and parser.

### 20.3. Root-cause analysis

The team discovers:

- Validation parses `progress` from String.
- Filtering re-parses `progress` again.
- Grouping constructs a new String key from `courseId`.
- Report emission converts it back to String again.

**The root cause may not be `Integer.parseInt` itself**, but multiple stages failing to share a normalized representation.

### 20.4. Improvement design

~~~text
CSV parser
    |
    v
Validate + convert once
    |
    v
Canonical batch:
  courseIds[]     int[B]
  progresses[]    int[B]
  validMask       if nullable needed
    |
    v
Group/reduce -> output
~~~

Keep using the standard CSV parser that handles quoting/escaping properly; never drop validation for speed.

### 20.5. Verification

Before and after must preserve:

- Identical row counts, including error-row handling.
- Identical null, encoding, and `courseId` formatting rules.
- Identical sums/counts per course.
- Identical integer overflow policy.
- Target RAM footprint.

Re-measure:

- Parse count and matching CPU samples.
- Allocated bytes/row.
- Transform phase wall time and **whole-job wall time**.
- Peak memory, batch count, and output write duration.

### 20.6. When the optimization is not worth it

If CSV parsing is only 5% of total job time while 80% is spent reading remote object storage, optimizing parsing will barely move the SLA. Prioritize source I/O limits or concurrency instead.

## 21. Case Study 2: Flame Graph Hot in an Aggregation Function

### 21.1. Symptom

An API serves a per-tenant dashboard. As data grows from 10k to 10M enrollments, p95 latency climbs sharply.

CPU flame graph shows:

~~~text
DashboardController.get()
  -> DashboardService.build()
       -> EnrollmentRepository.findAll()
       -> groupByCourse()
       -> sortRanking()
       -> serializeJson()
~~~

### 21.2. Three questions to separate

**Question A – Are we reading too much data?**

If we only need per-course aggregates yet the repository loads full entities, try an SQL projection/aggregate or analytical projection.

**Question B – Are we sorting everything unnecessarily?**

If the UI displays only the top 20, consider top-k selection or a source `ORDER BY/LIMIT` index where suitable.

**Question C – Are we creating unnecessary objects?**

If each row becomes a DTO, then a Map entry, then a ViewModel, allocation profiles reveal the transformation cost.

### 21.3. A small change may beat writing SIMD

If profiling shows most CPU in **`sortRanking()`**, yet the query needs just 20 results and the database already has a matching index, switching to top-k retrieval can eliminate massive work before tuning any inner loop.

Pushing sort into the database must preserve:

- Tenant scoping and authorization.
- Stable tie-break ordering.
- Identical filter and null logic.
- Contracted snapshot/freshness guarantees.

### 21.4. Re-checking the profile

After the change, if `sortRanking` disappears from the flame graph yet p95 remains high due to **`serializeJson`**, the new profile points to the next bottleneck.

**Hotspots do not stay fixed.** Eliminating one costly stage makes remaining stages account for a larger percentage even when their absolute time did not increase.

## 22. Case Study 3: Throughput Does Not Rise Even Though Workers Compute Fast

### 22.1. Model

~~~text
DB Reader -> Queue -> 8 Workers -> Queue -> Remote Sink
~~~

CPU profiling shows worker compute kernels use very little CPU. Wall elapsed time remains long.

### 22.2. Evidence to collect

| Layer | Metrics |
|---|---|
| Reader | Rows/s, fetch duration, DB query latency |
| Input queue | Depth, producer blocked time |
| Workers | CPU time, service time per batch |
| Output queue | Depth, consumer blocked time |
| Sink | Bytes/s, request latency, retries/errors |

Suppose the output queue stays full, workers block on publish, and the sink has low throughput. That points to **the sink as the current rate limiter**.

### 22.3. Why adding threads fails

If the sink only accepts 50 MB/s, adding workers can:

- Fill the queue faster.
- Increase waiting buffers.
- Raise contention and peak memory.
- Leave completed throughput flat.

Changes worth testing include shrinking output bytes, batching writes appropriately, improving compression/transport, scaling the sink, or applying backpressure depending on architecture.

### 22.4. Ownership still matters

Workers must not return a buffer to a pool before an async sink finishes using it if the sink retains references to the bytes. Optimizing away a copy prematurely can cause **use-after-return** data corruption.

Preserve lifecycle rules and sink checksums during measurement. A program that runs faster by overwriting unsent data is **invalid**.

## 23. 12-Step Guide to Reading an Execution Profile

### Step 1 – Define the user-facing symptom

Is it request p99, batch elapsed, peak memory, high CPU, or low throughput? Do not default to a CPU profiler if the main issue is waiting on a remote API.

### Step 2 – Define the scope

Record service build, JDK, host, tenant/test dataset, row count, incident window, and target phase.

### Step 3 – Choose metrics and tools

CPU samples for hot computation; wall/off-CPU for waiting; allocation for object churn; JFR timeline for GC/threads/events; hardware counters if suspecting cache/bandwidth.

### Step 4 – Capture a baseline without the profiler

Record latency, throughput, CPU, GC, heap/RSS, and DB/network metrics. This reveals whether the profiler itself distorts load.

### Step 5 – Capture a bounded recording

Pick a window covering the symptom while minimizing overhead and sensitive data exposure. Mark startup/steady-state/batch intervals.

### Step 6 – Check the timeline first

Identify phases and timestamps when CPU/GC/I/O/locks spike. Never guess from an aggregate flame graph alone.

### Step 7 – Walk from call tree to leaves

Follow caller → callee, check inclusive/self, and identify loops, parsing, copying, sorting, grouping, serialization, and waits.

### Step 8 – Quantify the work

Count rows, bytes, call counts, passes, queries, cardinality, and batches. A wide method may simply be called too often rather than costing much per call.

### Step 9 – Write a falsifiable hypothesis

Example:

> "The transform loop parses progress twice per row, inflating allocations and CPU; parsing once at the ingestion boundary will reduce B/row and phase elapsed time without changing outputs."

### Step 10 – Apply one minimal change

Preserve semantics and other variables. Avoid changing algorithm, layout, JDK, and thread count simultaneously.

### Step 11 – Verify correctness and re-measure

Compare outputs, row counts, null/0 handling, ordering, permissions, and snapshots. Capture a fresh profile under the same workload and measure end-to-end rather than a single method.

### Step 12 – Decide and archive evidence

Record kept/discarded variants, measured improvement, variance, maintenance cost, risks, and conditions requiring re-benchmarking. If evidence is insufficient, mark it **inconclusive**.

## 24. Common Misinterpretations

### "The widest frame in a flame graph is the code to fix first"

Not necessarily. It may be a caller with high inclusive time, useful CPU work, or a branch off the wall-latency critical path.

### "40% samples means 40% of request latency"

No. CPU samples, wall-clock samples, and request latency are distinct quantities. Multiple threads also complicate proportions.

### "Low CPU proves all loops are already optimal"

No. Low CPU can mean waiting on I/O, locks, or queues. A loop may still be inefficient; it simply is not the active bottleneck.

### "Allocation profilers show memory leaks"

Not directly. Allocation shows creation sites; leaks require retention/lifecycle analysis, heap dumps, or native memory tools as appropriate.

### "Few samples in method X proves X is never slow"

No. X may be brief, slow only on rare requests, missed during the window, or inlined/merged differently.

### "Red in a flame graph always means a bug"

No. Color schemes depend on the tool; width and measured metric are what matter.

### "A flame graph is a timeline"

Not for aggregated flame graphs: the horizontal axis usually groups/sorts stack samples rather than representing time. Use a timeline or flame chart for chronological order.

### "If JFR recorded no allocation events, there were no allocations"

No. Events may be disabled, missed by sampling, or outside the recording window.

### "Adding SIMD always cuts CPU time"

No. The JIT may already vectorize, masks/tails add overhead, and memory bandwidth may dominate.

### "Less GC guarantees lower p99"

No. Cost may shift to copying/parsing or increase lock/queue wait. Always measure end-to-end latency.

### "One production profile proves an optimization"

No. You need a matching-data/load baseline, correctness checks, control profile, multiple runs, and documented conditions.

### "Row counts are unnecessary if you know CPU%"

Wrong. Input volume, pass counts, and cardinality show whether a hotspot comes from **too much work** or **expensive per-unit work**.

### "Removing copies is always good"

Wrong if copying enforces snapshots, ownership, thread safety, or data preservation after source buffer reuse.

### "Another method's % rose after optimization, so it got slower"

Not necessarily. When total CPU samples drop, a method with unchanged absolute time becomes a larger percentage.

### "A fast kernel microbenchmark proves proportional end-to-end speedup"

No. Conversion, DB, network, serialization, GC, and concurrency can dominate. Measure the full pipeline.

## 25. Diagnostic Checklist Before Changing a Loop

1. Is the symptom **wall latency, CPU, memory, GC, or I/O**?
2. Did you measure a baseline on real or representative workloads?
3. Did you verify outputs and data invariants?
4. Is the profile CPU, wall, allocation, lock, or hardware counters?
5. Are sample interval and duration adequate for the target phase?
6. Can you separate startup, warm-up, and steady state?
7. Did you inspect the **timeline** before reading hotspots?
8. Are **inclusive vs. self** values interpreted properly?
9. Are methods from multiple callers or threads conflated?
10. Did you account for JIT inlining or missing native symbols?
11. How many times does the loop run, and over how many rows?
12. Is the same field parsed or serialized multiple times?
13. Are unnecessary intermediate Lists/DTOs/wrappers allocated?
14. Is there an **N+1**, nested loop, or unnecessary sort?
15. Can filtering/aggregation be pushed down to the database within contract?
16. Can passes be fused without altering side effects or order?
17. If suspecting cache issues, did you sweep multiple working-set sizes?
18. Is there cache/bandwidth evidence beyond a CPU flame graph?
19. Did you separate **layout conversion** cost from the kernel?
20. If parallel, did you measure queue wait, locks, and worker counts?
21. Does the change preserve null/0, schema, and permissions?
22. Are buffer ownership and lifecycles still sound?
23. Was profiling run with safe overhead and protected recordings?
24. Did you re-profile and re-measure end-to-end after fixing?
25. Does the gain exceed noise and justify maintenance cost?

## 26. Practice Exercises

### Exercise 1. CPU vs. wall time differences

A job takes 20 seconds wall time, during which one thread uses ~3 seconds of CPU and spends most of the rest waiting on the database.

**Question:** Should you start with a CPU microbenchmark of the addition loop?

**Hint:** No. Check DB latency, query count, and wall/off-CPU timelines first. Addition is unlikely to dominate.

### Exercise 2. Multiple threads, CPU time exceeds wall time

Four workers run in parallel for 10 seconds, each using ~8 seconds of CPU.

**Question:** What is total CPU time, and does it contradict 10 seconds wall time?

**Hint:** ~32 seconds total CPU time; no contradiction because multiple workers utilize multiple cores during the same wall interval.

### Exercise 3. Is a flame graph a time axis?

One frame sits to the right of another in an aggregated flame graph.

**Question:** Can you conclude it ran later in time?

**Hint:** No. Horizontal position in a flame graph encodes sample weight/ordering, not chronological time. Use a timeline or flame chart.

### Exercise 4. Inclusive vs. self

Method A has 70% inclusive samples; B inside A has 55% inclusive; C inside B has 40% self.

**Question:** Can you add 70+55+40 to get 165% CPU?

**Hint:** No. Inclusive counts overlap across ancestors and descendants.

### Exercise 5. Sample count vs. call count

A profiler collects 1,000 stack samples, and `parse` appears in 300 of them.

**Question:** Was `parse` called exactly 300 times?

**Hint:** No. Samples are not invocations; the method may be called far more or fewer times depending on duration and sampling.

### Exercise 6. Sampling misses

A function takes 2 microseconds and runs only three times during a 60-second recording. It does not appear in CPU samples.

**Question:** Does that prove the function never ran?

**Hint:** No. Short or rare operations can be missed by sampling.

### Exercise 7. Choosing a profiler

A service stays at 95% CPU during batches, and elapsed time grows with N.

**Question:** Which profile should you check first?

**Hint:** CPU samples/call stacks, paired with throughput and an allocation profiler if object churn is suspected.

### Exercise 8. Network waiting

Service CPU is low while p95 latency is high; most requests wait on downstream HTTP calls.

**Question:** Why can a pure CPU flame graph mislead here?

**Hint:** Off-CPU I/O wait does not appear as busy CPU. Check wall/traces/downstream latency.

### Exercise 9. Repeated parsing hotspot

A pipeline parses the same `progress` string three times: in validation, filtering, and aggregation.

**Question:** Which DOP change is worth testing?

**Hint:** Parse and validate once at the boundary, keeping canonical numeric `progress` inside the batch.

### Exercise 10. Intermediate list

A job constructs a `List` holding all elements with progress under 40, yet only needs their **count**.

**Question:** What can replace it?

**Hint:** Increment a counter in a single scan while keeping output and null semantics identical.

### Exercise 11. Counting sample data accurately

Progress inputs: 0, 20, 39, 40, 100.

**Question:** What are count, total, and behindCount if "behind" means progress < 40?

**Answer:** Count = 5; total = 199; behindCount = 3.

### Exercise 12. SoA vs. AoS

An operation only sums `progress`, while each object also carries long `notes` and `displayName`.

**Question:** Which layout hypothesis is worth measuring?

**Hint:** A primitive `progress[]` may improve locality and reduce indirection; measure conversion and end-to-end cost.

### Exercise 13. Layout conversion cost

An SoA kernel is twice as fast, yet each request must convert the whole `List` of objects into arrays and scan only once.

**Question:** Is there enough evidence to adopt SoA?

**Answer:** Not yet. Measure conversion + kernel + output on identical data and lifecycles.

### Exercise 14. Hot sort comparator

A comparator parses the same timestamp String on every comparison.

**Question:** Where can you improve?

**Hint:** Parse sort keys once and store canonical values before sorting; preserve ordering, timezones, and data maintenance rules.

### Exercise 15. Full sort vs. top-k

A screen needs the top 10 out of 2 million rows; the system sorts every row.

**Question:** What options are worth testing?

**Hint:** Top-k selection/heap or source `ORDER BY/LIMIT` with an appropriate index; preserve tie-breaks and snapshots.

### Exercise 16. HashMap hotspot

Every row builds a new String to group by `courseId`, which is actually an `int`.

**Question:** Which hypothesis should you test?

**Hint:** Use canonical `courseId` as the key when range and semantics permit; measure allocated bytes/row and hash/equals CPU.

### Exercise 17. N+1

Reading one million enrollments and looking up course title individually per row.

**Question:** Why might a CPU flame graph fail to expose the bottleneck?

**Hint:** Wall time may be spent waiting on DB. Measure query count and round-trips; consider joins/projections/batch lookups.

### Exercise 18. GC and allocations

An allocation profiler shows 10 GB of temporary data allocated during a job, yet GC pauses take only 1% of wall time.

**Question:** Can you conclude cutting allocations will make the job dramatically faster?

**Hint:** Not certain. Allocation CPU and memory bandwidth can matter, so measure end-to-end; GC is not clearly the primary bottleneck.

### Exercise 19. Heap retention vs. allocation

A cache retains many objects after a job finishes, while current allocation rate is low.

**Question:** What else should you inspect?

**Hint:** Live heap/retained graph, reference chains, and lifecycle. Current allocation rate does not explain retention.

### Exercise 20. CPU% after optimization

Before optimization, parsing took 40% of CPU samples. Afterward, parsing dropped sharply and serialization rose from 20% to 35% of samples.

**Question:** Did serialization necessarily get slower in absolute time?

**Answer:** No. Percentages rise when total CPU or parsing shrinks. Check absolute duration and throughput.

### Exercise 21. Amdahl

A kernel accounts for 25% of a sequential pipeline's wall time and is made 2x faster.

**Question:** What is the overall speedup under Amdahl's Law?

**Answer:** \(1/(0.75+0.25/2)=1/0.875\approx1.143\times\), assuming all other parts remain unchanged.

### Exercise 22. Too-small chunks

An ECS system processes 8 million entities in 4-element chunks; CPU profiles are hot in scheduler/task creation.

**Question:** Which hypothesis should you test?

**Hint:** Overly small chunks inflate overhead. Increase chunk size systematically while keeping entity work equal, and measure throughput/caches.

### Exercise 23. Blocked workers

The output queue is always full and workers wait on the sink; kernel CPU profiles are tiny.

**Question:** Should you add more workers?

**Hint:** Not by default. Measure sink throughput, queue wait, and memory/backpressure; extra workers may just inflate backlog.

### Exercise 24. False sharing

Two workers update separate counters, yet throughput drops as threads increase.

**Question:** Which causes should you check?

**Hint:** Lock contention, false sharing/cache coherence, CPU quota, and bandwidth — not just one hypothesis.

### Exercise 25. Production profiling

A teammate wants to record all JFR events at high frequency for 24 hours and share the file publicly to ask for debugging help.

**Question:** What is wrong with this plan?

**Hint:** Overhead, storage size, latency impact, sensitive data exposure, and access control. Use bounded recordings, retention policies, and minimal event selection.

### Exercise 26. Reproduction

A new benchmark uses only 100 rows while production has 50 million rows.

**Question:** Why are locality conclusions weak?

**Hint:** Working set, cache hierarchy, bandwidth, and branch distribution differ; test representative N values.

### Exercise 27. Thread state

A thread shows `RUNNABLE` at the moment a thread dump is taken.

**Question:** Can you conclude it used 100% CPU for the past 60 seconds?

**Answer:** No. A thread dump is one instant, and state does not measure sustained CPU utilization.

### Exercise 28. Controlled comparison plan

You replace **withIntermediateList** with **onePass** in the Java 17 example.

**Question:** What minimum evidence is needed before accepting?

**Hint:** Matching outputs for cases 0, 39, 40, 100, and empty sets; identical input N; JMH/multi-iteration warm-up for kernel; allocation profile; end-to-end elapsed; documented values and variance.

### Exercise 29. JFR missing samples

A JFR file contains many GC events but zero **jdk.ExecutionSample** events.

**Question:** Does this prove the JVM never ran application code?

**Answer:** No. Check event settings, duration, workload, JDK, and whether sampling was enabled/captured.

### Exercise 30. Separating two optimizations

A team simultaneously removes an intermediate List, switches to `int[]`, increases threads from 2 to 8, and upgrades the JDK.

**Question:** Can you credit `int[]` for all the gains?

**Hint:** No. Run controlled comparisons isolating each change or a factorial experiment design.

### Exercise 31. Buffer ownership

A reader sends an SoA batch to a worker, then resets the arrays to read the next batch while the worker has not finished.

**Question:** Why is this an invalid memory optimization?

**Hint:** Ownership / use-after-return violation; the worker can read overwritten data. Wait for completion or transfer/copy ownership per protocol.

### Exercise 32. Reading the right denominator

A CPU profiler shows **decode** takes 25% of CPU samples, while end-to-end measurement shows CPU is active only 20% of job wall time. Someone claims decode takes 25% of wall time.

**Question:** Is that conclusion valid?

**Hint:** No. CPU sample share is not wall-time share. Account for thread/process CPU time, concurrency, and wait time before converting.

## 27. Capstone Practice: Investigating a Slow Progress Pipeline

### 27.1. Context

A job processes N enrollments in stages:

~~~text
Source:
  SQL query / CSV file
        |
        v
Decode to Enrollment records
        |
        v
Filter behind-threshold records
        |
        v
Aggregate count and total
        |
        v
Serialize results and write sink
~~~

The team suspects **filter + aggregate** is CPU-heavy. Your job is to confirm or refute this hypothesis diagnostically before editing code for speed.

### 27.2. Build the workload

Prepare at least three representative dataset sizes, for example:

~~~text
N = 10,000
N = 1,000,000
N = 10,000,000
~~~

Scale down large N if constrained by local RAM/machine. Record data generation rules, fraction below threshold 40, distinct course count, and cold metadata size.

Distinguish:

- Data already in RAM.
- Data loaded from SQL.
- Data read from text files.

Each case has different bottlenecks.

### 27.3. Run a profiler-free baseline

Collect:

| Metric | Self-measured value |
|---|---|
| Rows and input bytes | ... |
| Output checksum/count | ... |
| End-to-end wall time | ... |
| CPU usage | ... |
| Heap, allocation, and GC | ... |
| Query count/network if applicable | ... |
| Batch size, worker count | ... |

Never fill in fabricated numbers as though actually measured.

### 27.4. Capture CPU and allocation profiles

With Java 17/JFR:

~~~text
java -XX:StartFlightRecording=filename=progress-job.jfr,settings=profile,dumponexit=true -jar application.jar
~~~

Or attach to the JVM with proper permissions and settings to record a window covering the transform phase. Open in JMC or appropriate tooling to:

1. Filter the **transform phase**.
2. Record top CPU stacks.
3. Record top allocation paths when present.
4. Observe GC and wall/CPU behavior.
5. Compare processed rows against actual parse/group/sort counts if measurable.

### 27.5. State two competing hypotheses

**H1:** the intermediate list and multiple passes cause significant CPU/allocations. Switching to one pass cuts transform wall time and allocations without altering outputs.

**H2:** most wall time is in load/sink; optimizing the kernel alone will not meet the end-to-end SLA.

A solid experiment may show both H1 and H2 hold partially: the kernel speeds up, yet whole-job time improves only slightly.

### 27.6. Test one change at a time

First keep the same `List<Enrollment>` and change:

~~~text
withIntermediateList -> onePass
~~~

Next, if profiling shows object-scanning in the kernel is significant, test:

~~~text
onePass on List<Enrollment>
  vs.
fromPrimitiveColumn on int[]
~~~

**Do not include conversion cost** when isolating raw scan speed, yet also measure conversion + kernel if the application must convert every time.

### 27.7. Correctness tests

At minimum test:

- Empty set, N=1, N=B−1, B, and B+1.
- Progress values 0, 39, 40, 100.
- Multiple courses and multiple tenants if tenant-filtered.
- Nulls and malformed inputs per schema.
- Row count, total, behind count, checksum.
- Snapshots and results when source data changes, if applicable.
- Ownership and ensuring reused batches are never read prematurely.

### 27.8. Compare before/after metrics

| Metric | Baseline | One-pass | Pre-built SoA | End-to-end SoA |
|---|---|---|---|---|
| Output correctness | ... | ... | ... | ... |
| CPU samples in filter/group | ... | ... | ... | ... |
| Allocated B/row | ... | ... | ... | ... |
| Kernel time | ... | ... | ... | ... |
| Conversion time | N/A | N/A | Out of scope | Included |
| Total wall time | ... | ... | ... | ... |
| Peak memory | ... | ... | ... | ... |

Fill in your own measured numbers with units and identical conditions. For pre-built SoA, clearly note it **excludes conversion**.

### 27.9. Conditional conclusion

The final conclusion must answer:

- What is the top CPU hotspot? Does it match the wall bottleneck?
- How much **real work** did the change eliminate, not just code edits?
- Are outputs and historical data integrity preserved?
- Do conversion, allocation, and lifecycle costs pay off?
- Is there a meaningful gain on representative workloads?
- When must benchmarks re-run (JDK, input size, schema, hardware, worker count)?

**An experiment showing no gain is also valuable:** it stops you from shipping complex optimizations that fail to solve the real problem.

## Summary

**Reading execution profiles to find costly loops and transformations** begins by picking the **right metric**. CPU profiles show where the CPU typically executes; wall-clock and wait measurements explain latency; allocation/GC profiles expose intermediate objects and memory pressure. **Flame graphs** visualize stack sample distributions, **call trees** reveal caller relationships, and **timelines** pinpoint which phase consumes resources. Never equate **self with inclusive**, samples with invocations, CPU percentage with wall-time percentage, or a flame graph with a time chart.

Once you find a hot path, trace from callers down to loops and **count the work**: rows, passes, parses, temporaries, sorts, hashes, copies, and I/O. Eliminating redundant transformations or fixing an unsuitable algorithm often comes before micro-optimizing instructions. Meanwhile, removing copies, adopting SoA/ECS, or enlarging batches is valid only when preserving **schemas, ID mappings, null semantics, thread safety, ownership, and outputs**.

In **DATA_ORIENTED_PROGRAMMING**, reliable optimization follows **baseline → profile → concrete hypothesis → minimal change → correctness tests → re-measure kernel and full pipeline**. Use JFR/JMC and sampling profilers with discipline, JMH for narrow hot-loop hypotheses, and end-to-end tests to prove operational value. **Do not optimize by gut feeling or chart colors; optimize where data and processing actually incur cost, and keep changes only when real evidence supports them.**
