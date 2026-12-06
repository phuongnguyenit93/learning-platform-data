# Heartbeat, Session Timeout, and Detecting Disconnected Members

## Lesson Objectives

A Kafka consumer group needs to know which consumers are still participating in the group and which ones have stopped or lost connectivity. In the classic protocol, consumers periodically send heartbeats to the group coordinator. If the coordinator does not receive a heartbeat within the session timeout window, the member is considered lost and its partitions can be reassigned. This mechanism enables the group to self-recover when a process crashes, a machine loses network connectivity, or a consumer can no longer maintain its connection.

Heartbeats are not the only mechanism tracking consumer health. Kafka also monitors poll progress via the max poll interval. A consumer may still send heartbeats while taking too long to process records and failing to call poll on time; in that case, the group can also evict the member. Understanding both mechanisms is essential to prevent continuous rebalances and avoid slowing down recovery.

After this lesson, learners can:

- Explain heartbeats and the role of the group coordinator.
- Describe how session timeout detects disconnected consumers.
- Distinguish session.timeout.ms, heartbeat.interval.ms, and max.poll.interval.ms.
- Identify root causes of delayed heartbeats or consumer eviction from a group.
- Configure timeouts appropriate for record processing duration.
- Understand static membership via group.instance.id and its impact on recovery time.
- Monitor rebalances, heartbeats, and consumer groups using CLI, logs, and metrics.
- Handle partition revocation/loss in Java and Spring Kafka.

## 1. Why Does a Consumer Group Need Heartbeats?

A consumer group distributes topic partitions across multiple consumers. Kafka needs to know which members are active to decide which partitions belong to which consumer. If a consumer stops unexpectedly, the group must detect the failure and redistribute partitions so remaining consumers can continue processing.

Consumers send heartbeats to the group coordinator periodically. The coordinator records member liveness. If no heartbeat arrives within the session timeout, the coordinator marks the member invalid and triggers a rebalance.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant G as Group Coordinator
    participant O as Other Consumer
    C->>G: JoinGroup / SyncGroup
    G-->>C: Partition assignment
    loop While active
        C->>G: Heartbeat
        G-->>C: Heartbeat response
    end
    Note over C,G: Consumer disconnects or process stops
    G->>G: Session timeout expires
    G-->>O: Start rebalance / reassign partitions
~~~

A heartbeat tells the coordinator that the member can still communicate with the group. It does not confirm that the application has finished processing records, committed to a database, or completed business logic.

## 2. Group Coordinator and Member Lifecycle

Each consumer group has a group coordinator responsible for coordinating group membership and offsets. The coordinator is determined from the partition of the internal __consumer_offsets topic mapped to the group ID.

When a consumer joins a group under the classic protocol, the general flow is:

1. The consumer locates the group coordinator.
2. The consumer sends JoinGroup to join the group.
3. The coordinator handles membership and elects a group leader for the assignment distribution step under the classic protocol.
4. The consumer receives its assignment via SyncGroup.
5. The consumer begins fetching records from its assigned partitions.
6. The consumer sends periodic heartbeats to maintain membership.

If a consumer leaves the group intentionally, it can send LeaveGroup. If the process crashes or the network drops abruptly, the coordinator receives no leave notification and must rely on session timeout to detect the disconnected member.

The group coordinator also manages the group's committed offsets. Heartbeats and offset commits are two different request types: heartbeats maintain membership, whereas commits save reading progress so the group can resume after a restart or rebalance.

## 3. How Do Heartbeats Work?

In the Kafka Java Consumer using the classic group protocol, heartbeats are typically sent by a background thread of the consumer client. The application must still continue calling poll as required; the heartbeat thread does not replace the application's poll loop.

Main steps:

1. The consumer joins the group and receives an assignment.
2. The consumer client starts the background heartbeat mechanism.
3. At each heartbeat interval, the client sends a Heartbeat request to the coordinator.
4. The coordinator responds if the member remains valid in the current generation/group epoch.
5. If the coordinator receives no heartbeat within the session timeout, the member can be removed from the group.
6. The group runs a rebalance to redistribute partitions.

~~~mermaid
flowchart TD
    A[Consumer has assignment] --> B[Heartbeat timer expires]
    B --> C[Send Heartbeat request]
    C --> D{Coordinator responds?}
    D -->|Yes| E[Renew member status]
    E --> B
    D -->|No| F[Retry or handle error per client]
    F --> G{Session timeout expired?}
    G -->|No| B
    G -->|Yes| H[Member considered lost]
    H --> I[Group rebalance]
~~~

Heartbeats can fail due to a stopped process, network partition, DNS or routing errors, overloaded broker/coordinator, long JVM pauses, or the consumer failing to run its background thread in time. A single failed heartbeat does not necessarily evict the member immediately; what matters is whether the coordinator receives a valid heartbeat within the session timeout window.

## 4. Three Frequently Confused Settings

Three settings must be understood together:

| Setting | Role | Question it answers |
|---|---|---|
| heartbeat.interval.ms | Cadence at which the client sends heartbeats in the classic protocol | How frequently does the consumer report that it is alive? |
| session.timeout.ms | How long the coordinator waits for a valid heartbeat before evicting a member in the classic protocol | How long without contact before considering a member dead? |
| max.poll.interval.ms | Maximum time between two poll calls by the application | How long is the consumer allowed to spend processing before it must poll again? |

### 4.1. heartbeat.interval.ms

heartbeat.interval.ms defines the interval between heartbeat requests. This value must be smaller than session.timeout.ms. A common rule of thumb in the classic protocol is to keep the heartbeat interval at no more than about one-third of the session timeout.

Example:

~~~properties
heartbeat.interval.ms=3000
session.timeout.ms=10000
~~~

The consumer attempts to send a heartbeat roughly every three seconds, while the coordinator waits up to ten seconds from the last valid heartbeat before considering the member lost. These numbers are examples only; balance failure detection speed, network jitter, and coordinator load.

Heartbeats that are too frequent increase request rate and coordinator load. Heartbeats that are too infrequent slow failure detection and require a larger session timeout to avoid evicting members over brief delays.

### 4.2. session.timeout.ms

session.timeout.ms is the window the coordinator waits for a valid heartbeat. When it expires, the coordinator considers the member inactive and begins handling the membership change.

Low session timeout:

- Detects dead consumers faster.
- Can increase false rebalances during brief network or JVM delays.
- More sensitive to broker load and network jitter.

High session timeout:

- More tolerant of transient interruptions.
- Lengthens the time to detect genuinely dead consumers.
- Partitions may wait longer before being reassigned.

Classic protocol brokers enforce minimum and maximum session timeouts via group.min.session.timeout.ms and group.max.session.timeout.ms. Client-supplied values must fall within the broker-permitted range.

### 4.3. max.poll.interval.ms

max.poll.interval.ms bounds the duration between two application calls to poll(). It protects the group from a consumer that holds onto membership while making no progress fetching records.

For example, a consumer receives a batch of records and processes it synchronously for 7 minutes. If max.poll.interval.ms is only 5 minutes, the consumer can exceed the poll interval even if the heartbeat thread continues sending heartbeats during processing. Upon timeout, the consumer is considered stalled and may leave the group; partitions are reassigned according to membership rules.

For a static member with group.instance.id, when the max poll interval expires, the consumer stops heartbeating and partitions may only be reassigned after the session timeout, rather than transferring immediately. This reduces immediate rebalances on instance restarts, but can extend recovery time.

If record processing takes a long time, consider:

- Reducing max.poll.records so each batch contains fewer records.
- Increasing max.poll.interval.ms based on a bounded worst-case processing time.
- Optimizing business processing and avoiding prolonged blocking I/O on the consumer thread.
- Using pause/resume or an asynchronous processing model with controlled acknowledgments and ordering.
- Monitoring time between polls and batch processing duration.

Do not increase session.timeout.ms to work around a consumer stuck in a callback if the actual cause is max.poll.interval.ms.

## 5. Classic Consumer Configuration Example

Kafka Java Consumer configuration example:

~~~java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-projection");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class.getName());

props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

// Illustrative values for the classic group protocol.
props.put(ConsumerConfig.HEARTBEAT_INTERVAL_MS_CONFIG, 3000);
props.put(ConsumerConfig.SESSION_TIMEOUT_MS_CONFIG, 10000);
props.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG, 300000);
props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 100);
~~~

With this configuration, the application must call poll more frequently than every five minutes. Each poll returns at most 100 records per max.poll.records, though actual processing time still depends on payload, database, and business logic.

Simple poll loop example:

~~~java
while (running) {
    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, String> record : records) {
        process(record);
    }

    consumer.commitSync();
}
~~~

If process(record) takes too long, the loop fails to call poll again and can exceed max.poll.interval.ms. Estimate batch processing time:

~~~text
Batch processing time
  = records in batch x average processing time per record
    + database/network overhead
    + retry and backoff time
~~~

Base your design on p95/p99 or bounded worst-case processing time, not just average duration.

## 6. What Happens When Heartbeats Are Lost?

Common causes:

| Cause | What happens | What to check |
|---|---|---|
| Consumer process killed/crashed | No more heartbeats from the member | Check process exits, container restarts, and JVM logs |
| Host or container loses network | Heartbeats do not reach the coordinator | Check DNS, routing, firewall, packet loss, and broker endpoints |
| Long JVM stop-the-world pause | Heartbeat thread cannot run during the pause | Check GC pauses, heap pressure, and CPU saturation |
| Overloaded coordinator | Slow heartbeat responses or request timeouts | Check broker CPU, request queues, network, and coordinator load |
| Consumer processing takes too long | Poll is not called on time; max poll interval exceeded | Check batch size, listener duration, and max.poll.interval.ms |
| Session timeout too low | Brief jitter can cause member eviction | Evaluate heartbeat interval and timeout against actual network conditions |
| Many consumers starting/stopping simultaneously | Group membership changes continuously | Check deployment rollouts, autoscaling, and static membership |

### 6.1. Session Expired and Rebalance

When the coordinator receives no heartbeat within the session timeout, it can mark the member dead. Partitions held by that member must be reassigned to active consumers.

Redistribution can cause:

- Another consumer begins reading the revoked partitions.
- The consumer group runs a rebalance and may pause fetching during part of the process.
- Records without committed offsets may be re-read.
- Revoke/assigned/lost callbacks fire depending on partition state and protocol.

If the application commits offsets at the wrong time, a rebalance can cause duplicate processing or skipped processing. Tie offset commits to business outcomes and use idempotency where needed.

### 6.2. Healthy Heartbeats Do Not Mean Healthy Processing

Heartbeats only prove the client can still communicate with the coordinator. A consumer can still heartbeat steadily while:

- Processing records very slowly.
- Suffering downstream database bottlenecks.
- Accumulating increasing consumer lag.
- Hitting a hot key on one partition.
- Having its processing thread blocked while the heartbeat thread continues running.

Therefore, monitor heartbeats, poll progress, rebalances, and consumer lag together. Do not use heartbeat success as the sole indicator that a consumer is processing cleanly.

## 7. Static Membership with group.instance.id

By default, a consumer is identified by a member ID managed by the group coordinator. When a consumer restarts, it can rejoin with a new member ID and trigger a rebalance.

Static membership allows the application to assign a stable group.instance.id to a logical instance:

~~~java
props.put(ConsumerConfig.GROUP_INSTANCE_ID_CONFIG, "order-consumer-1");
~~~

If the instance restarts within the session timeout and returns with the same group.instance.id, Kafka can preserve its assignment so the member resumes without redistributing the whole group like a new dynamic member.

Benefits:

- Reduces rebalances during rolling restarts or short restarts.
- Keeps assignments more stable for consumers with local state/caches.
- Reduces disruption in deployments with persistent instance identities.

Limitations and risks:

- group.instance.id must be unique within a group.
- If two processes use the same ID simultaneously, the older member can be fenced or receive a duplicate static member error.
- Static membership can lengthen the time before partitions are reassigned when an instance genuinely dies, because the coordinator must wait for the session timeout.
- Do not use hostnames or constantly changing IDs if you want stable membership.

Static membership fits deployments with clear identities such as StatefulSet ordinals or fixed instance names. With autoscaling that creates random instances, carefully design IDs and member lifecycles.

The static membership behavior described here applies to the classic group protocol. When switching to group.protocol=consumer, do not assume group.instance.id behaves identically or has the same support across every version. Check the compatibility matrix and broker/client documentation for your deployed version before enabling these features together.

## 8. Classic Protocol and the New Consumer Group Protocol

The client-side heartbeat settings above describe the classic consumer group protocol. Modern Kafka also introduces a new consumer group protocol, enabled via group.protocol=consumer in supported versions.

Key differences:

| Aspect | Classic protocol | New consumer protocol |
|---|---|---|
| Protocol configuration | group.protocol=classic or default depending on version | group.protocol=consumer |
| Heartbeat interval | Client configures heartbeat.interval.ms | Broker-managed via group.consumer.heartbeat.interval.ms |
| Session timeout | Client configures session.timeout.ms within broker bounds | Broker-managed via group.consumer.session.timeout.ms |
| Assignment distribution | Group leader computes using classic assignor | Coordinator manages assignment under the new protocol |
| Rebalance | Can use eager or cooperative assignors depending on configuration | New protocol design reduces stop-the-world pauses and supports incremental assignment |

Do not copy classic heartbeat.interval.ms and session.timeout.ms values straight over to the new consumer protocol expecting identical effects. When using group.protocol=consumer, check broker settings and documentation for the running Kafka version.

Example explicitly declaring classic:

~~~properties
group.protocol=classic
heartbeat.interval.ms=3000
session.timeout.ms=10000
~~~

Example selecting the new consumer protocol on a supported version:

~~~properties
group.protocol=consumer
~~~

Heartbeat and session timeout values are then governed on the broker according to the new consumer group protocol configuration. Feature availability and support depend on broker/client versions; verify compatibility before rolling out.

## 9. Handling Partitions During Rebalance

The Java Consumer API provides ConsumerRebalanceListener so applications can react when partitions are assigned, revoked, or lost.

~~~java
consumer.subscribe(
    List.of("orders"),
    new ConsumerRebalanceListener() {
        @Override
        public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
            // Safely finish work and commit processed offsets.
            commitProcessedOffsets(partitions);
            releasePartitionResources(partitions);
        }

        @Override
        public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
            initializePartitionResources(partitions);
        }

        @Override
        public void onPartitionsLost(Collection<TopicPartition> partitions) {
            // Ownership is already lost; do not assume commits are still valid.
            discardLocalOwnershipState(partitions);
        }
    }
);
~~~

The helper methods in this example represent application logic. Distinguish:

- onPartitionsRevoked: the group is revoking partitions; the application has a chance to complete/commit processed work by design.
- onPartitionsAssigned: partitions have been assigned to the consumer; the application can initialize state or seek offsets as needed.
- onPartitionsLost: the consumer has already lost ownership of the partitions, such as due to session timeout or a rebalance that progressed; do not assume you can commit as during normal revocation.

Avoid prolonged synchronous commits inside callbacks if doing so slows down the rebalance. Only commit offsets up to the next position of successfully processed records and ensure incomplete records are not skipped.

## 10. Spring Kafka: Container-Managed Polling and Heartbeats

With Spring Kafka, the listener container creates and manages the Kafka Consumer, poll loop, and lifecycle. Applications typically configure consumer properties in application.yml:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: order-projection
      enable-auto-commit: false
      properties:
        group.protocol: classic
        heartbeat.interval.ms: 3000
        session.timeout.ms: 10000
        max.poll.interval.ms: 300000
        max.poll.records: 100
~~~

Listener example:

~~~java
@Component
public class OrderListener {

    @KafkaListener(
        topics = "orders",
        groupId = "order-projection",
        concurrency = "3"
    )
    public void consume(ConsumerRecord<String, String> record) {
        processOrder(record);
    }
}
~~~

Concurrency creates multiple consumers inside the listener container, though the number of consumers actually receiving partitions depends on the topic's partition count and assignment. If the listener processes slowly synchronously, the consumer thread fails to return to poll on time and can exceed max.poll.interval.ms.

When processing takes a long time:

- Reduce max.poll.records to limit how many records arrive per batch.
- Choose concurrency aligned with the partition count and downstream capacity.
- Optimize database queries and avoid external calls with excessively long timeouts.
- Configure bounded retries/backoff.
- If offloading work to an executor, explicitly manage acknowledgments, offsets, and ordering; do not let the container commit before asynchronous work completes.

Spring Kafka also provides pause/resume mechanisms and container error handlers. Use them according to your Spring Kafka version; do not simply raise the session timeout to mask a blocked listener.

## 11. Monitoring Heartbeats and Consumer Groups

### 11.1. Kafka CLI

Inspect group state and offsets:

~~~bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-projection
~~~

Inspect members and assignments:

~~~bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-projection --members --verbose
~~~

Inspect group state:

~~~bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-projection --state
~~~

Depending on the Kafka version, display options may vary. Use the script bundled with your cluster version and check help if an option is unsupported.

### 11.2. Logs to Watch

Look for indicators such as:

- Heartbeat request timeout or coordinator unavailable.
- Session expired or member removed.
- max.poll.interval.ms exceeded.
- Rebalance started/completed.
- Commit failed because generation/member changed.
- Static member fenced or duplicate instance ID.

Correlate timestamps across consumer and broker logs to determine the last heartbeat, when the coordinator evicted the member, and when the rebalance completed.

### 11.3. Metrics

Useful consumer metrics include:

| Metric | Meaning |
|---|---|
| heartbeat-rate / heartbeat-total | Heartbeat rate and total count |
| heartbeat-response-time-max | Maximum heartbeat response latency |
| last-heartbeat-seconds-ago | Time elapsed since the last heartbeat |
| rebalance-rate-per-hour / rebalance-total | Rebalance frequency and total count |
| rebalance-latency-avg / rebalance-latency-max | Rebalance latency |
| assigned-partitions | Number of partitions currently assigned |
| records-lag-max | Maximum consumer lag |

Exact metric names and export formats depend on the client/JMX exporter version. Verify that metrics exist in your actual environment before building dashboards or alerts.

Monitor heartbeats, rebalances, poll intervals, processing latency, and consumer lag together. Steady heartbeats combined with continuously rising lag usually indicate a throughput/downstream problem rather than a membership issue.

## 12. Common Troubleshooting Scenarios

| Symptom | Possible cause | Remediation |
|---|---|---|
| Members repeatedly removed due to session timeout | Heartbeats do not reach the coordinator in time | Check network, GC pauses, CPU, broker load, and increase timeout with justification |
| Continuous rebalances even though consumer process is alive | max.poll.interval.ms exceeded or deployments restarting repeatedly | Reduce batch size, optimize listener, tune poll interval, and roll out in batches |
| Slow heartbeat responses | Overloaded coordinator/broker or high network latency | Check broker request queues, CPU, network, and coordinator |
| Consumer lag rising while heartbeats remain normal | Slow record processing or downstream bottleneck | Measure processing latency, DB latency, concurrency, and partition skew |
| Static member fenced | Duplicate group.instance.id | Ensure a unique ID for every instance in the group |
| Partitions reassigned slowly after an instance dies | High session timeout or static membership | Evaluate the trade-off between restart stability and failover time |
| Commit fails after rebalance | Generation/member changed or partitions lost | Commit at proper lifecycle points, handle revoke/lost, and avoid committing unprocessed offsets |
| Heartbeats lost during GC | JVM pause exceeds timeout window | Inspect GC logs, heap usage, allocation rate, and CPU saturation |

Do not treat every symptom by blindly increasing session.timeout.ms. If the cause is slow listener processing, look at max.poll.interval.ms and batch size. If the cause is GC pauses, fix heap/GC behavior. If the cause is networking, fix connectivity and latency.

## 13. Hands-On Exercises

### Exercise 1: Observing Normal Heartbeats

1. Create topic orders-lab with at least three partitions.
2. Start two consumers in the same group.
3. Configure heartbeat.interval.ms=3000 and session.timeout.ms=10000 in the classic protocol.
4. Use the CLI to inspect members, assignments, and state.
5. Observe heartbeat metrics and rebalance metrics.

**Expected result:** consumers maintain stable membership when heartbeats are regular and poll continues to be called.

### Exercise 2: Simulating a Disconnected Consumer

1. In a lab environment, start a consumer in a group.
2. Abruptly stop the consumer process or block its network in a controlled way.
3. Observe when the coordinator detects the missing member.
4. Verify partitions are reassigned to remaining consumers.
5. Compare recovery time with a short versus long session.timeout.ms.

Do not block networks or kill processes on a production cluster.

### Exercise 3: Distinguishing Session Timeout from Max Poll Interval

1. Configure max.poll.records small enough to observe easily.
2. Add simulated long processing inside the listener.
3. Set max.poll.interval.ms shorter than the batch processing time.
4. Observe the member leaving the group even while the process stays alive.
5. Increase max.poll.interval.ms or reduce batch size and compare.

**Expected result:** learners can explain how heartbeats and poll progress are two separate mechanisms.

### Exercise 4: Static Membership

1. Configure a stable group.instance.id for each consumer instance.
2. Restart an instance within the session timeout window.
3. Observe assignments and rebalance count.
4. Try starting two instances with the same group.instance.id in the lab.
5. Explain fencing behavior and the trade-offs of static membership.

## 14. Self-Check Questions

1. Which component in Kafka receives consumer heartbeats?
2. What does the coordinator rely on to determine a member is lost?
3. How does heartbeat.interval.ms differ from session.timeout.ms?
4. What situation does max.poll.interval.ms protect the group against?
5. Why can a consumer have normal heartbeats and still be evicted from the group?
6. What trade-offs do low versus high session timeouts introduce?
7. In what scenarios does group.instance.id help reduce rebalances?
8. Why can static membership extend failover time?
9. How does onPartitionsRevoked differ from onPartitionsLost?
10. When consumer lag increases while heartbeats are stable, what should you check?
11. How does the new consumer protocol differ from the classic protocol in managing heartbeat/session timeouts?
12. Why should you not simply increase session timeout to deal with a blocked listener?

By understanding heartbeats as a membership liveness signal, session timeout as the disconnect detection window, and max poll interval as the application poll progress limit, operators can select sensible timeouts, cut down spurious rebalances, and shorten recovery time when consumers genuinely fail.
