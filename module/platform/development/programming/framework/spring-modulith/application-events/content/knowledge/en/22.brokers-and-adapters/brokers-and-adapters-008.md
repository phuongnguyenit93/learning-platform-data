# Backpressure

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable modules to communicate via publishers, listeners, and adapters to brokers. When the rate of event production exceeds the processing rate, pending work accumulates in executors, the publication registry, the broker, or consumers. **Backpressure** is how the system regulates intake and processing rates so load does not exceed the capacity of downstream components.

Backpressure does not make a system faster. It helps the system react in a controlled way when load spikes, downstream dependencies slow down, or a broker is temporarily unavailable. The goal is to keep latency and backlog within operational bounds, protect resources, and maintain business event delivery commitments.

## 1. Understanding the Backpressure Problem

An event flow typically spans multiple legs:

1. A request or business task creates an event.
2. The publisher emits an application event.
3. Internal listeners receive and process it, or the publication is persisted for later processing.
4. The externalization adapter dispatches the event to the broker.
5. The broker stores and distributes the message.
6. The consumer receives, processes, and acknowledges the message.
7. The consumer may emit follow-up events or call other services.

Each leg has finite processing capacity. If a publisher produces 1,000 events per second while a consumer only processes 600 events per second, backlog grows by roughly 400 events per second during that load period. If this persists, queues, databases, memory, or broker storage will eventually run out.

The relationship between arrival rate, processing rate, and backlog can be pictured as:

```
Backlog rate of change ≈ incoming event rate - processed event rate
```

- If the arrival rate is lower than the processing rate, backlog tends to shrink.
- If the two rates are roughly equal, backlog may stabilize, leaving little headroom for bursts.
- If the arrival rate exceeds the processing rate over an extended period, backlog continues to grow.
- If the consumer stops completely, the broker or publication store must hold the work until recovery, within capacity and retention limits.

Backpressure is the set of mechanisms regulating this relationship. It can slow producers, limit concurrent in-flight work, adjust how many messages consumers fetch, pause message consumption, reject new load, or divert work into durable queues.

## 2. Distinguishing Backpressure, Buffering, and Load Shedding

These mechanisms are related but solve different problems:

| Mechanism | Behavior | When appropriate |
|---|---|---|
| Backpressure | Regulates the rate or volume of work allowed to proceed | Consumers can still process but load must be bounded |
| Buffering | Holds work for later processing | Short-term bursts occur and sufficient storage exists |
| Load shedding | Rejects or drops a portion of load | The system must protect resources when unable to accept more |
| Retry | Re-attempts failed work | Errors are likely transient and retry policy is bounded |
| Scaling | Increases processing capacity with more resources or instances | The bottleneck is scalable and downstream has spare capacity |

Buffering only postpones processing time. An unbounded queue can mask overload temporarily and later cause memory or disk failures. Immediate retries can amplify load even further. Scaling consumers will not help if the database, an external API, or broker partitions are already the bottleneck.

Reliable systems typically combine mechanisms: bounded buffers, backpressure, backoff retries, admission control, and backlog alerting.

## 3. Finding Where Backlog Actually Accumulates

Do not monitor only the message count on the broker. In Spring Modulith, load can pile up across multiple layers:

| Layer | Signs | Resources potentially impacted |
|---|---|---|
| Request and publisher | Slow requests, many events emitted in one transaction | Request threads, transactions, connection pools |
| Async executor | Task queue grows, threads stay busy long, tasks get rejected | Heap, threads, CPU |
| Publication registry | Incomplete publications grow and age | Database, indexes, storage capacity |
| Externalization adapter | Slow message sends, connection failures, or slow confirmations | Connections, buffers, publication backlog |
| Broker | Consumer lag, queue depth, or disk usage increases | Broker capacity, I/O, retention |
| Consumer | Processing latency rises, in-flight messages increase | Thread pools, database pools, downstream APIs |
| Downstream services | Timeouts, rate limits, open circuit breakers | Connections, quotas, external service capacity |

Measure backlog at each leg and identify the stage with the lowest processing rate. For instance, a broker may ingest messages very quickly while the consumer writes to the database slowly. Speeding up the producer or increasing publish attempts will only enlarge the broker backlog.

## 4. Measuring Load Before Choosing Limits

Before setting queue sizes or concurrency, understand the real workload:

- Average and peak event rates over different intervals.
- Number of listeners or consumers receiving each event.
- Average and worst-case payload sizes.
- Average, p95, and p99 processing latencies.
- Error rates, retries, and downstream outage durations.
- Available instances, threads, partitions, and connections.
- Maximum backlog and processing delay tolerated by the business.

A simple calculation helps estimate capacity. If one consumer processes 50 events per second on average and 8 independent consumers share load evenly, theoretical capacity is around 400 events per second. Effective capacity is usually lower due to transactions, locks, network, GC, retries, and competing tasks.

Track both throughput and latency. Throughput can stay high while latency climbs because messages wait long before being processed. For business events, the age of the oldest pending publication or message is often a stronger signal than total message count.

## 5. Bounding In-Application Queues

Asynchronous listeners keep the publisher from waiting for all listener work. However, async merely shifts waiting from the request thread to an executor. If the executor uses an unbounded queue, the system can still accumulate an unbounded number of tasks.

Configure executors with:

- Minimum and maximum thread counts suited to CPU, I/O, and downstream capacity.
- A bounded queue to cap waiting tasks.
- A task rejection policy when the queue is full.
- Metrics for active threads, queue size, completed tasks, and rejected tasks.
- Shutdown rules so queued work is processed or durably preserved per design.

Example configuring an executor with a bounded queue:

~~~java
import java.util.concurrent.ThreadPoolExecutor;

@Configuration
@EnableAsync
class EventExecutorConfiguration {

    @Bean("eventExecutor")
    ThreadPoolTaskExecutor eventExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("event-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        return executor;
    }
}
~~~

These are illustrative values, not default settings or fixed recommendations for every application. You must import `java.util.concurrent.ThreadPoolExecutor` when using `AbortPolicy`, and select executors suited to actual listeners.

When the queue fills, `AbortPolicy` signals task rejection. Subsequent behavior must align with the event delivery contract. Never swallow exceptions or mark a publication completed if the listener did not succeed.

Other policies carry their own trade-offs:

- **CallerRunsPolicy:** the calling thread executes the task, naturally slowing down the producer. This can create natural backpressure, though if the caller is a request thread or holds an open transaction, request duration and transaction load can rise.
- **DiscardPolicy / DiscardOldestPolicy:** drops tasks. Only suitable for droppable data under an explicit business policy, such as skippable telemetry updates. Never use arbitrarily for critical business events requiring reliable delivery.
- **AbortPolicy:** rejects explicitly. The application must let the error propagate to where it can be retried or handled; ensure the publication registry and transaction reflect the true outcome.

For critical business events, an in-memory queue is not durable storage. If the process stops, queued tasks may be lost. Use the publication registry or broker as the durable work store according to the chosen architecture.

## 6. Limiting Listener Concurrency

Adding more threads does not mean unlimited throughput. Listeners can be constrained by connection pools, row locks, external APIs, or an aggregate requiring sequential processing.

Size concurrency to downstream resource capacity:

- If a listener reads/writes a database, concurrency must fit the connection pool and database load capacity.
- If a listener calls a quota-limited API, cap concurrency and call rate within service quotas.
- For CPU-bound processing, adding threads beyond core count can increase context switching rather than throughput.
- If events for the same aggregate require ordering, avoid processing those events concurrently in ways that break business order.
- If one event type is much slower than others, consider separate executors or queues so one workload does not starve all capacity.

You can use semaphores or bulkheads to cap calls to a downstream system. Circuit breakers stop calls during prolonged downstream failures; the system can then pause consumers, retry with backoff, or hold messages in the broker.

## 7. Backpressure at the Broker and Consumer

Brokers generally offer consumer-side throttling mechanisms. Exact names and settings depend on the transport.

### Kafka

With Kafka, consumers read messages in batches and manage offsets. Factors to consider:

- Partition count caps maximum parallelism within a consumer group according to partition assignment.
- More consumers than partitions do not automatically add parallel processing capacity.
- Batch sizes and fetched record counts must fit available memory and processing time.
- Commit offsets only after messages have been processed according to the application's required delivery guarantee.
- When a consumer falls behind, lag increases; partitions can be paused or poll rates reduced depending on adapter design.
- Hot partitions or skewed key distributions can overload one consumer while others sit idle.

When per-aggregate ordering matters, keys are typically based on aggregate IDs. However, partition keys must be chosen balancing both ordering needs and load distribution.

### RabbitMQ

With RabbitMQ, consumer prefetch limits how many unacknowledged messages the broker delivers to a consumer. Prefetch that is too high can pile messages onto a slow consumer; prefetch that is too low can hurt throughput under high processing latency.

Tune prefetch based on processing time, consumer count, message size, and downstream capacity. Use appropriate acknowledgements so the broker removes messages from queues only after consumers finish per policy. On consumer errors, explicitly define requeue, retry queue, or dead-letter behavior; continuous requeuing can cause hot loops.

### Other Transports

With JMS or other adapters, look for equivalent controls such as receive timeouts, batch sizes, prefetch, concurrent consumers, acknowledgements, and pause/resume. Do not assume all brokers share the same semantics or that a similarly named setting means the same thing.

## 8. Throttling the Producer Rate

When consumers hit their limits, the producer side needs to recognize the system cannot accept infinite work. Several options exist:

**Admission control at the request boundary.** Limit how many requests or tasks can emit events in a given window. When overloaded, return retryable responses like `429` or `503` with appropriate retry guidance if it is a public API.

**Rate limiting.** Cap rates by tenant, event type, or emission source. This helps when one noisy source creates spikes impacting other sources.

**Batching and coalescing.** Combine multiple small updates into one summary event if business semantics permit. For overwritable state data, sometimes only the latest state needs publishing rather than every intermediate state. Do not coalesce events where every state transition has business meaning.

**Separating load by priority.** Events serving core transactions may need dedicated queues and quotas separate from analytics or telemetry events. Prevent low-priority load from exhausting resources needed by critical flows.

**Pausing or slowing emitting jobs.** For background jobs, schedulers, or batch importers, reduce batch sizes, increase intervals, or pause new work intake when backlog crosses thresholds.

Never apply load shedding to critical events without explicit business rules. If rejection is unavoidable, define how callers will retry and whether publications are persisted durably.

## 9. Publication Registry and Durable Backlog

Spring Modulith's Event Publication Registry tracks publications to listeners. When listeners run asynchronously or fail, incomplete publications can remain for visibility and recovery per configuration.

The registry helps protect inter-module event delivery, but it is not an automatic system-wide rate limiter. If listeners process slower than events are created, incomplete publications will accumulate. Set resource limits, monitor backlog age, and define recovery policies.

Aspects to manage:

- Database storage allocated for publications.
- Publication write throughput and completion update speed.
- Indexes and queries for locating incomplete publications.
- Retention policies for completed publications.
- Alerts when the oldest publication age exceeds SLOs.
- Resubmit policies with backoff and bounds.
- Handling permanently failed publications or unreadable payloads.

Never delete incomplete publications solely to shrink backlog. Before cleanup, verify whether the event was already processed, can be recovered, or requires an exception-handling workflow.

## 10. Backoff Retries and Avoiding Retry Storms

When downstream services are slow or down, immediate retries can worsen the outage. Thousands of messages retrying simultaneously create a retry storm, exhausting threads, connections, and quotas.

A retry policy should include:

- Maximum retry attempts or a retry deadline.
- Exponential backoff to widen intervals between attempts.
- Jitter to keep multiple consumers from retrying at the exact same instant.
- Classification between retryable and non-retryable errors.
- Dead-letter queues or quarantine zones for messages requiring investigation.
- A replay procedure after fixing the root cause.

Example bounded exponential backoff:

```
delay(n) = min(maxDelay, initialDelay × 2^n) + jitter
```

Actual values must be capped and aligned with SLOs. Retries must never mask permanent errors or leave messages trapped indefinitely without alerts.

If a consumer executes a side effect and fails before acknowledging, the message may be redelivered. Consumers must be idempotent so repeated handling does not duplicate side effects. When failures stem from downstream overload, circuit breakers or pausing consumers can be more effective than continuing retries.

## 11. Isolating Flows and Containing Failures

A slow consumer can affect other events if all share the same executor, queue, or partition. Impact can be reduced by:

- Separating queues for event groups with distinct load profiles.
- Using dedicated executors for CPU-bound vs. I/O-bound listeners.
- Capping concurrency per downstream dependency.
- Using bulkheads so one failing service cannot exhaust all threads.
- Enforcing quotas per tenant or source.
- Prioritizing events with stricter SLOs.

However, splitting queues adds operational overhead: configuration, ACLs, dashboards, retention, and dead-letters. Split only when differences in priority, load, ordering, or reliability are clear enough to justify it.

## 12. Measuring and Alerting on Backpressure

Monitor both arrival rates and processing rates. Looking solely at queue depth does not reveal whether backlog is draining or growing.

| Metric | Meaning |
|---|---|
| Event ingress rate | Rate at which publishers emit events |
| Event completion rate | Rate at which listeners or consumers complete |
| Queue depth / publication backlog | Volume of pending work |
| Age of oldest message/publication | Age of the oldest pending work item |
| Consumer lag | Distance between latest message position and consumer processed position |
| Processing latency p95/p99 | Processing duration at upper percentiles |
| In-flight messages | Messages currently processing or unacknowledged |
| Executor active threads / queue size | Utilization and pressure on executors |
| Rejected task count | Tasks rejected due to capacity exhaustion |
| Retry and dead-letter rate | Frequency of failures and messages needing investigation |
| Database pool wait / lock wait | Database contention on the consumer side |

Set alert thresholds based on SLOs—for example, oldest publication age, end-to-end event delivery latency, or estimated backlog drain time. A large queue that is shrinking can be less dangerous than a small queue that grows steadily.

Dashboards should allow filtering by event type, listener, consumer group, destination, and tenant. Use event IDs or correlation IDs to trace an event across publisher, registry, broker, and consumer.

## 13. Runbook When Backlog Grows

When backlog crosses thresholds, proceed systematically:

1. Identify the layer accumulating backlog: executor, publication registry, adapter, broker, or consumer.
2. Compare ingress rate and completion rate to see whether incoming load exceeds capacity.
3. Inspect processing latency, errors, retries, connection pools, and downstream resources.
4. If downstream is overloaded, reduce concurrency or pause consumers in a controlled manner.
5. If producers can be throttled, reduce batch sizes, rates, or pause background jobs.
6. Fix root causes before ramping up retries or bulk replays.
7. Scale consumers only when partitions, databases, APIs, and downstream quotas have spare capacity.
8. Verify backlog shrinks and oldest message age returns within SLO.
9. Post-incident, tune limits and re-test peak load scenarios.

Do not simultaneously increase producers, consumers, threads, and retries before identifying the bottleneck. Doing so can shift pressure onto the database or external services and trigger cascading failures.

## 14. Load Regulation Diagram

~~~mermaid
flowchart TD
    A[Publisher emits event] --> B[Admission control]
    B --> C{Can accept?}
    C -- No --> D[Defer or reject new load]
    C -- Yes --> E[Publication registry or outbox]
    E --> F[Adapter sends to broker]
    F --> G[Broker with storage limits]
    G --> H[Consumer pulls messages per capacity]
    H --> I{Downstream has capacity?}
    I -- No --> J[Slow down or pause consumer]
    J --> G
    I -- Yes --> K[Process event]
    K --> L{Succeeded?}
    L -- Yes --> M[Acknowledge or complete publication]
    L -- No --> N[Retry with backoff or dead-letter]
    N --> G
    M --> O[Measure throughput, lag, and latency]
    O --> B
~~~

The diagram highlights points where load can be regulated. Exact mechanisms depend on whether listeners run in-process, how adapters send messages, and which broker is used.

## 15. Example: Slow Listener Calling Inventory Service

Suppose the Orders module emits 300 `OrderConfirmed` events per second. The externalization listener dispatches messages to the broker, while the Inventory consumer calls an API to reserve stock. The inventory API only handles 180 requests per second reliably.

If the consumer keeps pulling 300 messages per second, backlog grows by about 120 messages per second. Within 10 minutes, backlog can grow by roughly 72,000 messages unless load or processing capacity changes.

How to handle it:

- Align consumer concurrency and rate limits with the inventory API quota.
- Use prefetch or batch sizes small enough that consumers do not hold too many in-flight messages.
- When the inventory API is overloaded, pause or throttle the consumer and retry with backoff.
- Retain messages in the broker long enough to cover expected outage windows.
- Monitor oldest message age and dead-letters.
- If the source can be throttled, slow down bulk order-creation jobs.
- Scale consumers only if the inventory API, database, and partitions can also scale.

The consumer must be idempotent. If the inventory API reserved stock but the acknowledgement was lost, the message may be redelivered. Use the event ID or order ID as an idempotency key per the inventory API contract to prevent double reservation.

## 16. Testing Backpressure

Tests should simulate load and failures across legs, not merely benchmark a single listener under ideal conditions.

Scenarios to verify:

- Producer emits faster than consumer processes over a sustained period.
- Consumer gradually slows due to increased database or API latency.
- Broker temporarily stops or loses connectivity.
- Executor queue fills up and tasks are rejected.
- One consumer fails persistently while other consumers remain healthy.
- One partition or tenant experiences an abnormal hot spike.
- Message is redelivered after the consumer already performed side effects.
- Process stops while tasks are queued or publications are incomplete.
- Large backlog drains once downstream recovers.
- Dead-letters are replayed after the root cause is resolved.

Evaluate outcomes:

- Memory, threads, and connections do not grow unboundedly.
- Producers or consumers throttle according to the intended policy.
- Critical business events are not silently dropped.
- Retries do not form hot loops.
- Consumers handle duplicates safely.
- Backlog drains once load returns to normal.
- Latency and message age return within SLO.
- Metrics and alerts accurately pinpoint the bottleneck layer.

## 17. Backpressure Design Checklist

- [ ] Identified capacity and bottlenecks for every leg.
- [ ] Measured ingress rate, completion rate, and processing latency.
- [ ] In-memory queues are bounded.
- [ ] Executors have explicit concurrency and rejection policies.
- [ ] Critical business events are not dropped when queues fill.
- [ ] Consumer concurrency aligns with database and downstream quotas.
- [ ] Broker prefetch, batch size, or poll settings match capacity.
- [ ] Pause/resume or throttling exists when downstream is overloaded.
- [ ] Retries have backoff, jitter, and bounds.
- [ ] Dead-lettering or quarantine workflow exists for permanent errors.
- [ ] Listeners and consumers are idempotent.
- [ ] Publication registry and broker retention/capacity are monitored.
- [ ] Metrics exist for backlog, message age, rejections, retries, and throughput.
- [ ] Alert thresholds are grounded in SLOs.
- [ ] Tested peak load, slow downstream dependencies, and backlog recovery.

## 18. Operational Principles

Backpressure must be designed end-to-end from publisher, listener, publication registry, and adapter through the broker and consumer. Bound queues, match concurrency to downstream capacity, throttle producers where possible, and store critical business events in durable storage mechanisms.

Spring Modulith helps organize publishing, tracking, and recovering application events along module boundaries. Brokers provide message storage and distribution, while consumers govern real processing speed. When layers coordinate through explicit bounds, controlled retries, idempotency, and backlog observability, the system can absorb load spikes while preserving event delivery reliability.
