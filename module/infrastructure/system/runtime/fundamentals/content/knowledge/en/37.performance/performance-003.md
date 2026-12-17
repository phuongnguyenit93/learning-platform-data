# Sampling Profiling and Event-Based Profiling

## Learning objectives

In the **Performance** chapter of **RUNTIME_FUNDAMENTALS — Understanding runtimes independent of programming languages**, this lesson helps you:

1. Explain profiling and distinguish sampling profiling from event-based profiling.
2. Understand how a sampling profiler observes instructions, threads, and call stacks at selected points in time.
3. Understand how an event-based profiler records events, start/end pairs, and durations.
4. Evaluate accuracy, overhead, missed data, and collection biases.
5. Distinguish CPU time, wall-clock time, on-CPU, and off-CPU profiling.
6. Read call trees, flame graphs, timelines, and aggregated metrics from profiles.
7. Choose the right method for the performance question and runtime characteristics.
8. Combine sampling with event tracing to locate hotspots and explain root causes.
9. Design a repeatable, comparable measurement that verifies optimizations.

> **Scope:** Runtime in this module means the execution environment of **programs and software in general**, not belonging to a single programming language. Profiling can observe processes, threads, instructions, system calls, allocations, locks, I/O, scheduler activity, garbage collection, or application-emitted events. Tools and level of detail depend on the operating system, hardware, runtime, compiler, and instrumentation mechanism.

## 1. What questions does profiling answer?

Profiling is the process of collecting and analyzing data while a program executes to understand how it uses time or resources.

Common questions include:

- Which function or module consumes the most CPU?
- Are threads running or waiting?
- Why does a request have high latency?
- Is time spent in application code or system calls?
- Is significant time spent in allocation, garbage collection, or lock contention?
- How long does an I/O operation take and which dependency is it waiting on?
- Did the hot path change after a release?
- Did an optimization actually improve throughput and latency?

No single profile type fits every question. The collection method determines what evidence can be observed.

Two main families of methods:

- **Sampling profiling:** takes a state sample at selected points in time, typically repeating periodically or on hardware events.
- **Event-based profiling:** records specific events when they occur, such as function entry/exit, allocations, lock waits, system calls, or request start/finish.

Both methods complement each other. Sampling typically helps locate resource-consuming regions broadly; event data helps understand the ordering and duration of specific activities.

## 2. What is sampling profiling?

A **sampling profiler** periodically or conditionally observes program state at a point in time. A sample may contain:

- Process and thread ID.
- Instruction pointer or program counter.
- Call stack if the tool can collect it.
- CPU/core or scheduler state.
- Timestamp.
- One or more hardware counters.

For example, a profiler samples running threads periodically. If many consecutive samples show the instruction pointer inside the same code region, that region is likely consuming significant CPU.

~~~mermaid
flowchart TD
    A["Running program"] --> B["Sampling trigger"]
    B --> C["Capture state at sample time"]
    C --> D["Store instruction pointer / stack / thread"]
    D --> E["Repeat multiple times"]
    E --> F["Aggregate samples into profile"]
    F --> G["Hotspot / call tree / flame graph"]
~~~

Sampling does not record every instruction or every function call. It observes a set of points in time, then uses sample counts and weights to estimate where resources are used.

### A simple example

Suppose a profiler collects 1,000 CPU samples over a measurement interval:

| Code region | Sample count |
| --- | ---: |
| `parse` function | 500 |
| `validate` function | 250 |
| `render` function | 150 |
| Runtime/system code | 100 |

If samples carry equal weight and collection has no major bias, `parse` accounts for roughly half of the observed CPU samples. This is an estimate of CPU usage during the interval, not an exact count of how many times `parse` was called.

## 3. How do sampling profilers collect samples?

Several common approaches:

- **Timer-based sampling:** uses a timer or periodic mechanism to request state capture.
- **CPU sampling:** samples only when a thread is running on the CPU.
- **Wall-clock sampling:** samples on real time, capable of capturing waiting threads as well.
- **Hardware-counter sampling:** hardware counts a specific event type and triggers a sample upon reaching a threshold.
- **Scheduler sampling:** observes thread states or state transitions via OS mechanisms.

These methods do not yield the same kind of data. A profile that samples only running threads may not explain time requests spend waiting on network or locks.

### Sampling frequency

Higher frequency produces more samples and can resolve hotspots better, but it can also:

- Increase overhead.
- Generate large data volumes.
- Increase stack unwinding and symbolization cost.
- Alter program timing.

Lower frequency reduces cost but can miss short code segments or rare activities.

There is no single right frequency for every application. Choose based on workload duration, acceptable overhead, and the question being asked.

## 4. Sampling is a statistical estimate

A single sample only reveals state at one moment. Aggregating many samples estimates how time or resource usage is distributed.

If a function appears in many CPU samples, it suggests the function consumes significant CPU. However, sample count does not equal function call count.

For example:

- Function A is called once and runs for 5 seconds.
- Function B is called 10,000 times for 10 microseconds each.

Function A can receive far more CPU samples despite a much lower call count.

### Error and confidence

Results depend on:

- Total sample count.
- Measurement duration.
- Representativeness of the workload.
- Execution-time distribution.
- How sampling timestamps are chosen.
- Ability to capture stacks.
- Overhead and lost data.

With few samples, small differences between two functions may simply be statistical noise. When comparing, run long enough, repeat multiple times, and check variance rather than relying on one run.

## 5. Sampling bias and aliasing

Sampling can become biased if sampling times correlate with periodic program activity.

For example, if a loop has a regular period and the profiler samples at a fixed interval nearly matching it, the profiler may repeatedly observe the same point and miss the rest.

Sources of bias include:

- Sampling interval synchronizing with workload periodicity.
- Workload too short relative to the sampling interval.
- Threads or processes running only in short bursts.
- Stack capture failing in certain code regions.
- Samples taken only on-CPU, omitting waiting time.
- Unrecognized modules or symbols.

Some profilers introduce jitter or varying sampling periods to reduce periodicity alignment. Specific handling depends on the tool.

Never interpret a sampling profile as a complete record of every action that occurred.

## 6. What is event-based profiling?

**Event-based profiling** records predefined events when they occur or finish. Examples:

- Function entry and function exit.
- Request start and request finish.
- Memory allocation and deallocation.
- Lock acquire, lock wait, and unlock.
- System call start and end.
- I/O submission and I/O completion.
- Context switch.
- Garbage collection start/stop.
- Thread create/exit.
- Timer firing or callback invocation.
- Queue enqueue/dequeue.

An event record may contain:

- Event type.
- Timestamp.
- Process/thread/task identity.
- Resource or object ID.
- Operation/request/correlation ID.
- Selected payload or metadata.
- Duration or link to a matching event.

~~~mermaid
sequenceDiagram
    participant P as Process
    participant C as Collector
    P->>C: RequestStart(id)
    P->>C: DependencyCallStart(id)
    P->>C: DependencyCallEnd(id)
    P->>C: RequestEnd(id)
    C->>C: Pair events and compute duration
    C->>C: Aggregate profile/timeline
~~~

An event profiler can count events, aggregate durations, build call trees, or retain timelines. Recording events does not necessarily mean keeping an entire detailed trace; tools may aggregate or filter data before storage.

## 7. How event profiling differs from event tracing

The two concepts are closely related, though their goals can differ:

- **Event profiling:** uses events to measure frequency, duration, cost, or resource distribution; often aggregates by function, event type, or group.
- **Event tracing:** preserves ordering and relationships of events over time, typically to follow a request or chain of activities across components.

A system can produce both profiles and traces from events. The boundary is not absolute; the key is knowing at what level of detail data has been aggregated, filtered, or retained.

Example:

| Data | Question answered well |
| --- | --- |
| Total function call count | How many times was the function called? |
| Duration histogram | What are typical durations and tail latency? |
| Event timeline | Which event happened before/after another? |
| Distributed trace | Which services/dependencies did the request traverse? |
| Aggregated event profile | Which operation types consume the most total time? |

## 8. Measuring duration with event pairs

Many operations are represented by a start/end event pair:

~~~text
OperationStart(timestamp = 100)
OperationEnd(timestamp = 145)
Duration = 45 time units
~~~

To calculate duration accurately, you must:

- Match the right start with the right end.
- Use a clock with appropriate semantics.
- Handle missing or duplicate events.
- Determine whether operations can nest or execute concurrently.
- Determine what end event cancellations and timeouts emit.

### Pairing by ID

If multiple requests run concurrently, event names alone are not enough. Request IDs, operation IDs, or span IDs are needed to pair accurately:

~~~text
Start(id=R1)
Start(id=R2)
End(id=R2)
End(id=R1)
~~~

Do not pair strictly by global order if operations can overlap or complete out of start order.

## 9. Event loss, buffers, and backpressure

Event-based collection can generate large volumes of data. Collectors typically use in-memory buffers or batched writes.

Events can be lost when:

- Buffers fill up.
- Consumers write data slower than producers emit it.
- The process crashes before flushing.
- The system filters or samples events.
- The collector is CPU- or I/O-constrained.
- The event source cannot emit in certain contexts.

A profile missing events can distort durations, counts, or causal sequences.

### Checking signs of data loss

Inspect:

- Dropped/lost event counters.
- Buffer utilization.
- Collector throughput.
- Input vs. output event counts.
- Abnormal timestamp gaps.
- Unmatched start events without ends, or ends without starts.
- Warnings from the kernel/runtime tracing subsystem.

Do not assume an event trace is complete merely because the trace file was created successfully.

## 10. Overhead and observer effect

Recording events typically performs work at every instrumentation point:

- Reading the clock.
- Creating an event record.
- Fetching thread/context IDs.
- Writing to a buffer.
- Optionally capturing stacks or metadata.
- Synchronizing the collector if buffers are shared.

If events occur very frequently, instrumentation cost can be substantial. Measurement itself can slow the program, alter contention, or change thread scheduling.

Sampling usually has lower overhead when the goal is locating broad hotspots, though not always. Hardware sampling, stack unwinding, and profiler modes can still introduce noticeable cost.

### Measuring profiler overhead itself

Compare:

1. Workload with profiler disabled.
2. Workload with sampling.
3. Workload with event collection.
4. Workload with different filtering or event-sampling configurations.

Compare throughput, latency, CPU, memory, and runtime duration. Use identical inputs and conditions, and repeat runs.

If instrumentation significantly alters the workload, treat results as behavior under observation rather than uninstrumented performance.

## 11. Sampling vs. event-based profiling: comparison

| Aspect | Sampling | Event-based |
| --- | --- | --- |
| Collection method | Observes state at sampled moments | Records events when they occur |
| Primary data | Instruction pointer, stack, thread, counters | Event type, timestamp, ID, payload, duration |
| Frequency | Periodic or on counter overflow | Proportional to event occurrences |
| CPU hotspots | Well suited | Possible if instrumented at the right points |
| Exact call count | Not directly | Can count entry events |
| Per-operation duration | Requires additional techniques | Strong when start/end pairs are complete |
| Event ordering | Usually incomplete | Can preserve timeline |
| Overhead | Usually lower with sparse sampling | Can be high if events are dense |
| Rare/short events | Can be missed | Captured if the event is instrumented |
| Data volume | Usually more compact | Can grow very rapidly |
| Main biases | Sampling bias and statistical noise | Instrumentation overhead and event loss |
| Best fit | Finding where resources are consumed | Explaining operations, lifecycles, and ordering |

Neither method is automatically more accurate in all cases. Quality depends on the question, instrumentation, data completeness, and measurement environment.

## 12. CPU profiling and wall-clock profiling

A common mistake is treating CPU time and wall-clock time as identical.

- **CPU time:** time a thread actually executes on the CPU.
- **Wall-clock time:** real elapsed time from the start to the end of an operation.

A request can take 2 seconds wall-clock while using only 100 ms of CPU. The remainder may be waiting on network, disk, locks, queues, or the scheduler.

### On-CPU sampling

On-CPU sampling captures samples when a thread runs on the CPU. It answers well:

- What code is the CPU executing?
- Where are the hot functions?
- Is substantial time spent in runtime, kernel, or libraries?

It does not directly explain all the time a thread spends waiting.

### Off-CPU profiling

Off-CPU profiling observes time when a thread is not running on the CPU and attempts to classify wait states:

- I/O wait.
- Lock contention.
- Sleep/timer.
- Scheduler delay.
- Page faults or memory waits.
- Condition/event waits.

Off-CPU data can be collected from scheduler events or state transition points. Distinguish blocked threads from runnable threads waiting to be scheduled.

### Wall-clock sampling

Wall-clock sampling can sample threads in both running and waiting states, depending on the tool. It helps reveal where a request or thread spends time, though you must understand that a stack captured while waiting could be holding an operation or sitting at a blocking site.

## 13. Event profiling for latency and lifecycle

Event data fits well when you need to understand how an operation moves through stages:

~~~text
Request received
  -> Queue wait
  -> Worker start
  -> Database query
  -> Remote API call
  -> Serialize response
  -> Response sent
~~~

With timestamps and request IDs, you can calculate:

- Queue wait duration.
- Worker processing duration.
- Database duration.
- Remote API duration.
- Serialization duration.
- End-to-end latency.

This separates CPU-bound from I/O-bound behavior and identifies which dependency contributes to tail latency.

### Inclusive and exclusive duration

- **Inclusive duration:** duration of an operation including its child operations.
- **Exclusive duration:** portion of time outside measured child operations.

For example, a request takes 500 ms, within which a database call takes 300 ms. With no overlap and properly matched nesting, the request's exclusive duration is around 200 ms.

With parallel operations, you cannot simply subtract the sum of child durations from parent duration because child operations can overlap. Use timelines and proper semantics.

## 14. Sampling call stacks and stack unwinding

Sampling profilers often capture call stacks to attribute samples to caller/callee chains.

Stack capture techniques include:

- Walking frame pointers.
- Using unwind metadata.
- Using the runtime's stack-walking mechanism.
- Using platform-specific stack-capture mechanisms.

Capture quality depends on:

- Whether the binary includes debug/unwind metadata.
- Whether the compiler preserves frame pointers.
- Whether code has been inlined or tail-call optimized.
- Whether the stack crosses native/JIT/managed boundaries.
- Whether the thread is in a state safe to unwind.

If stacks are incomplete, samples can still identify instruction pointers, but caller attribution may be missing or inaccurate.

### Symbolization

Machine addresses must map back to modules, symbols, and source locations. Matching binaries/debug symbols, load addresses, and module identities are required. Using symbols from a different build can display wrong function names.

Quality sampling profiles preserve module info and artifact identity so symbolization can be performed reliably later.

## 15. Flame graphs and reading profiles

A flame graph is a visualization of stack samples or aggregated stack data.

Typically:

- The horizontal axis represents accumulated sample count or weight, not necessarily timeline time.
- Each box represents a frame/function.
- Wider boxes represent more samples or greater weight depending on profile type.
- The vertical axis represents call stack depth.
- A frame above another is usually a callee in the aggregated stack.

Do not read a flame graph as a time-ordered chart running left to right. Horizontal position usually does not reflect chronological event order.

### Self time and total time

- **Self time:** samples or time attributed directly to the frame.
- **Total/inclusive time:** includes the frame and its child frames in the stack.

If function A calls B, samples in B count toward A's total time. Do not add A's and B's total times as independent parts, as that double counts.

### Flame graphs from event data

Some tools generate flame graphs from event durations or call traces. In such cases, horizontal width/weight semantics may differ from a sampling flame graph. Read the tool's legend and verify whether it shows sample count, event count, duration, or allocation bytes.

## 16. Event timelines and critical paths

Timelines display events over time and can be split by process, thread, CPU, request, or resource.

They are useful for seeing:

- Which threads are running or waiting.
- Which operations overlap.
- Whether queue wait occurs before or after dependency calls.
- How long locks are held.
- When garbage collection or pauses occur.
- Which requests lie on the critical path.

**Critical path** is the chain of dependencies that dictates when a unit of work completes. An operation with a long duration that executes in parallel off the critical path may not increase end-to-end latency.

When analyzing a timeline, trace dependencies and wait relationships rather than merely picking the event with the longest duration.

## 17. Clocks and timestamp semantics

Event profiling relies on timestamps to order events and compute durations. Know which clock is used:

- Wall clock with calendar date/time and timezone.
- Monotonic clock suited for measuring intervals.
- CPU cycle counter or hardware clock.
- Kernel/runtime clock.
- Device- or process-specific clock.

Two event sources may use different clock domains. Do not compare timestamps directly without knowing how they are synchronized or converted.

### Clock drift and clock adjustment

Wall clocks can be adjusted. If used to calculate duration, a clock jump can produce negative or inflated durations. For durations within a single process, monotonic clocks are usually more suitable.

In distributed traces, clocks across hosts can skew. Use correlation IDs, clock synchronization metadata, or causal analysis that does not rely solely on absolute timestamps.

## 18. Event instrumentation across layers

Events can be emitted from many layers:

| Layer | Example events |
| --- | --- |
| Application | Request start/end, business operation, queue enqueue |
| Runtime/VM | GC pause, JIT compile, task scheduling, allocation |
| Library | Connection acquire/release, cache hit/miss |
| OS/kernel | System call, context switch, page fault, I/O |
| Hardware | Cache miss, branch miss, CPU counter overflow |
| Distributed system | Span start/end, message publish/consume |

When combining data across layers, align process/thread identity, timestamps, and correlation context.

An application event can show when a request began; a kernel event can show the thread blocked; a runtime event can reveal a GC pause. Combining them explains root causes deeper than any single layer alone.

## 19. Hardware performance counters and sampling

CPUs or hardware can provide performance monitoring counters for specific event types:

- CPU cycles.
- Instructions retired.
- Cache references/misses.
- Branch instructions/mispredictions.
- TLB events.
- Memory stalls or architecture-specific events.

Profilers can sample when a counter reaches a threshold, associating the sample with an instruction pointer or stack.

### Understand counter semantics

Counter events are not always identical across CPUs. Similarly named events can have different definitions per microarchitecture. Some events are approximate or valid only under specific conditions.

Be sure to:

- Record CPU model and architecture.
- Use hardware-documented events.
- Check multiplexing when requested counters exceed physical counters.
- Inspect scaled counts and the fraction of time the counter was active.
- Avoid comparing counters directly across architectures without normalization.

Hardware counter sampling is a form of sampling, not exhaustive tracing of every program operation.

## 20. Allocation profiling and garbage collection events

Both sampling and event-based profiling apply to memory:

- Allocation sampling captures a sample of allocations.
- Allocation events record every allocate/free if supported by the tool.
- Heap snapshots capture live objects at a point in time.
- GC events record collection start/end, pauses, and causes.

Each answers a different question:

| Method | Question |
| --- | --- |
| Allocation sampling | Which code regions tend to generate heavy allocations? |
| Allocation events | How many allocations occur and what are their sizes? |
| Heap snapshot | Which objects remain live and what references retain them? |
| GC timeline | When did collections run and how long were the pauses? |

Allocation sampling may miss small objects. Full event recording can be expensive. Heap snapshots may increase pauses or memory usage depending on the runtime.

Do not equate allocation rate with retained memory: heavily allocated objects may be freed quickly, whereas infrequently allocated objects may live long and retain substantial memory.

## 21. Lock contention and thread profiling

CPU sampling can show which code running threads execute, but it does not necessarily explain why other threads wait.

Event data can record:

- Lock requests.
- Lock acquisitions.
- Wait duration.
- Owner thread if supported by the tool.
- Unlocks.
- Contention counts.

From there, you can determine:

- Which locks experience contention.
- Which threads hold locks for long durations.
- Which critical sections have long durations.
- Whether lock ordering or convoy behavior occurs.

Off-CPU profiling adds visibility into threads blocking or waiting for the scheduler. When investigating contention, examine both lock hold time and lock wait time.

## 22. Asynchronous execution and distributed work

In asynchronous systems, a unit of work can span multiple threads or processes. A single call stack at a point in time does not always capture the full causal chain.

Events/tracing typically use:

- Request ID or trace ID.
- Span ID and parent span.
- Task/coroutine identity.
- Queue message ID.
- Operation start/end.
- Context propagation.

~~~text
Request received (trace=T1)
  -> enqueue job (trace=T1, span=S1)
  -> worker consumes (trace=T1, span=S2)
  -> database call (trace=T1, span=S3)
  -> response completed (trace=T1, span=S4)
~~~

Sampling stack profiles can show where workers spend CPU. Event traces show how long requests waited in queues and which dependency calls stretched out.

### Context propagation

If trace context is not propagated across queues, callbacks, or task boundaries, events can become disconnected from the originating request. Verify context propagation before concluding two events are unrelated.

## 23. Choosing the method by question

| Question | Suitable starting method | Supplement when needed |
| --- | --- | --- |
| Which function consumes CPU? | CPU sampling | Hardware counters, call stacks |
| Where is the request waiting? | Event timing or wall-clock/off-CPU profile | Distributed trace |
| Why is the thread blocked? | Off-CPU/scheduler events | Lock/I/O event tracing |
| How many times was a function called? | Entry/exit events or counter instrumentation | Sampling to understand cost |
| Where is the allocation hotspot? | Allocation sampling | Allocation events/heap snapshots |
| Which requests did a GC pause affect? | Runtime GC events combined with traces | Thread/CPU profiles |
| How do two operations overlap? | Event timeline | Distributed trace |
| Where do CPU cache misses come from? | Hardware-counter sampling | Disassembly and workload analysis |
| Rare latency spikes? | Filtered/triggered event tracing | Continuous sampling and targeted capture |

A practical choice is starting with a low-impact method that answers the broad question. Once you identify the suspect area, apply narrower, detailed event instrumentation there.

## 24. Combining sampling and event profiling

A combined workflow:

1. Use sampling on a representative workload to locate hotspots or resource-heavy threads.
2. Identify suspect modules/functions or phases.
3. Add targeted event instrumentation around that operation.
4. Record start/end, request ID, and relevant dependencies.
5. Use timelines to understand waits, overlaps, and ordering.
6. Return to sampling to verify whether overall cost changed.

~~~mermaid
flowchart TD
    A["Representative workload"] --> B["Sampling profile"]
    B --> C["Identify hotspot / thread / module"]
    C --> D["Targeted event instrumentation"]
    D --> E["Timeline / duration / dependency"]
    E --> F["Hypothesis and change"]
    F --> G["Re-sample to verify overall impact"]
    G --> H["Compare before and after"]
~~~

Avoid instrumenting every function entry/exit in a large application unnecessarily. Restrict scope, filter by request, or enable only for a measurement window.

## 25. Designing a comparable profiling run

Before measuring, define:

- Specific question.
- Workload and inputs.
- Artifact/build identity.
- Environment, runtime, and configuration.
- Warm-up duration.
- Measurement duration.
- Sampling rate or event filters.
- Primary and secondary metrics.
- Acceptable overhead.
- Stop condition and data storage format.

### Keep conditions stable

- Use the same artifact or explicitly note differences.
- Use the same inputs and dataset.
- Keep concurrency/load equivalent.
- Fix runtime configuration.
- Record CPU model and resource limits.
- Control background load if possible.
- Separate warm-up from steady-state measurement.
- Repeat multiple times.

If the workload involves cache warm-up, JIT compilation, or lazy initialization, do not mix startup time with steady state if the question only targets steady processing. If startup performance is the goal, measure startup separately.

## 26. Reading and comparing results

When analyzing a profile, inspect:

- Sample count or event count.
- Total/inclusive vs. self/exclusive time.
- CPU time vs. wall-clock duration.
- Latency distribution, not just averages.
- Thread/process/module attribution.
- Event loss and profiler overhead.
- Duration and workload of each run.

### Do not look only at percentages

A function taking 40% of CPU before optimization and 60% afterward has not necessarily spent more absolute CPU. Total workload cost may have dropped in other parts.

Check:

- Absolute CPU time or cycles.
- Throughput.
- Wall-clock latency.
- CPU utilization.
- Total workload duration.
- Distribution and variance.

### Amdahl and room for improvement

If a part accounts for only a small fraction of total time, optimizing it alone has limited impact on overall improvement. Profiles reveal actual shares, but end-to-end measurement after the change is needed to confirm.

## 27. Common profiling mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Treating sample count as function call count | Samples reflect state at sample instants | Use events/counters for call counts |
| Using CPU profiles to explain all latency | CPU profiles miss waiting time | Use wall-clock/off-CPU/event tracing |
| Treating flame graphs as timelines | Horizontal axis is weight, not time | Use event timelines for ordering |
| Enabling all events for long periods | Overhead and data volume can explode | Filter events and bound windows |
| Ignoring lost events | Durations and order may be wrong | Check dropped-event counters |
| Comparing profiles from different workloads | Differences may come from inputs/load | Fix workload and environment |
| Looking only at percentages | Total time may have shifted | Inspect absolute values too |
| Using symbols from a different build | Attribution can be wrong | Verify artifact identity |
| Ignoring profiler overhead | Instrumentation can alter behavior | Measure baseline and overhead |
| Concluding from a single run | May be noise | Repeat and inspect variance |
| Assuming all adjacent events are causal | Close timestamps do not prove causation | Use IDs, parent-child links, and dependencies |

## 28. Practical examples

### Example A — Finding a CPU hotspot in a data processor

A sampling profile reveals many CPU samples inside `parse` and a transformation loop. The team optimizes the loop, then re-profiles with sampling on the same dataset to verify CPU cycles and throughput.

Event tracing does not need to be enabled for every tiny arithmetic step if the question is purely a CPU hotspot.

### Example B — Slow request with low CPU

A request takes 1.2 seconds wall-clock while CPU time is only 70 ms. CPU sampling shows no large hotspot. An event trace reveals 500 ms of queue wait and 600 ms in a database call.

Investigation shifts to queue capacity, connection pools, and database latency rather than optimizing CPU loops.

### Example C — Lock contention

An on-CPU profile shows request-handling threads consume little CPU. An off-CPU profile shows heavy waiting. Lock events reveal a mutex held for a long time by a cache-updating thread.

A timeline identifies the critical section and how many requests are affected.

### Example D — Allocation hotspot

Allocation sampling shows a function creating many small objects. A heap snapshot shows those objects are mostly freed quickly, while a separate cache retains memory long-term.

The two profiles answer different questions: allocation rate vs. retained memory.

### Example E — Lost events

A profiler records function starts, but some function ends never appear. Collector buffers report dropped events as load rises. Aggregated durations from incomplete pairs are unreliable.

The team reduces event volume, enlarges buffers, or restricts instrumentation per request to capture a complete trace.

### Example F — Sampling missing short operations

A very brief callback is called frequently. Sparse sampling rarely catches the callback, making it appear negligible. An event counter at the callback reveals a very high call count; targeted sampling or event durations help evaluate total cost.

## 29. Practical guidelines

1. **Start with a question:** collect only the data needed to answer it, not everything.
2. **Use sampling to locate hotspots:** especially for CPU and broad workloads.
3. **Use event data to understand operations:** counts, durations, lifecycles, waits, and ordering.
4. **Distinguish profiles from traces:** know whether data is aggregated or timeline-preserved.
5. **Separate CPU time and wall-clock time:** pick on-CPU, off-CPU, or wall-clock based on the symptom.
6. **Remember sampling is statistical:** record sample counts, duration, and representativeness.
7. **Check for event loss:** full buffers or dropped events invalidate results.
8. **Measure overhead:** profilers can alter timing and contention.
9. **Use IDs to pair events:** never pair start/end solely by name or global order.
10. **Use the right clock:** prefer monotonic clocks for durations in the same time domain.
11. **Match symbols to the exact binary:** avoid misattribution from artifact mismatches.
12. **Read visualizations properly:** flame graphs are not timelines.
13. **Combine methods:** sampling to narrow down, event tracing to explain.
14. **Keep workloads stable:** same artifact, input, config, and load when comparing.
15. **Re-measure end-to-end:** verify throughput, latency, and resource usage after optimization.

## 30. Self-check exercises

**Question 1.** What does a sampling profiler record?

**Suggested answer:** Program state at sampling points, typically including instruction pointer, thread, and call stack; the sample set estimates resource usage.

**Question 2.** Why is sample count not function call count?

**Suggested answer:** One long call can receive many samples, while many very short calls may never be sampled once.

**Question 3.** What does an event-based profiler need to compute an operation's duration?

**Suggested answer:** Start/end events accurately paired by operation ID and timestamps from an appropriate clock; missing or duplicate events must be handled.

**Question 4.** Can a CPU profile explain requests waiting on the network?

**Suggested answer:** Not completely. Wall-clock, off-CPU, or event tracing is needed to observe waiting time and dependencies.

**Question 5.** Why can event-based collection slow down a program?

**Suggested answer:** Each event must construct a record, read a timestamp, write to a buffer, and potentially synchronize or unwind stacks; dense events drive up overhead.

**Question 6.** Does a flame graph represent chronological ordering?

**Suggested answer:** Usually not. The horizontal axis represents sample count or weight; timelines represent chronological event order.

**Question 7.** Why check for dropped events?

**Suggested answer:** Lost events can distort counts, durations, and start/end relationships.

**Question 8.** When should sampling be combined with event tracing?

**Suggested answer:** When sampling has narrowed down a hotspot, but you need to know the exact operation, dependency, wait, or sequence driving the cost.

**Question 9.** Which conditions must remain consistent to compare two profiles?

**Suggested answer:** Artifact, workload/input, config, environment, concurrency, warm-up, and measurement window must match, or differences must be explicitly documented.

## 31. Takeaways

**Sampling profiling** observes program state at selected points in time and uses sample sets to estimate where time or resources are spent. It works well for finding hotspots across broad workloads but can miss brief events, depends on stack quality, and is subject to sampling bias.

**Event-based profiling** records specific events to count, measure durations, and understand operation lifecycles or ordering. It offers finer detail for instrumented operations but can introduce overhead, large data volumes, and event loss. Distinguish event profiles from traces, CPU time from wall-clock time, and flame graphs from timelines. Start with sampling to narrow the scope when appropriate, add targeted event data to explain root causes, then re-measure on the same workload to confirm improvements.
