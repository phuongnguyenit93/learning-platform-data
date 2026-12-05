# Measuring with Profiling

In **SPRING_MODULITH_APPLICATION_EVENTS**, publishers, the Event Publication Registry, listeners, and externalization adapters all participate in the application event path. When throughput drops or latency rises, looking solely at total request time or broker message counts is rarely enough to tell which component is burning CPU, allocating memory, waiting on locks, or blocking on I/O. **Profiling** lets you inspect activity inside the Java process to pinpoint where resources are actually being spent.

Profiling is most valuable when guided by a concrete hypothesis, run on a representative workload, and backed by before/after measurements for comparison. The goal is not to collect as much data as possible, but to determine which piece of work consumes time or resources, why it occurs, and which change improves performance while preserving event delivery semantics.

## 1. Distinguish Profiling from Metrics, Tracing, and Logging

These four observability techniques complement one another while answering different questions:

| Technique | Core Question | Example |
|---|---|---|
| Metrics | How is the system performing over time? | Events/s, listener latency p95, backlog, heap usage |
| Distributed tracing | Which stages does an event pass through and which stage is slow? | Publish → broker → consumer → projection |
| Logging | What happened at a specific moment? | Listener failed with event ID, exception, and correlation ID |
| Profiling | Where inside the JVM are CPU, memory, locks, and threads being spent? | Serialization burning CPU, allocations creating many objects, threads waiting on connections |

Metrics and tracing help isolate the problematic component. Profiling drills into stack traces, methods, threads, or allocation types inside that component.

For instance, metrics show `OrderConfirmed` handling rose from 15 ms to 120 ms. Traces show most of that time sits inside `InventoryListener`. A CPU profile may reveal JSON mapping dominating CPU; an allocation profile may spot excessive intermediate object creation; a lock profile may show multiple threads contending on one lock.

Do not use profiling in place of metrics or tracing. A short profile is a snapshot of process behavior over a narrow window; it does not tell you multi-hour backlog trends or per-consumer SLOs.

## 2. Start with a Question and a Hypothesis

Before running a profiler, state the symptom and the hypothesis you want to verify.

Examples:

- Listener throughput drops as event count grows: suspect CPU-bound work or contention.
- Heap grows rapidly as backlogs build: suspect large payloads, in-memory queues, or objects retained too long.
- Low CPU alongside high latency: suspect I/O waits, database locks, connection pools, or the broker.
- Only one event type is slow: suspect its payload, serializer, or a listener-specific branch.
- Latency rises after adding a listener: suspect fan-out, transaction work, or a shared executor.
- GC spikes during event bursts: suspect high allocation rate or long-lived objects due to backlogs.
- Many threads in `WAITING`/`BLOCKED` state: suspect locks, queues, or exhausted pools.

Each profiling pass should answer one primary question. If you change the serializer, raise concurrency, resize queues, and enable another listener all at once, it becomes hard to attribute the outcome to any single change.

A good hypothesis is falsifiable with data. For example: "JSON serialization accounts for over 30% of publisher CPU at 2,000 events/second." After profiling, you can confirm or refute that hypothesis.

## 3. Choose the Right Type of Profiling

### CPU Profiling

CPU profiles show which methods threads are actively executing during sampling intervals. Use them when CPU is high or throughput is compute-bound.

In an event flow, stacks may highlight:

- JSON serialization/deserialization.
- DTO mapping and validation.
- Collection or stream transformations.
- Business rules inside listeners.
- Payload hashing, compression, or encryption.
- Log formatting and stack trace generation.
- Framework dispatch or reflection if prominent.

CPU profiles do not directly measure time spent waiting on databases or networks. A method with long wall-clock duration may barely appear in a CPU flame graph if most of its time is spent waiting on I/O.

### Allocation Profiling

Allocation profiles show which object types are allocated frequently or consume the most bytes. Use them when heap grows, GC runs often, or event throughput creates memory pressure.

Common allocation sources:

- Large object graphs being serialized.
- Creating many `String`s or byte arrays per event.
- Copying payloads between adapters and converters.
- Temporary buffers during compression or encryption.
- Intermediate collections during mapping.
- Exceptions constructed in error/retry paths.
- Repeated message wrappers and metadata.

Distinguish allocation rate from retained heap. Frequently allocated short-lived objects increase GC activity; objects retained by queues or caches cause sustained heap growth. Use heap analysis when retained objects are suspected, rather than relying solely on an allocation flame graph.

### Lock and Contention Profiling

Lock profiles uncover blocked threads or monitor waits. In event-driven applications, contention can appear at:

- A singleton listener holding mutable state.
- Shared caches or maps.
- Locks on aggregates or projections.
- Database row locks.
- Connection pools or executor queues.
- Synchronized blocks wrapping event serialization or handling.

If multiple threads wait on the same lock, raising concurrency can worsen throughput. Locate the critical section and hold duration before adding workers.

### Wall-Clock and I/O Profiling

Wall-clock profiles record real elapsed time threads spend both running and waiting. They are useful when CPU is low yet requests or listeners remain slow.

Distinguish:
- CPU execution time.
- Monitor/lock wait time.
- Socket or database wait time.
- Executor or queue wait time.
- Scheduler and timer wait time.

Profilers may label modes differently; consult the documentation for your specific tool and version before interpreting results.

## 4. Java Flight Recorder and JDK Mission Control

Java Flight Recorder (JFR) is a profiling and runtime event recording engine built into modern JDKs. JFR can capture CPU samples, allocations, garbage collection, threads, locks, I/O, and other JVM events with overhead typically suitable for many production scenarios when configured sensibly.

JDK Mission Control (JMC) opens recording files and analyzes:
- Hot methods and execution samples.
- Thread states and thread contention.
- Allocations and garbage collection.
- Socket/file I/O.
- GC pauses and heap behavior.
- Runtime events along a timeline.

### Starting a Recording with jcmd

Inspect running Java processes and active recordings using JDK commands:

~~~bash
jcmd -l
jcmd <PID> JFR.check
~~~

Start a time-bounded recording using profile settings and write to a file:

~~~bash
jcmd <PID> JFR.start name=event-profile settings=profile duration=60s filename=event-profile.jfr
~~~

To stop early or dump an ongoing recording manually:

~~~bash
jcmd <PID> JFR.dump name=event-profile filename=event-profile.jfr
jcmd <PID> JFR.stop name=event-profile
~~~

Replace `<PID>` with the actual process ID. Commands must run as a user with appropriate JVM attach permissions. The target file path needs write permissions and sufficient disk space. Depending on JDK version, container runtime, and security policy, attach capabilities may be restricted.

Use `settings=default` for lighter overhead or `settings=profile` when more detail is needed. Test JFR settings and overhead in a representative environment before capturing in production. Long recordings or overly detailed configs can produce huge files and raise observability overhead.

### Analyzing a Recording

Open `event-profile.jfr` in JMC and inspect according to your hypothesis:

1. Check CPU usage and top methods during high-load windows.
2. Filter to threads associated with publishers or listeners.
3. Check whether stack traces repeat inside serializers, mappers, or business code.
4. Inspect allocations and GC if heap/GC is the symptom.
5. Check monitor blocks and thread parks if throughput is low despite spare CPU.
6. Inspect socket/database I/O if listeners wait on downstream services.
7. Compare windows with backlogs against windows without backlogs.

Never draw conclusions from a single stack trace. Verify occurrence frequency, number of affected threads, duration, and correlation with workload.

## 5. Async-profiler and Flame Graphs

Async-profiler is a JVM profiling tool capable of sampling CPU, allocations, locks, and other activity depending on the OS and version. It commonly generates flame graphs to visualize aggregated stack traces.

In a flame graph:
- The horizontal axis represents accumulated sample proportion, not chronological time order.
- Wide frames indicate stacks or methods appearing in many samples.
- Tall stacks show call stack depth.
- Wide branches near the base are usually the first places to investigate.

Select CPU, allocation, or lock modes to test the matching hypothesis. Follow the documentation for your exact async-profiler version, JVM, and OS. Avoid running multiple heavy profilers simultaneously without measuring combined overhead.

Flame graphs highlight hot paths, but do not prove a method itself is the root cause. For instance, Jackson appearing wide could stem from large payloads, repeated serialization, or listener fan-out; combine event rates, payload sizes, and traces to explain why.

## 6. Profiling an Application Event Flow

Break the event path into independently measurable stages:

1. Command handler and publisher create the event.
2. Publication is recorded in the Event Publication Registry.
3. Payload is serialized if the implementation persists events.
4. Event is dispatched to listeners or submitted to an executor.
5. Listener deserializes/maps data and executes logic.
6. Listener accesses the database or external services.
7. Registry updates completion status.
8. Externalization adapter sends messages to a broker if configured.
9. External consumers process messages and update projections.

Not every application runs all stages in the same order or uses the same serializer. Base measurements on your actual configuration and boundaries.

A breakdown table you can use:

| Stage | Metric/Trace | Profiling Question |
|---|---|---|
| Publisher | Publish duration, event rate | Does creating or mapping the event burn CPU? |
| Registry persistence | DB duration, connection wait | Are publication inserts/updates slow or contended? |
| Serialization | Serialize duration, payload bytes | Are mappers, reflection, or allocations consuming resources? |
| Executor | Queue depth, active threads | Are tasks waiting or are threads blocked? |
| Listener | Handler duration, CPU samples | Which business logic forms the hot path? |
| Downstream | DB/API latency, pool wait | Which resource are threads waiting on? |
| Externalization | Publish confirm latency, send rate | Is network, conversion, or broker response causing delay? |
| Consumer | Consumer lag, processing duration | Is the bottleneck in the receiving service or projection? |

The Publication Registry tracks delivery status to application listeners; it does not replace profiling or monitoring broker consumers. When events are externalized, observe transport and consumer stages as well.

## 7. Creating a Representative Profiling Workload

Profiles are only useful when the workload resembles production. A test emitting a handful of tiny events does not reflect flows with multiple listeners, large payloads, databases, and retries.

Prepare a controlled workload:

- Event types representing both common flows and heavy flows.
- Payloads spanning median and high-percentile sizes.
- Realistic listener counts and corresponding fan-out.
- Listener success/failure ratios close to expected traffic.
- Executor, connection pool, and broker configs matching production.
- Meaningful instance counts and concurrency.
- Steady load long enough for JIT warmup and steady-state behavior.
- A burst phase when evaluating allocations, queues, and GC under spikes.

Record event rate, listener count, payload size, backlog, p50/p95/p99 latency, CPU, heap, GC, and environment settings alongside each recording. Without workload metadata, comparing two profiles is nearly impossible.

Never generate synthetic production load just to grab a profile. Use staging or a bounded canary; when capturing in production, pick load windows and durations aligned with operational policy.

## 8. Warm-up and Sampling Practices

The JVM performs JIT compilation, class loading, caching, and connection pooling. The first minutes after startup can look drastically different from steady state.

A sound measurement procedure:

1. Start the application with documented settings.
2. Wait for readiness and dependencies to initialize.
3. Run a warm-up workload so JIT and caches stabilize.
4. Begin recording baseline metrics.
5. Run steady load for a defined window.
6. Capture the recording/profile during the measurement window.
7. Stop the recording and archive workload metadata.
8. Repeat under identical conditions to confirm reproducibility.

Sampling profilers inspect stacks periodically, causing far less perturbation than instrumenting every method in most cases. However, sampling can miss very brief or rare methods. Instrumentation profilers measure specific methods more precisely at the cost of altering timing and adding substantial overhead.

Use sampling first to locate hot paths. Use instrumentation or finer-grained events only to answer questions sampling cannot resolve.

## 9. Reading CPU Profiles and Flame Graphs

When a CPU profile highlights a prominent method, inspect the entire call path and associated workload.

Examples of common signals:

- Wide `ObjectMapper.writeValueAsBytes` or Jackson frames: check payload size, mapper reuse/config, and serialization counts.
- Wide `StringBuilder`, encoders, or byte-array copies: inspect string construction, charset conversion, and payload copying.
- Wide collection mapping: check for unnecessary intermediate collections or redundant iterations.
- Wide logging methods: reduce synchronous logging or formatting large payloads on hot paths.
- Wide reflection/proxy frames: check mapping and dispatch; avoid tuning framework internals without proven gains.
- Wide domain methods: examine algorithms, repeated queries, or unnecessary entity loading.

CPU profiles show where CPU is spent, not where all latency originates. If CPU is low while listeners are slow, switch to wall-clock, thread, lock, and I/O analysis.

After making a change, re-measure on the same workload. A method that uses less CPU while allocating more objects or adding database round trips can worsen end-to-end latency.

## 10. Reading Allocation and GC Profiles

Event processing often creates many short-lived objects: event envelopes, DTOs, JSON trees, byte arrays, message properties, and collections. High allocation rates can trigger frequent GC even when post-GC heap remains mostly free.

Inspect:
- Bytes allocated per event.
- Allocation rate over time.
- Most frequently allocated object types.
- Objects retained by queues or listeners.
- GC frequency, pause duration, and concurrent GC CPU.
- Heap occupancy after GC.
- Thread-locals or caches holding objects long-term.

Common optimization directions:
- Shrink payloads and avoid serializing bloated object graphs.
- Avoid creating redundant `byte[]` or `String` copies.
- Use compact DTOs instead of ORM entities.
- Limit intermediate collections on hot paths.
- Bound in-memory queues so backlogs never retain unbounded objects.
- Never cache payloads/events without explicit size caps and eviction policies.

Do not default to object pooling. Pooling can extend object lifetimes, introduce lock contention, and complicate code. Consider it only after profiling proves a specific allocation is the bottleneck and benchmarks confirm a net gain.

## 11. Threads, Locks, and Blocking I/O

Asynchronous event listeners normally run on an executor. If a thread pool has many threads while downstream holds few connections, threads sit waiting on the pool instead of doing useful work.

When profiling threads, check:
- `RUNNABLE`: threads running or ready to run; cross-check against CPU.
- `BLOCKED`: threads waiting on monitor locks.
- `WAITING`/`TIMED_WAITING`: threads waiting on conditions, queues, futures, sleeps, or timeouts.
- Socket read/write: threads waiting on the network.
- JDBC calls: threads waiting on the database or connection pool.
- Executor queue: tasks not yet picked up by a thread.

One thread dump captures a single instant, whereas several dumps taken at short intervals show whether a state persists or is transient. JFR can supplement dumps with a timeline of lock and thread events.

If a listener calls external services synchronously, profiling may reveal most time spent in socket waits. In that case, CPU tuning will not fix the bottleneck; look at timeouts, connection reuse, concurrency, batching, async clients, or load limits.

## 12. Measuring Serializers and the Event Publication Registry

Serialization and persistence can sit on both the publish path and the publication recovery path. Measure time and resources separately:

- Serialization/deserialization duration per event type.
- Average and p95 payload bytes.
- Allocation bytes per event.
- Time to insert publications and update completion status.
- Database connection acquisition and query latency.
- Lock waits/deadlocks.
- Incomplete publication count and oldest age.

Do not conclude the registry itself is slow merely because the publication table grows. Listeners might be slow or executors falling behind. Combine database metrics with thread profiles to separate query duration from connection wait time.

Avoid writing direct queries against internal registry schemas purely for performance monitoring when the framework provides appropriate APIs or metrics. Schemas may change across implementations/versions; dashboards should rely on observable contracts.

## 13. Profiling Listeners and Fan-out

One event can be delivered to multiple listeners. Total cost rises with listener count, though not necessarily linearly since listeners share CPU, databases, caches, or executors.

When adding a new listener, measure:
- Dispatch and publication creation cost.
- Additional publications created per event.
- Executor queue and thread utilization.
- Latency per listener type.
- Database queries and connection usage.
- Total CPU/allocations per source event.
- Impact on existing listeners.

If one listener is very slow, isolate it from executors or lanes with strict SLOs where architecture permits. If several listeners write to the same database, optimize queries and transactions before scaling concurrency.

Do not blame a listener solely because it exhibits high duration. That listener might be waiting on a shared downstream resource stressed by other flows. Read traces and profiles together.

## 14. Profiling Externalization and Broker Adapters

When application events are externalized, wire-format serialization, network I/O, broker confirmations, and consumer processing come into play. Separate the time the publisher sends a message from the time consumers finish processing.

Questions to answer:

- Does the adapter re-serialize payloads or re-map DTOs?
- Are payloads copied multiple times across objects, byte arrays, and message wrappers?
- Is publisher confirm latency rising?
- Are connections/channels being reused?
- Is the broker experiencing flow control or disk alarms?
- Are consumer prefetch and concurrency sized properly?
- On which partitions or queues is consumer lag growing?
- Are retries adding extra CPU/network load?

If the publisher is fast while consumer lag grows, profiling the publisher will not solve the problem. Profile the consumer process and inspect broker metrics separately. For RabbitMQ, monitor ready/unacked counts and consumer count; for Kafka, check consumer lag, partition assignments, and poll/commit behavior.

## 15. Using Tracing to Link Profiles to Events

Profilers examine stacks inside a JVM, while tracing follows a specific event across stages. To connect both views, events should carry stable tracing metadata:

- `eventId` to identify the event.
- `correlationId` to link the business flow.
- `causationId` to identify which message triggered the event.
- `eventType` for grouping.
- `aggregateId` or business key when permitted.
- Meaningful timestamps or sequence numbers.

Do not turn high-cardinality IDs into metric tags. They belong in logs/traces or permissioned lookup tools. Metrics should use bounded tags like normalized event type, listener name, outcome, and destination.

In async execution, propagate trace context across executors or transports via proper instrumentation. Never assume `ThreadLocal` values survive thread hops or broker boundaries automatically.

## 16. Comparing Before and After Optimization

A change counts as an improvement only after re-measuring on the same workload under equivalent conditions.

Record a baseline:

| Metric | Before Change | After Change |
|---|---|---|
| Event throughput | Measured actual | Re-measured |
| Listener latency p95/p99 | Measured actual | Re-measured |
| CPU per event | Measured actual | Re-measured |
| Allocation bytes/event | Measured actual | Re-measured |
| GC pause/time | Measured actual | Re-measured |
| Oldest publication age | Measured actual | Re-measured |
| Executor queue depth | Measured actual | Re-measured |
| DB wait/lock time | Measured actual | Re-measured |

Keep event mix, payloads, listener set, concurrency, JVM flags, and dependency versions constant across comparisons. If any condition must change, document it clearly to avoid false conclusions.

Do not optimize only for average latency. Watch tail latency, error rates, retries, duplicates, and backlogs. Boosting throughput by cranking up concurrency can worsen p99 or overload the database.

## 17. Common Profiling Mistakes

**Profiling an unrepresentative workload.** Tiny events, few listeners, or no database yield results unlike production.

**Measuring right after startup.** Unsettled JIT, class loading, and caches skew numbers.

**Looking only at CPU.** CPU may be low while threads wait on locks, databases, networks, or executors.

**Enabling excessive instrumentation.** Profilers can distort timing, allocations, and lock behavior.

**Reading flame graphs as timelines.** Horizontal width represents accumulated sample volume, not chronological order.

**Optimizing a prominent method without understanding the call path.** A method may look wide because it is called repeatedly by a loop or misconfigured fan-out.

**Changing multiple variables at once.** Makes it impossible to attribute gains to a specific change.

**Ignoring correctness.** Cutting latency by dropping listeners, skipping acks, or weakening publication durability can lose events or corrupt business state.

**Leaving recordings running too long.** Large files, overhead, and sensitive data create operational risks.

## 18. Practical Profiling Workflow

Follow this iterative process:

1. **Identify the symptom:** throughput, latency, CPU, heap, GC, locks, or backlog.
2. **Pick one hypothesis:** name the suspected component and resource type.
3. **Select a workload:** representative event types, payloads, listeners, concurrency, and load.
4. **Capture the baseline:** metrics, traces, JVM configuration, and environment details.
5. **Warm up:** allow the JVM and dependencies to reach steady state.
6. **Capture the profile:** use JFR or a suitable profiler with bounded duration and detail.
7. **Analyze:** locate hot methods, allocations, blocking, contention, or I/O waits.
8. **Correlate:** link findings to listeners, event types, and traces.
9. **Make one small change:** fix an evidenced bottleneck.
10. **Re-measure:** run the same workload and compare the same metric set.
11. **Verify correctness:** confirm no publications are lost, no listeners skipped, and retries/idempotency remain intact.
12. **Document results:** save sanitized recordings, configs, hypotheses, findings, and before/after numbers.

If the profile disproves the hypothesis, return to metrics/tracing to choose a new direction. Never optimize by guesswork.

## 19. Security and Safety When Capturing Profiles

Recordings and heap dumps can contain sensitive data: connection strings, tokens, event payloads, personal data, or request bodies. Even if a profiler does not target payloads directly, events or heap snapshots can retain references to objects holding such data.

Apply these safeguards:

- Capture profiles only for the necessary duration and scope.
- Use synthetic workloads or sanitized data whenever possible.
- Protect JFR files, heap dumps, and flame graphs as sensitive internal artifacts.
- Restrict access permissions and retention windows.
- Never attach raw payloads or secrets to profiling reports.
- Delete temporary recordings after analysis per policy.
- Assess overhead before enabling profilers in production.
- Never use unapproved attach tools or agents in sensitive environments.

## 20. Profiling Checklist for Application Events

- [ ] Defined a symptom and a testable hypothesis.
- [ ] Captured baseline metrics and traces.
- [ ] Workload reflects representative event mix, payloads, and fan-out.
- [ ] JVM warmed up prior to measurement.
- [ ] Selected appropriate CPU, allocation, lock, or wall-clock profiling.
- [ ] Recording duration and detail level are bounded.
- [ ] Inspected hot methods and call stacks.
- [ ] Analyzed allocations, GC, and retained objects where needed.
- [ ] Checked thread states, locks, executors, and I/O waits.
- [ ] Measured publisher, registry, listeners, and adapters separately.
- [ ] Distinguished publication backlogs from broker/consumer lag.
- [ ] Event/correlation metadata links profiles with traces.
- [ ] Compared before and after on the exact same workload.
- [ ] Verified retry, idempotency, and publication correctness after optimization.
- [ ] Recordings and reports are protected against sensitive data exposure.

## 21. Principles of Profiling-Driven Measurement

Profiling uncovers real costs inside the JVM: CPU hot paths, allocations, GC, lock contention, and I/O wait times. For Spring Modulith application events, measure publishers, the Event Publication Registry, executors, listeners, and externalization adapters separately; use metrics and tracing to narrow down the slow stage, then apply JFR or an appropriate profiler to uncover the root cause inside that stage.

Always measure on representative workloads with warm-up, baselines, and before/after comparisons. Optimize only on evidence and re-verify publication, retry, and listener correctness. This discipline improves performance while preserving the reliability of asynchronous inter-module communication.
