# Bounded Queues, Unbounded Queues, and Resource Consequences

In **dataflow programming**, graph nodes often run at different speeds. A source may emit 1,000 events per second while the persistence step can only process 700 events per second. A queue between the two steps helps absorb temporary mismatches, but it also retains data in memory and increases wait time. When incoming load exceeds processing capacity over an extended period, the queue grows until the system suffers a consequence: the producer is blocked, data is rejected or dropped, data is spilled elsewhere, or memory is exhausted.

Two common queue types are the **bounded queue** and the **unbounded queue**. Which one you choose directly affects backpressure, latency, throughput, stability, and pipeline recovery.

This lesson explains how both queue types work, the relationship between arrival rate and service rate, how to estimate capacity, policies when a queue fills up, and Java examples with `ArrayBlockingQueue`, `LinkedBlockingQueue`, and `ThreadPoolExecutor`.

## 1. Where do queues sit in dataflow?

A pipeline can be visualized as follows:

```mermaid
flowchart LR
    S["Source"] --> P["Producer / Operator A"]
    P --> Q["Queue / Channel"]
    Q --> C["Consumer / Operator B"]
    C --> D["Downstream"]
```

The producer puts items into the queue; the consumer takes items out and processes them. The queue decouples when data is emitted from when it is processed, allowing the two steps to run without matching speeds at every instant.

Queues are commonly used to:

- Absorb short bursts when the source emits faster than downstream.
- Decouple producer and consumer so they run on different workers or threads.
- Coordinate tasks waiting to be executed.
- Hold data temporarily while an I/O step or external service is slow.
- Create a boundary for applying backpressure, memory limits, or rejection policies.

A queue **does not increase the long-term processing capacity** of the consumer. It only converts the rate difference into waiting data. If the producer is consistently faster than the consumer, the queue will keep accumulating until it hits its limit or runs out of resources.

## 2. Bounded queues

A bounded queue has a predetermined maximum capacity. If capacity is \(K\), the number of waiting items cannot exceed \(K\).

```text
Capacity = 3

Queue: [A] [B] [C]   <- full
        ^
        Consumer takes A

After taking:
Queue: [B] [C] [_]   <- room for one item
```

When the queue is full, write operations must follow a specific policy. Some APIs may wait for the producer, return a failure result, throw an exception, or execute an alternative behavior. Therefore, "bounded" only refers to **capacity limits**; it does not by itself define how the system reacts when full.

### Advantages

- Caps the number of waiting items and helps set a memory budget.
- Creates a point to apply backpressure: the producer may have to wait or slow down.
- Makes overload observable and actionable early.
- Limits queue length and prevents uncontrolled latency growth.
- Can protect downstream or external systems from request volumes beyond their capacity.

### Trade-offs

- Producers can be blocked, slowing down upstream steps.
- If producers and consumers share a small worker pool, blocking in the wrong place can cause starvation or deadlock.
- If the policy is reject/drop, some data may go unprocessed.
- Too small a capacity can cause oscillation between full and empty, reducing throughput.
- Too large a capacity can still hold significant data and create high latency; bounded does not mean small.

### When appropriate

A bounded queue is typically appropriate when the system needs memory bounds, concurrency control, protection for downstream APIs/DBs, or a clear contract for waiting, rejecting, retrying, or persisting data under overload.

## 3. Unbounded queues

An unbounded queue does not set a small fixed operational capacity; the producer can continue enqueuing while the consumer processes slowly. The queue only stops growing when the producer slows down, the consumer catches up, or storage resources are exhausted.

```text
Producer: A B C D E F G H I ...
                  |
Queue:    [A][B][C][D][E][F][G][H]...
Consumer: takes A, processes, takes B, ...
```

### Advantages

- Producers rarely wait because the queue still has room.
- Can absorb large short-term bursts if sufficient memory is available.
- Decouples stage speeds, letting downstream work through the backlog after load subsides.
- Simplifies some pipelines when input load is already controlled elsewhere.

### Risks

- The queue can keep growing if long-term arrival rate exceeds processing rate.
- Queued data holds references to objects and related objects, growing the heap.
- Garbage collection can become more expensive; eventually `OutOfMemoryError` may occur.
- Wait time grows with backlog, causing older data to lose value before being processed.
- On restart, work residing solely in RAM can be lost if the queue is not durable.
- One overly fast producer can consume most memory and affect other streams.

### "Unbounded" does not mean truly infinite

In Java, `new LinkedBlockingQueue<>()` uses a default capacity of `Integer.MAX_VALUE`, not infinite memory. The queue still requires heap to store nodes and elements. With the default configuration, it can grow until hitting the node-count limit, memory limit, or an allocation failure.

Thus, **unbounded means no small capacity configured for the workload**, not that a computer can store infinite data.

## 4. Comparing the two queue types

| Criterion | Bounded queue | Unbounded queue |
| --- | --- | --- |
| Capacity | Explicit maximum capacity | No small operational capacity; still bounded by resources |
| When full | Block, reject, timeout, drop, or spill depending on API/policy | Keeps accepting up to practical limits |
| Memory | Estimable from capacity and item size | Can grow with backlog |
| Backpressure | Can establish clear throttling points | Usually does not propagate backpressure via enqueue alone |
| Latency | Backlog can be bounded; producers may wait | Can steadily climb as backlog accumulates |
| Bursts | Absorbs up to capacity | Can absorb larger bursts if heap permits |
| Overload | Must be handled when capacity fills | May delay overload symptoms until resource exhaustion |
| Predictability | Easy to budget the queue | Hard to predict when memory runs out under sustained load |

Neither choice automatically makes a pipeline correct or faster. A bounded queue forces the system to make an explicit decision when full; an unbounded queue defers that decision and shifts the risk onto memory, latency, and recoverability.

## 5. Arrival rate, service rate, and stability

To understand whether a queue grows or shrinks, use two quantities:

- \(\lambda\): item arrival rate, e.g., 1,000 events/second.
- \(\mu\): consumer service rate, e.g., 800 events/second.

In a simple model:

\[
\frac{dQ}{dt} \approx \lambda-\mu
\]

When \(\lambda>\mu\), backlog grows on average. When \(\lambda<\mu\), the consumer can process faster than arrivals and the queue can drain. When the two rates are close, the system is very sensitive to bursts and processing-time variance.

### Sustained overload example

Source emits 1,200 events/second; consumer processes 900 events/second:

\[
\lambda-\mu=1,200-900=300\ \text{events/second}.
\]

If the queue starts empty and rates stay constant, after 60 seconds the backlog grows by roughly:

\[
300\times60=18,000\ \text{events}.
\]

If the queue is bounded with capacity 5,000, it fills up in roughly:

\[
\frac{5,000}{300}\approx16.7\ \text{seconds}.
\]

If the queue is unbounded, it keeps growing; the system does not avoid overload, it only postpones having to deal with it.

### Bursts vs. sustained load are different

- **Short burst:** the source speeds up for a few seconds and then drops back below \(\mu\). The queue can absorb the temporary surge and the consumer drains the backlog afterward.
- **Sustained overload:** average arrival rate exceeds service rate. The queue keeps growing; you need to slow the source, increase processing capacity, reject/shed work, or move to bounded storage with a retention policy.

Increasing capacity only absorbs longer bursts. It does not solve a sustained rate mismatch.

## 6. How does queue depth relate to latency?

An item in the queue must wait for items ahead of it to be processed. If the consumer processes steadily at rate \(\mu\), the queue holds \(Q\) items, and there are no priorities, a rough average wait time can be estimated as:

\[
W_q \approx \frac{Q}{\mu}.
\]

For example, a queue holds 400 items and the consumer processes 800 items/second:

\[
W_q \approx \frac{400}{800}=0.5\ \text{seconds}.
\]

This is a simple estimate, not a latency guarantee or percentile. It assumes a relatively steady service rate, no large batching, retries, priorities, competing consumers, or heavily skewed processing times.

### Little's Law

In a stable system, Little's relation is:

\[
L=\lambda W
\]

Where \(L\) is the average number of items in the system, \(\lambda\) is average throughput, and \(W\) is the average time an item stays in the system. Considering only the queue:

\[
L_q=\lambda W_q.
\]

For example, with steady throughput of 500 items/second and an average queue wait time of 0.2 seconds:

\[
L_q=500\times0.2=100\ \text{items}.
\]

Little's Law relates averages under appropriate conditions; it does not directly predict p95/p99, does not guarantee system stability, and does not apply to mask an unboundedly growing backlog.

### Long queues make data stale

A queue can cause business problems before running out of memory. For example, fraud alerts must be processed within 2 seconds; if the queue introduces a 30-second wait, even an accurate result arrives too late. Therefore, capacity should be designed around both **memory budget and latency budget**.

## 7. Resource consequences of large queues

Queue size is not just a pointer count. Each item may hold references to large payloads, nested objects, byte buffers, images, decoded data, or request context.

Rough estimate:

\[
M_{\text{queue}}\approx K\times S_{\text{retained}},
\]

where \(K\) is the number of waiting items and \(S_{\text{retained}}\) is the average retained memory per item, including payload and associated overhead.

For example, 50,000 items retaining an average of 10 KiB each:

\[
50,000\times10\ \text{KiB}\approx488.3\ \text{MiB}.
\]

This is only an estimate. If each item references a large object graph or shared buffers, actual retained heap can differ considerably.

### Common impacts

1. **Heap pressure:** the queue retains many long-lived objects, inflating the heap.
2. **Garbage collection:** many waiting objects and queue nodes increase GC work; pauses can slow the consumer down further.
3. **Latency:** large backlogs make items wait longer, even while the consumer remains active.
4. **CPU contention:** multiple producers/consumers and queue operations can contend on locks or cache lines depending on the implementation.
5. **I/O and network:** queues holding unsent requests, unserialized payloads, or pending writes increase in-flight resource usage.
6. **Failure blast radius:** one large queue in the same process can consume heap shared by many other pipelines.
7. **Recovery cost:** if data lives only in RAM, a crash can lose the backlog; if replaying from the source, recovery time can be long.

## 8. What happens when a bounded queue is full?

When a queue is full, the runtime or application must choose a policy. Each option has different semantics:

| Policy | Behavior | Appropriate when | Risks |
| --- | --- | --- | --- |
| Block / wait | Producer waits until space frees up | Backpressure can be propagated upstream | Deadlock/starvation if blocking the wrong worker |
| Timed offer | Waits up to a timeout then signals failure | Want to bound wait time | Must handle timeout and retry |
| Reject | Refuses new work | Can return an error or ask client to retry | Load may pile up at the caller |
| Drop newest | Discards the newly arriving item | Newer data is less critical or reproducible | Loss of latest updates |
| Drop oldest | Evicts the oldest item to accept the new one | Prefer newer state over history | Loss of unprocessed older events |
| Caller-runs | Submitting thread runs the task when full | Want to slow producer with synchronous work | Submitting thread can be blocked for long |
| Spill to disk/broker | Moves backlog to storage | Need to retain data across bursts or restarts | Costs I/O, requires retention and replay |

Do not use drop if business rules require zero data loss. Also do not block arbitrarily inside event-loop callbacks or small worker pools: if all workers block while enqueuing, consumers needing the same pool may have no workers left to drain items.

## 9. Backpressure, rate limiting, and load shedding

Three mechanisms are often grouped under "throttling", yet they serve different goals.

**Backpressure** sends signals from downstream to upstream so upstream reduces or pauses data emission. In Reactive Streams, a subscriber uses `Subscription.request(n)` to express demand; the publisher honors the protocol by not emitting beyond remaining demand.

**Rate limiting** caps the emission or processing rate, e.g., at most 500 requests/second. It can protect downstream APIs even when queues still have room.

**Load shedding** actively drops or rejects a portion of work when overloaded to preserve service quality for the rest. This is a business/operational decision that must record what was dropped and why.

```mermaid
flowchart LR
    S["Upstream"] --> Q["Bounded queue"]
    Q --> C["Downstream"]
    C -. "Backpressure / demand" .-> S
    Q -->|"Queue full"| P{"Overflow policy"}
    P --> B["Block / wait"]
    P --> R["Reject"]
    P --> D["Drop by policy"]
    P --> X["Spill to durable storage"]
```

A system can combine all three: demand to control flow, rate limits to protect external services, and load shedding to preserve SLAs during prolonged overload.

## 10. How to choose capacity

Do not pick a capacity just because it is a round number or because heap looks plentiful. Determine:

1. Normal arrival rate and burst rate.
2. Actual consumer service rate, including variance and slow-downstream periods.
3. Maximum wait time acceptable to the business.
4. Average and peak retained memory size of an item.
5. Number of concurrent queues in the same process.
6. Policy when the queue is full.
7. Ability to replay or durably store data if it cannot be processed immediately.

### Estimating capacity to absorb bursts

If the burst arrival rate is \(\lambda_b\), service rate is \(\mu\), burst duration is \(t\), and the queue initially holds \(Q_0\) items, a preliminary minimum capacity to absorb the burst is:

\[
K \geq Q_0 + \max(0,\lambda_b-\mu)\,t.
\]

For example, the source surges to 1,200 events/second for 10 seconds, the consumer processes 900 events/second, and the queue starts empty:

\[
K\geq(1,200-900)\times10=3,000.
\]

A capacity of 3,000 barely absorbs that ideal burst, leaving no safety margin for variance, large items, or sudden consumer slowdowns. After the burst, the consumer needs time and spare capacity to drain the backlog before the next burst.

### Factoring in the memory budget

If each item retains an average of 8 KiB and capacity is 3,000:

\[
M\approx3,000\times8\ \text{KiB}\approx23.4\ \text{MiB}.
\]

If there are 20 such queues, estimated retained memory can approach 468.8 MiB, excluding workers, caches, in-flight payloads, and other overhead. You must calculate the **total budget across all queues**, not just individual queues in isolation.

## 11. Java example: ArrayBlockingQueue and LinkedBlockingQueue

Java provides different implementations:

- `ArrayBlockingQueue<E>`: array-backed bounded queue; capacity must be specified at creation.
- `LinkedBlockingQueue<E>`: linked queue; the no-argument constructor defaults capacity to `Integer.MAX_VALUE`, whereas passing a capacity creates a bounded queue.

The example below runs on JDK 17+:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class QueueCapacityDemo {
    public static void main(String[] args) throws InterruptedException {
        // Bounded queue: capacity = 2.
        ArrayBlockingQueue<Integer> bounded =
                new ArrayBlockingQueue<>(2);

        System.out.println(bounded.offer(10)); // true
        System.out.println(bounded.offer(20)); // true
        System.out.println(bounded.offer(30)); // false: queue full

        System.out.println("take=" + bounded.take()); // 10
        System.out.println(bounded.offer(30)); // true: space available

        // LinkedBlockingQueue with an explicitly bounded capacity.
        LinkedBlockingQueue<Integer> limitedLinked =
                new LinkedBlockingQueue<>(100);

        // No-arg constructor uses Integer.MAX_VALUE.
        // This is not infinite memory.
        LinkedBlockingQueue<Integer> practicallyUnbounded =
                new LinkedBlockingQueue<>();

        limitedLinked.offer(1);
        practicallyUnbounded.offer(1);

        System.out.println("bounded remaining="
                + bounded.remainingCapacity());
        System.out.println("limitedLinked remaining="
                + limitedLinked.remainingCapacity());
        System.out.println("unbounded configured remaining="
                + practicallyUnbounded.remainingCapacity());
    }
}
```

Save as `QueueCapacityDemo.java`, compile, and run:

```text
javac QueueCapacityDemo.java
java QueueCapacityDemo
```

Output:

```text
true
true
false
take=10
true
bounded remaining=0
limitedLinked remaining=99
unbounded configured remaining=2147483646
```

The remaining capacity of the last queue depends on how many elements have been inserted and Java's default limit. The key point is that the queue is still bounded by `Integer.MAX_VALUE` and heap; do not use the no-capacity constructor as a substitute for load management.

### `put`, `offer`, and `take`

With `BlockingQueue`:

- `put(x)` waits when the queue is full until space is available or the thread is interrupted.
- `offer(x)` returns `false` immediately if the element cannot be added.
- `offer(x, timeout, unit)` waits for a bounded duration and then returns the result.
- `take()` waits when the queue is empty until an element is available or the thread is interrupted.
- `poll(timeout, unit)` waits up to a duration to retrieve an element.

Choosing the API means choosing part of your flow-control policy. If using `put`, make sure the producer cannot block a worker needed for the consumer to make progress.

## 12. Queues in ThreadPoolExecutor

A queue is also part of a thread pool's scheduler. `ThreadPoolExecutor` typically evaluates in order:

1. If the current worker count is below `corePoolSize`, try to create a new worker.
2. Once core size is reached, try to place the task into the work queue.
3. If the queue cannot accept the task, try to create workers up to `maximumPoolSize`.
4. If the task cannot be queued or a worker created, invoke the rejection handler.

This creates a major difference between bounded and unbounded queues:

- With an **unbounded queue**, once core size is reached, tasks keep getting queued; the pool rarely has a reason to grow workers up to `maximumPoolSize`. Thus `maximumPoolSize` often does not take effect as expected.
- With a **bounded queue**, when the queue fills, the pool can spawn extra workers up to maximum size; if tasks still cannot be accepted, the rejection handler runs.

### Built-in rejection policies

| Policy | Behavior |
| --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` |
| `CallerRunsPolicy` | Thread calling `execute` runs the task itself if the executor is not shut down |
| `DiscardPolicy` | Drops the newly rejected task |
| `DiscardOldestPolicy` | Drops the head task from the queue and retries submitting the new task |

Discard policies can lose data. `CallerRunsPolicy` creates a form of backpressure by forcing the producer to do the work, though it can slow the calling thread and requires attention to shutdown behavior. `AbortPolicy` lets the application catch the error and decide whether to return an error, retry, or spill elsewhere.

### Bounded executor configuration example

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class BoundedExecutorDemo {
    public static void main(String[] args) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                4,                         // corePoolSize
                8,                         // maximumPoolSize
                30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(200),
                new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            for (int i = 0; i < 1_000; i++) {
                final int taskId = i;
                try {
                    executor.execute(() -> process(taskId));
                } catch (RejectedExecutionException rejected) {
                    // Application must decide: retry, fail,
                    // or store work into a durable queue.
                    System.err.println("rejected task=" + taskId);
                }
            }
        } finally {
            executor.shutdown();
        }
    }

    private static void process(int taskId) {
        // Replace with actual work.
        System.out.println("processing=" + taskId);
    }
}
```

The example shows a queue capacity of 200 and a pool that can scale from 4 to 8 workers before rejecting tasks. The exact number of accepted tasks at a given moment also depends on how fast workers complete; therefore, you should not expect a fixed rejection count on each run.

In data-processing systems, you should not merely log and drop rejected tasks if the data must be processed. There must be a contract with the caller or source: slow down, retry with backoff, durably store, or return a recoverable error.

## 13. Deadlock and starvation when queues fill

A bounded queue helps bound memory, but it can also cause deadlock if the producer blocks while the consumer has no opportunity to run.

For example, a thread pool with only two workers:

```text
Worker 1: producer -> put() into full queue -> BLOCK
Worker 2: producer -> put() into full queue -> BLOCK

Consumer tasks are also waiting to run in this exact pool.
No free workers remain to take items from the queue.
```

This is a dangerous situation when producers and consumers depend on the same small pool. Countermeasures can include:

- Use separate executors for producers and consumers.
- Avoid blocking enqueues inside workers if consumers need the same pool.
- Use `offer` with a timeout and handle failure results.
- Use semaphores or demand mechanisms to limit work before creating tasks.
- Ensure consumers always have capacity to run and drain the queue.

**Starvation** can also occur if one source monopolizes the queue or workers longer than others. A shared FIFO queue does not guarantee fairness across tenants; separate queues, quotas, weighted fair scheduling, or per-source limits may be needed.

## 14. Queues, ordering, and head-of-line blocking

FIFO preserves enqueue order within a queue, but it can also cause **head-of-line blocking**: a slow or stuck task at the head of the queue makes later tasks wait, even if they could run independently.

Example:

```text
Queue: [Task A: needs slow API] [Task B: fast compute] [Task C: fast compute]

Single consumer processing FIFO:
  A waits long -> B and C also wait
```

Solutions include separating queues by work type, using separate worker pools, letting the scheduler pick eligible tasks, or partitioning by key. However, if business rules require FIFO ordering, running B/C concurrently can alter completion order; you must clarify whether **arrival order**, **execution order**, and **output emission order** share the same guarantee.

## 15. Queues in distributed pipelines and recoverability

An in-process RAM queue is typically not durable. When the process dies, unprocessed items can be lost. When data must survive restarts, a durable queue or message broker may be required:

```mermaid
flowchart LR
    P["Producer"] --> B["Durable broker / log"]
    B --> C1["Consumer 1"]
    B --> C2["Consumer 2"]
    C1 --> A["Acknowledgement / offset"]
    C2 --> A
```

Durable queues store backlog on storage, support replay, and decouple producers/consumers across process or machine boundaries. However, they still have limits: disk, retention, quotas, network, broker throughput, and storage capacity.

Questions that must be defined:

- **Acknowledgement:** when is a message considered processed?
- **Retry/redelivery:** if a consumer fails, is the message redelivered?
- **Duplicates:** can reprocessing produce duplicate side effects?
- **Retention:** how long is data kept?
- **Consumer lag:** how is backlog in messages or offsets growing?
- **Ordering:** is ordering guaranteed per partition or across the entire topic?

A durable queue does not automatically guarantee end-to-end exactly-once semantics. If a consumer executes a side effect and crashes before ACKing, the message may be redelivered. Sinks need idempotency keys, transactions, or reconciliation mechanisms if required by business logic.

## 16. Observing and alerting on queues

Do not watch only the current item count. Watch trends, rates, and wait times too:

| Metric | Meaning |
| --- | --- |
| `queue_depth` | Number of waiting items |
| `queue_capacity` | Maximum capacity if bounded |
| `queue_utilization` | Fraction of capacity currently used |
| `enqueue_rate` | Rate at which producers insert data |
| `dequeue_rate` | Rate at which consumers remove data |
| `queue_wait_time` | Time an item spends in the queue |
| `rejected_total` | Number of rejected tasks/messages |
| `blocked_producer_time` | Time producers spent blocked while enqueuing |
| `consumer_lag` | Processing lag relative to the source position |
| `heap_used` / `allocation_rate` | Memory pressure caused by data and objects |

Warning signals:

- Queue utilization remains high and does not drop after bursts.
- `enqueue_rate` exceeds `dequeue_rate` over an extended period.
- p95/p99 queue wait exceeds the latency budget.
- Rejections, timeouts, or blocked producers increase rapidly.
- Heap/GC rises alongside queue depth.
- One partition or tenant exhibits abnormally high backlog compared to others.

If queue depth is low while latency remains high, the cause may lie in consumer processing time, network, or external services; do not increase capacity by default.

## 17. Applied exercises

### Exercise 1 — Calculate time to fill a queue

A source emits 1,500 events/second; the consumer processes 1,100 events/second. A bounded queue has capacity 8,000 and starts empty. If rates stay constant, roughly how long until the queue is full?

**Hint:** backlog grows at \(1,500-1,100=400\) events/second. Time is approximately \(8,000/400=20\) seconds.

### Exercise 2 — Estimate memory

A queue holds 25,000 items, each retaining an average of 12 KiB. Roughly how much payload memory is used?

**Hint:** \(25,000\times12\ \text{KiB}=300,000\ \text{KiB}\), approximately 293 MiB, excluding overhead and object graphs.

### Exercise 3 — Choose an overflow policy

A pipeline processes telemetry; newer values can replace older values for the same sensor on a dashboard. When the queue is full, should all items always be kept?

**Hint:** It depends on the contract. If only the latest state is needed, coalescing per sensor or drop-oldest can be suitable. If the data is used for auditing or historical analysis, all items must be preserved using durable storage or backpressure.

### Exercise 4 — Executor not spawning more workers

A `ThreadPoolExecutor` has core size 4, maximum size 20, and an unbounded queue. Why might the worker count stay around 4 when task backlog is large?

**Hint:** After reaching core size, the executor continues enqueuing because the queue always accepts tasks; it only creates workers above core size when it cannot enqueue. Hence maximum size typically goes unused.

### Exercise 5 — Empty queue but slow pipeline

Queue depth is near 0, yet p99 end-to-end latency is high. What should be checked?

**Hint:** Consumer processing time, I/O, locks, downstream services, scheduler wait, retries, and network. Larger capacity will not necessarily improve this.

## 18. Checklist for choosing and operating a queue

Before putting a queue into a pipeline, determine:

1. What are the normal, burst, and peak limits of producers and consumers?
2. How long must the queue absorb bursts?
3. What is the total memory budget across all queues?
4. What is the queue wait/latency budget?
5. Is the queue bounded or unbounded, and where is capacity configured?
6. When full, does the producer block, reject, drop, timeout, or spill?
7. Does the policy lose data or alter ordering?
8. Do producers and consumers share an executor, and is there a risk of deadlock?
9. Is fairness or isolation needed between tenants/partitions?
10. Does the queue need to persist across restarts?
11. How are retry, ACK, deduplication, and idempotency defined?
12. Which metrics/alerts detect growing backlog before resources run out?

## 19. Summary

A **bounded queue** limits waiting items and forces the system to make an explicit decision when full. An **unbounded queue** lets producers wait less, but can turn overload into backlog, latency, heap pressure, and eventually resource exhaustion. Both are only buffering mechanisms; neither increases the consumer's long-term processing capacity on its own.

Design capacity based on **arrival rate, service rate, bursts, memory budget, and latency limits**. When the queue fills, explicitly choose backpressure, block, reject, drop, or durable spill according to the data contract. Monitor queue depth alongside enqueue/dequeue rates, wait times, rejections, and heap to catch overload early.

A stable dataflow pipeline is not one with a huge queue, but one with **clear resource limits and predictable overload behavior**.
