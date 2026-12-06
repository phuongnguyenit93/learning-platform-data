# Preventing Repeated Rebalances from Slow Polls, GC, or Unstable Connections

Kafka consumer groups use rebalances to distribute partitions across consumer members. Rebalancing is normal when members join, leave the group, disconnect, or change subscriptions. Problems arise when a group rebalances continuously even though consumer counts and topics have not changed. This phenomenon is often called a **rebalance storm**: partitions are revoked and reassigned repeatedly, consumers must reinitialize processing state, throughput drops, and consumer lag increases.

Three common causes are taking too long to process records between `poll()` calls, long JVM pauses caused by garbage collection (GC), and unstable network connections preventing heartbeats from reaching the coordinator. To stop repeated rebalances, identify which exact timeout is exceeded, reduce processing time inside the poll loop, enforce backpressure, and fix infrastructure causes. Simply raising timeouts can help in some workloads, but does not substitute for fixing a stalled consumer or a chronically dropping network.

## 1. Rebalances and Why They Can Loop Continuously

A consumer group has a set of members and a set of partitions distributed among those members. When membership or subscriptions change, the group coordinator orchestrates a rebalance to generate a new assignment.

For example, the `billing` group has three consumers:

~~~text
Before rebalance:
  Consumer A -> P0, P1
  Consumer B -> P2, P3
  Consumer C -> P4, P5
~~~

If Consumer B is considered inactive, the group may redistribute partitions:

~~~text
After rebalance:
  Consumer A -> P0, P1, P2
  Consumer C -> P3, P4, P5
~~~

When Consumer B comes back, the group may rebalance again to distribute partitions across all three members. If B times out again and then recovers, this cycle keeps repeating.

A rebalance can cause:

- Consumers to pause receiving records while assignments change.
- Partitions to be revoked from old members and assigned to new members.
- Consumers having to finish or stop in-flight work according to application policy.
- Consumers potentially re-reading uncommitted records, leading to duplicate processing.
- Increased consumer group lag and latency.
- Downstream databases or HTTP services receiving load spikes as consumers resume reprocessing.

A rebalance is not inherently an error. It is a membership and assignment management mechanism. The operational goal is to reduce unnecessary rebalances and keep each rebalance fast and safe.

## 2. Three Timeout Settings to Distinguish

Poll and heartbeat configurations are related, yet monitor different conditions.

| Configuration | What Does It Monitor? | When Exceeded |
|---|---|---|
| `max.poll.interval.ms` | Maximum time between two application `poll()` calls | Consumer fails to keep polling on time and may be removed from the group |
| `session.timeout.ms` | Time the coordinator waits for valid heartbeats from a member in the classic group protocol | Coordinator considers the member lost and triggers a membership change |
| `heartbeat.interval.ms` | Frequency at which the consumer sends heartbeats in the classic group protocol | Controls heartbeat cadence; typically much smaller than session timeout |

### 2.1. max.poll.interval.ms

`max.poll.interval.ms` bounds the time between two `poll()` calls. After `poll()` returns a batch, the application can process records before calling poll again. If batch processing takes too long and the gap between polls exceeds the limit, the consumer is considered no longer making timely progress.

This protects the group from a consumer whose process is alive yet stops fetching data. For example, if a listener takes 20 seconds per record and poll returns 30 records, batch processing time can easily exceed the poll interval when processed sequentially.

Remember: `max.poll.interval.ms` is not the maximum time to wait for a broker to respond to a fetch request. It governs the application's poll invocation cadence.

### 2.2. session.timeout.ms

In the classic group protocol, the coordinator expects heartbeats from consumers. If no heartbeat arrives within `session.timeout.ms`, the member is considered lost.

The Kafka Java consumer runs a background heartbeat thread, so in many cases heartbeats continue sending while the application processes records. However, if the application fails to call poll past `max.poll.interval.ms`, the client may proactively leave the group or stop maintaining membership depending on protocol behavior and member type.

If the JVM experiences a stop-the-world GC pause, both the poll thread and heartbeat thread can freeze. When the pause is long enough, the session timeout may also be exceeded.

### 2.3. heartbeat.interval.ms

In the classic group protocol, `heartbeat.interval.ms` sets the heartbeat sending cadence. The value is usually set significantly below `session.timeout.ms`; a common guideline is no more than roughly one-third of the session timeout.

Lowering the heartbeat interval helps the coordinator recognize members sooner and provides more attempts before the session timeout expires. However, it cannot fix long GC pauses, network partitions, or blocked poll loops. Sending heartbeats more often does not make records process any faster.

### 2.4. Notes on the New Consumer Group Protocol

Kafka has different versions and group protocols. In the `classic` protocol, client settings like `heartbeat.interval.ms` and `session.timeout.ms` act as described above. With the new consumer group protocol, several heartbeat cadences and timeouts are controlled on the broker side rather than using legacy client properties. Check your Kafka version, `group.protocol`, and corresponding configuration documentation before changing timeouts.

## 3. Slow Polls: The Most Common Direct Cause

A simple processing pattern often looks like:

~~~java
while (running) {
    ConsumerRecords<String, OrderEvent> records =
        consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, OrderEvent> record : records) {
        process(record);
    }
}
~~~

This code is straightforward, yet all record processing time falls between two polls. If batches are large or `process()` is slow, the consumer can exceed `max.poll.interval.ms`.

The time between two polls can include:

- Time to process every record returned in the batch.
- Synchronous database or HTTP service calls.
- Retries and backoff executed directly on the poll thread.
- Waiting on locks, connection pools, or other threads.
- File writes, external API calls, or heavy CPU tasks.
- GC pauses and scheduling delays.

### 3.1. Estimating Batch Processing Time

If poll returns at most \(N\) records and p99 processing time per record is \(T_r\), an initial conservative estimate for sequential processing is:

\[
T_{batch} \approx N \times T_r + T_{overhead}
\]

Example:

- `max.poll.records = 200`
- p99 processing time per record ~250 ms
- Estimated sequential processing time ~50 seconds, excluding retries, database contention, and GC.

If `max.poll.interval.ms` is 60 seconds, the safety margin may be too small. A single downstream slowdown can push the consumer past the timeout.

This is a sizing estimate, not a real-time guarantee. Always measure actual batch processing time, including tail latency and downstream wait times.

### 3.2. Reducing max.poll.records When Batches Are Too Large

`max.poll.records` caps the maximum records returned in one poll. Lowering this value lets each batch finish faster, helping the application call poll more often.

Example:

~~~properties
max.poll.records=100
max.poll.interval.ms=300000
~~~

Reducing batch size can lower throughput if the application leverages efficient batching or if each poll carries significant overhead. Benchmark with real record sizes and processing durations.

`max.poll.records` does not cap total bytes fetched from brokers. Fetch configurations such as `fetch.max.bytes` and `max.partition.fetch.bytes` control fetched data volume at a lower layer.

### 3.3. Do Not Sleep for Long Retries on the Poll Thread

If a record hits a database error and the listener sleeps for 30 seconds before retrying, the poll loop stalls during that wait. If several consecutive records fail, the gap between polls can exceed the limit.

Classify errors and pick appropriate handling:

- Transient errors: bounded retries with managed backoff.
- Poison-pill data errors: route to a dead-letter topic (DLT) or quarantine pipeline.
- Overloaded downstream: pause partitions or apply backpressure while continuing to poll.
- Long-running tasks: offload to a bounded worker pool and manage offsets per partition.

Unbounded retries inside a listener are a common cause of stalled groups.

## 4. How Can GC Pauses Cause Loss of Membership?

A GC pause is a period during which the JVM suspends some or all application threads to reclaim memory. Long stop-the-world pauses can simultaneously freeze both the poll thread and the heartbeat thread.

Example:

~~~text
At 0s: consumer sends heartbeats normally
At 5s: JVM enters stop-the-world GC
At 20s: GC completes
At 21s: consumer resumes polling and heartbeating
~~~

If the pause is long relative to timeouts, the coordinator may already have marked the consumer lost. Once the consumer resumes, it may have to rejoin the group and receive a new assignment.

GC issues can relate to:

- Heap too small or allocation rate too high.
- Large record payloads whose deserialization creates many objects.
- Oversized batches.
- Unbounded caches or growing collections.
- Logging and object conversions incurring heavy allocations.
- Memory leaks or retained references causing steady heap growth.
- Improper container memory limits applied to the JVM.

### 4.1. How to Determine Whether GC Is the Cause

Correlate rebalance timestamps against GC logs and JVM metrics:

- Pause duration of each GC event.
- Frequency of full GCs or concurrent cycles.
- Heap occupancy before and after GC.
- Allocation rate and promoted bytes.
- CPU throttling and container memory pressure.
- Thread dumps around the time the consumer missed polls/heartbeats.

Enable GC logging appropriate for your JDK version, for example on modern JDKs:

~~~text
-Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags
~~~

Use Java Flight Recorder (JFR) to analyze allocations, GC pauses, thread scheduling, and lock contention. Do not blame GC solely because heap usage looks high; require evidence of pauses or CPU/safepoint stalls aligning with rebalance timestamps.

### 4.2. How to Reduce GC Pauses

- Size the heap appropriately for container memory limits.
- Reduce unnecessary allocations along the record processing path.
- Avoid repeatedly deserializing the same payload.
- Bound batch and payload sizes.
- Use streaming or batch processing where libraries support it.
- Eliminate unbounded caches and long-lived object retention.
- Re-measure under production-like workloads after JVM adjustments.

Switching garbage collectors or enlarging the heap does not automatically eliminate every pause. Base tuning on GC logs, JFR profiles, and real resource limits.

## 5. Unstable Network Connections and Heartbeat Failures

Consumers must communicate with brokers and the group coordinator. Network instability can delay, drop, or time out heartbeats and requests.

Common causes:

- Packet loss or latency spikes.
- Unstable DNS resolution for broker hostnames.
- Firewalls or NAT closing idle connections.
- Network policies or service meshes resetting connections.
- Overloaded brokers responding slowly.
- TLS handshakes or certificate rotations causing interruptions.
- Clients reaching bootstrap servers yet failing to reach other brokers' `advertised.listeners`.
- Disrupted networking between consumer and coordinator even when paths to partition leaders remain healthy.

### 5.1. Distinguishing Poll Timeouts and Heartbeat Timeouts

If logs report the consumer failed to poll on time or exceeded `max.poll.interval.ms`, inspect application processing time, GC, and thread scheduling.

If logs show heartbeat failures, unreachable coordinators, or session timeouts, inspect networking, brokers, and JVM pauses.

A network outage can trigger both: hung requests slow down processing while heartbeats fail to reach the coordinator. Correlate client, broker, and infrastructure logs along the same timestamps.

### 5.2. Do Not Raise Timeouts Just to Mask Network Failures

Increasing `session.timeout.ms` helps groups tolerate slightly longer outages, but delays detecting genuinely dead consumers. If the network drops packets constantly or DNS is misconfigured, large timeouts only prolong outages and obscure visibility.

Inspect:

- Packet loss, round-trip latency, and TCP retransmissions.
- DNS resolution and advertised broker addresses.
- Firewall idle timeouts and connection resets.
- Broker request latency, network processor load, and request queues.
- TLS certificate expiration, truststores, and SASL authentication.
- Connectivity from the exact subnet/container where consumers run.

## 6. Consumer Configuration to Reduce Slow-Poll Rebalances

An illustrative configuration set for the classic group protocol:

~~~properties
bootstrap.servers=broker-1:9092,broker-2:9092
group.id=billing-service

enable.auto.commit=false

max.poll.records=100
max.poll.interval.ms=300000

session.timeout.ms=45000
heartbeat.interval.ms=3000

partition.assignment.strategy=org.apache.kafka.clients.consumer.CooperativeStickyAssignor
~~~

These values are only a starting point. They are not optimal for every workload. Adjust them based on batch processing duration, downstream latency, GC pauses, and network latency.

### 6.1. Choosing max.poll.interval.ms

Choose a value higher than tail-latency batch processing time, leaving headroom for:

- Slow database calls.
- Bounded retries.
- Normal GC pauses.
- CPU throttling or scheduling delays.
- Logging and offset commits.

Do not set it excessively high without alerts. If a consumer truly hangs, the group takes longer to detect that it is stalled.

### 6.2. Choosing max.poll.records

Pick a batch size the consumer can process and return to poll well within the poll interval. Start lower, measure p95/p99 batch processing times, then increase gradually to optimize throughput.

### 6.3. Choosing Session Timeout and Heartbeat

In the classic protocol, heartbeat interval must be lower than session timeout. Choose a session timeout able to withstand plausible brief interruptions in your environment without delaying failover excessively.

If using the new group protocol, check the corresponding broker and client configurations because several heartbeat/session settings are managed differently from the classic protocol.

## 7. Using pause/resume for Backpressure While Continuing to Poll

When downstreams are overloaded, a consumer can pause receiving records from one or more partitions using `pause()`. The poll loop continues calling `poll()` to maintain group progress and receive management events.

Model:

~~~text
Consumer poll loop
       |
       v
Check worker queue / downstream
       |
       +-- Queue full --> pause(partitions)
       |                    |
       |                    v
       |              continue poll()
       |
       +-- Queue drained --> resume(partitions)
                            |
                            v
                       resume processing
~~~

Illustrative Java example, assuming all `KafkaConsumer` operations run on the same poll thread:

~~~java
int maxPollRecords = 100; // Must match max.poll.records configuration.

while (running) {
    // Re-read current assignment after each poll/rebalance.
    Set<TopicPartition> assigned = consumer.assignment();

    if (!assigned.isEmpty()) {
        if (workerQueue.remainingCapacity() < maxPollRecords) {
            consumer.pause(assigned);
        } else {
            consumer.resume(assigned);
        }
    }

    ConsumerRecords<String, OrderEvent> records =
        consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, OrderEvent> record : records) {
        if (!workerQueue.offer(toTask(record))) {
            // Capacity invariant violated: halt processing and do not commit
            // offsets past this record. Production code must shut down safely.
            throw new IllegalStateException("Worker queue capacity invariant violated");
        }
    }
}
~~~

This is an illustrative skeleton with these assumptions: the worker queue has capacity at least equal to `max.poll.records`, only the poll thread enqueues tasks, and assignments are re-read after every poll. When remaining capacity drops below the maximum records a poll can return, the consumer pauses partitions before the next poll while continuing to poll to keep membership alive. If the capacity invariant is violated, the application must shut down safely without committing offsets past the un-enqueued record; never silently drop records.

Key points:

- `pause()` does not remove the consumer from the group.
- Keep calling poll while partitions are paused.
- Invoke pause/resume on the thread owning `KafkaConsumer`, as `KafkaConsumer` is not thread-safe.
- When new partitions are assigned, update the paused partition set according to current backpressure state.
- Never allow intermediate buffers to grow unbounded.

## 8. Worker Pools: Reducing Poll-Thread Time While Keeping Offsets Safe

Another approach lets the poll thread receive records quickly and offload work to a worker pool. This can raise throughput for I/O-bound workloads, though it complicates offset management and ordering.

Model:

~~~text
KafkaConsumer poll thread
       |
       v
ConsumerRecords
       |
       v
Bounded worker queue
       |
       +--> Worker 1
       +--> Worker 2
       +--> Worker 3
       |
       v
Per-partition completion tracker
       |
       v
Commit contiguously completed offsets
~~~

### 8.1. Use Bounded Queues

Never use cached thread pools or unbounded queues for Kafka records. If downstreams slow down, tasks pile up, consume memory, and eventually create GC pressure.

Use bounded queues and pause partitions when queues hit a high watermark. Resume when queues drop below a low watermark to avoid rapid pause/resume oscillation.

### 8.2. Commit Based on Contiguously Completed Offsets

Suppose a partition returns offsets 10, 11, and 12. Workers finish offset 12 before offset 10. The consumer must not commit past offset 10 while earlier records remain unfinished.

Kafka commits store the next offset to read. If offset 10 is the earliest incomplete record, do not commit offset 13 just because record 12 succeeded. Track contiguous completion progress per partition.

### 8.3. Protecting Business Ordering

If events sharing a key must be processed sequentially, you can:

- Use worker lanes partitioned by partition or key.
- Ensure a given key has at most one active task at a time.
- Use sequence/version checks to detect out-of-order events.
- Use idempotency to tolerate redelivered records.
- Commit only after preceding tasks in the partition have completed.

Do not enqueue records into a worker pool and immediately commit upon enqueueing. If the process dies before workers finish, committed records may never be re-read.

## 9. Rebalance Listeners and Handling Revoked Partitions

When a group rebalances, applications must handle in-flight work state for revoked partitions.

The Kafka Java API provides `ConsumerRebalanceListener` with callbacks such as:

- `onPartitionsRevoked()`: partitions are about to be revoked during rebalance; the application can finish or safely commit progress.
- `onPartitionsAssigned()`: new partitions are assigned; the application can initialize state or resume/pause appropriately.
- `onPartitionsLost()`: partition ownership is already lost; the application must not assume commit rights or proceed as before.

Example:

~~~java
consumer.subscribe(
    List.of("orders"),
    new ConsumerRebalanceListener() {
        @Override
        public void onPartitionsRevoked(
                Collection<TopicPartition> partitions) {
            // Commit only offsets of contiguously and safely processed records.
            commitCompletedOffsets(partitions);
            stopOrDrainTasks(partitions);
        }

        @Override
        public void onPartitionsAssigned(
                Collection<TopicPartition> partitions) {
            initializePartitionState(partitions);
        }

        @Override
        public void onPartitionsLost(
                Collection<TopicPartition> partitions) {
            // Partitions lost; cancel unfinished tasks
            // or ensure they do not write stale side effects.
            cancelTasks(partitions);
        }
    }
);
~~~

The methods in the example are placeholders for application logic. Draining workers must be time-bounded; never let rebalance callbacks block indefinitely. If partitions are lost, another consumer may already be processing them, so old tasks must not continue writing unprotected side effects.

With asynchronous processing, a completion tracker is required to know which records completed before committing. If work cannot finish within the revocation window, letting records be re-read is usually safer than committing past unfinished work.

## 10. Cooperative Rebalancing and Static Membership

These two mechanisms can reduce disruption from membership changes, but do not fix the root causes of repeated rebalances.

### 10.1. CooperativeStickyAssignor

Eager rebalance typically revokes entire assignments before redistributing. Cooperative rebalancing transfers partitions incrementally, reducing how many partitions must pause at once.

For the classic Java consumer protocol, you can configure:

~~~properties
partition.assignment.strategy=org.apache.kafka.clients.consumer.CooperativeStickyAssignor
~~~

Ensure all members in the group have compatible assignor configurations. Switching assignors should follow a rollout plan suited to your Kafka version and existing configs.

Cooperative assignors reduce disruption scope during some rebalances. They do not prevent members from being evicted due to slow polls, GC pauses, or network drops.

### 10.2. Static Membership

`group.instance.id` gives a consumer a stable member identity. When an instance restarts briefly and returns with the same ID within timeout bounds, Kafka can retain its assignment longer and avoid unnecessary rebalances.

Example:

~~~properties
group.id=billing-service
group.instance.id=billing-worker-03
~~~

Each concurrently running instance in a group must have a unique `group.instance.id`. If multiple processes use the same ID, one member may be fenced or replaced.

Static membership helps during short restarts or controlled rollouts. It is not a cure for chronically blocked poll loops. For a static member exceeding `max.poll.interval.ms`, partition revocation may be delayed until the session timeout expires; this can lengthen failover time if the instance genuinely died.

## 11. Configuration and Handling in Spring Kafka

In Spring Kafka, the listener container manages the poll loop and consumer lifecycle. However, if a listener executes slowly and synchronously, the listener thread also delays the next poll.

Consumer factory configuration example:

~~~java
@Bean
public ConsumerFactory<String, OrderEvent> consumerFactory() {
    Map<String, Object> properties = new HashMap<>();

    properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
                   "localhost:9092");
    properties.put(ConsumerConfig.GROUP_ID_CONFIG,
                   "billing-service");
    properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
                   false);
    properties.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG,
                   100);
    properties.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG,
                   300_000);
    properties.put(ConsumerConfig.SESSION_TIMEOUT_MS_CONFIG,
                   45_000);
    properties.put(ConsumerConfig.HEARTBEAT_INTERVAL_MS_CONFIG,
                   3_000);

    return new DefaultKafkaConsumerFactory<>(
        properties,
        new StringDeserializer(),
        new JsonDeserializer<>(OrderEvent.class, false)
    );
}
~~~

This example targets the classic group protocol; check your Kafka client and Spring Kafka versions, especially if moving to the new consumer group protocol.

### 11.1. Limiting Concurrency by Partition

Listener container concurrency can create multiple consumer instances in the same group:

~~~java
@Bean
public ConcurrentKafkaListenerContainerFactory<String, OrderEvent>
        kafkaListenerContainerFactory(
            ConsumerFactory<String, OrderEvent> consumerFactory) {

    var factory =
        new ConcurrentKafkaListenerContainerFactory<String, OrderEvent>();

    factory.setConsumerFactory(consumerFactory);
    factory.setConcurrency(4);
    return factory;
}
~~~

Concurrency does not assign a single partition to multiple members concurrently within the same group. Setting concurrency higher than the partition count does not solve slow polling on a hot partition.

### 11.2. Keeping Listeners Short and Bounded

~~~java
@KafkaListener(
    topics = "orders",
    groupId = "billing-service"
)
public void consume(OrderEvent event) {
    billingService.processQuickly(event);
}
~~~

If `processQuickly` actually calls multiple services or blocks on the database for a long time, the listener can still exceed the poll interval. Optimize downstreams, size batches appropriately, pause/resume the container, or switch to an asynchronous processing model with proper offset tracking.

Do not spawn unbounded threads per record inside a listener without bounded queues and completion tracking. That merely shifts the problem from the poll thread to memory and offset management.

## 12. Evidence-Based Rebalance Storm Diagnosis

Correlate consumer, broker, JVM, and network logs across the exact same time window.

### 12.1. Inspecting Group State and Lag

Using the CLI:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server broker-1:9092 \
  --describe \
  --group billing-service
~~~

Observe:

- Do members change continuously?
- Do partitions frequently switch consumer IDs?
- Is lag growing across the whole group or only a few partitions?
- Are any partitions stuck at the same offset?
- Do assignment changes coincide with deployments or restarts?

Depending on Kafka version, additional flags can display detailed member and assignment info.

### 12.2. Inspecting Consumer Logs

Look for messages related to:

- Poll interval exceeded or consumer failing to resume polling.
- Heartbeat failures or session timeouts.
- Members removed from the group.
- Rebalance started/completed.
- Coordinator unavailable or coordinator discovery.
- Commit failures due to generation/member changes.

Exact log messages and exception names vary across client versions. Focus on root causes and timestamps rather than matching only a single hardcoded log string.

### 12.3. Inspecting Consumer Metrics

Useful metrics depending on client version and exporter:

| Metric / Metric Group | Signal to Watch |
|---|---|
| `time-between-poll-max` or poll timing | Growing gaps between polls |
| `last-poll-seconds-ago` | Consumer has gone a long time without polling |
| `poll-idle-ratio-avg` | How much time the poll loop spends idle |
| Heartbeat rate/response time | Slow, failed, or interrupted heartbeats |
| Rebalance rate/total/latency | Rebalance frequency and duration |
| `records-lag-max` | Highest per-partition lag |
| Commit latency/failure | Slow or failing commits during rebalances |
| Assigned partitions | Partition counts and assignment churn |

Specific metric names vary by Kafka client version and exporter. Do not assume every JMX exporter exposes identical names.

### 12.4. Inspecting JVM and Network

Cross-check:

- GC pause and safepoint logs.
- CPU utilization and container CPU throttling.
- Heap occupancy, allocation rates, and memory pressure.
- Thread dumps showing whether the poll thread is computing, blocked, or waiting on locks.
- Network RTT, packet loss, TCP retransmissions, and connection resets.
- Broker request latency, coordinator logs, and broker restarts.

If rebalances occur right when a 40-second GC pause happens while session timeout is 30 seconds, GC is a strong suspect. If poll intervals are exceeded while heartbeats remain steady beforehand, focus on listener processing time or the poll loop.

## 13. Cause-Specific Remediation Workflow

| Cause | Primary Remediation | What to Avoid |
|---|---|---|
| Batch processing too slow | Lower `max.poll.records`, optimize handlers, cap retries | Raising poll interval without measuring batch time |
| Slow downstreams | Explicit timeouts, bulkheads, pause/resume, bounded queues | Waiting indefinitely inside listeners |
| Long GC pauses | Analyze GC/JFR, reduce allocations, tune heap and payloads | Changing GC or heap size by guesswork |
| Flaky networking | Fix DNS, routing, firewalls, TLS, `advertised.listeners` | Raising session timeout to hide sustained packet loss |
| Rebalances from restarts | Static membership if suitable, controlled rollouts | Reusing duplicate `group.instance.id` values |
| Disruptive assignments | `CooperativeStickyAssignor` if compatible | Thinking cooperative rebalance stops all rebalances |
| Overloaded worker pools | Bounded queues, pause partitions, completion tracking | Unbounded queues and committing on enqueue |
| Hot partition | Review key distribution and per-key work | Adding consumers without raising partitions or changing partitioning |

Practical troubleshooting sequence:

1. Record rebalance timestamps and affected members.
2. Identify whether the trigger is poll interval, heartbeat/session, or coordinator/network.
3. Measure p95/p99 batch processing times and GC pauses.
4. Test networking from the exact environment running consumers.
5. Tune batch sizes or downstream handling first.
6. Adjust timeouts only after gathering concrete measurements.
7. Consider cooperative rebalance or static membership if deployment models align.
8. Monitor lag, rebalance rates, and poll durations after changes.

## 14. Checklist for Preventing Repeated Rebalances

| Item | Verification Question |
|---|---|
| Poll loop | Is poll called regularly under every backpressure state? |
| Batch size | Is p99 processing time per batch below `max.poll.interval` with headroom? |
| Downstream | Are timeouts finite and retries bounded? |
| GC | Do long GC pauses or safepoints coincide with rebalances? |
| Network | Are there packet loss, DNS errors, or connection resets? |
| Heartbeat | Do session timeout and heartbeat interval match the group protocol? |
| Worker pool | Are queues bounded with threshold-based pause/resume? |
| Offsets | Are only contiguously succeeded offsets committed per partition? |
| Rebalance callbacks | Are revoked, assigned, and lost handled safely? |
| Assignment | Has a cooperative assignor been considered where appropriate? |
| Static membership | Is `group.instance.id` unique and stable? |
| Monitoring | Are alerts configured for rebalance rate, lag, poll intervals, and GC pauses? |

## 15. Common Misconceptions

- **“As long as heartbeats succeed, a consumer cannot be rebalanced.”** Consumers can still exceed `max.poll.interval.ms` while background heartbeats continue.
- **“max.poll.interval.ms is the timeout waiting for a broker poll response.”** It limits the gap between two application `poll()` invocations.
- **“Raising session.timeout.ms fixes slow polls.”** Slow polls are governed by `max.poll.interval.ms`; session timeout monitors heartbeats.
- **“Lowering heartbeat.interval.ms fixes unstable networks.”** More frequent heartbeats do not fix packet loss, DNS issues, or disconnected brokers.
- **“GC only affects memory.”** Stop-the-world pauses can freeze both polling and heartbeating, costing membership.
- **“pause() removes the consumer from the group.”** Pausing partitions stops fetching records for those partitions, yet the consumer must keep polling to stay active.
- **“Increasing concurrency always stops rebalances.”** More consumers can raise membership churn and will not fix a slow listener.
- **“CooperativeStickyAssignor eliminates all rebalances.”** It narrows partition revocation during certain rebalances; it does not eliminate member timeouts.
- **“Offloading records to a worker pool and committing immediately is safe.”** If the process crashes before workers finish, committed records can be lost from application processing.
- **“Static membership cures hung consumers.”** Static membership may delay partition revocation; it does not make a stuck poll loop advance.

## 16. Conclusion

Repeated rebalances usually indicate a consumer cannot sustain steady poll or heartbeat cadences. Long record processing can breach `max.poll.interval.ms`; long GC pauses can block both polling and heartbeating; unstable networks can prevent heartbeats from reaching the coordinator within `session.timeout.ms`.

Measure time between polls, batch processing durations, GC pauses, and network latency to pinpoint the true cause. Shrink batch sizes when needed, avoid blocking the poll loop with long retries, pair bounded worker pools with pause/resume, commit contiguously processed offsets safely, and implement rebalance callbacks properly. Cooperative rebalancing and static membership reduce disruption in suitable scenarios, yet lasting stability comes from eliminating why consumers repeatedly appear inactive.
