# Monitoring Group State, Assignments, and Consumer Lag

## Objectives

A consumer group is the unit that coordinates multiple consumers reading one or more topics together. In operations, merely knowing that a consumer process is running is not enough. You need to know whether the group is stable, which members are participating, who owns which partitions, where committed offsets stand, and whether lag is rising or falling.

This lesson walks through monitoring consumer groups using the Kafka CLI, AdminClient, and JMX metrics. After this lesson, you can:

- Read group states and recognize prolonged rebalances or memberless groups.
- Inspect member lists and partition assignments to spot consumers without partitions or skewed distributions.
- Compute and interpret consumer lag per topic-partition.
- Distinguish consumer lag from replica lag, processing delay, and business backlogs.
- Monitor heartbeat, poll interval, commit latency, and rebalance metrics.
- Build a runbook to diagnose unstable groups or continuously rising lag.

## 1. What Makes Up a Consumer Group?

A consumer group has a `group.id` and a set of members coordinating to read partitions. Within a group, each partition is assigned to at most one member at a time. Groups with different `group.id` values read the same topic independently with their own offsets.

For example, topic `commerce.orders.events.v1` has six partitions and group `order-processor` has three consumers:

```mermaid
flowchart TB
    T[(commerce.orders.events.v1)]
    P0[Partition 0]
    P1[Partition 1]
    P2[Partition 2]
    P3[Partition 3]
    P4[Partition 4]
    P5[Partition 5]
    T --> P0
    T --> P1
    T --> P2
    T --> P3
    T --> P4
    T --> P5
    P0 --> C1[Consumer A]
    P1 --> C1
    P2 --> C2[Consumer B]
    P3 --> C2
    P4 --> C3[Consumer C]
    P5 --> C3
```

The diagram only illustrates one possible assignment. Kafka does not guarantee every member always receives the exact same number of partitions; the outcome depends on the assignor, topic/partition counts, subscriptions, and group protocol.

Components to monitor:

| Component | Role |
|---|---|
| Group ID | Group identifier and namespace for committed offsets |
| Group coordinator | Broker coordinating group membership, heartbeats, and offset commits |
| Member | A consumer currently in the group, with member ID, client ID, and host |
| Assignment | Set of topic-partitions currently assigned to each member |
| Committed offset | Next position saved by the group for each topic-partition |
| Group state | Current coordination state, e.g., Stable or rebalancing |

Kafka stores committed offsets in the internal `__consumer_offsets` topic. There is no need to read or edit this topic directly for routine monitoring; use the Kafka CLI or AdminClient.

## 2. Listing Consumer Groups

Use `kafka-consumer-groups.sh` to list groups known to the brokers:

The examples below use Bash on Linux/macOS. On Windows, use the corresponding script in `bin\windows`, such as `bin\windows\kafka-consumer-groups.bat`, keeping the same arguments.

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --list
```

This list may include groups that currently have no active members yet still retain committed offsets. Therefore, `--list` is not a list of running processes on your machines.

To inspect offsets and lag for a group:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-processor
```

If the cluster uses SASL/SSL, add `--command-config client.properties` with the appropriate connection and authentication settings:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server kafka.example.com:9093 \
  --command-config client.properties \
  --describe --group order-processor
```

## 3. Reading Group State

Inspect the group state:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-processor \
  --state
```

The output typically shows group ID, coordinator, assignment strategy/protocol, state, and member count. Column names may differ by Kafka version and group protocol.

### 3.1. Common States

Under the classic consumer group protocol, common states include:

| State | Meaning | Operational interpretation |
|---|---|---|
| `Stable` | Group completed assignment and members are active | Normal state if lag and heartbeats are also steady |
| `PreparingRebalance` | Coordinator is preparing a rebalance | Members may be leaving, timing out, or changing subscriptions |
| `CompletingRebalance` | Coordinator is finalizing assignment synchronization | Watch for members slow to join/sync or prolonged rebalances |
| `Empty` | No active members remain in the group | Consumers may be stopped; committed offsets may still be retained |
| `Dead` | Group metadata has been removed | Group no longer exists in coordinator state |
| `Unknown` | Client/tool cannot determine state | Check brokers, protocol, and CLI version |

Groups using the new consumer group protocol may show assignment/reconciliation states such as `Assigning` or `Reconciling`, depending on version. Do not apply a classic-protocol state table blindly to every cluster; interpret state alongside `group.protocol`, broker version, and CLI version.

A single transition through `PreparingRebalance` or `CompletingRebalance` is not necessarily an incident. What warrants attention is a group cycling continuously through these states, failing to return to stable, or exhibiting abnormally long rebalance durations.

### 3.2. An `Empty` Group Does Not Mean Offsets Are Lost

When all consumers stop, a group can enter the `Empty` state. Committed offsets can still remain in `__consumer_offsets` until they expire under retention policies or the group is deleted. When a new member joins with the same group ID, it can resume from valid committed offsets.

Thus:

- `Empty` + existing committed offsets: the group temporarily has no members, yet can resume from its prior position.
- `Empty` + no committed offsets: new members will be governed by `auto.offset.reset`.
- `Dead`: group metadata has been removed; do not treat this as a group waiting for consumers to return.

## 4. Inspecting Members and Partition Assignments

To list active members in a group:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-processor \
  --members
```

Add `--verbose` to display each member's partition assignment:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-processor \
  --members --verbose
```

Commonly useful fields:

- `CONSUMER-ID` / member ID: member identifier in the current group.
- `HOST`: host or container address running the consumer.
- `CLIENT-ID`: configured client name in the consumer.
- `ASSIGNMENT`: topic-partitions currently owned by the member.

Illustrative example:

```text
GROUP            CONSUMER-ID       HOST          CLIENT-ID       ASSIGNMENT
order-processor  consumer-a-...    /10.0.0.11   order-worker-1  orders-0, orders-1
order-processor  consumer-b-...    /10.0.0.12   order-worker-2  orders-2, orders-3
order-processor  consumer-c-...    /10.0.0.13   order-worker-3  orders-4, orders-5
```

This is a formatting example only; actual output depends on CLI version and assignor.

### 4.1. Interpreting Assignments

Suppose a topic has six partitions:

- Three members and six partitions: up to three members can receive partitions of this topic; an illustrative assignment can give two partitions per member.
- Eight members and six partitions: at least two members receive no partitions of this topic.
- One member and six partitions: that member can receive all six partitions, though throughput is bounded by a single consumer's processing capacity.

With multiple topics of varying partition counts, total assignments can look uneven. One member may receive partitions across multiple topics while another receives fewer. Read assignments per topic-partition rather than just comparing member counts.

### 4.2. Assignors and Rebalances

The assignment strategy determines how partitions are distributed. Common assignors in the classic protocol include:

| Assignor | Characteristics |
|---|---|
| RangeAssignor | Divides partitions per topic into ranges across members; can skew across multiple topics |
| RoundRobinAssignor | Distributes partitions in round-robin order across eligible members |
| StickyAssignor | Aims for balanced distribution while minimizing partitions moved on rebalance |
| CooperativeStickyAssignor | Combines sticky assignment with cooperative/incremental rebalancing to avoid revoking all partitions at once |

Assignor names and availability depend on protocol and client version. With the new consumer group protocol, assignments may be coordinated by a server-side assignor; do not assume classic `partition.assignment.strategy` still governs all behavior.

The two protocols are commonly distinguished as follows:

| Protocol | Coordination model |
|---|---|
| `classic` | Consumer group leader coordinates assignment via client-side assignor; heartbeat/session timeout are primarily client-configured |
| `consumer` | Coordinator/broker coordinates assignment via server-side assignor and consumers reconcile assignments incrementally; heartbeat/session timeout are governed by broker configs |

Only use `group.protocol=consumer` when both broker and client versions support it. When switching protocols, verify assignor configs, heartbeat/session timeouts, and rebalance behavior against the documentation for that exact release.

### 4.3. Consumer Count vs. Partition Count

Within a group, a partition is not processed concurrently by two members under normal assignment. Thus, partition count sets an upper bound on how many consumers can simultaneously hold partitions of a single topic. Scaling consumers beyond the partition count does not increase topic-level concurrency.

Before increasing partition count, consider key distribution, per-key ordering, broker capacity, and assignment effects. Expanding partitions can alter key-to-partition mappings for some partitioners and place past versus future records with the same key in different partitions.

## 5. Reading Consumer Lag

Run the basic describe command:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe --group order-processor
```

Output typically includes these columns:

| Column | Meaning |
|---|---|
| `TOPIC` | Topic being read by the group |
| `PARTITION` | Specific partition |
| `CURRENT-OFFSET` | Group's committed offset, i.e., next offset to read |
| `LOG-END-OFFSET` | Current end offset retrieved by the tool from the broker |
| `LAG` | Distance between log end offset and committed offset |
| `CONSUMER-ID` | Member currently owning the partition, if any |
| `HOST` | Host of the member |
| `CLIENT-ID` | Client ID of the member |

Example:

```text
GROUP            TOPIC   PARTITION  CURRENT-OFFSET  LOG-END-OFFSET  LAG
order-processor  orders  0          1200            1250            50
order-processor  orders  1          980             980             0
order-processor  orders  2          700             760             60
```

Partition 0 has a lag of 50 offsets, partition 1 is caught up with the log, and partition 2 has a lag of 60 offsets. Total group lag in this example is 110 offsets.

### 5.1. Lag Formula

For each partition:

`lag = log-end-offset - current-offset`

For example, if the log end offset is `1250` and committed offset is `1200`, lag is `50`. Because committed offset represents the next offset to read, the subtraction indicates the remaining offset distance to the end of the log.

Lag in the CLI is an offset distance, which does not always equal the exact count of unprocessed business events. Offsets can have gaps from log compaction, aborted transactions, or records skipped by log semantics. With transactional topics and `read_committed` consumers, consumers are also bounded by the Last Stable Offset; log end offset and consumer position can differ while transactions remain open.

If `CURRENT-OFFSET` does not exist, the CLI may display `-` and lag cannot be computed. In that case, check whether the group has ever committed and how `auto.offset.reset` will apply when consumers start.

### 5.2. What Does Zero Lag Mean?

Zero lag means the committed offset is at the end of the log as measured at query time. It does not prove that:

- All business side effects succeeded.
- No records were skipped due to premature commits.
- The consumer has no pending internal processing queue.
- The consumer will keep up when traffic rises.
- Other partitions or other groups are not lagging.

In particular, if a consumer commits offsets before finishing work or combines auto commit with unsafe asynchronous processing, lag can read 0 while business work remains incomplete.

### 5.3. Lag Is Not Time Latency

A lag of 10,000 offsets might represent a few seconds on a very high-throughput topic, yet represent many hours on a low-traffic topic. To estimate time delay, combine:

- Event creation timestamp (`event timestamp`) and consumer processing timestamp.
- Topic ingress rate and consumer processing rate.
- Lag trend over time, not just a single snapshot.
- Lag distribution across partitions.

Monitor both `records-lag-max` and event processing time if SLAs are defined in seconds or minutes.

## 6. Monitoring Groups with the Kafka CLI

A standard set of diagnostic commands:

```bash
# List groups
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --list

# Inspect state and coordinator
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group order-processor --state

# Inspect members
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group order-processor --members

# Inspect detailed assignments
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group order-processor --members --verbose

# Inspect offsets and lag per partition
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group order-processor
```

If results keep changing, run the commands multiple times spaced apart and compare. A single snapshot cannot tell whether lag is growing, shrinking, or simply fluctuating during a rebalance.

Never use `--reset-offsets` to "fix lag" without identifying the root cause. Resetting offsets moves the group's read position and can cause data to be skipped or reprocessed. It is an operation that alters consumption behavior, not a monitoring command.

## 7. Monitoring with Java AdminClient

Administrative tools or health dashboards can use `Admin`/`AdminClient` to retrieve group descriptions and committed offsets without parsing CLI output.

Example reading state, member assignments, and offsets:

```java
Properties props = new Properties();
props.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");

String groupId = "order-processor";

try (Admin admin = Admin.create(props)) {
    ConsumerGroupDescription description = admin
            .describeConsumerGroups(List.of(groupId))
            .describedGroups()
            .get(groupId)
            .get();

    System.out.println("group=" + description.groupId());
    System.out.println("state=" + description.state());
    System.out.println("protocol=" + description.partitionAssignor());

    description.members().forEach(member -> {
        System.out.println("member=" + member.consumerId()
                + ", client=" + member.clientId()
                + ", host=" + member.host()
                + ", partitions=" + member.assignment().topicPartitions());
    });

    Map<TopicPartition, OffsetAndMetadata> offsets = admin
            .listConsumerGroupOffsets(groupId)
            .partitionsToOffsetAndMetadata()
            .get();

    offsets.forEach((partition, offset) ->
            System.out.println(partition + " committed=" + offset.offset()));
}
```

This snippet illustrates the AdminClient API; add imports and security configs as required by your application. `partitionAssignor()` reflects assignor information provided by the API; with the new group protocol, interpretation may differ from classic assignors.

To compute lag programmatically, fetch end offsets for the relevant partitions via `Admin.listOffsets()` with `OffsetSpec.latest()`, then compare them against committed offsets. In production code, handle partitions without committed offsets, deleted topics, and authorization errors. If you need business latency, extract event timestamps or consumer metrics; offset distance cannot substitute for event processing delay.

## 8. Metrics to Monitor

Kafka consumers emit JMX metrics across groups such as `consumer-coordinator-metrics`, `consumer-fetch-manager-metrics`, and `consumer-metrics`. Exact metric names can vary by Kafka client version; verify them on the exact version running in your environment.

### 8.1. Lag and Fetch

| Common metric | Meaning |
|---|---|
| `records-lag` | Offset lag per partition tracked by the consumer |
| `records-lag-max` | Maximum lag across the consumer's partitions |
| `records-consumed-rate` | Rate at which the consumer receives records |
| `bytes-consumed-rate` | Byte consumption rate of the consumer |
| `fetch-latency-avg`, `fetch-latency-max` | Fetch response duration |
| `fetch-rate` | Rate of fetch requests |

### 8.2. Group Coordination and Commits

| Common metric | Meaning |
|---|---|
| `assigned-partitions` | Number of partitions currently assigned to the consumer |
| `heartbeat-rate` | Heartbeat send rate |
| `heartbeat-response-time-max` | Maximum heartbeat response latency |
| `last-heartbeat-seconds-ago` | Seconds elapsed since the last heartbeat |
| `commit-latency-avg`, `commit-latency-max` | Offset commit latency |
| `commit-rate` | Offset commit rate |
| `rebalance-total` | Total number of observed rebalances |
| `rebalance-latency-avg`, `rebalance-latency-max` | Rebalance duration |
| `time-between-poll-max` | Maximum interval between poll calls |

Not every metric is present in every version or every group protocol. Some metrics are per consumer instance rather than a single aggregate for the whole group; dashboards should aggregate by group ID and member/client ID.

### 8.3. Correlating Metrics to Find Root Causes

- Rising lag, low `records-consumed-rate`, and high fetch latency: check brokers, network, fetch throttling, or partition leaders.
- Rising lag, low fetch latency, yet high processing delay: the consumer is reading records but business processing is slow.
- `rebalance-total` climbing quickly, state frequently non-Stable: check poll interval, heartbeats, restarts, subscriptions, and member churn.
- `assigned-partitions=0` while the group has members: check subscriptions, topic metadata, assignor, and partition count.
- High commit latency or dropping commit rate: check coordinator, network, retries, and whether the app commits overly frequently.
- `time-between-poll-max` approaching or exceeding `max.poll.interval.ms`: batch processing is taking too long or the consumer thread is blocked.

## 9. Distinguishing Different Types of Lag

Not every backlog is Kafka consumer lag:

| Lag type | What it measures | Where to investigate |
|---|---|---|
| Consumer lag | Log end offset versus group committed offset | Consumer group, poll loop, processing, commits |
| Replica lag | Follower replica versus leader | ISR, replica fetcher, broker network/disk |
| Processing backlog | Records polled but still waiting in internal queues/workers | Executors, application queues, downstream databases/APIs |
| Event-time delay | Time from `occurredAt` until processed | Event timestamps, clock sync, pipeline latency |

For example: a consumer polls records, enqueues them into a worker pool, and commits offsets early. Kafka consumer lag can drop to 0 while the processing backlog continues growing. Therefore, production systems should expose queue depth and business processing duration metrics alongside Kafka lag.

## 10. Consumer Group Diagnostic Runbook

When a dashboard alerts on high lag or group instability, check in this order:

1. **Verify the group ID:** ensure you are querying the right environment, cluster, and `group.id`.
2. **Check state:** run `--state`; determine whether the group is Stable, Empty, or rebalancing.
3. **Check members:** run `--members --verbose`; check which members are active, host/client IDs, and partition assignments.
4. **Check lag per partition:** run `--describe`; find the highest-lag partitions rather than looking only at totals.
5. **Check the trend:** repeat the query or inspect dashboards to see whether lag is climbing steadily or draining after a burst.
6. **Check consumer metrics:** fetch rate, records consumed, time between polls, heartbeats, commit latency, and rebalance rate.
7. **Check the application:** processing time, thread pools, queue depth, database/API latency, GC pauses, and deserialization errors.
8. **Check the brokers:** request latency, network, partition leaders, ISR, and coordinator load.
9. **Evaluate capacity:** compare partition count, active consumers, per-member throughput, and key skew.
10. **Make controlled changes:** add consumers only if partitions remain to distribute; expanding partitions or switching assignors requires evaluating ordering and rebalance effects.

### 10.1. Group Rebalancing Continuously

Common causes include:

- Consumers processing batches longer than `max.poll.interval.ms`.
- Consumer processes restarting/crashing or container health checks repeatedly killing processes.
- Heartbeats failing to reach the coordinator due to network issues, GC pauses, or CPU starvation.
- Subscriptions or topic partitions changing.
- Members running incompatible group protocol or assignor settings.

Inspect consumer logs for `Rebalance`, `Heartbeat`, `JoinGroup`, `SyncGroup`, `CommitFailedException`, and timeouts. If processing is slow, reduce `max.poll.records`, offload to workers with managed offsets, or adjust poll interval to real processing times.

### 10.2. Lag Rising Even Though the Group Is Stable

Stable only indicates the group has finished assignment. Lag can still rise if event ingress exceeds processing rate. Check:

- Whether `records-consumed-rate` is lower than the produce rate.
- Whether a partition is hot due to key skew.
- Whether consumers have enough CPU, threads, and downstream capacity.
- Whether recurring errors cause records to retry or stall.
- Whether active consumers have already hit the partition limit.

If consumer count already equals or exceeds partition count, adding consumers will not increase concurrency for that topic. Optimize processing or evaluate partitioning and capacity.

### 10.3. Group Empty with Large Lag

If a group has no members, committed offsets remain stale while producers keep writing. Rising lag is expected because no consumers are reading. Check deployment/replica counts, autoscaling, startup errors, group ID configuration, and topic permissions before resetting offsets.

## 11. Recommended Alerts and Dashboards

A useful dashboard should display:

- Group state and member count.
- Partition assignments per member.
- Current lag, max lag, and lag per partition.
- Lag trends over 5-minute / 15-minute / 1-hour windows.
- Records consumed rate and bytes consumed rate.
- Rebalance count/rate and rebalance latency.
- Heartbeat age, time-between-poll, and commit latency.
- Application processing latency and worker queue depth.

Alerts should be based on SLA thresholds and sustained duration rather than a single snapshot:

- A production group has zero members for an abnormal duration.
- A group fails to reach Stable past expected rebalance duration.
- Lag exceeds a threshold and keeps rising over consecutive windows.
- One partition's lag far exceeds other partitions (partition skew).
- Rebalance rate or commit latency spikes sharply.
- Processing queue depth grows while Kafka lag stays low, indicating premature offset commits.

Do not apply one fixed lag threshold to every topic. A 100 records/second topic and a 100,000 records/second topic mean very different things at 10,000 offsets of lag.

## 12. Hands-On Practice and Self-Check

### Lab A — Monitoring Group State and Assignments

1. Create topic `group-monitor-lab` with six partitions.
2. Start three consumers with `group.id=group-monitor-lab`.
3. Run `--describe --group group-monitor-lab --state` and record state/member count.
4. Run `--members --verbose` and record each member's assignment.
5. Stop one consumer and observe the rebalance and new assignment.
6. Restart the consumer and observe the member list and state once stabilized.
7. Try running seven consumers for six partitions and identify the member with no assignment.

### Lab B — Measuring Consumer Lag

1. Produce a known number of records into each partition.
2. Start the consumer group and record committed offsets / log end offsets.
3. Pause processing while keeping the consumer alive, and observe lag increasing.
4. Let consumers process faster than the produce rate and observe lag draining.
5. Create a hot partition using skewed keys.
6. Compare total group lag with the highest per-partition lag.

### Self-Check Questions

1. Why is `--list` not a list of currently running consumer processes?
2. Can a group in the `Empty` state still hold committed offsets?
3. What do `PreparingRebalance` and `CompletingRebalance` indicate?
4. What extra information does `--members --verbose` provide compared to `--members`?
5. Why does having more consumers than partitions not increase concurrency for a topic?
6. What is the per-partition lag formula? Why does lag not always equal the count of unprocessed business events?
7. Does zero lag prove that all side effects have completed?
8. How does consumer lag differ from replica lag and processing backlog?
9. Which metric helps detect a consumer not calling `poll()` often enough?
10. When a group is Stable yet lag keeps growing, which components should you check?

## Conclusion

Monitoring consumer groups requires combining state, member assignments, committed offsets, lag, and application metrics. The Kafka CLI gives quick per-group and per-partition visibility; AdminClient supports integration into administrative tooling; and JMX metrics reveal trends across fetching, heartbeats, commits, and rebalances. Lag is an offset distance, not a complete measure of time latency or pending business work. Combining these views lets you pinpoint bottlenecks accurately and scale consumer groups in line with partition counts and real processing capacity.

## References

- [Apache Kafka 4.1 — Basic Kafka Operations: Managing Consumer Groups](https://kafka.apache.org/41/operations/basic-kafka-operations/)
- [Apache Kafka 4.1 — KafkaConsumer API](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)
- [Apache Kafka 4.1 — Admin API](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/admin/Admin.html)
- [Apache Kafka 4.1 — Monitoring](https://kafka.apache.org/41/operations/monitoring/)
- [Apache Kafka 4.1 — Consumer Configuration](https://kafka.apache.org/41/configuration/consumer-configs/)
