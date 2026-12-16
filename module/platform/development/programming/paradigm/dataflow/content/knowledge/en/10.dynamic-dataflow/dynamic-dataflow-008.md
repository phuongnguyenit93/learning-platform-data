# Impact on Schedule Analysis and Buffer Bounds

## 1. Why Does Dynamic Dataflow Make Scheduling Harder?

In **DATAFLOW_PROGRAMMING**, a program is modeled as tasks and data dependencies. A task executes only when its required inputs are ready. In static dataflow such as Synchronous Dataflow (SDF), the token count per firing can be determined ahead of time; this makes it possible to compute repetition vectors, build periodic schedules, and analyze buffer usage.

In **dynamic dataflow**, the number of tasks, selected branches, or emitted token counts can depend on runtime data values and state. For example, an image pipeline may skip recognition if image quality is poor; an event filter may emit 0 or 1 record per input; a task calling an external service may create the next step only after receiving the response. Consequently, the concrete execution schedule emerges incrementally while the system runs.

This directly affects two operational concerns:

- **Schedule analysis:** it is harder to determine beforehand exactly which tasks run, which execution orders are valid, and how long completion takes.
- **Buffer bounds:** the volume of waiting data between producer and consumer shifts with branches, arrival rates, processing times, and stream-join states.

```mermaid
flowchart LR
    S["Event source"] --> F["Filter"]
    F -->|"condition met"| A["Task A"]
    F -->|"not met"| D["Skip / record"]
    A --> J["Join / Sink"]
    D --> J
```

This lesson belongs to the **Dynamic Dataflow** chapter in the **DATAFLOW_PROGRAMMING** module. We examine what can still be predicted upfront, how schedulers choose ready tasks, how to compute backlog and choose capacity, and the risks when implementing with bounded queues, `CompletableFuture`, or Reactive Streams.

After this lesson, you will be able to:

- Explain why static periodic schedules usually fail to capture flows with branching and variable token rates.
- Distinguish data dependencies, firing conditions, and scheduler resource limits.
- Use the buffer occupancy equation to calculate queued tokens on an edge.
- Estimate time to buffer exhaustion when arrival rate exceeds service rate.
- Choose full-buffer handling: blocking, backpressure, spilling, rejecting, or dropping data.
- Identify deadlock, starvation, and unbounded memory growth in networks with cycles or joins.

## 2. How Does Dynamic Dataflow Change Scheduling?

In a fixed-topology graph, we know the nodes and edges upfront, yet not necessarily **which nodes will activate**. In a dynamically expanding graph, even subsequent nodes and edges appear only after a runtime result.

| Source of variation | Example | Scheduling impact |
|---|---|---|
| Conditional branching | `if (riskScore > threshold)` spawns verification task | Only a subset of paths execute |
| Variable output token count | `filter` emits 0 or 1 item; `flatMap` emits many | Downstream firing frequency varies |
| Data-dependent loops | Retry until success or limit reached | Firing count unknown prior to execution |
| I/O latency | Calling APIs, reading files, awaiting messages | Node readiness times fluctuate |
| Keyed joins | Waiting for matching data with the same `requestId` | Tasks may wait while state accumulates |
| Dynamic task creation | A node spawns child nodes after processing | Execution graph expands at runtime |

In SDF, if actor `A` always produces 2 tokens and `B` always consumes 3 tokens per firing, the balance equation `2qA = 3qB` gives the firing ratio. If `A` emits 0, 1, or 2 tokens depending on data, no single fixed repetition vector describes every run.

That **does not make all static analysis useless**. You can still analyze:

- Dependencies present across every branch.
- Loop or token bounds when specified by business rules.
- Maximum execution times per task type if reliable WCET exists.
- Fixed-rate subregions that can be pre-scheduled.
- Buffer upper bounds when inputs, bursts, and service rates are bounded.

What changes is that analysis yields **conditional schedules, ranges, or upper bounds**, rather than a single periodic schedule valid for every execution.

## 3. From Static Schedules to a Runtime Scheduler

A dynamic scheduler usually maintains a set of **ready** tasks. When new tokens or events arrive, the runtime updates dependency state; once an invocation has enough data and satisfies its firing condition, it enters a queue waiting for a worker.

```mermaid
flowchart TD
    E["Token / event arrives"] --> U["Update inbox and state"]
    U --> R{"Enough inputs & guard true?"}
    R -->|"No"| W["Wait for data / timer"]
    R -->|"Yes"| Q["Ready queue"]
    Q --> C{"Worker and capacity free?"}
    C -->|"No"| Q
    C -->|"Yes"| X["Execute task"]
    X --> O["Emit result / error"]
    O --> U
```

A common execution loop:

1. Receive token and identify `nodeId`, input port, correlation key, and invocation.
2. Place token into the appropriate inbox or state.
3. Evaluate firing rule: wait for all, wait for any, batch full, guard, or window closed.
4. Reserve tokens for one invocation so two workers do not consume the same token unintentionally.
5. Push invocation into the ready queue.
6. Scheduler picks tasks by priority and resource policies; worker executes.
7. Upon completion, emit output tokens, update state, and wake downstream invocations.

**Ready does not mean running.** A task may have sufficient data yet wait on workers, in-flight task caps, or downstream demand. Conversely, an idle worker does not make a task lacking tokens eligible to run.

### 3.1. Task selection policies

Schedulers can select invocations under several policies:

| Policy | Advantage | Risk/limitation |
|---|---|---|
| FIFO ready queue | Simple, easy to observe | Long tasks can inflate latency for short tasks behind them |
| Priority | Serves critical work promptly | Low-priority tasks may starve |
| Earliest deadline first | Suits tasks with deadlines | Requires reliable deadlines and remaining-time estimates |
| Work stealing | Balances load across workers | Adds overhead; completion order harder to predict |
| Fair scheduling by tenant/key | Prevents one source from monopolizing workers | Requires defining quotas and weights |

No single policy is universally optimal. Choose based on throughput, latency, fairness, deadline goals, and isolation across data sources.

### 3.2. Dynamic tasks and invocation identity

A node can activate repeatedly for many records. For instance, the same `CalculateRisk` node processes `requestId=R-1` and `requestId=R-2`. Readiness state, reserved tokens, and outputs must bind to an **invocation identity** so two requests' data never mix. An identifier might be `(nodeId, requestId, iteration)` or an equivalent key.

When a task spawns child tasks, the runtime must register the new dependencies before letting the final merge conclude completion. Otherwise, the sink may emit prematurely while a dynamic branch has not yet been created or counted among remaining work.

## 4. Limits of Static Schedule Analysis

In a fixed DAG with known node execution times, one can compute the *critical path* and a lower bound on completion time. In dynamic dataflow, paths and activation counts can depend on data, making actual duration vary per invocation.

### 4.1. Analyzing guaranteed segments vs. data-dependent segments

Suppose a pipeline processes a request:

```mermaid
flowchart LR
    A["Parse: 2 ms"] --> B["Validate: 1 ms"]
    B --> C{"Risk present?"}
    C -->|"No"| E["Publish: 2 ms"]
    C -->|"Yes"| D["Risk check: 8 ms"]
    D --> E
```

Without the risk step, sequential path execution takes roughly `2 + 1 + 2 = 5 ms`. With it, the path takes `2 + 1 + 8 + 2 = 13 ms`, excluding queueing, I/O, and overhead. If the risk branch has probability `p`, the simple expected time in this model is:

\[
E[T]=(1-p)\cdot5+p\cdot13\text{ ms}.
\]

At `p=0.1`, `E[T]=5.8 ms`. Yet **5.8 ms is an expected average under assumptions**, not a latency bound. If the system has a 10 ms deadline, the 13 ms branch still violates it even at 10% probability.

### 4.2. Levels of analysis

| Method | What it can answer | What it does not guarantee |
|---|---|---|
| Static schedule for subregions | Valid ordering and token counts in fixed-rate regions | Behavior of dynamic branches outside that region |
| Worst-case execution time (WCET) | Task processing bound under hardware/env assumptions | Queue wait times or external service delays unless bounded |
| Branch/loop bounds | Maximum branches or iterations | Useful bounds if inputs are unbounded |
| Per-path critical path | Compute latency bound of a chosen path | Queueing delays and resource contention |
| Profiling/percentiles | Observed latency distribution under test load | Hard real-time guarantees for all inputs |

To obtain worst-case bounds, bound inputs, loop counts, spawned branches, execution times, service latencies, and schedulability. If loops can run indefinitely or sources can emit unboundedly, neither a finite schedule nor a finite buffer can be proven from the diagram alone.

### 4.3. Hybrid analysis

A practical strategy divides the graph into **static regions** and **dynamic decision points**. Static regions can be pre-optimized; at branching points, the runtime selects the next region and resumes an appropriate schedule. For example, an image-decoding pipeline may have fixed steps, while an OCR branch runs only when metadata indicates text is present.

Hybrid analysis retains part of SDF/static scheduling's benefits without assuming every workload follows the same path.

## 5. Buffer Occupancy Equation

To analyze buffer bounds, consider an edge with a producer and a consumer. Let:

- \(B(t)\): number of tokens waiting in the buffer at time `t`;
- \(B(0)\): initial token count;
- \(A(t)\): total tokens written by the producer up to time `t`;
- \(D(t)\): total tokens read by the consumer up to time `t`.

Assuming no dropped tokens and each write/read counted once:

\[
B(t)=B(0)+A(t)-D(t).
\]

For a finite buffer of capacity \(K\), valid states must satisfy:

\[
0\le B(t)\le K.
\]

When `B(t)=K`, subsequent behavior depends on the queue contract: the producer blocks, the write fails, a token is dropped, or data spills to another store. There is no single default across all runtimes.

### 5.1. Average-rate example

Suppose a producer emits at average rate \(\lambda=1,200\) tokens/second, a consumer processes \(\mu=1,000\) tokens/second, and the buffer starts empty. Over a steady interval where rates remain constant:

\[
\frac{dB}{dt}\approx\lambda-\mu=200\text{ tokens/second}.
\]

If capacity is 5,000 tokens, approximate time until the buffer fills:

\[
t_{full}=\frac{5,000}{1,200-1,000}=25\text{ seconds}.
\]

This is an average-rate estimate ignoring bursts, scheduling jitter, and consumer pauses. If the producer speeds up or the consumer stalls longer, the buffer fills sooner.

| Time | Tokens written | Tokens read | Estimated backlog |
|---:|---:|---:|---:|
| 0 s | 0 | 0 | 0 |
| 5 s | 6,000 | 5,000 | 1,000 |
| 10 s | 12,000 | 10,000 | 2,000 |
| 25 s | 30,000 | 25,000 | 5,000 (full) |

### 5.2. When the consumer is faster than the producer

If \(\lambda<\mu\) over the long run, backlog tends to shrink after bursts. That does not mean an arbitrarily small capacity is safe: a producer can emit a large burst over a short interval before the consumer catches up. Analyze **instantaneous rates and bursts**, not merely long-term averages.

If \(\lambda=\mu\), backlog may stay steady under uniform rates yet lacks headroom to absorb bursts or pauses. Production systems generally need headroom and input load limits.

## 6. Calculating Capacity Given Burst and Service Bounds

With explicit input bounds, buffers can be sized more rigorously. Suppose arrivals in any interval \(\tau\) are bounded by:

\[
\alpha(\tau)=\sigma+\rho\tau,
\]

where \(\sigma\) is maximum burst and \(\rho\) is long-term arrival rate. Suppose the consumer offers a rate-latency service guarantee:

\[
\beta(\tau)=R\max(0,\tau-T),
\]

where `R` is service rate after initial delay `T`. For a simple single-queue model with \(R\ge\rho\), a standard fluid backlog bound is:

\[
B_{max}\le\sigma+\rho T.
\]

Example: maximum burst 400 tokens, arrival rate 800 tokens/second, consumer guarantees at least 1,200 tokens/second after a 0.25-second delay:

\[
B_{max}\le400+800\cdot0.25=600\text{ tokens}.
\]

Thus capacity needs at least 600 tokens under this idealized model; in practice add margin for packetization, execution jitter, and overhead. This formula **holds only when the assumed arrival/service bounds are genuinely enforced**; measured averages cannot be treated as hard bounds.

Without a burst limit or minimum service guarantee, no finite buffer can be proven always sufficient. Admission control, source throttling, backpressure, spilling, or overflow policies are required.

## 7. Finite Buffers Alter Execution Behavior

An ideal KPN has unbounded channels, so writers never block on a full queue. Real machines have finite RAM; bounded queues frequently alter when producers can continue executing.

| Full-buffer policy | Behavior | Data and scheduling impact |
|---|---|---|
| **Block** | Producer waits until space frees | Creates backpressure; can slow the whole upstream |
| **Reject / fail** | Write returns error or rejects token | Task must retry or propagate error; results may change if skipped |
| **Drop newest** | Discard incoming token | Keeps older data, loses newest data |
| **Drop oldest** | Discard oldest token | Favors recent data; unsuitable if full history is needed |
| **Latest/coalesce** | Merge updates into the latest state | Suits state telemetry; unsuitable for per-event audit logs |
| **Spill-to-disk** | Offload backlog outside RAM | Increases capacity at the cost of I/O, latency, and retention management |

Select the policy based on data semantics. For financial transactions, dropping tokens is usually unacceptable. For millisecond temperature telemetry, retaining the latest value may be preferable to keeping every sample if business rules permit.

### 7.1. Backpressure

Backpressure lets downstream report receiving capacity so upstream throttles emission. In Reactive Streams, a `Subscriber` requests elements via `Subscription.request(n)`; the publisher must respect demand per protocol. When buffers or in-flight tasks hit limits, the system slows or pauses emission.

Backpressure bounds in-flight pipeline data, yet does not solve everything:

- It does not automatically make a slow consumer faster.
- It does not automatically bound state a keyed join holds while awaiting counterparts.
- It does not guarantee deadlock freedom when cyclic dependencies meet finite buffers.
- It cannot replace policies when external sources cannot be slowed, such as continuous-emitting devices.

If a source cannot stop, choose explicit behavior: durable storage, dropping/sampling, rate-limiting at the edge, or rejecting inputs. Backpressure works only when throttling signals reach whatever controls the emission rate.

## 8. Buffers in Joins, Fan-Out, and Multi-Branch Graphs

A simple edge has one producer and one consumer. In real networks, joins and fan-out introduce extra state that must enter memory budgets.

### 8.1. Joins retain data awaiting counterparts

Suppose branch A emits `TaxResult(orderId)` and branch B emits `ShippingResult(orderId)`. If A runs faster than B, the runtime must buffer A's result by key until B delivers its counterpart. State volume depends on:

- number of open keys;
- average/maximum records per key;
- wait duration for counterparts;
- cardinality (1:1, 1:N, or N:M);
- payload and metadata size.

If one branch never delivers a counterpart, state can grow indefinitely. Use windows, TTLs, timeouts, or per-key pending caps. However, a TTL shorter than valid latency can prematurely discard late arrivals.

### 8.2. Fan-out and slow branches

When a token broadcasts to two branches, each branch can develop its own backlog. A fast branch drains steadily while a slow branch accumulates data. If data is copied, memory scales with branch count; if immutable references are shared, payload cost drops yet metadata and reference lifetimes remain.

A `broadcast` policy must specify what happens when one branch falls behind: block all branches, drop for that branch only, buffer separately, or cancel its subscription. No single choice fits every pipeline.

### 8.3. Total pipeline memory

Memory estimation must include queues, state, running tasks, and temporary data:

\[
M_{total}\approx\sum_e K_e\cdot S_e + M_{state}+M_{inflight}+M_{overhead},
\]

where `K_e` is max tokens on edge `e` and `S_e` is average or upper-bound size per token. This is a capacity estimate; object headers, allocator fragmentation, serialization copies, batches, and indexes can push actual consumption higher.

## 9. Deadlock and Starvation with Finite Buffers

In cyclic networks, blocking writes on full queues can create wait cycles. For example:

```mermaid
flowchart LR
    A["Process A"] -->|"buffer AB full"| B["Process B"]
    B -->|"buffer BA full"| A
```

If A must write to `AB` while `AB` is full, and B must write to `BA` while `BA` is full, both may wait forever because neither executes a read to free space. This is deadlock due to **finite buffers and read/write ordering**. Ideal KPNs with unbounded channels avoid this write-blocking deadlock, though they can still deadlock from missing input tokens.

| Issue | Symptom | Analysis approach |
|---|---|---|
| Token-starvation deadlock | All involved processes wait on reads; none can emit needed tokens | Check initial tokens and dependency cycles |
| Full-buffer deadlock | Processes wait to write to full buffers in a cycle | Check capacities, operation order, and drain paths |
| Starvation | A ready task waits long without scheduler selection | Check priorities, fairness, and quotas |
| Executor starvation | All workers block; tasks that drain buffers have no worker to run | Avoid blocking on the same pool or reserve workers for consumers |
| Resource exhaustion | Queues/state/tasks grow until RAM or threads run out | Set quotas, admission control, and alerts |

A real-world pitfall is sharing one fixed thread pool across producers and consumers. If every worker running producers blocks on `put()` because the queue is full, consumers needing a worker from that same pool cannot run to drain tokens. The system deadlocks even though the graph has a consumer. Use separate executors, async/non-blocking handoffs, or enough workers so drain paths always have execution capacity.

## 10. Java Example: Dynamic Pipeline with Bounded Queues

The Java 17 example below has three stages:

1. Producer emits numbers 1 through 12.
2. Filter forwards only even numbers downstream, so each input yields 0 or 1 output.
3. Sink groups every 3 even numbers into a batch.

Both queues have bounded capacity. When full, `put()` blocks the producer until the consumer drains space. This is a simple demonstration of **dynamic scheduling and backpressure via blocking queues**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class DynamicBufferDemo {
    private static final int END = -1; // Input data consists only of positive integers.

    static void produce(BlockingQueue<Integer> raw) throws InterruptedException {
        for (int value = 1; value <= 12; value++) {
            raw.put(value);
        }
        raw.put(END);
    }

    static void filterEven(BlockingQueue<Integer> raw,
                           BlockingQueue<Integer> filtered)
            throws InterruptedException {
        while (true) {
            int value = raw.take();
            if (value == END) {
                filtered.put(END);
                return;
            }
            if (value % 2 == 0) {
                filtered.put(value);
            }
        }
    }

    static void consumeBatches(BlockingQueue<Integer> filtered)
            throws InterruptedException {
        List<Integer> batch = new ArrayList<>(3);
        while (true) {
            int value = filtered.take();
            if (value == END) {
                if (!batch.isEmpty()) {
                    System.out.println("Final partial batch: " + batch);
                }
                return;
            }
            batch.add(value);
            if (batch.size() == 3) {
                System.out.println("Batch: " + batch);
                batch.clear();
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> raw = new ArrayBlockingQueue<>(4);
        BlockingQueue<Integer> filtered = new ArrayBlockingQueue<>(3);

        Thread producer = new Thread(() -> runStage(() -> produce(raw)));
        Thread filter = new Thread(() -> runStage(() -> filterEven(raw, filtered)));
        Thread sink = new Thread(() -> runStage(() -> consumeBatches(filtered)));

        producer.start();
        filter.start();
        sink.start();

        producer.join();
        filter.join();
        sink.join();
    }

    @FunctionalInterface
    interface InterruptibleStage {
        void run() throws InterruptedException;
    }

    static void runStage(InterruptibleStage stage) {
        try {
            stage.run();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
}
```

Save as `DynamicBufferDemo.java`, then run:

```bash
javac DynamicBufferDemo.java
java DynamicBufferDemo
```

Expected output:

```text
Batch: [2, 4, 6]
Batch: [8, 10, 12]
```

Meaning of the example:

- Producer emits 12 data tokens.
- Filter emits only 6 tokens, so output token count depends on input values.
- Sink consumes in batches of 3 tokens; with this data it runs twice.
- `raw` holds at most 4 tokens; `filtered` holds at most 3 tokens.
- `put()` applies backpressure by blocking when full; `take()` waits when empty.
- `END` is a sentinel termination token outside the positive integer domain; real system contracts must define explicit termination signals.

This is an illustrative demo, not a complete production implementation: cross-thread error handling, pipeline cancellation, timeouts, and failure recovery must be added. In Reactive Streams, demand is normally propagated via `request(n)` instead of blocking threads on `put()`.

## 11. Workflow for Choosing and Verifying Buffer Bounds

When designing a dynamic pipeline, follow these steps:

1. **Define buffer units:** tokens, records, bytes, or batches. If token sizes vary, counting tokens alone is insufficient.
2. **Measure/bound arrival rates:** determine average rate, peak burst, and source limits.
3. **Measure/bound service rates:** include processing time, I/O latency, scheduler overhead, and worker scaling capability.
4. **Model branches:** which branches spawn extra tasks, which filter items out, max loop counts, and join cardinality.
5. **Compute per-edge backlog:** use traces, arrival/service bound models, or workload simulation to find peak occupancy.
6. **Add state and in-flight data:** include join state, batches, data held by workers, and network buffers.
7. **Select full-buffer behavior:** block/backpressure, spill, reject, drop, or coalesce according to business semantics.
8. **Check deadlock/liveness:** especially with cycles, multiple outputs, and shared executors.
9. **Configure alerts and load tests:** test bursts, stalled consumers, source errors, and restarts.

### 11.1. Metrics to monitor

| Metric | Meaning | Warning signs |
|---|---|---|
| Queue depth | Waiting tokens | Rising steadily or hitting capacity |
| Queue bytes | Actual memory used | Large tokens exceeding memory budget |
| Oldest item age | Age of oldest queued token | Latency climbing while throughput looks steady |
| Arrival/service rate | Producer and consumer rates | Arrival persistently exceeds service |
| Blocked time | Time spent waiting on `put`, `take`, or demand | Producer blocked for long spells or consumer starved |
| In-flight tasks | Accepted but unfinished tasks | Unbounded growth, overloaded executor |
| Join state size | Keys/records awaiting counterparts | Unclosed keys or ineffective TTLs |
| Drop/reject/spill count | Discarded, rejected, or offloaded data | Exceeding business thresholds |

Low queue depth does not always mean a healthy system: a consumer might be stuck on one very slow task holding a large payload outside the queue. Monitor item age, in-flight tasks, and processing times as well.

## 12. Practice Exercises

**Exercise 1 — Time to buffer saturation.** A producer emits an average of 900 tokens/second and a consumer processes 750 tokens/second. The buffer currently holds 300 tokens with a capacity of 3,000 tokens. Assuming rates hold steady, how long until the buffer is full?

**Exercise 2 — Dynamic branch analysis.** A pipeline receives 10,000 events/second. 20% take an additional verification branch; each event in that branch spawns an average of 3 subtasks. Compute the subtask creation rate. Why is using only input event rate insufficient for sizing the subtask queue?

**Exercise 3 — Burst backlog calculation.** A source has a maximum burst of 250 tokens and a long-term rate of 500 tokens/second. The consumer guarantees 800 tokens/second after an initial 0.2-second delay. Under the arrival/service bound model in this lesson, what is the backlog bound in tokens?

**Exercise 4 — Selecting an overflow policy.** Consider a payment transaction pipeline and a latest-temperature telemetry pipeline. For each system, evaluate block/backpressure, spill-to-disk, drop-oldest, and coalesce; explain which choices are acceptable from a business standpoint.

**Exercise 5 — Distinguishing deadlocks.** Two actors A and B share finite queues in a cycle. A blocks writing to full queue AB; B blocks writing to full queue BA. Why is this deadlock different from both actors waiting to read from two empty queues?

**Exercise 6 — Schedule analysis.** A request has a 5 ms fast branch and a 30 ms slow branch; the sink requires both results. If the two branches run in parallel, what is the minimum compute time before the sink? If the scheduler has only one worker, what is the sequential bound (ignoring overhead)?

### Reference Answers

- **Exercise 1:** Backlog growth rate is `900 - 750 = 150` tokens/second. Remaining space is `3,000 - 300 = 2,700` tokens; time to fill is approximately `2,700 / 150 = 18 seconds`.
- **Exercise 2:** `10,000 × 0.2 × 3 = 6,000` subtasks/second. Bursts, per-task completion time, worker count, and downstream capacity must be considered; task rate can differ substantially from raw input event rate.
- **Exercise 3:** `Bmax ≤ σ + ρT = 250 + 500 × 0.2 = 350` tokens, under the stated arrival/service bound assumptions.
- **Exercise 4:** Payment transactions normally require zero data loss, favoring backpressure, durable persistence, or controlled rejection; dropping/coalescing is usually unacceptable. Latest-state telemetry can coalesce or drop-oldest if business rules need only the current reading; explicitly document lost history.
- **Exercise 5:** Full-buffer deadlock occurs when each actor cannot write because its output queue is full; token-starvation deadlock occurs when actors wait to read empty queues. Causes and fixes differ: increasing/adjusting capacity and write ordering versus injecting initial tokens or fixing dependencies.
- **Exercise 6:** With two workers, both branches run in parallel so the sink starts earliest after `max(5,30)=30 ms`. With one worker, branches run sequentially, taking roughly `5+30=35 ms`, excluding orchestration overhead.

## 13. Summary

Dynamic dataflow makes execution schedules and emitted token counts depend on data, selected branches, loops, and runtime latency. Consequently, a single fixed periodic schedule rarely captures every execution; the scheduler must update ready tasks and choose invocations based on dependencies, resources, and priority policies. Analysis remains feasible on static subregions, bounded loop counts, task durations, and proven load bounds.

Buffer bounds must rely on the occupancy equation \(B(t)=B(0)+A(t)-D(t)\), arrival/service rates, bursts, wait times, and join/fan-out state volume. Finite queues bound memory yet can introduce backpressure, blocking, data loss, or deadlock depending on policy. When building in **DATAFLOW_PROGRAMMING**, explicitly define full-buffer behavior, ensure drain paths remain schedulable, monitor backlog and in-flight counts, and load-test overload scenarios to keep the pipeline correct and live.
