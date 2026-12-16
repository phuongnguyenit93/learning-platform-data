# Measuring Steady Load, Traffic Spikes, and Recovery

> **Key takeaway:** A pipeline achieving high throughput for a few minutes does not necessarily have production capacity. At least three states must be tested: sustained steady load over a sufficient duration, short bursts exceeding processing speed, and recovery capability once load subsides or a dependency/worker fails. Measure arrival rate, completion rate, latency, backlogs, event age, resources, and data correctness together. Once a burst ends, the system can drain its backlog only if remaining capacity exceeds ongoing incoming traffic; otherwise queues will never return to normal.

This lesson belongs to the **Performance** chapter of the **DATAFLOW_PROGRAMMING** module. It puts load testing in a dataflow context: producers emitting data, graphs processing by dependencies, queues and backpressure regulating load, workers running operators, and sinks committing results. The focus is designing repeatable workloads, measuring steady state and bursts, computing backlogs/recovery, testing autoscaling and failure recovery, and verifying pipelines neither lose nor duplicate data under overload.

## 1. Why Measure Steady Load, Bursts, and Recovery?

A system may handle 5,000 events/s cleanly for 30 seconds yet fail to sustain it for 2 hours. It may also serve 2,000 events/s average load yet collapse when producers spike to 8,000 events/s for 20 seconds.

Three tests answer three distinct questions:

| Load Type | Primary Question | Signals to Watch |
| --- | --- | --- |
| **Steady-state** | Does the system hold SLOs at target load? | Throughput, p95/p99, stable queues, resources |
| **Burst/spike** | How does the system react when arrival rate spikes? | Backpressure, queue growth, rejects/drops, autoscale |
| **Recovery** | After a burst or failure, does the system return to normal? | Backlog drain, freshness, error rate, state, and resources |

Beyond these three, long soak tests expose memory leaks, state growth, connection leaks, and gradual degradation over time.

~~~mermaid
flowchart LR
    A["Warm-up"] --> B["Steady load"]
    B --> C["Burst / spike"]
    C --> D["Return to normal load"]
    D --> E["Backlog drain"]
    E --> F["Recovered steady state"]
~~~

A test measuring only throughput during a burst without testing the post-burst phase misses a vital flaw: the system might stay up while backlogs and event age never come back down.

### Learning Objectives

After this lesson, you will be able to:

1. Design steady-state, burst, step, soak, and recovery load profiles.
2. Distinguish open-loop from closed-loop load generation.
3. Measure arrival rate, completion rate, latency, queue depth, and event age.
4. Estimate backlog growth when load exceeds capacity.
5. Compute backlog drain time while normal traffic continues arriving.
6. Verify backpressure, admission control, autoscaling, and bounded queues.
7. Design failure/recovery tests for workers, sources, sinks, and dependencies.
8. Verify completeness, duplicates, ordering, and freshness post-recovery.

## 2. Define SLOs and Success Criteria Before Running

Do not start with "how many events per second can the system run?" First define the outcomes users or downstream consumers depend on.

An SLO set may include:
- Minimum steady-state throughput.
- p50, p95, and p99 end-to-end latency.
- Freshness: maximum acceptable event age at the sink.
- Maximum backlog and allowed persistence duration.
- Error/reject/drop rates.
- Recovery time after bursts or failures.
- Completeness and duplicate rates.
- CPU, memory, connection, and cost limits.

Illustrative criteria example:

| Metric | Test Target |
| --- | --- |
| Sustained arrival rate | 4,000 events/s |
| Completion rate | At least 4,000 events/s after warm-up |
| p99 latency | Under 500 ms |
| Error rate | Under 0.1% |
| Queue depth | No continuous growth |
| Burst | 10,000 events/s for 30 seconds |
| Recovery | Backlog returns to baseline within 2 minutes |
| Data correctness | Zero loss of acknowledged events; duplicates within contract |

This is only an example. Real SLOs derive from business requirements, source/sink contracts, and latency tolerances.

### 2.1. Define Exact Start and End Boundaries

Latency can be measured from:
- Producer event creation.
- Broker event receipt.
- Source connector read.
- Worker processing start.
- Sink commit.
- Downstream read visibility confirmation.

If each environment picks different milestones, latency comparisons break. Record source and sink timestamps explicitly, synchronize clocks across processes, and distinguish processing latency from end-to-end event age.

## 3. Designing Representative Workloads

Load tests are valid only when data and behavior match production on resource-driving dimensions.

Simulate:
- Payload sizes and distributions.
- Event-type ratios.
- Key cardinality and key skew.
- Valid/invalid record ratios.
- Batch sizes.
- Window and late-event distributions.
- Join match rates and fan-outs.
- External API/database call rates.
- Retries, timeouts, and duplicates.
- Hourly or per-tenant burst patterns.

Do not use tiny constant payloads, uniformly distributed keys, and mock sinks to conclude a production pipeline has enough capacity. Trivial workloads mask hot keys, serialization overhead, state growth, and sink bottlenecks.

### 3.1. Safe Test Data

Use synthetic data or approved datasets with sensitive fields minimized. Preserve meaningful distributions like record sizes, key counts, skew, and timestamps without copying personal data into test environments.

## 4. Essential Load Profiles

| Profile | How It Runs | Purpose |
| --- | --- | --- |
| Warm-up | Ramps load from low up to target | Stabilizes JIT, caches, and autoscaling |
| Steady-state | Holds arrival rate constant | Measures sustained capacity and SLOs |
| Step load | Steps up load and holds each plateau | Finds saturation onset |
| Burst/spike | Rapid short-term surge | Measures burst absorption and backpressure |
| Soak | Holds load for many hours | Uncovers leaks and long-term degradation |
| Recovery | Drops load or restores dependency | Measures backlog drain and recovery time |
| Stress | Pushes past limits | Identifies failure modes and capacity boundaries |

Complete test suites typically combine multiple profiles rather than running just one.

## 5. Steady-State Tests

Steady-state tests verify whether the system sustains target load over a meaningful window.

Procedure:
1. Start the pipeline and load generator.
2. Ramp load gradually in a controlled manner.
3. Wait for warm-up, JIT compilation, caches, and autoscaling to settle.
4. Hold the target arrival rate for a fixed measurement interval.
5. Collect per-stage and end-to-end metrics.
6. Verify queues/backlogs stay bounded rather than drifting upward.
7. Reconcile outputs and errors.
8. Repeat to confirm reproducibility.

### 5.1. What Defines Stability?

Flat throughput alone is not enough. A healthy steady state typically shows:
- Completion rate roughly matching arrival rate.
- Queue depth fluctuating within a bounded range.
- Event age not climbing continuously.
- p95/p99 not creeping upward.
- CPU, memory, and GC not growing unboundedly.
- Stable state sizes and connection counts.
- Error/retry rates within SLOs.

If throughput meets target while queues grow steadily, the system is burning through an accumulating backlog rather than proving sustainable capacity.

## 6. Warm-Up and JIT Compilation

Java workloads can shift performance after JVM startup:
- Class loading and initialization.
- JIT compilation.
- Profile-guided optimization.
- Cache warming.
- Connection pool initialization.
- DNS/TLS setup.
- Worker startup and autoscaling.

Exclude this phase from steady-state measurements when assessing sustained capacity. However, measure cold starts separately if production involves short-lived jobs or frequent autoscaling.

Allow warm-up long enough for metrics to settle. Do not pick one fixed duration for every system; verify via CPU, compilation, latency, connections, and worker counts.

## 7. Open-Loop vs. Closed-Loop Load Generation

How the load generator emits requests directly shapes benchmark results.

### 7.1. Open-Loop

Open-loop emits events at a scheduled arrival rate without waiting for prior requests to finish.

Strengths:
- Models producers independent of processing speed.
- Exposes overload and queue growth.
- Suits spike testing and event-driven systems.

Risks:
- When the system slows down, the generator itself can accumulate backlogs.
- Must monitor generator CPU, memory, and actual send rates.
- Must distinguish scheduled events from actually sent events.

### 7.2. Closed-Loop

Closed-loop sends the next request only after an earlier request finishes or within a bounded concurrency slot count.

Strengths:
- Easy to control concurrency.
- Fits measuring service capacity at fixed concurrency.

Limits:
- When the system slows, the generator automatically throttles its arrival rate.
- Can hide saturation and tail latency via coordinated omission.
- Fails to model independent producers continuing to emit data.

### 7.3. Picking the Model by Question

- Use open-loop to verify whether the pipeline sustains an independent arrival rate.
- Use closed-loop to test response times at fixed concurrency.
- Use both when analyzing capacity alongside overload behavior.
- Record actual arrival rate, completion rate, concurrency, and generator lag.

Never compare two runs using different load generation models without stating it explicitly.

## 8. Coordinated Omission and Avoiding Artificially Good Numbers

In closed-loop tests, slower responses cause the generator to emit fewer requests. Slow periods are under-sampled in the latency histogram.

This is coordinated omission: the generator pauses emitting load while the system stalls, omitting requests that would have arrived under steady load.

To minimize bias:
- Use open-loop when preserving an independent arrival schedule.
- Log both scheduled send time and actual send time.
- Measure latency from intended arrival time where tools support it.
- Track delayed or missed-schedule requests.
- Monitor the load generator to ensure it is not the bottleneck.

Measuring latency solely from actual dispatch time misses time requests waited inside the generator itself.

## 9. Measuring Arrival Rate, Completion Rate, and Backlog

Inspect all three metrics side by side:

- **Arrival rate:** events arriving at the pipeline per second.
- **Completion rate:** events completing at the sink per second.
- **Backlog:** events arrived but not yet completed.

Over a measurement window:
- If arrival exceeds completion, backlog grows.
- If arrival roughly equals completion, backlog stays roughly flat.
- If completion exceeds arrival, backlog shrinks.

~~~mermaid
flowchart TD
    A["Measure arrival rate"] --> B["Measure completion rate"]
    B --> C{"Arrival > completion?"}
    C -->|Yes| D["Backlog grows"]
    C -->|No| E{"Completion > arrival?"}
    E -->|Yes| F["Backlog drains"]
    E -->|No| G["Backlog approximately stable"]
~~~

Measure backlogs across multiple boundaries:
- Broker/source backlog.
- Inter-operator queues.
- In-flight async tasks.
- Pending state.
- Sink write queues.

A single aggregate backlog can hide congestion in one specific stage. Compare using matching timestamps and units.

## 10. Estimating Backlog During a Burst

Suppose:
- Arrival rate during burst is \(\lambda_b\) events/s.
- Processing capacity is \(\mu\) events/s.
- Burst lasts \(T_b\) seconds.
- Initial queue backlog is zero.

If \(\lambda_b > \mu\), backlog grows roughly by:

\[
B_{burst} = (\lambda_b - \mu) \times T_b
\]

Example:
- Arrival: 10,000 events/s.
- Capacity: 6,000 events/s.
- Burst: 30 seconds.

\[
B_{burst} = (10,000 - 6,000) \times 30 = 120,000
\]

The system must hold roughly 120,000 extra events across queues, brokers, or buffers to absorb the burst, excluding overhead and runtime variance.

If queue capacity is only 50,000, the excess must trigger backpressure, rejections, drops, or durable source retention per contract.

### 10.1. Bursts Have Different Shapes

A 10-second spike and a 10-minute burst with the same peak rate require very different capacities. Measure:
- Peak arrival rate.
- Burst duration.
- Total events exceeding capacity.
- Frequency of repeated bursts.
- Quiet intervals between bursts.
- Whether queues drain before the next burst arrives.

If bursts repeat faster than drain times, backlogs step up across cycles.

## 11. Calculating Recovery Time and Backlog Drain

After a burst, producers return to normal arrival rate \(\lambda_n\). The system recovers with capacity \(\mu_r\).

If:

\[
\mu_r > \lambda_n
\]

then the backlog drains at a net rate of:

\[
DrainRate = \mu_r - \lambda_n
\]

Approximate drain time:

\[
T_{drain} = \frac{B}{\mu_r - \lambda_n}
\]

Example: 120,000-event backlog, 4,000 events/s normal traffic, and 8,000 events/s post-burst capacity:

\[
T_{drain} = \frac{120,000}{8,000 - 4,000} = 30 \text{ seconds}
\]

If post-burst capacity is only 4,000 events/s while new traffic arrives at 4,000 events/s, the backlog never shrinks. If capacity falls below arrival, the backlog keeps growing.

The formula assumes steady rates and a single primary bottleneck. For multi-stage graphs, compute drain based on the limiting stage and verify empirically.

### 11.1. Recovery Is Not Just Zero Queue Depth

A pipeline is considered recovered only when:
- Backlog returns to baseline or acceptable thresholds.
- Event age/freshness returns within SLO.
- p95/p99 latency returns to normal.
- Errors and retries return to baseline.
- Workers, connections, and memory stabilize.
- State and checkpoints stop growing abnormally.
- Output completeness and duplicate rates reconcile cleanly.

Queues can hit zero while new events still process slowly or outputs remain missing.

## 12. Step Load Testing to Find the Saturation Point

Increase load in discrete steps, e.g.:
- 1,000 events/s for 5 minutes.
- 2,000 events/s for 5 minutes.
- 3,000 events/s for 5 minutes.
- 4,000 events/s for 5 minutes.
- Continue until SLOs fail.

At each step, record:
- Actual arrival/completion rates.
- p50/p95/p99 latencies.
- Queue and backlog slopes.
- CPU/memory/GC.
- I/O pool wait and sink latency.
- Worker counts/autoscaling.
- Errors/rejects/drops.

Saturation does not always mean 100% CPU. A connection pool, sink quota, hot key, shuffle, memory limit, or queue can hit capacity first.

## 13. Soak Tests and Long-Term Degradation

Soak tests hold representative load for extended durations to expose issues invisible in short runs:
- Memory leaks or climbing live sets.
- Uncleaned state/windows.
- Connection or file descriptor leaks.
- Accumulating timers or scheduled tasks.
- Unbounded caches.
- Gradually lengthening GC pauses.
- Growing metric/log cardinality.
- Progressively slower checkpoints and compactions.

In soak tests, watch trends rather than single snapshots:
- Post-GC heap.
- RSS and native memory.
- Active connections.
- Queue depth.
- State bytes.
- Pending timers.
- Event age.
- Checkpoint duration.
- Retries and errors.

If input load stays flat while any resource climbs steadily over cycles, investigate retention and cleanup.

## 14. Backpressure and Bounded Capacity During Bursts

When producers outpace consumers, the system must pick a response:
- Block or throttle producers.
- Cap in-flight task counts.
- Buffer in finite queues.
- Reject requests/events.
- Drop per business-approved policy.
- Persist to a durable log for later processing.

~~~mermaid
flowchart TD
    P["Producer"] --> A["Admission control"]
    A --> Q["Bounded queue"]
    Q --> W["Workers"]
    W --> S["Downstream sink"]
    Q -. "Full" .-> R["Wait / reject / durable backlog"]
    S -. "Slow" .-> A
~~~

Finite queues protect memory without deciding which data survives. Define retention policies per event class and verify sources can retry/replay rejections.

### 14.1. Do Not Shift Backlogs Elsewhere

A bounded queue in front of an executor does not protect memory if the application creates millions of waiting CompletableFutures or virtual threads behind it. Likewise, a backpressure-aware subscriber loses protection if `onNext` dumps every item into an unbounded executor.

Enforce bounds where tasks originate and at every boundary holding payloads.

## 15. Testing CompletableFuture and Executors Under Load

CompletableFuture simplifies dependency graphs, yet flooding an unbounded executor builds in-memory backlogs.

For CPU-bound stages, size executors to effective CPU cores. For blocking I/O, use dedicated executors or virtual threads while still capping in-flight operations against dependencies.

Example executor with a bounded queue:

~~~java
ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(2_000),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
~~~

CallerRunsPolicy applies a form of backpressure by making the submitting thread run the task when the queue is full. This works only if submitting threads can safely execute tasks. Never use it on event loops or latency-critical threads.

In production, monitor active counts, queue sizes, completed tasks, rejected tasks, and task wait times.

### 15.1. Bounding In-Flight Operations with a Semaphore

~~~java
Semaphore permits = new Semaphore(500);

void submitRequest(Request request) throws InterruptedException {
    permits.acquire();

    try {
        CompletableFuture
            .supplyAsync(() -> callRemoteService(request), ioExecutor)
            .whenComplete((result, error) -> permits.release());
    } catch (RuntimeException error) {
        permits.release();
        throw error;
    }
}
~~~

The Semaphore caps in-flight operations. Ensure each permit releases exactly once across all completion, rejection, and cancellation paths. If callers time out while remote operations still execute, release the permit only when the underlying resource is truly freed per contract.

## 16. Reactive Streams and Demand During Traffic Surges

Reactive Streams propagate demand via Subscription.request(n). Subscribers request only what they can handle, letting upstream throttle emissions.

When testing bursts:
- Request small batches and process slowly.
- Observe demand signals and queues.
- Verify whether producers slow down.
- Verify buffers remain bounded.
- Test cancellation and downstream failures.
- Confirm no unbounded executor queue hides behind subscribers.

Backpressure propagates backward through the graph only when every operator honors the contract. An adapter turning streams into callbacks and enqueuing unboundedly breaks backpressure.

### 16.1. Buffering and Burst Absorption

Buffers absorb only temporary mismatches. If long-term average arrival rate exceeds average service rate, buffers eventually fill.

Handling sustained overload requires adding real capacity, reducing input, repartitioning, optimizing operators, or applying rejection/durable backlog policies.

## 17. Testing Autoscaling and Cold Starts

Autoscaling can add workers as backlogs or utilization rise, though scaling is never instantaneous.

Measure:
- Time from metric breach to scaling decision.
- Time for new workers to boot and become ready.
- Time to rebalance source partitions.
- Time until actual throughput rises post-scale.
- Queue/backlog accumulated while waiting.
- Scale-out and scale-in costs.
- Impact of scale-in on state/checkpoints.

A short burst may end before new workers come online. Buffers, source retention, and admission policies must cover the autoscaling lag.

Do not evaluate autoscaling merely by checking final worker counts. Measure when actual capacity climbs and backlogs begin shrinking.

## 18. Failure Injection and Recovery Testing

Recovery capability must be tested via controlled fault injection:
- Worker/process restarts.
- Slow or temporarily disconnected source partitions.
- Database/API timeouts.
- Sink rate limits or unavailability.
- Network latency/packet loss.
- Executor saturation.
- Checkpoint failures.
- A hot key introducing skew.
- Slow telemetry/collector backends if they impact the workload.

For each fault:
1. Record baseline.
2. Inject the fault within safe bounds.
3. Measure detection time.
4. Measure retries/restarts and backlog growth.
5. Clear the fault.
6. Measure recovery time and backlog drain.
7. Reconcile data.
8. Verify SLOs recover.

Never inject destructive faults in production casually without approved procedures and blast-radius controls. Run staging or bounded chaos tests first.

## 19. Data Correctness Under Overload and Recovery

Throughput and latency alone do not prove a test succeeded. Check:
- Were any acknowledged events lost?
- Were events processed multiple times?
- Was per-key ordering preserved per contract?
- Did retries trigger duplicate side effects?
- Were late events handled per policy?
- Were windows/panes summed or overwritten incorrectly?
- Did checkpoints/offsets create gaps after restarts?
- Do output counts and checksums match valid inputs?

Use event IDs, sequence numbers, idempotency keys, and reconciliation queries. If the system guarantees at-least-once delivery, measure duplicate rates and verify idempotent handling per contract instead of treating every duplicate as a framework bug.

### 19.1. Exactly-Once Cannot Be Verified by Counters Alone

Equal total input and output counters do not prove correctness: one lost event plus one duplicated event gives the same total. Reconcile by ID, key/version, or per-partition/window checksums.

## 20. Measuring Post-Burst Recovery by Milestones

Record timestamps for these milestones:
- T0: burst starts.
- T1: queue/backlog exceeds baseline.
- T2: burst ends.
- T3: arrival returns to normal.
- T4: backlog begins shrinking.
- T5: backlog returns to baseline threshold.
- T6: event age and latency return to SLO.

Intervals:
- Burst impact = T3 - T1 or duration of SLO violation during burst.
- Drain delay = T4 - T3.
- Drain duration = T5 - T4.
- Full recovery = T6 - T3.

These milestones separate autoscaling delays from low processing capacity. If backlogs fail to shrink after T3, recovery capacity has not exceeded arrival rate or another bottleneck persists.

## 21. Monitor the Load Generator Too

A load generator can become the bottleneck:
- Exhausted CPU.
- Saturated NIC.
- Socket/connection limits.
- Slow payload generation.
- Clock or scheduler failing to hold arrival schedules.
- GC pauses delaying dispatches.

Monitor generator CPU, memory, network, send rate, scheduled-vs-actual send times, and dropped requests. For heavy loads, distribute generators with synchronized clocks; never let one host choke the entire test.

## 22. Repeatable Benchmarks

Every benchmark report should record:
- Commit/build artifact.
- JDK, Beam SDK, and runner versions.
- Worker types/counts, CPU quotas, and memory.
- Source/sink configurations.
- Dataset, payload sizes, and key distributions.
- Warm-up duration.
- Load profiles and actual arrival rates.
- Duration of each phase.
- Sampling intervals and histogram settings.
- Injected faults.
- SLOs and pass/fail criteria.
- Multi-run results and variance.

Hold workloads and settings identical when comparing versions. Changing runner, connector, and dataset simultaneously obscures what caused performance shifts.

## 23. Recommended Results Matrix

| Phase | Arrival Rate | Completion Rate | p99 | Backlog | CPU/Memory | Data Correctness |
| --- | --- | --- | --- | --- | --- | --- |
| Warm-up | Ramp | Ramp | Not used as baseline | Monitor | Monitor JIT/scale | Verify |
| Steady | Constant | Near arrival | Within SLO | Bounded | Stable | Pass |
| Burst | Peak | Real capacity | Log violations | Can grow | Within limits | Zero out-of-contract loss |
| Recovery | Normal | Above arrival | Returns to SLO | Drains | Re-stabilizes | Reconciled |
| Soak | Constant | Near arrival | No drift | Bounded | No unbounded growth | Pass |

Do not collapse all phases into a single average. Averages hide p99 spikes and long recovery tails.

## 24. Diagnosing by Symptom

| Symptom | Causes to Investigate |
| --- | --- |
| Steady throughput below arrival | Stage capacity, CPU, I/O, sink, or key skew |
| Queues grow despite low CPU | I/O waits, connection pools, locks, source/sink quotas |
| Burst ends yet backlog never drains | Recovery capacity does not exceed normal arrival |
| p99 spikes sharply during spikes | Queue wait, GC pauses, retries, autoscaling lag |
| Memory grows after every burst | Undrained queues, retained tasks, uncleaned state/caches |
| Adding workers yields zero throughput gain | Downstream bottleneck, hot keys, quotas, or contention |
| Slow recovery after restart | Checkpointing/restore, replay, state size, or source re-reads |
| Duplicates after recovery | At-least-once retries, sink commits, and idempotency |
| Generator misses target rate | Generator CPU/network/connection bottleneck |
| Soak test degrades steadily | Leaks, state growth, connection/timer/queue retention |

Corroborate with multiple signals simultaneously. For instance, growing backlogs alongside pool waits and sink latency point far more clearly to a sink bottleneck than CPU utilization alone.

## 25. Dataflow Load Testing Workflow

1. **Define SLOs:** throughput, p95/p99, freshness, backlogs, recovery, and correctness.
2. **Model workloads:** payloads, keys, windows, external calls, and burst shapes.
3. **Select load model:** open-loop, closed-loop, or hybrid.
4. **Verify generator:** confirm it hits actual arrival targets.
5. **Run warm-up:** separate JIT, caches, and autoscaling from steady state.
6. **Run steady-state:** hold load long enough and confirm bounded queues.
7. **Run step/burst:** scale load via reproducible profiles.
8. **Measure backlogs:** at sources, operator queues, in-flight, and sinks.
9. **Run recovery:** return arrivals to normal or restore dependencies.
10. **Measure drain:** track time until backlogs and freshness return to baseline.
11. **Run soak/failure:** check leaks, restarts, retries, and checkpoints.
12. **Reconcile data:** missing records, duplicates, ordering, and side effects.
13. **Analyze bottlenecks:** CPU, I/O, memory, GC, queues, or downstream.
14. **Change one factor:** re-run on the same workload.
15. **Report:** document actual rates, latency distributions, recovery, and limits.

## 26. Practice Exercise: Measuring Bursts and Recovery

An order-event pipeline:
- Steady arrival rate: 4,000 events/s.
- Burst arrival rate: 10,000 events/s for 30 seconds.
- Measured processing capacity: 6,000 events/s during burst.
- Post-burst capacity can reach 8,000 events/s.
- Each event retains an average of 2 KB in backlog.
- SLO requires p99 under 500 ms at steady state and backlog drain within 60 seconds.

Answer:

1. How much backlog accumulates during the burst?
2. Approximately how much backlog memory is needed, excluding overhead?
3. What is the post-burst drain rate when traffic returns to 4,000 events/s?
4. What is the theoretical drain time?
5. What happens if post-burst capacity is only 4,000 events/s?
6. How should queue capacity be sized against peak backlog and memory budgets?
7. Should open-loop or closed-loop be used to model independent producers?
8. Which metrics capture autoscaling delay?
9. How do you verify p99 recovered after backlogs return to baseline?
10. How do you verify no events were lost or duplicated post-recovery?

<details>
<summary>Suggested Solution</summary>

Approximate backlog growth:

\[
(10,000 - 6,000) \times 30 = 120,000 \text{ events}
\]

Approximate payload memory:

\[
120,000 \times 2 \text{ KB} \approx 240 \text{ MB}
\]

This excludes object overhead, queue nodes, serialization buffers, and metadata. When traffic drops to 4,000 events/s and capacity is 8,000 events/s, drain rate is 4,000 events/s; theoretical drain time is 30 seconds. If capacity only equals the 4,000 events/s arrival rate, the backlog never drains.

Use open-loop to keep arrival rate independent of response times. Measure worker readiness timestamps, actual throughput increases, when backlogs start shrinking, and when event age and p99 return within SLO. Reconcile event IDs/sequences, sink commits, and idempotency to catch missing or duplicate events after retries or restarts. Size queue capacity against real memory budgets, not payload size alone.

</details>

### Self-Check Questions

1. **What do steady-state tests prove?** Whether the system sustains SLOs at target load over the measurement window.
2. **What do burst tests check?** Spike absorption, backpressure, queues, and reject/drop policies.
3. **What do recovery tests measure?** Time for backlogs, freshness, latency, and resources to return to baseline.
4. **When do backlogs grow?** Whenever arrival rate exceeds completion rate.
5. **When do backlogs drain?** Whenever completion capacity exceeds ongoing incoming traffic.
6. **How do open-loop and closed-loop differ?** Open-loop follows an independent arrival schedule; closed-loop waits on responses and self-throttles.
7. **What is coordinated omission?** Benchmarks missing requests that should have been sent while the system was stalled.
8. **Why is warm-up required?** JIT, caches, connections, and autoscaling may still be stabilizing at startup.
9. **Are unbounded queues a solution for bursts?** No; they turn overload into unbounded memory growth.
10. **Why reconcile data after recovery?** Aggregate throughput/counters cannot prove zero lost or duplicated events.

## 27. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Steady-state** | Stable load condition with bounded queues and resources |
| **Burst/spike** | Short-term surge in load |
| **Soak test** | Sustained load test uncovering leaks and degradation |
| **Recovery test** | Verifying return to SLO-compliant state after bursts/failures |
| **Arrival rate** | Rate of incoming events |
| **Completion rate** | Rate of completed events |
| **Backlog** | Arrived events not yet completed |
| **Drain rate** | Spare capacity reducing backlogs |
| **Open-loop** | Load generator emitting on schedule independent of responses |
| **Closed-loop** | Load generator pacing sends by responses/concurrency |
| **Coordinated omission** | Latency bias from generators slowing down when systems stall |
| **Warm-up** | Stabilization phase for JIT, caches, and runtime |
| **Autoscaling delay** | Delay from scaling trigger until new capacity is ready |
| **Admission control** | Bounding work admitted into the graph |
| **Backpressure** | Throttling upstream based on downstream capacity |
| **Freshness** | Currency of outputs relative to event time/arrival |
| **Completeness** | Extent to which output data is complete |

## 28. Conclusion

Dataflow performance testing must cover steady-state, burst, soak, and recovery phases. Steady-state proves whether SLOs hold; bursts reveal how queues and backpressure react; recovery verifies whether backlogs and event age return to baseline. Arrival rate, completion rate, queue depth, latency distributions, and resources must be measured together.

Compute backlogs from arrivals exceeding capacity, and drain times from spare capacity remaining while serving ongoing normal traffic. Use representative workloads, monitored load generators, dedicated warm-ups, and open-loop generation when modeling independent producers. Finally, reconcile data after retries/restarts and declare recovery complete only when freshness, correctness, latency, and resources all return within SLO.