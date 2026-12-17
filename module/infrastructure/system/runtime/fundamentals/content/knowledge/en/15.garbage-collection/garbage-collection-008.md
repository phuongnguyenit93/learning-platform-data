# Safepoints, Pause Durations, and Causes of Waiting

## 1. Why Does Garbage Collection Need Safepoints?

A garbage collector (GC) must determine which objects remain used by the program and which can be reclaimed. While the program runs, threads can allocate objects, modify references, hold object addresses in registers, or be mid-way through a write operation. If the collector observes memory state right in the middle of a mutation, it could miss an active reference or move an object while application code still uses the old address.

To avoid this, many runtimes coordinate with executing threads at states where the runtime can **safely inspect and process references**. Such states or coordination points are commonly called **safepoints**. When a collection phase requires application code not to mutate the heap, the runtime instructs threads to reach a safepoint or transition into a state the collector knows how to handle.

This lesson belongs to the **Garbage Collection** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtimes independent of programming language. Runtime here refers to the runtime of **programs and software in general**, not belonging to a single programming language. Safepoint mechanisms can appear in memory-managing runtimes, virtual machines, GC-enabled execution environments, and systems needing thread coordination when inspecting or relocating objects.

**Core idea:** a safepoint is a coordination mechanism letting the runtime know a thread's reference state; a pause is the period during which some or all application code is suspended; causes of waiting can lie in waiting for threads to reach safepoints, GC work, memory allocation, or other bottlenecks. These three concepts are related yet not synonymous.

## 2. What Is a Safepoint?

A **safepoint** is an execution position or state at which the runtime can pause or inspect a thread under its safety rules. For a GC capable of relocating objects, the runtime needs to know exactly which references exist so it can update them if objects change location.

Safepoints may be placed at compiler/runtime-controlled positions, such as:

- Certain function calls or transitions between code segments.
- Loop headers/tails or loop back-edges.
- Object allocation points that may need GC coordination.
- Transitions between managed code and native/external code.
- Polling sites where a thread checks whether the runtime is requesting coordination.

Exact placements depend on the compiler, runtime, architecture, and GC algorithm. Not every machine instruction is a safepoint, and not every runtime uses the exact same mechanism.

### A Safepoint Is Not an "Arbitrary Break"

At a safepoint, the runtime can determine:

- Where the thread is in execution code.
- Which references in the stack, registers, or runtime regions must be treated as roots.
- Which state can be stopped, scanned, updated, or resumed.
- Whether the thread is in a critical/native region that GC cannot yet handle directly.

A safepoint is thus part of a contract among the compiler, runtime, GC, and threads—not merely inserting a sleep instruction into the program.

## 3. Why Can't the Collector Scan the Heap Arbitrarily?

Suppose a thread is transferring a reference from variable A to variable B:

```text
Before operation:
    A ─────> Object X
    B = null

Thread updating:
    B = A
    A = null

After operation:
    A = null
    B ─────> Object X
```

If the collector observes an intermediate state disallowed by the GC model, it could misinterpret the reference graph. With moving collectors, the issue is even more acute: when an object moves to a new address, every reference held on the stack or in registers must be accurately identified and updated.

Safepoints let the runtime observe thread state at a defined position, where reference storage conventions and compiler metadata allow the collector to operate safely.

### Do All GCs Stop All Threads?

No. Some collectors use **stop-the-world (STW)** for one or more phases; some perform most work concurrently with the application and pause threads only for short phases; some runtimes use handshakes or narrower coordination mechanisms. Safepoints are a common coordination approach, yet stopping details and scope depend on runtime design.

## 4. How Do Threads Reach a Safepoint?

A common model is **safepoint polling**:

1. The runtime sets a flag or state signaling a safepoint request.
2. Running threads reach a polling point in compiled code.
3. Each thread checks the request and transitions to a paused/coordinated state.
4. The runtime waits until all threads within the required scope reach a safe state.
5. Necessary GC or runtime operations execute.
6. The runtime clears the request; threads resume execution.

```mermaid
sequenceDiagram
    participant GC as Runtime / GC
    participant A as Thread A
    participant B as Thread B
    participant C as Thread C
    GC->>A: Request safepoint
    GC->>B: Request safepoint
    GC->>C: Request safepoint
    A->>A: Reach polling point
    A-->>GC: Now in safe state
    B->>B: Reach polling point
    B-->>GC: Now in safe state
    C->>C: Finish native region / transition state
    C-->>GC: Now in safe state
    GC->>GC: Execute phase requiring application pause
    GC-->>A: Allow resume
    GC-->>B: Allow resume
    GC-->>C: Allow resume
```

This is a conceptual sequence. A runtime may use a polling page, flags in thread-local state, handshakes, signals, or another platform mechanism. Threads that are already blocked or safe might not need to execute to a polling point in the same manner as threads executing application code.

## 5. Safepoint Polling and Polling Pages

Some runtimes insert a lightweight check at compiler-chosen points. Under normal operation, this check has low cost. When GC requests a pause, the runtime alters the state of a region or flag observed by polling operations.

One technique is a **polling page**: threads read from a specially mapped address. Normally, the read proceeds quickly; when coordination is needed, the runtime changes access permissions or page state so the thread enters an appropriate handler.

Not all runtimes use polling pages. Implementations may check a flag in thread-local data, a conditional load instruction, a handshake, or another mechanism.

### Why Does Polling Placement Matter?

If the compiler places polling points too far apart, a thread running a long code path can take a long time to reach the next point. Meanwhile, GC has requested a pause yet must still wait for that thread.

On the other hand, polling too frequently can increase check overhead on normal execution paths. The compiler/runtime must balance polling overhead against time-to-safepoint latency.

## 6. Stack Maps and How Runtimes Locate References

To let the collector scan thread references accurately, the compiler/runtime can generate **stack maps**, **oop maps**, or equivalent metadata. This metadata describes at a specific execution site:

- Which registers currently hold object references.
- Which stack slots hold references.
- Which regions are ordinary data rather than pointers/references.
- What certain frame states or offsets mean for GC and stack unwinding.

Conceptual example:

```text
At safepoint S:
  register R1 -> managed object reference
  stack slot +16 -> managed object reference
  stack slot +24 -> integer value (not a reference)
  register R4 -> temporary pointer / state per metadata
```

If the collector mistakes an integer for a pointer, it may retain unneeded objects or corrupt data when updating references. If it misses a real reference, an active object could be reclaimed or moved without updating the holder.

### Precise vs. Conservative Scanning

- **Precise GC** uses metadata or representation rules to distinguish references from ordinary data.
- **Conservative GC** may treat address-like values as potential references, avoiding mistaken reclamation at the risk of retaining unneeded objects.

Safepoints and stack maps are especially critical for runtimes needing accurate stack/register scanning. Conservative collectors may scan differently, yet still require a safe model so active data is not reclaimed.

## 7. What Is a Stop-the-World Pause?

**Stop-the-world (STW)** is a phase where the runtime suspends managed application threads to perform GC work or runtime operations requiring a stable state.

During STW:

- Application threads stop executing managed code within the paused scope.
- GC workers or runtime threads may continue working.
- Blocked/native threads may be handled according to specific runtime rules.
- External I/O operations outside the process can continue, though callbacks or follow-up work on paused threads will wait.

STW does not mean the entire computer halts. The OS keeps scheduling other processes, devices can complete I/O, and GC workers may be using CPU.

### How Do Pauses Affect Applications?

If a request is handled by paused threads, request response time can increase by the pause duration plus related overhead. If many requests depend on a paused thread pool, latency spikes can appear in bursts.

Even a short pause can noticeably affect p99 latency if it hits right while critical requests are waiting.

## 8. How Do Safepoint Time and GC Pause Time Differ?

Runtimes and observability tools may use different metric names. Read exact definitions, yet conceptually these intervals can be separated:

| Interval | Meaning |
| --- | --- |
| **Safepoint synchronization time** | Time from issuing the request until required threads reach a safe state |
| **Time at safepoint / pause duration** | Time application threads stay stopped inside the safepoint window |
| **GC work time** | Time the collector spends performing mark, scan, copy, compact, or other work |
| **Concurrent GC time** | Time GC works concurrently with the application; not necessarily a pause |
| **Total wall-clock impact** | Overall impact on requests/throughput, possibly combining safepoint wait, pause, CPU contention, and recovery time |

In some logs, "safepoint duration" includes both synchronization time and operation time; in other tools, the two are reported separately. Never compare numbers across runtimes or tool versions without knowing how they measure.

A pause logged as 20 ms does not mean all GC-related activity took only 20 ms. The collector might have run concurrently for seconds beforehand, or application threads may incur post-resume costs afterward.

## 9. Why Does the Runtime Wait for Threads to Reach a Safepoint?

When the runtime requests STW, it needs every thread within the required scope in a safe state. Wait time is typically dictated by the slowest thread to reach that state.

Common causes:

- A thread is inside a long loop lacking suitable polling points.
- A thread is inside native/foreign code and has not transitioned back to a runtime-managed state.
- A thread holds a critical region or pinning that cannot be stopped normally.
- A thread is delayed by the OS scheduler due to CPU overload.
- A thread is waiting on a lock or executing a prolonged synchronization operation.
- A thread is mid-transition between managed and native execution.

### Example of One Thread Delaying a Safepoint

```text
Thread A: polling point → safepoint reached
Thread B: polling point → safepoint reached
Thread C: long-running native call -----------------> returns
                                                        |
                                                        v
                                               safepoint reached

GC: request ────────────────────────────────────────────┘
    waits for A, B and C before beginning STW work
```

Threads A and B are ready, yet the runtime may still wait for C because C is in a region that cannot yet be scanned or safely paused. Once C returns to a managed state, the runtime proceeds.

## 10. Threads in Native Code or Blocked States

Applications may call native libraries, drivers, I/O systems, or external APIs outside the runtime. During that time, a thread might not run managed code or pass through standard managed polling points.

The runtime typically needs to track what state a thread is in:

- **Managed/runnable:** executing code where GC can coordinate via safepoints.
- **Blocked/waiting:** waiting on I/O, locks, conditions, or events; the runtime can treat this as safe if needed references are already recorded.
- **Native/foreign:** executing code outside the runtime; needs transition rules, pinning, or handles so GC does not move/reclaim data used by native code.
- **At safepoint:** has reached the required coordination state.

State names vary by runtime. The key point is that **blocked does not automatically imply safe**, and **native code does not automatically stall GC**. Runtimes can support native transitions, handles, pinning, or handshakes to manage these cases.

### Critical Native Sections

Some APIs let native code directly access GC-managed data regions for a duration. If the runtime cannot move objects while native code holds raw addresses, it may pin objects or defer certain work. Excessive or prolonged pinning can reduce compaction efficiency and increase fragmentation.

## 11. Handshakes and Narrower Coordination Than Global Safepoints

Not every runtime operation requires pausing all threads. Some runtimes use **thread handshakes** or localized coordination mechanisms to ask a specific thread to perform work at its own safe point.

For example, the runtime may need to:

- Update thread-local state.
- Collect stack information for a single thread.
- Perform a bounded reference-management operation.
- Synchronize a runtime state without halting the whole application.

Handshakes can shrink the blast radius compared to global safepoints, yet do not eliminate all coordination costs. If an operation needs a globally consistent state, the runtime may still coordinate many threads or use a broader stop phase.

## 12. GC Phases That Can Cause Pauses

A GC cycle can consist of multiple phases. Names and order depend on the algorithm:

| Conceptual Phase | Work | Might Need a Pause? |
| --- | --- | --- |
| **Initial mark/root snapshot** | Capture initial root set or start marking state | Often may need a short pause |
| **Concurrent marking** | Traverse object graph while the application keeps running | Usually runs concurrently |
| **Remark/final mark** | Finalize reference mutations produced during concurrent marking | May need a pause |
| **Reference processing** | Handle weak/soft/phantom or special runtime references | May occur inside or outside pauses |
| **Evacuation/copying** | Move live objects to new regions | May need pauses or concurrent coordination depending on collector |
| **Pointer update/relocation** | Update references after relocation | May need pauses, barriers, or concurrent mechanisms |
| **Compaction** | Compact memory regions to reduce fragmentation | Often needs strong coordination; approach varies by collector |
| **Cleanup/reclaim** | Reclaim unused regions and update metadata | Can run concurrently or during pauses |

Not every collector has all of these phases. For instance, a non-moving collector may skip evacuation; a concurrent collector may use read/write barriers to cut pause work; a generational collector may collect a small region instead of the entire heap.

## 13. Why Do Some Phases Need to Stop the Application?

Some operations require a consistent heap state or must update references without the application concurrently writing to the same locations:

- Accurately capturing initial roots.
- Completing marking after threads created/modified references.
- Moving objects and updating all references without letting threads use old addresses.
- Changing region ownership or altering object mapping tables.
- Performing compaction when concurrent read/write barriers are not used.

Concurrent collectors can trade part of a pause for barriers, metadata, or more complex synchronization protocols. That does not mean pauses disappear entirely; short coordination phases usually remain.

### Write Barriers and Read Barriers

- A **write barrier** is executed when code writes a reference, helping GC record mutations or preserve invariants during concurrent marking.
- A **read barrier** is executed when code reads a reference, helping detect or handle references to relocated objects.

Barriers let the collector work concurrently with mutators in some designs, yet add overhead to read/write paths and require the runtime/compiler to follow the protocol strictly.

## 14. Causes of Waiting Are Not Always GC Pauses

When a thread appears "frozen" or requests slow down, do not attribute every wait to STW. Classify them:

| Cause | What Happens | Symptoms |
| --- | --- | --- |
| **Safepoint synchronization** | Runtime waits for threads to reach a safe state | Logs show sync time larger than GC work time |
| **STW GC work** | Application threads paused during a GC phase | Clear pause events with cause and duration |
| **Allocation stall** | Thread needs memory yet lacks suitable space or waits on GC/reclaim | Latency rises around allocations; high heap pressure |
| **Mutator assist** | Application thread performs part of GC work to help the collector | Thread runs yet business throughput drops |
| **GC worker contention** | GC workers compete with the application for CPU or resources | GC duration rises under high CPU saturation |
| **Lock contention** | Thread waits on mutex/monitor/allocator locks | Stack traces or profilers show lock wait time |
| **OS scheduling delay** | Thread is not scheduled onto CPU promptly | High CPU run queue; runnable thread not executing |
| **Paging/swap** | Needed memory pages must be loaded from backing store | Page faults, disk I/O, or memory pressure |
| **I/O or downstream wait** | Thread waits on network, disk, or external services | Blocked time rises without necessarily having GC events |

A single request can experience several causes back-to-back. For instance, a GC pause halts a thread pool; queues grow; after resuming, the request continues yet waits on the database. Looking solely at total request time will not isolate the GC portion.

## 15. Allocation Pressure and GC Triggers

A common reason GC starts is **allocation pressure**: the program creates objects faster than reclamation or the current allocation region is nearly full.

GC may trigger when:

- Eden/young generation or allocation region runs out of space.
- Heap reaches an occupancy or trigger threshold.
- A large allocation request needs a suitable region.
- The runtime detects heap or native resource usage crossing a threshold.
- An explicit collection is requested via API or tooling.
- A concurrent cycle must start early to avoid running out of free space.

When an allocation cannot complete immediately, a thread may have to wait for a GC phase, acquire more memory, or take a slow allocation path. This is an **allocation stall**, which can occur even when a GC event does not generate a correspondingly long pause.

### Large Allocations

A very large object may require a contiguous region or a special space depending on the allocator/collector. If no suitable region is available, the runtime may trigger collection, search another region, compact, or fail allocation. Not every GC treats large objects identically.

## 16. Mutator Assist: Applications Doing GC Work

In some concurrent collectors, application threads (*mutators*) may have to execute part of GC work rather than solely running business logic. This mechanism is often called **mutator assist** or allocation assist.

For example, when a thread allocates rapidly, the runtime may require that thread to help mark or copy so the collector keeps up with the allocation rate.

This can cause:

- Thread CPU time rises without a corresponding rise in business throughput.
- Request latency increases despite no long STW pauses.
- High allocation rates increase assist work.
- Some threads perform more GC work than others depending on workload.

Mutator assist is not necessarily a bug. It is a work-distribution mechanism helping GC meet memory targets, though it can impact latency and should be spotted in profilers/GC metrics.

## 17. Concurrent GC Cuts Pauses with Trade-Offs

**Concurrent GC** performs part of collection work while application threads continue running. It can shorten STW durations, yet typically incurs other costs:

- Uses CPU concurrently with the application.
- Uses barriers on reference reads/writes.
- May have to re-mark because mutators keep modifying the object graph.
- May require reserve memory while objects are marked/relocated.
- Can hit allocation stalls if the collector cannot reclaim fast enough to match allocation rates.

### Concurrent Does Not Mean Zero-Pause

A collector may have:

1. Short pause to capture roots.
2. Concurrent marking.
3. Short pause for remark.
4. Evacuation or reference updates concurrently or per region.
5. Short pause to finalize certain state transitions.

The goal is generally cutting long pauses or controlling latency, not necessarily eliminating every stop.

## 18. Factors That Lengthen Pauses

| Factor | Why It Can Lengthen Pauses |
| --- | --- |
| **Large heap/object graph** | Must scan or process more references |
| **Many threads** | Must coordinate many threads and collect their state |
| **Slow thread reaching safepoint** | Runtime must wait for the last thread within the required scope |
| **Many roots/handles** | Large root set increases scan work |
| **Dense object graph** | Many reference edges to traverse/update |
| **Many live objects** | Marking/copying/compaction must process more data |
| **Pinning/native critical regions** | Some objects or regions are harder to move/reclaim |
| **CPU contention** | GC workers or coordinating threads do not get enough CPU |
| **Memory pressure** | Page allocation, paging, or reclaim slows down work |
| **Reference/finalizer processing** | Special reference types or cleanup require extra processing |

Long pauses cannot be blamed solely on a large heap. A large heap with few live objects and a fitting collector can have short pauses; a small heap with many roots, stuck threads, or CPU overload can still produce substantial pauses.

## 19. Safepoint Latency and Safepoint Bias

**Safepoint latency** is the time needed for threads to reach a safe state after the runtime requests it. This is distinct from the time the collector actually spends working inside the pause.

A thread can increase safepoint latency if:

- It is in a long loop without suitable polling points.
- It executes native code without reporting state.
- It is inside a critical section unable to transition state.
- It is delayed by the OS scheduler.
- It holds a runtime state that must be released before coordination.

Some logs or tools use the term **safepoint bias** to describe skew/divergence between when a safepoint is requested and when threads actually observe or respond to it, or how time gets attributed to the sync phase. Exact definitions depend on the runtime and tooling; read metric documentation before interpreting.

### Thread-Level Analysis

If an event has a long sync time, look for:

- Which thread was last to reach the safepoint?
- Was that thread running managed code, native code, or blocked?
- Are thread stack traces or native stacks available at request time?
- Was there a hot loop or long processing segment without yield/poll?
- Was CPU saturated, preventing the thread from being scheduled?

Do not merely tweak GC frequency or heap size if the true culprit is a thread failing to reach safepoints promptly.

## 20. Safepoints in Long Loops and Native Calls

A very long processing loop can leave a thread far from the next polling point. A prolonged native call may also bypass managed runtime polling mechanisms.

Pseudocode example:

    while has_more_data():
        process_large_chunk_without_runtime_polling()

If the compiler/runtime does not place coordination points suitably within this loop, the thread may respond slowly to safepoints. The fix is not arbitrarily adding `sleep`, but examining:

- Does the runtime support safepoint polling or yielding inside loops?
- Can work be broken into smaller batches?
- Do native APIs provide blocked/transition state reporting?
- Can holding raw managed pointers across native calls be avoided?
- Is object pinning or handle usage required per runtime contract?

This is an integration issue spanning application code, compiler, runtime, and native libraries.

## 21. Finalizers and Reference Processing Add Work

Some runtimes have special reference types or finalization mechanisms. The collector may have to:

- Identify objects kept alive solely by weak/soft/phantom references.
- Process reference queues.
- Schedule finalizers or cleanup callbacks.
- Coordinate with dedicated threads executing cleanup.

This work can occur inside GC phases, concurrent phases, or post-pause depending on the runtime. Slow or blocked finalizers can delay object reclamation, raising retained memory even after GC detects the objects are no longer normally used.

Do not assume finalizers run the instant an object becomes unreachable or run on the same thread as GC. Mechanisms and timing depend on the runtime.

## 22. Reading GC Logs and Metrics

When analyzing GC, combine metrics instead of inspecting a single pause number:

| Metric | Question to Answer |
| --- | --- |
| **GC cause/reason** | Why did the cycle or GC phase start? |
| **Safepoint sync time** | How long did threads take to coordinate? |
| **Pause duration** | How long were application threads stopped? |
| **GC work duration** | How long did the collector work and in which phases? |
| **Heap before/after** | How much did GC reclaim and how many live objects remain? |
| **Allocation rate** | How fast does the application create new data? |
| **Promotion/survival rate** | How many objects survive across generations/regions? |
| **Concurrent CPU time** | How much CPU did GC consume while the application kept running? |
| **Allocation stall/assist** | Did application threads have to wait or perform GC work? |
| **Thread state/stack** | Which thread delayed safepoints or waited on resources? |

Metric names and units vary across runtimes. One tool may report pause as pure STW time; another may bundle synchronization or cleanup. Always verify event definitions.

## 23. Example: Reading a Safepoint Event

Suppose a conceptual log records:

```text
Safepoint operation: GC collection
Requested at: 10:00:00.000
All threads safe at: 10:00:00.085
GC pause work: 10:00:00.085 - 10:00:00.112
Resume: 10:00:00.114

Synchronization: 85 ms
Pause work: 27 ms
Release/resume overhead: 2 ms
```

Interpretation:

- The runtime spent 85 ms waiting for all required threads to reach a safe state.
- Application-stopped work during the GC phase took 27 ms.
- Releasing state and resuming threads took another 2 ms.
- Wall-clock impact from request to resume was about 114 ms.

In this example, waiting for threads to reach the safepoint exceeded actual GC work time. Tuning the GC algorithm alone may not fix the root cause; investigate the thread slowing down synchronization.

These figures only illustrate phase separation, not standard thresholds or measurements from a specific runtime.

## 24. Example: Short Pauses Yet High Request Latency

A service has 15 ms GC pauses, yet p99 request latency jumps by 200 ms during load spikes. Multiple causes may exist:

1. Safepoint synchronization added wait time before the pause.
2. Concurrent GC consumed CPU, slowing request-processing threads.
3. Allocation stalls forced requests to wait for memory regions.
4. Mutator assist made application threads perform GC work.
5. After the pause ended, queue backlogs grew and requests had to wait for workers.
6. The database or downstream service had high latency at the same time.

To distinguish these, correlate request timelines, GC logs, thread states, allocation rates, queue depth, and downstream latency. Temporal correlation alone does not prove GC is the sole cause.

## 25. How to Investigate Long Pauses or Waits

An investigation can proceed in order:

1. **Identify what kind of time rose:** pause, safepoint sync, concurrent GC, allocation stall, or request latency?
2. **Check GC cause:** was the cycle triggered by allocation pressure, threshold, explicit request, or something else?
3. **Break down phases:** initial mark, remark, evacuation, cleanup, or collector-specific phases.
4. **Find slow threads:** identify the last thread to reach the safepoint and its state.
5. **Inspect native/blocked threads:** are there long native calls, critical sections, pinning, or locks?
6. **Check CPU load:** are threads runnable yet starved of CPU by the scheduler?
7. **Examine heap and allocations:** are live objects, allocation rates, promotions, or reclamation volumes abnormal?
8. **Check mutator assist/stalls:** are business threads doing GC work or waiting on allocation?
9. **Align with application timeline:** request latency, queue depth, I/O, and downstream services.
10. **Retest with the same workload:** confirm changes actually reduced the problematic time segment.

### Data to Collect

- GC logs/events with timestamps and causes.
- Safepoint synchronization and pause durations if provided by the runtime.
- Thread dumps/stack traces near pause timestamps.
- Native stacks or transition states if native calls exist.
- CPU utilization, run queues, and memory pressure.
- Heap occupancy, allocation rates, and object survival.
- Request latency percentiles, queue depth, and downstream timings.

## 26. Ways to Reduce Pauses and Waiting

Suitable actions depend on the identified cause:

| Identified Cause | Approaches to Consider |
| --- | --- |
| Thread slow to reach safepoint in long loop | Break up work, use runtime-supported polling/yield, check compiler/runtime |
| Native call holding thread long | Use proper transition/blocked-state APIs, shorten critical region duration |
| Large heap/object graph | Cut unnecessary allocations, control object lifetimes, pick a fitting collector |
| Excessive allocation rate | Cut temporary object creation, reuse in bounded fashion, stream/batch data |
| High mutator assist | Review allocation pressure, collector throughput, and CPU capacity |
| Concurrent GC CPU contention | Adjust concurrency/capacity from measurements, avoid oversubscription |
| Many live objects/high promotion | Inspect caches, queues, retention, and data lifetimes |
| Prolonged pinning | Shorten pin duration or use handles/copies per runtime contract |
| Post-pause queue backlog | Apply appropriate backpressure and capacity |

Do not optimize solely to cut pause counts while ignoring throughput, CPU, footprint, and overall latency. A collector with shorter pauses that uses much more concurrent CPU can slow requests down on a saturated system.

## 27. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "A safepoint is when a thread sleeps." | It is a state where the runtime can safely observe/coordinate threads; not simply sleeping. |
| "Every machine instruction is a safepoint." | Safepoints usually exist at compiler/runtime-defined sites; not necessarily at every instruction. |
| "When GC starts, every thread stops instantly." | The runtime may have to wait for threads to reach safepoints or transition to safe states. |
| "Safepoint sync time and GC pause time are the same." | One is time waiting for threads to coordinate; the other is time the application is paused for runtime work per metric definitions. |
| "Blocked threads are always safe for GC." | Also depends on reference state, native transitions, pinning, and runtime contracts. |
| "Concurrent GC has no pauses." | Many concurrent collectors still require short stop phases. |
| "Long pauses are always caused by too large a heap." | Slow threads reaching safepoints, CPU saturation, root scans, pinning, or other GC phases can also be the cause. |
| "A page fault is always a memory access error." | Normal page faults exist, such as demand paging or COW; check fault type. |
| "Short GC pauses mean requests are guaranteed fast." | Allocation stalls, mutator assist, CPU contention, queues, and I/O can still raise latency. |
| "Increasing heap always reduces pauses." | A larger heap can lower frequency for some GCs yet can increase data to process or footprint. |
| "A native thread cannot slow down safepoints." | If the runtime has not recorded a safe native state or the thread holds a critical region, it can delay coordination. |
| "Finalizers run right when an object becomes unreachable." | Timing and cleanup threads depend on the runtime; finalization can delay reclamation. |

## 28. Self-Check

**Question 1.** Why does a collector need safepoints when scanning stack and register references precisely?

**Question 2.** The runtime requests STW at 10:00:00.000, yet the last thread only reaches the safepoint at 10:00:00.090. What does this interval reflect?

**Question 3.** GC pause work takes 20 ms while safepoint synchronization takes 150 ms. Which part should be investigated first?

**Question 4.** A thread is inside a long native call. Why can it make the runtime wait before starting a GC phase?

**Question 5.** How can concurrent GC reduce pauses, and what trade-offs does it involve?

**Question 6.** A thread is waiting on I/O. Can we assume by default it is always safe for GC to relocate objects?

**Question 7.** A thread allocates many objects and simultaneously executes marking as required by the runtime. What might this mechanism be called?

**Question 8.** Pauses are low yet p99 latency is high. Which types of metrics should be cross-checked?

### Suggested Answers

1. So the runtime knows exact locations and live references, while avoiding observing partially updated state or missing references needing updates.
2. This is **safepoint synchronization time** — the runtime waiting for required threads to reach a safe state.
3. Investigate the thread delaying the safepoint first: thread state, native calls, long loops, critical regions, and scheduler delays.
4. The thread might hold raw references or be in a state the runtime cannot yet scan/update; the runtime needs native transitions, handles, pinning, or corresponding coordination.
5. By running marking/cleanup concurrently with the application and using barriers; trading off CPU, barrier overhead, metadata, and possibly still needing short pauses.
6. **No.** The runtime needs to know reference state and native/blocked transitions; merely waiting does not prove all references are safe.
7. **Mutator assist / allocation assist** — application threads participating in part of GC work.
8. Cross-check safepoint sync, pauses, concurrent GC CPU, allocation stalls/assist, thread scheduling, queue depth, and downstream I/O latency.

## 29. Key Takeaways

When GC or the application appears "stalled," ask:

1. **What is the runtime requesting?** Safepoint, STW collection, handshake, or another operation?
2. **Are threads in a safe state yet?** Is any thread slow to reach a safepoint or inside a native/critical region?
3. **Where is the time going?** Synchronization, pause work, concurrent GC, allocation stalls, or resource waits?
4. **Which phase is the collector in?** Mark, remark, reference processing, evacuation, relocation, or cleanup?
5. **What is the impact on the application?** Direct pauses, CPU contention, assist, backlogs, or downstream latency?

Safepoints give the runtime a coordinated state to observe and process references; stop-the-world pauses are periods when the application stops to carry out work requiring that state. Waiting to reach safepoints can exceed GC execution time, while concurrent GC can still consume CPU and trigger allocation stalls or mutator assist. Separating these intervals and causes enables accurate diagnosis instead of blaming every delay on a single "GC pause" number.

For **program and software runtimes in general**, understanding safepoints, thread states, and GC pauses explains why a collector must coordinate with execution threads, why a native thread can delay a collection phase, and why request latency can be high even when reported pauses are fairly short.
