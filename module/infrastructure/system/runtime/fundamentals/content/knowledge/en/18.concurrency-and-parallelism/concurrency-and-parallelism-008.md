# Nondeterminism and Why Concurrency Bugs Are Hard to Reproduce

## 1. Why are concurrency bugs often hard to reproduce?

A sequential program typically executes operations in an easily observable order: the next step starts after the previous step finishes. In a concurrent program, multiple threads or tasks can progress with overlapping timelines. Their interleaving order depends on the scheduler, I/O completion timing, lock contention, caches, system load, and many other factors.

A bug may appear only when two operations hit an exact timing window, when a thread is paused between two steps, or when one event arrives before another. Re-running with the same input does not necessarily recreate the same interleaving order. Consequently, a bug may appear once and disappear on subsequent attempts.

**Nondeterminism** in this context means the same input and initial state can lead to different execution orders or observable outcomes because multiple valid progressions can occur. That does not mean a program is always buggy: if operations are independent or properly synchronized, multiple execution orders can still yield the same valid outcome.

In the **RUNTIME_FUNDAMENTALS** module, runtime refers to the mechanisms and services supporting execution of **programs and software in general**, not belonging to a single programming language. This lesson focuses on sources of nondeterminism, why concurrency incidents are hard to reproduce, and how to design, observe, and test to locate root causes.

### Learning objectives

After this lesson, learners can:

1. Distinguish nondeterminism, race conditions, data races, and unguaranteed behavior.
2. Explain how schedulers and interleaving orders produce different outcomes.
3. Identify bugs driven by timing, memory visibility, I/O, and distributed events.
4. Explain why logging or debugging actions can make a bug vanish.
5. Design reproduction approaches and collect evidence for concurrency incidents.
6. Select testing techniques such as stress tests, race detectors, deterministic schedulers, record/replay, and model checking.

## 2. Nondeterminism does not automatically mean a bug

A concurrent program can have many valid execution schedules. If those schedules all preserve invariants and produce equivalent results per contract, differences in ordering are not bugs.

For example, two tasks writing to two independent files:

~~~text
Task A: write(fileA)
Task B: write(fileB)
~~~

Whether Task A runs before B or B runs before A can both be valid because they do not depend on each other.

Conversely, if two tasks increment a shared counter via an unsynchronized read-compute-write sequence, some interleaved schedules can lose updates. In that case, the outcome depends on the schedule and can violate business requirements.

### 2.1. Different outcomes can still be valid

A system handling multiple independent requests can complete them in different orders across runs. If the contract only requires each request to be processed once and return the right response, varying completion order is acceptable.

If the contract requires preserving input order, the runtime or application must provide sorting, numbering, or output serialization. Never assume completion order always matches arrival order.

### 2.2. When does variation become a bug?

Variation becomes a bug when a valid execution schedule violates a commitment the program makes, such as:

- A counter losing updates.
- A request being processed twice.
- Data being read before initialization completes.
- A resource being freed while another thread still uses it.
- A task waiting forever because a wake-up signal was missed.
- Results being published before all required steps finish.

What must be verified is **the program's invariants and contract**, not merely whether execution order matches the previous run.

## 3. Easily confused concepts

| Concept | General Meaning | Example |
| --- | --- | --- |
| **Nondeterminism** | Multiple valid progressions or outcomes possible from the same initial state | Two workers complete in varying order |
| **Race condition** | Outcome depends on the order or timing of competing events | Checking state then updating in two unprotected steps |
| **Data race** | Threads access the same data location, with at least one write, lacking synchronization per memory model | One thread writes an ordinary variable while another reads concurrently |
| **Lost update** | An update is overwritten because multiple threads relied on a stale value | Two increments both read 10 and both write 11 |
| **Deadlock** | Threads wait on each other in a dependency cycle and cannot progress | A holds lock 1 waiting for lock 2; B holds lock 2 waiting for lock 1 |
| **Starvation** | A thread or group of tasks is continually denied needed resources | A low-priority worker never receives CPU |
| **Heisenbug** | A bug that changes or disappears when observed, debugged, or logged | Adding logs shifts timing and the bug stops appearing |
| **Flaky test** | A test that sometimes passes and sometimes fails despite seemingly identical inputs | A concurrency test fails randomly in CI |

These concepts are related yet distinct. A race condition can occur without a memory-model data race—for example, two valid I/O operations whose completion order breaks business logic. A data race can lead to unguaranteed behavior, yet not all nondeterminism is a data race.

## 4. Schedulers produce different interleavings

The scheduler decides which thread runs, when it is paused, and when it resumes. These decisions can depend on:

- Whether a thread is runnable or blocked.
- Priorities and scheduling policies.
- Whether CPUs are idle or busy.
- Whether a thread just waited for I/O or was awakened.
- Context switches, timer interrupts, and system load.
- Core count, affinity, and other threads competing for resources.

Because these factors vary from run to run, the same program can produce different interleavings.

### 4.1. Lost update example

Suppose `count` starts at 0 and two threads execute `count = count + 1` with ordinary operations:

~~~text
Schedule 1:
Thread A: read count -> 0
Thread A: write count = 1
Thread B: read count -> 1
Thread B: write count = 2
Result: 2

Schedule 2:
Thread A: read count -> 0
Thread B: read count -> 0
Thread A: write count = 1
Thread B: write count = 1
Result: 1
~~~

Same inputs, yet different interleavings yield different results. If both increments must be counted, atomic read-modify-write or a suitable lock is needed.

### 4.2. Context switches can happen anywhere

A thread can be paused after reading a variable and before writing the result, after checking a condition and before acting, or between two steps updating a data structure. If correctness reasoning rests on assuming "the other thread surely hasn't reached here yet," the design can fail when the scheduler picks a different schedule.

### 4.3. More cores do not only make programs faster

On one core, threads still interleave via the scheduler. On multiple cores, they can also truly run simultaneously. A bug that only occurs when two operations execute simultaneously on two cores may fail to reproduce on a single-core machine or a lightly loaded dev environment.

## 5. Timing and race windows

Many bugs arise inside a tiny time interval between two operations. That interval is commonly called a **race window**.

For example, a program checks that an object has not been destroyed before using it:

~~~text
if objectIsAlive(object):
    use(object)
~~~

If another thread can destroy the object between the check and the use, the initial condition is no longer safe. This is a **check-then-act** or TOCTOU (time-of-check to time-of-use) bug.

### 5.1. Why do bugs only appear under load?

High load can:

- Lengthen how long a thread takes to process.
- Increase the number of context switches.
- Cause two threads to touch the same data closer together in time.
- Cause queues and locks to contend.
- Alter I/O completion ordering.
- Extend how long a resource stays in an intermediate state.

A rare race window can trigger far more often as operation counts and thread counts grow.

### 5.2. Why is adding sleep not a fix?

Adding a delay changes error probabilities without creating synchronization guarantees. On another machine or under different load, execution schedules can still shift. If a program needs an event to finish, wait on the event or condition using an appropriate synchronization primitive instead of guessing durations with sleep.

## 6. Memory visibility and memory ordering

Even when two threads do not write to the same variable simultaneously, they still need a protocol so data written by one thread becomes visible to the other at the right time.

Example:

~~~text
Thread A:
    payload = prepareData()
    ready = true

Thread B:
    if ready:
        consume(payload)
~~~

If `ready` and `payload` are not synchronized per the platform's memory model, Thread B may have no guarantee of seeing the prepared data as expected. That one thread "ran the write line earlier" in source code does not prove another thread observes the same order.

### 6.1. Happens-before

**Happens-before** is a logical ordering relationship defined by a memory model. If operation A happens-before operation B, corresponding synchronization guarantees let you reason that A's effects are established before B under the model.

This relationship can be established by:

- Release/acquire on the same atomic state when a read observes the published value.
- Matching unlock and lock on the same locking mechanism.
- Sending and receiving signals per synchronization contracts.
- Primitives such as barriers, latches, semaphores, or condition variables when used properly.

### 6.2. Atomicity is not automatically visibility

An atomic load can read an intact value, yet if an ordering is chosen that does not establish a synchronization edge, other data is not automatically published alongside that value. Atomicity and data visibility are distinct requirements.

### 6.3. Do not infer cross-thread ordering from source line order

Compilers and CPUs can reorder certain operations while preserving single-threaded semantics permitted by the memory model. To synchronize, use primitives with explicit contracts rather than assuming every read/write is observed in exact textual order.

## 7. I/O and external events alter progression

Not every source of nondeterminism comes from the CPU scheduler. I/O completion timing often depends on external resources:

- When network packets arrive.
- How quickly or slowly a downstream server responds.
- When storage completes a write.
- When a device raises an interrupt or event.
- When a user interacts with or cancels a request.
- How a timeout races against a successful response.

For example, a request sent to an external service may receive a reply before the deadline on one run, while the timeout fires first on another run. If both events can update state, the application must define clearly which event wins and how late-arriving events are handled.

### 7.1. Timeout does not prove an external operation never happened

If a client times out waiting for a reply, the server may have already completed the operation while the reply was delayed or lost. Blind retries can execute the action twice. Request identifiers, idempotency keys, or proper confirmation protocols are needed to handle ambiguous outcomes.

### 7.2. Callbacks and completions can arrive out of expected order

When multiple I/O or background tasks are active, callback order can differ from launch order. If results must keep order, the application must attach sequence numbers or reorder per contract.

## 8. Nondeterminism in distributed systems

In systems spanning multiple machines, processes, or services, reproducing incidents is even harder because there is no single perfect global clock and messages can be delayed, duplicated, lost, or reordered.

Common factors:

- Variable network latency.
- Retries and timeouts.
- Duplicate or late-arriving messages.
- Machine restarts mid-transaction.
- Clock skew across machines.
- A service completing work while the client never receives the response.
- Network partitions giving components different observations.

### 8.1. Wall-clock order and causal order

Timestamps on two machines are insufficient to prove which event caused which because clocks can skew. Often, you must track **causality**: whether event B occurred after receiving a message from A.

Sequence numbers, request IDs, trace IDs, parent-child spans, and logical clocks help reconstruct causal relationships. They supplement timestamps rather than relying solely on wall-clock time.

### 8.2. Retries and duplicate processing

A message can be re-sent when the sender receives no acknowledgment. The receiver may have already processed the first message. If the operation is not idempotent, the redelivery can create duplicate side effects.

To reproduce and handle this:

- Record message IDs and attempt numbers.
- Identify when acknowledgments are sent and received.
- Use deduplication or idempotency where appropriate.
- Persist processing state durably before acknowledging if required by contract.
- Test crashing the process between processing and sending ACK.

### 8.3. Monotonic clocks and wall clocks

Wall clocks represent calendar time and can jump due to time synchronization or system adjustments. Monotonic clocks are better suited for measuring elapsed intervals because they do not step backward under normal operation.

When analyzing timeouts and latencies, use monotonic clocks for durations within a single process. When correlating events across machines, combine timestamps with IDs and causal links while accounting for clock skew.

## 9. Floating-point and parallel results

Even without data races, splitting a calculation into parallel parts can alter operation order. For floating-point numbers, addition is not strictly associative due to rounding.

Example:

~~~text
(a + b) + c
does not necessarily equal
a + (b + c)
~~~

If the runtime partitions data into different groups or workers finish in varying orders, reduction order can change and final results can differ by a few bits.

### 9.1. Differences may fall within acceptable tolerance

For scientific, graphics, or statistical problems, small discrepancies can be acceptable if within defined tolerance. Check absolute error, relative error, or domain criteria rather than mechanically comparing bit-for-bit.

### 9.2. When exact reproducibility is required

You may need to:

- Fix reduction order.
- Use compensated summation algorithms or higher-precision accumulators.
- Partition and combine results in a fixed tree structure.
- Fix worker count and data partitioning.
- Record math library versions and hardware configurations.

These choices can reduce scalability or raise compute cost. Clarify whether the requirement is bit-exact output, stability within tolerance, or statistical validity.

## 10. Heisenbugs and observer effects

A **Heisenbug** is a bug whose behavior changes when you try to observe or debug it. In concurrent systems, adding logs, breakpoints, or print statements can alter:

- Execution time of individual threads.
- Frequency of context switches.
- Lock acquisition and release ordering.
- When I/O finishes relative to timeouts.
- How often a race window opens.

A timing bug can disappear during debugging because instrumentation slows down the faster thread. Conversely, instrumentation can also create a new schedule where the bug triggers more frequently.

### 10.1. Why can breakpoints mask bugs?

When a debugger pauses one thread, other threads may keep running or also pause depending on the mode. That changes the interleaving. A bug requiring two threads to run nearly concurrently may vanish when one thread is held at a breakpoint.

### 10.2. Logging is itself a concurrent activity

Loggers may use locks, queues, or I/O. If multiple threads log, the logger itself alters contention and timing. Synchronous logging on hot paths sometimes hides bugs; asynchronous logging can reorder log lines relative to actual event order.

Never treat log line ordering as sole proof of causal ordering if the logger buffers or uses multiple writer workers.

### 10.3. Instrumentation has overhead

Race detectors, profilers, and tracing can slow down the program or change memory layout. They are vital tools, yet understand their limits: a bug vanishing under a tool does not prove the program is correct.

## 11. Why can re-running the same input still fail differently?

Input is only one part of initial state. A run also depends on:

- Scheduler decisions and thread wake-up order.
- Available core counts, affinity, and machine load.
- I/O timing, timeouts, and external service responses.
- Cache, pool, allocator, and memory states.
- Persistent data left over from prior runs.
- Random seeds and entropy sources.
- Runtime, compiler, library versions, and configurations.
- Network, database, file, and device states.
- Cancellation signals, shutdowns, or background tasks.

Saving only the input payload without capturing these other critical conditions may leave insufficient information to reproduce.

### 11.1. Environment differences

A bug occurring only on CI machines may relate to core counts, test execution order, background load, CPU limits, or runtime versions. Faster developer machines can shrink a race window; slower machines can hold a thread blocked longer.

### 11.2. Cross-test interference

One test may leave behind background threads, shared data, or global state affecting subsequent tests. Running the test in isolation passes, while running the full suite fails. Check cleanup, isolation, and ordering dependencies across tests.

## 12. Designing to reduce unnecessary nondeterminism

You do not always need to make an entire program deterministic. The practical goal is **eliminating unnecessary variance and making allowed variance explicit**.

### 12.1. Define invariants and contracts

First, specify:

- Which data is shared?
- Who owns it and who may modify it?
- Which orderings are mandatory vs. immaterial?
- Should a task execute once or can it retry?
- When timeout and completion race, which state wins?
- On cancellation, are partial results kept or discarded?
- What condition defines task completion?

A clear contract distinguishes allowed nondeterminism from bugs.

### 12.2. Reduce shared regions

Common techniques:

- Data immutable after publication.
- Partitioning data by worker or shard.
- Explicit ownership and ownership transfer rather than ad-hoc sharing.
- Message passing or queues instead of multiple threads mutating one structure.
- Atomic updates or locks for shared state.
- Grouping related changes into short critical sections.

Reducing sharing generally reduces the number of interleavings to reason about.

### 12.3. Synchronize via events, not time guesses

If Thread B must wait for Thread A to finish, use joins, futures, latches, barriers, condition variables, or equivalent event mechanisms. Do not use `sleep` with a guessed duration hoping A has finished.

### 12.4. Make operations safe to retry

If the system involves timeouts, cancellation, or retries, determine whether tasks are idempotent. For operations with side effects, use stable request IDs, deduplication, transactions, or durable progress state.

## 13. Collecting evidence when an incident happens

Investigating concurrency bugs requires capturing enough context to reconstruct what happened without overly distorting timing.

Useful information:

| Category | Data to Record |
| --- | --- |
| **Identity** | Process ID, thread/worker ID, task ID, request ID, trace ID |
| **Events** | Event name, state before/after, involved object or resource |
| **Timing** | Timestamps, monotonic durations, deadlines, and timeouts |
| **Relationships** | Parent task, message ID, sequence number, correlation ID |
| **Synchronization** | Locks waited on/held, CAS outcomes, atomic state, barriers, or events |
| **Resources** | Queue depth, worker count, CPU, memory, connection count, and I/O state |
| **Environment** | Runtime version, build, config, core count, and resource limits |
| **Outcome** | Error code, exception, cancellation reason, retry count, and final state |

### 13.1. Structured logging

Instead of free-form prose alone, use queryable fields:

~~~text
event=task_claimed
request_id=req-42
task_id=task-7
worker_id=worker-2
sequence=18
timestamp=...
~~~

Sequence numbers and IDs link events belonging to the same task. Timestamps assist timing analysis without proving causality alone.

### 13.2. Distributed tracing

For requests crossing multiple services, trace IDs and span IDs connect stages. Parent-child spans represent call or task-spawning relationships. Capture retries, timeouts, and parallel branches; a trace with only timestamps and missing relationships struggles to explain why events occurred.

### 13.3. State snapshots

When possible, capture:

- Thread dumps or stack traces of threads.
- Task and queue states.
- Locks waited on or lock owners if tools support it.
- Heap snapshots or resource info for memory-related incidents.
- Scheduler, context switch, and CPU statistics.

A snapshot only shows one instant, so multiple samples over time may be needed to spot deadlocks, starvation, or queue growth.

## 14. Techniques to reproduce and narrow down bugs

No single technique solves every bug. Combine approaches depending on incident type.

### 14.1. Stress testing

Run repeatedly with varying worker counts, core counts, and load to increase the chance of hitting rare schedules.

Vary systematically:

- Thread counts and concurrent task counts.
- Input sizes.
- Work creation and completion rates.
- Simulated I/O latencies.
- Timeout durations.
- Cancellation and retry frequencies.
- Background CPU and memory load.

Stress testing increases bug-discovery probability without proving all schedules are safe.

### 14.2. Controlled yield points in test environments

Insert yields, barriers, or test hooks at critical locations to force threads through specific interleavings. For example, pause Thread A after reading state so Thread B updates before A resumes.

This technique tests specific race windows. Do not leave arbitrary pauses in release builds if they alter performance or behavior.

### 14.3. Minimal problem reduction

Shrink thread counts, object counts, and steps down to the smallest case that still reproduces the bug. A minimal example clarifies which invariant breaks and removes noise from unrelated components.

### 14.4. Fixing controllable factors

In tests, stabilize:

- Initial inputs and data.
- Random seeds.
- Runtime and library versions.
- Worker counts.
- Timeout configurations.
- Simulated I/O delays.
- Task schedules if the test scheduler supports it.

Fixing these narrows variance, though it does not mean the entire OS CPU schedule is fixed.

## 15. Deterministic schedulers and systematic concurrency testing

A **deterministic scheduler** in a test environment can control task switch points rather than leaving them wholly to the OS. As a result, the same orchestration scenario can replay with the same event sequence.

### 15.1. Exploring multiple interleavings

For small sets of tasks, test tools can enumerate or explore different interleavings:

~~~text
Thread A: A1 -> A2
Thread B: B1 -> B2

Some schedules:
A1, A2, B1, B2
A1, B1, A2, B2
B1, A1, B2, A2
B1, B2, A1, A2
~~~

Not all permutations are valid: each thread's internal order must still hold and synchronization edges impose constraints. Tools explore schedules consistent with those constraints.

### 15.2. Partial-order reduction

If two operations are independent and do not affect shared state, swapping their order may not produce new behavior worth testing. Some tools use **partial-order reduction** to avoid exploring equivalent schedules.

This shrinks the search space, though state explosion can still grow rapidly with more threads and events.

### 15.3. Model checking

Model checking inspects a model of states and transitions to see if any schedule violates specified properties, such as:

- No two workers claim the same job.
- Counters never exceed limits.
- Every request eventually completes or is rejected.
- No deadlock state exists within the model's scope.

Results apply only to the checked model, assumptions, and state bounds. If the model omits I/O, timeouts, or real-world states, bugs outside the model can still occur.

## 16. Record/replay and deterministic replay

**Record/replay** captures necessary events to re-run an execution trace. Depending on the tool, recorded data may include:

- Context switch order or synchronization events.
- I/O read results.
- Random values or seeds.
- Incoming external messages.
- Signals, timeouts, and timer events.
- Essential scheduling decisions.

During replay, the environment feeds back recorded events to reproduce the original progression closely or identically per the tool's guarantees.

### 16.1. Not all record/replay tools capture full state

Some tools only record application-level events; some record synchronization events; some require OS or hardware support to reproduce execution order. If an unrecorded external input occurs, replay can diverge onto another branch.

### 16.2. Costs and limits

- Recording events can inflate log volume and runtime cost.
- Instrumentation can alter timing.
- Replay may depend on exact binary, runtime, architecture, or environment versions.
- Interactions with external devices and services can be hard to replay.
- Some systems cannot deterministically replay every source of nondeterminism.

Record/replay is powerful when key sources of variance can be captured; it is not a guarantee that every incident is reproducible.

## 17. Concurrency bug detection tools

Different tools catch different classes of bugs:

| Tool / Technique | Can Help Detect | Limitations |
| --- | --- | --- |
| **Race detector** | Unsynchronized conflicting data accesses within monitored scope | Has overhead; does not prove all schedules correct |
| **Thread sanitizer** | Certain data races and synchronization bugs in supported programs | Depends on compiler/runtime and executed paths |
| **Lock-order checker** | Lock acquisition orders risking deadlock | May require annotations or full path coverage |
| **Stress/fuzz testing** | Rare schedules, unusual inputs, and timings | Does not cover all schedules |
| **Model checker** | Property violations within finite models | Results depend on model accuracy and scope |
| **Profiler/tracer** | Contention, wait times, queues, and latencies | Instrumentation can alter timing |
| **Thread dump** | Stack states, lock waits, and blocked threads at capture time | A snapshot does not show full history |

Never treat a clean run from one tool as absolute proof of zero bugs. Combine static analysis, deterministic testing, stress testing, production observability, and reasoning over invariants.

## 18. Systematic incident investigation workflow

When a concurrency bug appears, an investigation process can follow these steps:

1. **Describe symptoms:** wrong result, timeout, deadlock, crash, duplicate, or lost update.
2. **Identify scope:** processes, threads, workers, tasks, services, and resources involved.
3. **Collect evidence:** structured logs, traces, thread dumps, error codes, and environment configuration.
4. **Identify violated invariants:** e.g., a job must be claimed once, or data must initialize before reads.
5. **Reconstruct event order:** use sequence numbers, causal links, and synchronization events; do not rely solely on timestamps.
6. **Narrow the race window:** pinpoint which check, read, write, release, or timeout operations can interleave.
7. **Build a reproducer:** fix inputs, seeds, configs, and needed coordination points.
8. **Test related schedules:** stress testing, deterministic schedulers, or model checking if suitable.
9. **Fix the synchronization contract:** apply appropriate ownership, atomics, locks, message passing, or transactions.
10. **Add regression tests:** verify both outputs and invariants across multiple schedules.

### 18.1. Fix the root cause, not just bug visibility

Increasing sleeps, adding logs, lowering worker counts, or shifting startup order may make the bug rarer without fixing its root cause. Fix the data and synchronization protocol so every permitted schedule preserves invariants.

### 18.2. Test failure paths and shutdown

Many races only appear during cancellation, timeouts, or shutdown:

- A worker cancelled while holding resources.
- Callbacks arriving after the owning object finished.
- Closing a queue while workers are still writing.
- Retries starting before the prior attempt is confirmed ended.
- Cleanup running concurrently with tasks still using the data.

Test success, failure, timeout, retry, and shutdown paths alike.

## 19. Designing tests to avoid flakiness

A good concurrency test should not rely on arbitrary sleeps. Instead, drive test progression through observable events.

For example, instead of:

~~~text
startWorker()
sleep(100 milliseconds)
assert(resultIsReady())
~~~

use:

~~~text
startWorker()
waitUntil(completionSignal, deadline)
assert(resultIsReady())
~~~

### 19.1. Use barriers to set up contention reliably

To test two workers reaching a point together before proceeding, use a barrier or latch in tests:

~~~text
Worker A:
    prepareSharedInput()
    barrier.wait()
    performOperationA()

Worker B:
    prepareSharedInput()
    barrier.wait()
    performOperationB()
~~~

A barrier brings the two threads closer together at the start of the operation. It does not dictate internal ordering inside the operation and never replaces synchronization needed in production code.

### 19.2. Avoid test-order dependencies

Each test should create and clean up its own state, await worker completion, and close resources. Do not allow background threads or callbacks from an earlier test to affect later tests.

### 19.3. Test deadlines must be bounded

A test waiting on an event needs a deadline so failures report diagnostic info rather than hanging indefinitely. The deadline should accommodate CI variance while still catching stalled tasks.

## 20. Common misconceptions

**Misconception 1 — "Given the same input, a concurrent program must run in the same order."**  
Schedulers, I/O, load, and synchronization can produce different interleavings.

**Misconception 2 — "Nondeterminism is always a bug."**  
Many different completion orders are valid as long as invariants and contracts hold.

**Misconception 3 — "Every race condition is a data race."**  
Race conditions can involve event or I/O ordering without a data race at a memory location.

**Misconception 4 — "Passing a test many times means it is safe."**  
A rare schedule may simply not have occurred yet. Stress testing improves detection odds without proving all schedules correct.

**Misconception 5 — "Adding sleep fixes timing bugs."**  
Sleep only alters probability and timing; it creates no synchronization relationship.

**Misconception 6 — "Timestamps prove which event happened first across machines."**  
Clocks can skew. Request IDs, sequence numbers, traces, and causal relationships are required.

**Misconception 7 — "Atomics are enough to synchronize any data."**  
Atomicity and memory ordering are separate aspects; associated data must be published under the right protocol.

**Misconception 8 — "Logs always reflect real order."**  
Loggers can buffer or write via another worker; log line order can differ from actual event order.

**Misconception 9 — "If the bug disappears under a debugger, it's gone."**  
Breakpoints and instrumentation can shift execution schedules and mask bugs.

**Misconception 10 — "Record/replay reproduces everything."**  
Replay fidelity depends on which sources of nondeterminism are recorded and the tool's guarantees.

## 21. Knowledge self-check

### Scenario A: same input, different order

Two workers handle two independent requests and finish in different orders across runs. Is this necessarily a bug?

**Hint:** no. If the contract does not require completion order and each output is correct, order variation is permitted nondeterminism.

### Scenario B: counter loses updates

Two threads increment a variable using ordinary read, add, and write. Can the result be smaller than the number of increments?

**Hint:** yes. Both threads can read the stale value and overwrite each other. Use atomic RMW or a lock.

### Scenario C: bug vanishes when adding logs

A race appears only when running fast and disappears when logging is added. What explains this?

**Hint:** logging alters timing, contention, or interleaving. This may be a Heisenbug; find the missing synchronization protocol rather than leaving logs out.

### Scenario D: timeout and retry

A client times out, yet the server may have completed the operation. Why can retrying be dangerous?

**Hint:** the first attempt may already have produced side effects; retrying could execute them a second time. Use idempotency or deduplication.

### Scenario E: distributed timestamps

Machine A logs an event at 10:00:00.010, and Machine B logs an event at 10:00:00.005. Can we conclude B occurred before A?

**Hint:** not without knowing clock skew. Use message send/receive relationships, sequence numbers, or logical clocks to infer causality.

### Scenario F: flaky test

A test sleeps 50 ms and then checks a worker's result. Why can it pass sometimes and fail other times?

**Hint:** completion time depends on load and the scheduler. Wait on a completion signal or future with a bounded deadline.

### Scenario G: differing floating-point results

A parallel reduction yields results differing by a few bits across runs, within defined tolerance. Is this necessarily a data race?

**Hint:** no. Floating-point addition order can vary due to non-associativity; verify precision requirements and data protocols separately.

# 22. Core takeaways

**Concurrency incidents are hard to reproduce because identical inputs can follow many different execution schedules and event orders.** Design and testing must ensure every permitted progression preserves invariants.

- Schedulers, timing, I/O, memory ordering, and distributed events can all alter observed order.
- Nondeterminism is not automatically a bug; race conditions, data races, deadlocks, and starvation are distinct issues needing proper classification.
- Logs, breakpoints, and profilers can shift timing, making bugs vanish or appear differently.
- Reproduction needs more than payloads: consider seeds, environments, configs, synchronization events, timeouts, and external state.
- Stress tests, race detectors, deterministic schedulers, model checking, and record/replay complement each other, yet no single tool proves all schedules correct.
- Use synchronization events instead of sleep; record IDs, sequence numbers, and causal relationships rather than relying solely on timestamps.
- Fix invariants and synchronization protocols at the root cause; do not merely tune timing to make bugs rare.

Understanding sources of variation and gathering solid evidence of event ordering turns a "sometimes happens" bug into a scenario you can analyze, test, and prevent from recurring. This is foundational knowledge for the **runtime of programs and software in general**, independent of programming languages.
