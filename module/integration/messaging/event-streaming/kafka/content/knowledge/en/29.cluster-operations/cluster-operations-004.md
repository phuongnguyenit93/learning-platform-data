# Partition Reassignment, Throttling, and Progress Tracking

Partition reassignment is the process of changing which brokers store the replicas of a topic-partition. Administrators commonly use it when adding new brokers, removing old brokers, balancing disk usage, moving replicas across racks, or changing replication factors. Kafka must copy data to destination replicas, let new replicas catch up with the leader, and only then finalize removal of old replicas. Meanwhile, replication traffic can compete for network, disk I/O, and CPU with application produce/fetch traffic.

Therefore, a reassignment requires planning, appropriate replication rate limits, and per-partition progress tracking. This article covers creating and reviewing a reassignment plan, executing it with the Kafka CLI, adjusting throttles, monitoring ISR/replica lag, handling slow or failed reassignments, and verifying the cluster afterward.

## 1. What Problems Does Partition Reassignment Solve?

Each topic-partition has a set of replicas assigned to brokers. Reassignment changes the set of brokers holding replicas for that partition.

Common scenarios:

- **Adding brokers:** distribute a portion of replicas from existing brokers to new brokers to increase capacity and reduce load.
- **Removing brokers:** move replicas off a broker slated for maintenance, replacement, or decommissioning.
- **Disk balancing:** move replicas off a broker with a nearly full disk to brokers with free space.
- **Leader/traffic balancing:** adjust replica assignments to better distribute leadership and network load.
- **Changing replication factor:** add or remove replicas to alter durability/storage footprint.
- **Rack awareness:** place replicas across distinct racks/failure domains to reduce the risk of losing multiple copies simultaneously.
- **Moving log directories:** move replicas between disks on the same broker; this is intra-broker replica movement, distinct from moving replicas between brokers.

Reassignment does not increase a topic's partition count. It changes where replicas are stored and can change the replication factor if the target replica list has a different number of brokers than the current list.

## 2. How Does Reassignment Work?

Suppose a partition has replicas on brokers 1, 2, and 3, and we need to move the replica from broker 3 to broker 4.

```mermaid
flowchart TD
    A[Current assignment: 1, 2, 3] --> B[Create reassignment plan: 1, 2, 4]
    B --> C[Broker 4 creates target replica]
    C --> D[Replica fetches data from leader]
    D --> E{Target replica caught up?}
    E -->|No| D
    E -->|Yes| F[Target replica joins ISR]
    F --> G[Old replica on broker 3 is removed]
    G --> H[Verify final assignment and ISR]
```

Conceptually:

1. The controller receives the reassignment plan and updates the partition assignment state.
2. The destination broker creates the replica and starts fetching data from the leader or an eligible source replica.
3. The destination replica copies the log and continues catching up with newly produced records.
4. Once sufficiently synchronized, the destination replica can join the ISR.
5. Kafka finalizes the assignment change and removes old replicas no longer in the target list.
6. The administrator verifies the assignment, ISR, leader, and reassignment status.

During movement, a partition can generate significant extra replication traffic. Reassignment is not an instant file copy; it takes time proportional to the data to be copied, replication throughput, and broker load.

## 3. Distinguishing Inter-Broker and Intra-Broker Reassignment

| Type | Moves from where to where | Example | Relevant throttle |
|---|---|---|---|
| Inter-broker reassignment | Replica from one broker to another | Broker 3 to broker 4 | `--throttle` |
| Intra-broker log-dir reassignment | Replica on the same broker to a different log directory | `/data1` to `/data2` on broker 2 | `--replica-alter-log-dirs-throttle` |

Inter-broker reassignment creates network traffic between brokers and usually impacts both network and disk on source and destination. Intra-broker movement mainly creates disk reads/writes on the same machine; it can still impact latency for partitions serving clients.

Do not confuse the two throttles. When moving replicas between brokers, check the replication throttle. When moving replicas only between disks on the same broker, check the log-dir throttle and device IOPS capacity.

## 4. Preparing Before Creating a Plan

Before running a reassignment, gather cluster state and define the scope of changes.

### Inspecting current brokers and partitions

```bash
kafka-broker-api-versions.sh --bootstrap-server kafka-1:9092

kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic orders.events
```

Check:

- Active broker IDs and which brokers will be added or removed.
- Leader, replicas, and ISR of each partition.
- Any partitions already under-replicated or offline.
- Any brokers with high disk/network/CPU utilization.
- Topic replication factor and `min.insync.replicas`.
- Rack/failure-domain of each broker if the cluster uses rack awareness.
- Available disk space after accounting for retention and growth.

Do not start a large move while the cluster has offline partitions, continuous ISR shrinks, or saturated source/destination brokers. Stabilize the cluster first, unless reassignment itself is an emergency measure to evacuate a failing broker under an approved recovery runbook.

### Estimating size and duration

If a total of `D` bytes must be copied and sustainable replication throughput is `R` bytes/s, the ideal minimum time is:

\[
T_{min} = \frac{D}{R}
\]

For example, moving 600 GiB at 30 MiB/s replication throughput:

\[
T_{min} \approx \frac{600 \times 1024}{30}
             = 20{,}480\text{ seconds}
             \approx 5.7\text{ hours}
\]

Actual duration is usually longer because replicas must also keep up with new data, throttles are shared, multiple partitions contend for I/O, and broker load and network overhead apply. Use this calculation for rough maintenance window sizing, not as a guaranteed ETA.

## 5. Creating the List of Topics to Move

The Kafka CLI uses a JSON file to specify topics in reassignment scope. Example `topics-to-move.json`:

```json
{
  "version": 1,
  "topics": [
    { "topic": "orders.events" },
    { "topic": "payments.events" }
  ]
}
```

This file specifies which topics to consider, not the final target partition list. The broker list is passed separately in the generate command.

Start with a clearly scoped set of topics/partitions. Avoid placing the entire cluster into one giant move without evaluating total bytes to copy and the impact on production traffic.

## 6. Generating a Reassignment Plan

Suppose the cluster has broker IDs 1, 2, 3, 4 and you want Kafka to propose an assignment for the topics in the JSON file:

```bash
kafka-reassign-partitions.sh --bootstrap-server kafka-1:9092 \
  --topics-to-move-json-file topics-to-move.json \
  --broker-list "1,2,3,4" \
  --generate
```

The generate command prints both the current assignment and the proposed assignment. Save the proposed JSON section into a separate file, such as `reassignment.json`, after reviewing it. Do not pass the raw text output containing both sections directly into `--execute`; the execute file must be valid reassignment JSON.

Example reassignment JSON structure:

```json
{
  "version": 1,
  "partitions": [
    {
      "topic": "orders.events",
      "partition": 0,
      "replicas": [1, 2, 4]
    },
    {
      "topic": "orders.events",
      "partition": 1,
      "replicas": [2, 3, 4]
    }
  ]
}
```

The `replicas` array is the list of target brokers. Broker order in the list is significant: the first replica is the preferred replica for the partition. Check that broker IDs exist, replication factor matches expectations, and rack distribution is sound before executing.

### Do not assume generated assignments are optimal

A generated plan is a starting point. Before executing, review:

- Replica count per broker after the move.
- Expected total replica storage per broker.
- Expected leader partition count per broker.
- Whether replicas of the same partition reside on independent brokers/racks.
- Whether new brokers have sufficient disk/network headroom.
- Whether too many hot partitions are concentrated on the same broker.
- Whether replica lists unintentionally change the replication factor.

If the goal is decommissioning a broker, confirm that broker no longer appears in any target replica assignment. If the goal is adding a broker, confirm the new broker actually receives enough replicas to offload work rather than merely being listed as eligible.

## 7. Manually Reviewing Assignment JSON

A partition entry typically looks like:

```json
{
  "topic": "orders.events",
  "partition": 7,
  "replicas": [4, 2, 1]
}
```

Meaning:

- `topic`: topic name.
- `partition`: partition ID.
- `replicas`: broker IDs in replica assignment order.

Some versions/reassignment types also support `log_dirs` to specify target log directories per replica:

```json
{
  "topic": "orders.events",
  "partition": 7,
  "replicas": [4, 2, 1],
  "log_dirs": ["/data/kafka-a", "any", "any"]
}
```

`log_dirs` must have the same number of elements as `replicas`. The value `any` lets Kafka choose an appropriate log directory. Paths must exist and be validly configured on the corresponding broker; do not copy one broker's path to another if disk layouts differ.

Never include the same partition multiple times in one plan. Check JSON syntax, broker IDs, partition IDs, and replica lists before executing.

## 8. Executing Reassignment

After reviewing `reassignment.json`, run:

```bash
kafka-reassign-partitions.sh --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --execute
```

This command tells Kafka to start moving replicas according to the file's assignment. It modifies cluster state; run it only after reviewing capacity, failure domains, replication factors, and maintenance impact.

For clusters requiring authentication, pass client properties via `--command-config admin.properties` if supported by the script/version. The principal running the command needs appropriate topic/partition administrative permissions.

### Executing in small batches

Rather than moving thousands of partitions simultaneously, split into batches:

1. Move a small, representative set of partitions.
2. Monitor replication rate, ISR, broker load, and client latency.
3. Adjust the throttle if necessary.
4. Start the next batch only after the previous batch finishes and the cluster is stable.

This reduces blast radius and helps predict real throughput before expanding scope.

## 9. What Is Throttling?

Throttling limits the rate of replication traffic used by reassignment. Its purpose is to prevent data copying from saturating broker network and disk bandwidth and increasing latency for production producers/consumers.

Example limiting replication throughput to 20 MiB/s:

```bash
kafka-reassign-partitions.sh --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --throttle 20971520 \
  --execute
```

Throttle values are in bytes per second. 20 MiB/s equals `20 * 1024 * 1024` bytes/s.

Low throttle:

- Reduces network/disk contention with client traffic.
- Lengthens reassignment duration.
- Can prevent new replicas from catching up if replication rate is slower than incoming write rate.

High throttle:

- Shortens copy duration.
- Increases network/disk/CPU pressure on source and destination brokers.
- Can raise produce/fetch latency, cause ISR shrinks, or saturate broker request queues.

There is no universal throttle rate for all clusters. Start cautiously, measure impact, and adjust according to application SLOs.

## 10. Where Are Throttles Applied?

Kafka uses broker- and topic-level replication throttle configurations to cap reassignment-related replication traffic. Common configs:

| Config | Scope | Meaning |
|---|---|---|
| `leader.replication.throttled.rate` | Broker | Caps replica fetch rate from the leader broker's perspective |
| `follower.replication.throttled.rate` | Broker | Caps replication rate from the follower broker's perspective |
| `leader.replication.throttled.replicas` | Topic | Specifies replicas/partitions throttled on the leader side |
| `follower.replication.throttled.replicas` | Topic | Specifies replicas/partitions throttled on the follower side |

The CLI `--throttle` option sets the relevant configurations for the specified reassignment. This limits replica movement without manually editing individual broker/topic configs.

### Inspecting current throttles

Check dynamic broker configs:

```bash
kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type brokers --entity-name 1 \
  --describe --all
```

Check topic configs:

```bash
kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name orders.events \
  --describe --all
```

Displayed config names may include dynamic overrides and defaults depending on Kafka version. Record pre-reassignment values so you can distinguish configs created by the move.

## 11. Adjusting Throttles While Reassignment Is Running

If the cluster has headroom and reassignment is too slow, you can increase the throttle by re-running the reassignment command with the same assignment JSON and new throttle as supported by your Kafka CLI version. If production latency rises, lower the throttle to yield resources to client traffic.

Illustrative example raising the limit to 40 MiB/s:

```bash
kafka-reassign-partitions.sh --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --throttle 41943040 \
  --execute
```

Verify the CLI reports updating the existing reassignment/throttle rather than starting an unintended reassignment. Do not alter the JSON mid-flight while a reassignment is active without understanding `--additional`/tool-version semantics.

If you lower the throttle, replicas may catch up more slowly. If replication rate drops below sustained incoming produce rate, replicas may never catch up. In that case, raise the throttle during a maintenance window, reduce write load as planned, or narrow the migration scope.

## 12. Throttling Intra-Broker Log Directory Movement

When moving replicas between log directories on the same broker, use the corresponding CLI's `--replica-alter-log-dirs-throttle` option:

```bash
kafka-reassign-partitions.sh --bootstrap-server kafka-1:9092 \
  --reassignment-json-file log-dir-reassignment.json \
  --replica-alter-log-dirs-throttle 10485760 \
  --execute
```

This example sets a 10 MiB/s limit for log directory movement. This throttle is specific to `replica alter log dirs`; do not confuse it with the inter-broker `--throttle`.

Intra-broker movement can still affect disk latency because the broker reads from the source log and writes to the destination log. Monitor disk utilization, I/O wait, request latency, and free space per mount point.

## 13. Monitoring Progress with `--list` and `--verify`

List active reassignments:

```bash
kafka-reassign-partitions.sh --bootstrap-server kafka-1:9092 --list
```

Verify the status of a plan:

```bash
kafka-reassign-partitions.sh --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --verify
```

`--verify` indicates which partitions have finished and which are still in progress. Some versions also display active throttle information or related status. Use the CLI output as the source of reassignment state, then cross-check with ISR and broker metrics.

Do not infer progress solely because the destination broker appears in `Replicas`. The replica may be declared in the assignment while still copying and catching up to the leader.

### Polling verify periodically

During a long migration, run `--list` and `--verify` at reasonable intervals, such as every 1–5 minutes. Avoid polling every second, as it does not speed up replication and only adds administrative load.

Save timestamped outputs to track which partitions are advancing, which are stalled, and when reassignment finishes.

## 14. Monitoring Leaders, Replicas, and ISR

Inspect topics during reassignment:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic orders.events
```

Cross-check:

- `Replicas`: list of brokers in the current assignment.
- `Isr`: currently synchronized replicas.
- `Leader`: broker serving produces and reads per configuration.
- Replication factor: desired replica count in the final assignment.

During movement, ISR can change as target replicas catch up or old replicas are removed. Crucially, partitions must not lose their leaders, and ISR must continue satisfying the workload's durability requirements.

If ISR drops below `min.insync.replicas`, producers using `acks=all` may receive `NotEnoughReplicas` or `NotEnoughReplicasAfterAppend` errors. This signals a need to prioritize replica/cluster stability and re-evaluate throttle/load.

## 15. JMX Metrics to Monitor

Metric names and MBeans may vary slightly across Kafka releases and exporters. Verify the metric catalog for your running brokers.

| Metric / metric group | Meaning | Use during reassignment |
|---|---|---|
| `UnderReplicatedPartitions` | Number of partitions with ISR smaller than replication factor | Alert if increasing or prolonged |
| `OfflinePartitionsCount` | Number of partitions without an available leader | Critical; reassignment must never raise this metric |
| `IsrShrinksPerSec` | Rate of ISR contraction | Detect lagging followers or unstable brokers |
| `IsrExpandsPerSec` | Rate of ISR expansion | Indicates replicas catching up and rejoining ISR |
| Replica fetcher `MaxLag` | Maximum lag of replica fetchers | Track whether target replicas are catching up to leaders |
| Replication bytes in/out | Replication throughput | Compare against throttle and network capacity |
| `BytesInPerSec` / `BytesOutPerSec` | Client/broker traffic | Detect contention with production traffic |
| Request handler/network processor idle | Broker request-processing idle ratio | Detect broker saturation |
| Disk utilization/latency | Disk read/write pressure | Detect bottlenecks on source/destination brokers |

View metrics per broker and per topic/partition if your exporter supports it. Cluster averages can hide a congested destination broker or a single large partition making no progress.

## 16. Monitoring Disk Usage and Log Directories

Reassignment may require destination brokers to allocate space for new replicas before old replicas are removed. During certain phases, total disk usage can temporarily increase.

Inspect log directories:

```bash
kafka-log-dirs.sh --bootstrap-server kafka-1:9092 \
  --describe --broker-list 1,2,3,4
```

Monitor:

- Usage of each log directory and free disk percentage.
- Replica sizes on source and destination brokers.
- Offline log directories or I/O errors.
- Disk read/write throughput and latency.
- Data growth while reassignment is running.

Do not check only total broker disk capacity. If a broker uses multiple mount points, one log directory can fill up even though free space remains on another mount.

## 17. Preferred Replica and Leader Balance After Reassignment

Broker order in `replicas` determines the preferred replica. However, reassignment completion does not mean every partition's leader is immediately on its preferred replica. If the current leader remains valid, it may continue leading until a preferred leader election or another leadership change event.

Inspect leader distribution after reassignment:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic orders.events
```

If leaders need to move back to preferred replicas, run a preferred replica election using tools/APIs appropriate for your Kafka version and reviewed scope. Do not run mass elections while reassignments are still active or the cluster is under-replicated.

Replica placement and leader placement are two distinct goals:

- Replica placement determines which brokers store copies of data.
- Leader placement determines which brokers receive produce requests and serve leader traffic.

An assignment with evenly balanced replicas can still have skewed leadership that creates network/CPU hotspots.

## 18. Reassignment That Changes Replication Factor

A partition's replication factor equals the number of brokers in the final replica list.

Example:

```json
{
  "version": 1,
  "partitions": [
    {
      "topic": "orders.events",
      "partition": 0,
      "replicas": [1, 2, 4, 5]
    }
  ]
}
```

If the partition previously had three replicas and the new assignment lists four brokers, the replication factor increases from 3 to 4. This increases storage and replication traffic; ensure sufficient disk/network capacity and review `min.insync.replicas`.

Conversely, reducing from 3 replicas to 2 reduces redundancy. Do this only when durability policy permits, broker/rack placement still satisfies failure requirements, and the impact of losing an additional broker has been evaluated.

Do not alter the replication factor outside the original reassignment objective. If you only intend to relocate replicas, keep the same number of brokers in the `replicas` array.

## 19. Rack Awareness and Failure Domains

If brokers configure `broker.rack`, Kafka can use rack-aware replica assignment to spread replicas across racks. Manual reassignments should preserve this principle.

For example, three replicas should sit in three independent racks:

```text
Partition 0
  Replica 1 -> broker 1 -> rack-a
  Replica 2 -> broker 4 -> rack-b
  Replica 3 -> broker 7 -> rack-c
```

Placing two replicas of the same partition in the same rack allows a single rack failure to take out multiple copies at once even when the replication factor remains 3.

When reviewing a plan, check the rack of each target broker rather than looking at replica count alone. For clusters with fewer racks than RF, clearly evaluate the actual failure domain and accept any residual risk.

## 20. Slow or Stalled Reassignments

A reassignment may stall if destination replicas cannot fetch, disks are slow, the network is congested, the throttle is too low, or brokers are under heavy load.

Investigation workflow:

1. Run `--list` and `--verify` to confirm the reassignment is still active.
2. Identify which partitions/target replicas are not progressing.
3. Check leader, ISR, and replica assignment via `kafka-topics --describe`.
4. Verify source/destination brokers are alive, log directories are online, and disk space remains.
5. Check replica fetcher lag/rate and replication bytes.
6. Check whether the current throttle is lower than the incoming produce rate.
7. Check network, disk I/O, CPU, GC, and request queues.
8. If the cluster has headroom, raise the throttle incrementally; if production is impacted, lower the throttle or pause per runbook.
9. Confirm ISR expands and destination replicas catch up.

If destination replicas make no progress even with a high throttle, look for root errors such as network partitions, disk errors, broker fencing, log directory failures, or replica fetcher exceptions. Do not keep raising the throttle when the real bottleneck is disk or network.

## 21. Canceling a Reassignment When Needed

Some Kafka CLI versions support `--cancel` to abort an active reassignment:

```bash
kafka-reassign-partitions.sh --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --cancel
```

Cancellation behavior and support conditions depend on the Kafka version and reassignment state. Canceling does not necessarily return the cluster immediately to its original state; replicas already created or assignments already updated may take time to clean up or stabilize.

Before canceling:

- Identify the exact active reassignment JSON/partitions.
- Check whether other reassignments are running on the same partitions.
- Assess which replicas are currently leader/ISR.
- Verify your CLI version supports `--cancel` and understand its output.
- After canceling, run `--list`, `--verify`, and `kafka-topics --describe` to confirm state.

Do not use cancel as a substitute for throttling. If you only need to slow down traffic, adjusting the throttle appropriately is usually less disruptive.

## 22. Throttle Cleanup After Completion

Once reassignment finishes, temporary throttles created by the CLI for that reassignment are typically removed during verify/cleanup depending on Kafka version behavior. However, always inspect broker/topic configs after finishing:

```bash
kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type brokers --entity-name 1 \
  --describe --all

kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name orders.events \
  --describe --all
```

If throttle configs created by the reassignment remain, verify the exact override and ownership before deleting them. Do not delete throttle values currently used by another active reassignment or set intentionally as a broker operational policy.

After cleanup, verify replication throughput returns to baseline and no unintended throttle slows future replica recovery.

## 23. Verifying Reassignment Completion

A reassignment should be considered complete only when all of these checks pass:

1. `--verify` reports all partitions in the plan completed.
2. `--list` no longer shows the corresponding reassignment active.
3. Each partition's `Replicas` matches the target assignment.
4. ISR has enough replicas per replication factor and policy.
5. Every partition has a valid leader, with zero offline partitions.
6. Under-replicated partitions return to baseline/0 aside from known exceptions.
7. Disk usage and replica distribution across source/destination brokers are reasonable.
8. Leader distribution matches goals; run a separate preferred leader election if needed.
9. Temporary throttles have been cleaned up or intentionally retained.
10. Produce/fetch latency, error rates, and consumer lag have returned to stable levels.

Do not stop at a "reassignment completed" message if ISR is still missing replicas or destination brokers are under disk pressure.

## 24. End-to-End Example: Adding a New Broker

Suppose the cluster currently has brokers 1, 2, 3 and broker 4 was just added. The goal is to move a subset of replicas for topic `orders.events` to broker 4 while keeping replication factor 3.

### Step 1: verify broker 4

```bash
kafka-broker-api-versions.sh --bootstrap-server kafka-1:9092
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic orders.events
```

Confirm broker 4 is registered, has online disks/log directories, and has accurate rack metadata.

### Step 2: create the topic list

`topics-to-move.json`:

```json
{
  "version": 1,
  "topics": [
    { "topic": "orders.events" }
  ]
}
```

### Step 3: generate and review

```bash
kafka-reassign-partitions.sh --bootstrap-server kafka-1:9092 \
  --topics-to-move-json-file topics-to-move.json \
  --broker-list "1,2,3,4" \
  --generate
```

Review the output and save the edited target assignment to `reassignment.json`. Confirm broker 4 receives a share of replicas, no partition accidentally drops its replication factor, and rack distribution remains valid.

### Step 4: execute with a cautious throttle

```bash
kafka-reassign-partitions.sh --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --throttle 20971520 \
  --execute
```

### Step 5: monitor

```bash
kafka-reassign-partitions.sh --bootstrap-server kafka-1:9092 --list

kafka-reassign-partitions.sh --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --verify

kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic orders.events
```

Monitor replica fetcher lag, ISR shrink/expand, broker disk/network, and produce/fetch latency. If applications stay within SLOs and replicas catch up steadily, proceed. If latency rises, lower the throttle or narrow the next batch.

### Step 6: verify and clean up

Once `--verify` completes, check final assignments, ISR, leader distribution, disk balance, and throttle configs. Record before/after results as a baseline for future reassignments.

## 25. Production Checklist

**Before reassignment:**

- Define the goal: add broker, remove broker, balance disk, change RF, or move log directory.
- Check broker health, ISR, and offline/under-replicated partitions.
- Check free disk space, network, CPU, GC, and racks/failure domains.
- Estimate total data to copy and minimum duration.
- Generate plan, review every partition, and save current/proposed JSONs.
- Split into batches based on blast radius and maintenance window.
- Choose initial throttle based on production headroom.

**While running:**

- Monitor `--list` and `--verify` periodically.
- Monitor Replicas, ISR, and Leader.
- Monitor UnderReplicatedPartitions, OfflinePartitionsCount, ISR shrink/expand, and replica fetcher lag.
- Monitor network, disk, CPU, request latency, produce errors, and consumer lag.
- Adjust throttles incrementally; avoid arbitrarily altering an active plan.
- Do not start a second large reassignment without assessing remaining capacity.

**After completion:**

- Verify all partitions in the plan.
- Confirm replica assignments, ISR, and leaders.
- Confirm broker/disk distribution and rack awareness.
- Clean up temporary throttles after verifying ownership.
- Run preferred replica election separately if leader balancing is needed.
- Monitor SLOs and replication health post-maintenance.
- Archive reassignment JSON, CLI outputs, throttle rates, and final outcomes.

## 26. Takeaways

Partition reassignment changes which brokers hold replicas and can be used to add/remove brokers, balance storage, change replication factors, or relocate log directories. The workflow consists of preparation, generating a plan, reviewing the assignment JSON, executing, monitoring replica catch-up, and verifying final state.

Throttling caps replication traffic to protect production workloads. `--throttle` applies to inter-broker reassignments; `--replica-alter-log-dirs-throttle` applies to moving replicas between log directories on the same broker. Choose rates based on network/disk headroom, monitor ISR, replica fetcher lag, and client latency, and adjust incrementally.

`--verify` and `--list` report reassignment progress; `kafka-topics --describe` verifies leaders/replicas/ISR; JMX and broker metrics reveal resource impact. Operationally, a reassignment is complete only when assignments are right, ISR is healthy, zero offline partitions exist, throttles are cleaned up in a controlled manner, and production latency returns to stability.

## References

- [Apache Kafka – Operations: Partition reassignment](https://kafka.apache.org/documentation/#basic_ops_partition_reassignment)
- [Apache Kafka – `kafka-reassign-partitions.sh` tool](https://kafka.apache.org/documentation/#basic_ops_cluster_expansion)
- [Apache Kafka – Broker Configs](https://kafka.apache.org/documentation/#brokerconfigs)
- [Apache Kafka – Monitoring](https://kafka.apache.org/documentation/#monitoring)
- [Apache Kafka – Replication](https://kafka.apache.org/documentation/#replication)
