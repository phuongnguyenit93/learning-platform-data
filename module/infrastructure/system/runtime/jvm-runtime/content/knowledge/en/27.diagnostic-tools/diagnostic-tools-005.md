# Distinguishing Class Histograms, Heap Dumps, Thread Dumps, and JFR Recordings

## Lesson Objectives

After this lesson, you will be able to:

- Choose the right tool when investigating memory growth, object retention, thread blocking, deadlocks, CPU spikes, or GC latency.
- Distinguish class histograms, heap dumps, thread dumps, and Java Flight Recorder (JFR) by data type, depth, and collection cost.
- Use `jcmd` to capture histograms, heap dumps, thread dumps, and create/check/stop JFR recordings.
- Read histograms by instance count and shallow bytes without confusing them with retained heap.
- Use heap dumps to trace dominators, retained size, and GC roots.
- Read thread dumps to find thread states, stacks, monitor owners, lock cycles, and signs of thread pool congestion.
- Use JFR to inspect timelines of CPU, allocation, GC, thread scheduling, lock contention, and exceptions according to enabled events.
- Order evidence collection appropriately based on production impact.
- Protect dumps and recordings because they can contain sensitive application data.

## 1. Four Types of Evidence Answer Four Groups of Questions

When a Java service has a problem, no single artifact explains every root cause. Each tool observes a different slice of the JVM:

| Artifact | Primary Data | Appropriate Questions |
|---|---|---|
| Class histogram | Instance counts and shallow bytes by class at a point in time | Which classes occupy many objects or large shallow heap? |
| Heap dump | Object graph, references, GC roots, dominators, and retained heap | Why are objects still reachable and how much heap would be freed if a root is dropped? |
| Thread dump | Thread states, Java stacks, monitors/synchronizers, and wait relationships | Which threads are running, blocked, waiting, or deadlocked? |
| JFR recording | Time-ordered event stream: CPU samples, allocations, GC, threads, locks, exceptions, and compiler depending on config | What happened before/during/after the incident and where is cost concentrated? |

A useful way to remember:

- A histogram tells you **how many objects exist per class**.
- A heap dump tells you **which objects retain which objects**.
- A thread dump tells you **where threads are and what they are waiting for**.
- JFR tells you **what happened along a timeline**.

The tools complement one another. A histogram can point out a notable class without showing the GC root; a heap dump shows object retention paths without explaining the full creation history; a thread dump shows stacks at capture time without being a CPU profile over time; JFR provides a timeline without fully replacing a heap dump's object graph.

## 2. Preparation Before Collection

Before running diagnostic commands, record:

- JVM PID and the container/pod or host running it.
- JDK vendor, version, collector, and key JVM flags.
- Timestamp with explicit timezone, uptime, and workload phase.
- Symptoms: growing heap, growing RSS, slow requests, high CPU, exhausted thread pool, or long GC pauses.
- Disk state, free capacity, and artifact storage location.
- Sensitivity level of data that may end up in the dump/recording.

Verify the PID before running commands:

```bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
```

`jcmd -l` lists JVMs observable by the current user. Inside containers, run in the right PID namespace or use the attach mechanism permitted by the environment. PIDs can be reused after a process exits; verify the command line and start time to avoid targeting the wrong process.

The examples below use `jcmd`, the tool shipped with the JDK. Syntax and options can vary by JDK/vendor; verify available commands on the exact process with:

```bash
jcmd <pid> help
jcmd <pid> help GC.class_histogram
jcmd <pid> help GC.heap_dump
jcmd <pid> help Thread.print
jcmd <pid> help JFR.start
```

Do not run a barrage of heavy commands out of habit. Choose artifacts based on the question to answer and acceptable impact level.

## 3. Class Histogram: Counting Objects by Class

### 3.1. What Does a Histogram Display?

A class histogram summarizes objects by class. Output typically includes columns:

- **Instances:** number of instances counted for the class.
- **Bytes:** total shallow size of instances of that class.
- **Class:** class name or object type.

Illustrative example:

```text
 num     #instances         #bytes  class
------------------------------------------------
   1:        850000       68000000  byte[]
   2:        420000       33600000  java.lang.String
   3:        180000       14400000  com.example.Order
   4:         90000        7200000  java.util.HashMap$Node
   5:         25000        4000000  char[]
```

The numbers above are examples only. Actual sizes depend on object layout, compressed references, alignment, JDK, and architecture.

**Shallow size** is the memory of the object itself, not summing all objects it references. A `HashMap` has a shallow size smaller than the total map entries and object graph it retains. Therefore, a histogram does not show the retained heap of a class.

### 3.2. Capturing a Histogram with jcmd

```bash
jcmd <pid> GC.class_histogram
```

Depending on the JDK, the command may support the `-all` option to include unreachable objects:

```bash
jcmd <pid> GC.class_histogram -all
```

Do not use `-all` without understanding the difference and cost. The default histogram and a histogram including unreachable objects answer different questions; check help on the exact JDK for current semantics and options.

### 3.3. When Is a Histogram Appropriate?

- Need to quickly narrow down classes with growing instance counts or shallow bytes.
- Want to compare before and after a workload.
- Need to check whether a class grew abnormally after a deploy or a burst of requests.
- Want to determine whether many `byte[]`, `String`, collection nodes, proxies, or domain objects are being created.

### 3.4. Comparing Two Histograms

Capture two snapshots in the same JVM, under the same workload state, separated by a time interval. Compare instance and byte deltas by class.

Example:

| Class | Snapshot A | Snapshot B | Delta |
|---|---:|---:|---:|
| `byte[]` instances | 300,000 | 500,000 | +200,000 |
| `Order` instances | 40,000 | 90,000 | +50,000 |
| `HashMap$Node` instances | 25,000 | 80,000 | +55,000 |

Object count growth is not automatically a leak. The workload might be populating legitimate cache entries or active data. Observe whether object counts stabilize after load drops and after GC cycles.

### 3.5. Limitations of Histograms

- No complete reference graph.
- Does not identify which GC root holds objects.
- Bytes represent shallow size, not retained size.
- A class with low shallow bytes can still retain a massive object graph.
- One snapshot does not distinguish allocation churn from object retention.
- Scanning the heap can take time and impact latency; the level of impact depends on heap size, collector, options, and JDK.

A histogram is a narrowing-down tool. If you need to explain why objects stay alive, move to a heap dump.

## 4. Heap Dump: Inspecting the Object Graph and Retention Paths

### 4.1. What Does a Heap Dump Contain?

A heap dump is a snapshot describing objects in the Java heap and their reference relationships at collection time. The common format is HPROF. Analysis tools can construct:

- Per-class histogram.
- Dominator tree.
- Shallow size and retained size.
- Incoming/outgoing references.
- GC roots and reference paths keeping objects reachable.
- Object graphs of collections, caches, listeners, thread-locals, and domain objects.

A heap dump is useful when answering: "Who is keeping this object alive?" or "If this reference is removed, how much heap can be reclaimed?"

### 4.2. Shallow Size and Retained Size

- **Shallow size:** the direct memory of an object itself.
- **Retained size:** the amount of heap that could be freed if that object/dominator no longer held the portion of the object graph it dominates, according to the tool's analysis model.

For example, a cache manager has a shallow size of a few hundred bytes yet retains millions of entries. The cache manager's retained size can be huge. A histogram only shows instance counts and shallow bytes; the dominator tree in a heap dump is what locates the owner holding the graph.

### 4.3. Capturing a Heap Dump with jcmd

```bash
jcmd <pid> GC.heap_dump /secure-dumps/service-heap.hprof
```

Supported commands and options vary by JDK. Some builds have options like `-all` to include unreachable objects, `-gz` to compress output, or `-overwrite` to allow overwriting files. Check `jcmd <pid> help GC.heap_dump` before use.

By default, a heap dump may request a full GC before writing to reduce unreachable objects; an option to include all objects can change this behavior. Do not rely on that assumption across JDKs: inspect help and observe the command's impact in the target environment.

### 4.4. Heap Dumps Have High Cost

A heap dump can:

- Pause the application during snapshot/GC/file writing.
- Generate heavy I/O and increase disk usage.
- Require file space close to the dumped heap size, sometimes significantly larger depending on data and format.
- Put pressure on the filesystem, container ephemeral storage, or volume.
- Contain sensitive data such as tokens, personal information, request contents, caches, and domain objects.

Before capturing, check disk space, storage location, access permissions, retention, and file transfer procedures. Do not write dumps to public directories or broadly accessible volumes.

### 4.5. Analyzing Heap Dumps

Commonly used tools:

- Eclipse Memory Analyzer (MAT): histogram, dominator tree, retained heap, leak suspects, and GC roots.
- VisualVM or HPROF-compatible heap analysis tools.
- Some older JDK workflows used `jhat` in legacy JDKs, but that tool was removed from modern JDKs; do not build new workflows depending on it.

Basic workflow in MAT:

1. Open the HPROF file and wait for parsing to finish.
2. View the histogram to find classes with notable counts or shallow bytes.
3. Open the dominator tree and sort by retained heap.
4. Inspect object groups with large retained heap.
5. Use "Path to GC Roots" to find the reference chain holding the object.
6. Exclude weak/soft/phantom references as appropriate to context and inspect the real root.
7. Cross-check with source code to find the faulty owner/lifecycle.

Do not conclude a leak solely because of a large dominator. Bounded caches or active working data may be legitimate. Compare against expected capacity, workload, and object lifetimes.

## 5. Thread Dump: Snapshot of Thread States and Stacks

### 5.1. What Does a Thread Dump Contain?

A thread dump typically lists:

- Thread name, thread ID, and Java state.
- Stack trace at capture time.
- Monitors awaited or held.
- Lock owner thread if any.
- Certain ownable synchronizers and deadlock information.
- Native thread ID information on some runtimes.

Thread dumps are suitable when requests hang, thread pools run out of workers, lock contention rises, deadlocks occur, threads leak, or the application has many threads in `WAITING`/`BLOCKED` states.

### 5.2. Capturing a Thread Dump with jcmd

```bash
jcmd <pid> Thread.print
```

To display additional lock/ownable synchronizer details if supported by the JDK:

```bash
jcmd <pid> Thread.print -l
```

Check help on the exact JDK for options. `jstack -l <pid>` can be used on JDKs that include that tool. On some Unix-like operating systems, the `QUIT` signal (often `kill -3 <pid>`) asks HotSpot to print a thread dump to process output; how output is captured depends on how the service manages stdout/stderr.

### 5.3. Understanding Thread States

| State | Typical Meaning | What to Inspect Next? |
|---|---|---|
| `RUNNABLE` | May be executing Java/native code or ready to run | CPU usage, stack, native wait channel |
| `BLOCKED` | Waiting for a monitor lock | Lock owner and the thread holding the monitor |
| `WAITING` | Waiting indefinitely for a condition/signal | Stack frames, queue, future, latch, or condition |
| `TIMED_WAITING` | Waiting with a timeout | Timeout policy, scheduler, and wait/sleep call site |
| `TERMINATED` | Thread has exited; usually no longer appears in snapshots | Inspect lifecycle and thread creation source |

`RUNNABLE` does not guarantee a thread is consuming CPU. A thread may be in a native method or waiting on the kernel. Cross-check CPU time, OS thread state, `wchan`, and native stacks if needed.

### 5.4. Reading Stacks and Lock Ownership

When multiple threads are `BLOCKED` on the same monitor:

1. Find the thread holding the monitor (owner).
2. Read the owner's stack to identify the method holding the lock.
3. Check whether the owner performs I/O, calls a remote service, or waits for another lock inside a synchronized block.
4. Check whether waiting threads share the same code path.
5. Repeat the dump after a few seconds to confirm whether the state persists.

If the owner is `RUNNABLE` and its stack does not progress, the code may be running long or looping. If the owner is waiting on a native call, other threads can be blocked indirectly because the monitor is held across JNI.

### 5.5. Deadlock

A deadlock typically appears as a circular chain of threads waiting for locks. HotSpot thread dumps may print a `Found one Java-level deadlock` section or similar information.

Conceptual example:

```text
Thread-A holds Lock-1, waits for Lock-2
Thread-B holds Lock-2, waits for Lock-1
```

This is a conceptual example. For complex deadlocks, draw a thread-lock graph to reveal the cycle. Not every hung request is a deadlock; threads can be waiting on slow resources, queues with no producers, or conditions that are never signaled.

### 5.6. Capture Multiple Thread Dumps

One dump is a snapshot. Taking 3 dumps spaced a few seconds apart can help distinguish:

- Threads running long in the same stack.
- Threads progressing across different frames.
- Threads waiting on the same lock for an extended time.
- Thread pools continuously getting new workers or queues not being drained.

Do not take dumps continuously at high frequency. Every capture has a cost and can weigh down an already overloaded process.

## 6. JFR: Recording the JVM Timeline

### 6.1. How Does JFR Differ from Snapshots?

Java Flight Recorder records timestamped events over a period of time. Depending on the JDK, settings, and enabled events, a recording can contain:

- CPU execution samples and thread scheduling.
- Allocation samples/events.
- Garbage collection and GC phases.
- Safepoints and VM operations.
- Monitor contention and thread parking.
- Class loading, compilation, and deoptimization.
- Exceptions, socket/file I/O, and other runtime events.

JFR helps reveal what unfolded before, during, and after an incident. It is especially useful when an issue occurs only transiently and you cannot predict when to take a dump.

JFR does not record every instruction, every allocation, or the entire object graph by default. Recordings depend on event configuration, thresholds, stack trace settings, and buffer policy. It does not replace a heap dump when you need a dominator tree or GC root paths.

### 6.2. Starting a Recording with jcmd

```bash
jcmd <pid> JFR.check
jcmd <pid> JFR.start name=runtime-diagnostic settings=profile duration=120s filename=/secure-dumps/runtime-diagnostic.jfr
```

`profile` is a common configuration for targeted investigations; event volume and overhead depend on the JDK. You can choose other settings suited to your needs, such as the lighter default configuration for long recordings. Check `jcmd <pid> help JFR.start` and the settings files on the running JDK.

If you want to control when to dump manually, start a recording without a duration and dump/stop it later:

```bash
jcmd <pid> JFR.start name=incident settings=profile
jcmd <pid> JFR.dump name=incident filename=/secure-dumps/incident.jfr
jcmd <pid> JFR.stop name=incident
```

`JFR.dump` writes a recording file at the moment of the dump; `JFR.stop` stops the recording. `JFR.check` can be used to inspect active recordings.

### 6.3. Using JFR Continuously or for Short Windows

Two common patterns:

- **Continuous recording:** writes to a ring buffer with bounded size/age, retaining the recent window so it can be dumped when an incident occurs.
- **Time-bounded recording:** records over a targeted interval, e.g. 1–5 minutes while reproducing a latency spike.

Continuous recording is useful when incidents are hard to reproduce, but you must set disk/buffer limits and dump rules. Time-bounded recording limits size and cost, though it can miss incidents occurring outside the window.

### 6.4. Reading Recordings

You can view a summary with the `jfr` command-line tool:

```bash
jfr summary /secure-dumps/runtime-diagnostic.jfr
jfr print --events jdk.GarbageCollection,jdk.ExecutionSample /secure-dumps/runtime-diagnostic.jfr
```

Event names and `jfr print` options depend on the JDK. Java Mission Control (JMC) provides a timeline UI, event browser, thread/CPU views, allocation, and GC analysis.

When analyzing:

1. Identify the incident time window by timestamp.
2. Inspect CPU load and execution samples by thread/method.
3. Inspect allocation pressure and classes allocating heavily.
4. Correlate GC pauses, concurrent phases, and safepoints.
5. Inspect monitor contention, thread parks, and I/O if events are enabled.
6. Compare before/after the incident rather than looking at a single event in isolation.

### 6.5. JFR Overhead and Limits

JFR is designed for production diagnostics with low overhead in appropriate configurations, yet overhead is not zero. Dense events, deep stack traces, allocation profiling, and long recordings can increase CPU, memory, or disk I/O.

Choose settings to match the question, bound duration/capacity, monitor recording health, and measure impact on representative workloads. If high allocation detail is needed, enable it only during a targeted investigation window.

## 7. Comparing the Four Tools by Cost and Depth

| Criterion | Histogram | Heap dump | Thread dump | JFR |
|---|---|---|---|---|
| Data model | Aggregated by class | Object graph at snapshot | Thread/stack/lock snapshot | Event timeline |
| Retained heap/GC roots | No | Yes, via analyzer | No | Does not replace heap dump |
| CPU/method timeline | No | No | Only stacks at capture time | Yes, via samples/events |
| Deadlock/lock owner | No | No | Can detect and analyze | Can record contention/park events |
| Allocation trend | Only by comparing snapshots | Snapshot of existing objects | No | Events/samples depending on settings |
| Artifact size | Usually small | Usually large | Usually small to medium | Small to medium, depending on duration/settings |
| Typical impact | May scan heap and affect pauses | High; significant I/O/disk/GC/pause | Usually lower than heap dump, still has cost | Low with appropriate settings, increases with event detail |
| Use first when | Need to narrow down classes | Need to know who retains objects | Threads hung/lock contention | Need timeline or to catch transient issues |

There is no rigid order for every incident. For a CPU spike, JFR is usually useful before a heap dump. For a deadlock, thread dumps are more direct evidence. For memory retention, a histogram can narrow things down before taking a heap dump.

## 8. Choosing Tools by Symptom

| Symptom | Start With | Next Evidence |
|---|---|---|
| Heap usage rises after every batch | Class histograms at multiple points | Heap dump, dominator tree, GC roots |
| One class has abnormally growing instances | Histogram | Heap dump to find owner and reference chain |
| RSS rises while heap is stable | NMT/OS metrics and BufferPoolMXBean | JFR, native profiler, OS memory maps |
| Requests hang, worker pool out of threads | Multiple thread dumps | JFR thread/park/lock events and OS metrics |
| CPU spike | JFR execution samples | OS profiler, thread CPU time, and code paths |
| Deadlock | Thread dumps with lock info | Analyze lock graph and fix lock ordering |
| GC pauses or allocation spike | JFR + GC log | Histogram/heap dump if retention is the cause |
| Class loading grows continuously | ClassLoadingMXBean/JFR | Heap dump to find class loader retention |

## 9. Impact-Ordered Collection Workflow

### 9.1. Step 1: Overview Data, Low Cost

- Record PID, JDK, flags, uptime, and timestamp.
- Collect MXBean snapshots: heap/non-heap, pools, thread count, loaded classes, GC counters.
- Check OS/container CPU, RSS, memory limit, and disk space.
- If a continuous JFR recording exists, inspect the active recording and remaining data window.

### 9.2. Step 2: Brief Snapshots

- For threads/latency: take 2–3 thread dumps spaced a few seconds apart.
- For class growth: take a histogram and compare against baseline or previous snapshot.
- For CPU: take a time-bounded JFR recording before the symptom disappears.

### 9.3. Step 3: Deep Artifacts

- Take a heap dump only when you need the object graph/retained size/GC roots.
- Check disk capacity and acceptable pause duration.
- Save the dump to a restricted-access location.
- Record options used, especially whether unreachable objects were included.

### 9.4. Step 4: Analyze and Correlate

- Histogram: which classes grew?
- Heap dump: which objects hold the graph and through which GC roots?
- Thread dump: which threads are blocked, waiting, or holding locks?
- JFR: which events occurred before latency/CPU/GC changed?
- OS/NMT: do process memory and CPU match the JVM view?

### 9.5. Step 5: Verify the Hypothesis

A good hypothesis connects symptoms to evidence. For example, "Cache keys are not expiring" requires seeing the cache owner in the dominator tree, entry counts growing with workload, and a large retained heap; merely seeing many `HashMap$Node` entries in a histogram is not enough.

After fixing, run the same workload and collect equivalent artifacts to verify. Do not compare two runs that have different JDKs, collectors, heap sizes, or workloads without accounting for those differences.

## 10. Example: Investigating Memory Growth

A service shows post-GC heap increasing across processing batches. A workflow might be:

1. Take a histogram at a stable point after warm-up.
2. Run a representative batch and take a histogram again.
3. Observe `OrderCacheEntry` growing significantly along with `byte[]`.
4. Capture a heap dump at the high-growth point.
5. In MAT, open the dominator tree and see a cache registry retaining most of `OrderCacheEntry`.
6. Use Path to GC Roots to find a static registry holding the cache manager.
7. Cross-check code: eviction only runs when a scheduler is registered; the scheduler was shut down in a lifecycle path.
8. Fix lifecycle/eviction and rerun the batch.
9. Compare histogram, retained heap, and post-GC heap to verify object counts stabilize.

Class names and causes in the example are hypothetical. Histograms locate object groups; heap dumps provide retention paths; source code confirms the lifecycle bug.

## 11. Example: Investigating a Congested Thread Pool

An API starts timing out even though CPU is not high:

1. Take 3 thread dumps spaced 5 seconds apart.
2. See most workers `WAITING` on a queue or `BLOCKED` on the same monitor.
3. Identify the owner thread and stack holding the monitor.
4. If the owner is in a native method, cross-check OS TID and wait channel to see if native I/O is blocked.
5. Capture a JFR recording to inspect thread parks, monitor contention, socket/file I/O, and event timing.
6. Correlate pool active count, queue depth, request latency, and timeouts.
7. Fix lock scope or native timeouts, then verify workers can accept tasks again.

Thread dumps show state/stacks at snapshot time; JFR helps establish timing and event sequence; application metrics confirm the impact on the pool.

## 12. Example: Investigating a CPU Spike

CPU spikes for 30 seconds and drops on its own. A heap dump is usually not the first choice because it does not show which methods consume CPU over time.

1. Start a JFR recording during the spike window.
2. Inspect execution samples by thread and method.
3. Identify CPU-bound threads and dominant call paths.
4. If stacks include native methods, use an OS/native profiler to analyze C/C++ portions.
5. Correlate JIT compilation/deoptimization, allocation, and GC events on the same timeline.
6. If object retention is suspected as an indirect cause, collect a histogram/heap dump afterward.

## 13. Storing and Protecting Artifacts

Heap dumps, JFR, and thread dumps can contain sensitive data:

- Heap dumps can contain passwords/tokens in Strings, request bodies, caches, sessions, and personal data.
- JFR can contain stack traces, class/method names, thread names, URIs, or event payloads depending on events/configuration.
- Thread dumps can contain SQL, URLs, paths, arguments, or data embedded in stack/logging contexts.
- Histograms expose less data yet still reveal class names, packages, and internal structure.

Handling rules:

- Store in directories/volumes with restricted ACLs.
- Use filenames containing PID, timestamp, and incident ID, with no secrets.
- Encrypt at rest/in transit if required by policy.
- Transfer artifacts over approved channels; do not upload to public services.
- Grant access only to personnel who need to perform analysis.
- Delete per retention policy after the investigation.
- Record who collected it, when, and which commands and options were used.

## 14. Common Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| Treating histogram bytes as retained heap | Misjudging which objects retain large memory | Use heap dumps and dominator/retained size |
| Taking a heap dump for every incident | Unnecessary pauses, I/O, and disk pressure | Choose artifacts by question and impact level |
| Assuming a `RUNNABLE` thread always uses CPU | Missing native waits or kernel blocking | Cross-check OS TID, CPU, and native stacks |
| Using one thread dump to conclude deadlock | Confusing temporary waits with deadlocks | Take multiple snapshots and read lock ownership/cycles |
| Treating JFR as a heap dump | Unable to find GC roots/dominator graphs | Use JFR for timelines, heap dumps for object graphs |
| Enabling all JFR events with deep stack traces | Increased overhead and recording size | Choose settings/events based on a hypothesis |
| Comparing histograms across different workloads | Confusing normal object growth with leaks | Keep workload and runtime state comparable |
| Not checking disk before a heap dump | Can fill volumes or disrupt the service | Estimate size, check free space and quotas |
| Writing dumps into public directories | Exposing application data | Use restricted storage with explicit retention |
| Not recording options/commands | Unable to interpret differences between artifacts | Save collection metadata with the incident |

## 15. Artifact Selection and Collection Workflow

1. **Identify symptoms:** memory, thread/lock, CPU, GC, class loading, or I/O.
2. **Confirm process:** PID, JDK version, uptime, collector, and container identity.
3. **Choose lightweight snapshots:** MXBeans, OS metrics, and any active JFR recording.
4. **Pick the first artifact:** histogram for class counts; thread dump for locks/stacks; JFR for timelines.
5. **Collect repeatedly as needed:** timestamped histograms/thread dumps to observe trends.
6. **Escalate evidence depth:** heap dump if retained graphs/GC roots are needed; deeper JFR detail if deeper events are needed.
7. **Monitor impact:** pauses, CPU, disk, container ephemeral storage, and request latency.
8. **Protect data:** access permissions, encryption, retention, and sharing channels.
9. **Analyze by question:** do not mix up shallow size, retained size, thread state, and event duration.
10. **Correlate multiple sources:** MXBeans, GC logs, JFR, dumps, NMT, and OS/container metrics.
11. **Document hypothesis and evidence:** state what is proven vs. what is only possible.
12. **Verify after fix:** run the same workload and compare equivalent artifacts.

## 16. Post-Lesson Self-Check

1. What information does a class histogram provide, and what does it not show about the object graph?
2. How does shallow size differ from retained size?
3. When should you capture a heap dump, and why can it affect production?
4. Which questions do the dominator tree and Path to GC Roots help answer?
5. What information does a thread dump contain about stacks, states, and lock ownership?
6. Why is `RUNNABLE` not synonymous with using CPU?
7. Why should you capture multiple thread dumps spaced a few seconds apart?
8. What types of data does JFR record, and why does it not replace a heap dump?
9. When investigating a CPU spike, why is JFR usually more useful than a heap dump?
10. When is a histogram an appropriate first step before a heap dump?
11. What factors determine the overhead of a JFR recording?
12. What metadata must be recorded to compare artifacts properly?
13. What sensitive data can dumps/recordings contain?
14. How do you verify a memory leak hypothesis using multiple sources of evidence?

## References

- [Java SE 27 `jcmd` documentation](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html)
- [Java SE 27 `jfr` documentation](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html)
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html)
- [Eclipse Memory Analyzer (MAT)](https://eclipse.dev/mat/)
- [Java Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html)

## Key Takeaways

A class histogram is a per-class aggregated snapshot showing instance counts and shallow bytes; it does not reveal GC roots or retained heap. A heap dump captures the object graph for analyzing dominators, retained size, and object reference chains, yet can cause pauses, heavy I/O, and sensitive files. A thread dump reveals thread states, stacks, and lock ownership at a point in time; capture multiple snapshots to distinguish persistent conditions from transient waits. JFR records event timelines such as CPU samples, allocations, GC, safepoints, locks, and I/O depending on settings; it is suited to tracing developments over time but does not replace a heap dump when an object graph is needed. Choose tools by symptom, confirm PID/JDK, record timestamps and options, verify disk/overhead, protect artifacts, and combine multiple sources of evidence before drawing conclusions.
