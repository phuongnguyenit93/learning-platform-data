# Partition Assignment to Consumer Group Members

A consumer group can consist of multiple consumer instances reading one or more topics together. Kafka distributes the partitions subscribed by the group among its active members. At any given time, each partition is assigned to at most one member within the same group, allowing members to process in parallel without reading the same partition simultaneously under the standard group assignment mechanism.

Partition assignment directly affects parallelism, load balance, ordering, and interruption time during group rebalances. Designing an effective group requires understanding the roles of the group coordinator, group leader, partition assignor, the Range/RoundRobin/Sticky strategies, and how Kafka transfers assignments when members join or leave the group.

## 1. What Is Partition Assignment?

Suppose topic `orders.events` has six partitions and the Payment Service runs three consumer instances with the same `group.id=payment-service`. Kafka needs to assign the six partitions across the three members. A balanced assignment could look like:

| Consumer member | Assigned partitions |
|---|---|
| `payment-1` | 0, 1 |
| `payment-2` | 2, 3 |
| `payment-3` | 4, 5 |

Members of the same group share the work of reading the topic. If the Reporting Service uses a different group ID, that group receives an independent assignment and still reads all six partitions.

```mermaid
flowchart TD
    T[(orders.events\n6 partitions)] --> P0[Partition 0]
    T --> P1[Partition 1]
    T --> P2[Partition 2]
    T --> P3[Partition 3]
    T --> P4[Partition 4]
    T --> P5[Partition 5]
    P0 --> C1[Consumer 1]
    P1 --> C1
    P2 --> C2[Consumer 2]
    P3 --> C2
    P4 --> C3[Consumer 3]
    P5 --> C3
```

Assignments are performed independently per consumer group. Therefore, two groups reading the same topic do not share partitions with each other. For example, both the Payment Service and the Reporting Service can receive every event from `orders.events`, provided they use different group IDs.

## 2. Fundamental Assignment Rules

### One Partition Has Only One Owner Within the Same Group

With automatic group assignment, a partition is assigned to at most one member in the group at a time. A consumer can receive multiple partitions; the partition count does not have to match the consumer count.

If a topic has six partitions and a group has eight members subscribed to that topic, at most six members can receive partitions; the remaining two members will have no partitions to read. Adding consumers beyond the partition count does not increase parallel reading capacity for that topic.

### One Consumer Can Own Multiple Partitions

For example, a topic has eight partitions but only two members. Each member can be assigned four partitions. The consumer polls its assigned partitions and manages offsets separately for each topic-partition.

### Assignment Depends on Subscriptions

A consumer can only receive partitions of topics it subscribes to. If members in a group subscribe to different sets of topics, the assignor must distribute partitions so that each member only receives partitions belonging to its subscriptions. Overall balance depends on the members' subscription sets and the assignor strategy.

### Assignment Is Not Partition Leadership

Partition assignment determines **which consumer member reads a partition** within a group. Partition leadership determines **which broker serves produce/fetch requests** for a partition. These are two distinct concepts:

- The group assignor assigns partitions to consumer members.
- The Kafka broker leader serves reads and writes for the partition.
- A consumer assigned a partition still connects to the broker serving that partition according to Kafka metadata.

## 3. Roles in the Partition Assignment Process

In the classic consumer group protocol, three roles must be distinguished:

| Role | Responsibility |
|---|---|
| Group coordinator | Broker managing group state, heartbeats, membership, rebalances, and offset commits |
| Group leader | A consumer member elected within the group; receives subscription metadata and computes assignments using the assignor |
| Partition assignor | Algorithm determining which partition is assigned to which member |

The group coordinator is determined based on `group.id` and the corresponding partition in the internal `__consumer_offsets` topic. Consumers send group join requests, heartbeats, and offset commits to the coordinator. The coordinator orchestrates the steps of the group protocol.

In the classic protocol, one member is elected as the group leader. This member receives the subscription information of all members and runs the partition assignor to compute the assignment. The result is sent back to the coordinator, which then distributes the assignment to each member. The group leader here is a consumer instance, not the KRaft controller and not a topic partition leader.

```mermaid
sequenceDiagram
    participant C1 as Consumer member 1
    participant C2 as Consumer member 2
    participant G as Group coordinator
    participant L as Group leader member
    C1->>G: JoinGroup + subscription
    C2->>G: JoinGroup + subscription
    G-->>C1: Elect group leader
    G-->>L: Member subscriptions
    L->>L: Run partition assignor
    L->>G: SyncGroup + assignments
    G-->>C1: Member 1 assignment
    G-->>C2: Member 2 assignment
    C1->>G: Heartbeat
    C2->>G: Heartbeat
```

These details describe the classic protocol. Kafka introduces a new consumer group protocol in newer versions; with the new protocol, part of the assignment work moves to the broker side. Specific assignor selection and behavior should be verified against the broker/client versions in use.

## 4. RangeAssignor: Splitting Each Topic into Partition Ranges

`RangeAssignor` divides each topic's partitions into contiguous ranges across members in order. If the partition count is not evenly divisible by the consumer count, the first few members in the list receive one extra partition.

For example, topic `orders.events` has seven partitions and three consumers:

| Member | Partitions |
|---|---|
| Consumer A | 0, 1, 2 |
| Consumer B | 3, 4 |
| Consumer C | 5, 6 |

RangeAssignor is easy to understand and produces contiguous partition ranges. However, when a group subscribes to multiple topics, the algorithm partitions each topic individually, so total load across members can become unbalanced.

For example, with two topics of three partitions each and two consumers subscribed to both topics:

| Topic | Consumer A | Consumer B |
|---|---|---|
| `orders.events` | 0, 1 | 2 |
| `payments.events` | 0, 1 | 2 |
| Total partitions | 4 | 2 |

Each topic is split fairly evenly, yet Consumer A receives twice as many partitions in total as Consumer B. This is a common case where RangeAssignor can introduce skew when multiple topics participate in the same group.

## 5. RoundRobinAssignor: Alternating Across the Partition List

`RoundRobinAssignor` sorts the topic-partitions and assigns them in round-robin order to members subscribed to the corresponding topic. When all members share the same subscription, this approach generally produces a more uniform total partition count across members than RangeAssignor.

With two topics of three partitions each and two members subscribed to both topics, an illustrative assignment could be:

| Member | Assigned partitions |
|---|---|
| Consumer A | `orders.events-0`, `orders.events-2`, `payments.events-1` |
| Consumer B | `orders.events-1`, `payments.events-0`, `payments.events-2` |

Each member receives three partitions. Actual assignments depend on topic, partition, and member ordering in the group; the table illustrates the round-robin principle.

When subscriptions differ, the assignor only assigns partitions to members subscribed to the respective topic. Thus, RoundRobin does not guarantee an identical partition count in every scenario.

## 6. StickyAssignor: Balancing While Minimizing Partition Movement

When a new member joins or a member leaves the group, Kafka must recompute the assignment. If the algorithm reassigns partitions arbitrarily without stability, many partitions may move to different consumers unnecessarily. This increases revoke/assign overhead, state re-initialization, and reprocessing of uncommitted records.

`StickyAssignor` aims for two goals:

1. Keep assignments balanced across members within subscription constraints.
2. Minimize the number of partitions changing owners compared to the previous assignment.

Initial example:

| Member | Initial assignment |
|---|---|
| Consumer A | 0, 1, 2 |
| Consumer B | 3, 4, 5 |

Consumer C joins. A new assignment might look like:

| Member | Assignment after adding C |
|---|---|
| Consumer A | 0, 1 |
| Consumer B | 3, 4 |
| Consumer C | 2, 5 |

Only two partitions change ownership to Consumer C; the remaining partitions stay with their previous owners. The goal is to reduce unnecessary movement, not an absolute guarantee that only a single partition changes in every situation.

## 7. CooperativeStickyAssignor and Cooperative Rebalancing

In an eager rebalance, the group typically revokes all current assignments before distributing the new assignment. During the rebalance, consumers may pause reading partitions, increasing interruption time.

Cooperative rebalancing allows partial revocation. `CooperativeStickyAssignor` combines stickiness with the cooperative protocol: only partitions that need to change owners are revoked during a rebalance round; partitions remaining with their existing member can continue to be retained.

For example, a group has six partitions and three consumers, and then a fourth consumer joins:

```mermaid
flowchart TD
    A[Current assignment: C1 0,1; C2 2,3; C3 4,5] --> B[Consumer C4 joins]
    B --> C[Group computes new assignment]
    C --> D[Revoke partitions that must move]
    D --> E[Existing members keep unchanged partitions]
    E --> F[Assign revoked partitions to new member]
    F --> G[Group stabilizes with four members]
```

Cooperative rebalancing may take multiple rounds to complete partition transfers because a partition must be revoked from its previous owner before being assigned to the new owner. As a result, assignment state can change incrementally. The benefit is reducing how many partitions stop reading simultaneously.

When using `CooperativeStickyAssignor`, the revoke listener must finish any required work before a partition is assigned to another member. Never continue processing a partition after relinquishing ownership.

## 8. When Does a Rebalance Occur?

A rebalance is the process by which a group adjusts assignments to reflect current membership and subscriptions. Common triggers include:

- A new consumer joins the group.
- A consumer closes or leaves the group gracefully.
- A consumer misses heartbeats or exceeds the session timeout.
- A consumer fails to call `poll()` within `max.poll.interval.ms` under the classic protocol.
- Topic subscriptions change.
- Topic partition count changes.
- The coordinator or part of the group infrastructure changes, requiring the group to resynchronize.

In an eager rebalance, members typically revoke all partitions and then receive a new assignment. In a cooperative rebalance, members revoke only the partitions that must move. Regardless of strategy, applications must be prepared for partitions to be reassigned and handle in-flight records safely.

### Rebalance Listener

The Java Kafka Consumer provides `ConsumerRebalanceListener` with these main callbacks:

| Callback | Timing | Typical actions |
|---|---|---|
| `onPartitionsRevoked` | Before partitions are revoked | Complete in-flight work, commit appropriate offsets, flush state |
| `onPartitionsAssigned` | When new partitions are assigned | Initialize state, seek if custom offset policy applies |
| `onPartitionsLost` | When the member has already lost partition ownership | Clean up resources; avoid committing offsets as if ownership remained |

Callbacks and invocation order can vary by protocol and assignor. `onPartitionsLost` is especially useful when a member detects that ownership is already lost and cannot perform operations as in a controlled revocation.

Example registering a listener with Java Consumer:

```java
consumer.subscribe(List.of("orders.events"), new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        // Complete or stop in-flight processing for partitions about to be relinquished.
        // Commit safely processed offsets and flush state if needed.
        checkpointStore.flush(partitions);
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        // Initialize state for newly assigned partitions; do not assume fixed assignments.
        checkpointStore.initialize(partitions);
    }

    @Override
    public void onPartitionsLost(Collection<TopicPartition> partitions) {
        // Ownership lost: discard local state, do not commit as if still owning.
        checkpointStore.discard(partitions);
    }
});
```

`checkpointStore` is an illustrative application component, not a Kafka API. In real code, only commit offsets that have finished processing and belong to the partitions being revoked; with cooperative rebalancing, do not commit or halt processing for partitions still retained.

## 9. Configuring an Assignor in Java Consumer

Example configuring a consumer to use `CooperativeStickyAssignor`:

```java
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.CooperativeStickyAssignor;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "payment-service");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
          StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
          StringDeserializer.class.getName());
props.put(ConsumerConfig.PARTITION_ASSIGNMENT_STRATEGY_CONFIG,
          CooperativeStickyAssignor.class.getName());

KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
consumer.subscribe(List.of("orders.events"));
```

Within a group, members must be compatible in protocol and assignment strategy. When rolling out an assignor change on a live system, review the rolling upgrade procedure and Kafka client version compatibility; never change the assignor arbitrarily across active instances.

### Configuration in Spring Boot

You can configure the assignor through consumer properties:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: payment-service
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      properties:
        partition.assignment.strategy: org.apache.kafka.clients.consumer.CooperativeStickyAssignor
```

With `@KafkaListener`, Spring Kafka manages the consumer container and subscription. The `concurrency` attribute creates multiple consumer instances/containers in the same listener group (with the same group ID), and Kafka distributes partitions among the members:

```java
@KafkaListener(
    topics = "orders.events",
    groupId = "payment-service",
    concurrency = "3"
)
public void handle(String event) {
    paymentService.process(event);
}
```

If the topic has three partitions, a concurrency of three allows all three consumer instances to receive partitions. If concurrency exceeds the assignable partition count, some consumers remain idle. If multiple listeners/containers use the same group ID and subscription, they participate in a shared assignment.

## 10. Static Membership: Reducing Rebalances on Instance Restarts

By default, a consumer group tracks members via dynamic membership. When a consumer temporarily stops and restarts, the group may trigger a rebalance. For applications undergoing rolling restarts or brief restarts, this can create unnecessary rebalances.

Static membership allows configuring a stable `group.instance.id` for a logical consumer instance. When the instance restarts with the same ID within the configured window, Kafka can recognize it as the previous member and avoid changing assignments.

Example:

```properties
group.id=payment-service
group.instance.id=payment-worker-1
session.timeout.ms=45000
```

Every active member in the same group must have a unique `group.instance.id`. If two instances simultaneously use the same ID, one instance may be fenced or removed from the group. Do not use the same value for every replica of a Deployment; generate a stable, unique ID per replica.

Static membership does not eliminate all rebalances. Changes to partitions, subscriptions, member IDs, timeouts, or coordinator state can still require the group to adjust assignments. It mainly reduces churn caused by a member temporarily leaving and rejoining with the same identity.

## 11. Consumer Count, Partition Count, and Parallelism

For a topic where all members in the group subscribe fully, the maximum number of consumers with assigned partitions equals the topic's partition count. However, this does not mean that simply increasing partitions or consumers scales throughput linearly.

| Partitions | Consumer members | Consequence |
|---:|---:|---|
| 6 | 1 | One consumer processes all six partitions |
| 6 | 3 | About two partitions can be assigned per consumer |
| 6 | 6 | Each consumer can receive one partition |
| 6 | 8 | Two consumers have no partitions |
| 12 | 6 | About two partitions can be assigned per consumer |

Actual throughput also depends on record processing speed, downstream databases/APIs, worker thread count, batch size, network, and consumer lag. If one partition has a hot key, the consumer owning that partition can become overloaded while other members remain idle.

Increasing partitions can increase parallelism, but it also affects key-based ordering when the partitioner maps keys onto the new partition count. Choose the partition count based on throughput, expected consumer count, key distribution, and ordering requirements.

### How Does a Consumer Handle Receiving Multiple Partitions?

A consumer can poll records from multiple partitions. If the application hands records off to worker threads for asynchronous processing, it must preserve order and manage offsets carefully. The consumer should only commit offsets once preceding records in the partition have been processed according to policy. Uncontrolled parallel processing can advance offsets past still-running records, causing missed processing on restart.

## 12. Observing Assignments and Group State

The Kafka CLI supports inspecting members and partition assignments:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group payment-service \
  --members \
  --verbose
```

The command can display member ID, client ID, host, and assigned partitions depending on version. To inspect offsets and lag:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group payment-service
```

Key details to observe:

| Metric / Field | Meaning |
|---|---|
| Member ID / client ID | Identifies the consumer member and client instance |
| Host | Machine or container running the consumer |
| Assignment | Topic-partitions currently owned by the member |
| Current offset | Committed offset of the group |
| Log end offset | End position of the partition at query time |
| Lag | Difference between log end offset and current offset as computed by the tool |
| Rebalance rate | Frequency at which the group redistributes partitions |

If the group rebalances frequently, check heartbeats, session timeout, `max.poll.interval.ms`, processing time per poll, deserialization errors, and container restarts. High lag indicates the consumer is falling behind; it does not by itself prove an unbalanced assignor. Compare partition counts per member, processing throughput, and downstream latency.

## 13. Notes on the New Consumer Group Protocol

The classic protocol relies on a group leader member to compute assignments using client-side assignors such as Range, RoundRobin, Sticky, or CooperativeSticky. Kafka introduces a new consumer group protocol to shift part of the assignment and coordination responsibilities to the broker, while providing smoother incremental rebalancing.

In newer Kafka versions supporting this protocol, `group.protocol` and broker-side assignors can determine how assignments are computed. Do not copy classic protocol configurations directly onto a newer cluster without checking the broker version, client version, and relevant documentation. During upgrades, plan compatibility across members to prevent mixed protocol configurations within a group.

## 14. Common Mistakes When Designing Consumer Groups

- **Using the same `group.id` for two services that each need all events:** the two services will split partitions; use separate group IDs.
- **Scaling consumers past the partition count:** excess members receive no partitions and do not increase topic parallelism.
- **Assuming each consumer receives only one partition:** a member can receive multiple partitions.
- **Confusing the group leader with a partition leader or KRaft controller:** these are distinct roles.
- **Choosing an assignor without checking subscriptions:** members with different subscriptions can result in skewed assignments.
- **Ignoring revoke callbacks:** the application may lose in-flight work or commit wrong offsets when partitions change owners.
- **Using a cooperative assignor while continuing to process revoked partitions:** can cause duplicate processing or ownership races.
- **Setting the same `group.instance.id` for multiple replicas:** members can be fenced or unexpectedly evicted from the group.
- **Increasing concurrency alone to fix lag:** if downstream is the bottleneck or partitions are insufficient, adding consumers does not address the root cause.
- **Not checking compatibility when changing assignor/protocol:** members may fail to join the group stably.

## 15. Hands-On Exercise: Comparing Assignment Strategies

Create topic `orders.events` with six partitions and run three consumers in the same group `payment-service`.

1. Configure `RangeAssignor`, start the three consumers, and inspect assignments with the CLI.
2. Stop one consumer, observe the rebalance, and see how partitions are reassigned.
3. Restart all three consumers, switch to `RoundRobinAssignor` in the lab environment, and compare the distribution.
4. Try adding topic `payments.events` with three partitions, have all consumers subscribe to both topics, and observe the difference between Range and RoundRobin.
5. Try `StickyAssignor`, add or remove a member, and record how many partitions change ownership.
6. Try `CooperativeStickyAssignor`, observe the revoke/assign callbacks and how fast the group stabilizes.
7. Configure a unique `group.instance.id` for each member, restart one instance, and observe static membership behavior.
8. Increase concurrency beyond the partition count and identify which consumer receives no partitions.

Only change the assignor when all members in the group are configured compatibly. Run experiments in a local/lab environment; never change production consumer group configurations all at once without a rolling upgrade plan.

## 16. Summary

Partition assignment determines which consumer member is responsible for reading each partition in a group. The group coordinator manages membership and offsets; under the classic protocol, the group leader works with the partition assignor to compute assignments; strategies like Range, RoundRobin, Sticky, and CooperativeSticky produce different balance characteristics and partition movement patterns.

When designing a group, select a partition count matching desired parallelism, use separate group IDs for applications requiring independent consumption, choose an assignor suited to your topic count and rebalance reduction goals, and properly implement revoke/assign callbacks. Monitoring assignments, lag, and rebalance rates helps detect imbalance or group instability early.
