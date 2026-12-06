# Group Coordinator, Membership, and Offset Storage

## A Consumer Group Needs a Central Coordination Point

Kafka allows multiple consumers to read a topic together under the consumer group model. Consumers sharing the same `group.id` coordinate to divide partitions; within the same group, a partition is assigned to only one member at a time. When a consumer joins, leaves, or loses connectivity, the group must re-determine membership and reassign partitions.

Kafka uses a **group coordinator** to manage the group lifecycle and committed reading progress. The coordinator handles join requests, heartbeats, leave requests, and offset commits. Group information and offsets are stored durably in the internal `__consumer_offsets` topic, allowing reading progress to survive consumer or broker restarts.

Three concepts must be distinguished:

- **Membership:** which consumer instances are currently members of the group.
- **Assignment:** which partitions are assigned to each member.
- **Committed offset:** the next position the group has confirmed processed and wants to resume from.

Membership and assignment can change during a rebalance; committed offsets are stored separately by `group.id`, topic, and partition. A member leaving the group does not delete the group's offsets.

## 1. What Is the Group Coordinator?

### 1.1 Each Group Is Managed by a Coordinator

The group coordinator is the broker responsible for coordinating a specific consumer group. The coordinator is not necessarily the broker hosting the partition leader of the business topic the consumer reads. It is determined from `group.id` via the corresponding partition of the internal `__consumer_offsets` topic.

Conceptually, Kafka performs these steps when a consumer needs to locate its coordinator:

1. The consumer sends a `FindCoordinator` request with `group.id`.
2. Kafka maps the group ID to a partition of `__consumer_offsets`.
3. The broker that is the leader of that internal partition acts as the group coordinator for the group.
4. Consumers send group requests such as join, heartbeat, leave, or offset commit to that coordinator.

```mermaid
flowchart TD
    C1[Consumer A: group orders-v1] --> F[FindCoordinator]
    F --> M[Map group.id to __consumer_offsets partition]
    M --> L[Leader broker of internal partition]
    L --> G[Group coordinator for orders-v1]
    C2[Consumer B: group orders-v1] --> G
    C3[Consumer C: group orders-v1] --> G
    G --> O[Manage membership and offsets]
```

Different groups may be coordinated by different brokers depending on the partition leaders of `__consumer_offsets`. A single broker can act as coordinator for multiple groups.

### 1.2 Coordinator Is Not the KRaft Controller

The group coordinator is a data-plane broker role that manages consumer groups and offsets. The KRaft active controller manages cluster metadata and state on the control plane. Both roles may reside on the same node in a combined broker/controller setup, but their responsibilities and protocols are different.

The coordinator can change when the leader of the `__consumer_offsets` partition changes. When that happens, consumers may receive coordinator unavailable or not coordinator errors, discover the new coordinator, and retry via built-in client mechanisms. Applications should use standard Kafka clients and configure appropriate retry/timeout settings rather than hardcoding coordinator addresses.

### 1.3 `__consumer_offsets` Is an Internal Topic

Kafka stores group metadata and committed offsets in the internal `__consumer_offsets` topic. This topic is partitioned and replicated to store group state durably. Each offset record is keyed by group, topic, and partition; thus, two groups reading the same topic maintain independent progress.

Regular applications do not write business events directly to `__consumer_offsets`. It is an internal topic managed by Kafka. Do not delete, edit, or arbitrarily alter its configuration, as doing so can lose consumer group progress or disrupt coordinator operations.

## 2. Membership: How Do Consumers Join and Maintain a Group?

### 2.1 `group.id` Identifies a Logical Group

Consumers using the same `group.id` are treated as members of the same group when participating in the group protocol. For example, three instances of `order-service` using `group.id=order-workers` will share partitions of topic `orders`.

Another application such as `billing-service` should use a separate group ID if it needs to receive all events independently. If billing uses the same group ID as inventory, the two applications will compete for partitions and each record will be delivered to only one member in the group rather than both applications receiving it.

```mermaid
flowchart TB
    T[Topic orders: P0, P1, P2, P3]
    T --> G1[Group: inventory-service]
    T --> G2[Group: billing-service]
    G1 --> I1[Inventory consumer A]
    G1 --> I2[Inventory consumer B]
    G2 --> B1[Billing consumer A]
    G2 --> B2[Billing consumer B]
```

Each group has its own assignment and committed offsets. Therefore, inventory may have read up to offset 100 in partition 0 while billing is at offset 75 of the same partition.

### 2.2 Dynamic Membership

With dynamic membership, a consumer joins the group and is assigned a member ID. When a consumer starts, it sends a join request; the coordinator orchestrates a rebalance so members agree on an assignment. When a consumer leaves the group normally, it can send a leave request. If a consumer crashes or loses network connectivity, the coordinator detects it through heartbeat/session timeout.

Dynamic membership fits services whose instance count changes frequently. When scaling a deployment from 3 to 5 instances, the new consumers join the group and Kafka reassigns partitions based on the assignor.

### 2.3 Static Membership with `group.instance.id`

Static membership allows a consumer to have a stable instance identifier via `group.instance.id`. When an instance restarts within the allowed window, Kafka can recognize it as the same logical member instead of treating it as a brand-new member. This helps reduce unnecessary rebalances during rollouts or brief restarts.

Java configuration example:

```java
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-workers");
props.put(ConsumerConfig.GROUP_INSTANCE_ID_CONFIG, "order-worker-0");
```

Every instance in the same group must have a unique `group.instance.id`. If two processes use the same ID simultaneously, the broker may evict the older member or reject the newer member due to duplicate identity.

Static membership comes with a trade-off: when an instance disconnects, the group may wait for the session timeout before revoking membership and reassigning partitions. This reduces rebalances on short restarts, but can delay failover when an instance truly dies. Choose the timeout based on expected restart duration and recovery targets.

## 3. Heartbeats, Polling, and Detecting Failed Members

### 3.1 Heartbeats Maintain Membership

Consumers send heartbeats to the group coordinator to signal that the member is still alive. If the coordinator does not receive a heartbeat within `session.timeout.ms`, the member can be considered lost and the group triggers a rebalance.

`heartbeat.interval.ms` defines how often the consumer sends heartbeats in protocols where this client configuration applies. Typically, the value must be sufficiently smaller than `session.timeout.ms` to tolerate a few delayed or lost heartbeats. Do not set the heartbeat interval too close to the session timeout.

### 3.2 `max.poll.interval.ms` Controls Processing Time Between Polls

Consumers must continue calling `poll()` to maintain processing progress and participate in the group protocol. If the application spends too long processing a batch and fails to call `poll()` within `max.poll.interval.ms`, Kafka may consider the consumer no longer making progress and trigger a group leave/rebalance. For a dynamic member, the consumer may actively leave the group; for a static member, assignment revocation may wait for the session timeout according to protocol rules.

This is why you should not process a large volume of records for too long on the poll thread. If business logic is slow, consider reducing `max.poll.records`, optimizing processing, or offloading work to a worker pool while carefully managing offsets and completion order.

### 3.3 Timeouts Must Be Coordinated

| Configuration | Role | When set too low or too high |
|---|---|---|
| `heartbeat.interval.ms` | Heartbeat cadence in the classic protocol | Too low generates excessive requests; too high slows failure detection |
| `session.timeout.ms` | Time without heartbeats before a member is considered lost | Too low causes false failures; too high prolongs failover |
| `max.poll.interval.ms` | Maximum time allowed between poll calls | Too low may evict slow-processing consumers; too high delays detecting stalled consumers |
| `max.poll.records` | Maximum records returned in a single poll | Large batches can take too long to process; small batches increase poll frequency |

Appropriate values depend on record processing time, batch size, downstream latency, and the group protocol version. With the newer consumer group protocol, some heartbeat/session configurations are managed on the broker side rather than using the exact classic client properties; verify which protocol is enabled.

## 4. Join, Rebalance, and Partition Assignment

### 4.1 Classic Group Protocol Flow

In the classic protocol, joining a group typically involves these main steps:

1. Consumers send `JoinGroup` to the coordinator to join the group.
2. The coordinator identifies members and elects a group leader among them according to the protocol.
3. The group leader receives member subscription info and runs a partition assignor to compute the assignment.
4. The group leader sends the resulting assignment in `SyncGroup`.
5. The coordinator returns the assignment to each member; consumers begin processing their assigned partitions.

Common assignors include Range, RoundRobin, Sticky, and CooperativeSticky. They differ in how they distribute partitions and behave during rebalances. For example, CooperativeSticky tries to minimize the number of partitions revoked during a rebalance by transferring them incrementally.

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as Consumer B
    participant G as Group coordinator
    A->>G: JoinGroup
    B->>G: JoinGroup
    G-->>A: A is group leader (example)
    G-->>B: JoinGroup response
    A->>A: Partition assignor computes assignment
    A->>G: SyncGroup with assignment
    B->>G: SyncGroup
    G-->>A: Assignment for A
    G-->>B: Assignment for B
```

The diagram illustrates the classic protocol conceptually. Message details and the leader role may differ in the newer consumer group protocol.

### 4.2 Group States

In the classic protocol, a group can transition through states such as:

- `Empty`: no active members.
- `PreparingRebalance`: the coordinator is preparing a rebalance and collecting member information.
- `CompletingRebalance`: the assignment is being synchronized to members.
- `Stable`: the group has a stable assignment.
- `Dead`: the group no longer exists or is being removed.

If a group continuously cycles between PreparingRebalance and Stable, a rebalance storm may be occurring. Common causes include frequent consumer restarts, heartbeat timeouts, processing exceeding `max.poll.interval.ms`, network errors, or duplicate static member IDs.

### 4.3 Cooperative and Eager Rebalances

With an eager rebalance, members may have to revoke their entire partition assignment before receiving the new assignment. During the transition, the group may pause processing broadly.

Cooperative rebalancing allows revoking and transferring a subset of partitions across multiple rounds, reducing the scope of interruption. Even so, consumers must still respect revoke/assign callbacks, commit offsets appropriately, and stop processing revoked partitions.

### 4.4 The New Consumer Group Protocol

Newer Kafka versions support a new consumer group protocol (typically configured with `group.protocol=consumer`), alongside the classic protocol. The new protocol shifts more assignment coordination responsibility to the broker and supports more incremental heartbeats and rebalancing. Assignor and timeout configurations may differ from classic.

Do not assume every cluster or client uses the new protocol. Availability depends on broker version, client version, and deployment configuration. When upgrading, check the compatibility matrix, group protocol settings, and rebalance behavior in a test environment before enabling it in production.

## 5. What Is an Offset and Where Is It Stored?

### 5.1 An Offset Is the Next Position to Read

Each record in a partition has its own offset. Consumers commit offsets to record the next position the group wants to read after a restart or rebalance.

If a consumer successfully processes the record at offset 41, it typically commits offset 42. The committed offset is not the offset of the last processed record; it is the next position.

Offsets are stored along three logical dimensions:

- `group.id`: the consumer group owning the progress.
- Topic: the data stream being read.
- Partition: the specific log within the topic.

Consequently, two groups reading the same partition can commit different offsets without overwriting each other's progress.

### 5.2 Committed Offsets Reside in `__consumer_offsets`

When a consumer sends `OffsetCommit`, the group coordinator validates the member/generation under the applicable protocol and writes the offset to the corresponding partition of `__consumer_offsets`. This internal topic is configured with replication and log compaction to retain the latest offset state per key.

```mermaid
flowchart TD
    C[Consumer group orders-v1] -->|OffsetCommit: orders P0 -> 42| G[Group coordinator]
    G --> O[Internal topic __consumer_offsets]
    O --> P[Internal partition by group.id]
    P --> R[Internal partition replicas]
    R --> S[Committed offset durably stored]
```

The coordinator is responsible for accepting and acknowledging commits. Offset data is stored in `__consumer_offsets`, not solely in the consumer's local memory. When a consumer restarts or another member takes over a partition, it can fetch the committed offset to continue.

### 5.3 Offsets and Assignments Have Different Lifecycles

Assignment is transient state: which member currently owns a partition. Offset is the group's progress per partition. When a member leaves the group and a partition is assigned to another member, the committed offset remains so the new member can resume.

A consumer using `assign()` directly can still declare a `group.id` and commit offsets to `__consumer_offsets`. In that case, the group coordinator still handles offset storage requests, but the consumer does not participate in group membership for the coordinator to assign partitions or trigger rebalances. `group.id` defines the offset namespace; it does not by itself grant exclusive ownership of a partition.

If a group has no members for an extended period, offsets may expire according to the broker's retention policy. Therefore, `__consumer_offsets` is not an indefinite archive of reading history. Configure and monitor retention according to operational requirements.

## 6. Offset Commits and Processing Guarantees

### 6.1 Auto Commit

When `enable.auto.commit=true`, the consumer client periodically commits offsets based on polled positions. This is simple, but offsets may be committed before the application finishes side effects for all received records. If the process fails, unfinished records may be skipped on restart.

Auto commit fits simple processing logic where the corresponding semantics are acceptable. For critical business processing, it is usually better to disable auto commit and commit after processing succeeds.

### 6.2 Manual Commit

Example Java consumer disabling auto commit and committing after processing a batch:

```java
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-workers");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
consumer.subscribe(List.of("orders"));

while (true) {
    ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, String> record : records) {
        processOrder(record); // Complete side effect before committing
    }

    if (!records.isEmpty()) {
        consumer.commitSync();
    }
}
```

If processing fails mid-batch, do not blindly commit the entire batch. Commit offsets safely per partition and ensure records before the committed offset have succeeded. If a database commit succeeds but the offset commit fails, the record may be re-read; consumers should be idempotent.

### 6.3 `commitSync()` and `commitAsync()`

`commitSync()` blocks for the commit response and is commonly used when you need confirmation that the commit completed before proceeding or closing the consumer. `commitAsync()` sends the commit without blocking immediately, which can improve throughput, though callbacks/errors and commit ordering must be handled carefully. An older async commit completing late can overwrite newer progress if the application does not manage request ordering properly.

### 6.4 Offset Reset When No Valid Offset Exists

`auto.offset.reset` determines the starting position when the group has no valid committed offset or the committed offset falls outside the retained log range:

- `earliest`: start from the earliest readable offset.
- `latest`: start from the current end of the log.
- `none`: throw an error if no valid offset is found.

This policy does not automatically overwrite valid committed offsets. If you need to replay or adjust a group's progress, use administrative offset management tools deliberately.

## 7. Spring Kafka Examples

### 7.1 Declaring a Group ID

```java
@KafkaListener(topics = "orders", groupId = "order-workers")
public void onOrder(OrderEvent event) {
    orderService.handle(event);
}
```

Service instances using the same group ID share partitions through the listener container and group protocol. Another service that needs all events should use a separate group ID.

### 7.2 Configuring the Consumer in Spring Boot

```yaml
spring:
  kafka:
    consumer:
      group-id: order-workers
      enable-auto-commit: false
      auto-offset-reset: earliest
      properties:
        max.poll.records: 200
        max.poll.interval.ms: 300000
```

Property names and default values should be verified against the Spring Boot, Spring Kafka, and Kafka client versions in use. When using a listener container, Spring Kafka may manage acknowledgments and offset commits based on `AckMode`; do not assume raw `KafkaConsumer` manual commit code applies verbatim to a listener container.

### 7.3 Monitoring Groups with the CLI

List groups:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 --list
```

Inspect members, partition assignments, committed offsets, and lag:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --describe --group order-workers --members --verbose
```

Inspect offsets per partition:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --describe --group order-workers
```

The describe command helps compare CURRENT-OFFSET, LOG-END-OFFSET, and LAG. Lag is the difference between the end of the log and the group's progress, but it must be interpreted alongside write/read rates and partition state; a single instantaneous lag number is not enough to conclude a consumer is failing.

## 8. Coordinator Failure and Recovery

### 8.1 Coordinator Broker Failure

If the broker acting as group coordinator stops, consumers may temporarily be unable to commit offsets or complete group requests. Once the `__consumer_offsets` partition leader is re-elected on another broker, clients can discover the new coordinator and continue.

During failover, errors such as `NOT_COORDINATOR`, `COORDINATOR_NOT_AVAILABLE`, or timeouts may occur. Kafka clients handle retries and refresh coordinator metadata. Applications should handle transient errors according to a retry policy, and never assume a commit timeout guarantees failure: the commit may have persisted while the response was lost.

### 8.2 Under-Replicated `__consumer_offsets` Partitions

If replicas of `__consumer_offsets` fall behind the leader, storing committed offsets and group metadata can be affected. Monitor ISR, under-replicated partitions, and offline partitions for this internal topic as part of cluster health.

The replication factor of `__consumer_offsets` is governed by broker settings such as `offsets.topic.replication.factor` when the internal topic is created; the requested value must match the number of available brokers. Changing the setting after the topic already exists does not automatically guarantee existing partitions gain replicas; verify actual assignments and run a reassignment procedure if needed.

### 8.3 Offset Retention

Group offsets are not kept forever when a group becomes inactive. Brokers have `offsets.retention.minutes` to control how long offsets for inactive groups are retained according to Kafka rules. Once offsets expire, subsequent reads may fall back to `auto.offset.reset`.

If you need long-term replay capability, rely on business topic retention and controlled reset/replay procedures. Do not rely on committed offsets existing indefinitely.

## 9. Distinguishing Group Coordinator from Other Components

| Component | Responsibility | What data/state does it manage? |
|---|---|---|
| Group coordinator | Manages membership, heartbeats, rebalance protocol, and offset commits | Consumer group state and committed offsets |
| Group leader in classic protocol | Computes assignment from member metadata and assignor | Assignment during a rebalance |
| Partition leader | Handles produce/fetch for a partition | Record log of the topic partition |
| KRaft active controller | Manages cluster metadata and state | Cluster metadata log |
| Consumer member | Polls records and executes business processing | Application processing state and local read position |

The group coordinator is neither the partition leader of a business topic nor the KRaft active controller. The group leader in the classic protocol is also not the coordinator: the coordinator manages the group protocol, whereas the group leader member computes the assignment using the assignor in the classic protocol.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Multiple services sharing `group.id` when each needs independent delivery | Services compete for partitions and miss each other's events | Use a separate group ID for each independent application |
| Thinking `group.id` is a consumer instance name | Confusion between group and member | Use group ID for the logical group; use `group.instance.id` if static membership is needed |
| Processing longer than `max.poll.interval.ms` | Member can be evicted and the group rebalances | Reduce batch size, optimize processing, or design a worker pool with managed offsets |
| Misconfigured heartbeat/session timeout | False failures or slow failover | Measure processing and restart times, then tune timeouts |
| Static members using duplicate `group.instance.id` | Members get fenced or rejected from joining | Ensure unique, stable IDs per instance |
| Committing before side effects succeed | Records may be skipped after a restart | Commit after processing and enforce idempotency |
| Treating offsets as per-member state | Apparent loss of progress when members change | Understand offsets are stored by group/topic/partition |
| Deleting `__consumer_offsets` to fix a broken group | Loss of committed offsets and group metadata | Use administrative CLI/APIs and proper recovery procedures |
| Confusing group coordinator with KRaft controller | Misdiagnosing the wrong component during cluster incidents | Distinguish control-plane metadata from the group protocol |

## 11. Consumer Group Operations Checklist

Before taking a consumer group into production, verify:

- Each application requiring independent consumption has its own `group.id`.
- Partition counts are sufficient for desired parallelism.
- The group protocol and partition assignor are compatible with broker/client versions.
- Heartbeat, session timeout, max poll interval, and max poll records match processing time.
- Static membership is enabled only when unique instance identifiers exist and failover timing is understood.
- Offset commits align with processing outcomes; consumers can safely handle duplicate delivery.
- Topic retention is long enough for expected outages and replay needs.
- `__consumer_offsets` has appropriate replication and resources.
- Dashboards track group state, member count, rebalances, committed offsets, lag, and coordinator errors.
- You have rehearsed consumer restarts, coordinator broker restarts, `__consumer_offsets` replica loss, and offset resets.

## Conclusion

The group coordinator manages membership, heartbeats, the rebalance protocol, and offset commits for each consumer group. Kafka locates the coordinator via the corresponding `__consumer_offsets` partition; committed offsets are stored by group ID, topic, and partition so other members can resume reading after a rebalance or restart. Membership, assignment, and offsets have distinct lifecycles and should not be treated as a single combined state.

When deploying Kafka, assign group IDs per application that needs independent reading, understand dynamic versus static membership, tune heartbeats and poll timeouts to your workload, and commit offsets after safe processing. Monitor both group coordinators and `__consumer_offsets` health, and distinguish them from partition leaders and the KRaft controller. This provides the foundation for consumer groups to scale, recover, and maintain predictable processing progress.
