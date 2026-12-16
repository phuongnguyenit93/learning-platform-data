# Correlating JVM Health with User-Observed Outcomes

A Java application may report a running JVM, ample heap headroom, and HTTP 200 from health endpoints while users still experience timeouts, sluggish operations, or incomplete transactions. Conversely, an elevated JVM metric does not necessarily indicate user impact if the system still satisfies SLI/SLOs with sufficient spare capacity. Reliability testing must therefore correlate internal JVM signals with actual business-journey outcomes.

JVM incident analysis typically combines three evidence groups: metrics show what changes over time; logs record events and context at occurrence time; thread dumps, heap dumps, and Java Flight Recorder (JFR) provide deeper visibility into internal state. Each source has its own vantage point and limits. A heap dump does not by itself explain why users timed out; a thread dump does not pinpoint which exact request failed; a CPU chart does not identify the load-generating code without traces or profiles.

This lesson explains how to connect JVM health with SLI/SLOs, collect metrics, GC logs, application logs, and dumps, align them along a unified timeline, and verify impact using requests and business outcomes. The goal is to separate technical symptoms from user impact, establish evidence-backed root causes, and confirm recovery once the issue is resolved.

## 1. Start from User Outcomes, Then Dive into the JVM

A reliability incident must first be described by what users or calling systems experience. For example:
- Order-creation request success rate drops.
- p99 latency climbs past SLO.
- Users receive timeouts even though some requests eventually finish server-side.
- The API returns success while transaction status never transitions to completed.
- One tenant group or endpoint degrades while other flows remain normal.

These symptoms set the investigation scope. Only then should you correlate JVM metrics, GC, threads, heap, logs, and dumps to isolate the cause.

Distinguish three signal layers:

| Layer | Question | Examples |
|---|---|---|
| User outcomes | Did the journey complete accurately and on time? | Success rate, p95/p99, timeouts, order status |
| Application | How did requests flow through services and dependencies? | HTTP status, trace spans, queue wait, retries, transaction results |
| JVM and runtime | How did the process use resources and execute? | Heap, GC pauses, threads, CPU, allocations, class loading |

Looking only at the JVM can lead teams to optimize an irrelevant metric. Looking only at HTTP reveals timeouts without showing whether threads were stalled by GC, lock contention, or a slow dependency. Align all layers across the same time window and request scope.

## 2. Building Journey- and Segment-Based SLIs

An aggregate process-level SLI can mask localized failures. For instance, the JVM stays alive and most endpoints respond while the checkout endpoint completely stalls. Measure by business-meaningful journeys or request classes.

Commonly needed signals:
- **Availability/success rate:** fraction of requests or transactions completing per contract.
- **Latency:** p50, p95, p99, and duration distributions per endpoint or operation.
- **Throughput:** requests or transactions completed per second.
- **Timeout/error rate:** separate timeouts at client, gateway, application, and dependency layers.
- **Queueing:** waiting request count, wait duration, and oldest item age.
- **Business completion:** transactions reaching a valid terminal state, not just an HTTP response.
- **Data correctness:** no duplicates, losses, or invalid transaction states.

For example, an order-creation API returning HTTP 202 may confirm only that work was queued. If the SLI measures completed orders, track through to `ORDER_COMMITTED` or the defined final business state. Never count a request as successful merely because the server returned a response.

Segment SLIs by route, tenant, region, or transaction type when doing so clarifies blast radius. Avoid high-cardinality metric labels like user IDs or transaction IDs; use logs/traces to query individual transactions.

## 3. JVM Health Does Not Equal Service Health

A JVM can be running while the service is no longer serving properly. Examples:
- The process is alive, yet all request threads are waiting on a single lock.
- The heap has not hit its limit, yet a high allocation rate keeps GC running continuously.
- Average GC pause is low, yet a few long pauses push p99 past SLO.
- The heap is stable, yet growing direct or native memory triggers a container OOM kill.
- Thread pools are full due to a slow dependency, even while CPU is low.
- A health endpoint runs on a separate thread and keeps returning UP while the request pool is saturated.
- The JVM and application are healthy, yet the database or external API is unresponsive.

Conversely, a high metric such as committed heap does not automatically prove a memory leak. The JVM may retain committed heap space for reuse. Inspect post-GC heap used, multi-cycle trends, allocations, object retention, and container limits.

Treat health indicators as supplementary signals. Judging a service healthy requires synthetic transactions or real representative journey requests alongside SLI/SLOs and data state.

## 4. Essential JVM Metrics to Track

A baseline metric suite should include:

| Group | Metrics | Meaning |
|---|---|---|
| Heap | Used, committed, max | Heap utilization and headroom |
| GC | Collection count, pause duration, time spent, cause | Frequency and impact of garbage collection |
| Allocation | Allocation rate, bytes allocated, promotion | Object creation rate and pressure on GC |
| Non-heap | Metaspace, code cache | JVM-managed off-heap memory |
| Threads | Live, daemon, peak, blocked, runnable | Thread counts and states |
| CPU | Process CPU, system CPU, load average | CPU utilization and contention |
| Class loading | Loaded/unloaded class count | Class growth and classloader activity |
| Buffers/native | Direct buffer pools, native memory if available | Off-heap memory and buffers |
| Safepoints | Time to reach safepoint, safepoint duration | Time JVM stops or synchronizes at safepoints |
| Process | Uptime, restarts, exit code, RSS | Process lifecycle and actual resident memory |

Exact metric names depend on JDK, collector, instrumentation library, and Spring Boot/Micrometer version. Before writing alerts or dashboards, verify which metrics are actually exported and their units.

### Heap Used, Committed, and Max

- **Used:** heap space currently occupied by objects at measurement time.
- **Committed:** heap space the JVM has obtained from the OS and made available for use.
- **Max:** maximum heap limit permitted for the JVM per configuration/runtime.

Committed can significantly exceed used and is not necessarily a leak. Max does not necessarily equal the container memory limit. Evaluate heap max alongside metaspace, thread stacks, direct buffers, native libraries, and JVM overhead.

A warning sign requiring investigation is post-GC heap used continuing to climb across equivalent load cycles, especially when request rates and inputs stay steady. Even this is only a symptom; confirm via heap dumps or object-retention analysis.

## 5. Measuring GC and Interpreting Impact Properly

Garbage collection reclaims unreferenced objects. GC is normal behavior, yet excessive frequency or pause duration can inflate latency, cut throughput, and trigger timeouts.

Signals to track:
- GC counts by type and cause.
- Duration per collection and total GC time.
- Pause duration histograms, especially p95/p99 and max.
- Pre- and post-GC heap occupancy.
- Allocation rate.
- Promotion/old-generation occupancy.
- Concurrent cycle duration and progress if supported by the collector.
- Safepoint duration and time spent waiting to enter safepoints.

Never blame GC solely because CPU or GC time rose alongside latency. Rising traffic may have driven up allocations, or a slow dependency may have caused requests to retain objects longer, expanding the heap. Compare timelines and check whether GC pauses align with user-facing latency spikes.

### Young and Old Generation

In generational collectors, long-lived objects can promote to the old generation. Rising promotion rates may signal shifting workloads, longer cache retention, or applications creating more long-lived objects. Collectors without the same generational model expose different metrics and interpretations.

Interpret metrics according to the active collector. G1, ZGC, Shenandoah, and Parallel GC differ in mechanisms, goals, and logs. Never apply one pause threshold across all collectors and workloads.

## 6. GC Logs: Time-Series Evidence

On modern JDKs, unified logging enables GC logs via a JVM flag. Example:

~~~text
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
~~~

This configuration illustrates logging GC and safepoint events with timestamps, uptime, levels, and tags. Available syntax and tags vary by JDK version; verify against the target runtime.

GC logs help answer:
- When did GC start and finish?
- How much heap did the collector process?
- How long did the pause last?
- Did post-GC heap drop or keep rising?
- Was there allocation pressure or humongous allocations?
- Were there Full GCs or abnormal cycles?
- Did safepoints take long to reach?

Enable log rotation and size caps for GC logs. Writing logs solely to ephemeral container filesystems risks losing data on Pod restarts. Use appropriate log collectors or persistent volumes and verify logs flush before process exit.

Do not keep overly verbose logging enabled indefinitely without assessing overhead or disk impact. You can raise verbosity inside test windows or use JFR for targeted capture.

## 7. CPU, Threads, and Lock Contention

High CPU can come from:
- Increased request load.
- CPU-heavy loops or algorithms.
- Serialization/deserialization.
- Regexes or oversized data processing.
- GC or JIT compilation.
- Retry storms.
- Thread spinning or lock contention.

Low CPU does not mean the application is healthy. If threads block waiting on databases, network, or locks, the process may consume little CPU while requests still time out.

Monitor:
- Process CPU and container CPU throttling.
- Live/peak thread counts.
- `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING` thread counts.
- Thread pool active count, queue size, and rejected count.
- Connection pool active/idle/pending counts.
- Lock contention and monitor waits if instrumented.
- In-flight requests and latency by route.

Continuously climbing thread counts may point to a thread leak or unbounded pool configuration. High but steady thread counts can be normal. Inspect states, stack traces, pool owners, and trends.

## 8. Thread Dumps: Capturing Execution State

A thread dump snapshots threads and stack traces at a point in time. It helps locate:
- Multiple threads waiting on the same monitor or lock.
- Thread pools occupied by a single work type.
- JVM-detected deadlocks.
- Many threads waiting on network or database calls.
- `RUNNABLE` threads concentrated in a CPU-heavy code path.
- Executors with queued tasks and no progressing workers.

Capture a thread dump via `jcmd`:

~~~bash
jcmd <pid> Thread.print -l
~~~

Or via:

~~~bash
jstack -l <pid>
~~~

`<pid>` is the JVM's process ID in its execution environment. Commands require proper attach rights and a compatible JDK binary. Inside containers, the PID often differs from the host PID; verify the exact process and namespace.

A single thread dump is only a snapshot. To distinguish normal waiting from stuck threads, take several dumps spaced shortly apart during the incident window. Threads keeping identical stacks and states across multiple dumps are a stronger clue. Never diagnose a deadlock purely from seeing many `WAITING` threads; deadlocks require a lock cycle or equivalent proof.

### Reading Thread Dumps Systematically

1. Record timestamp and PID.
2. Count threads by state.
3. Identify thread pools and thread naming prefixes.
4. Locate `BLOCKED` threads and monitor/lock owners.
5. Compare consecutive dumps for non-progressing stacks.
6. Correlate stacks with routes, traces, queues, and dependency latency.
7. Check deadlock sections if reported by the JVM.
8. Identify exhausted pools and tasks holding workers.

Do not search only for the keyword `BLOCKED`. `RUNNABLE` threads may be executing CPU-bound code or sitting in native calls; `WAITING` threads may simply be idle on queues. Read stacks and cross-check with metrics.

## 9. Heap Dumps: Finding Object Retention and Memory Leaks

Heap dumps capture live objects and reference graphs at capture time. They help find:
- Unboundedly growing collections or caches.
- Objects pinned by static fields or singletons.
- Unreleased listeners, `ThreadLocal`s, or classloaders.
- Large buffers or payloads retained past requests.
- Massive counts of a single object type.
- Reference paths preventing garbage collection.

Generate a heap dump using:

~~~bash
jcmd <pid> GC.heap_dump /secure-diagnostics/heap.hprof
~~~

Heap dumps can be huge, and capture can trigger pauses, heavy I/O, or latency impacts. Capture only in evaluated environments and windows with adequate disk space and access rights. In production, follow organizational incident and data-handling policies.

Analyze with tools like Eclipse MAT or compatible analyzers:
- **Histogram:** instance counts and total shallow size by class.
- **Dominator tree:** objects retaining the largest portions of the heap.
- **Retained size:** memory that could be freed if an object and everything exclusively held by it became unreachable.
- **Paths to GC roots:** reference chains keeping objects alive.
- **Leak suspects:** candidate groups for investigation, not automated conclusions.

Shallow size measures only the object's direct footprint. Retained size reflects the indirect footprint pinned by it. Do not look only at high-count classes; determine why objects stay reachable and whether retention matches the workload.

## 10. Distinguishing Heap Leaks, Native Memory, and Container OOMs

A container can be OOM-killed even when the heap has not hit `Xmx`. Total process memory includes multiple components:
- Java heap.
- Metaspace and code cache.
- Thread stacks.
- Direct byte buffers.
- Native allocations from libraries/JNI.
- JIT/compiler and GC structures.
- Memory-mapped files and other native regions.
- Runtime and OS overhead.

Compare heap metrics against RSS/container working set and cgroup limits. If RSS climbs while heap used stays flat, investigate native memory, direct buffers, thread counts, memory mappings, or native libraries.

Some JDKs provide Native Memory Tracking (NMT), enabled via startup options like `-XX:NativeMemoryTracking=summary` or `detail` and queried via `jcmd`. NMT carries overhead and must be turned on at JVM startup; it cannot be retroactively enabled in full for an already running process.

Example query:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Read results alongside RSS, container memory, direct buffer pools, and thread counts. Never attribute every OOM to a heap leak.

## 11. Java Flight Recorder and Time-Series Analysis

Java Flight Recorder (JFR) captures runtime events such as CPU samples, allocations, lock contention, thread parks, GC, class loading, and instrumented application events. JFR is invaluable when metrics show a problem and you need to see which activities consume resources.

Start a recording with `jcmd`:

~~~bash
jcmd <pid> JFR.start name=reliability settings=profile duration=5m filename=/secure-diagnostics/reliability.jfr
~~~

Or start a recording, dump, and stop after collecting enough data:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile
jcmd <pid> JFR.dump name=incident filename=/secure-diagnostics/incident.jfr
jcmd <pid> JFR.stop name=incident
~~~

Commands and profiles vary by JDK. `profile` captures finer detail than `default` and may incur higher overhead. Evaluate overhead under comparable workloads before enabling long-term.

JFR helps answer:
- Which methods or stacks consumed the most CPU?
- Which code paths drove allocations?
- Where did lock contention occur?
- Did GC and safepoints align with latency spikes?
- Which threads parked or blocked?
- Was there abnormal class loading or compilation?

JFR is diagnostic data, not a replacement for user-facing metrics. Match recording timestamps against traces and SLIs to pinpoint which JVM activities overlapped with affected requests.

## 12. Application Logs and Structured Logging

Application logs supply business and dependency context missing from JVM metrics. Log events at business and dependency boundaries:
- Request start/end or transaction state transitions.
- Dependency timeouts, retry attempts, and retry delays.
- Circuit breaker state transitions.
- Queue enqueue/dequeue and processing duration.
- Database pool exhaustion or query timeouts.
- Application startup, readiness, shutdown, and restarts.
- Exception types, root causes, and origin points.

Prefer structured logging with stable field names:
- UTC timestamp.
- Service, instance/pod, and version.
- Trace ID/span ID.
- Request or correlation ID.
- Operation/route.
- Dependency and attempt number.
- Elapsed time, timeout/deadline.
- Outcome and error category.
- Run ID/scenario ID during tests.

Never log access tokens, passwords, session cookies, payment data, or sensitive payloads. Where transaction identification is required, use safe references or policy-compliant hashes.

Exception logs must preserve cause chains while avoiding logging the same error thousands of times across every layer. Log details at the handling site and brief summaries at callers, paired with metric counters so log pipelines do not choke during retry storms.

## 13. Aligning Metrics, Logs, Traces, and Dumps on One Timeline

Evidence sources must be time-synchronized. If node clocks skew, GC pauses can appear misaligned with request timeouts. Use UTC for cross-host timestamps and monotonic clocks for in-process elapsed durations.

An investigation timeline might look like:

| Timestamp | User Signal | Application | JVM |
|---|---|---|---|
| T0 | SLIs normal | Steady throughput | Heap/GC steady |
| T1 | p99 begins climbing | Dependency latency rises | Threads waiting on network rise |
| T2 | Timeouts breach threshold | Retry attempts climb | Thread pool active nears max |
| T3 | Success rate drops | Queue depth grows | CPU or allocations climb |
| T4 | Fault removed | Dependency recovers | Threads begin releasing |
| T5 | SLIs recover | Retries and queues drop | GC/heap return to stable trend |

This is only an illustrative sequence. Real incidents may originate from GC, lock contention, allocation spikes, or native memory. Never assume the cause before comparing the evidence.

Use trace IDs to connect request hops, but never use trace IDs as high-cardinality metric labels. Use metrics for trends and percentiles; logs/traces for individual requests; dumps/JFR for internal state inside chosen windows.

## 14. Progressive Investigation by Intrusiveness

Not every incident warrants an immediate heap dump. Escalate collection gradually:

1. **Confirm impact:** verify affected SLIs, endpoints, tenants, regions, and timeframe.
2. **Inspect metrics:** CPU, heap, GC, threads, pools, queues, RSS, and dependency latency.
3. **Read application logs and traces:** identify routes, errors, retries, and slow hops.
4. **Collect GC logs/JFR:** if suspecting allocations, GC, CPU, or lock contention.
5. **Collect thread dumps:** if suspecting thread pool exhaustion, deadlocks, or blocked workers.
6. **Collect heap dumps/NMT:** if evidence shows memory retention or growing native memory.
7. **Verify post-change:** confirm SLIs and JVM state recover together.

Preserve artifacts prior to restart if procedures allow and data can be captured safely. Restarts clear symptoms temporarily yet erase state needed for root-cause analysis. Still, protecting the service and data always comes first; never delay emergency recovery solely to grab a dump.

## 15. Analyzing Common Incident Patterns

### Pattern A: GC Pauses Coinciding with p99 Spikes

Signs:
- p99 climbs simultaneously with long pauses.
- GC logs show abnormal pauses or collection cycles.
- Pre-GC heap occupancy is high or allocation rate rises.

Investigation:
- Check collector, collection types, and pause durations.
- Compare pre/post-GC heap.
- Inspect allocation profiles in JFR.
- Look for shifts in workload, payloads, or caches.
- Verify whether request timeouts overlapped with pause windows.

Do not shrink heaps or swap collectors blindly. Identify allocation/retention sources and latency targets first.

### Pattern B: High CPU, Rising Latency, Normal GC

Signs:
- High process CPU.
- GC pauses do not rise correspondingly.
- Throughput does not scale with CPU.
- JFR CPU samples cluster in specific methods.

Investigation:
- Inspect hot methods, serialization, regexes, compression, or loops.
- Compare CPU per thread.
- Check for retry storms or increased fan-out.
- Check container CPU throttling.
- Match traces to CPU-intensive code paths.

### Pattern C: Low CPU with Request Timeouts

Signs:
- Low or normal CPU.
- Thread pool active near max.
- Many threads `WAITING`/`BLOCKED`.
- Connection pool pending count or queue depth climbs.

Investigation:
- Take multiple thread dumps to catch repeated stacks.
- Correlate dependency latency and query timeouts.
- Check lock owners, semaphores, or pool exhaustion.
- Verify whether cancellation frees resources.
- Measure queue wait separately from processing time.

### Pattern D: Heap Used Climbing Across Multiple GC Cycles

Signs:
- Post-GC heap used climbs gradually under equivalent workloads.
- Old generation or retained objects increase.
- GC frequency and pauses may increase over time.

Investigation:
- Compare histograms or heap dumps across timestamps.
- Inspect dominator trees and paths to GC roots.
- Check unbounded caches, listeners, `ThreadLocal`, static maps, and classloaders.
- Distinguish valid load-driven cache growth from object leaks.
- Verify heap stabilizes after bounding/releasing objects.

### Pattern E: Container OOM Despite Unfilled Heap

Signs:
- Container restarts with `OOMKilled` or memory limit events.
- Heap metrics remain below `Xmx`.
- RSS, direct buffers, or thread counts climb.

Investigation:
- Correlate cgroup memory with process RSS.
- Check direct buffer pools, metaspace, thread stacks, and native allocations.
- Inspect NMT if enabled.
- Check memory-mapped files or native libraries.
- Verify whether container limits allow enough off-heap headroom.

## 16. Incident Analysis Walkthrough on a Business Request

Suppose an order-creation API has a p99 SLO under 800 ms and a transaction success rate above 99.9%. During a load test, p99 jumps to 2.4 seconds and success rate drops. The JVM health endpoint still reports UP.

Collected evidence:
- Gateway traces show most time spent in Order Service waiting on Inventory.
- Application logs show the Inventory client retried twice after timeouts.
- Metrics show Order's thread pool nearly out of workers and its connection pool accumulating pending requests.
- Thread dumps show many workers waiting on Inventory client responses.
- GC logs show no long pauses overlapping the incident window.
- CPU is not saturated.
- Inventory Service also shows rising attempt counts and deep queues.

Evidence-backed conclusion: slow requests stemmed primarily from the dependency and retries multiplying call volume, pinning Order's workers. The JVM stayed alive while application serving capacity degraded. Watching liveness alone would miss user impact.

After tuning timeouts/deadlines and retry budgets, re-running the identical workload shows:
- Attempt amplification drops.
- Thread pool pending drops.
- p99 and success rate return to SLO.
- Queues drain within deadlines.
- Order states reconcile with zero duplicate transactions.

This example demonstrates why SLIs, traces, logs, thread dumps, and dependency metrics must be correlated. Not every latency incident originates from GC or the heap.

## 17. Controlled Testing to Reproduce JVM Incidents

A test scenario should state a specific hypothesis and a single controlled fault source. Examples:

| Hypothesis | Test Perturbation | JVM Evidence | User Evidence |
|---|---|---|---|
| Allocation spike increases GC | Run high-allocation workload | Allocation rate, GC pauses, heap | p99, timeouts, throughput |
| Thread pool pinned by dependency | Slow down dependency | Thread states, pool active/pending | Request latency and success rate |
| Lock contention creates bottleneck | Synchronize concurrent requests on test lock | Thread dumps, JFR lock events | Queue wait and p99 |
| Memory retention grows over time | Retain objects in controlled fixture | Post-GC heap, heap dumps | SLIs over time and OOM |
| Native memory grows | Increase direct buffers in test fixture | RSS, buffer pools, NMT if enabled | Restarts, request failures |
| CPU saturation | Run bounded CPU-bound workload | Process CPU, JFR samples | Throughput, latency, error rate |

Never induce unbounded memory leaks or CPU saturation on shared environments. Set quotas, durations, stop thresholds, and cleanup before running. Store dumps that may hold sensitive data solely in access-controlled locations.

## 18. Collecting Evidence Without Worsening the Incident

Diagnostic tools introduce overhead:
- Heap dumps read the heap and write large files, risking pauses or I/O spikes.
- Thread dumps have small impact individually, yet taking them too rapidly adds diagnostic load.
- Detailed JFR profiles carry overhead varying by event settings.
- GC logging can produce notable I/O and disk consumption.
- Debug logging every request can choke log pipelines.

Before collecting:
1. Clarify the exact question to answer.
2. Pick the smallest artifact sufficient to test the hypothesis.
3. Check disk space and storage paths.
4. Record PID, instance, JDK version, and timestamp.
5. Verify attach permissions and file access rights.
6. Monitor the diagnostic operation's own impact.
7. Bound capture duration and frequency.
8. Store checksums or metadata to prove artifact integrity.

Do not capture dumps continuously without reason. For prolonged incidents, spaced thread dumps are often more informative than multiple massive heap dumps.

## 19. Protecting Data in Logs and Dumps

Thread dumps, heap dumps, JFR, and application logs may contain:
- URLs or query parameters holding tokens.
- Session identifiers.
- Request payloads and personal data.
- Emails, phone numbers, or customer records.
- Cache contents and business objects.
- SQL or sensitive values in stack contexts.

Treat dumps and recordings as sensitive artifacts:
- Store in access-controlled locations.
- Encrypt in transit and at rest if required by policy.
- Restrict download/view permissions.
- Never attach raw files to public tickets.
- Mask or scrub sensitive data before sharing.
- Enforce retention limits and deletion procedures.
- Audit who collected and accessed artifacts.

Never commit heap dumps to repositories or public CI artifacts. Reference only secure storage paths in reports.

## 20. Post-Fix Reconciliation and Recovery Verification

An incident is not resolved simply because JVM metrics normalize. Verify user outcomes and business state have recovered.

After changes or restarts:
- Liveness and readiness pass per policy.
- Synthetic transactions succeed.
- Success rate and latency return to SLO.
- Throughput aligns with workload.
- Thread pools, connection pools, and queues clear abnormal backlogs.
- Post-GC heap and RSS stabilize with load.
- GC pauses and allocation rates return to reasonable baselines.
- No ongoing retry storms or circuit breaker flapping.
- Pending/unknown transactions are reconciled.
- Zero duplicates or lost data.
- Artifacts and timelines are archived for reconstruction.

If the JVM looks healthy while queues remain backed up, users still wait long. If p99 normalizes while some transactions remain indeterminate, the incident is not yet closed from a business standpoint.

## 21. Verifiable JVM Incident Reporting

A strong report includes:
1. Blast radius: service, routes, tenants, regions, and timeframe.
2. SLI/SLOs before, during, and after the incident.
3. Workload, version, JDK, collector, and JVM configuration.
4. Application, dependency, and JVM timelines.
5. Heap, GC, CPU, thread, pool, RSS, and queue metrics.
6. Relevant logs/traces with request or transaction references.
7. Collected dumps/JFR, timestamps, and rationale.
8. Hypotheses, supporting evidence, and refuting evidence.
9. Applied changes and re-measurement results.
10. Data, transaction, and recovery status.
11. Measurement limitations or telemetry gaps.

Clearly distinguish:
- **Observed fact:** directly measured or read from artifacts.
- **Hypothesis:** explanation under test.
- **Root cause:** cause confirmed by strong evidence.
- **Contributing factor:** factor that amplified severity.
- **Unknown:** areas lacking data to conclude.

Do not label GC the root cause simply because GC rose with latency. Do not label a heap leak simply because committed heap is high. Do not conclude thread deadlock simply from seeing many `WAITING` threads. Every conclusion must cite concrete metrics, logs, traces, or dumps.

## 22. Analysis Completion Checklist

- [ ] Identified affected user journeys and SLI/SLOs.
- [ ] Scoped service, instances, routes, tenants, and timeframe.
- [ ] Recorded JDK version, GC collector, JVM flags, and container memory limit.
- [ ] Correlated heap used/committed/max with RSS and native memory.
- [ ] Reviewed GC pauses, allocations, promotions, and safepoints along the timeline.
- [ ] Checked CPU, throttling, thread states, and pool saturation.
- [ ] Linked application logs/traces to relevant requests or transactions.
- [ ] Captured thread dumps/JFR/heap dumps per hypothesis with overhead evaluated.
- [ ] Distinguished caller timeouts from work still executing server-side.
- [ ] Checked dependency latency, retries, queues, and circuit breakers.
- [ ] Protected dumps/logs as sensitive data.
- [ ] Verified remediation restored SLI/SLOs.
- [ ] Reconciled transactions and data post-recovery.
- [ ] Separated facts, hypotheses, root causes, and unknowns in the report.

JVM health is one component of application reliability, not the final outcome users care about. Metrics reveal trends, logs and traces connect events to user journeys, and dumps plus JFR explain internal state at incident time. When these sources align on a single timeline and are verified against SLI/SLOs and business outcomes, teams can accurately conclude how the JVM affected users and whether the system has genuinely recovered.
