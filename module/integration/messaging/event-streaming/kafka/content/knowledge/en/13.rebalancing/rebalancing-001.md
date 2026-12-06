# Triggers That Cause a Rebalance

## Lesson Objectives

A rebalance is the process by which Kafka redistributes partitions among members of a consumer group. This process is necessary when the number of members, subscriptions, or the set of partitions changes. However, overly frequent rebalances can cause consumers to pause receiving data, increase latency, and force in-progress work to be resumed or re-executed.

After this lesson, you will be able to:

- Explain when Kafka needs to rebalance a consumer group.
- Distinguish between membership changes, subscription changes, and heartbeat/poll failures.
- Identify the impact of `session.timeout.ms`, `heartbeat.interval.ms`, and `max.poll.interval.ms`.
- Understand why new topics, partition increases, or regex subscriptions can change assignments.
- Distinguish normal rebalances from continuous rebalances caused by misconfiguration or incidents.
- Use logs, metrics, and Kafka CLI to find the member or partition causing a rebalance.
- Reduce unintended rebalances while maintaining the ability to detect failed consumers.

## 1. What Is a Rebalance?

A consumer group divides the partitions of subscribed topics among its consumer members. When the set of members or the set of partitions to read changes, Kafka must recalculate assignments so that members have appropriate partition ownership. The process of calculating and applying new assignments is called a **rebalance**.

For example, the `order-service` group has three members and six partitions:

```text
Before rebalance
  P0  P1  P2  P3  P4  P5
   |   |   |   |   |   |
   v   v   v   v   v   v
  C1  C1  C2  C2  C3  C3

C3 leaves group
       |
       v
Group detects membership change
       |
       v
Calculate new assignment
       |
       v
After rebalance
  P0  P1  P2  P3  P4  P5
   |   |   |   |   |   |
   v   v   v   v   v   v
  C1  C1  C1  C2  C2  C2
```

The diagram only illustrates one possible distribution. Actual assignments depend on the partition assignor, number of members, subscriptions, and group state.

A rebalance is not an error. It is a normal mechanism for a group to adapt to scaling out, scaling in, topic changes, or member failures. Problems arise when rebalances occur continuously, take too long, or repeat without legitimate changes.

## 2. Main Cause Categories

Causes are typically grouped into four categories:

1. **Membership changes:** a new consumer joins, or a consumer closes, crashes, or is considered no longer active.
2. **Subscription changes:** the application changes its topic list, a regex begins matching a new topic, or a consumer leaves a subscription.
3. **Partition metadata changes:** topics are created/deleted or the number of partitions changes, altering the set of partitions the group cares about.
4. **Coordinator or group communication issues:** heartbeats, polls, network, broker, or coordinator are unstable.

These causes can occur simultaneously. For example, a disconnected broker causes a consumer to miss heartbeats, leading to the member being removed from the group; when the broker recovers, the consumer rejoins and triggers another rebalance.

## 3. New Consumer Joining the Group

### 3.1. Scaling Out the Application

When starting an additional instance using the same `group.id`, the new instance sends a request to join the group. Kafka needs to recalculate assignments to distribute partitions to the new member.

Example:

```text
Before:
  group.id = order-service
  C1 -> P0, P1, P2, P3

Start C2 with the same group.id:
  group membership changes
  -> rebalance

After:
  C1 -> P0, P1
  C2 -> P2, P3
```

Rebalancing during scale-out is expected behavior. If multiple instances are deployed simultaneously, the group may experience several membership changes in a short period. Use controlled rolling deployments and avoid starting/stopping batches of members unnecessarily.

### 3.2. Consumer Restarting

When a process restarts, Kafka sees the old member leave or expire and a new member join. Depending on the downtime duration, static membership, and group protocol, the group may perform one or more rebalances.

If the application restarts frequently due to health checks, configuration errors, crash loops, or unstable deployments, the group can rebalance continuously. Investigate the root cause of process restarts instead of simply increasing timeouts to mask symptoms.

### 3.3. More Consumers Than Partitions

Adding a member can still trigger a group rebalance even when the number of members already exceeds the number of partitions. After recalculation, some members will not be assigned any partitions. Extra members do not increase group parallelism, but the membership change still needs to be processed by the group.

Before scaling consumers, compare the partition count, member count, per-partition throughput, and processing time. If the partition count is the bottleneck, adding instances will not create more partitions to process.

## 4. Consumer Leaving the Group or Being Lost

### 4.1. Intentional Consumer Shutdown

When the application calls `consumer.close()` or `unsubscribe()`, the consumer leaves the subscription/group-managed assignment. Partitions previously owned by that member need to be redistributed to the remaining members.

Graceful consumer shutdown helps the group recognize a departing member earlier than waiting for a timeout. Before closing, the application should stop accepting new work, complete or cleanly cancel in-flight work, and safely commit processed offsets.

### 4.2. Process Crash or Machine Shutdown

If a consumer crashes, is terminated with `kill -9`, loses power, or has its container abruptly deleted, it cannot send a normal leave-group notification. The coordinator must detect that the member is no longer active via heartbeat/session timeout and then initiate the redistribution process.

Because the coordinator needs time to detect the failure, partitions may temporarily remain unassigned to other members. Setting the detection time too long increases disruption; setting the timeout too short can falsely evict a consumer just because of temporary network or JVM slowdowns.

### 4.3. Leaving the Group Due to Application Errors

Several application errors can cause a consumer to close or stop participating in the group:

- An unhandled exception terminates the process.
- The container is marked unhealthy by a liveness probe and restarted.
- The thread owning the consumer stops or fails to continue the `poll()` loop.
- Deserializer or business logic errors cause the application to restart continuously.
- The application explicitly calls `unsubscribe()` or modifies its subscription.

Correlate rebalance timestamps with shutdown/restart logs, container exit codes, and the first exception. Rebalance log lines are often a consequence; the root cause may appear earlier.

## 5. Failing to Send Heartbeats on Time

### 5.1. Role of Heartbeats

A consumer sends heartbeats to the group coordinator to indicate that the member is alive and wants to stay in the group. If the coordinator does not receive a heartbeat within the configured time, the member may be considered lost and its partitions redistributed.

In the **classic consumer group protocol**, common configurations include:

| Configuration | Role |
|---|---|
| `heartbeat.interval.ms` | Interval at which the client expects to send heartbeats |
| `session.timeout.ms` | Time the coordinator waits for a heartbeat before considering a member lost |
| `max.poll.interval.ms` | Maximum interval between two `poll()` calls in group management |

Typically, `heartbeat.interval.ms` is set significantly lower than `session.timeout.ms`; many configurations use about one-third of the session timeout as a starting point. Appropriate values depend on network latency, broker load, and failure detection requirements.

### 5.2. Lost Heartbeats Due to Network or Broker Issues

A consumer may still be running, yet heartbeats fail to reach the coordinator because of:

- Network partitions, packet loss, or latency spikes.
- DNS, routing, or firewall issues interrupting connections to the coordinator.
- The group coordinator broker restarting, being overloaded, or changing roles.
- Long JVM pauses, CPU starvation, or blocked threads.
- CPU throttling on containers preventing heartbeats from being sent on time.

When connectivity recovers, the consumer may have to locate the coordinator and rejoin the group. If multiple consumers are affected simultaneously, many partitions may be redistributed within a short period.

### 5.3. Session Timeout Too Low or Too High

If `session.timeout.ms` is too low relative to normal network and JVM fluctuations, a consumer may be evicted from the group even on a brief slowdown. This causes unnecessary rebalances.

If the timeout is too high, the group takes longer to detect a genuinely dead consumer. During that window, partitions may remain unhandled by other members.

There is no single right value for every cluster. Measure heartbeat latency, GC pauses, network latency, and actual recovery times before changing it.

### 5.4. Notes on the New Consumer Group Protocol

Newer Kafka versions support a new consumer group protocol alongside the classic protocol. With the new protocol, several heartbeat/session parameters can be managed on the broker, and client-side configuration names/methods differ from the classic protocol's `heartbeat.interval.ms` and `session.timeout.ms`.

Therefore, before applying a timeout runbook, identify the `group.protocol` and the Kafka client/broker versions. Do not copy classic configurations to a group using the new protocol unless required by the version documentation.

## 6. Failing to Call `poll()` on Time

### 6.1. `max.poll.interval.ms`

`max.poll.interval.ms` limits the maximum time between `poll()` calls when a consumer uses group management. If the application processes records for too long and does not call `poll()` again within the limit, the consumer is considered stalled and the group may rebalance.

Configuration example:

```java
props.put("max.poll.interval.ms", 300_000); // 5 minutes
props.put("max.poll.records", 100);
```

These two values are illustrative only. `max.poll.records` limits the number of records returned in a single poll; reducing the batch size can help keep per-batch processing time within the poll interval. However, you must measure actual processing time and throughput to pick suitable values.

### 6.2. Long-Running Business Logic Inside the Poll Loop

Anti-pattern example:

```java
while (running) {
    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, String> record : records) {
        // May take several minutes due to external API calls or heavy batch processing.
        processSlowBusinessOperation(record);
    }
}
```

If total batch processing time exceeds `max.poll.interval.ms`, the consumer may be removed from the group. Subsequent `poll()` calls may force the consumer to rejoin and receive a new assignment.

Common causes:

- Synchronous HTTP/database calls with overly long timeouts.
- Processing a large batch on a single thread.
- Lock contention or deadlocks in the application.
- Slow file writes or I/O operations.
- Unbounded business retries directly inside the poll loop.

### 6.3. How to Fix It

- Reduce `max.poll.records` to lower the number of records processed per batch.
- Optimize database/API operations and set bounded timeouts.
- Break long-running work into resumable steps.
- Use a bounded worker pool if asynchronous processing is needed; track completed offsets separately per partition.
- Call `pause()` on partitions that need to pause to control incoming record volume, while continuing to call `poll()` periodically to maintain group membership.
- Only increase `max.poll.interval.ms` when long processing times are an intentional requirement and failure detection time has been accounted for.

If offloading records to worker threads, do not let workers arbitrarily invoke operations on `KafkaConsumer`. The consumer is not thread-safe for normal operations; a single thread should own the consumer and coordinate with workers via queues/thread-safe state.

### 6.4. How `max.poll.interval.ms` Differs from Session Timeout

The two timeouts protect different aspects:

- `session.timeout.ms` in the classic protocol detects members that stop sending heartbeats.
- `max.poll.interval.ms` detects applications that fail to call `poll()` within the allowed window, even if the heartbeat thread is still active.

A consumer can keep sending heartbeats while taking too long on business logic and violating the max poll interval. Thus, looking at heartbeats alone is not enough to conclude that a consumer is making normal progress.

With static membership (`group.instance.id`), when the max poll interval is exceeded, the client stops sending heartbeats, though partition reassignment may be delayed until the session timeout expires. Exact behavior depends on the protocol and version; static membership does not allow a consumer to ignore the poll interval.

## 7. Subscription Changes

### 7.1. Calling `subscribe()` with a Different Set of Topics

When an application changes its subscribed topic list, the set of partitions the group is interested in may change. Kafka must recalculate assignments to match the new subscription.

Example:

```java
consumer.subscribe(List.of("orders", "payments"));

// After application configuration changes:
consumer.subscribe(List.of("orders", "payments", "shipments"));
```

The second call sets a new subscription containing all three topics. If the new topic has partitions, those partitions may be added to the assignment after a rebalance.

### 7.2. `unsubscribe()`

Calling `unsubscribe()` causes the consumer to leave its current subscription. Partitions assigned to this member must be redistributed to the remaining members in the group. If the member has no topics left to read, its group membership/subscription changes according to the API and protocol in use.

### 7.3. Regex Subscriptions Discovering New Topics

A consumer subscribed via `subscribe(Pattern)` can automatically pick up new topics when topic names match the pattern and metadata is refreshed.

Example:

```java
consumer.subscribe(Pattern.compile("^orders\\..+$"));
```

When topic `orders.refunded` is created, the consumer can detect it during a metadata refresh. If the topic introduces new partitions for the group, the set of partitions to distribute changes and can trigger a rebalance.

An overly broad regex can cause unexpected new topics to be added to the subscription, triggering rebalances and increasing processing load. Restrict namespaces and enforce naming conventions.

## 8. Topic and Partition Metadata Changes

### 8.1. Creating a New Topic

If a new topic matches a group's subscription, the group needs to update its partition set. This is especially noticeable with pattern subscriptions; with a static topic list, a new topic only affects the group if the application updates its subscription or the topic is already part of the current subscription.

### 8.2. Increasing Partition Count

When increasing partitions on a topic that a group is reading, the number of assignable partitions changes. The consumer group needs to recalculate assignments so the new partitions are assigned to members.

For example, topic `orders` increases from four to six partitions:

```text
Before:
  P0 P1 P2 P3
  C1 C1 C2 C2

After adding P4, P5 to the topic:
  P0 P1 P2 P3 P4 P5
  C1 C1 C2 C2 C1 C2
```

Increasing partitions can affect producer key-to-partition mapping and key-based ordering. Before making changes, evaluate both consumer assignments and producer partitioning.

### 8.3. Topic Deletion or Topic State Changes

Topic deletion, offline partitions, or metadata changes can require assignments to be updated. Clients may have to refresh metadata and the group may undergo recoordination. Specific behavior depends on the type of change, protocol, and Kafka version.

Do not assume every metadata refresh triggers a rebalance. A rebalance is only needed when a change affects the subscription, membership, or partition/assignment set managed by the group.

## 9. Group Coordinator Changes or Failures

The group coordinator is the broker responsible for coordinating membership and offsets for a consumer group. If the broker acting as coordinator stops, loses connectivity, or the relevant internal partition changes its leader, consumers may need to locate a new coordinator and rejoin the group.

Possible causes include:

- Coordinator broker restart or disconnection.
- Leader change on a partition in `__consumer_offsets`.
- Overloaded broker causing JoinGroup, SyncGroup, or heartbeat requests to time out.
- Unstable network between the consumer and coordinator.
- Cluster maintenance or control plane incidents.

When investigating, check coordinator logs, broker status, `__consumer_offsets` partition leaders, request latencies, and `NOT_COORDINATOR`, `COORDINATOR_NOT_AVAILABLE`, or corresponding timeout errors. Consumers typically locate a new coordinator automatically per the client protocol, though this process can cause temporary group disruption.

## 10. Static Membership and Cooperative Assignment

### 10.1. Static Membership with `group.instance.id`

Static membership allows a consumer to use a stable `group.instance.id` to represent a logical instance. When an instance restarts briefly within an appropriate timeframe, the group can preserve the instance's membership slot instead of immediately redistributing partitions as it would for a dynamic member.

Example:

```java
props.put("group.id", "order-service");
props.put("group.instance.id", "order-service-1");
```

Each static instance in the same group must have a unique and stable `group.instance.id`. If two instances share the same ID, one member may be fenced with an error such as `FencedInstanceIdException`; this is an identity configuration error to fix, not a way to scale consumers.

Static membership can reduce rebalances caused by short restarts, but if an instance is permanently lost, the group may wait until the session timeout before releasing its assignment. Choosing a timeout that is too long extends failure detection time.

### 10.2. Cooperative Sticky Assignment

With eager rebalance, old partition assignments may be completely revoked before new assignments are applied. With cooperative/incremental rebalance, only partitions that need to change owners are revoked incrementally, reducing the scope of consumption pauses.

A common assignor is `CooperativeStickyAssignor`, if supported by the Kafka client version and group configuration:

```java
props.put(
    "partition.assignment.strategy",
    "org.apache.kafka.clients.consumer.CooperativeStickyAssignor"
);
```

Cooperative assignment does not eliminate the causes of rebalances. It changes how partitions are transferred to avoid revoking the entire assignment. When switching assignors or performing rolling upgrades, follow compatibility guidelines for your Kafka version to prevent members from using incompatible strategies.

### 10.3. Static Membership and Cooperative Assignment Solve Different Problems

| Mechanism | Primary Goal | Limitations |
|---|---|---|
| Static membership | Reduce rebalances when an instance restarts briefly | Instance must have a unique ID; real failures may be detected more slowly due to waiting for timeout |
| Cooperative assignment | Reduce the number of partitions revoked during a single rebalance | Rebalances still occur when membership/subscription/partitions change |
| Increasing timeouts | Reduce false member evictions from temporary slowdowns | Delays detection of genuinely dead members |
| Decreasing `max.poll.records` | Reduce processing time per batch | May lower throughput if batches become too small |

Choose mechanisms based on observed causes. Do not enable all options simultaneously without understanding their impact.

## 11. Identifying Causes from Real-World Symptoms

| Symptom | Likely Cause | Investigation Path |
|---|---|---|
| Rebalance immediately upon deploying extra instances | New member joined the group | Check deployment schedule and group membership |
| Rebalance when a pod restarts | Process left the group or heartbeats were lost | Check pod events, exit codes, and shutdown logs |
| Repeated rebalances after large processing batches | `max.poll.interval.ms` exceeded | Measure batch processing time, lower `max.poll.records`, or optimize handlers |
| Random rebalances under high CPU load | CPU starvation or GC pauses | Check CPU throttling, GC logs, and thread dumps |
| Multiple consumers leaving the group together | Network/coordinator/broker issues | Check heartbeats, request timeouts, and coordinator broker |
| Rebalance after creating a new topic | Regex subscription or partition metadata changed | Check pattern and topic metadata |
| Rebalance after increasing partitions | Partition set changed | Check topic alter history and assignments |
| Member repeatedly evicted and rejoining | Unstable session timeout, heartbeat, or poll | Check timeouts, network, and poll loop |
| Rebalance when changing assignor/client version | Group member metadata or protocol changed | Check assignor config and rolling upgrade plan |

## 12. Observing Rebalances with Logs, Metrics, and CLI

### 12.1. Consumer Logs

Kafka client logs typically include information about:

- Consumer joining the group or sending JoinGroup.
- Group coordinator discovery or changes.
- Partitions revoked and partitions assigned.
- Heartbeat failures or session timeouts.
- Consumer exceeding `max.poll.interval.ms`.
- Authorization, coordinator, or protocol errors.

When investigating, gather a sufficiently wide time window before and after the rebalance log lines. Look for exceptions or warnings appearing before the group begins rejoining; those are often clues to the root cause.

### 12.2. ConsumerRebalanceListener

Applications can log observable triggers from callbacks and partition assignments:

```java
consumer.subscribe(List.of("orders"), new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        log.info("Partitions revoked: {}", partitions);
        commitCompletedOffsets(partitions);
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        log.info("Partitions assigned: {}", partitions);
    }
});
```

Callbacks indicate which partitions are revoked or assigned, though they do not always reveal the exact original cause. Combine them with group coordinator logs, heartbeats, poll intervals, and infrastructure change history.

### 12.3. Kafka CLI

List consumer groups:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --list
```

Describe a group:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-service
```

The `describe` command displays topics, partitions, current offset, log end offset, lag, and member information depending on version/group state. It does not replace rebalance logs, but helps determine whether the group has abnormal members or assignments and whether lag spikes during rebalances.

### 12.4. Metrics to Monitor

Useful metrics depending on client/exporter include:

- Rebalance count and rebalance duration.
- Consumer member count and assigned partition count.
- Heartbeat failure count or heartbeat latency.
- Time between `poll()` calls.
- Consumer lag by group and partition.
- Record/batch processing time.
- Offset commit failure count.
- Coordinator request latency and network errors.

Specific metric names vary by Kafka client, protocol, and monitoring system. Verify actual MBeans/metrics before building dashboards or alerts.

## 13. Investigation Workflow for Continuous Rebalances

When a group rebalances too frequently, proceed in order:

1. **Identify timing:** correlate rebalances with deployments, autoscaling, container restarts, topic creation, or partition increases.
2. **Check membership:** which members are joining/leaving the group, and are any instances restarting or being fenced?
3. **Check the poll loop:** does the interval between `poll()` calls exceed `max.poll.interval.ms`?
4. **Check heartbeats:** are there timeouts, coordinator changes, or network interruptions?
5. **Check business processing:** are batches too large, APIs/databases slow, or retries unbounded?
6. **Check metadata:** does a regex match new topics, or have topics changed partitions or been deleted?
7. **Check coordinator/broker:** are brokers restarting, overloaded, or experiencing errors on `__consumer_offsets` partitions?
8. **Select remediation:** optimize handlers, tune poll batches, stabilize deployments, fix networking, or consider static/cooperative membership.
9. **Re-measure:** monitor rebalance count, disruption duration, lag, and throughput after changes.

Do not start by increasing every timeout. Larger timeouts can reduce rebalances from temporary slowdowns, but they also lengthen the time needed to detect genuinely dead consumers.

## 14. How to Reduce Unintended Rebalances

- Keep `group.id` consistent across instances of the same pipeline.
- Use a unique, stable `group.instance.id` if static membership fits your deployment model.
- Keep the poll loop running regularly; avoid long synchronous business processing on the consumer thread.
- Tune `max.poll.records` based on actual processing times.
- Set network and heartbeat timeouts based on measured latencies.
- Use cooperative assignment if supported by your client/protocol and system.
- Avoid deploying or scaling all members simultaneously when unnecessary.
- Restrict regex subscriptions to the topic namespaces actually needed.
- Plan ahead before creating topics or increasing partitions.
- Keep coordinator brokers and networking stable; monitor broker restarts and `__consumer_offsets`.
- Handle exceptions gracefully to avoid consumer crash loops.
- Commit offsets only up to consecutively succeeded positions and make side effects idempotent to tolerate reprocessing.

## 15. Self-Check Questions

1. Changes to which components of a consumer group trigger a rebalance?
2. Why can starting an additional consumer with the same `group.id` change assignments?
3. What happens when a consumer crashes without calling `close()`?
4. How are `heartbeat.interval.ms` and `session.timeout.ms` related in the classic protocol?
5. Why can a consumer keep sending heartbeats yet still violate `max.poll.interval.ms`?
6. How can calling `subscribe()` with a new topic set impact the group?
7. Why can a regex subscription trigger a rebalance when a new topic is created?
8. What can change when increasing partitions on a topic read by a consumer group?
9. How can a group coordinator broker restart affect a consumer group?
10. Which types of rebalances does static membership with `group.instance.id` reduce, and what are the trade-offs?
11. How does cooperative assignment differ from eager rebalance in how partitions are revoked?
12. Why is increasing `session.timeout.ms` or `max.poll.interval.ms` not always the best fix?

## Conclusion

Rebalances typically stem from membership changes, subscription or partition metadata changes, or consumers failing to maintain timely heartbeats/polls. Adding instances or creating new topics can cause legitimate rebalances; crash loops, overly slow batch processing, flaky networking, or overloaded coordinators can cause repeated rebalances. To minimize disruption, identify the exact trigger through logs and metrics, keep the poll loop stable, manage deployments and subscriptions deliberately, and only then consider tuning timeouts, static membership, or cooperative assignment.
