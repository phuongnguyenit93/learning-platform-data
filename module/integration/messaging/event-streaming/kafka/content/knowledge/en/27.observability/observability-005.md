# Replication Lag, Controller Quorum Health, and Metadata

Kafka has two critical replication paths that must be observed separately. **Data replication** copies topic records from a partition leader to follower replicas. **Metadata replication in KRaft** copies the metadata log across controller voters to maintain cluster state such as broker registrations, topics, partitions, ACLs, and configurations. After metadata commits in the quorum, each broker must also load and apply the new metadata to its local state.

A cluster can have data replica lag even when the controller quorum is healthy; conversely, the controller quorum can retain majority while one broker applies metadata slowly. Combining all signs into a single "Kafka lag" indicator easily misleads operations teams. This article explains how to measure partition lag, inspect ISR and high watermarks, monitor the KRaft voter quorum, track broker metadata application, and build layered alerts and runbooks.

## 1. Three Layers to Observe

When monitoring replication and metadata, separate three layers:

| Layer | Data Replicated / Applied | Key Question | Observation Tools |
|---|---|---|---|
| Data-plane replication | Records of each topic-partition | Are followers keeping up with the leader and does ISR have enough replicas? | `kafka-topics --describe`, broker JMX, replica fetcher metrics |
| KRaft controller quorum | Metadata log across controller voters | Is there a leader and majority to commit metadata? Which voter is lagging? | `kafka-metadata-quorum describe`, Raft JMX metrics, controller logs |
| Broker metadata application | How far committed metadata has been loaded and applied by each broker | Does the broker see the latest configs/topics/broker state? | Metadata loader/controller metrics, broker logs, Admin API |

```mermaid
flowchart TD
    A[Controller leader] -->|Metadata log replication| B[Controller voter 1]
    A -->|Metadata log replication| C[Controller voter 2]
    A --> D[Committed metadata high watermark]
    D --> E[Broker metadata loader]
    E --> F[Broker applies metadata]
    G[Partition leader] -->|Record replication| H[Partition follower 1]
    G -->|Record replication| I[Partition follower 2]
```

Controller quorum and data replicas both use replication, yet they have distinct logs, protocols, states, and failure modes. Do not use `UnderReplicatedPartitions` to conclude the controller quorum is lagging; likewise, do not use the metadata quorum's `HighWatermark` to evaluate a topic's followers.

## 2. Data Replication: Leader, Follower, LEO, HW, and ISR

Each topic-partition has one leader replica and follower replicas. Producers send records to the leader; followers fetch records from the leader to maintain copies.

Key terms:

| Term | Meaning |
|---|---|
| Leader | Replica receiving produce requests and serving reads per Kafka mechanics |
| Follower | Replica fetching data from the leader |
| LEO (Log End Offset) | Next offset at the end of a replica's local log; LEO shows how far the log has been written |
| HW (High Watermark) | Boundary of records replicated sufficiently across the ISR and considered committed for consumers under standard semantics |
| ISR (In-Sync Replicas) | Set of replicas considered synchronized with the leader |
| Under-replicated partition | Partition where the number of replicas in the ISR is less than the replication factor |
| Offline partition | Partition currently without an available leader |

Example topic `orders.events` with replication factor 3:

```text
Partition 0
  Leader: broker-1, LEO=1200
  ISR: broker-1, broker-2, broker-3
  broker-2 LEO=1200
  broker-3 LEO=1198
```

Replica `broker-3` is 2 offsets behind the leader yet may still remain in the ISR depending on timing and lag thresholds. If `broker-3` is removed from the ISR, the ISR drops to two replicas; the partition becomes under-replicated because the replication factor is three.

### LEO Is Not HW

The leader may have written records up to LEO 1200 while HW remains at 1198 because followers have not replicated enough yet. Consumers cannot read past the corresponding commit boundary. With `read_committed`, the readable boundary is also constrained by the Last Stable Offset (LSO) when open transactions exist.

Do not use the leader's LEO as proof that all records are safely replicated. Observe HW, ISR, and producer `acks`/`min.insync.replicas` settings together.

## 3. Measuring Follower Lag

A simple way to understand offset lag is:

\[
\text{FollowerLag} = \text{LeaderLEO} - \text{FollowerLEO}
\]

This value represents how many offsets the follower trails behind the leader at measurement time. It does not directly tell you the byte count or time delay. If produce rate spikes, the same 1,000-offset lag could represent a few seconds under heavy load or hours under light load.

Combine:

- Offset lag: how many offsets the follower is missing.
- Time since last fetch/catch-up.
- Produce rate and replica fetch rate.
- ISR membership and ISR shrink/expand rates.
- Disk/network/request latency on leader and follower brokers.

Continuously increasing follower offset lag shows replication is not keeping up with writes. Decreasing lag shows the follower is catching up. Zero lag in a single scrape does not guarantee replicas will stay healthy if disk or network saturation is imminent.

## 4. ISR and the Meaning of `min.insync.replicas`

ISR is the set of replicas Kafka currently considers sufficiently in sync to participate in write commits. A slow follower or one that fails to fetch within the allowed window can be removed from the ISR; once caught up, it can be re-added.

Two configurations affect writability:

```properties
# Example topic with replication factor 3
min.insync.replicas=2
```

Producer:

```properties
acks=all
```

With `acks=all`, the leader returns success only after the record is replicated to all replicas currently in the ISR per Kafka semantics. `min.insync.replicas=2` requires at least two replicas in the ISR to accept writes. If the ISR shrinks to one, produce requests with `acks=all` fail rather than accepting writes with lower protection.

`min.insync.replicas` does not require the ISR to equal the replication factor. With replication factor 3 and min ISR 2, writes can still succeed when one follower is temporarily out of the ISR. This is a trade-off between availability and durability.

Do not confuse `acks=all` with waiting for every replica configured in the replication factor. It applies to the current ISR; min ISR sets the minimum threshold for that set.

## 5. Why Do Data Replicas Lag?

Causes usually reside in the produce/fetch path, broker resources, or network:

| Cause Group | Signs | Investigation Direction |
|---|---|---|
| Network | Replica fetch rate drops, request timeouts, retransmissions, or high latency | Check packet loss, bandwidth, NIC, routing, and firewall |
| Disk I/O | Slow log append/fetch, rising disk await/queue | Check throughput, IOPS, disk latency, filesystem, and free space |
| Broker CPU/GC | Slow request handlers, GC pauses, saturated CPU | Check JVM, heap, GC, CPU, and request queues |
| Produce burst | Bytes in spike, follower lag grows with load | Compare produce rate with replica fetch rate; check batching/compression |
| Partition skew | Certain leaders/followers carry abnormally high load | Check partition distribution, key skew, and leader placement |
| Broker down/restart | ISR shrink, offline replicas, recovery fetches | Check process, disk, broker logs, and recovery duration |
| Reassignment/throttling | Replication capped during replica moves | Check reassignment plan and replication throttle |
| Too many partitions | Rising metadata/request overhead, open files, and thread overhead | Check partition count, controller/broker capacity, and topic design |

When lag grows, do not immediately raise `replica.fetch.max.bytes` or batch limits. First identify whether the bottleneck is network, disk, CPU, broker request queues, or produce bursts; changing the wrong parameter can increase memory pressure.

## 6. JMX Metrics for Data Replication

The metrics below are typically exposed via broker JMX. Exact object/label names may differ slightly by Kafka version and exporter normalization; cross-check the metric catalog of the running release.

| Metric | Purpose | How to Read |
|---|---|---|
| `kafka.server:type=ReplicaManager,name=UnderReplicatedPartitions` | Number of under-replicated partitions tracked by the broker | Sustained values greater than 0 require investigation |
| `kafka.server:type=ReplicaManager,name=IsrShrinksPerSec` | Rate of ISR shrinking | Spikes indicate replicas repeatedly leaving ISR |
| `kafka.server:type=ReplicaManager,name=IsrExpandsPerSec` | Rate of ISR expanding | Rise after an incident shows replicas catching up and rejoining ISR |
| `kafka.server:type=ReplicaFetcherManager,name=MaxLag,clientId=Replica` | Maximum replica fetcher lag across follower fetchers | Watch trend and source broker |
| `kafka.server:type=ReplicaFetcherManager,name=MinFetchRate,clientId=Replica` | Lowest fetch rate among fetchers | Sustained low values may indicate followers cannot fetch |
| `kafka.server:type=BrokerTopicMetrics,name=BytesInPerSec` | Broker write throughput | Compare against replication fetch throughput to spot imbalance |
| `kafka.server:type=BrokerTopicMetrics,name=BytesOutPerSec` | Broker egress throughput | Helps detect network pressure |

`UnderReplicatedPartitions` is a broker-level metric. When aggregating cluster-wide, understand that it is reported per broker and avoid double-counting a partition if the export/version causes multiple brokers to report the same state. Use `max` or an aggregation verified against the specific dashboard/metric semantics.

### ISR Shrink/Expand Must Be Read as a Trend

A single ISR shrink during a planned broker restart is not necessarily an incident. Continuous ISR shrinks on the same partition or across many partitions usually show followers cannot keep up. Subsequent ISR expands show replicas caught up, but verify lag does not recur.

## 7. Checking Replicas with Kafka CLI

View topic leaders, replicas, and ISR:

```bash
kafka-topics.sh --bootstrap-server broker-1:9092 \
  --describe --topic orders.events
```

Illustrative output:

```text
Topic: orders.events  Partition: 0  Leader: 1  Replicas: 1,2,3  Isr: 1,2
Topic: orders.events  Partition: 1  Leader: 2  Replicas: 2,3,1  Isr: 2,3,1
```

Partition 0 has replication factor 3, yet its ISR only contains brokers 1 and 2, so it is under-replicated. Partition 1 has all three replicas in the ISR.

Check replica log directories and offset lag:

```bash
kafka-log-dirs.sh --bootstrap-server broker-1:9092 \
  --describe --broker-list 1,2,3 \
  --topic-list orders.events
```

Output may provide replica, log directory, size, and offset lag information depending on version. This command helps locate which broker/disk holds a replica; it does not replace checking ISR and the controller quorum.

If a partition reassignment is running, check progress using the reassignment JSON file in use:

```bash
kafka-reassign-partitions.sh --bootstrap-server broker-1:9092 \
  --verify --reassignment-json-file reassignment.json
```

Use `--verify` only with the exact plan file currently executing. Do not start a new reassignment to "fix lag" before understanding the root cause and current reassignment state.

## 8. What Is the KRaft Controller Quorum?

In KRaft, cluster metadata is stored in the metadata log and replicated via Raft across controller voters. One controller serves as leader; the remaining voters replicate the log and participate in leader elections and metadata commits.

The metadata log holds information such as:

- Broker registrations, broker fencing, and broker states.
- Topics, partitions, and replica assignments.
- Metadata-managed topic/broker configuration changes.
- Cluster-managed ACLs and principal/security metadata.
- Controller quorum and cluster metadata changes.

The controller quorum requires a majority of voters to continue committing metadata. With N voters, majority is:

\[
\text{Majority} = \left\lfloor\frac{N}{2}\right\rfloor + 1
\]

| Controller Voters | Required Majority | Voters That Can Be Lost While Keeping Majority |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Observers do not vote and do not count toward majority. Never add observers to voter counts when calculating fault tolerance.

## 9. Controller Quorum Lag vs. Data Replica Lag

Data replica lag measures the log distance of a topic-partition between leader and follower. Controller quorum lag measures the metadata log distance between a controller voter and the quorum leader.

| Aspect | Data Replication | Controller Quorum Replication |
|---|---|---|
| Log | Topic-partition log | KRaft metadata log |
| Leader | Partition leader | Controller quorum leader |
| Follower | Partition follower replica | Controller voter follower/observer |
| Commit boundary | Partition HW/LSO per semantics | Metadata quorum high watermark |
| Count | Many independent partitions | One metadata quorum per cluster |
| Primary tools | `kafka-topics --describe`, ReplicaManager metrics | `kafka-metadata-quorum describe`, Raft metrics |
| Impact when lagging | Reduced partition durability/availability, higher produce/fetch latency | Delayed or halted metadata commits; elections may be affected |

A topic can be under-replicated while the metadata quorum is healthy. Conversely, all data partitions may have full ISRs while the controller quorum has lost majority, preventing metadata changes from committing.

## 10. Metadata Quorum High Watermark and Lag

Each controller voter maintains a local log end offset. The controller leader replicates metadata records to followers; the metadata high watermark is the boundary confirmed committed by the quorum.

Common fields in `describe --status`:

| Field | Meaning |
|---|---|
| `LeaderId` | Node ID of the current controller leader |
| `LeaderEpoch` | Leader epoch, incremented across leader elections |
| `HighWatermark` | Committed metadata log offset in the quorum |
| `MaxFollowerLag` | Largest offset lag between followers and the leader |
| `MaxFollowerLagTimeMs` | Largest follower lag time as measured by the quorum |
| `CurrentVoters` | List of current controller voters |
| `CurrentObservers` | List of current observers |

The metadata log `HighWatermark` is not the high watermark of topic `orders.events`. It reflects metadata records committed within the quorum.

If follower lag grows while the leader still holds majority and commits metadata, the cluster may continue operating, though additional fault-tolerance headroom decreases. If majority is lost, the controller cannot commit new metadata; administrative actions such as creating topics, altering partition assignments, or updating ACLs may fail or hang.

## 11. Inspecting Quorum with `kafka-metadata-quorum.sh`

View quorum status:

```bash
kafka-metadata-quorum.sh --bootstrap-server broker-1:9092 describe --status
```

Illustrative output:

```text
ClusterId:              MkU3OEVBNTcwNTJENDM2Qk
LeaderId:               100
LeaderEpoch:            42
HighWatermark:          187650
MaxFollowerLag:         0
MaxFollowerLagTimeMs:   0
CurrentVoters:          [100, 101, 102]
CurrentObservers:       []
```

View replication status per voter:

```bash
kafka-metadata-quorum.sh --bootstrap-server broker-1:9092 describe --replication
```

The replication command reports log end offset, lag, last fetch timestamp, and last caught-up timestamp depending on version. It helps identify which node is falling behind the leader.

If cluster listeners require TLS/SASL, pass client properties via the `--command-config` option supported by your script/version. Use a reachable broker endpoint and cross-check node IDs in the output against cluster inventory.

### Reading Output in Order

1. Is `LeaderId` valid and stable?
2. Does `CurrentVoters` match the expected number of voters?
3. Is a majority of voters active?
4. Does `HighWatermark` keep advancing when metadata changes occur?
5. Are `MaxFollowerLag` and `MaxFollowerLagTimeMs` climbing continuously?
6. In `describe --replication`, which voter shows a stale fetch timestamp or stalled log end offset?

A single zero-lag reading does not prove quorum stability. Observe across multiple scrapes and during metadata changes to spot trends.

## 12. Controller Voters and Observers

Voters participate in leader elections and majority commits. Observers receive the metadata log without voting. Observers can be helpful in certain scaling or migration topologies, but they do not increase majority and cannot substitute for failed voters.

In a three-voter cluster:

- One voter down: two voters remain, majority holds.
- Two voters down: only one voter remains, majority is lost; metadata commits halt.
- Adding two observers does not restore majority if two voters are down.

Do not alter quorum membership by manually editing voter lists or deleting controller metadata directories. Follow the quorum management procedure supported by your Kafka version, ensure current majority exists, and verify state after each step.

## 13. Controller Elections and Signs of Instability

The controller leader can change when the current leader stops, disconnects, or is deemed unavailable by the quorum. A single election during planned maintenance is not necessarily an incident; repeated elections can indicate:

- Network partitions or packet loss between controller nodes.
- Controller JVM pauses/GC or CPU saturation.
- Slow or full metadata log disk.
- Heartbeat/replication timeouts mismatched to actual network latency.
- A voter repeatedly restarting or being fenced.
- Clock skew or unstable network infrastructure.

Indicators to track include election latency, commit latency, leader change count, current leader/epoch, voter count, follower lag, and controller request latency.

If leader elections occur frequently, do not merely raise timeouts. First inspect network, disk, CPU, GC, and controller logs to find the root cause.

## 14. JMX Metrics for KRaft Quorum

Kafka exposes Raft metrics under the `raft-metrics` JMX domain/group (exact object/metric format depends on version and exporter). Common metrics:

| Metric | Meaning | Signs to Watch |
|---|---|---|
| `current-leader` | Current leader node ID | `-1`/no leader or changing continuously |
| `current-epoch` | Current Raft epoch | Increments on new leader elections; continuous increases indicate churn |
| `high-watermark` | Metadata log commit offset | Stalling during metadata writes requires investigation |
| `log-end-offset` | Node's local log end offset | Divergence from leader indicates follower lag |
| `commit-latency-avg` | Average commit latency | Sustained increase indicates slow quorum/disk/network |
| `commit-latency-max` | Max commit latency | Large spikes can slow admin operations |
| `election-latency-avg` | Average leader election latency | Increases or repeated elections require investigation |
| `election-latency-max` | Max leader election latency | Spikes can prolong leaderless periods |
| `number-of-voters` | Voter count observed by the node | Compare against expected quorum membership |
| `number-of-observers` | Observer count observed by the node | Do not add into majority |

Metric names may appear in camelCase, kebab-case, or different JMX attributes through exporters. Some metrics exist only in newer versions. Use actual JMX MBeans from your Kafka release and tested dashboards instead of copying names verbatim from another cluster.

### Additional Controller Metrics

You can also monitor controller metrics such as `ActiveControllerCount`, `FencedBrokerCount`, `TimedOutBrokerHeartbeatCount`, `MetadataErrorCount`, `GlobalTopicCount`, and `GlobalPartitionCount` if supported by your version. `ActiveControllerCount` must be interpreted per broker/node: in a healthy cluster there should be one active controller leader. Missing node scrapes can skew aggregations, so verify coverage before alerting.

## 15. Have Brokers Applied the New Metadata?

A controller quorum committing metadata does not mean every broker has applied that metadata immediately. Brokers receive metadata deltas/snapshots and update their local metadata image. If a broker processes metadata slowly, it may respond slowly to new topics, new partitions, ACLs, or configuration changes even after the quorum has committed successfully.

For example:

1. Admin creates topic `orders.archive`.
2. Controller quorum commits the metadata record.
3. Broker A receives and applies the new metadata.
4. Broker B experiences a GC pause or heavy load and applies metadata slowly.
5. Requests hitting Broker B may see stale metadata briefly or experience delays.

This is **metadata apply lag**, distinct from controller voter replication lag.

### Monitoring the Metadata Loader

Depending on Kafka version, brokers expose metrics related to MetadataLoader/metadata image such as:

- Last applied metadata record offset/timestamp.
- Metadata load/apply latency.
- Metadata load error count.
- Metadata image age or time since last application.

Specific JMX MBean names vary across releases. When building dashboards, verify metrics on live brokers and compare last applied offset/timestamp against metadata quorum high watermark/commit progress. If a broker continually lags behind while the controller quorum commits normally, inspect broker logs, GC, CPU, network, and metadata load errors.

Do not directly access or modify internal metadata images to "push" a broker to catch up. Use official broker restart/recovery runbooks once you confirm the metadata loader is stuck and understand the impact on partition leadership.

## 16. Metadata Log and Snapshots

KRaft stores metadata in the metadata log; controllers generate snapshots to shorten recovery time instead of replaying the entire log from the beginning. Snapshots are metadata recovery checkpoints, not a backup substitute for a quorum or cluster backup strategy.

Principles:

- Keep controller storage durable with ample capacity.
- Monitor disk usage, log segment/snapshot activity, and startup/recovery times.
- Never delete metadata directories or snapshot files to resolve routine errors.
- Never run `kafka-storage.sh format` on a controller holding existing metadata without an approved recovery/cluster bootstrap procedure.
- When replacing a controller, follow the membership and metadata directory ID procedure of the running version.

The metadata log is the cluster's control-plane data. Losing metadata can prevent the cluster from restoring accurate broker/topic/partition/ACL state. Protecting controller storage and operational procedures is as critical as protecting topic data.

## 17. Observing Metadata Changes and the Admin API

Operations such as creating topics, increasing partitions, altering configs, changing ACLs, or changing broker registrations produce metadata changes. You can use `AdminClient` to verify resource state afterward:

```java
try (Admin admin = Admin.create(adminProperties)) {
    DescribeClusterResult cluster = admin.describeCluster();
    System.out.println("Cluster ID: " + cluster.clusterId().get());
    System.out.println("Controller: " + cluster.controller().get());

    TopicDescription topic = admin.describeTopics(
            List.of("orders.events"))
            .topicNameValues()
            .get("orders.events")
            .get();

    System.out.println(topic);
}
```

The Admin API confirms brokers are serving metadata to clients. It does not replace `kafka-metadata-quorum describe`, because the Admin API does not expose full voter replication lag/high watermark of the metadata log.

When an Admin API call times out, do not immediately retry non-idempotent or wide-impact operations. Check whether the resource was already created/changed, verify quorum health, and then decide whether to retry.

## 18. Combining Data-Plane and Control-Plane Dashboards

A useful dashboard should include three panel groups:

### Data-Plane Panels

- Under-replicated partitions by broker and cluster.
- Offline partitions.
- ISR shrink/expand rate.
- Replica fetcher max lag/fetch rate.
- Bytes in/out, produce/fetch request latency.
- Disk latency, disk utilization, and network throughput.

### Controller Quorum Panels

- Current leader and leader epoch.
- Current voters/observers and reachable voter count.
- Metadata high watermark and log end offset per voter.
- Max follower lag/lag time.
- Commit latency and election latency.
- Controller CPU, heap/GC, disk, and network.

### Broker Metadata Panels

- Last applied metadata offset/timestamp on each broker.
- Metadata load/apply latency and error count.
- Broker registration/fencing state.
- Admin API latency/failures for topic creation, config changes, and ACLs.
- Broker logs showing metadata load errors or stale metadata warnings.

Break dashboards down by cluster, broker/node ID, topic, and partition. Avoid high-cardinality labels like offset, record key, or request ID. For partition-level metrics, use drill-down dashboards rather than putting every partition onto a single aggregate chart.

## 19. Designing Meaningful Alerts

Alerts should be based on impact and persistence, not isolated samples.

| Alert | Reference Condition | Severity |
|---|---|---|
| Offline partition | `OfflinePartitionsCount > 0` sustained or unexpected | Critical |
| Under-replicated partition | `UnderReplicatedPartitions > 0` continuously across multiple scrape cycles | Warning/Critical depending on count and duration |
| ISR shrink burst | ISR shrink rate spikes across multiple partitions | Warning |
| ISR below min ISR | Partition ISR below `min.insync.replicas` and produces fail | Critical for important write workloads |
| Controller leader missing | No quorum leader | Critical |
| Quorum lost majority | Reachable voters below majority | Critical |
| Controller follower lag | Lag/lag time climbs continuously and follower fails to catch up | Warning; Critical if threatening majority margin |
| Election churn | Leader epoch/election rate rises abnormally | Warning/Critical depending on leaderless duration |
| Metadata commit latency | Commit latency breaches SLO for several minutes | Warning |
| Broker metadata apply lag | Last applied offset/timestamp trails far behind commit progress | Warning/Critical if broker serves stale/slow requests |
| Metadata load errors | Error count rises or broker fails to apply new metadata | Critical when affecting broker |

Specific thresholds should come from cluster baselines. For instance, under-replicated partitions for a few seconds during a rolling restart may be acceptable; lasting several minutes outside a maintenance window warrants an alert. For the controller quorum, losing majority requires immediate alerting because metadata writes are impacted.

### Avoiding False Alerts

- Attach maintenance windows during planned rolling restarts or reassignments.
- Check JMX exporter coverage before treating missing metrics as 0.
- Use `for` durations for transient lag, but never delay quorum-loss alerts.
- Alert on affected partition count and percentage, not solely a cluster-wide sum.
- Separate data-plane and control-plane alerts so the right team responds.

## 20. Runbook: Rising Data Replica Lag

When `UnderReplicatedPartitions` or follower lag rises:

1. Identify affected topics/partitions/leaders/followers via `kafka-topics --describe`.
2. Inspect ISR shrink/expand and replica fetcher lag on the relevant brokers.
3. Check whether the follower broker is alive, disk has free space, and log directories have no errors.
4. Compare produce bytes/sec with follower fetch throughput.
5. Check network between leader and follower, packet loss, and request latency.
6. Check disk I/O, CPU, GC, and request handler queues on both brokers.
7. If a reassignment is running, check throttles and progress with `--verify`.
8. Determine whether ISR still meets `min.insync.replicas`; watch produce errors.
9. Fix the bottleneck, then observe ISR expanding and lag dropping.
10. Change replication throttles or partition assignments only with a plan and impact measurement.

Never delete replica logs or lower replication factor merely to make under-replicated metrics vanish. Preserve data copies per durability requirements.

## 21. Runbook: Controller Quorum Lag or Majority Loss

When `describe --status` shows rising follower lag, frequent leader changes, or loss of majority:

1. Run `kafka-metadata-quorum.sh describe --status` from a reachable broker/controller.
2. Run `describe --replication` to identify which voter is lagging, not fetching, or unreachable.
3. Compare `CurrentVoters` against expected quorum membership; do not count observers toward majority.
4. Check controller processes, node IDs, metadata directories, disk space, and controller logs.
5. Check network latency/packet loss among all controller voters.
6. Check CPU, JVM GC pauses, disk fsync latency, and clock synchronization.
7. If majority holds, prioritize recovering failed follower voters one node at a time and verify catch-up.
8. If majority is lost, halt config changes or storage formatting; gather state and follow official disaster recovery procedures for your exact Kafka version.
9. Once quorum stabilizes, verify leader/epoch/high watermark and test a safe metadata operation within permitted procedures/environments.
10. Check broker metadata apply lag to ensure brokers have received new metadata.

**Never restart all controllers simultaneously.** Do not delete `__cluster_metadata` or metadata directories, do not reformat controller storage, and do not arbitrarily add/remove voters by editing config files during a quorum incident. Such actions can destroy metadata recoverability.

## 22. Runbook: Healthy Quorum but Stale Broker Metadata

If the controller quorum has majority and high watermark advances normally, yet a broker does not see a new topic/ACL/config:

1. Compare metadata apply offset/timestamp between that broker and quorum commit progress.
2. Check broker logs for metadata loader, metadata image update, or load errors.
3. Check the broker's CPU, GC pauses, disk, and network.
4. Verify broker registration/fencing state and connectivity to the controller.
5. Check whether Admin API requests are being routed to the stale broker.
6. Fix the root cause and watch metadata apply progress catch up.
7. If a broker restart is needed, execute a rolling procedure and verify partition leadership/ISR before and after.

Do not modify the controller quorum when only one broker applies metadata slowly; treat the broker metadata loader layer directly.

## 23. Common Mistakes When Reading Metrics

| Misconception | Reality to Verify |
|---|---|
| `UnderReplicatedPartitions=0` means controllers are healthy | Reflects only data partition replication; check KRaft quorum separately |
| Metadata `HighWatermark=0` means the cluster lost data | Check newly initialized cluster, metric scrape, and actual log offsets; do not conclude from one sample |
| Follower lag of 1,000 offsets is always severe | Convert using produce rate, lag duration, ISR, and workload SLA |
| Having 3 controller processes means majority exists | Verify they are current voters, reachable, and part of the same quorum |
| Observers can substitute for voters | Observers do not vote and do not count toward majority |
| A healthy controller quorum leader means all brokers have new metadata | Broker metadata application can still lag |
| An ISR shrink always means data loss | Replicas can be removed from ISR to protect consistency; inspect HW, min ISR, and replica recovery |
| `acks=all` waits for every replica in the replication factor | `acks=all` waits for replicas currently in the ISR; `min.insync.replicas` sets the minimum threshold |
| Restarting all controllers synchronizes metadata | Can break majority and halt metadata commits |

## 24. Production Checklist

**Data replication:**

- Replication factor and `min.insync.replicas` match durability requirements.
- Critical producers use `acks=all` when ISR acknowledgment is required.
- Monitor `UnderReplicatedPartitions`, `OfflinePartitionsCount`, and ISR shrink/expand.
- Monitor follower lag/fetch rate, produce/fetch latency, and network/disk.
- Inspect leader/replica distribution and partition skew.
- Maintain reassignment/throttling and replica recovery runbooks.

**KRaft controller quorum:**

- Voter count and majority match failure domains.
- Monitor leader ID/epoch, current voters/observers, metadata high watermark, and follower lag.
- Monitor commit/election latency and controller process health.
- Keep controller storage durable, adequately sized, and backed by proper backup/recovery procedures.
- Do not count observers toward majority.
- Never format/delete metadata directories during routine troubleshooting.

**Broker metadata application:**

- Track last applied metadata offset/timestamp and load errors if exposed by version.
- Compare broker progress against metadata quorum commit progress.
- Monitor GC, CPU, disk, network, and broker registration/fencing.
- Check Admin API and broker logs when new metadata does not appear uniformly.

**Alerting and operations:**

- Separate data-plane, controller quorum, and metadata apply alerts.
- Set thresholds based on baselines/SLOs and sustained duration.
- Exclude planned maintenance windows.
- Test runbooks for follower loss, single voter loss, leader election, and broker metadata lag in staging.
- Record cluster ID, node ID, version, and CLI outputs during investigations.

## 25. Key Takeaways

Data replication is how followers copy topic-partition records from the leader; monitor LEO, HW, ISR, under-replicated partitions, and replica fetcher lag. `acks=all` acknowledges against the current ISR; `min.insync.replicas` sets the minimum ISR required to accept writes.

In KRaft, controller voters replicate the metadata log via Raft. A voter majority is required to commit metadata; observers do not count toward majority. Use `kafka-metadata-quorum.sh describe --status` and `describe --replication` to inspect leader, epoch, high watermark, and per-voter lag. A healthy controller quorum still does not guarantee every broker has applied new metadata: monitor metadata loader/apply progress separately.

When investigating, determine whether the fault lies in data replicas, the controller quorum, or broker metadata application before acting. Never restart all controllers simultaneously, never delete metadata logs/directories, and never format storage to clear lag. Dashboards and alerts should separate these three layers, combining CLI, JMX, logs, disk/network metrics, and controlled runbooks.

## References

- [Apache Kafka – Monitoring](https://kafka.apache.org/documentation/#monitoring)
- [Apache Kafka – KRaft](https://kafka.apache.org/documentation/#kraft)
- [Apache Kafka – Operations](https://kafka.apache.org/documentation/#operations)
- [Apache Kafka – Replication](https://kafka.apache.org/documentation/#replication)
- [Apache Kafka – Broker Configs](https://kafka.apache.org/documentation/#brokerconfigs)
- [Apache Kafka – `kafka-metadata-quorum.sh` tool](https://kafka.apache.org/documentation/#kraft_monitoring)
