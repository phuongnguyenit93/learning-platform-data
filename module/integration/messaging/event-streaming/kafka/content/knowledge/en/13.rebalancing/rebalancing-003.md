# The New Consumer Group Protocol and Differences from Classic Protocol

## Why Did Kafka Need a New Consumer Group Protocol?

Consumer groups allow multiple consumers to share partitions of a topic. When a member joins, leaves the group, or is considered disconnected, Kafka must recalculate assignments so each partition is processed by an appropriate member. This process is called a rebalance.

In the **classic consumer group protocol**, the coordinator manages membership and generations, but partition assignment calculation primarily takes place on the client side. The coordinator selects one member as the group leader; that member runs a partition assignor and sends the result for the coordinator to distribute to the members. With eager rebalance, all members may have to revoke their assignments before receiving new ones. This works well, yet can create significant processing pauses when groups are large or membership changes frequently.

The **new consumer group protocol**, developed via KIP-848 and stably supported in Kafka 4.0 and later, moves assignment calculation to the broker side and designs rebalancing around an incremental model. The coordinator can adjust assignments per member, revoke only the partitions that need to be transferred, and allow unaffected members to continue processing. The new protocol also uses a new consumer group heartbeat API and a member epoch mechanism to track assignment synchronization progress.

The goal is to reduce rebalance disruption, eliminate the client-side group leader role of the classic protocol, and make coordination scale better. The new protocol does not alter the fundamental meaning of topics, partitions, offsets, or committed offsets; it changes how Kafka manages membership and assigns partitions.

In the KAFKA module, understanding both protocols is necessary to implement Java/Spring Kafka, select appropriate consumer group configurations, control rebalances, handle retries and ordering, and operate clusters according to the exact broker/client version.

## 1. How Does the Classic Protocol Work?

### 1.1 Coordinator and Client-Side Group Leader

In the classic protocol, each group has a group coordinator—a broker responsible for handling group requests. Consumers locate the coordinator using `group.id`, then send requests to join and maintain membership.

During a classic rebalance, one member is elected as the **group leader**. This is a consumer client, not the KRaft active controller and not a partition leader. The group leader receives subscriptions from all members, runs the partition assignor on the client side, and sends the assignments in `SyncGroup`. The coordinator stores and distributes the results to the remaining members.

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as Consumer B
    participant G as Group coordinator
    A->>G: JoinGroup
    B->>G: JoinGroup
    G-->>A: A is elected as group leader
    G-->>B: JoinGroup response
    A->>A: Client assignor calculates partition assignment
    A->>G: SyncGroup with assignment
    B->>G: SyncGroup
    G-->>A: Assignment for A
    G-->>B: Assignment for B
```

The steps above describe the classic protocol conceptually. Details vary by version and rebalance type, but the core point is that a client group leader participates in calculating assignments.

### 1.2 Main APIs

The classic protocol uses a set of APIs to coordinate membership:

| API | Role |
|---|---|
| `FindCoordinator` | Locate the broker acting as coordinator for the group |
| `JoinGroup` | Join the group and exchange subscription/protocol info |
| `SyncGroup` | Sync partition assignments from the coordinator to members |
| `Heartbeat` | Maintain membership and signal the member is still active |
| `LeaveGroup` | Notify that a member is intentionally leaving the group |
| `OffsetCommit` | Save committed offsets for the group and partitions |

The coordinator tracks the group's generation. The generation increments when a group rebalance completes; requests from members belonging to an old generation can be rejected to prevent an old member from committing or acting on an expired assignment.

### 1.3 Eager Rebalance and Cooperative Rebalance in Classic

The classic protocol can use either an eager assignor or a cooperative assignor. With eager rebalance, members revoke all partition assignments and wait for new ones. During that window, the group may pause processing broadly.

The CooperativeSticky assignor supports incremental handovers: only partitions that need to move are revoked, while unchanged partitions can continue being processed. This reduces disruption compared to eager, yet still uses the classic group protocol and the client-side group leader mechanism.

Therefore, do not conflate the two concepts:

- **Cooperative rebalance** is how the classic protocol reduces the scope of partition revocation.
- **The new consumer group protocol** changes the entire coordination protocol, moving assignment to the broker and using a reconciliation mechanism based on member epochs.

## 2. How Does the New Consumer Group Protocol Work?

### 2.1 Coordinator Calculates Assignments on the Broker Side

With the new protocol, consumers do not send `JoinGroup` and `SyncGroup` in the classic flow to elect a client group leader for assignment calculation. Instead, members communicate with the coordinator via the `ConsumerGroupHeartbeat` API.

The consumer sends the information needed to maintain membership, including member identity, subscription, and the state of partitions it currently owns. The coordinator uses a server-side assignor to compute the target assignment for the group. Results are communicated back to each member via heartbeat responses and subsequent exchanges.

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as Consumer B
    participant G as Group coordinator
    A->>G: ConsumerGroupHeartbeat (subscription, owned partitions)
    B->>G: ConsumerGroupHeartbeat (subscription, owned partitions)
    G->>G: Server-side assignor computes target assignment
    G-->>A: Member epoch and assignment to reconcile
    G-->>B: Member epoch and assignment to reconcile
    A->>A: Revoke/assign partitions as requested
    B->>B: Revoke/assign partitions as requested
    A->>G: ConsumerGroupHeartbeat updates state
    B->>G: ConsumerGroupHeartbeat updates state
    G->>G: Confirm assignment has been reconciled
```

The diagram shows the conceptual flow. In practice, heartbeats and reconciliation can occur over multiple rounds; not every member receives the exact same assignment or needs to pause at the same time.

### 2.2 No More Client-Side Group Leader

In the new protocol, the coordinator is responsible for calculating assignments using an assignor running on the broker side. There is no consumer member elected as a group leader to compute assignments and send `SyncGroup` as in the classic protocol.

This brings several benefits:

- Reduces reliance on a single specific client member during assignment calculation.
- Allows the coordinator to update assignments according to broker-side group state.
- Avoids sending the entire assignment result through a single leader member.
- Supports incremental rebalancing and per-member reconciliation.

The group coordinator remains the broker managing the group; it does not become the KRaft controller. The partition leader remains the broker serving produce/fetch requests for a partition. These three roles must be kept distinct when reading logs and troubleshooting incidents.

### 2.3 `ConsumerGroupHeartbeat` and Member Epoch

The `ConsumerGroupHeartbeat` API combines maintaining membership with exchanging subscription/assignment state. The coordinator uses a **member epoch** to identify the state version of a member. When assignments change, the epoch distinguishes current state from stale state and prevents members from using outdated assignments.

This concept changes how progress is tracked compared to the generation-centric flow of the classic protocol. Applications still call `poll()` and process records through `KafkaConsumer` as usual; the heartbeat, epoch, and reconciliation protocol details are coordinated between client and broker.

## 3. Incremental Rebalance and Reconciliation

### 3.1 Moving Only Partitions That Truly Need to Move

Suppose a topic has six partitions and three members. When a fourth member joins, the coordinator can compute a new target assignment. Partitions that still belong to existing members can continue being processed; only partitions that need to move to the new member must be revoked and handed over.

```mermaid
flowchart TB
    subgraph Before[Assignment before adding member]
      A1[Consumer A: P0, P1]
      B1[Consumer B: P2, P3]
      C1[Consumer C: P4, P5]
    end
    subgraph After[Target assignment after adding D]
      A2[Consumer A: P0, P1]
      B2[Consumer B: P2]
      C2[Consumer C: P4]
      D2[Consumer D: P3, P5]
    end
```

In this example, A keeps P0/P1; B only needs to transfer P3; C only needs to transfer P5. A does not need to stop processing unchanged partitions just because a new member joined the group.

### 3.2 Target Assignment and Current Assignment

The coordinator can determine a new target assignment before all members have finished transitioning. During the transition, a member's current assignment and the coordinator's desired target assignment may differ.

Members perform reconciliation by:

1. Comparing currently owned partitions against the target assignment.
2. Stopping receiving or processing additional records on partitions to be revoked.
3. Completing or canceling in-flight work according to application policy.
4. Invoking the appropriate revoke/lost callbacks and safely committing offsets if possible.
5. Updating assignments and beginning to process newly assigned partitions.
6. Sending a heartbeat to report the updated assignment state.

The coordinator continues updating epochs and group state until members reach the target assignment. Therefore, rebalances can complete member by member rather than forcing a single synchronized stop across the whole group.

### 3.3 Unaffected Members Can Continue Processing

A major difference is that members whose assignments do not change do not necessarily have to pause processing throughout the rebalance. This reduces throughput drops in large groups.

However, incremental does not mean rebalancing is cost-free. Members having partitions revoked still must complete the handover; the coordinator still has to update metadata; consumers can still receive callbacks and must ensure two members do not simultaneously produce side effects for a partition during ownership transfer.

## 4. Comparing Classic Protocol and New Protocol

| Aspect | Classic Protocol | New Consumer Group Protocol |
|---|---|---|
| Primary membership APIs | `JoinGroup`, `SyncGroup`, `Heartbeat` | `ConsumerGroupHeartbeat` |
| Assignment calculation location | Client-side assignor on the group leader | Server-side assignor on the coordinator |
| Client-side group leader | Present in the classic flow | Not used |
| Member version tracking | Group generation and member metadata | Member epoch and reconciliation state |
| Rebalance | Eager or cooperative depending on assignor | Incremental reconciliation as the foundational model |
| Heartbeat/session | Primarily configured on client via `heartbeat.interval.ms`, `session.timeout.ms` | Broker manages heartbeat/session for the new protocol |
| Assignor selection | `partition.assignment.strategy` on client | Server-side assignor; selectable via `group.remote.assignor` if supported |
| Update scope | May revoke entire assignment with eager; cooperative transfers incrementally | Coordinator updates target assignments per member |
| Offset storage | `__consumer_offsets` | Still uses `__consumer_offsets` |
| Application record processing | `poll()`, deserialize, and process as before | `poll()`, deserialize, and process as before |

The new protocol changes how groups coordinate membership and assignments. It does not change how producers write records, does not change offset ordering within a partition, and does not automatically provide exactly-once semantics for database side effects.

## 5. Configuring the New Consumer Group Protocol

### 5.1 Selecting the Protocol on the Kafka Consumer Client

In Kafka Java clients supporting the new protocol, you can select it with `group.protocol`:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-workers");
props.put(ConsumerConfig.GROUP_PROTOCOL_CONFIG, "consumer");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 200);

KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
consumer.subscribe(List.of("orders"));
```

The value `consumer` selects the new protocol; `classic` selects the classic protocol. In client versions where the new protocol is not yet supported or enabled, this configuration cannot be used. Check the documentation for your exact Kafka broker and Java client versions before deploying.

### 5.2 Selecting a Server-Side Assignor

The classic protocol uses `partition.assignment.strategy` on the client side to choose an assignor. The new protocol uses an assignor running on the broker side. Clients can specify `group.remote.assignor` to request a specific server-side assignor if supported by the broker and version.

Do not copy classic assignor lists into `partition.assignment.strategy` expecting the new protocol to use them. Verify which server-side assignors your broker supports, their default configuration, and their compatibility with your application's subscription patterns.

Common configurations to verify include:

| Configuration | Scope | Role |
|---|---|---|
| `group.protocol` | Consumer client | Select `classic` or `consumer` |
| `group.remote.assignor` | Consumer client | Request a specific server-side assignor if supported |
| `group.consumer.assignors` | Broker | List of broker-side assignors permitted for use |
| `partition.assignment.strategy` | Consumer client, classic | Select client-side assignor for the classic protocol |

Exact property names and valid values must be verified against the broker/client version. If a client requests a remote assignor that the broker does not support, the group may fail to initialize assignments as intended.

### 5.3 Broker-Managed Heartbeat and Session Timeout

In the classic protocol, common consumer-side configurations are `heartbeat.interval.ms` and `session.timeout.ms`. With the new protocol, heartbeat intervals and session timeouts are controlled by broker configurations dedicated to the new consumer group protocol. Therefore, changing those two classic properties on the client does not necessarily adjust heartbeats for the new protocol.

In versions supporting KIP-848, common broker configurations include `group.consumer.heartbeat.interval.ms` and `group.consumer.session.timeout.ms`. These govern the heartbeat cadence and session timeout for the new consumer group protocol. Check default values, min/max bounds, and configuration details in the documentation of your exact broker version.

`max.poll.interval.ms` remains an important setting because it relates to `poll()` progress and how long the application processes between polls. Heartbeats maintaining membership and application processing progress are two related but distinct concerns. Do not raise session timeouts to mask a consumer taking too long to process batches; measure processing time and adjust batch size/concurrency accordingly.

## 6. Callbacks and Handling Partitions When Assignments Change

Applications can use `ConsumerRebalanceListener` to handle when partitions are revoked or assigned. With incremental rebalancing, callbacks may receive only the subset of changed partitions rather than the entire assignment.

```java
consumer.subscribe(List.of("orders"), new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        // Stop new work on partitions about to be revoked.
        // Safely commit offsets if related processing is complete.
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        // Initialize local state for newly assigned partitions.
    }

    @Override
    public void onPartitionsLost(Collection<TopicPartition> partitions) {
        // Partition ownership is already lost; do not assume commits are still valid.
    }
});
```

Callbacks execute on the consumer thread according to Kafka client rules. Do not perform long-running or blocking work inside callbacks, as this can delay polling and reconciliation. Limit callback work to stopping new work, finalizing necessary state, and handing over resources.

### 6.1 Revoked vs. Lost

- **Revoked:** the consumer is notified that partitions will be revoked as part of a rebalance; the application can finish processing and safely commit offsets before handing them over.
- **Lost:** the consumer has already lost ownership of the partitions, possibly because the member was evicted or partitions were reassigned outside a normal handover. The application should not assume commits are still valid.
- **Assigned:** the consumer is assigned partitions and can initialize state or start reading from committed offsets.

With cooperative/incremental rebalancing, never assume the revoke callback always contains all of the consumer's partitions. Operate strictly on the set of partitions passed into the callback.

### 6.2 Asynchronous Processing Must Track Contiguous Offsets

If a consumer offloads records to a worker pool, records within the same partition may complete out of receive order. Before revoking a partition, the application must stop dispatching new work, wait for or cancel running tasks per policy, and only commit offsets of the contiguously completed sequence of records.

If an offset is committed past an unfinished record, the new member may start after that record and miss the chance to process it. If uncommitted, records may be re-read; thus side effects should be idempotent.

## 7. Do Offsets and Delivery Semantics Change?

The new protocol does not change the committed offset storage model. Offsets are still stored in `__consumer_offsets` by `group.id`, topic, and partition. When a partition moves from member A to member B, member B resumes from the committed offset according to the active reset policy.

Processing principles remain unchanged:

- Commit after side effects succeed to reduce risk of data loss, while accepting potential duplicate reads when commits fail.
- Use idempotency or inbox/deduplication to handle duplicates safely.
- Commit offsets only for contiguously completed data in partition order.
- Do not treat incremental rebalancing as an exactly-once guarantee.

The new protocol reduces disruption from partition assignment, but it does not replace application-level retry, transaction, or error-handling design. If a consumer is processing a record and its partition is revoked, in-flight side effects must still be handled according to business policy.

## 8. Compatibility Requirements and Migration Plan

### 8.1 Verify Broker and Client Versions

The new protocol has stable support starting in Kafka 4.0. Earlier Kafka releases may have included experimental stages or partial implementations, but production readiness should not be inferred merely from a configuration option appearing in the client. Simultaneously verify:

- Brokers support the new consumer group protocol.
- The Kafka Java client supports `group.protocol=consumer`.
- Spring Kafka/Spring Boot uses a compatible Kafka client version.
- Brokers and clients are configured so the group can use the same protocol.
- The chosen server-side assignor exists and supports the required subscriptions.

Do not mix classic members and new-protocol members in the same group unless the version and migration procedure explicitly support it. Transition synchronously per group, test join/rebalance behavior, and maintain a rollback plan back to classic if needed.

### 8.2 Recommended Migration Steps

1. **Establish a baseline:** record rebalance count, rebalance duration, consumer lag, processing time, and partition/member counts.
2. **Confirm compatibility:** verify broker, Java client, Spring Kafka, and server-side assignor versions.
3. **Test in isolation:** create a test group using `group.protocol=consumer`, running the same load and scale/restart scenarios.
4. **Verify callbacks:** confirm revoke/assigned/lost behave properly with offset commit logic and worker pools.
5. **Migrate group by group:** update configurations for members of the same group under a unified plan; avoid running incompatible protocols across instances.
6. **Monitor:** compare rebalance duration, lag, coordinator errors, broker CPU, and processing errors.
7. **Controlled rollback:** if errors arise, halt the rollout, check group state and committed offsets, and revert to classic following the version's procedure.

Do not simultaneously change the protocol, assignor, partition count, and offset commit strategy in a single deployment unless necessary. Keeping fewer variables changing makes it easier to identify root causes when results differ from expectations.

## 9. Monitoring and Diagnosing Rebalances

When comparing classic against the new protocol, do not look only at rebalance counts. Measure how long members lack assignments, how long the group takes to reach a stable state, and the impact on throughput.

| Metric Group | What to Observe | Questions to Answer |
|---|---|---|
| Membership | Member count, join/leave, heartbeat timeouts | Are members leaving the group unexpectedly? |
| Rebalance | Count, duration, partitions revoked/assigned | Are rebalances pausing group processing for too long? |
| Assignment | Partitions per member, target/current assignment | Is load balanced and transferred properly? |
| Offset | Committed offsets and commit failures | Is progress lost or committed past processed data? |
| Consumer | Poll interval, processing latency, lag | Is the application slow or stopping polling? |
| Broker | Coordinator request latency, CPU, network, `__consumer_offsets` health | Is the coordinator overloaded or unable to commit? |

Specific metric names and displayed group states may differ by version and protocol. Use JMX/client metrics for the exact Kafka version, coordinator logs, and group administration commands to build dashboards. Do not blindly apply classic state names to groups running the new protocol.

You can inspect groups and members via the CLI:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --describe --group order-workers --members --verbose
```

Check group state:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --describe --group order-workers --state
```

Combine CLI output with consumer and coordinator logs. If a group changes assignments frequently, check for restart loops, timeouts, network errors, processing times exceeding `max.poll.interval.ms`, and whether rollouts cause many members to join/leave simultaneously.

## 10. Spring Kafka Example

With Spring Kafka, listeners still declare topics and group IDs as usual. The protocol is configured in the Kafka consumer properties used by the listener container:

```yaml
spring:
  kafka:
    consumer:
      group-id: order-workers
      properties:
        group.protocol: consumer
        max.poll.records: 200
        max.poll.interval.ms: 300000
```

Listener:

```java
@KafkaListener(topics = "orders")
public void onOrder(OrderEvent event) {
    orderService.handle(event);
}
```

Service instances using the same group ID join the same consumer group. Spring Kafka does not automatically make business processing logic incremental-safe: the application still needs idempotency, callback handling if applicable, transaction management, and avoidance of processing past the poll interval.

If configuring broker-side assignors or group protocols via Spring Boot, verify that properties are passed through to the Kafka client and are compatible with the library version. When using `ConcurrentKafkaListenerContainerFactory`, concurrency creates multiple consumer instances; instance count and partition count still determine maximum parallelism.

## 11. Common Misconceptions

**“The new protocol is just CooperativeSticky enabled by default.”** False. CooperativeSticky is a classic protocol assignor; the new protocol moves assignments to the broker and uses a new heartbeat API along with member epochs.

**“The new protocol has no rebalances.”** Rebalances and partition handovers still occur. The difference is that the process is carried out incrementally per member rather than forcing the entire group to stop at once.

**“There is no longer a group coordinator.”** The coordinator still exists. It takes on the additional responsibility of calculating and managing target assignments on the broker side.

**“The client group leader was simply renamed to active controller.”** False. The new protocol has no client group leader calculating assignments; the KRaft active controller manages cluster metadata and does not replace the group coordinator.

**“`partition.assignment.strategy` still controls the new protocol's assignor.”** That is a client-side configuration for the classic protocol. The new protocol uses server-side assignors; check `group.remote.assignor` and supported broker assignors.

**“The new protocol changes offset commits and delivery semantics.”** Offsets are still stored in `__consumer_offsets`; applications still need to commit at the right time and handle duplicates.

**“You can switch individual instances to the new protocol without caring about other members.”** Protocol transitions must be planned per group and according to broker/client compatibility. Do not mix incompatible configurations in a live group.

## 12. Checklist Before Enabling the New Protocol

- Brokers and Kafka clients support the new consumer group protocol; Spring Kafka version is compatible.
- Target groups for migration are clearly identified with a rollout/rollback plan.
- All members in the group are configured with a compatible protocol.
- The server-side assignor meets subscription and partition distribution needs.
- Heartbeat/session timeouts are configured on the broker for the new protocol.
- `max.poll.interval.ms`, `max.poll.records`, and processing times are appropriately measured.
- Revoke/assigned/lost callbacks do not block and handle offsets safely.
- Worker pools do not commit past unfinished records.
- Consumers are idempotent to tolerate re-reads after failover/rebalance.
- Dashboards monitor members, assignments, rebalance duration, lag, commit failures, and coordinator health.
- Scale up/down, restarts, network interruptions, and coordinator failover have been tested in staging.

## Conclusion

The classic consumer group protocol uses `JoinGroup`, `SyncGroup`, and `Heartbeat`; the group coordinator manages membership while a client member is elected as group leader to compute assignments. The new protocol, based on KIP-848, uses `ConsumerGroupHeartbeat`, member epochs, and server-side assignors. The coordinator computes target assignments and members reconcile incrementally, transferring only the partitions that need to change.

The new protocol helps reduce rebalance disruption, particularly in large groups and environments that scale frequently. However, it does not eliminate partition handovers, change committed offsets, or replace application-level idempotency or retries. When deploying KAFKA, check broker/client versions, select the server-side assignor, adjust timeouts according to the protocol, test callbacks, and measure results before moving to production. Doing so leverages incremental rebalancing while preserving system progress and processing order.
