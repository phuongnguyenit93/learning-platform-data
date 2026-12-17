# Producer-Consumer Rates and Backpressure Propagation

Producers creating work faster than consumers can process it is one of the most common causes of continuously growing queues. Initially, a queue helps absorb bursts and decouple speeds between the two sides. However, if the arrival rate stays higher than the processing rate over a sustained period, pending tasks continue accumulating until memory is exhausted, request latency spikes, or the application rejects additional work.

The solution is not merely increasing queue size. A larger queue can delay overload, but it also retains more tasks, payloads, buffers, and request contexts; users wait longer before receiving errors. You must measure producer/consumer rates, bound queues by both item count and bytes, and propagate backpressure signals so producers slow down, pause, or reject new work.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: learning to manage application runtime resources including CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Learners control allocation and reclamation lifecycles, set timeouts, cap load, monitor JVM/container metrics, and resolve bottlenecks or leaks. The focus is balancing task creation and processing rates so backlogs do not become an unbounded resource sink.

## 1. Producer, consumer, and queue

- **Producer:** the component creating tasks/messages/items and inserting them into the queue.
- **Queue:** the buffer holding accepted work that has not finished processing.
- **Consumer:** the worker pulling items, executing work, and releasing associated resources.
- **Backpressure:** a signal or mechanism causing producers to slow down, pause, or reject creating more work when downstream lacks capacity.

Basic flow:

~~~text
Producer -> Queue -> Consumer
    ^          |
    |          |
    +-- Backpressure / demand
~~~

A queue decouples when a task is created from when it is processed, but it does not automatically increase consumer processing power. If producers emit tasks faster than consumers over time, the queue simply accumulates the difference.

Practical examples:

- An HTTP server receives requests faster than workers execute business logic.
- An executor receives `Runnable`s faster than the thread pool executes them.
- A consumer pulls messages from a broker faster than the database can write.
- An image decoding pipeline produces frames faster than an encoder can send them.
- A log producer emits events faster than a sink writes them to disk.

## 2. Arrival rate and service rate

Let:

- \(\lambda\): task arrival rate, in tasks/second.
- \(\mu\): processing rate (service rate), in tasks/second.
- \(Q(t)\): number of tasks waiting in the queue at time \(t\).
- \(C\): maximum queue capacity.

In a simplified model, when the queue already has a backlog, consumers run at full capacity, the queue is not yet full, and nothing is dropped:

\[
\frac{dQ}{dt} \approx \lambda-\mu
\]

If \(\lambda > \mu\), the backlog grows. If \(\lambda < \mu\), consumers have spare capacity to drain the backlog. When both rates are equal, the system has little headroom to absorb jitter; even a small burst or increase in service time can cause the queue to grow.

### 2.1. Example of queue growth over time

Suppose producers generate 1,200 tasks/second while consumers process 900 tasks/second:

\[
\Delta Q = 1,200 - 900 = 300\ \text{tasks/second}
\]

If the queue currently holds 2,000 items and capacity is 20,000 items, under constant rates the queue fills up in roughly:

\[
t_{fill} = \frac{20,000-2,000}{300}=60\ \text{seconds}
\]

This is only a constant-rate estimate; in reality, service times, bursts, and consumer counts vary over time. Even so, the math shows a finite queue only postpones overload. It cannot fix producers staying faster than consumers.

### 2.2. When consumer rate fluctuates

Service rate is rarely constant. Databases can slow down due to locks, networks can add latency, GC pauses can stall the application, and some tasks are heavier than others. You must inspect distributions over time rather than comparing just two averages.

If consumers handle 2,000 tasks/second normally but drop to 300 tasks/second during downstream slowdowns, the queue grows sharply even if daily average capacity looks sufficient. Design must account for peak load, tail latency, and backlog recovery time.

## 3. Queues absorb bursts; they do not solve sustained overload

Queues help when producers exceed the service rate only briefly and consumers have spare capacity afterward to drain the backlog.

~~~text
Normal load          Burst             Drain backlog
Producer:  -----     ^^^^^^^^           -----
Consumer:  -----     -----              ^^^^^
Queue:     low       rising             falling
~~~

Queues fit when:

- Bursts are bounded in duration and size.
- Consumers have post-burst headroom to drain the backlog.
- Tasks can wait and still remain useful.
- Memory/latency budgets suffice to hold waiting items.

Queues are not the solution when:

- Producers continuously outpace consumers.
- Tasks have deadlines shorter than expected wait times.
- Each item holds large payloads or resource leases.
- Consumers suffer prolonged failures and cannot drain.
- Queues pin request contexts, connections, or buffers long enough to exhaust other pools.

If a backlog cannot be processed before deadlines expire, admitting more tasks only adds work guaranteed to finish late. Reject, shed load, coalesce, or route to a durable queue per business semantics.

## 4. Little's Law and wait time

In a stable system, Little's Law relates average item count, throughput, and average residence time in the system:

\[
L=\lambda W
\]

Where:

- \(L\): average number of items in the system (waiting and processing).
- \(\lambda\): throughput accepted and completed by the system in steady state.
- \(W\): average time an item spends in the system.

For the queue alone, use the arrival rate accepted by the queue:

\[
L_q=\lambda W_q
\]

Where \(L_q\) is the average waiting item count and \(W_q\) is the average wait time before processing.

For example, if the system steadily processes 800 tasks/second and averages 4,000 tasks in the queue, average wait time is roughly:

\[
W_q=\frac{4,000}{800}=5\ \text{seconds}
\]

Little's Law uses steady-state averages; it does not directly predict p99 or overload behavior. If arrival rate exceeds service capacity indefinitely, the system is unstable and backlog has no finite mean.

### 4.1. Deep queues increase latency

Queue depth is not just an operational metric. It represents accepted work not yet processed. Deeper queues raise wait time before tasks start, even when task execution time stays unchanged.

If a request has a 2-second deadline while queue wait hits 5 seconds, adding workers or expanding queue size afterward will not make expired requests useful. Attach deadlines/expirations to tasks and drop expired tasks before they consume downstream capacity.

## 5. Choosing queue capacity from latency and memory budgets

Do not pick queue capacity from an arbitrary item number. Consider:

1. Consumer speed under normal load and when downstream slows down.
2. Largest burst to absorb and burst duration.
3. Maximum wait time acceptable to the business.
4. Average and tail retained memory per item.
5. Active worker count and admitted queued tasks.
6. Deadlines, cancellation, and ability to drop expired tasks.

### 5.1. Item-count limits

If tasks are small and fairly uniform, an item-count cap may suffice:

\[
Q_{items}\leq C_{items}
\]

However, if one task holds 1 KiB and another holds a 20 MiB payload, the same queue capacity does not represent the same memory footprint.

### 5.2. Byte-based limits

For tasks holding payloads/buffers, add a byte budget:

\[
Q_{bytes}=\sum_{i=1}^{Q}\text{retainedBytes}(task_i)
\]

And enforce:

\[
Q_{bytes}\leq C_{bytes}
\]

Cap both item count and byte count together. The item cap protects against excessive tiny objects, while the byte cap protects against a few huge payloads.

`retainedBytes` must reflect the memory actually pinned. If a task holds a small slice that pins a large backing buffer, account for the retained allocation rather than just the slice's logical bytes. If multiple views share one backing allocation, count the physical allocation once in the aggregate budget.

### 5.3. Estimating queue bounds from deadlines

When consumer processing is fairly steady, queue wait can be roughly estimated as:

\[
W_q\approx\frac{Q}{\mu}
\]

If 1,500 items are queued and consumers process 500 items/second, a new item may wait around 3 seconds before starting, excluding variance and running tasks. Use this estimate alongside deadlines to set admission thresholds; do not treat it as a p99 guarantee.

## 6. Bounded queues and full-queue behavior

Queues should have finite capacity. When full, the system must have an explicit policy:

| Policy | Behavior | Risk / usage |
|---|---|---|
| Block producer | Wait until a slot opens | Fits threads safe to block; dangerous on event loops |
| Timed offer | Wait up to a bound then reject | Explicit deadline; requires cleanup on timeout |
| Immediate reject | Return overload error immediately | Fits retryable requests or fail-fast paths |
| Drop newest | Discard the incoming item | Fits optional telemetry/snapshots |
| Drop oldest | Discard the oldest item to keep fresh data | Use only when older data loses value |
| Coalesce | Merge multiple items into one latest state | Fits keyed state updates |
| Caller-runs | Submitting thread executes the task itself | Can apply backpressure, but dangerous if caller is an event loop/request thread |

No single policy fits every workload. Choose by semantics: can tasks be lost, can callers retry, can data be merged, and is the caller allowed to block?

### 6.1. Java example with ArrayBlockingQueue

~~~java
BlockingQueue<Task> queue = new ArrayBlockingQueue<>(500);

boolean submit(Task task, Duration maxWait) throws InterruptedException {
    try {
        boolean accepted = queue.offer(
                task, maxWait.toMillis(), TimeUnit.MILLISECONDS);
        if (!accepted) {
            task.close(); // Caller still owns the task when offer fails.
            return false;
        }
        // Queue takes ownership once offer returns true.
        return true;
    } catch (InterruptedException interrupted) {
        task.close(); // Offer did not accept the task; caller cleans up before propagating interrupt.
        throw interrupted;
    }
}

void workerLoop() throws InterruptedException {
    while (!Thread.currentThread().isInterrupted()) {
        Task task = queue.take();
        try {
            process(task);
        } finally {
            task.close(); // Worker releases task/payload after processing.
        }
    }
}
~~~

This example illustrates an ownership contract: `Task` implements `AutoCloseable` with `close()` throwing no checked exceptions; the queue takes ownership on successful `offer`, while the caller retains ownership and must clean up if `offer` fails or is interrupted before enqueue. Production code must handle shutdown/draining and worker failures. Never call blocking `offer` from an event-loop thread.

### 6.2. Do not block the event loop

An event loop typically serves many channels. If one handler calls `put()` or a long `offer()` on the event loop, all other channels sharing that loop stall. Network reads/writes and callbacks stop progressing, which can prevent the consumer itself from draining the queue.

On an event loop, use non-blocking admission: immediate `offer()`, disabling read interest, reducing demand, or returning an overload response. Offload blocking work to a bounded worker pool.

## 7. Backpressure must reach the true producer

Throttling an internal queue alone is insufficient if upstream layers keep reading and allocating payloads. Pressure must propagate backward across every boundary:

~~~text
Database / remote service
          ^
          | reduce demand / pause
API handler / message consumer
          ^
          | bounded admission
Application producer
          ^
          | queue capacity signal
Bounded queue
          |
          v
Consumer workers
          |
          v
Slow downstream
~~~

Example HTTP pipeline:

1. Database writer slows down; write queue grows.
2. Writer queue hits its high watermark.
3. Application stops admitting more items or lowers allowed in-flight requests.
4. HTTP handler returns 429/503 or delays reading the request body per protocol/server API.
5. Client reduces concurrency or retries with backoff.

If the API layer still reads entire bodies into heap and enqueues unboundedly before replying, backpressure has not reached the sender.

### 7.1. High watermark and low watermark

Two thresholds can govern flow:

- **High watermark:** when the queue hits this level, enable pause/reject/reduce demand.
- **Low watermark:** when the queue drops below this level, let producers resume.

Distinct thresholds create hysteresis, avoiding rapid toggling around a single threshold. For example, high = 80% capacity and low = 50%; these are illustrative values that must be measured under your workload.

For byte budgets, watermarks can track `queuedBytes` rather than only item count.

## 8. Types of backpressure

### 8.1. Blocking backpressure

The producer waits until the queue has capacity before sending the next item. This is straightforward with dedicated worker threads and a `BlockingQueue`. Still set timeouts, avoid pinning connections/request threads too long, and never block event loops.

### 8.2. Demand-based backpressure

The consumer signals how many items it is ready to receive. The producer emits at most that demand. Reactive Streams uses `request(n)` so consumers control how many elements are emitted next.

Demand must be bounded and managed accurately:

- Never request unbounded amounts if downstream lacks capacity.
- Never accumulate demand beyond integer limits or memory budgets.
- Every emitted item must decrement remaining demand accordingly.
- On cancel, the publisher stops emitting new items and cleans up pending resources per contract.

### 8.3. Pause/resume source

Some sources support pausing reads or message delivery:

- Kafka consumers can pause/resume partitions; they must keep polling as required by the client and manage offsets/commits per semantics.
- Network servers can temporarily stop reading from channels or lower request concurrency.
- File producers can pause reading the next chunk.
- Stream clients can lower demand or pause subscriptions if supported by the API.

Pausing only works if data remains safely stored at the source and the source can resume without losing items.

### 8.4. Load shedding

If the producer cannot pause and the queue is full, the system can reject or drop work:

- Reject new requests with 429/503 and `Retry-After` where appropriate.
- Drop telemetry or sample logs per policy.
- Coalesce multiple state updates for the same key into one.
- Evict tasks whose deadlines have expired.
- Spill work to a durable broker/storage if non-loss is required.

Never drop critical commands or business events if semantics require exactly-once or at-least-once processing. Confirm durability, retry, and idempotency guarantees before picking a drop policy.

## 9. TCP flow control does not replace application backpressure

The TCP receive window regulates how many bytes a peer can send based on TCP/kernel buffer capacity. It does not know whether the application has finished processing messages.

A server can read bytes rapidly off a socket and push them into an unbounded application queue. Kernel receive buffers free up so TCP lets the client keep sending, while the application's heap keeps growing.

To push pressure back to clients:

- Limit how much data the application reads ahead.
- Pause socket reads when downstream queues hit their high watermark.
- Cap request body sizes and concurrent in-flight requests.
- Use protocol-level flow control/demand when available.
- Reject early if no more work can be accepted.

TCP flow control protects transport-layer receive buffers. Application backpressure protects queues, heap, workers, and downstream capacity.

## 10. Queues and executors must be sized together

An executor typically pairs a worker count with a work queue. If workers run slowly while the queue is unbounded, queued `Runnable`s and captured payloads can grow endlessly.

Parameters to size together:

- Worker count and service time.
- Queue capacity in items and bytes.
- Admission timeout or rejection policy.
- Task deadlines and cancellation.
- Concurrent requests/producers.
- Resources retained by each waiting task.

Adding workers does not always raise throughput. If workers mainly wait on the same saturated database or service, more workers can increase contention and held connections.

### 10.1. Caller-runs can create backpressure

A caller-runs policy makes the submitting thread execute the task when the executor queue is full. This slows down the producer if that thread can safely block. However, if submission happens on an event loop, UI thread, or request dispatcher, it can stall the entire dispatch loop.

Use caller-runs only when you know the exact submitting thread and task duration. On event loops, prefer rejecting or pausing the source.

## 11. Deadlines and evicting expired tasks

Tasks that wait too long may be worthless by the time their turn arrives. For instance, a search request with a 1-second deadline sits in a queue for 4 seconds. Executing it consumes capacity for an unusable result.

Tasks should carry an absolute deadline or remaining budget:

- Check the deadline before enqueue.
- Re-check at dequeue.
- Propagate remaining deadline to database/HTTP calls.
- Cancel downstream operations on expiry if APIs support it.
- Clean up payloads and reservations when a task is evicted.

Do not put timeouts only on processing duration. Queue waiting consumes request deadline too.

### 11.1. Deadlines differ from per-step timeouts

A request has a 3-second total deadline. It might spend 500 ms waiting in a queue, 1 second querying the database, and the rest serializing the response. If each stage sets its own independent 3-second timeout, total elapsed time can far exceed the business deadline.

Passing one shared deadline and computing remaining time per step avoids keeping expired work alive downstream.

## 12. Fairness across multiple producers

A hot producer can consume all queue capacity and starve other producers. That causes starvation even when total consumer capacity exists.

Mitigations:

- Separate queues per tenant/workload class sharing a global byte cap.
- Per-producer quotas and a global cap.
- Weighted fair scheduling.
- Capping consecutive tasks from a single producer.
- Prioritizing tasks by deadline or class using explicit rules.

Never create a separate queue per tenant without summing total capacity; hundreds of small queues can easily exceed the memory budget together.

## 13. When is a durable queue needed?

In-memory queues lose data on process restart or crash. They suit work that can be retried by callers or rebuilt from caches or other sources. If tasks must survive restarts, use a durable broker/log/storage.

Durable queues still need backpressure:

- Limit producer publish rate to broker capacity.
- Limit consumer prefetch/in-flight messages.
- Manage retry topics and dead-letter queues.
- Do not commit offsets/acks before processing satisfies durability semantics.
- Cap payload sizes and retention windows.

Moving a backlog from heap to a broker does not eliminate overload; it shifts where data lives and introduces disk, retention, replication, and consumer-lag constraints.

## 14. Metrics to detect producer-consumer imbalance

| Metric | Meaning |
|---|---|
| Enqueue/arrival rate | Items produced per second |
| Dequeue/completion rate | Items completed by consumers per second |
| Queue depth | Number of waiting items |
| Queue bytes | Total retained bytes waiting |
| Oldest item age | Age of the longest-waiting item |
| Queue wait p50/p95/p99 | Wait time before processing |
| Service time p50/p95/p99 | Consumer processing duration |
| Active workers | Workers currently executing |
| Idle workers | Workers currently idle |
| Rejection/drop count | Items refused or evicted |
| Producer pause duration | Time producers spent under backpressure |
| Deadline expiration | Tasks expired before starting |

Measure both rates and depth. High queue depth that is steadily falling means consumers are draining a backlog; low queue depth while arrival rate spikes may warn of impending overload. `oldest item age` often reflects waiting experience better than a depth snapshot.

Never look at CPU alone. Queues can grow when consumers block on databases, networks, or locks even at low CPU. Correlate queue metrics with thread dumps, executor state, DB pool wait, and downstream latency.

## 15. Runbook for continuously growing queues

1. Measure arrival rate and completion rate in the same units.
2. Inspect queue depth, queued bytes, and oldest item age over time.
3. Measure p50/p95/p99 queue wait and service time.
4. Identify whether consumers are slowed by CPU, GC, locks, database, network, or I/O.
5. Check whether tasks hold large buffers, connections, request contexts, or object graphs.
6. Verify the queue enforces both item-count and byte bounds.
7. Enable high/low watermarks or demand-based pausing.
8. Lower producer concurrency or reject early when capacity is gone.
9. Evict expired tasks and clean up their payloads.
10. Check fairness across producers/tenants.
11. If tasks must survive restarts, move to a durable queue with a consumer-lag budget.
12. Confirm backlog shrinks, oldest age recovers, and memory/worker/pool metrics stabilize.

Do not simply increase queue size to make pending percentages look less alarming. If completion rate does not increase, a bigger queue only holds more work and raises latency.

## 16. Load testing and fault testing

Test these scenarios:

1. Producer and consumer matched in rate over a long run.
2. Short burst followed by producer returning to normal rate.
3. Arrival rate exceeding service rate continuously.
4. Slow consumers caused by database/network latency.
5. Some tasks carrying much larger payloads than others.
6. Queue hitting high watermark and producers pausing/resuming.
7. Full queue triggering rejection/drop policies.
8. Tasks expiring past deadline while queued.
9. One hot producer competing with many small producers.
10. Consumer crash/restart and queue drain.
11. Cancellation and shutdown with items remaining in the queue.
12. Durable broker slowing down or consumer lag climbing.

Measure throughput, queue wait, oldest age, queued bytes, heap/direct memory, worker utilization, rejections, and downstream saturation. Afterward, verify the queue drains back to baseline and all payloads/resources from dropped or cancelled tasks are cleaned up.

## 17. Common mistakes

1. **Increasing queue size to fix throughput:** bigger queues do not raise service capacity.
2. **Unbounded queues:** backlogs can exhaust heap/off-heap memory.
3. **Limiting only item count:** large payloads still blow byte budgets.
4. **Blocking event loops when the queue is full:** stalls all other channels.
5. **Using caller-runs on dispatch threads:** heavy tasks stall event loops or request dispatchers.
6. **Tracking only queue depth:** misses queue wait, oldest age, and byte size.
7. **Failing to propagate backpressure to the source:** application queue stalls while producers keep reading and materializing payloads.
8. **Confusing TCP flow control with application backpressure:** the kernel receive window does not know if tasks are processed.
9. **Missing deadlines:** useless tasks still consume workers and downstream capacity.
10. **Pausing sources without resuming timely:** permanently throttles throughput or stalls consumption.
11. **Dropping tasks without cleanup:** buffers/leases remain pinned.
12. **Adding workers when the DB is saturated:** increases contention and pool starvation.
13. **Letting one producer fill the queue:** starves other producers.
14. **Moving to a durable queue and ignoring consumer lag:** backlog keeps growing, just inside the broker.
15. **Testing only short bursts:** misses sustained overload instability.

## 18. Producer-consumer and backpressure checklist

- Measure arrival rate and completion/service rate.
- Queue bounds both item count and retained bytes.
- Capacity is chosen from latency, burst, and memory budgets.
- High/low watermarks or demand-based flow control are implemented.
- Backpressure propagates to controllable producer sources.
- Event loops are never blocked when the queue fills.
- Rejection/drop/coalesce policies match business semantics.
- Tasks carry deadlines and expire if stale.
- Cancellation/drop/shutdown paths release payloads and resource leases.
- Fairness or quotas protect multiple producers/tenants.
- Executor worker count and queue capacity are sized together.
- TCP flow control is distinguished from application-level backpressure.
- Durable queues have retention, consumer-lag, and retry budgets.
- Metrics cover queue depth/bytes, oldest age, wait/service time, and rejections.
- Load tests cover bursts, sustained overload, slow consumers, and recovery.
- Once load subsides, the queue drains to baseline with zero leaked resources.

Producer-consumer imbalance is fundamentally a rate and capacity problem. Bounded queues limit accepted work; backpressure signals capacity shortfalls upstream; deadlines and load shedding discard work that has lost value. When combined with byte budgets, fairness, and metrics, the system absorbs bursts safely without turning backlogs into memory leaks or prolonged latency.
