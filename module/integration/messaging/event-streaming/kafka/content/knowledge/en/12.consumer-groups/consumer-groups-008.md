# `group.instance.id` and Static Membership

A Kafka consumer group needs to know which instances are participating in order to distribute partitions. By default, consumers join with a member identity managed by the group protocol; when a process restarts, the new member can cause the group to rebalance and redistribute partitions.

Static membership allows an application to assign a stable identifier via `group.instance.id`. When the same logical instance restarts and rejoins the group with that identifier, the coordinator can recognize the existing member and preserve its assignment within the configured timeout window. This mechanism is useful for services with relatively stable replica counts, especially when rolling restarts happen frequently and rebalance overhead is high.

Static membership requires identifiers that are unique, stable, and managed alongside the instance lifecycle. If multiple concurrently running consumers share the same `group.instance.id`, they can fence each other and destabilize the group.

## 1. Dynamic Membership vs. Static Membership

With dynamic membership, each time a consumer joins a group, the coordinator manages a session-scoped member identity. When a consumer leaves the group or is deemed disconnected, the group can rebalance to redistribute partitions among remaining members.

With static membership, the application provides a stable `group.instance.id`. The coordinator uses this value to recognize the same logical instance across restarts.

| Criterion | Dynamic membership | Static membership |
|---|---|---|
| Member identity | Managed by the group protocol per join session | Supplied by the application via `group.instance.id` |
| Short restart | Can create a new member and trigger a rebalance | Can resume the old identity/assignment if returning before session timeout expires |
| Sudden consumer disconnect | Coordinator detects via heartbeat/session timeout | Coordinator retains member state for the session timeout before evicting |
| Duplicate identity | Not applicable in the static identity sense | Two instances in the same group must never use the same ID |
| Best suited for | Elastic replicas whose instance identities change frequently | Instances with stable identities and controlled restarts |
| Trade-off | Rebalances may occur more often | Dead instance detection can be slower if session timeout is long |

Static membership does not eliminate all rebalances. The group can still rebalance when members are added or removed, or when subscriptions, partition counts, assignors, or other protocol conditions change.

## 2. What Is `group.instance.id`?

`group.instance.id` is an application-supplied identifier for a consumer instance. When configured, Kafka treats the consumer as a static member of the group.

Example:

~~~properties
group.id=orders-projection
group.instance.id=orders-projection-0
~~~

Where:

- `group.id` identifies the consumer group sharing partition consumption.
- `group.instance.id` identifies a specific instance within that group.
- `client.id` is merely a client label in logs and metrics; it does not replace static member identity.

A group can contain multiple static members:

| group.id | group.instance.id | Role |
|---|---|---|
| orders-projection | orders-projection-0 | Consumer replica 0 |
| orders-projection | orders-projection-1 | Consumer replica 1 |
| orders-projection | orders-projection-2 | Consumer replica 2 |

Values of `group.instance.id` must be unique within the same group at any point in time. Do not set the same value for every replica just because they run the same service.

A value can be reused in a different group because the member namespace is scoped to the group. Even so, structured naming helps operations and avoids confusion.

## 3. How Does Static Membership Preserve Assignments Across Restarts?

Suppose group `orders-projection` has three static members:

- `orders-projection-0` reads partitions 0 and 1.
- `orders-projection-1` reads partitions 2 and 3.
- `orders-projection-2` reads partitions 4 and 5.

When instance 1 restarts briefly:

1. The old process stops sending heartbeats or leaves.
2. The coordinator retains the static member's state for the session timeout duration.
3. The new process starts up with the same `group.instance.id=orders-projection-1`.
4. The coordinator recognizes it as the same logical member.
5. If the member returns in time and group conditions have not changed, the group can continue with the existing assignment without triggering a full group rebalance.

Sequence diagram:

~~~mermaid
sequenceDiagram
    participant Old as Consumer instance 1 (old)
    participant Coord as Group coordinator
    participant New as Consumer instance 1 (new)

    Old->>Coord: Join group with instance ID orders-projection-1
    Coord-->>Old: Assignment partitions 2, 3
    Note over Old: Brief process restart
    Old--xCoord: Heartbeat pauses temporarily
    Note over Coord: Retain static member until session timeout
    New->>Coord: Rejoin with same instance ID
    Coord-->>New: Resume membership/assignment
~~~

The key condition is that the instance returns before the coordinator's wait window expires and evicts the member. If downtime exceeds `session.timeout.ms`, the coordinator may evict the member and reassign partitions. When the old instance returns afterward, the group may need to rebalance again.

Static membership prevents rebalances from brief interruptions. It does not hold partitions indefinitely for a dead process.

## 4. Choosing a Stable and Unique `group.instance.id`

The `group.instance.id` value needs two properties:

- **Stable across restarts:** the same logical instance must reuse the same value.
- **Unique within the group:** two active consumers must not use the same value.

Suitable naming patterns:

| Deployment platform | Suggested ID generation | Notes |
|---|---|---|
| Kubernetes StatefulSet | Workload name plus ordinal, e.g., `orders-projection-0` | Ordinal is preserved when a pod is recreated |
| Fixed VMs | Node name or stable instance ID | Do not use ephemeral hostnames if they change on reboot |
| Services on fixed hosts | Per-process configured ID | Stored in deployment configuration |
| Containers with stable identity | Logical slot or orchestrator-assigned task identity | Ensure the old task has stopped before reusing the slot |

Avoid using:

- A freshly generated UUID on every startup, because each restart becomes a different static member.
- A single constant shared by all replicas.
- A shared `client.id` reused as `group.instance.id` without verifying uniqueness.
- An OS PID, because PIDs change after restarts or get recycled.
- Random Deployment pod names if the goal is preserving identity across pod replacements.

Example with three StatefulSet replicas:

~~~text
orders-projection-0
orders-projection-1
orders-projection-2
~~~

When pod `orders-projection-1` is recreated, it continues using `orders-projection-1`. No other pod should receive that ID while the previous instance could still be running.

## 5. Configuring `KafkaConsumer` in Java

Declare `group.instance.id` using `ConsumerConfig.GROUP_INSTANCE_ID_CONFIG`.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

public class StaticOrderConsumer {

    public static void main(String[] args) {
        Properties props = new Properties();

        props.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        props.put(
            ConsumerConfig.GROUP_ID_CONFIG,
            "orders-projection"
        );
        props.put(
            ConsumerConfig.GROUP_INSTANCE_ID_CONFIG,
            "orders-projection-0"
        );
        props.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        props.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
        props.put(ConsumerConfig.SESSION_TIMEOUT_MS_CONFIG, 45000);
        props.put(ConsumerConfig.HEARTBEAT_INTERVAL_MS_CONFIG, 15000);
        props.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG, 300000);

        try (KafkaConsumer<String, String> consumer =
                 new KafkaConsumer<>(props)) {

            consumer.subscribe(List.of("orders"));

            while (true) {
                var records = consumer.poll(Duration.ofMillis(500));

                for (var record : records) {
                    processOrder(record.key(), record.value());
                }

                if (!records.isEmpty()) {
                    consumer.commitSync();
                }
            }
        }
    }

    private static void processOrder(String key, String value) {
        // Business processing.
    }
}
~~~

Timeout values in this example are illustrative only. Tune them based on processing time, failure detection targets, broker configuration, and the consumer group protocol version in use.

In multi-replica deployments, `orders-projection-0` must be injected from each instance's dedicated configuration. Never copy this exact value across all replicas.

## 6. Session Timeout and `max.poll.interval.ms`

Static membership depends on how the coordinator detects inactive members. Two timeouts are often confused as one:

| Property | Meaning |
|---|---|
| `session.timeout.ms` | Duration the coordinator waits for heartbeats before treating the member as disconnected |
| `heartbeat.interval.ms` | Heartbeat cadence in the classic group protocol |
| `max.poll.interval.ms` | Maximum time between polls to detect a consumer not making processing progress |

### 6.1. Session Timeout

When a static member temporarily misses heartbeats, the coordinator retains membership for the session timeout so the instance has a chance to return with the same identity.

Raising the session timeout helps an instance survive longer restarts without triggering rebalances. However, if the instance genuinely dies, the group also waits longer before freeing its partitions and assigning them to another member.

Choose the timeout based on two quantities:

- Expected restart or operational interruption duration.
- Maximum duration the business can tolerate partitions going unprocessed when a member dies.

Do not set an excessively long timeout just to avoid rebalances. Doing so can leave the consumer group under-provisioned for a long period when a replica is truly lost.

### 6.2. Heartbeat Interval

In the classic group protocol, `heartbeat.interval.ms` is normally set much lower than `session.timeout.ms`; a common configuration rule is around one-third of the session timeout. Follow the bounds and recommendations of your broker and client versions.

With the newer consumer group protocol, several heartbeat/session parameters are broker-managed instead of using traditional client properties. Check `group.protocol` and the exact version documentation before applying these example numbers.

### 6.3. Max Poll Interval

`max.poll.interval.ms` limits the interval between calls to `poll()`. If the application processes a batch for too long, the consumer can be considered stalled.

For a static member, when the max poll interval is exceeded, the consumer stops heartbeating; partition reassignment may wait until the session timeout expires rather than happening immediately as in some dynamic membership cases. This avoids sudden rebalances, but can prolong the period a partition is held by a non-progressing consumer.

To avoid this situation:

- Set `max.poll.records` appropriately for per-batch processing time.
- Set timeouts on databases/APIs invoked inside handlers.
- Measure p95/p99 batch processing times.
- Do not use static membership to mask a hung or overly slow consumer.

## 7. What Happens If Two Consumers Use the Same `group.instance.id`?

`group.instance.id` represents a single logical member within a group. If two active processes declare the same ID, the coordinator cannot treat them as two independent static members.

This situation can occur when:

- A deployment scales multiple replicas while all pods share the same environment variable.
- A new pod starts before the old pod with the same identity has fully stopped.
- Two VMs accidentally copy the same configuration file.
- An old process loses network connectivity temporarily yet keeps running while a replacement process starts with the same ID.

Kafka can fence a member and return an error such as `FencedInstanceIdException`. A fenced member can no longer operate as a valid static member. Two processes continuously replacing or fencing each other can destabilize the group.

Prevention steps:

1. Assign a unique ID to every replica in the same group.
2. Use an identity stable across restarts, not one shared ID across the deployment.
3. Ensure the orchestrator never runs two processes concurrently for the same logical slot unexpectedly.
4. Monitor logs and metrics for fencing events.
5. When encountering `FencedInstanceIdException`, check for duplicate IDs and stale processes before restarting everything in bulk.

Never handle fencing by auto-generating a random ID on every error. Doing so hides misconfigurations and unintentionally turns static members into dynamic members.

## 8. Static Membership and Graceful Shutdown

Static membership helps most when a process has a brief interruption and returns. Behavior during an intentional shutdown differs from a sudden crash.

When a consumer closes cleanly, the Kafka client may send a leave-group request so the coordinator releases membership and rebalances promptly. When a process is killed, loses power, or experiences a network partition, the coordinator receives no leave request and must rely on session timeout to detect the missing member.

This leads to two scenarios:

| Scenario | Expected behavior |
|---|---|
| Controlled rolling restart | Consumer closes cleanly; the group may rebalance on leave request and the new instance joins |
| Brief restart due to process/network glitch | Coordinator holds static member for the wait window; returning instance with same ID can resume assignment |
| Process dies completely | After session timeout, coordinator removes the member and redistributes partitions |
| Two instances with same ID running together | One instance may be fenced; fix identity/lifecycle |

Exact LeaveGroup and group protocol behavior depends on client/broker versions. Check logs in your real environment to confirm how your version handles static members on close.

If the goal is preserving assignments across rolling restarts, align stop time, startup time, and session timeout. If the goal is transferring partitions immediately to remaining replicas when an instance intentionally stops, verify that closing leaves the group cleanly without stalling shutdown waiting on unnecessary timeouts.

## 9. How Does Static Membership Differ from Cooperative Rebalancing?

These two mechanisms are often used together, yet they solve two different problems.

- **Static membership** preserves consumer identity across restarts to avoid rebalances caused by temporary membership changes.
- **Cooperative rebalancing** updates assignments incrementally, reducing revocation of all partitions during a single rebalance.

For example, `CooperativeStickyAssignor` tries to keep assignments stable and only transfer partitions that must move. Static membership helps the coordinator recognize the same returning member after a restart.

| Mechanism | What problem does it reduce? | What does it not solve? |
|---|---|---|
| `group.instance.id` | Rebalances caused by a member temporarily disappearing and returning | Does not eliminate rebalances when topology or subscriptions change |
| Cooperative assignor | Reduces how many partitions must be revoked during a rebalance | Does not prevent rebalances from occurring |
| Combining both | Reduces rebalance frequency and disruption in many scenarios | Does not guarantee zero rebalances or exactly-once processing |

Choose an assignor compatible with your Kafka version and deployment strategy. Do not change the assignor across the board without checking its impact on running consumers.

## 10. When Should You Use or Avoid Static Membership?

### When to Consider It

- Consumer services with a stable replica count.
- Instances with persistent identities, such as StatefulSet ordinals.
- Frequent rolling restarts causing rebalances and processing disruptions.
- Replica restarts typically complete well within the session timeout.
- The platform can guarantee each static ID belongs to at most one active instance.

### When to Avoid It or Weigh Carefully

- Replicas scale up and down continuously with random identities.
- Instances cannot guarantee unique IDs.
- Consumers frequently hang or lose connectivity for extended periods.
- Business rules require partitions to be reassigned immediately when an instance misses heartbeats.
- The orchestrator can leave two processes with the same logical identity running concurrently for long periods.
- The team lacks monitoring for session timeouts, fencing, and rebalances.

Static membership is an optimization for instances with manageable, stable lifecycles. It is not the default choice for every consumer group.

## 11. Configuration in Spring Kafka

Spring Kafka uses the Kafka consumer underneath, so the client property `group.instance.id` can be configured via consumer properties.

Spring Boot properties example:

~~~properties
spring.kafka.consumer.group-id=orders-projection
spring.kafka.consumer.properties[group.instance.id]=orders-projection-0
spring.kafka.consumer.properties[session.timeout.ms]=45000
spring.kafka.consumer.properties[heartbeat.interval.ms]=15000
~~~

With multiple replicas, `group.instance.id` must be supplied per instance from the deployment environment. Do not let every pod inherit the same value from a shared config file.

If a listener container has `concurrency` greater than 1, one container creates multiple consumer instances. Each consumer needs its own static identity in the group. Some Spring Kafka versions append a suffix for child containers; verify the behavior of your version and inspect member identity logs to prevent duplicate IDs.

Do not guess and append suffixes manually if the framework already manages them, and do not assume the framework handles them automatically in every version. Checking runtime configuration is the reliable way to confirm.

## 12. Observing Static Members in Operations

When investigating rebalances or fencing, track both identity and timing:

- Group ID.
- Group instance ID.
- Coordinator-managed member ID.
- Consumer client ID.
- Timestamp of last heartbeat.
- Session timeout and max poll interval.
- Rebalance count.
- Consumer fencing count.
- Partition assignments before and after restarts.
- Consumer lag per partition.

You can inspect group state with the CLI:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-projection
~~~

Depending on the CLI version, output may show member ID, host, client ID, and assignments; not every version displays `group.instance.id` directly in the same table. When correlating static identities, combine consumer logs, coordinator logs, and version-appropriate admin tools.

### 12.1. Common Troubleshooting Cases

| Symptom | Possible cause | Remediation |
|---|---|---|
| `FencedInstanceIdException` | Two processes use the same static ID or an older member was replaced | Find all processes in the group and verify identities |
| Rebalances still happen after restart | Instance returned after session timeout or another group change occurred | Compare restart time, timeout, subscriptions, and partition count |
| Partitions held too long when a consumer dies | Session timeout is too long | Tune timeout to match failure detection goals |
| Multiple consumers repeatedly fenced | Shared ID or overlapping orchestrator rollouts | Assign unique identities and control rollout ordering |
| Static member stops processing while process stays alive | Poll loop hung or exceeded max poll interval | Check batch processing duration, heartbeats, and downstream |
| Spring listener hits duplicate identity errors | Multiple child consumers share the same ID | Check concurrency and how your Spring Kafka version generates IDs |

## 13. Static Membership Rollout Procedure

You can roll out in the following sequence:

1. Identify which groups benefit from preserving assignments across restarts.
2. Identify logical replicas and a stable identity source.
3. Ensure every replica has a distinct `group.instance.id` within the group.
4. Configure `group.id`, static ID, and timeouts suitable for your Kafka version.
5. Check `max.poll.interval.ms` against batch processing durations.
6. Deploy to one test replica and verify member identity in logs.
7. Restart the replica within less than the session timeout.
8. Observe rebalance counts and partition assignments before and after the restart.
9. Test an abrupt process kill and measure how long the coordinator takes to release partitions.
10. Test a duplicate ID scenario in a test environment to verify alerts and fencing behavior.
11. Roll out to remaining replicas after verifying identities.
12. Add metrics for rebalances, lag, fencing, and session timeouts to dashboards.

Do not change the identities of an entire consumer group simultaneously without a plan. If all static members change IDs, the coordinator may treat them as brand-new members and the group will redistribute partitions.

## 14. `group.instance.id` Configuration Checklist

- [ ] Confirmed which groups genuinely benefit from static membership.
- [ ] Every instance has a unique `group.instance.id` within the same group.
- [ ] IDs remain stable across restarts of the same logical instance.
- [ ] No fresh UUID generated per startup if membership continuity is desired.
- [ ] No shared constant ID across all replicas.
- [ ] Session timeout balances restart window against failure detection time.
- [ ] `max.poll.interval.ms` matches batch processing time.
- [ ] Graceful close versus abrupt disconnect behavior is understood.
- [ ] Fencing behavior on duplicate identity has been tested.
- [ ] Compatibility across Kafka client, broker, and group protocol has been reviewed.
- [ ] With Spring concurrency, each child consumer has an appropriate identity.
- [ ] Rebalances, lag, fencing, and member identities are monitored.
- [ ] Short restarts, crashes, and realistic rollouts have been tested.

`group.instance.id` tells Kafka whether a returning consumer is the same logical instance. When identities are stable and unique, static membership can reduce rebalances caused by short restarts and keep assignments steadier. In exchange, the coordinator may wait for the session timeout before revoking partitions from a missing member. Choose static membership when replica lifecycles are manageable, size timeouts to match operational targets, and monitor fencing so each identity belongs to only one active consumer in the group.
