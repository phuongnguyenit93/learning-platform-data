# Source Rate, Service Rate, and Bottlenecks

> **Key takeaway:** A pipeline can only sustainably process the amount of data that its internal stages are capable of serving. If a source emits faster than a stage for an extended period, data accumulates as backlog ahead of that stage. A buffer only absorbs temporary mismatches; to handle sustained overload, you must increase capacity at the bottleneck, throttle the source, limit admission, or define a rejection/drop policy.

This lesson belongs to the **Flow Control** chapter of the **DATAFLOW_PROGRAMMING** module. Its content connects source rate, processing rate, and bottlenecks with pipeline design, scheduling, backpressure, distributed processing, and implementations using Java `CompletableFuture` or Reactive Streams. The focus is on knowing how to measure rates accurately, find the stage limiting throughput, and choose a throttling approach suited to the data requirements.

## 1. Scenario: a source faster than one stage in the pipeline

Suppose a system receives order events and performs three sequential steps:

~~~mermaid
flowchart LR
    S["Source: 1,500 events/s"] --> V["Validate: 2,000/s"]
    V --> P["Price: 900/s"]
    P --> W["Write: 1,400/s"]
    W --> O["Output"]
~~~

The source sends an average of 1,500 events/second. The validation step can process 2,000/second, the pricing step only processes 900/second, and the write-result step processes 1,400/second.

Even though the first and last steps have higher capacity, the sequential pipeline cannot sustain a throughput of 1,500/second because the pricing step can only serve 900/second. If the source keeps sending 1,500/second, the queue before the pricing step grows by an average of about 600 events/second.

~~~text
Source      → Validate       → Price          → Write
1,500/s        2,000/s          900/s            1,400/s
                                  ▲
                                  │
                             Bottleneck
~~~

As the queue grows, the system may still respond quickly during the first few seconds because the buffer has space. Then latency rises, memory grows, and eventually the queue may fill up. Without an overload policy, a rate problem becomes a system-wide failure.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish between arrival rate, service rate, throughput, latency, utilization, and backlog.
2. Calculate queue growth rate when the source and consumer have different speeds.
3. Identify the bottleneck in a multi-stage pipeline.
4. Use Little's Law to relate throughput, residence time, and the number of items in progress.
5. Choose how to increase capacity, limit concurrency, batch, buffer, or apply backpressure.
6. Design behavior when the source cannot slow down and the queue reaches its limit.

## 2. Quantities to measure

Do not just ask "how many requests can the system handle?". Each quantity describes a different aspect:

| Quantity | Symbol | Meaning | Common units |
| --- | --- | --- | --- |
| **Arrival rate** | \(\lambda\) | Number of items arriving per unit of time | event/s, request/s |
| **Service rate** | \(\mu\) | Serving capacity of a stage | event/s |
| **Throughput** | \(X\) | Number of items actually completed per unit of time | event/s |
| **Latency** | \(W\) | Time an item spends passing through the system or a stage | ms, s |
| **Backlog / queue depth** | \(Q\) | Number of items waiting to be processed | event |
| **Work in progress (WIP)** | \(L\) | Total items waiting and currently being processed | event |
| **Utilization** | \(\rho\) | Fraction of serving capacity currently in use | % |

In a stable system without data loss and without long-term inventory drift, long-term throughput approximately equals arrival rate. If the source feeds more than the processing capacity, throughput cannot keep rising with the source; the difference becomes backlog or gets rejected/dropped.

### 2.1. Arrival rate and service rate

- **Arrival rate** describes the speed at which data arrives. It can vary by hour, tenant, or event type.
- **Service rate** describes the processing capability of a stage when it has sufficient work and resources.
- **Throughput** is the actual completed output. When the system lacks input, throughput can be lower than service capacity; when overloaded, throughput is capped while the queue grows.

For example, a worker takes an average of 5 ms to process one event. If processed sequentially and ignoring overhead, the theoretical capacity is approximately:

\[
\mu = \frac{1}{0.005} = 200\ \text{event/s}.
\]

This number is an estimate based on service time. I/O, garbage collection, locks, network, and service-time distribution can make actual capacity lower.

### 2.2. Utilization is not throughput

With a simple single-server model, utilization can be estimated as:

\[
\rho = \frac{\lambda}{\mu}.
\]

If \(\lambda=160\) event/s and \(\mu=200\) event/s, then \(\rho=0.8\), meaning roughly 80% of capacity is in use under the assumed model.

As utilization approaches 100%, a small burst or processing-time variance can cause the queue to grow rapidly. High utilization does not automatically mean the system is failing, but queue depth and latency should be observed simultaneously.

## 3. How does a queue grow when rates are unbalanced?

Let:

- \(A(t,\Delta)\): number of items arriving in interval \(\Delta\).
- \(C(t,\Delta)\): number of items processed in the same interval.
- \(Q(t)\): number of items waiting at time \(t\).

With an unbounded queue and no drops, backlog is approximated by:

\[
Q(t+\Delta) = \max(0,\ Q(t)+A(t,\Delta)-C(t,\Delta)).
\]

If rates are steady, with the source emitting \(\lambda\) items/second and the consumer serving \(\mu\) items/second:

- When \(\lambda < \mu\), the queue has a chance to drain after bursts and the system can remain stable.
- When \(\lambda = \mu\), there is no headroom to recover if bursts or fluctuations occur.
- When \(\lambda > \mu\) persists, backlog grows on average at roughly \(\lambda-\mu\) items/second.

For example, if the source emits 1,500 events/s and the consumer processes 900 events/s:

\[
r_{\text{growth}} = 1500 - 900 = 600\ \text{event/s}.
\]

After 10 seconds, the queue grows by about 6,000 events if nothing else changes and the queue was initially empty.

**Stability conditions must be evaluated over the long term and realistic workloads.** A system may process faster than the source on average and still overflow its buffer during short bursts.

### 3.1. When the consumer recovers

If the source emits 1,000 events/s and the consumer, after recovery, can process 1,400 events/s, the spare capacity available to drain the backlog is:

\[
1400 - 1000 = 400\ \text{event/s}.
\]

If the queue currently holds 8,000 events, the ideal time to clear the backlog is:

\[
t = \frac{8000}{400} = 20\ \text{seconds}.
\]

This is an estimate under the assumption of steady rates, no new bursts, and no other limits. If the consumer only processes just enough to match the arrival rate, accumulated backlog will not disappear on its own.

## 4. Bottlenecks in a multi-stage pipeline

For sequential stages, the pipeline's capacity is typically bounded by the stage with the lowest service capacity:

\[
\mu_{\text{pipeline}} \leq \min(\mu_1,\mu_2,\ldots,\mu_n).
\]

Example:

| Stage | Service capacity |
| --- | ---: |
| Validate | 2,000 event/s |
| Enrich | 1,600 event/s |
| Price | 900 event/s |
| Persist | 1,400 event/s |

The current bottleneck is Price, so the ideal maximum throughput of the pipeline does not exceed 900 events/s if every event must pass through all four stages.

If you optimize Validate from 2,000 to 3,000 events/s, overall throughput remains limited by Price. If you raise Price to 1,800 events/s, Persist at 1,400 events/s can become the new bottleneck.

**Bottlenecks can shift** after each optimization. Therefore, you must re-measure the entire pipeline after changing a stage.

### 4.1. Queues typically form ahead of the bottleneck

~~~mermaid
flowchart LR
    A["Stage A<br/>2,000/s"] --> Q["Growing queue"]
    Q --> B["Stage B<br/>900/s"]
    B --> C["Stage C<br/>1,400/s"]
~~~

The queue before Stage B grows because A feeds data faster than B consumes it. Queues at other locations may be smaller or even empty.

In complex systems, where a queue grows is a useful clue, but not sufficient to conclude the root cause. B might be slow due to CPU, I/O, locks, connection pools, downstream dependencies, or because certain data types have higher cost.

## 5. Multiple sources feeding a single stage

If multiple sources send to a single consumer, the total arrival rate is the sum of the sources' rates:

\[
\lambda_{\text{total}} = \sum_{i=1}^{n}\lambda_i.
\]

For example, three tenants send 300, 250, and 400 events/s respectively:

\[
\lambda_{\text{total}} = 300+250+400=950\ \text{event/s}.
\]

If the consumer serves 800 events/s, backlog grows by an average of 150 events/s while the rates hold steady.

The total rate is not always evenly distributed. One tenant or hot key can consume most of the capacity, causing other tenants to wait long even when total throughput appears sufficient.

Common countermeasures include:

- Per-tenant quotas or rate limits.
- Partitioning by key to distribute load.
- Fair scheduling across sources.
- Limiting the number of concurrent tasks per tenant.
- Monitoring queue depth and latency per source/partition.

If fairness must be guaranteed, a single global FIFO queue served by workers may be insufficient when one source produces large bursts. Separate queues, weighted fair queuing, or admission control may be needed.

## 6. Little's Law: throughput, latency, and items in progress

Little's Law relates three quantities in a stable system:

\[
L = \lambda W
\]

Where:

- \(L\): average number of items in the system (waiting + being processed).
- \(\lambda\): long-term throughput/arrival rate of the stable system.
- \(W\): average time an item spends in the system.

For example, if a pipeline completes 400 events/s and each event stays in the system for an average of 250 ms:

\[
L = 400 \times 0.25 = 100\ \text{events}.
\]

On average, about 100 events are waiting or being processed.

If you want to maintain 400/s throughput while latency increases to 1 second, average WIP rises to about 400 events. That is why increasing queue depth or wait time can cause the number of items retained in memory to grow sharply.

**Applicability conditions:** the system must be in a steady state over the measurement interval, the quantities must be measured consistently, and there must be no unbounded inventory growth or drain. Do not use this formula to claim that an unboundedly growing queue is stable.

## 7. How to identify bottlenecks in practice

Do not look only at CPU or total throughput. Observe simultaneously:

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Queue ahead of a stage grows continuously | That stage serves slower than incoming data | Service time, CPU, I/O, locks, downstream |
| High worker busyness, growing queue | Insufficient processing capacity at the stage | Optimize algorithm or increase workers carefully |
| Low CPU but high latency | Waiting on network, database, locks, or connections | Trace individual calls, pool saturation |
| Low throughput despite queued data | Workers are not scheduled or are blocked | Scheduler, thread pool, deadlock, blocking calls |
| Queue oscillates with bursts | Uneven source emission or consumer idle periods | Burst envelope, batching, buffering, demand |
| One hot partition, other partitions idle | Skewed key distribution | Key skew, partition strategy, hot-key handling |
| Retries rising along with queue depth | Downstream errors amplifying load | Retry policy, exponential backoff, circuit breaker |

A sound measurement workflow:

1. Record arrival rate at ingress.
2. Record service rate and processing time at each stage.
3. Monitor queue depth, high-water mark, and wait time.
4. Measure CPU, memory, I/O, connection pools, and active worker count.
5. Use traces to determine which stage time is spent in.
6. Test with gradually increasing load and controlled bursts.
7. Optimize the suspected bottleneck stage, then re-measure the entire system.

## 8. Ways to address bottlenecks

No single optimization fits every pipeline. Choose based on the measured cause.

| Measure | When appropriate | Trade-offs |
| --- | --- | --- |
| Algorithm optimization | CPU or per-event work is too high | Implementation effort, must preserve results |
| Increase concurrency | Independent tasks, mostly I/O-bound | Increases memory, connections, and contention |
| Scale out | Work can be partitioned by key | Network, coordination, and infrastructure cost |
| Batching | Multiple items can share a single I/O call | Increases latency waiting for a full batch |
| Caching | Repeated data with clear invalidation rules | Memory, stale data, cache misses |
| Early data reduction | Filtering allowed by business rules | Must ensure required data is not dropped |
| Rate limit / admission control | Need to protect downstream | Sources are delayed or rejected |
| Backpressure | Source can cooperate to slow down | Can propagate latency upstream |
| Durable queue | Need to retain data during consumer outages | I/O, retention, and operational complexity |

### 8.1. Increasing concurrency does not always increase capacity

If a stage is I/O-bound with many independent requests, increasing concurrent tasks can raise throughput. However, if the stage already saturates CPU or the database, adding workers can worsen contention and increase latency.

For example, a service has 10 database connections and each task needs one connection. Raising concurrency from 10 to 100 does not give the database 100 connections; the extra tasks just wait on the connection pool and consume memory.

### 8.2. Optimize the bottleneck first

If stage capacities are 2,000, 900, and 1,400 events/s respectively, optimizing the first stage to 3,000 events/s does not increase throughput. Prioritize measuring and improving the 900/s stage first.

After that stage rises to 1,600/s, the final stage at 1,400/s becomes the limit. Only then should subsequent efforts focus on the final stage.

## 9. Buffers: absorb bursts, cannot fix sustained overload

A buffer helps when source and processing rates differ **for a short period**.

Suppose a queue is empty, capacity is 10,000 events, the source emits 1,500/s, and the consumer processes 1,000/s. Backlog grows at 500/s. Ideal time until the queue fills:

\[
t_{\text{full}} = \frac{10000}{1500-1000}=20\ \text{seconds}.
\]

If the source drops to 700/s after 5 seconds, the consumer can drain the remaining backlog. But if the positive mismatch persists indefinitely, a finite queue will eventually fill up.

When the queue is full, you must choose an explicit policy:

- Block upstream if the source can wait.
- Reject new requests.
- Drop newest or oldest items according to business semantics.
- Write data to a durable queue or external storage.
- Increase consumer capacity.
- Open a circuit breaker or signal overload.

Do not use an unbounded buffer to mask a bottleneck. That merely shifts the failure from the queue to memory and delays problem detection.

## 10. Backpressure: throttling based on consumption capacity

Backpressure allows downstream to express its capacity to accept more data so upstream does not send beyond granted demand.

In Reactive Streams, `Subscription.request(n)` requests the publisher to send up to `n` additional items based on demand. This is an item count, **not** a rate limit of `n` items per second.

~~~mermaid
flowchart RL
    S["Source"] --> P["Pipeline"]
    P --> C["Consumer"]
    C -. "request(n) / demand" .-> P
    P -. "throttle" .-> S
~~~

When the source supports pull or can pause, backpressure can propagate backward to reduce its rate. However, with push-only devices or systems, an adapter cannot force the source to stop. In that case, you still need a bounded buffer, durable queue, sampling, drop, or reject policy.

### 10.1. Backpressure and rate limiting are different

- **Backpressure:** coordinates the number of items allowed in transit according to downstream's current demand.
- **Rate limiting:** enforces a rate over time, e.g., at most 500 requests/second.
- **Buffering:** holds items that have arrived but have not yet been processed.
- **Load shedding:** drops or rejects part of the load when capacity is exceeded.

A system may use all four: rate limiting at the edge, backpressure inside the pipeline, small buffers to absorb bursts, and load shedding when sources exceed their contract.

## 11. Concurrency limits and service time

If a stage takes an average of \(S\) seconds per task and has \(c\) independent workers, simple theoretical capacity can be estimated as:

\[
\mu \approx \frac{c}{S}.
\]

For example, 8 workers each taking 40 ms per task:

\[
\mu \approx \frac{8}{0.04}=200\ \text{task/s}.
\]

This is an approximate model assuming independent workers and no shared-resource contention. If the workers share a database capped at 100 queries/s, actual capacity remains bounded by the database.

Concurrency limits protect:

- Memory of running tasks.
- Connection counts to external services.
- Thread pools and schedulers.
- CPU and I/O.
- Number of requests awaiting results.

Do not spawn a future or task for every incoming item if the source can emit unboundedly. Use a bounded executor, semaphore, concurrency limit, or demand-aware publisher.

## 12. Batching and partitioning

### 12.1. Batching

Batching groups multiple items into a single processing operation:

~~~text
Without batching:
event 1 → write
event 2 → write
event 3 → write

Batch size = 3:
[event 1, event 2, event 3] → single write
~~~

Batching reduces database, network, or serialization overhead when each call carries a fixed cost. However, large batches increase wait time to accumulate enough data, memory usage, and latency. You can flush on either of two conditions: reaching the item count or hitting a timeout.

### 12.2. Partitioning

Partitioning splits data by key so multiple workers process in parallel:

~~~mermaid
flowchart LR
    I["Input stream"] --> P["Partition by orderId"]
    P --> A["Worker 1"]
    P --> B["Worker 2"]
    P --> C["Worker 3"]
    A --> O["Output"]
    B --> O
    C --> O
~~~

Partitioning can increase throughput when partitions are independent. But if one key generates most of the load, the worker handling that hot key remains a bottleneck. You need to measure load distribution, handle hot keys, and preserve ordering per key if required by business logic.

## 13. Java: bounding pending work with a bounded executor

`CompletableFuture` helps express asynchronous steps and dependencies. However, creating a future for every item and submitting it to an unbounded executor can grow memory and queue depth.

The Java 17 example below uses a thread pool with a bounded queue and **CallerRunsPolicy** to apply backpressure onto the submitting thread when the pool and queue are full:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class BoundedWorkQueue {
    public static void main(String[] args) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            4,                      // core threads
            4,                      // max threads
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(200),
            new ThreadPoolExecutor.CallerRunsPolicy()
        );

        try {
            for (int i = 0; i < 1_000; i++) {
                final int id = i;

                CompletableFuture
                    .supplyAsync(() -> process(id), executor)
                    .thenAccept(result -> System.out.println(result));
            }
        } finally {
            executor.shutdown();
        }
    }

    static String process(int id) {
        // Replace with actual work.
        return "done-" + id;
    }
}
~~~

In the example, at most 4 tasks run concurrently and the waiting queue has a capacity of 200. When the queue is full, **CallerRunsPolicy** makes the thread calling `execute` run the task itself, slowing down the submission rate. This is a simple form of feedback; be careful if the submitting thread is an event loop or latency-sensitive thread.

**shutdown()** does not wait for all futures to finish. Real applications need to track important futures and wait for completion using **allOf**, **join**, or an appropriate lifecycle mechanism before exiting the process. This example focuses on the bounded queue, not a full lifecycle management pattern.

## 14. Reactive Streams: tuning inner tasks and prefetch

With Project Reactor, **flatMap** provides an overload to limit concurrency and prefetch:

~~~java
import reactor.core.publisher.Flux;

Flux<Result> results = source.flatMap(
    item -> processAsync(item),
    16,  // at most 16 active inner Publishers concurrently
    8    // prefetch per inner under the Reactor contract
);
~~~

**source**, **Result**, and **processAsync** are defined by the application. This limit prevents opening an unbounded number of inner Publishers. However:

- Concurrency does not directly set a requests-per-second limit.
- Prefetch is the number of items requested ahead based on demand, not the capacity of the entire pipeline.
- If **processAsync** itself creates a huge list, the concurrency limit does not prevent that expansion.
- If an external source is push-only, the adapter still needs an overflow policy.
- If work is constrained by a shared service, raising concurrency excessively can slow that service down further.

You can use **limitRate** to split demand into smaller chunks in Reactor; it shapes how requests are issued in batches, not as a fixed per-second rate limiter. If a quota of 500 requests/s is needed, a separate time-based rate limiter must be used.

## 15. Rate limiting and admission control

Rate limiting protects a service from sources sending too fast. A common algorithm is the **token bucket**:

- The bucket has a maximum capacity of B tokens.
- Tokens are replenished at a rate of r tokens/second.
- Each request consumes one or more tokens.
- If there are not enough tokens, the request must wait or be rejected according to policy.

~~~mermaid
flowchart LR
    R["Incoming request"] --> C{"Tokens available?"}
    T["Refill r tokens/s"] --> B["Token bucket"]
    B --> C
    C -->|"Yes"| A["Accept"]
    C -->|"No"| D["Wait / Reject"]
~~~

A token bucket allows short bursts up to the bucket capacity while limiting the long-term rate. This is a system-edge tool; it does not automatically solve internal bottlenecks if one request has a vastly different processing cost from another.

**Admission control** can additionally consider queue depth, active worker count, tenant quotas, and downstream health to decide whether to accept, delay, or reject new work.

## 16. Practice exercise: find the bottleneck and choose a throttling approach

An event-processing pipeline has these specifications:

| Component | Rate |
| --- | ---: |
| Source | 1,200 event/s |
| Validate | 1,800 event/s |
| Enrich | 700 event/s |
| Persist | 1,000 event/s |

The queue before each stage is initially empty. Assume steady rates, all events pass through all three stages, and no drops occur yet.

**Tasks:**

1. Identify the bottleneck and the ideal maximum throughput of the pipeline.
2. Calculate the queue growth rate ahead of Enrich.
3. If the buffer before Enrich has a capacity of 14,000 events, roughly how long will it take to fill if rates remain unchanged?
4. If Enrich is scaled up to 1,300 events/s, which stage is the new bottleneck?
5. List two measures to absorb bursts and two measures to handle sustained overload.
6. Why does merely increasing the buffer not solve the problem when the source continues to outpace the bottleneck?

<details>
<summary>Solution hints</summary>

The initial bottleneck is Enrich at 700 events/s, so ideal maximum throughput cannot exceed 700 events/s. The source supplies 1,200/s, so the queue before Enrich grows at:

\[
1200 - 700 = 500\ \text{event/s}.
\]

Time to fill the buffer:

\[
t = \frac{14000}{500}=28\ \text{seconds}.
\]

After Enrich rises to 1,300/s, Persist at 1,000/s becomes the new bottleneck. Measures to absorb bursts include bounded buffers and batching. Measures for sustained overload include increasing bottleneck capacity, backpressure/rate limiting if the source cooperates, scaling out, or admission control. Increasing the buffer only delays when it fills while arrival rate remains higher than service rate.

</details>

### Self-check questions

1. **What happens when arrival rate stays higher than service rate over time?** Backlog grows or the system must reject/drop/throttle data.
2. **What typically bounds the throughput of a sequential pipeline?** The stage with the lowest service capacity, under the pipeline's assumptions.
3. **Does a buffer increase processing capacity?** No; a buffer absorbs temporary rate mismatches.
4. **How does backpressure differ from rate limiting?** Backpressure coordinates based on consumer demand; rate limiting enforces a time-based rate cap.
5. **Which quantities does Little's Law relate?** Average WIP, throughput, and average residence time.
6. **Does increasing concurrency always increase throughput?** No; shared resources can become the bottleneck.
7. **Is `limitRate` a requests-per-second limit?** No; it shapes how demand is issued in batches.

## 17. Key terms to remember

| Term | Meaning |
| --- | --- |
| **Arrival rate** | Rate at which items arrive at the system |
| **Service rate** | Processing capacity of a stage |
| **Throughput** | Actual completion rate of items |
| **Latency** | Time an item stays in a stage or the whole system |
| **Backlog** | Items that have arrived but have not yet been processed |
| **Bottleneck** | The stage limiting pipeline throughput |
| **Utilization** | Fraction of service capacity currently in use |
| **Little's Law** | Relation \(L=\lambda W\) in a stable system |
| **Backpressure** | Throttling items sent based on demand |
| **Rate limiting** | Limiting rate over time |
| **Admission control** | Deciding whether to accept, delay, or reject load |
| **High-water mark** | Highest observed queue depth |

## 18. Conclusion

Source rate, service rate, and throughput are related concepts, but not identical. When arrival rate exceeds the service rate of a stage, backlog grows ahead of that stage; in a sequential pipeline, the bottleneck limits end-to-end throughput and can shift after optimization.

Buffers help absorb bursts, while backpressure and rate limiting help regulate incoming data volume. To handle sustained overload, you need to improve capacity at the bottleneck, distribute work appropriately, bound concurrency, and define policies for when the source exceeds capacity. Measuring queue depth, latency, throughput, and resources together helps pinpoint the true cause and avoid optimizing the wrong place.
