# Scaling Consumers in Production

When application event traffic grows, consumers may fall behind the producer's publishing rate. Queues start backing up, event age rises, listeners saturate threads, and databases or downstream services become overloaded. In a Spring Modulith system, scaling consumers must be designed alongside publishers, listeners, transactions, the Event Publication Registry, and the broker to raise throughput while preserving business ordering, idempotency, and recoverability.

The `SPRING_MODULITH_APPLICATION_EVENTS` module organizes inter-module communication using application events to reduce direct coupling and protect business boundaries. In production, distinguish internal listeners running inside the application context from distributed consumers reading from Kafka or RabbitMQ. The two models scale differently: raising executor concurrency within a single process is not equivalent to adding consumer instances in a broker consumer group.

## 1. When should you scale consumers?

Do not increase thread counts or replicas solely because CPU is high. Identify signals indicating that event processing capacity is below actual demand.

Common signs:

- Queue depth or consumer lag climbs steadily during normal traffic hours.
- The age of the oldest message exceeds the processing SLO.
- The event arrival rate exceeds the consumer completion rate.
- Listener thread pools are frequently saturated or internal queues are full.
- Database connection wait times increase.
- Retries inflate invocation counts and prolong the backlog.
- One consumer or partition becomes a bottleneck while other consumers sit idle.
- Consumers finish events slowly even though CPU remains low, typically due to I/O or external dependencies.

A brief backlog spike during a burst is not necessarily an incident. If consumers keep processing steadily and the backlog drains after the burst ends, the system may already have sufficient headroom. Evaluate trends over a sufficiently long window, event age, and SLOs before deciding to scale.

## 2. Distinguishing internal listeners from broker-based consumers

This is the first decision because it determines the scaling mechanism.

| Model | How events are received | Primary scaling lever |
| --- | --- | --- |
| Internal Spring application listener | `ApplicationEventPublisher` dispatches within the publishing process's application context | Adjust process executor/concurrency and host resources |
| `@ApplicationModuleListener` | Listener managed by Spring Modulith semantics, typically asynchronous and transaction-bound | Adjust the actual executor used by async infrastructure; cap concurrency |
| Kafka consumer | Reads records from a topic within a consumer group | Add consumer instances, allocate partitions, and optimize per-partition processing |
| RabbitMQ consumer | Reads messages from a queue | Add competing consumers on the queue, tune prefetch and concurrency |
| Standalone consumer service | Receives externalized events via adapter/broker | Scale the service based on lag, queue age, and downstream capacity |

An internal event dispatched in-process does not automatically become a distributed queue shared across replicas. If an application runs multiple instances, each instance has its own application context and local event dispatch. Adding replicas does not automatically redistribute an internal event queued in instance A's executor over to instance B.

If multiple services or instances must share a single work stream, externalize events via an appropriate broker and design explicit consumer groups/queues. The Event Publication Registry helps track publications to listeners and recover incomplete publications through supported mechanisms; do not treat the registry as a general-purpose distributed work queue or assume it load-balances across replicas.

## 3. Measuring load before increasing concurrency

Scaling must be grounded in actual event arrival rates and processing times. Let:

- \(\lambda\): event arrival rate, in events/second.
- \(\mu\): average processing rate of one consumer instance at the chosen concurrency.
- \(n\): number of active consumer instances.
- \(B\): number of events waiting in the backlog.

In a simple model, the system can only keep the backlog stable when total processing capacity exceeds the event arrival rate:

\[
n\mu > \lambda
\]

If total capacity only matches the arrival rate, the system has no headroom for bursts, retries, or processing-time variance. Maintain headroom appropriate to your SLO and real traffic profile.

If a backlog already exists and processing capacity exceeds the arrival rate, the approximate time to drain the backlog is:

\[
T_{drain} \approx \frac{B}{n\mu - \lambda}
\]

This is only an estimate assuming relatively steady arrival and processing rates. It does not account for skewed load distribution, hot partitions, retries, batching, consumer startup warm-up, or downstream limits.

Little's Law also relates the number of in-system events to throughput and wait time:

\[
L = \lambda W
\]

Where \(L\) is the average number of items in the system and \(W\) is the average time an item spends in the system. If throughput stays constant while the backlog grows, waiting time generally rises as well.

### Capacity calculation example

Suppose one consumer instance steadily processes 40 events/second. The producer emits an average of 120 events/second with higher bursts. Three instances yield about 120 events/second under ideal conditions with zero headroom. Four instances provide extra capacity headroom, but only help if the broker offers enough partition/queue throughput and the database and dependencies can handle the added concurrency.

Never treat unit-test throughput as capacity data. Measure under load resembling production payloads, transactions, databases, networks, and real dependencies.

## 4. Increasing concurrency in internal listeners

`@ApplicationModuleListener` suits listeners requiring module semantics and separate transactions. When a listener executes asynchronously, the executor determines how many tasks can run concurrently and how many can queue.

An executor should be configured with explicit bounds:

```java
@Configuration
class EventListenerExecutionConfiguration {

    @Bean("taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("modulith-event-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
```

The numbers above are illustrative. Bean names and executor selection must match the application's actual async infrastructure. `@ApplicationModuleListener` uses Spring's async mechanism; confirm which executor is actually selected in the current configuration rather than adding a bean while listeners continue running on a different executor.

Listener example:

```java
@Component
class InventoryOnOrderPlaced {

    private final InventoryService inventory;

    InventoryOnOrderPlaced(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        inventory.reserve(event.orderId(), event.items());
    }
}
```

Increasing pool size lets more listeners run simultaneously, but it also increases active transactions, database connections, and external dependency calls. If a listener holds a transaction open for a long time, adding threads can exhaust the connection pool faster. Scale incrementally while monitoring database and downstream wait times.

### Choosing queue capacity intentionally

An executor queue is an in-process buffer. A queue that is too small can reject tasks during brief bursts; a queue that is too large can hold many events in RAM and raise processing latency without adding throughput.

Size queue capacity based on:

- Acceptable burst size and how long consumers need to absorb it.
- Event/object size and heap memory budget.
- Maximum wait time before an event must be processed.
- Behavior when the executor saturates: reject, retry, or durable persistence fallback.
- Recoverability of publications when task submission fails.

Never use an unbounded queue to mask insufficient capacity. When buffers grow without limit, the application can run out of heap and crash before the backlog is processed.

## 5. Scaling Kafka consumer instances

Kafka divides a topic into partitions. Within a single consumer group, each partition is assigned to at most one consumer in the group at a time. Therefore, the partition count caps the read parallelism of a group.

Example topic with 6 partitions:

```text
Topic: order-events
Partitions: P0 P1 P2 P3 P4 P5

Consumer group: analytics
  instance A -> P0, P1
  instance B -> P2, P3
  instance C -> P4, P5
```

If you scale to 8 instances while the topic still has 6 partitions, at least 2 instances sit idle with no assigned partitions in steady state. Adding replicas cannot increase throughput when partition count is the ceiling.

Before increasing partition count, evaluate:

- Target throughput and desired parallelism.
- Key strategy and per-aggregate ordering requirements.
- Number of consumer groups reading the topic.
- Impact on data distribution and broker load.
- Implications of changing partition counts over the topic's lifecycle.

### Choosing message keys to preserve ordering

If per-order ordering is required, use `orderId` as the key so events for the same aggregate route to the same partition. Kafka then guarantees record order within that partition. There is no global ordering across multiple partitions.

If keys distribute unevenly, one partition can run hot while others remain lightly loaded. Monitor lag per partition rather than only aggregate consumer group lag. A single high-volume aggregate can become a bottleneck due to key-based ordering constraints.

### Consumer groups and offsets

Each consumer group gets its own group ID if it needs an independent copy of every event. Instances within the same group split partitions and advance shared offsets. If multiple applications need the same events, do not put them in the same group ID unless the goal is to split the workload among them.

Offsets are meaningful only within a partition. When updating a database, typically commit the database before committing the offset to avoid losing changes on process crash. This can cause redelivery if the database commits but the offset commit fails; consumers must be idempotent.

## 6. Increasing RabbitMQ consumer concurrency

With RabbitMQ, multiple consumers can consume from the same queue in a competing-consumers model. The broker distributes messages across registered consumers; throughput depends on consumer count, processing time, prefetch, queue type, acknowledgement speed, and broker resources.

```text
Exchange: orders.events
       |
       v
Queue: analytics.order-completed
       |
       +----> Consumer instance A
       +----> Consumer instance B
       +----> Consumer instance C
```

Each message in the queue is delivered to one consumer according to the queue's dispatch policy; consumers do not each receive a copy. If multiple systems need independent copies, create a separate queue for each consumer group and bind those queues to the exchange.

### Tuning prefetch

Prefetch caps the number of unacknowledged messages the broker may dispatch ahead to a consumer/channel as configured. A prefetch that is too low can leave consumers frequently waiting on network round trips; a prefetch that is too high can buffer many unprocessed messages on one instance, increasing memory pressure and skewing load distribution.

Measure processing time, unacked message counts, memory, and distribution across consumers when adjusting prefetch. If listeners are slow or perform heavy side effects, a lower prefetch helps bound in-flight work. If processing is fast and steady, you can raise it gradually to reduce delivery overhead.

### Ordering with multiple consumers

A queue can preserve enqueue order, but when multiple consumers process concurrently, completion order is not guaranteed. Requeues, retries, and acknowledgements can also alter observed order. If business logic requires per-aggregate ordering, consider sharded queues, per-key serialized execution, or sequence/version checks to reject stale events.

## 7. Sizing concurrency to the bottleneck

Concurrency should be bounded by the slowest resource on the processing path, not merely by CPU core count.

| Bottleneck | Symptoms | Direction |
| --- | --- | --- |
| CPU | High CPU, rising processing time even with fast dependencies | Optimize processing, batch appropriately, or add CPU/instances |
| Database | Connection pool waits, high query latency, lock contention | Optimize queries/indexes/transactions; cap listener concurrency |
| HTTP dependency | Timeouts, rate limits, connection saturation | Bulkheads, connection pools, rate limits, and concurrency caps |
| Broker | High publish/deliver latency, disk/network or queue throughput limits | Inspect broker capacity, partition/queue topology, and payload sizes |
| Serialization | High CPU, large payloads, heavy GC | Shrink payloads, optimize schemas/converters, avoid redundant serialization |
| Executor | Active threads at max, growing queue, rejected tasks | Tune pool/queue after verifying downstream headroom |
| Hot partition | Lag on a few partitions vastly exceeds others | Review key distribution and per-aggregate workload |

Raising concurrency when the database is already overloaded usually makes the system worse. In that case, capping concurrent listeners can reduce contention and stabilize throughput.

## 8. Backpressure and queue bounds

Backpressure is how the system reacts when event arrival outpaces processing capacity. The objective is to keep in-flight work within controllable bounds and prevent producers, executors, brokers, or databases from collapsing under an unbounded backlog.

Control layers can include:

- Internal executor queue limits.
- Appropriate broker queue/topic retention and quotas.
- Prefetch/maximum poll records and in-flight task caps.
- Consumer concurrency limits.
- Rate limits when calling external dependencies.
- Throttling producers or deferring lower-priority work when business rules permit.
- Separating critical and non-critical flows onto distinct destinations/queues.

Never arbitrarily drop critical business events to shrink a backlog. If events are dropped or coalesced, it must follow an explicit business rule—for example, a newer snapshot event superseding intermediate state-update events. For financial or inventory events, dropping messages can corrupt data.

### Bounded queues and overload policies

When an executor queue fills up, the application needs deterministic behavior: reject submission, run on the caller thread, or fall back to another durable storage mechanism. Each option carries consequences:

- Reject surfaces overload early; ensure failures are observable and publications remain recoverable.
- Caller-runs applies backpressure back onto the event-publishing thread, but alters publisher latency and execution context.
- Unbounded queues hide overload and risk out-of-memory crashes.

Select the policy based on transaction semantics and how Spring Modulith records publications. Never configure a rejection policy just to silence error logs without verifying events are still processed or resubmittable.

## 9. Separating streams by criticality

If reporting consumers can tolerate delay while payment consumers must stay fast, do not let both contend for the same executor or queue without isolation. Separate destinations, executors, or services by criticality and processing profile.

Example:

| Stream | Characteristics | Strategy |
| --- | --- | --- |
| Payment events | Direct transaction impact | Strict SLO, dedicated concurrency and alerts |
| Inventory events | Requires per-aggregate ordering for certain operations | Partitioning/keys or per-aggregate serialization |
| Analytics events | Tolerates delay and batch processing | Dedicated consumer pool, batching, and controlled longer backlogs |
| Notifications | Relies on external providers | Dedicated rate limits, retries, and DLQ |

Bulkheads prevent failures or traffic spikes in one consumer group from exhausting all threads, connections, or queues of another group. However, splitting streams increases operational and observability surface area; split only when SLOs, load profiles, or failure modes genuinely differ.

## 10. Batch processing and per-call efficiency

If events are independent and storage operations support batching, batch processing can cut database or broker round trips. For instance, a consumer receives a batch of events and writes multiple projection records in one transaction.

Batches require bounds on:

- Maximum batch size.
- Maximum batch collection wait time.
- Payload size and memory footprint.
- Transaction duration and lock duration.
- How failed events inside a batch are identified.
- How succeeded vs. failed subsets are retried.

Batches that are too large raise latency and allow one small error to roll back many events. Batches that are too small may fail to reduce overhead. Measure throughput and p95/p99 latency when tuning batch size.

If events have ordering relationships, never batch in a way that reorders them. For delta operations, enforce event-level or sequence-based idempotency so batch retries do not double-count.

## 11. Idempotency when scaling out consumers

Raising concurrency increases the chance that two instances receive related events close together or that an event is redelivered after a timeout. Consumers must be idempotent before scaling aggressively.

An inbox table can key on `(consumer_name, event_id)`:

```sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(120) NOT NULL,
    event_id       VARCHAR(100) NOT NULL,
    processed_at   TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Within a transaction:

1. Attempt an atomic insert of the inbox entry.
2. If the key already exists, skip the duplicate delivery.
3. If the insert succeeds, update business data/read models.
4. Commit the inbox entry and business data together.

The unique constraint prevents race conditions when multiple instances process the same event. Never perform an unlocked two-step `SELECT`-then-`INSERT`.

If two events with different `eventId` values represent the same business action, enforce a business operation key. For example, two `PaymentRequested` events with distinct event IDs but the same `paymentAttemptId` must trigger only one charge.

For external side effects, use provider-supported idempotency keys where available. A local database transaction cannot roll back an email already sent or a payment already captured by a provider.

## 12. Preserving ordering while scaling concurrency

Adding consumers can cause completion order to diverge from arrival order. Before scaling, clarify which ordering invariant actually holds:

- Publish order within a single transaction.
- Event order per aggregate.
- Message order within a partition/queue.
- Side-effect completion order.
- Read-model update order.

If only per-aggregate ordering is required, use the aggregate ID as the partition key or shard processing by aggregate. Consumers can process different aggregates in parallel while serializing events for the same aggregate.

If events carry a version, projectors can reject stale events and detect gaps. Never rely on wall-clock timestamps as a unique sequence because clocks skew and multiple events can share the same timestamp.

For workflows with multiple independent branches, avoid imposing global ordering. Model dependencies between steps and synchronize only at true convergence points.

## 13. Retries, poison events, and dead-letter queues

Retries add load. When a consumer slows down because a dependency is failing, retrying too aggressively triggers a retry storm and worsens the backlog.

A retry policy should classify failures:

- **Transient:** brief timeouts, temporary connection drops, recoverable rate limits; retry with exponential backoff and jitter.
- **Permanent:** invalid schema, missing required fields, invariant violations; do not retry indefinitely.
- **Unknown outcome:** an external side effect may have occurred while the response was lost; reconcile or reuse the same idempotency key before retrying.

After a bounded number of attempts, move poison events to a DLQ/quarantine so healthy events can keep flowing. DLQs need an owner, alerts, retention rules, and a controlled replay procedure.

When scaling consumers, inspect retry traffic separately. If each failing event retries many times, useful throughput may be far lower than total handler invocations suggest.

## 14. Limiting load on databases and external dependencies

Consumers typically hold database connections inside transactions and may call HTTP services. Combined concurrency across all replicas must stay within those dependencies' limits.

For example, if each instance runs 16 concurrent listeners across 8 replicas, the system can spawn up to 128 parallel tasks, excluding HTTP requests and other background jobs. If each task holds a database connection, the connection pool and database server must sustain that load alongside other workloads.

Compute the system-wide total:

\[
\text{Potential concurrency} = \text{replica count} \times \text{per-instance concurrency}
\]

This is a theoretical ceiling; actual concurrency depends on executors, listener counts, partitions/queues, and wait times. Nonetheless, it prevents teams from blindly raising pools without checking aggregate load.

Safeguards:

- Bound listener concurrency to connection pool and database capacity.
- Keep transactions short; avoid slow HTTP calls while holding database locks when steps can be split.
- Configure timeouts on HTTP/database calls and connection pools.
- Use dedicated bulkheads for fragile dependencies.
- Apply rate limits aligned with provider quotas.
- Monitor connection acquisition time, lock waits, and downstream latency.
- Do not add replicas if the database is already the bottleneck.

## 15. Autoscaling on event signals

CPU alone is an inadequate signal for many consumers. An I/O-bound consumer may show low CPU while its backlog climbs. Conversely, brief CPU spikes may not threaten SLOs if queues continue draining on time.

Appropriate autoscaling signals:

- Kafka consumer lag per group and partition.
- RabbitMQ queue depth and age of the oldest message.
- Event arrival rate relative to successful completion rate.
- Backlog growth rate over a time window.
- Processing duration p95/p99.
- Thread pool and executor queue utilization.
- Database/external dependency concurrency limits.

Autoscalers must respect the source's parallelism ceiling. For Kafka, useful consumer replicas in a group generally cannot exceed the number of partitions available for parallel processing. For RabbitMQ, adding consumers can raise throughput, but must be bounded by the broker, prefetch, and downstream capacity.

### Avoiding scaling oscillation

Scaling up/down too rapidly causes frequent rebalances, churns connections, and wastes consumer warm-up time. Use cooldowns, stabilization windows, and bounded step sizes. Scale down more slowly than scaling up if backlogs remain or consumers need time to finish in-flight work.

Never set autoscaling targets on total backlog alone while ignoring event age. A large backlog that is draining rapidly may not need extra replicas; a small backlog whose oldest event already breaches the SLO still demands investigation.

## 16. Graceful shutdown and rolling deployments

When scaling down or deploying a new version, consumers must stop accepting new work and finish or return in-flight work according to broker semantics.

A safe shutdown sequence typically includes:

1. Marking the instance to stop receiving new traffic/work.
2. Stopping polling or unregistering active consumers.
3. Waiting for in-flight tasks to finish within the allowed shutdown grace period.
4. Committing database changes before acknowledgements/offsets per design.
5. Letting unfinished messages be redelivered and relying on idempotency if they do not complete in time.
6. Closing connections and executors after completion or controlled timeout.

With Kafka, shutdown and rebalances must ensure offsets are committed only for safely processed records. With RabbitMQ, unacknowledged messages can be redelivered when channels/connections close; consumers must tolerate duplicates.

For internal listeners, executors should enforce a policy to wait for running tasks within the shutdown timeout. A persistent Event Publication Registry tracks incomplete publications as configured, but does not replace proper shutdown design for executors and transactions.

During rolling updates, new consumers should be able to read payloads emitted by old producers and vice versa throughout the mixed-version window. Breaking schema changes require a dedicated migration procedure.

## 17. Health, readiness, and liveness

Health checks should reflect readiness to accept and process work, but must not restart consumers solely because a backlog is high. Backlog is a load signal; continuous restarts only degrade throughput further.

Distinguish:

- **Liveness:** the process is alive and not deadlocked.
- **Readiness:** the instance is ready to take work, with required connections and configuration established.
- **Consumer progress:** whether the consumer is actively processing or advancing offsets/checkpoints.
- **Backlog/SLO alerts:** whether events are waiting too long or lag is climbing.

If the broker temporarily drops connectivity, readiness can transition according to the application's strategy; liveness does not necessarily need to fail immediately. Avoid liveness configurations that cause the orchestrator to continuously restart every replica during a broker outage.

## 18. Observability when scaling consumers

Observe capacity, latency, and errors together. A useful dashboard includes:

| Category | Metric/signal | Question answered |
| --- | --- | --- |
| Arrival | Event publish rate | How fast are producers emitting events? |
| Throughput | Event processed/acknowledged rate | How many events are consumers completing? |
| Backlog | Queue depth, incomplete publication count | How much work is waiting? |
| Age/lag | Oldest message age, consumer lag | How long has the oldest event been waiting? |
| Latency | Processing duration p50/p95/p99 | How long does one event take to process? |
| Executor | Active threads, queue size, rejected tasks | Is the listener pool saturated? |
| Database | Pool active/idle, acquisition time, lock waits | Is the database the bottleneck? |
| Retry/DLQ | Retry count, failure rate, DLQ depth | Are there repeated failures or poison events? |
| Resource | CPU, memory, GC, network | Does the instance have headroom? |
| Progress | Last successful completion/checkpoint | Is the consumer still making progress? |

Metrics should use bounded labels such as `consumer`, `event_type`, `destination`, `partition`, and `result` with controlled value sets. Never put `eventId`, `aggregateId`, email, or payloads into metric labels because cardinality explodes quickly. Specific identifiers belong in logs/traces with appropriate access controls.

Logs should include event ID, correlation ID, consumer name, destination, and processing outcome. Never log full payloads containing personal data. Traces can pinpoint time spent across publisher, broker, consumer, database, and external dependencies when context propagation is configured properly.

## 19. Alerts and SLOs for consumers

A consumer can have SLOs for processing latency, success rate, or backlog drain time after a burst. Examples:

- 99% of `OrderCompleted` events are processed by the billing consumer within an agreed business timeframe.
- The analytics consumer catches up to the source within the allowed window after a replay.
- The DLQ does not grow continuously without an assigned owner.
- The oldest incomplete publication does not exceed operational thresholds.

Alerts should combine multiple signals:

- Lag/queue age breaches the SLO continuously over a sustained window.
- Backlog grows while completion rate stays below arrival rate.
- Consumer count drops to 0 or a partition has no owner.
- Thread pool queues fill up or rejections climb.
- Database connection waits and downstream latency spike.
- Retry/DLQ rates rise rapidly.

Avoid paging solely because CPU or queue depth spiked for a few seconds. Include a `for` duration, criticality-based thresholds, and a runbook pointing to the first investigation step.

## 20. Capacity and scale testing before production

A concurrency setting that passes small tests can fail under large payloads, slow dependencies, or bursts. Test across multiple load profiles:

| Test type | Objective |
| --- | --- |
| Baseline | Measure throughput/latency with the current configuration |
| Load test | Measure behavior under steady target load |
| Stress test | Find limits and how the system degrades under overload |
| Burst test | Verify ability to absorb short event spikes |
| Soak test | Detect memory leaks, creeping queues, and connection leaks |
| Dependency degradation | Verify backpressure when databases/providers slow down |
| Redelivery/retry | Verify idempotency and absence of retry storms |
| Rebalance/shutdown | Verify Kafka rebalances, RabbitMQ redelivery, and graceful shutdown |
| Scale up/down | Measure catch-up time and side effects when changing replicas |

Measure useful throughput, not just handler invocation counts. A consumer can show high invocation rates mostly driven by retries or duplicates. Track completed business events, latency, and data accuracy.

## 21. Safe rollout of concurrency changes

Never jump pool sizes or replicas wholesale without a baseline. Roll out incrementally:

1. Record current arrival rate, processing rate, lag/queue age, and bottlenecks.
2. Confirm the consumer model: internal listener, Kafka, or RabbitMQ.
3. Confirm SLOs, ordering requirements, idempotency, and downstream limits.
4. Change one parameter at a time: pool size, prefetch, partitions, batch size, or replicas.
5. Monitor throughput, p95/p99, DB pool, retries, and error rates.
6. Keep the configuration if throughput rises while SLOs and dependencies stay healthy.
7. Roll back the parameter if databases, brokers, or dependencies become overloaded.
8. Document confirmed capacity and limits as the baseline for autoscaling.

Partition or broker topology changes need separate planning because they affect key distribution, ordering, and consumer assignments. Never treat changing partition counts as a zero-impact scaling action.

## 22. Runbook when consumers fall behind

When queue age or consumer lag crosses thresholds, operators can investigate in order:

1. Identify the event type, consumer group/queue, partition, and when the backlog began growing.
2. Compare the arrival rate with the completion/acknowledgement rate.
3. Verify consumer instances are alive and assigned partitions/queues.
4. Inspect processing time, thread pools, executor queues, and rejected tasks.
5. Check the database connection pool, lock waits, query latency, and downstream timeouts.
6. Inspect retry rates, poison events, and DLQs to spot repeat load.
7. If consumer compute is the bottleneck, increase concurrency/replicas within partition and resource limits.
8. If the database or a provider is the bottleneck, cap concurrency and resolve the dependency first.
9. If a partition/key is hot, inspect key distribution and aggregate workloads.
10. Monitor backlog drain, event age, and SLOs until recovered.
11. Only resubmit/replay events after identifying the root cause and verifying idempotency.

Never delete queues or incomplete publications just to lower metrics. Never scale replicas indefinitely when downstream dependencies are already saturated. If the backlog stems from poison events, isolate the failing events per policy so healthy traffic can resume flowing.

## 23. Common mistakes when scaling consumers

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding replicas for internal listeners expecting shared distribution | Local dispatch does not become a distributed queue | Externalize via a broker when distributed scale-out is needed |
| Scaling Kafka consumers past partition count | Extra instances receive no partitions | Design partition counts and key strategies appropriately |
| Sharing one Kafka group across two apps that each need all events | The two apps split messages instead of each receiving every copy | Assign distinct group IDs per independent consumer |
| Setting RabbitMQ prefetch too high | Many unacked messages, skewed load, and higher memory usage | Measure and tune prefetch |
| Using unbounded executor queues | Heap grows and events queue indefinitely | Use bounded queues and explicit overload policies |
| Raising concurrency when the database is saturated | Connection waits and lock contention worsen | Cap consumers and optimize the database first |
| Lacking idempotency when scaling | Duplicates/redeliveries produce duplicate side effects | Use an inbox, business keys, and unique constraints |
| Ignoring ordering under parallel execution | Stale events overwrite newer state | Partition/key, sequence numbers, and checkpoints |
| Retrying too fast | Retry storms amplify the backlog | Backoff, jitter, retry caps, and DLQs |
| Autoscaling on CPU alone | Misses I/O-bound consumers falling behind | Scale on lag, queue age, and completion rate |
| Abruptly scaling down | Messages redeliver or offsets become unsafe | Graceful shutdown and proper commit/ack ordering |
| Measuring only handler invocations | Throughput appears inflated by retries/duplicates | Measure business completions and latency |

## 24. Production consumer scaling workflow

When event processing capacity needs to grow, follow this sequence:

1. Distinguish internal listeners from broker-based consumers.
2. Measure arrival rate, completion rate, backlog, age/lag, and processing duration.
3. Identify the real bottleneck: CPU, executor, database, broker, or external dependency.
4. Choose the right scaling lever: pool concurrency, Kafka partitions/instances, or RabbitMQ consumers/prefetch.
5. Bound queues, in-flight messages, and concurrency to downstream capacity.
6. Ensure idempotency, per-aggregate ordering, and retry/DLQ handling before raising parallelism.
7. Design autoscaling around lag/queue age and stabilization windows.
8. Configure graceful shutdown, readiness probes, and rolling deployments.
9. Run load/stress/soak tests including dependency degradation and redelivery.
10. Roll out incrementally, monitor SLOs, and document validated capacity.

Scaling consumers is a balancing act among event arrival rate, processing throughput, and dependency limits. When teams distinguish internal listeners from distributed consumers, measure backlog and latency, size concurrency to the actual bottleneck, and protect idempotency, ordering, and graceful shutdown, a Spring Modulith system can raise throughput while preserving business communication correctness in production.
