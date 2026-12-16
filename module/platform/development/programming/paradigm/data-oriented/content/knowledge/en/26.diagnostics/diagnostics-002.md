# Using Java Flight Recorder to Observe Allocations and Execution Behavior

In **DATA_ORIENTED_PROGRAMMING**, optimizing data requires knowing where the program actually spends time and memory. An array scan loop may be designed to exploit cache locality, yet an intermediate object-creation step right before the loop can cause gigabytes of allocations. An operation that looks CPU-bound might actually be blocked by monitors, I/O, or GC pauses. Looking only at runtime duration and concluding "Java Streams are slow," "GC is the root cause," or "we need SIMD" risks optimizing in the wrong place.

**Java Flight Recorder (JFR)** is a diagnostic event-recording mechanism built into modern JVMs. It lets you observe activities such as **object allocations, execution stack sampling, garbage collection, threads, locks, and I/O** with configurable, controllable recording overhead. JFR does not replace correctness tests, benchmarks, or heap dumps; it adds **evidence of what the JVM actually did during a time window**.

This lesson belongs to the **Diagnostics** chapter of the **DATA_ORIENTED_PROGRAMMING** module: expressing data contracts clearly, reducing unnecessary mutable state, separating processing from data models, and evaluating memory layout, locality, ECS, batching, and SIMD through measurement. The goal is to build a workflow of **hypothesis → JFR recording → analysis → controlled experiment → re-measurement**, rather than jumping to conclusions from a single chart.

## 1. Learning Objectives

After this lesson, you can:

- Explain that JFR records **events with timestamps, types, metadata, and sometimes stack traces**, rather than a complete trace of every Java statement.
- Start and inspect recordings using `-XX:StartFlightRecording`, `jcmd`, and `jfr`, then open the file in **JDK Mission Control (JMC)**.
- Distinguish **allocation rate**, **allocation samples**, **live bytes**, **heap committed/RSS**, and **memory leaks**.
- Use **execution samples** to identify methods appearing frequently on stacks while CPU is active, while understanding the limits of sampling.
- Read signals of GC pauses, heap pressure, lock contention, thread parking, and blocking I/O without conflating them with CPU hotspots.
- Design a Java 17 example with two representations producing the same logical result to observe changes in object allocations.
- Record **collection conditions** (JDK, CPU, JFR settings, duration, load, GC) and avoid using recordings with different coverage as absolute comparisons.
- Connect findings to optimizations such as **primitive arrays, SoA, ECS, batching, buffer reuse, and SIMD** without breaking value, ownership, or data lifecycle contracts.
- Build a safety checklist for recording JFR in environments with sensitive data and for post-optimization verification.

## 2. Starting with Concrete Diagnostic Questions

Suppose a service processes learning activity events:

```text
Receive events → decode → validate → build batch
               → filter and compute → aggregate → write results
```

Each event has `eventId`, `courseId`, `durationMs`, and a payload. The team observes that as event volume rises, **CPU spikes and p95 latency increases**. Several plausible hypotheses exist:

1. The parser and serializer create many short-lived `String`/`byte[]` objects.
2. The pipeline constructs a `Reading` object per row even though the computation only needs `durationMs`.
3. The compute loop traverses objects through multiple pointer indirections rather than contiguous primitive data.
4. GC pauses increase because the live set or allocation rate grew.
5. Queues or locks cause waiting; threads are not actually using CPU to compute.
6. I/O to the source or sink is the bottleneck.
7. Data is retained in a cache or job registry, causing the heap to grow across runs.

None of these hypotheses is confirmed by a single "90% CPU" graph. JFR helps gather the **corresponding evidence**:

| Question | JFR source to inspect | What cannot be concluded from it |
|---|---|---|
| Which objects are allocated significantly? | Allocation samples/events, thread allocation statistics | Does not by itself show which objects stay alive long |
| Which stacks run often when CPU is busy? | Execution samples and CPU load | Does not guarantee exact timing for individual instructions |
| Are there frequent GC pauses stopping the app? | GC events, pause durations, heap summaries | Does not by itself prove GC is the root cause |
| Is there time spent waiting on locks/parks? | Monitor enter, thread park, thread states | Does not prove the lock is a bug; waits may be legitimate |
| Does I/O block the process? | File/socket read-write events if enabled | Does not replace end-to-end distributed tracing |
| Is there a leak/retention? | Old object sampling if supported and configured; plus heap dump | High allocation alone is not retention |

A solid report states **"during recording window X, allocation samples clustered along decoding path Y"** rather than **"method Y allocated exactly Z bytes"** when the tool is only sampling.

## 3. What Does JFR Record?

JFR emits **named events**, such as `jdk.ExecutionSample` and `jdk.GarbageCollection`. An event may carry:

- Start timestamp and/or duration.
- Event type and fields described in metadata.
- Associated thread.
- Stack trace if enabled and supported for that event/recording.
- Event-specific attributes: allocated object class, size, GC cause, I/O type, wait duration, etc.

**Not every event is recorded on every occurrence.** Mechanisms include **sampling**, **thresholds**, **periodic events**, and **disabled events**. A very fast call may not appear in CPU samples. A monitor held for shorter than the threshold may not emit the contention event you are looking for.

### Conceptual model

```mermaid
flowchart TD
    A["JVM executes application"] --> B["JFR events enabled"]
    B --> C["Sampling / threshold / periodic emission"]
    C --> D["JFR buffers in JVM"]
    D --> E["Recording .jfr"]
    E --> F["jfr CLI / JDK Mission Control"]
    F --> G["Hypotheses and evidence"]
    G --> H["Controlled experiment + benchmark + tests"]
```

JFR typically has relatively low overhead with an appropriate configuration, but **it is not zero-cost**. Enabling many detailed events, deep stack traces, long recordings, or overly small buffer settings can affect behavior and data quality; actual overhead depends on the JDK, application, load, and configuration.

## 4. Environment Setup and Observation Boundaries

Examples use **JDK 17** and the tools bundled with a compatible JDK:

```text
java -version
javac -version
jcmd -l
jfr --help
```

`jcmd -l` lists Java processes visible to the tool under current permissions; not every process or container is visible or allows attach. Permissions, PID namespaces, JVM user ownership, and environment policies can restrict `jcmd`.

**Before recording**, identify:

| Information | Example description | Significance |
|---|---|---|
| JVM version | JDK 17, specific vendor and build | Events, samplers, GC, and optimizations may differ |
| Platform | OS, CPU, cores, container/cgroup | Affects scheduling and resource limits |
| GC and heap | Collector in use, `-Xmx`, related flags | Helps analyze allocation/GC |
| Workload | Event count, batch size, payload distribution | Keeps data comparable across runs |
| Application phase | Warm-up, steady state, spike, shutdown | Avoids mixing startup with the hot path |
| Recording | Settings, events/thresholds, duration, file limits | Governs data coverage |
| External metrics | Request rate, p95/p99, error rate, queue size | Links JVM behavior to business behavior |

**Do not record only when the service is idle** and extrapolate to high-load behavior. Reproduce the workload and choose a recording window covering the investigation interval; where possible, align timestamps with dashboards/tracing to inspect the same period as the JFR file.

## 5. Starting a Recording at Program Launch

If you control the Java launch command, you can start JFR right as the JVM starts:

```text
java -XX:StartFlightRecording=filename=startup.jfr,settings=profile,dumponexit=true -Xms256m -Xmx512m YourMainClass
```

Here:

- `-XX:StartFlightRecording` instructs the JVM to start a recording.
- `filename=startup.jfr` chooses the output path for the recording.
- `settings=profile` uses the profiling-oriented configuration preset; exact events/thresholds depend on the config file/JDK.
- `dumponexit=true` requests writing the recording when the JVM exits normally as supported.
- `-Xms256m -Xmx512m` are demo heap settings, **not** values to apply blindly to every production application.

Recording from startup helps observe class loading and initialization, but when measuring **steady state**, startup data can add noise. You can trigger a second recording once load has stabilized.

**Do not treat `dumponexit=true` as a guarantee that data will be written if the process is abruptly killed, loses power, or hits disk failure.** For incidents requiring retention of prior intervals, consider continuous ring-buffered recordings with an appropriate dump procedure.

## 6. Attaching to a Running JVM with `jcmd`

When a process is already running, use its real PID obtained from `jcmd -l` or authorized operational tooling. For example, assuming PID `12345`:

```text
jcmd 12345 JFR.start name=diagnose settings=profile disk=true maxage=5m maxsize=128m
jcmd 12345 JFR.check
jcmd 12345 JFR.dump name=diagnose filename=diagnose.jfr
jcmd 12345 JFR.stop name=diagnose
```

Meaning:

1. `JFR.start` creates a recording named `diagnose`, selects the `profile` configuration, and sets **age/size limits** as shown.
2. `JFR.check` reports active recordings and related details.
3. `JFR.dump` writes captured data to a `.jfr` file at that point in time, while the recording can continue depending on options/operation.
4. `JFR.stop` stops the named recording; do this deliberately so test recordings are not left running unnecessarily.

Output paths are resolved in the **target JVM's environment/working directory or per tool rules**, not necessarily the working directory of the terminal running `jcmd`. In real operations, specify an **absolute path in an authorized directory**, cap file size, and verify the dump appears where expected.

Another option is a fixed-duration recording, for example:

```text
jcmd 12345 JFR.start name=oneMinute settings=profile duration=60s filename=one-minute.jfr
```

A `duration` recording ends automatically as configured. Exact options can vary across JDK versions; run `jcmd 12345 help JFR.start` directly against the target JVM rather than guessing syntax from docs for another version.

### When attach fails

Verify the PID, process user account, container/PID namespace, permissions, and whether the JVM supports/allows attach. Some environments disable attach by operational policy. Do not propose disabling security controls or running as `root` just to grab a recording without approval.

## 7. Two Common Presets: `default` and `profile`

JDKs typically ship JFR configuration files such as `default.jfc` and `profile.jfc`. To choose:

| Goal | Starting suggestion | Tradeoff |
|---|---|---|
| Longer general observation in production | `settings=default` if appropriate | Usually prioritizes lower event volume/cost |
| Short-window allocation/CPU/lock investigation | `settings=profile` | Can increase detail and overhead |
| Investigating one specific event type | Approved `.jfc` config enabling only needed events/stacks | Requires understanding thresholds and captured data |
| Past incidents needing continuous ring buffer | Recording bounded by `maxage`, `maxsize` | Retains only the bounded window and size |

Never state that **every JDK 17 enables the exact same set of allocation events** under `profile`. Inspect the actual configuration and metadata in the recording. Individual events may be disabled or have different thresholds so they do not appear even while the program allocates objects.

Good measurement practice records the **JFR config file** or preset name, JDK version, and any overrides; later you can compare two recordings without mistaking "A has more events" for "A did more work" when presets differed.

## 8. Reading a Recording with the Bundled `jfr` Tool

Suppose you have `diagnose.jfr`:

```text
jfr summary diagnose.jfr
jfr metadata diagnose.jfr
jfr print --events jdk.ExecutionSample diagnose.jfr
jfr print --events jdk.ObjectAllocationSample diagnose.jfr
jfr print --events jdk.GarbageCollection diagnose.jfr
```

`jfr summary` shows event types and counts present. `jfr metadata` helps inspect event/field definitions in the recording. `jfr print --events` prints events of the chosen type; on large recordings, output can be very long.

**Event names and fields** should be verified against the metadata of the JDK/recording in use. If `jdk.ObjectAllocationSample` is missing from the file, it might be disabled, have had too few samples during the window, or execution took a different path than expected; do not jump to concluding the program **does not allocate**.

The JFR CLI is well suited for:

- Checking whether a recording contains data.
- Inspecting present event types, timestamps, and fields.
- Extracting a slice of events to verify recorded methods/classes.
- Automating parts of analysis **after establishing a clear metric contract**.

To explore call stacks, thread activity timelines, or compare event groups visually, **JDK Mission Control** is usually far more convenient than scrolling through thousands of lines of text.

## 9. Using JDK Mission Control for Multi-Perspective Analysis

**JDK Mission Control (JMC)** is a GUI tool for analyzing JFR recordings. In a compatible JMC release, open `.jfr` and inspect equivalent views:

1. **Overview/Automated Analysis:** spot prominent signals to frame questions, without treating automated warnings as final conclusions.
2. **Memory/Allocations:** classes and call stacks associated with allocation samples, distributed over time.
3. **Method Profiling / Execution Samples:** which stacks appear frequently in execution samples.
4. **Garbage Collections:** frequency, timestamps, pause durations, and related heap metrics.
5. **Threads/Locks:** threads running, waiting on monitors, parked, or related states.
6. **I/O:** file/socket events if the recording enabled the right types/thresholds.

Tab/menu names, filters, and presentation vary across JMC versions; search by **event type** rather than relying rigidly on one menu path.

### Three essential reading habits

- **Pick the right time range:** align with the workload interval causing high p95, avoiding startup/shutdown noise.
- **Filter threads/classes/stacks:** prevent background JVM or unrelated library threads from obscuring the target processing path.
- **Go from overview to stack:** move from allocation or CPU charts down to specific call paths, then back to source code and workload to determine the cause.

A polished UI does not guarantee complete data. If events are sampled, inspect **sampling semantics**, sample count, weight, threshold, and recording duration before inferring proportions.

## 10. Distinguishing Allocation Rate, Live Memory, and Retention

Three phenomena can occur simultaneously yet mean very different things:

| Concept | What is measured/observed? | Valid conclusion |
|---|---|---|
| **Allocation rate** | Bytes/objects created per unit time | Whether the processing path creates much or little temporary data |
| **Live heap** | Objects still reachable at the point of inspection | Actual retained dataset and heap pressure |
| **Retention / logical leak** | Data past its business lifetime yet kept alive by strong references | Need to locate the owner/cache/listener/queue |
| **Heap committed** | Heap space reserved from the OS by the JVM | Not synonymous with currently live object bytes |
| **RSS/native memory** | OS-level process memory across multiple regions | Not automatically Java heap or direct buffers |

For example, a service creating 1 GiB of temporary objects per minute that all die quickly can have a **very high allocation rate** while live heap remains relatively flat. Conversely, a static cache retaining an extra 20 MiB per minute may have a modest allocation rate yet **continuously growing live heap**.

JFR allocation samples help investigate **where objects are created**, but do not by themselves prove how long those objects live. When suspecting a leak, combine:

- Application-recorded cache entry counts, queue lengths, and snapshot ages.
- Paths to GC roots and retained size from a heap dump/analyzer when permitted.
- JFR old-object sampling if suitable and enabled, recognizing it is a **sample**, not a full heap graph.
- Comparing data at equal load across multiple GC cycles and sufficient duration.

**Do not call `System.gc()` repeatedly to "prove there is no leak"**; GC cannot remove strong references that are no longer needed by business logic.

## 11. Allocation Events: What Does Each Sample Represent?

Several JFR allocation-related event types in modern JDKs:

| Event | Perspective | Caution when reading |
|---|---|---|
| `jdk.ObjectAllocationSample` | Samples allocations, often useful to identify classes/stacks dominating allocated bytes | Not every object; consider weight/sampling behavior |
| `jdk.ObjectAllocationInNewTLAB` | Events tied to allocations requiring a new TLAB | Not one event per **every** object allocated inside a TLAB |
| `jdk.ObjectAllocationOutsideTLAB` | Allocations outside TLAB | Not all allocations across all execution paths |
| `jdk.ThreadAllocationStatistics` | Periodic/configured per-thread allocation totals | Often lacks detailed stacks pinpointing exact creation sites |
| `jdk.OldObjectSample` | Samples some long-lived objects under appropriate conditions/config | Does not replace a heap dump or prove "no leak" |

In JMC, allocation analysis typically helps **estimate relative shares** of stacks/classes via sampling and appropriate weight fields. Never multiply **event row count** by one object's size and claim that is total bytes allocated by the program if events only record samples under specific rules.

### What is a TLAB?

A **Thread-Local Allocation Buffer (TLAB)** is a heap region the JVM can assign to a thread so small object allocations proceed quickly. When a thread needs a new TLAB, JFR can emit the corresponding event. Most ordinary allocations inside an existing TLAB **do not emit an individual `InNewTLAB` event per object**.

Large objects or special cases can be allocated outside a TLAB. Therefore, to identify **which object types create pressure**, read the exact event semantics and use appropriate statistics instead of equating `InNewTLAB` with total allocations.

## 12. Java 17 Example: Two Pipelines Producing the Same Logical Result

We build a program simulating learning activity data. Two processing paths:

- **`allocate`:** creates a `Reading` object and `byte[]` per row, holding them in an `ArrayList` until the batch finishes computing.
- **`fused`:** computes the same contribution function row by row directly, without materializing per-row objects or payloads.

The output contract for both is **the same `long` checksum** over the same deterministic generated values. The `allocate` path intentionally creates intermediate objects so JFR has allocations to observe; the `fused` path illustrates a design reducing materialization.

**Important:** this is an example of **diagnosing differences between two pipelines**, not a micro-experiment changing "just syntax." `allocate` stores the entire batch and rereads it, while `fused` computes inline; both storage strategy and pass count changed. To isolate `for` vs. Stream or AoS vs. SoA, build separate controlled benchmarks.

### Standalone Java code

Save as `JfrAllocationDemo.java`, using JDK 17:

```java
import java.util.ArrayList;
import java.util.List;

public final class JfrAllocationDemo {
    private static final int ROWS_PER_BATCH = 1024;
    private static final int PAYLOAD_BYTES = 256;

    // Object + payload stay alive at least through the batch accumulation phase.
    record Reading(int durationMs, byte[] payload) {}

    static int value(int batch, int row) {
        // Same logical data for both modes, no clock or RNG reads.
        return ((batch * 31 + row * 17) & 1023) - 512;
    }

    static long contribution(int durationMs, int firstByteUnsigned) {
        long accepted = durationMs >= 0 ? (long) durationMs : 0L;
        return accepted + firstByteUnsigned;
    }

    static long allocating(int batches) {
        long total = 0L;
        for (int batch = 0; batch < batches; batch++) {
            List<Reading> rows = new ArrayList<>(ROWS_PER_BATCH);
            for (int i = 0; i < ROWS_PER_BATCH; i++) {
                int duration = value(batch, i);
                byte[] payload = new byte[PAYLOAD_BYTES];
                payload[0] = (byte) duration;
                rows.add(new Reading(duration, payload));
            }
            for (Reading reading : rows) {
                int unsignedByte =
                    Byte.toUnsignedInt(reading.payload()[0]);
                total += contribution(
                    reading.durationMs(), unsignedByte
                );
            }
        }
        return total;
    }

    static long fused(int batches) {
        long total = 0L;
        for (int batch = 0; batch < batches; batch++) {
            for (int i = 0; i < ROWS_PER_BATCH; i++) {
                int duration = value(batch, i);
                int unsignedByte = Byte.toUnsignedInt((byte) duration);
                total += contribution(duration, unsignedByte);
            }
        }
        return total;
    }

    public static void main(String[] args) {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: allocate|fused batches"
            );
        }
        String mode = args[0];
        int batches = Integer.parseInt(args[1]);
        if (batches < 1 || batches > 5000) {
            throw new IllegalArgumentException(
                "batches must be in 1..5000"
            );
        }
        if (!mode.equals("allocate") && !mode.equals("fused")) {
            throw new IllegalArgumentException("Invalid mode");
        }

        long answer = mode.equals("allocate")
            ? allocating(batches)
            : fused(batches);
        System.out.printf(
            "mode=%s batches=%d rows=%d checksum=%d%n",
            mode, batches,
            (long) batches * ROWS_PER_BATCH,
            answer
        );
    }
}
```

With `batches=1500`, the program processes `1,536,000` logical rows. The `allocate` branch can create many short-lived objects and byte arrays, yet **does not retain all batches indefinitely**: the previous batch's `rows` list becomes unreachable after the loop iteration if no other references exist. The `fused` branch does not need a separate `byte[]` because the illustrative logic only reads the **first byte** derived from duration; both modes return the same logical checksum.

Because the JIT can alter allocation paths via inlining/escape analysis and other optimizations, **do not assert actual object allocation counts just by counting `new` keywords in source**. JFR is used to check behavior in the specific runtime environment.

## 13. Capturing Two Recordings and Reading Them

Compile:

```text
javac JfrAllocationDemo.java
```

Run both configurations in **two separate JVMs**, with the same batch count, JDK, and heap limits:

```text
java -Xms256m -Xmx512m -XX:StartFlightRecording=filename=allocate.jfr,settings=profile,dumponexit=true JfrAllocationDemo allocate 1500

java -Xms256m -Xmx512m -XX:StartFlightRecording=filename=fused.jfr,settings=profile,dumponexit=true JfrAllocationDemo fused 1500
```

Read summaries:

```text
jfr summary allocate.jfr
jfr summary fused.jfr

jfr print --events jdk.ObjectAllocationSample allocate.jfr
jfr print --events jdk.ExecutionSample allocate.jfr
jfr print --events jdk.GarbageCollection allocate.jfr
```

These commands are **instructions for the learner to run**, not results executed while writing this lesson. Do not put fabricated numbers into conclusions.

### What to verify before comparing

1. **Checksums and row counts** of both modes must match; otherwise, stop speed analysis.
2. `jfr summary` must confirm the target event types **were actually recorded** in both files.
3. Actual durations of the two modes may differ widely; raw event counts are not allocation-per-op rates.
4. Both recordings include startup and teardown; if steady state is the goal, use a dedicated warm-up/recording procedure to exclude startup.
5. Record JVM version, JFR config, input seed/generator, and environment.
6. For reliable performance conclusions, add **JMH or end-to-end workloads** with multiple forks/iterations rather than inferring speed from JFR sample counts.

A reasonable expectation is that `JfrAllocationDemo.allocating` stacks may appear alongside `byte[]`, `Reading`, or collection classes in allocation data, though exact output depends on JIT, event presets, sampling, and recording length. **Do not guarantee which events will appear or minimum sample counts** on every machine.

## 14. Allocation Hotspots: Find the Creation Stack, Not Just Class Names

Suppose JMC's Allocation view shows `byte[]` as prominent. The next question is not "eliminate every byte array," but:

1. **Which allocation stack?** A parser creating bytes, a codec converting strings, a network buffer, or a loop temporary?
2. **How large is each allocation?** Many small objects or a few huge arrays?
3. **How long do objects live?** Dying after the request or retained in a cache?
4. **Is that data even needed?** Does any downstream API use the payload or only a few fields?
5. **Will changing the design break ownership?** Buffer reuse can mutate old snapshots if consumers still hold views.

Seeing many `java.lang.String` allocations could come from parsing/decoding, building group keys, `substring`, Unicode normalization, or logging. Inspect **stacks and data** to pick the right fix. For instance, dictionary-encoding `courseId` per batch can reduce repeated strings in a hot loop, while an unbounded dictionary over millions of keys can increase retention.

### High allocation is not always the first thing to optimize

If throughput and p99 meet SLOs, short-lived objects are handled cleanly by GC, and CPU is low, writing a complex object pool can introduce bugs and memory retention. Optimize only when **measured gains** outweigh complexity cost and data-contract risk.

## 15. CPU Execution Samples and What "Hot Method" Means

`jdk.ExecutionSample` can record stacks of executing threads at sampling instants. Aggregating many samples highlights methods appearing often while the CPU is working:

```text
RequestWorker.run
  → EventPipeline.consume
    → Decoder.decode
      → parseDuration
```

If `parseDuration` appears in a large fraction of processing-thread samples, it is a **clue** to inspect. Still, distinguish:

- **Top frame:** the method at the top of the sampled stack, typically closest to where the CPU is executing.
- **Inclusive stack:** caller frames higher up, which may appear often because they invoke hot code.
- **Event thread and state:** not all threads perform the same role.
- **Sampling interval:** short or rare work can be missed.
- **JIT/inlining:** displayed stacks may be reconstructed by the runtime from debug/profiling metadata rather than a strict one-to-one call map.

Never take a method's sample count and declare it equals that **percentage of request wall time**. Threads waiting on I/O or locks may consume little CPU while still making responses slow. Diagnosing latency requires combining execution samples with wait events, GC, and request-level tracing.

## 16. GC Events: Look for Impact, Not Just Collection Counts

For GC, examine at least three dimensions:

| Dimension | Question | Caution |
|---|---|---|
| **Pause frequency/duration** | How long was the application paused during the load window? | GCs have concurrent phases; do not lump all "GC duration" into stop-the-world pauses |
| **Heap before/after collection** | Is the live set growing over time? | Not every collection collects all generations |
| **Allocation rate / promotion** | Is short-lived data created rapidly, or do objects survive many cycles? | Depends on collector, configuration, and object age |

Observable events include `jdk.GarbageCollection`, GC pause/phase events, and heap summaries as supported by the JDK/collector. Check metadata and present events rather than assuming all collectors emit identical charts.

**Well-supported interpretation:** "During the interval where p95 rose, multiple GC pauses exceeded our observed threshold; we need to align timestamps and inspect allocation/live set." **Under-supported interpretation:** "GC is the root bug because the file has 50 GC events."

### Do not confuse GC duration with application thread pauses

A garbage collector can work **concurrently** with the application during part of a cycle. Total cycle duration does not equal how long all application threads stopped. For latency requirements, analyze **pauses affecting application threads** and request metrics in the matching window.

If GC runs often because allocations jumped, the next question is why the execution path creates that data; enlarging the heap may reduce some pauses but **will not fix** unbounded caches or algorithms creating redundant objects.

## 17. Threads, Monitors, Parks, and I/O: When CPU Is Not the Cause

A method can look slow while spending most of its time **off CPU**:

- Waiting on a `synchronized` monitor.
- Waiting on a condition or `LockSupport.park()`.
- Waiting on a socket or file.
- Waiting on another task's result, a queue, or a connection pool.
- Waiting on a GC safepoint/pause or another system condition.

JFR events like `jdk.JavaMonitorEnter`, `jdk.ThreadPark`, `jdk.FileRead`, and `jdk.SocketRead` help observe **waits meeting recording criteria**. Each has its own threshold and fields; absence of events does not prove absence of waiting.

### Diagnostic example

A dashboard shows p99 rising at `BatchWriter.flush()`. Execution samples show `flush()` uses little CPU, while I/O events show lengthy writes. If verified, optimizing the arithmetic loop in `BatchAggregator` may barely affect p99.

Another cause: multiple workers updating a locked `Map`, causing monitor contention. Reducing allocations inside workers may improve throughput less than **keeping per-worker partial maps and merging at a publish phase**. Even then, that transformation must preserve reduction correctness, idempotency, and group-key scope.

## 18. How Far Does JFR Go in Investigating Memory Retention?

Live heap growing over hours might look like:

```text
GC root → static Registry
        → Map<batchId, Batch>
        → Event[]
        → byte[] payload
```

JFR can show:

- Allocation call sites for some objects.
- Samples of long-lived objects when suitable **old object sampling** is enabled.
- Heap/GC events and allocation rates over time.

However, JFR **does not automatically provide full reference paths to GC roots** or retained sizes for the entire heap in a default recording. A heap dump and heap analyzer are usually needed to inspect the **dominator tree** and objects holding large memory regions. Old-object profiling can add overhead and sensitive data; enable it only when the investigation goal is clear.

### Three distinct conclusions

1. **Allocation hotspot:** "`Decoder` accounts for most byte-array allocation samples." Can be true even if all objects die immediately.
2. **Live-set growth:** "Across comparable GC phases, live object volume grows with completed batches." This is a retention symptom requiring investigation.
3. **Retention root:** "A static `Map` retains processed batches." Needs reference-path/heap-dump evidence or direct inspection of structures and metrics.

Do not substitute (1) for (3). Increasing `-Xmx` to "fix a leak" only adds headroom if references are never released.

## 19. Formulating Data-Oriented Improvement Hypotheses

Suppose JFR points to allocations when converting rows into short-lived `Reading` objects. Options to investigate:

| Option | Hypothesized benefit | Cost/risk to measure |
|---|---|---|
| Compute only needed fields | Reduces materialization and temporary payloads | Must not drop business validation |
| Use `int[]`/`long[]` after parse | Reduces wrapper/object overhead, improves locality | Conversion cost, ownership, and buffer lifetime |
| SoA for hot columns | Contiguous scans skipping cold columns | Needs aligned row/entity mapping; multi-field ops may favor AoS |
| Single-owner batch buffers | Reuses memory, cuts allocations | Risk of aliasing and reuse before consumers finish |
| Local partial aggregation | Reduces object/network shuffle | Distinct key count can still grow; skew |
| ECS archetype/chunk | Improves locality when systems scan matching components | Structural changes, migration, query complexity |
| SIMD/vectorized kernel | Raises throughput on suitable numeric math | Compiler, data types, tail/mask, precision, aliasing |

Do not apply all options at once in the first experiment. For instance, to evaluate **AoS/SoA costs**, keep the algorithm and logical data identical while deliberately changing layout; measure conversion and kernel separately. To evaluate **buffer pooling**, establish a new ownership contract and test that snapshots are never mutated.

**JFR helps pinpoint where to experiment**, while **controlled benchmarks and correctness tests** determine whether a change is genuinely beneficial and safe.

## 20. Diagnosing False Sharing and Bounded Concurrency

With ECS or parallel batch processing, two workers may write two distinct variables sitting on the same **cache line**. This is **false sharing**: logic needs no direct synchronization, yet coherence traffic degrades throughput.

JFR can help show:

- Which threads perform work and CPU load.
- Whether locks/parks or GC accompany the issue.
- Which code paths appear in CPU samples.

However, **standard execution samples do not directly prove false sharing**. Reaching that conclusion requires combining:

1. Layout controls with identical worker counts/work: updating adjacent locations vs. separated ones.
2. Verifying there is no data race, true sharing, or mistaken lock contention.
3. Measuring throughput/latency and variance across multiple runs.
4. Using hardware performance counters/coherence events when supported and authorized.

Do not shout "false sharing" just because CPU is high across multiple threads. Bottlenecks can also be memory bandwidth, NUMA, random-access cache misses, locks, or GC.

### Relation to SIMD

JFR can show that a computation path is prominent in CPU samples, but **does not confirm which SIMD instructions were emitted**. To prove vectorization, use appropriate tools to inspect machine code/counters on the target JDK/CPU. An SoA loop running faster may result from better locality or fewer allocations rather than SIMD.

## 21. Before/After Measurement: Keeping Workloads and Recordings Equivalent

Suppose a team tests the hypothesis "reducing materialization increases throughput":

```text
Baseline A:
  JDK, CPU, heap, GC fixed
  Dataset D with N events and specified distribution
  Pipeline materializes objects/batches

Candidate B:
  Same JDK, CPU, heap, GC
  Exact same dataset D
  Pipeline computes from primitive columns

Both:
  Same validation, arithmetic, retry, and output contracts
  Equivalent correctness tests before measuring
  Matching JFR settings + recording durations
  Benchmark throughput, latency, allocation, and peak memory
```

Split measurements into:

- **Preparation:** parse/validate/convert/structure allocation.
- **Compute kernel:** computation over prepared data.
- **End-to-end:** receiving input through commit/ack, including queues and I/O.

An optimization may double kernel speed while leaving end-to-end nearly unchanged because parsing and I/O dominate. Report all three views; using JFR solely to point at hotspots without timing the whole path biases optimization choices.

### Never compare raw event counts across recordings of different durations

If A runs 30 seconds and B runs 5 seconds, A may hold more samples simply due to longer recording time. Compare **units normalized per row/operation** using sampling-appropriate statistics combined with end-to-end benchmarks. When a workload finishes too fast to collect enough samples, scale repetitions/volume appropriately for useful observation without turning the benchmark into a startup measurement.

## 22. Documenting What JFR Cannot Infer Directly

| Common claim | What JFR can support | What else is needed |
|---|---|---|
| "Lots of `new` makes GC slow" | Allocations/GC over time | Trial reducing allocations and measure GC/latency accordingly |
| "Method X uses exactly 35% CPU" | Stack sample share | Enough samples, cross-check profiler and CPU scope |
| "This cache is leaking" | Live heap trends / old object samples if enabled | Heap roots, cache metrics, business lifecycle |
| "The processor uses SIMD" | Hotspots and timing behavior | Compiler output or matching hardware counters |
| "There is false sharing" | Thread activity, CPU pressure | Layout controls, coherence PMU if available |
| "End-to-end is optimized" | Before/after CPU/GC comparison | Request/job benchmarks and real SLOs |
| "GC collected everything because heap used dropped" | Heap state over time | Distinguish generational GC, roots, retention, native memory |
| "No lock contention because JFR showed no events" | Absence of recorded events | Check thresholds, stacks/metrics, and other sources |

A good measurement tool helps ask **grounded questions**, not replace data-contract testing or causal reasoning.

## 23. Operational Safety and Recording Security

A `.jfr` file can expose internal details such as **class/method names, file paths, network addresses, thread names, stack traces**, and depending on configuration/events, sensitive application data. Therefore:

1. Record only on authorized processes; follow operational policy.
2. Set duration and size limits; choose a recording **just sufficient to answer the question**.
3. Use output directories with restricted permissions; enforce retention and deletion policies.
4. Never upload production recordings to public sites or share carelessly.
5. Inspect and scrub sensitive data when sharing externally, recognizing that **masking a few strings may not clean all metadata**.
6. Log configuration, environment, time window, and JDK version with the file for accurate analysis.
7. Monitor disk pressure, file size, and overhead after starting a recording; keep a stop plan ready.
8. Avoid enabling heavy detailed events long-term just to "collect as much as possible."

In containerized environments, also account for CPU/memory/disk limits, PID namespaces, file paths **inside** the container, and approved extraction mechanisms. If attach is disallowed, use startup configuration or another **authorized** operational plan instead of escalating permissions on your own.

## 24. Repeatable Diagnostic Workflow

```mermaid
flowchart TD
    A["1. Symptom + SLO + workload"] --> B["2. Verify correctness and baseline metrics"]
    B --> C["3. Form specific hypothesis"]
    C --> D["4. Capture JFR over matching window"]
    D --> E["5. Filter events/time/threads and inspect stacks"]
    E --> F{"6. Supporting evidence?"}
    F -->|"No"| G["Adjust events/thresholds/window or hypothesis"]
    G --> D
    F -->|"Yes"| H["7. Design single-factor change"]
    H --> I["8. Test matching outputs + ownership"]
    I --> J["9. JMH / end-to-end load test + control JFR"]
    J --> K["10. Document conclusion, limits, and rollback"]
```

An investigation log template:

```text
Symptom: ____________________________________
Occurrence time: ____________________________
Workload: N=____, batch=____, concurrency=_____
Target: throughput / p95 / allocation / GC / retention
Hypothesis: _________________________________

JDK / GC / CPU / heap: ______________________
JFR settings / threshold: ___________________
Recording time range: _______________________
Event types present: ________________________
Notable stacks/classes: _____________________
Sampling/overhead limitations: ______________

Single-factor change: _______________________
Correctness & data ownership: PASS / FAIL
Benchmark + environment: ____________________
Control results: [not yet measured]
Conclusion: [inconclusive]
```

Fill in **`[not yet measured]`** until evidence exists. Never write figures like "reduced GC by 80%" without recordings, matching-workload measurements, and descriptive statistics.

## 25. Post-Change Verification Matrix

| Scenario | Verify before trusting performance gains |
|---|---|
| Removing intermediate `Reading` objects | Outputs/validation identical for all inputs, no required metadata lost |
| Using `int[]` instead of `List<Integer>` | Preserves ID order, values, numeric range, null policy, and snapshot |
| Switching AoS → SoA | Columns at the same row belong to the same entity, equal lengths, same version |
| Reusing batch buffers | Consumers never read a buffer after return to pool; clear ownership |
| Per-worker partial grouping | Sums/counts exact under retries, no double counting, associative merge |
| Parallel pipeline | No data races, disjoint write ownership, equivalent to baseline |
| ECS swap-remove | Dense index/handle generation never points to wrong entity |
| SIMD | Correct tail/mask, numeric range, overflow/rounding, and reductions |
| Fewer allocations but longer cache retention | Live set/retained memory stays within budget |
| Increasing batch size | Throughput, p95/p99, peak memory, and batch-accumulation wait all within SLO |
| Changing data schema | Units, missing/null handling, timestamps, versions, and backward readers stay valid |

A performance gain is valid only when **the program still satisfies the same contract**, unless product requirements **intentionally changed** and consumers were updated accordingly.

## 26. Common Pitfalls

1. **Treating JFR as an exact per-instruction stopwatch:** execution samples are statistical evidence, not a trace of every instruction.
2. **Reading allocation sample counts as total allocated objects:** ignores sampling, weights, or TLAB-boundary emission.
3. **Seeing lots of `byte[]` and concluding memory leak:** high allocation does not mean bytes stay reachable long.
4. **Checking allocation classes without checking stacks:** prominent classes may come from many call paths.
5. **Confusing heap committed or RSS with live heap:** JVM and OS manage distinct regions.
6. **Lumping all GC duration into stop-the-world pauses:** many collectors run concurrent phases.
7. **Assuming zero lock events means zero contention:** thresholds, enablement, or time windows can miss them.
8. **Taking CPU samples as request latency:** blocking I/O and waits may not show as CPU hotspots.
9. **Recording at startup and concluding for steady state:** initial class loading/JIT/GC distort results.
10. **Running `profile` long-term without checking overhead/file size:** can itself degrade the service.
11. **Comparing two recordings with different settings/thresholds and blaming code.**
12. **Comparing raw event counts between a 5-second run and a 1-minute run.**
13. **Reading event docs from another JDK without checking metadata of the running build.**
14. **Running once and claiming a speedup:** benchmarks need matching workloads and variance reporting.
15. **Changing AoS/SoA, algorithm, batch size, and concurrency together:** impossible to isolate causes.
16. **Omitting layout conversion cost from end-to-end measurements:** overstates benefits.
17. **Assuming fewer `new` keywords guarantees fewer allocations:** JIT, library internals, and escape analysis alter reality.
18. **Inferring SIMD from throughput alone:** gains may stem from cache or fewer allocations.
19. **Labeling every concurrency issue false sharing:** it could be locks, bandwidth, NUMA, or data races.
20. **Using pooling to cut allocations while reusing buffers still held by consumers:** breaks correctness.
21. **Raising `-Xmx` to "fix" an unbounded cache:** merely delays memory pressure.
22. **Sharing production JFR files without checking for sensitive data.**
23. **Stopping a recording without verifying it flushed to the intended path.**
24. **Optimizing sample counts while ignoring SLOs, throughput, p99, peak memory, and output quality.**

## 27. Practice Exercises

A service processes **15 million learning events per day**. Before storing, it decodes JSON, constructs `LearningEvent` objects, builds batch lists, aggregates by `courseId`, and writes summaries. The team notices **p95 rising at peak hours, high CPU, rising allocation rate, and more frequent GCs**. The system runs on JDK 17 with multiple workers; several caches and queues are active.

Complete the following:

1. **Form at least three falsifiable hypotheses**: parser allocations, intermediate objects, GC pauses, locks, or I/O. Specify which JFR signals or application metrics support or refute each hypothesis.
2. Define a measurement workload: fixed input data, batch count, payload size, valid-record ratio, worker count, and output checks; separate startup from steady state.
3. Write the command to **launch a recording with the JVM** using `-XX:StartFlightRecording` and the **attach** command using `jcmd`, with file/duration bounds and output path.
4. Use `jfr summary` and `jfr metadata` to verify present event types. If `jdk.ObjectAllocationSample` is missing, list possible causes other than "no allocations occurred."
5. Describe how to use JMC to locate **allocation classes and stacks**, then distinguish allocation hotspots from long-retained objects.
6. Use execution samples, monitor/thread park, GC, and I/O events to explain why a **CPU hotspot** differs from a **request latency hotspot**.
7. Using `JfrAllocationDemo`, propose two recordings `allocate` and `fused` with identical batch count/heap/JDK. Verify checksums, row counts, recording lengths, and sampling before interpreting.
8. Create a separate benchmark over the same `int[]` comparing `for` loop vs. `IntStream`, without mixing it with the "materialized vs. fused" question.
9. Design an SoA version for numeric fields, verify aligned row/entity indexing, and preserve identical arithmetic. Measure preparation, compute kernel, and end-to-end separately.
10. Propose a buffer pooling or ECS chunk plan if JFR indicates heavy allocations. Specify tests for **ownership**, cancellation, reuse, and snapshot stability.
11. With skewed keys, propose per-worker partial aggregation; explain why hash skew/queues can still limit throughput even after allocations drop.
12. Analyze a case where **execution samples cluster in the parser yet p99 increases due to network I/O**: what data proves it and ensures optimizing the right place?
13. Pick an incident where **live heap grows over hours** while allocation rate is modest. Sketch a likely GC-root path and explain when a heap dump is needed instead of JFR alone.
14. Design a before/after report containing **throughput, p95/p99, allocation/op, GC pauses, peak heap/RSS, sample stacks**, multiple runs, and conditions for marking results inconclusive when noisy.
15. Build an operational checklist for capturing JFR in production: permissions, recording size, sensitive data, output path, stopping recordings, and file retention.

**Self-check:** if allocations stand out while live heap stays stable, that is not enough to call it a leak. If CPU samples are low at the write step yet requests are still slow, look for blocking I/O/queues/locks. If object allocations drop after an optimization yet end-to-end time barely moves, the bottleneck lies elsewhere. And if a JFR recording is sampled, **never treat raw event counts as absolute allocation totals**.

**Key takeaway:** Java Flight Recorder is a tool for **observing JVM behavior over time**, especially useful for allocations, execution samples, GC, threads, locks, and I/O. Interpret **events, sampling, thresholds, stacks, and workload windows** carefully, then cross-check against application metrics and controlled benchmarks on identical data. In data-oriented programming, reducing allocations, adopting SoA/ECS, batching, or SIMD is only worthwhile when **correctness, ownership, memory, and end-to-end performance** are all verified. JFR shows where to experiment; it does not replace experimentation itself.
