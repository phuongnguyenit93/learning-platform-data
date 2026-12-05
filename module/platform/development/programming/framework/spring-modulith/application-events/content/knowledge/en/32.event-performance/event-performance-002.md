# Event Throughput

## Objectives

A Spring Modulith application can publish many application events within a single transaction and have multiple modules listening simultaneously. As traffic grows, listener processing time, executors, the database, the Event Publication Registry, and the broker can become bottlenecks. Simply increasing the thread count without measuring the entire flow can introduce more contention, backlogs, and retries.

**Event throughput** is the number of events completely processed per unit of time. Achieving sustainable throughput growth requires identifying the limits of each component, controlling concurrency, and ensuring the system does not accept load faster than it can process over sustained periods.

After this lesson, you will be able to:

- Distinguish throughput, latency, arrival rate, and backlog.
- Measure end-to-end throughput and locate bottlenecks in the application event flow.
- Tune executors, concurrency, transactions, and the database appropriately.
- Optimize payloads, batching, and partitioning when externalizing events.
- Apply backpressure, retry limits, and load-based scaling.
- Design load tests, capacity plans, and operational alerts.

## 1. Throughput vs. Latency

Throughput and latency are related, but they are not the same metric:

- **Arrival rate:** the number of events arriving per second, commonly denoted \(\lambda\).
- **Throughput:** the number of events completed successfully per second.
- **Latency:** the time from a starting milestone until an event completes.
- **Backlog:** the number of events waiting to be processed or not yet confirmed as completed.
- **Error rate:** the proportion of events that fail, are retried, or are sent to dead-letter/quarantine.

A system can achieve high throughput while still having high latency if it processes in batches. Conversely, low latency at low load does not prove the system can withstand high load. Measure both throughput and latency across percentiles such as p50, p95, and p99.

Completion throughput over a measurement window:

\[
  Throughput = \frac{Number\ of\ successfully\ completed\ events}{Measurement\ duration}
\]

For example, if 120,000 events complete in 60 seconds, the average throughput is 2,000 events/second. Clearly specify whether the numerator counts events received, dispatched, or business-completed. These milestones are not interchangeable.

### Arrival Rate and Processing Capacity

If the arrival rate stays below processing capacity for long enough, the backlog can stabilize. If the arrival rate remains consistently above processing capacity, the backlog will grow until queues fill up, memory is exhausted, or the system begins rejecting load.

Example:

| Arrival rate | Processing capacity | Trend |
| ---: | ---: | --- |
| 500 events/s | 800 events/s | Headroom to handle bursts and backlog shrinks. |
| 800 events/s | 800 events/s | Operating near the limit; little headroom for bursts or errors. |
| 1,000 events/s | 800 events/s | Backlog grows by about 200 events per second if load persists. |

Production should not be designed to run continuously near 100% capacity. Reserve headroom for bursts, retries, background tasks, deployments, and dependency performance degradation.

### Little's Law and Backlog

In a stable system, Little's Law describes the relationship between the average number of items in the system, throughput, and residence time:

\[
  L = \lambda \times W
\]

Where \(L\) is the average number of events currently being processed/waiting, \(\lambda\) is the average throughput through the system, and \(W\) is the average time an event spends in the system. For example, if the system processes 400 events/s and the average residence time is 0.5 seconds, the average number of events in the system is approximately 200. The formula is only useful when all quantities are measured across the same boundary and the system is in a steady state.

## 2. Measuring the Event Flow Correctly

An event in Spring Modulith can pass through multiple steps:

1. A business module publishes an application event.
2. The Event Publication Registry records publications for managed listeners.
3. Listeners are dispatched, typically asynchronously when using `@ApplicationModuleListener`.
4. Listeners execute the receiving module's logic and transaction.
5. The registry marks the publication complete after the listener finishes successfully.
6. If the event is externalized, the integration adapter serializes and sends it to the broker.
7. External consumers receive, process, and acknowledge the message according to broker semantics.

Each step has its own throughput and latency. Measuring only `publishEvent` invocations tells you the event generation rate, not how many events listeners have finished processing.

### Choosing Measurement Milestones

| Milestone | Metric to Measure | Meaning |
| --- | --- | --- |
| Publish | Events published per second | Rate at which the source module generates events. |
| Dispatch | Publications delivered to listeners per second | Rate at which the system hands work to listeners. |
| Listener completion | Listeners completed per second | Actual internal processing throughput. |
| Externalization | Messages acknowledged by the broker per second | Outbound throughput to external infrastructure. |
| Consumer completion | Consumers completing business logic per second | End-to-end throughput on the receiving side. |

When an event has multiple listeners, one published event can create multiple publications to process. Therefore, counting publications/listeners and counting business events are two different numbers. Tag with `event_type`, `listener_id`, and `event_id` so analysis does not confuse fan-out with duplicates.

### Measuring Segment-by-Segment Latency

Record timestamps or spans for publish, listener start, listener finish, broker acknowledgement, and consumer completion. From these, you can distinguish:

- Dispatch/executor wait time.
- Processing time inside the listener.
- Database connection and transaction wait time.
- External dependency call time.
- Serialization, publish, and broker acknowledgement wait time.
- Time the message sits in the broker before the consumer receives it.

Do not rely on a single latency histogram to diagnose a bottleneck. A listener may execute quickly while waiting a long time in the executor; a transaction may be short while the database pool is exhausted.

## 3. Processing Capacity Model

For a group of workers processing independently, approximate theoretical throughput can be estimated from the worker count and average processing time:

\[
  Capacity \approx \frac{Concurrency}{Average\ processing\ time}
\]

With 20 workers and an average of 50 ms per event, theoretical capacity is roughly 400 events/s. This is only a starting estimate: database waits, locks, network, GC, and dependencies can make actual capacity lower.

In a multi-stage pipeline, end-to-end throughput is bounded by the stage with the lowest capacity:

\[
  Throughput_{system} \leq \min(Capacity_1, Capacity_2, \ldots, Capacity_n)
\]

Increasing listener concurrency will not help if the database can only grant a few connections, the broker lacks partitions, or an external API has hit its rate limit.

### Fan-out Multiplies Total Work

If one event is sent to \(N\) listeners, the number of executions can be close to \(N\) per source event. For example, 1,000 events/s with 4 listeners generates around 4,000 listener executions/s. One heavy listener can become a bottleneck even if the other listeners are very fast.

Measure per listener. Increase capacity only on the bottlenecked listener; avoid raising threads globally and causing other modules to contend for the same database or CPU.

## 4. Tuning Executors and Concurrency

`@ApplicationModuleListener` is a common choice for handling application events asynchronously after commit. Listeners run on an executor; thread count, queue capacity, and rejection policy directly affect throughput and burst tolerance.

Example configuration of a bounded executor:

```java
@Configuration
class EventExecutionConfiguration {

    @Bean
    ThreadPoolTaskExecutor applicationEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("module-event-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
```

This is an illustrative configuration, not parameters suitable for every application. Verify which executor is actually selected by Spring's async infrastructure and the listeners in your Spring Modulith version. If the application has multiple executors, configure the listener executor explicitly instead of relying on an arbitrary bean.

### Sizing Threads Based on Resources

More threads do not automatically mean higher throughput. For I/O-bound listeners, concurrency can exceed CPU cores; for CPU-bound listeners, raising threads above core count can increase context switching and GC overhead.

When choosing concurrency, consider:

- Core count and actual CPU time of the handler.
- Database connection pool size and connections reserved for other requests.
- Concurrency/rate limits of external dependencies.
- Partition count if the listener reads from Kafka.
- Contention level on aggregates, row locks, or caches.
- Memory required per event and queued tasks.

If listeners use a database, do not allow concurrent transactions to far exceed the available connection pool. Reserve connections for HTTP requests, schedulers, health checks, and operational tasks. When increasing concurrency causes connection wait times to spike, throughput can drop instead of rise.

### Queues Must Be Bounded

An unbounded queue can mask overload for a while, but the backlog will consume memory and steadily drive up latency. A bounded queue helps the system detect early when producers outpace consumers.

The policy when a queue is full must be chosen deliberately:

- Block or apply backpressure if the calling layer can safely wait.
- Reject work so an external durable mechanism can retry later.
- Pause message consumption from the broker if the consumer container supports pause/resume.
- Switch to load shedding or circuit breaking when a dependency degrades.

Never use a policy that silently discards events for business flows requiring reliability. If using `CallerRunsPolicy`, understand that the publisher thread may end up running the listener and altering the latency and transaction boundary of the publishing flow. This policy is not suitable for every event type.

### Separating Executors by Workload Group

A slow email-sending listener should not exhaust the threads needed by an order-status update listener. Executors can be separated by module or workload group when resource isolation is needed. Separation should account for total thread counts, connection pools, and CPU limits; many small pools are not automatically better than one well-managed pool.

## 5. Reducing Processing Cost Inside Listeners

A listener should do the work needed to fulfill its module's responsibility without prolonging transactions with unnecessary operations.

Principles:

- Load only the aggregates/fields needed; avoid N+1 queries when handling an event.
- Do not hold a database transaction open while making HTTP calls or waiting on a broker.
- Use batching when multiple events update the same type of data and semantics allow it.
- Avoid repeatedly serializing/deserializing the same payload across layers.
- Trim payloads to what consumers need, avoiding loading large object graphs.
- Cache reference data only with an appropriate invalidation and freshness policy.
- Avoid global locks; use per-aggregate locking or optimistic locking where appropriate.

### Short and Clear Transactions

A listener transaction should wrap the database changes that must commit atomically. If the listener needs to call an external system, it can write a command to an outbox in the same transaction and let a dispatcher send it later. This reduces connection hold times and lock duration.

Do not split transactions merely to boost throughput if doing so breaks business atomicity. Before optimizing, determine exactly which data must commit together and which side effects can move to a subsequent asynchronous step.

### Avoiding Unnecessary Work

Not every event is needed by every listener. Design clear event types and subscriptions, avoiding broadcasting one generic event that forces many listeners to filter and discard most messages. If a listener needs a dedicated projection, publish a meaningfully scoped event containing only the necessary data.

## 6. Database and the Event Publication Registry

For listeners managed by Spring Modulith, the Event Publication Registry stores publication records and completion status. This supports recovering incomplete publications, but also adds database storage operations.

At high throughput, the database can carry load from:

- Writing publications when events are emitted.
- Updating publications when listeners complete.
- Querying incomplete publications for resubmission/observability.
- Writing the listener's business data.
- Writing inbox/outbox or failure records if used by the application.

Consequently, the database can become a bottleneck before CPU or executors.

### Monitoring the Database

Measure:

- Connection pool active/idle counts, pending borrowers, and connection wait time.
- Transaction duration, commit latency, and rollback rate.
- Query latency, lock waits, deadlocks, and retry counts.
- CPU, IOPS, buffer/cache hit ratio, and storage capacity.
- Growth rate of publication tables, inbox/outbox tables, and indexes.
- Incomplete publication count and oldest publication age.

If the connection pool is frequently exhausted, adding listener threads can lengthen the connection wait queue. Identify bottleneck queries/locks, optimize indexes, and shorten transaction durations before scaling concurrency.

### Retention and Cleaning Up Completed Data

Completed publications can accumulate over time. Establish a retention/cleanup policy aligned with audit, replay, and operational requirements. Cleaning up too early erases traces needed for investigation; keeping data indefinitely bloats tables/indexes and slows status queries.

Do not delete incomplete publications just to shrink a backlog. Before cleanup, clearly distinguish completed, failed, retrying, and quarantined states. Monitor cleanup duration and its impact on production workloads.

### Separating Read and Write Load

If dashboards or operational tools continuously query publications on the same database serving business transactions, they can add read load. Limit polling, use indexed queries, and avoid full-table scans. Only split out a read replica or separate datasource after measuring the benefit and understanding consistency lag.

## 7. Batching and Reducing Overhead

Batching groups multiple operations together to cut round trips and fixed overhead. For example, writing multiple projection rows in one batch can be much more efficient than executing one statement per event.

Batching fits when:

- Multiple events perform the same kind of database operation.
- A group of records can be updated within a single transaction.
- The contract permits grouped processing without violating business ordering.
- Batch size and wait time are bounded.

Batches that are too large can prolong transactions, increase lock contention, raise memory usage, and lengthen retry work when part of a batch fails. Batches that are too small fail to reduce overhead. Measure throughput, p95 latency, and transaction size across different batch values.

### Broker Batching vs. Application Batching

A Kafka consumer can poll multiple records at once; a RabbitMQ consumer can tune prefetch. Receiving a batch from the broker does not mean all records must share a single business transaction. Choose ack/commit semantics carefully so that when one record fails, the system does not mistakenly acknowledge unprocessed records.

For internal Spring Modulith application events, do not arbitrarily merge distinct business events just to reduce listener invocations if that alters semantics. You can batch at the persistence/projection layer while preserving event identity and idempotency rules.

### Event Coalescing

Some events describe latest state, such as `CustomerProfileSnapshotUpdated`, and can be coalesced if consumers only care about the final state. However, events carrying business actions like `PaymentCaptured`, `OrderCancelled`, or `InventoryReserved` cannot be arbitrarily merged or dropped because each event represents a distinct side effect.

Coalesce only when the contract explicitly defines the event as a replaceable snapshot, carries a monotonically increasing version, and every consumer accepts skipping intermediate states.

## 8. Partitioning and Scaling Consumers with Kafka

When application events are externalized to Kafka, consumer throughput depends on partition count, active consumers, and per-record processing capacity.

- A partition can be processed by only one consumer within the same consumer group at a time.
- Scaling consumer instances beyond the partition count does not increase parallel reading for that group.
- Keys determine partition assignment via the partitioner; skewed keys can create hot partitions.
- Ordering is guaranteed within a partition, not across the entire topic.
- Increasing partition counts can change how keys map and affect future ordering.

When ordering for events of the same aggregate is required, the aggregate ID is often used as the key. However, if one aggregate generates most of the traffic, that key can become a hot partition. Balance business ordering against load distribution; do not split keys if doing so breaks mandatory ordering.

### Consumer Concurrency

Consumer threads/instances should match partition counts and downstream capacity. If the database can only handle 10 concurrent transactions, running 50 consumer threads may simply leave 40 threads waiting for connections. If there are 30 partitions but only 3 consumers, available parallelism may go unused.

Monitor consumer lag per partition, record processing time, rebalance frequency, poll interval, and offset commit failures. Steadily growing lag indicates processing is not keeping pace with writes, though it must be cross-checked against arrival rate and processing time to find the root cause.

### Externalization and Producer Throughput

Producer throughput is affected by message size, compression, batch size, linger time, acknowledgement level, and partition count. Increasing batch/linger can boost network efficiency while increasing latency. Stronger acknowledgements increase reliability while adding wait time. Choose settings based on SLOs and data semantics—do not optimize throughput by lowering durability guarantees without evaluating the risk.

## 9. Backpressure and Protecting the System Under Overload

Backpressure ensures the work intake rate reflects actual processing capacity. If producers consistently emit faster than consumers can process, merely growing queues only postpones overload without solving the cause.

Mechanisms that can be combined:

- Bounded queues/executors.
- Concurrency and rate limits on listeners or dependencies.
- Pausing/resuming broker consumers when downstream is overloaded.
- Retries with exponential backoff and jitter.
- Circuit breakers to stop calling persistently failing dependencies.
- Early rejection of new commands when the system has no capacity for more work.
- Isolating critical workloads from background workloads so one group does not starve resources.

### Prioritization and Workload Classification

If payment events and email-sending events share one executor, slow emails can delay payments. Workloads can be separated by criticality or module, while capping total resources and preventing starvation of low-priority groups.

Do not use priority queues without a fairness policy. Sustained high-priority traffic can prevent other groups from ever being processed.

### Retries Can Amplify Load

When a dependency is slow, retries add extra requests while the system is already overloaded. Use backoff, jitter, retry budgets, and circuit breakers. Do not retry deterministic data errors or unrecoverable authorization failures.

Once retries are exhausted, move the event to quarantine/DLQ per policy while keeping replayability intact. Do not let infinite retries tie up workers and connection pools.

## 10. Payloads, Serialization, and Garbage Collection

Large payloads increase serialization/deserialization cost, network transfer, broker storage, database I/O, and garbage collection. Events should contain only the data consumers need to perform work or update projections.

Ways to reduce cost:

- Avoid sending full aggregates or object graphs with many lazy relationships.
- Use clear, size-bounded DTO/event contracts.
- Choose JSON, Avro, or Protobuf based on requirements; benchmark actual CPU and byte size.
- Use compression when messages are large enough and CPU headroom exists.
- Avoid encoding/decoding the same payload multiple times.
- Do not embed large files; use object storage references with clear access controls and retention.
- Avoid creating excessive temporary objects inside hot processing loops.

Compression cuts transmitted and stored bytes but consumes CPU. If serialization CPU is the bottleneck, compression can actually lower throughput. Measure CPU, bytes/s, message size, and latency together.

## 11. Horizontal Scaling and Resource Limits

Instance counts can be increased to scale listeners or consumers, but effectiveness depends on how work is distributed and what resources are shared.

Before scaling out, check:

- Can listeners run in parallel without violating aggregate ordering?
- Do the database, broker, and dependencies have capacity for the additional instances?
- Does the consumer group have enough partitions to distribute across new instances?
- Are there hot keys, lock contention, or per-tenant rate limits?
- Can the Event Publication Registry and database handle the added transactions?
- Does each instance have bounded executors/queues and proper shutdown behavior?

Horizontal scaling can increase contention on the database. If all instances update the same row or call an API capped at 100 requests/s, total throughput will not scale linearly. Measure dependency saturation and apply partitioning/ownership or appropriate rate limiters.

## 12. Load Testing and Capacity Planning

Load tests should simulate event distributions and dependencies close to production. A test that emits empty events to a no-op listener does not reflect real throughput.

### Scenario Design

1. **Baseline:** low load to measure latency and resource usage when healthy.
2. **Ramp-up:** increase arrival rate in steps to find where backlog/latency begins rising.
3. **Sustained load:** hold target load long enough to observe connection pools, GC, database, and backlog.
4. **Spike:** generate short bursts to verify whether queues/backpressure absorb them.
5. **Dependency degradation:** slow down or disconnect dependencies to evaluate retries, circuit breakers, and recovery.
6. **Recovery:** restore dependencies to normal and measure how long it takes to drain the backlog.
7. **Soak:** run for an extended period to uncover memory leaks, registry table growth, index bloat, or degradation over time.

### Metrics to Record

| Category | Metrics |
| --- | --- |
| Event flow | Arrival rate, completion throughput, backlog, event age. |
| Latency | p50/p95/p99 publish-to-completion and per-listener duration. |
| Executor | Active threads, queue depth, rejected tasks, task duration. |
| Database | Pool utilization, wait time, transaction/query latency, locks and deadlocks. |
| Broker | Producer rate, consumer lag, partition skew, rebalances, request latency. |
| Runtime | CPU, heap, allocation rate, GC pauses, thread count. |
| Reliability | Error rate, retry count, duplicates, incomplete publications, DLQ/quarantine. |

### Defining Target Capacity

Capacity is not merely the peak throughput measured over a few seconds. Define sustainable throughput while p95/p99 latency, error rate, and backlog remain within SLO. Keep headroom for bursts and partial failures.

A simple capacity plan can specify:

- Normal arrival rate.
- Peak arrival rate and peak duration.
- Minimum throughput that must be sustained.
- Latency bounds for each event type.
- Maximum allowed backlog persistence duration.
- Time to recover backlog after a dependency returns.

When estimating, use realistic event sizes and fan-out. If one event has 3 listeners, count all 3 executions and the corresponding registry overhead rather than counting only source events.

## 13. Observing and Alerting on Throughput

Performance dashboards should separate incoming load, completed load, and queued backlog. Useful metrics:

- `events_published_total` by event type/module.
- `event_listener_completed_total` and `event_listener_failed_total` by listener.
- Histograms for listener duration and publish-to-completion duration.
- Executor active threads, queue depth, and rejected tasks.
- Incomplete publication count and age of the oldest publication.
- Database connection wait, transaction latency, and lock wait.
- Broker producer throughput, consumer lag, and partition skew.
- Retry rate, DLQ/quarantine count, and event age.

The metric names above are naming suggestions, not default metrics automatically provided by Spring Modulith. Instrument them using Micrometer or the application's observability stack.

Avoid using `event_id`, `aggregate_id`, or customer ID as metric labels because cardinality can explode. Specific identifiers belong in controlled logs/traces. Metrics should use bounded dimensions such as event type, listener, module, and outcome.

### Symptom-Based Alerting

- Backlog steadily grows while completion throughput stays below arrival rate.
- Incomplete publication age breaches SLO.
- Executor queue is nearly full or tasks are being rejected.
- Database pool wait time and transaction latency increase.
- Consumer lag grows on specific partitions.
- Retries/DLQ spike or a dependency keeps tripping its circuit breaker.
- p95/p99 latency rises even before throughput drops.

A single metric is rarely enough to pinpoint the cause. For instance, rising consumer lag could stem from a hot partition, a slow database, or large event payloads. Dashboards should correlate metrics across the same time window.

## 14. Common Optimization Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only increasing the thread pool | Database/dependencies overload, contention rises. | Measure the bottleneck and bound concurrency to resources. |
| Using an unbounded queue | Memory grows and latency stretches when consumers fall behind. | Use bounded queues and backpressure. |
| Treating publish count as completion throughput | Misjudges listener processing capacity. | Measure completion per listener and end-to-end. |
| Running near 100% capacity | No headroom for bursts, retries, or deployments. | Keep reserve capacity and establish peak capacity. |
| Holding transactions during network calls | Connections/locks held too long, throughput drops. | Decouple side effects via an outbox or async step. |
| Oversized batches | Long transactions, increased locks and memory usage. | Benchmark batch sizes and bound time/volume. |
| Scaling consumers past partition count | Does not increase parallel reads within a consumer group. | Tune partitions/concurrency deliberately. |
| Unbounded retries | Amplifies load when dependencies fail. | Apply backoff, jitter, retry budgets, and DLQ. |
| Coalescing business events | Loses important side effects or history. | Only coalesce snapshots with clear replacement semantics. |
| Ignoring Event Publication Registry cost | Database becomes an unexplained bottleneck. | Measure publication writes/completions/queries and run cleanup. |

## 15. Throughput Optimization Workflow

When improving application event throughput in Spring Modulith:

1. Define clearly which events are counted and which milestone counts as completion.
2. Measure arrival rate, completion throughput, p95/p99 latency, and backlog per listener.
3. Use traces/metrics to identify the bottleneck: executor, CPU, database, registry, broker, or dependency.
4. Estimate capacity and headroom from realistic event size, fan-out, and processing time.
5. Tune executors, queue capacity, and concurrency within resource bounds.
6. Shorten transactions, optimize queries/indexes, and eliminate unnecessary payloads or work.
7. Apply batching, partitioning, or scaling out when semantics and dependencies allow.
8. Configure backpressure, retry budgets, and circuit breakers to handle overload.
9. Run load, spike, soak, and recovery tests using production-like workloads.
10. Monitor SLOs, backlog age, incomplete publications, and operational costs after every change.

Sustainable throughput comes from balancing emission rate, concurrency, and the capacity of each dependency. By measuring the right completion milestones, bounding queues and concurrency, optimizing transactions, and enforcing backpressure, a Spring Modulith application can process more events while preserving latency, correctness, and resilience.
