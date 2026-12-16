# Impact of Replacing Unbounded Channels with Finite Queues

## Lesson Objectives

**Kahn Process Networks (KPN)** model a program as concurrent processes communicating via ordered FIFO channels. In the classical KPN model, a read operation waits when the channel has no tokens yet, whereas a write operation never blocks on channel capacity because channels are assumed to be **unbounded**.

Real implementations must always manage memory. A common choice is replacing unbounded channels with **bounded queues**. This change caps RAM usage and creates backpressure, but it can also alter the network's ability to make progress: processes may block on writes, deadlocks may emerge, or throughput may drop.

After this lesson, learners will be able to:

- Describe FIFO channel read/write semantics in KPN and the role of the unbounded assumption.
- Distinguish the effects of **blocking writes**, **rejected writes**, **dropping**, and **overwriting** when a queue is full.
- Analyze why bounded queues can cause deadlocks in cyclic networks.
- Calculate occupancy from produced/consumed token counts and determine required capacity for a known schedule.
- Understand the relationship among bounded queues, backpressure, fairness, thread starvation, and throughput.
- Select appropriate queue policies, monitor backlogs, and test progress capability.
- Implement finite channels with Java `BlockingQueue` and recognize differences from theoretical KPN semantics.

## 1. KPN and Unbounded FIFO Channel Semantics

A KPN network consists of **processes** and **channels** connecting one process's output to another process's input:

~~~mermaid
flowchart LR
    S["Process P1<br/>Source"] -->|"FIFO channel"| T["Process P2<br/>Transform"]
    T -->|"FIFO channel"| K["Process P3<br/>Sink"]
~~~

A KPN process is typically modeled as a sequential program that can read tokens from input channels, compute, and write tokens to output channels. Different processes can execute concurrently.

Two basic channel operations:

- **Read:** removes the first token from the FIFO. If the channel is empty, the process blocks until a token arrives.
- **Write:** appends a token to the tail of the FIFO. In classical KPN, this operation does not wait for capacity because channels are unbounded.

Example:

~~~text
P1: read input -> transform -> write output
P2: read output -> aggregate -> write result
~~~

P1 can write many consecutive tokens to the channel even when P2 has not caught up reading. FIFO preserves token order; P2 retrieves them in write order.

### Key Assumptions

Classical KPN semantics typically rest on these assumptions:

1. Each process behaves deterministically on identical input sequences.
2. Inter-process communication occurs via FIFO channels without off-model shared state.
3. Reads block when tokens are absent.
4. Writes never block due to channel capacity.
5. Each channel preserves token order.

Under appropriate assumptions, KPN exhibits **determinacy**: interleaving order between processes may differ, yet the network's resulting token sequences remain the same. Fast or slow processes can change when tokens appear and channel backlog levels, without arbitrarily changing program-determined token values or order.

> **Unbounded is a semantic assumption, not a requirement for computers to have infinite RAM.** It means write operations are not rejected or delayed by capacity limits. A real KPN runtime still has to manage memory, intermediate storage, or application domain bounds.

## 2. What Changes When Using a Bounded Queue?

With a finite queue of capacity `C`, the number of tokens currently in the queue (occupancy) cannot exceed `C`. When the queue is full, the runtime must enforce a specific policy.

| Behavior When Full | What Does the Writing Process Experience? | Impact on Data and Progress |
|---|---|---|
| **Blocking write** | Waits until space becomes available | Preserves tokens and order, but can block the process and cause deadlock |
| **Reject / try-write** | Receives a "could not write" result | Process must retry, wait, route to error, or handle per policy |
| **Drop newest** | New token is discarded | Loses new data; output sequence differs from KPN |
| **Drop oldest** | Old token is evicted to make room | Loses unprocessed data; can break business ordering |
| **Overwrite latest** | Old value is replaced | Fits some "latest value" states, unsuitable for all event streams |
| **Spill to disk/broker** | Data moves to another storage tier | Reduces RAM pressure, adds I/O, latency, and recovery contracts |

A **bounded blocking queue** is closest to KPN if you want to preserve every token: when full, the producer waits until the consumer reads. However, it adds a resource dependency: the producer only proceeds when a slot is free. Unbounded KPN lacks this dependency.

### What Do Finite Queues Change?

- **Token values:** if you only block without dropping/overwriting, processes can still emit the same token sequences as KPN if they eventually run to completion.
- **Token order:** FIFO still preserves order within a single channel; multiple channels do not get automatic global ordering.
- **Execution timing:** producers can be paused by full queues.
- **Progress capability (liveness):** a network that could progress with unbounded channels may deadlock when writes block.
- **Throughput and latency:** producer speed is throttled to consumer speed and buffer size.
- **Result determinism:** if you only block, preserve tokens, and the network finishes, data sequences can stay the same; however, bounded queues can stall a schedule. Dropping, overwriting, timeouts, or timing-dependent branches can alter results.

Thus, replacing unbounded queues with finite queues **is not merely swapping a storage structure**. It introduces a new coordination rule into the network.

## 3. Occupancy and Capacity Conditions

On a FIFO channel `e`, the token count after a firing sequence is:

~~~text
occupancy_e(t)
  = initial_e
  + produced_e(0..t)
  - consumed_e(0..t)
~~~

Where:

- `initial_e`: tokens already on the channel at startup.
- `produced_e(0..t)`: total tokens written to the channel up to time `t`.
- `consumed_e(0..t)`: total tokens read from the channel up to time `t`.

With a finite queue of capacity `C`, every instant must satisfy:

\[
0 \leq occupancy_e(t) \leq C
\]

Given a specific execution schedule, the minimum capacity for that channel under that schedule is:

\[
C_{\min} = \max_t occupancy_e(t)
\]

This is the **peak occupancy of that specific schedule**. If the runtime is allowed to pick different schedules, you must examine all permitted schedules or constrain the scheduler to guarantee capacity.

### Example: Producer Temporarily Faster Than Consumer

Suppose the queue is initially empty:

| Time | Event | Occupancy |
|---:|---|---:|
| 0 | Start | 0 |
| 1 | Producer writes A | 1 |
| 2 | Producer writes B | 2 |
| 3 | Producer writes C | 3 |
| 4 | Consumer reads A | 2 |
| 5 | Producer writes D | 3 |
| 6 | Consumer reads B | 2 |

This schedule needs at least 3 slots if you do not want the producer to block when writing C. With capacity 2, the producer will have to wait for the consumer to read a token before continuing.

### Long-Term Rate Balance Does Not Guarantee a Small Buffer

Suppose a producer emits 100 tokens/second on average and a consumer processes 100 tokens/second on average. That only means average rates balance; if the producer emits a 1,000-token burst in one second while the consumer processes steadily, the queue still needs room for the burst or must backpressure the producer.

If the long-term production rate exceeds the consumption rate:

\[
\lambda_{\text{producer}} > \mu_{\text{consumer}}
\]

then the backlog will grow over time without throttling, dropping, or scaling consumer capacity. **No fixed finite capacity can solve a sustained rate mismatch** while keeping all tokens and without throttling the source.

## 4. Deadlock from Bounded Writes in Cyclic Networks

This is the most critical risk when changing KPN semantics. In unbounded KPN, writes never wait on empty or full queues. With bounded queues, a process can block on a write before executing its subsequent read.

### Two-Process Cycle Example

Consider two processes and two FIFO channels:

~~~mermaid
flowchart LR
    P1["P1"] -->|"q12"| P2["P2"]
    P2 -->|"q21"| P1
~~~

Their programs:

~~~text
P1:
  write(q12, x)
  read(q21)
  repeat

P2:
  write(q21, y)
  read(q12)
  repeat
~~~

Suppose initially each channel holds one token and each channel's capacity is 1:

~~~text
q12 = [initial-12]    capacity = 1
q21 = [initial-21]    capacity = 1
~~~

With **bounded blocking queues**, both processes begin with a write:

1. P1 wants to write `x` to `q12`, but `q12` is already full, so P1 waits.
2. P2 wants to write `y` to `q21`, but `q21` is already full, so P2 waits.
3. P1 only reads `q21` after writing `x` finishes; P2 only reads `q12` after writing `y` finishes.
4. Neither process can reach its read to free a slot.

**Result: deadlock.**

| Process | Waiting On | Who Can Unblock It? |
|---|---|---|
| P1 | Free slot in `q12` | P2 must read `q12` |
| P2 | Free slot in `q21` | P1 must read `q21` |

Both wait conditions depend circularly on each other. No schedule can make progress once both processes have blocked on writes.

In **unbounded KPN**, P1 and P2 can both write new tokens and then read the older tokens from the channels. Writes are not blocked by capacity, so the deadlock above never appears.

### What Allows the Loop to Run?

You can change one of the following conditions:

- Increase capacity enough for required writes to complete before processes need to read.
- Reverse operation order so processes read tokens before writing new tokens, if that preserves application semantics.
- Design a cycle-aware and slot-aware scheduler/handshake.
- Use intermediate storage or non-blocking write mechanisms with explicit handling contracts.

In this example, if capacity is 2 for each channel, each process can write one more token and then execute its read. However, **capacity 2 only solves this specific state and operation sequence**; it does not prove arbitrary KPN networks are safe with capacity 2.

### Initial Tokens and Queue Capacity Are Two Different Concepts

An initial token is data already present on a channel before processes run; it can kickstart a feedback loop. Capacity is the limit on total tokens a channel can hold, including unconsumed initial tokens.

Do not confuse "adding initial tokens" with "increasing capacity": adding initial tokens may help a process read data earlier, yet it can also fill a queue right at startup and block the very first write.

## 5. Blocking Writes and Thread Starvation

In multithreaded runtimes, bounded queues also interact with executors. A process blocked on a write may hold onto a worker thread while waiting for a consumer.

A dangerous example:

1. An executor has 2 workers.
2. Two producer tasks run on both workers.
3. Both producers block in `put()` because queues are full.
4. Consumer tasks sit in the same executor's queue with no free worker to run them.

Queues could be drained if consumers ran, yet consumers are never given threads. This is a **thread starvation deadlock**, distinct from data-cycle deadlock yet capable of causing similar consequences.

Design approaches:

- Separate executors for blocking I/O/queue tasks and CPU-processing tasks.
- Limit concurrent producers and ensure consumers always have resources.
- Use async signals/credits instead of holding worker threads while waiting for slots.
- In modern Java, virtual threads can reduce thread-holding costs during blocking, yet **do not solve logical deadlocks** when all processes wait on each other.
- Monitor active workers, executor queues, block times, and queue occupancy together.

## 6. Bounded Queues and Backpressure

**Backpressure** is a mechanism that propagates information about data-acceptance capacity from downstream back to upstream so the source adjusts its emission rate. A bounded queue creates a physical limit; when full, the producer must block, wait for credits, or apply another policy.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Bounded FIFO<br/>capacity C"]
    Q --> C["Consumer"]
    C -.->|"demand / credit"| P
~~~

Three related yet non-identical concepts:

- **Bounded queue:** limits the number of items or bytes that can be stored.
- **Blocking write:** producer blocks when the queue is full.
- **Backpressure:** a protocol/mechanism coordinating upstream and downstream speeds; it may use bounded queues, demand, credits, or other control signals.

A finite queue with `put()` can create implicit backpressure via blocking. Yet if the producer runs on a thread that must not block, an explicit async mechanism is needed. Conversely, Reactive Streams' `request(n)` is item-count demand; it does not automatically ensure every internal buffer, retry queue, and external sink has a byte bound.

### When to Use Which Policy?

| Policy | Suitable When | Risks |
|---|---|---|
| Block producer | Every token matters and upstream can wait | Deadlock/starvation, latency propagation upstream |
| Async demand/credit | Want throttling without holding blocked threads | Needs proper demand and cancellation management |
| Drop newest | New data is less critical under overload | Loss of recent events |
| Drop oldest | Only latest state matters | Loss of unprocessed history |
| Spill-to-disk/broker | Need to absorb large bursts while retaining data | I/O, cost, retention management |
| Reject with error channel | Caller can handle write failures | Needs retry/routing; must not silently discard |

The policy must match **data semantics**. For example, drop-oldest may be acceptable for "latest value" temperature telemetry, yet unsuitable for payment transactions requiring full reconciliation of every event.

## 7. Choosing Capacity and Analyzing Backlogs

### Capacity by Execution Schedule

If token production/consumption counts at each step of a schedule are known:

~~~text
q(t) = q(0) + cumulativeProduced(t) - cumulativeConsumed(t)
C_min(schedule) = max_t q(t)
~~~

To ensure the schedule runs without blocking on full queues, capacity must be at least the peak occupancy of that schedule. If the scheduler can change firing order, all allowed schedules must be analyzed or ordering fixed to prove the bound.

### Capacity by Rate and Burst

For a continuous source, estimate:

- Average arrival rate and peak burst.
- Actual consumer consumption rate, including I/O latency.
- Maximum duration the consumer can stall.
- Payload/token size and object overhead.
- Number of concurrent queues and partitions/workers.

For example, suppose a consumer pauses for 5 seconds while the producer keeps emitting 800 tokens/second. To hold all tokens during that window, you need at least roughly:

~~~text
800 × 5 = 4,000 tokens
~~~

This is only the ideal payload count, excluding extra bursts, initial tokens, or overhead. If each token averages 16 KiB, 4,000 tokens already take around 62.5 MiB of payload for a single queue; multiple queues multiply RAM usage significantly.

### Using Little's Law Within Its Proper Scope

In a steady-state system, Little's Law relates average items in the system `L`, throughput `λ`, and average residence time `W`:

\[
L = \lambda W
\]

For instance, throughput of 500 tokens/second and average residence time of 0.2 seconds means roughly 100 tokens in the system on average. This is an **average value**, not a maximum capacity guaranteed never to fill. Capacity must also account for bursts, variance, and overflow probability targets.

### Capacity Cannot Fix Sustained Rate Mismatch

If a producer continuously generates 1,000 tokens/second while the consumer processes only 700 tokens/second, the backlog grows by about 300 tokens/second. A 30,000-slot queue only delays filling up by about 100 seconds without throttling. To stabilize the system, you must reduce source rate, scale consumption capacity, distribute load, or accept a business-approved data-shedding policy.

## 8. Java 17+: Implementing Bounded FIFO with `BlockingQueue`

`BlockingQueue` provides a thread-safe data-passing interface. `ArrayBlockingQueue` has fixed capacity; `put()` waits if full and `take()` waits if empty.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class BoundedChannelDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> channel = new ArrayBlockingQueue<>(2);

        Thread producer = new Thread(() -> {
            try {
                for (int value = 1; value <= 5; value++) {
                    channel.put(value);
                    System.out.println("Produced " + value
                        + ", size=" + channel.size());
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        Thread consumer = new Thread(() -> {
            try {
                for (int i = 0; i < 5; i++) {
                    Thread.sleep(300); // Simulate slow consumer.
                    int value = channel.take();
                    System.out.println("Consumed " + value
                        + ", size=" + channel.size());
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        producer.start();
        consumer.start();
        producer.join();
        consumer.join();
    }
}
~~~

In this example:

- The producer can write the first two items without the consumer running.
- When the queue is full, `put()` waits until the consumer calls `take()`.
- FIFO preserves the order 1, 2, 3, 4, 5.
- A slow consumer slows down the producer: this is backpressure via blocking.

The interleaving of `Produced` and `Consumed` log lines may vary across runs. Do not use log order to infer that the producer finished before the consumer.

### Differences Among `put`, `offer`, and `add`

| API | When Queue Is Full | Use When |
|---|---|---|
| `put(e)` | Waits until a slot opens or thread is interrupted | Blocking backpressure is acceptable |
| `offer(e)` | Returns `false` immediately | Caller has an immediate rejection policy |
| `offer(e, timeout, unit)` | Waits up to timeout, then returns `false` | There is a deadline for waiting on a slot |
| `add(e)` | Throws `IllegalStateException` | Want an immediate error if enqueueing fails |

If `offer()` returns `false`, the data was not enqueued. The caller must retry, route elsewhere, or report an error. Ignoring the return value means potentially losing tokens.

### Not All Java Queues Have the Same Bounds

- `ArrayBlockingQueue(capacity)` has a fixed capacity.
- `LinkedBlockingQueue(capacity)` is bounded by the passed capacity.
- `LinkedBlockingQueue()` by default has a very large capacity (`Integer.MAX_VALUE`), yet still consumes finite heap memory; do not treat it as a safe solution for unbounded load.
- `SynchronousQueue` stores no elements; every handoff requires a matching ready receiver.

A queue called "unbounded" at the API level still cannot exceed RAM/process limits. If incoming data outpaces outgoing data, the application will eventually hit `OutOfMemoryError`.

## 9. Deadlock Example with Two Bounded Channels

The following pseudocode depicts two processes with a cycle. **Do not run this in a real application** with the capacity and initial state below, as its purpose is to illustrate infinite waiting:

~~~java
// q12 and q21 are both ArrayBlockingQueue with capacity = 1.
// Each queue already holds one initial token.

void process1() throws InterruptedException {
    while (true) {
        q12.put("x"); // BLOCKS: q12 is full.
        String value = q21.take();
    }
}

void process2() throws InterruptedException {
    while (true) {
        q21.put("y"); // BLOCKS: q21 is full.
        String value = q12.take();
    }
}
~~~

If both processes run concurrently, both can block immediately on `put()`. Neither process reaches `take()` to create a free slot for the other.

In practice, deadlocks can be harder to reproduce due to scheduling, timing, and initial tokens. Inspect queue states and thread stacks when investigating; merely adding workers cannot fix a logical cycle where all processes wait on each other.

### Difference Between Data Deadlock and Thread Starvation

| Phenomenon | Cause | Symptom |
|---|---|---|
| Bounded-channel deadlock | Processes wait for slots/tokens in a cycle | Each queue/process depends on another blocked process |
| Thread starvation | Worker pool occupied by blocked tasks; consumers get no workers | Executor queue has pending tasks, all workers busy |
| Slow consumer | Consumption capacity lower than arrival rate | Queue occupancy grows yet consumer keeps progressing |
| Backpressured producer | Queue full, producer waits for slots | Occupancy stays near capacity; consumer still reads |

These phenomena can occur simultaneously. Distinguish them to pick the right fix: fix data cycles, separate executors, scale sink capacity, or throttle sources.

## 10. Preserving Semantics When Moving to Finite Queues

Before replacing KPN channels with bounded queues, clearly define your goals:

1. **Token preservation:** no loss, no duplication, and FIFO ordering preserved.
2. **Result preservation:** if the network runs to completion, do outputs match the KPN model?
3. **Liveness assurance:** can all needed processes continue under the chosen scheduler and capacities?
4. **Memory bounds:** do total bytes of queues, in-flight objects, and retry states stay within budget?
5. **Latency control:** do full queues raise wait times beyond SLAs?
6. **Failure recovery:** can interrupts, process crashes, retries, and restarts lose or duplicate tokens?

### Common Implementation Strategies

| Strategy | Preserves Data? | Primary Risk |
|---|---|---|
| Bounded blocking queue | Possibly, if tokens aren't dropped and network keeps progressing | Deadlock, starvation, latency |
| Bounded queue + durable spill | Possibly, if commit/ack are coordinated | I/O, replay, disk space management |
| Non-blocking reject + retry | Possibly, if retries are durable and properly bounded | Retry storm, reordering |
| Drop / overwrite | No | Data loss, altered results |
| Demand-based backpressure | Possibly, if all components obey demand without dropping | Incorrect demand/buffers, non-protocol components |
| Unbounded in-memory queue | Possibly over short intervals | Unbounded RAM growth, OOM |

**No single policy fits every kind of data.** Financial events usually require preserving every token; telemetry may tolerate rule-based dropping; latest-state caches may use overwrite. The policy must be part of the channel contract.

## 11. Testing and Observing Bounded Networks

### Scenarios to Test

- Producer faster than consumer for short and extended periods.
- Consumer pausing temporarily and then resuming.
- Queue hitting capacity right when a process needs to write to multiple channels.
- Cycles with and without initial tokens.
- A process interrupted while waiting in `put()` or `take()`.
- Worker pool with only one or two threads compared against an executor with ample workers.
- Process failing after reading a token but before writing the result.
- Restart/replay when a token was written to the sink yet not acknowledged.
- Capacity changes across environments or releases.

### Metrics to Monitor

| Metric | Meaning |
|---|---|
| Queue occupancy | Current item count in each channel |
| Queue capacity / utilization | Limit and utilization ratio |
| Blocked write duration | Time producers wait for slots |
| Blocked read duration | Time consumers wait for tokens |
| Enqueue / dequeue rate | Inflow and outflow rates |
| Oldest token age | Age of the longest-waiting token |
| Rejected / dropped count | Number of rejected or discarded tokens |
| Executor active / queued tasks | Detects thread starvation |
| Retry / replay count | Detects recovery issues and duplicates |

With multiple queues, tag by `channelId`, `processId`, partition, or stage. Avoid using individual `eventId` as a high-cardinality metric label; `eventId` belongs in controlled logs/tracing.

### Diagnostic Procedure When a Pipeline Stalls

1. Identify which queues are full and which are empty.
2. Check whether processes are waiting on `put`, `take`, I/O, or shared locks.
3. Inspect dependencies: does a process waiting for a slot need another process to read from a different queue?
4. Check whether the executor still has free workers for consumers.
5. Compare inflow/outflow rates and block durations.
6. Check initial tokens, operation ordering, and retry/drop policies.
7. Trace by token/batch to locate where tokens are held up.

Do not rush to raise capacities before identifying the root cause. Increasing buffers can postpone deadlocks or make failures harder to detect, while increasing retained memory.

## 12. Applied Exercises

### Exercise 1 — Calculate Capacity by Schedule

A producer process writes 3 tokens sequentially, then the consumer reads 2 tokens, the producer writes 2 more tokens, and then the consumer reads 3 tokens. The queue is initially empty.

Compute occupancy after each operation and find the minimum capacity so no write blocks under that schedule.

**Hint:** occupancies are 3, 1, 3, 0 respectively. Minimum capacity is **3 tokens**.

### Exercise 2 — Identify Deadlock

Two processes P1/P2 and two queues `q12`/`q21` have capacity 1, each holding one initial token. P1 executes `put(q12)` then `take(q21)`; P2 executes `put(q21)` then `take(q12)`. Describe why both can block before reading and propose at least two design changes.

**Hint:** both writes wait for slots in already-full queues; reverse operation order if semantically valid, increase capacity enough for the operation sequence, or design a protocol/credit mechanism avoiding wait cycles.

### Exercise 3 — Long-Term Rates

A producer creates 1,200 tokens/second; a consumer processes 900 tokens/second. The queue has capacity 18,000 and is initially empty. Without backpressure or dropping, estimate when the queue fills under steady rates.

**Hint:** backlog grows at 300 tokens/second; `18,000 / 300 =` **60 seconds**. This is an ideal estimate excluding bursts and variable processing times.

### Exercise 4 — KPN or Bounded Stream?

A network has a feedback loop where each process performs blocking reads and writes. Analyze what changes when writes shift from non-blocking unbounded to blocking bounded. Distinguish determinacy of output sequences from the network's ability to progress.

### Exercise 5 — Choose Queue-Full Policies

Propose full-queue policies for three applications: (a) payment transactions, (b) every-second temperature telemetry needing only the latest value, (c) an image-processing pipeline able to store backlogs to disk. Explain why the same policy does not fit all three.

### Exercise 6 — Thread Starvation

A fixed thread pool has 4 workers. Four producers all block in `put()` on full queues; consumers are submitted to the same executor. Describe why consumers cannot drain the queues and propose how to allocate executors or design asynchronously.

### Pre-Deployment Checklist

- Are channels FIFO and preserving token order as required by the contract?
- When a queue is full, is the exact behavior block, reject, drop, overwrite, or spill?
- If blocking, does any process-channel cycle create a slot-wait loop?
- Are there initial tokens in feedback loops, and does capacity account for them?
- Is capacity based on schedule peak occupancy and bursts, or only on average rates?
- Are consumers guaranteed workers; can blocking writes cause thread starvation?
- Can arrival rate exceed departure rate long-term; if so, how is the source throttled?
- On retry/restart, at what point are read/written tokens checkpointed and acknowledged?
- Do metrics expose full queues, blocked processes, drops, and backlogs?

When moving KPN to bounded queues, the goal is not merely picking a capacity number. Evaluate **token correctness, progress capability, memory bounds, and overload policies** together. If you only block without losing tokens, data results may remain correct once the network completes; yet to ensure the network actually runs, analyze cycles, schedules, resources, and rates across the entire pipeline.
