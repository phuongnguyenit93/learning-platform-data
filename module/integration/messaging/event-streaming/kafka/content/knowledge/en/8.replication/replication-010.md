# Preferred leaders and balancing leadership roles

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event streams handling retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, tune, and recover clusters. This lesson focuses on the **preferred leader**: the replica Kafka prefers to hold the leader role for a partition based on its replica assignment order.

When a broker fails, a partition can transfer leadership to another replica in the ISR. After the preferred broker recovers, partition leadership may still reside on another broker. Preferred leader election moves leadership back to the preferred replica once that replica is eligible. This mechanism distributes leader roles according to the original design and balances load across brokers.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain how preferred replica and preferred leader differ from current leader.
- Identify the preferred replica from a partition's replica list.
- Describe why leadership can shift away from the preferred replica after a failure.
- Explain the conditions required for a preferred replica to be re-elected as leader.
- Distinguish preferred leader election from partition reassignment.
- Configure and verify automatic preferred leader rebalancing.
- Trigger preferred leader election using the Kafka CLI or AdminClient.
- Monitor leadership imbalance and choose a safe time to rebalance.

## 2. What are preferred replica and preferred leader?

A partition has one replica on each broker assigned to store that partition. In the replica assignment list, **the first replica in the list** is called the preferred replica.

When the preferred replica is active and in the ISR, Kafka normally prefers this replica to serve as leader. When it holds the leader role, it is called the preferred leader.

For example, topic **orders** has three partitions:

| Partition | Replica assignment | Preferred replica |
|---|---|---|
| orders-0 | [1, 2, 3] | Broker 1 |
| orders-1 | [2, 3, 1] | Broker 2 |
| orders-2 | [3, 1, 2] | Broker 3 |

If all preferred replicas are eligible and holding leadership, leadership is distributed per the assignment design: broker 1 leads orders-0, broker 2 leads orders-1, and broker 3 leads orders-2.

Distinguish three terms:

- **Replica assignment:** ordered list of brokers assigned to store copies of the partition.
- **Preferred replica:** the first replica in the assignment list.
- **Current leader:** the replica currently holding the leader role for the partition.

Preferred replica is a property of the assignment. Current leader is an operational state at the time of observation. The two can differ after a failover.

## 3. Why can the current leader differ from the preferred leader?

Suppose partition **orders-0** has this replica assignment:

~~~text
orders-0:
  Replicas = [1, 2, 3]
  Preferred replica = Broker 1
  Current leader = Broker 1
~~~

Initially, broker 1 is leader. When broker 1 stops unexpectedly, Kafka picks an eligible replica from the ISR as the new leader. Suppose broker 2 is chosen:

~~~text
After broker 1 fails:

orders-0:
  Replicas = [1, 2, 3]
  Preferred replica = Broker 1
  Current leader = Broker 2
  ISR = [2, 3]
~~~

The partition still has a leader and can keep serving requests as long as broker 2 operates normally. However, leadership no longer sits on the preferred replica.

When broker 1 restarts, its replica must catch up on data and rejoin the ISR. Broker 1 coming online does not mean it immediately becomes leader. Kafka must confirm the replica is eligible before preferred leader election can move leadership back to broker 1.

If the preferred replica is still outside the ISR, Kafka should not force it to become leader merely to restore preferred state. An out-of-ISR replica may lack records already confirmed on the current leader. Preferred leader election is a clean election: only an eligible replica in the ISR can be elected.

## 4. How does preferred leader election work?

Preferred leader election instructs Kafka to transfer partition leadership back to the preferred replica when that replica is in the ISR and ready to take leadership.

Overview flow:

~~~mermaid
sequenceDiagram
    participant B1 as Broker 1 (preferred)
    participant B2 as Broker 2 (current leader)
    participant C as Controller
    participant P as Producer / Consumer

    Note over B1,B2: Initially B1 leads orders-0
    B1--xC: Broker 1 fails
    C->>B2: Elect B2 as new leader from ISR
    B2-->>P: Continue serving partition
    Note over B1,B2: Broker 1 restarts and catches up replica
    B1->>C: Replica B1 rejoins ISR
    C->>B1: Preferred leader election
    C->>B2: Transfer leadership off B2
    B1-->>P: B1 becomes new leader
~~~

Main steps:

1. Partition has broker 1 as its preferred replica.
2. Broker 1 stops; the controller runs leader election using the ISR state.
3. Broker 2 is elected current leader.
4. Broker 1 restarts, fetches data, and catches up its replica.
5. Broker 1 rejoins the ISR.
6. Automatic or manual preferred leader election is triggered.
7. The controller transfers leadership back to broker 1.
8. Broker 1 serves write/read requests as the new leader.

Preferred leader election changes only the **leader role**. It does not alter replica assignments, does not copy all data to another broker, and does not change the topic's partition count.

## 5. Benefits of balancing leadership

Kafka spreads replicas and preferred replicas to avoid concentrating leadership onto a handful of brokers. Balancing leadership distributes request load across brokers.

### 5.1. Distributing read and write load

A partition leader handles producer write requests and consumer read requests. If too many partitions have their leaders on one broker, that broker can absorb most of the network, CPU, and disk I/O load.

When preferred replicas are well distributed and leadership returns to preferred positions, leader load stays more balanced.

### 5.2. Reducing localized broker overload

A broker hosting too many leaders can experience:

- Higher network throughput than other brokers.
- Elevated CPU from processing produce/fetch requests.
- Higher disk I/O from log writes and serving reads.
- Increased request latency and longer request queues.
- Consumer fetches or producer requests concentrating on that single broker.

Balancing leadership reduces the risk of one broker becoming a hotspot from excessive leader traffic.

### 5.3. Preserving leadership distribution per replica assignment

Replica assignments are typically structured to balance preferred replicas across brokers. When failover moves leadership onto other brokers, actual distribution can drift from design. Preferred leader election restores leadership back to planned positions when conditions allow.

### 5.4. More uniform cluster resource utilization

When brokers hold roughly balanced leader counts, cluster capacity planning and scaling become more predictable. However, equal leader counts do not guarantee equal throughput. One partition can carry far more traffic than many other partitions combined, so also inspect traffic and data volume.

## 6. Preferred leader election is not partition reassignment

This is a very common point of confusion in Kafka operations.

| Criterion | Preferred leader election | Partition reassignment |
|---|---|---|
| Goal | Move leadership back to preferred replica | Change which brokers host partition replicas |
| Replica assignment | Unchanged | Can change |
| Data movement | No replica data transfer required just to change leader | May need to copy data to new brokers |
| Changes current leader | Yes | Potentially, depending on reassignment |
| Changes replica count | No | Can change if new assignment has a different replica count |
| Primary impact | Distributes leader request traffic | Distributes storage, replicas, and potentially leadership |

Example:

~~~text
Before preferred leader election:
  Replicas = [1, 2, 3]
  Leader   = 2
  Preferred replica = 1

After preferred leader election:
  Replicas = [1, 2, 3]
  Leader   = 1
~~~

The replica list does not change.

By contrast, partition reassignment can change it:

~~~text
Before reassignment:
  Replicas = [1, 2, 3]

After reassignment:
  Replicas = [2, 3, 4]
~~~

Reassignment can create a new replica on broker 4 and require broker 4 to copy data. That operation incurs network and disk I/O costs and requires separate planning.

If your goal is simply to move leadership back to a preferred broker already in the ISR, preferred leader election is the right tool. If your goal is moving data or changing replica placement, you need partition reassignment.

## 7. Automatic preferred leader rebalance

Kafka brokers provide configurations controlling automatic leadership balancing.

Common configurations:

| Configuration | Meaning |
|---|---|
| **auto.leader.rebalance.enable** | Enables or disables automatic preferred leader election. |
| **leader.imbalance.per.broker.percentage** | Leadership imbalance threshold per broker for the controller to consider rebalancing. |
| **leader.imbalance.check.interval.seconds** | Interval between imbalance checks. |

In many Kafka versions, automatic preferred leader rebalancing is enabled by default. Still, verify actual values in your cluster's broker configuration because defaults can be overridden per environment and version.

### 7.1. How automatic rebalance works

When automatic rebalance is enabled, the controller periodically checks partitions whose current leader is not their preferred replica. If imbalance exceeds the configured threshold and the preferred replica is eligible, the controller can perform preferred leader election.

Example:

- Broker 1 is assigned as preferred replica for 100 partitions.
- Currently only 80 partitions have their leader on broker 1.
- The remaining 20 partitions are led by other brokers after failover.
- The imbalance ratio is evaluated per Kafka's configuration and calculation rules.
- Once over threshold, the controller can restore leadership to eligible preferred replicas.

Automatic rebalance cannot move leadership to a preferred replica that is offline or outside the ISR. In that case, the partition keeps using its current eligible leader.

### 7.2. Tuning rebalance thresholds

A threshold that is too low can make Kafka move leadership too frequently on minor changes. A threshold that is too high can allow imbalance to persist for a long time.

An interval that is too short makes the controller evaluate continuously; an interval that is too long delays imbalance detection.

Choose values based on:

- Number of partitions and brokers.
- Frequency of broker restarts or maintenance.
- Produce/fetch load and skew between brokers.
- Time replicas need to catch up after a broker recovers.
- Tolerance for leader movement in production.

Example properties in broker configuration:

~~~properties
auto.leader.rebalance.enable=true
leader.imbalance.per.broker.percentage=10
leader.imbalance.check.interval.seconds=300
~~~

These numbers are illustrative only. Check actual configurations and documentation for your exact Kafka version before applying. You can view broker config with the Kafka CLI:

~~~bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 --entity-type brokers --entity-name 1 --describe --all
~~~

On Windows PowerShell, use **.\bin\windows\kafka-configs.bat** with the same arguments. Whether a property updates dynamically depends on whether your running version supports dynamic broker configuration for that property; otherwise, edit the broker configuration and roll out via your cluster restart/maintenance workflow.

Do not increase rebalance frequency to fix a broker overloaded by disk or network issues. Preferred leader election only redistributes leader roles; it does not fix root causes like hot partitions, key skew, or poor replica placement.

## 8. Checking preferred leader state

Use the Kafka CLI to view leader, replicas, and ISR for a topic.

Linux or macOS:

~~~bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic orders
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-topics.bat --bootstrap-server localhost:9092 --describe --topic orders
~~~

Illustrative output:

~~~text
Topic: orders
Partition: 0
Leader: 2
Replicas: 1,2,3
Isr: 1,2,3

Topic: orders
Partition: 1
Leader: 2
Replicas: 2,3,1
Isr: 2,3,1
~~~

Reading the output:

- `orders-0` has replica assignment `[1,2,3]`, so its preferred replica is broker 1.
- Current leader is broker 2.
- Broker 1 is in the ISR, so the partition is eligible for preferred leader election.
- `orders-1` has replica assignment `[2,3,1]`, its preferred replica is broker 2, and its current leader is also broker 2.

If the preferred replica does not appear in the ISR, do not expect preferred election to move leadership back immediately. First investigate why the replica is out of sync and wait for it to catch up.

## 9. Running preferred leader election via Kafka CLI

Kafka provides the **kafka-leader-election** tool to request elections.

### 9.1. Election for a single partition

Linux or macOS:

~~~bash
bin/kafka-leader-election.sh \
  --bootstrap-server localhost:9092 \
  --election-type preferred \
  --topic orders \
  --partition 0
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-leader-election.bat --bootstrap-server localhost:9092 --election-type preferred --topic orders --partition 0
~~~

This command requests Kafka to move the leader of partition `orders-0` back to its preferred replica if eligible.

### 9.2. Election for all partitions

Some Kafka versions support **--all-topic-partitions** to request preferred elections across all partitions:

Linux or macOS:

~~~bash
bin/kafka-leader-election.sh \
  --bootstrap-server localhost:9092 \
  --election-type preferred \
  --all-topic-partitions
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-leader-election.bat --bootstrap-server localhost:9092 --election-type preferred --all-topic-partitions
~~~

Check the tool's `--help` output in your Kafka version if script names or flags differ. Some versions or distributions may provide different syntax.

After running election, use `kafka-topics --describe` to confirm new leaders and ISRs. Do not rely solely on the request submission message to conclude every partition shifted leadership successfully; partitions whose preferred replica is ineligible will not be elected.

## 10. Running preferred leader election via Java AdminClient

You can invoke preferred leader election via the Kafka Admin API. The example below requests an election for one specific partition:

~~~java
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.common.ElectionType;
import org.apache.kafka.common.TopicPartition;

import java.util.Properties;
import java.util.Set;

public class PreferredLeaderElection {

    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.put(
            "bootstrap.servers",
            "localhost:9092"
        );

        try (Admin admin = Admin.create(properties)) {
            TopicPartition partition =
                new TopicPartition("orders", 0);

            admin.electLeaders(
                ElectionType.PREFERRED,
                Set.of(partition)
            ).all().get();

            System.out.println(
                "Preferred leader election request completed"
            );
        }
    }
}
~~~

This is a cluster administration operation. The application requires appropriate permissions and must handle exceptions if the preferred replica is ineligible or the controller is transitioning state.

To elect for multiple partitions, pass the corresponding set of `TopicPartition`s. Do not repeatedly invoke elections automatically from business applications; preferred leader election is normally an operational task or triggered automatically by the controller per broker configuration.

## 11. Checking leadership imbalance

A cluster can have an uneven distribution of partition leaders. To assess it, compare current leaders against preferred replicas and inspect actual load on each broker.

### 11.1. PreferredReplicaImbalanceCount

Kafka exposes a controller metric named **PreferredReplicaImbalanceCount** in many versions. This metric reflects how many partitions have a current leader different from their preferred replica.

If this metric stays elevated, check:

- Is the preferred replica online?
- Is the preferred replica in the ISR?
- Is automatic preferred leader rebalancing enabled?
- Is the leader imbalance threshold set too high?
- Is the controller encountering errors while executing preferred elections?

Metric names and exposure can vary by version or monitoring platform. Cross-check JMX metrics on your running Kafka cluster.

### 11.2. Comparing leader counts per broker

Beyond the imbalance metric, inspect partition leader counts on each broker. If broker 1 holds 500 leaders while brokers 2 and 3 hold only 100 each, leadership may be noticeably skewed.

Still, equal leader counts do not guarantee equal load. One partition may have dozens of times more throughput than another. Also compare:

- Bytes in per second.
- Bytes out per second.
- Produce request rate and fetch request rate.
- Request latency.
- CPU utilization.
- Disk I/O and network utilization.
- Total partition count and leader count per broker.

### 11.3. Post-rebalance evaluation

After preferred leader election, check:

1. Did `PreferredReplicaImbalanceCount` drop?
2. Are leader counts per broker more balanced?
3. Is produce/fetch throughput more evenly distributed?
4. Did request latency improve?
5. Is the ISR stable?
6. Did client errors or abnormal leader changes spike?

If the imbalance count drops yet a broker remains overloaded, investigate hot partitions, key distribution, and replica placement.

## 12. When should preferred leader election be run?

Appropriate scenarios:

- A broker just finished maintenance or restarted and its replicas have caught up to the ISR.
- Several partitions still have leaders on non-preferred brokers after a failover.
- Leadership has remained skewed relative to replica assignments over time.
- Restoring leader distribution after an incident has fully resolved.
- Proactively balancing leadership during a maintenance window.

Scenarios requiring caution:

- Preferred replicas are still offline or not yet in the ISR.
- The cluster currently has many under-replicated partitions.
- A broker just recovered, yet its disk/network remains saturated.
- Another reassignment or leader election is already underway.
- Producer/consumer latencies are high and the cluster is unstable.

Preferred leader election can change leaders for many partitions in a short span. Clients must refresh metadata and route requests to new leaders. Consequently, when running cluster-wide elections, consider partition counts, client traffic, and controller capacity.

Do not run preferred election immediately after every broker restart. Allow replicas to catch up and verify the ISR first, then rely on automatic rebalancing or a controlled operational batch.

## 13. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Preferred election does not move leader | Preferred replica is not in ISR or is inactive. | Check replicas, ISR, and broker status; wait for replica to catch up. |
| Leader stays on another broker after preferred broker comes online | Replica has not caught up or automatic rebalance is disabled. | Check ISR and `auto.leader.rebalance.enable`; run election once eligible. |
| `PreferredReplicaImbalanceCount` increases | Multiple partitions have leaders different from preferred replicas. | Check offline brokers, ISR, automatic rebalance config, and controller errors. |
| Leaders flap continuously | Unstable broker, replicas repeatedly leaving/joining ISR, or rebalancing running too aggressively. | Check broker logs, network, disk, ISR, and rebalance thresholds. |
| Broker stays overloaded after preferred election | Uneven partition load or hot partitions. | Analyze per-partition throughput, key skew, and replica placement. |
| Election reports errors for some partitions | Partitions ineligible or requests rejected. | Inspect per-partition errors, check preferred replica and ISR. |

Key configurations to inspect:

- `auto.leader.rebalance.enable`
- `leader.imbalance.per.broker.percentage`
- `leader.imbalance.check.interval.seconds`
- `unclean.leader.election.enable`

**unclean.leader.election.enable** is a separate setting controlling whether out-of-ISR replicas may be elected when no ISR replica is available. It is not a way to enable preferred leader election. Preferred election should never be used to force an out-of-ISR replica to become leader.

## 14. Hands-on exercises

### Exercise 1: Identify the preferred replica

Create or select a topic with one partition and replication factor 3. Use `kafka-topics --describe` to record:

- Partition ID.
- Replica assignment.
- Current leader.
- ISR.

Identify the preferred replica as the first element of the replica list. Compare the preferred replica against the current leader.

### Exercise 2: Observe failover and preferred election

In a lab cluster with at least three brokers:

1. Confirm a partition has preferred replica broker 1 and current leader broker 1.
2. Stop broker 1 in the lab environment.
3. Observe which broker is elected as the new leader.
4. Start broker 1 and wait for its replica to catch up.
5. Confirm broker 1 has rejoined the ISR.
6. Run preferred leader election for the partition.
7. Use `kafka-topics --describe` to confirm the current leader returned to broker 1.

Never stop brokers on production or shared clusters without a maintenance plan and proper operational authorization.

### Exercise 3: Observe automatic rebalance

1. Check the value of `auto.leader.rebalance.enable`.
2. Check `leader.imbalance.per.broker.percentage` and `leader.imbalance.check.interval.seconds`.
3. Observe `PreferredReplicaImbalanceCount` before and after preferred election.
4. Compare leader counts per broker.
5. Explain why the imbalance metric can drop while throughput remains uneven.

### Exercise 4: Distinguish election from reassignment

Given a partition with assignment `[1,2,3]` and current leader broker 2:

1. Identify the preferred replica.
2. Describe the state after preferred leader election.
3. Describe the state after reassignment to `[2,3,4]`.
4. Explain which operation requires data movement and which only swaps the leader role.

## 15. Self-check questions

1. Which position in the replica assignment identifies the preferred replica?
2. How does preferred leader differ from current leader?
3. Why does a recovered broker not immediately become leader?
4. What is the key condition for a preferred replica to be re-elected?
5. Does preferred leader election alter the replica list?
6. How does partition reassignment differ from preferred election?
7. Which configuration enables/disables automatic preferred leader rebalancing?
8. What does `PreferredReplicaImbalanceCount` indicate?
9. Why does balancing leader counts not guarantee balanced throughput?
10. When should you avoid running preferred election across the entire cluster?
11. Can preferred election elect an out-of-ISR replica as leader?
12. If imbalance drops yet a broker remains overloaded, what should you check next?

## Conclusion

The preferred replica is the first replica in a partition's replica assignment list. When that replica is eligible and holds leadership, the partition is in its preferred leadership state. After a failover, the current leader may shift to another replica in the ISR; preferred leader election returns leadership to the preferred replica once it catches up and can assume the role.

Automatic preferred leader rebalancing lets Kafka periodically check and restore leadership distribution per broker settings. Operators can also trigger elections explicitly via the Kafka CLI or AdminClient. Distinguish this from partition reassignment: election transfers only the leader role, whereas reassignment changes replica locations and may require moving data.

To balance a cluster effectively, monitor preferred replica imbalance, leader counts, throughput, request latency, ISR, and broker resources. Preferred leader election is one part of replication operations; it works best when replica assignments are sound and brokers have capacity to serve the load.

## Key terms to remember

| Term | Meaning |
|---|---|
| Preferred replica | The first replica in a partition's replica assignment. |
| Preferred leader | The preferred replica currently holding the leader role. |
| Current leader | The replica currently handling leader requests for the partition. |
| Preferred leader election | Mechanism that transfers leadership back to the preferred replica when eligible. |
| Automatic leader rebalance | Controller mechanism that periodically checks and balances preferred leadership per configuration. |
| ISR | Set of replicas currently synchronized with the leader per Kafka rules. |
| Partition reassignment | Changing which brokers store a partition's replicas, potentially requiring data copying. |
| PreferredReplicaImbalanceCount | Controller metric reflecting partitions whose leader differs from their preferred replica in supported versions. |
| Leader imbalance | Condition where current leaders are not distributed according to preferred replica assignments. |
