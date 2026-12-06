# Adding Brokers and Controlled Replica Movement

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows handling retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, optimize, and recover clusters. This lesson guides you through scaling a Kafka cluster by adding new brokers and then redistributing replicas in controlled batches to improve capacity, parallelism, and load balance.

Adding a broker only gives the cluster additional storage and request-processing capacity. Kafka does not automatically move existing replicas onto the new broker as soon as it joins the cluster. To utilize the new capacity, operators must plan partition reassignments, maintain the target replication factor, monitor ISR, and throttle replication rates. A successful expansion must conclude with well-balanced replica placement, zero offline partitions, stable ISR, and clients meeting their SLOs.

## 1. Learning Objectives

After this lesson, you will be able to:

- Recognize when adding brokers is needed versus when to address another bottleneck.
- Distinguish brokers, partitions, replicas, leaders, followers, and ISR.
- Explain why adding a broker does not automatically rebalance existing data.
- Check cluster health and capacity before scaling out.
- Prepare a new broker with appropriate node identity, listeners, storage, rack, and security.
- Distinguish broker-only nodes from combined broker/controller nodes in KRaft.
- Start a new broker and verify it has registered in the cluster.
- Generate a replica reassignment plan from target topics and brokers.
- Execute reassignments in batches with replication throttling.
- Monitor ISR, under-replicated partitions, disk, network, and request latency.
- Verify leader distribution and rack awareness after reassignment.
- Handle slow or failed reassignments and disconnected brokers.
- Plan rollbacks and decommission old brokers only after all replicas have been moved.
- Write a repeatable, auditable cluster expansion runbook.

## 2. When Should You Add a Broker?

Adding a broker is appropriate when the cluster faces sustained capacity shortages or needs broader partition distribution. However, not every performance problem is solved by adding brokers.

Signals that may indicate a need to scale out:

- Disk usage on brokers approaching operational thresholds.
- Sustained high ingress/egress network usage on specific brokers or racks.
- CPU and request handler saturation occurring alongside growing throughput.
- Insufficient headroom in replica placement to tolerate broker failures or reassignments.
- Partition leaders or replicas overly concentrated on a subset of brokers.
- Growing consumer/producer workloads with no remaining cluster headroom.
- Need for additional fault domains or racks to meet availability requirements.

Before deciding, rule out other causes:

| Symptom | May need attention before adding brokers |
|---|---|
| One hot partition while other brokers are idle | Key skew, partition design, or hot keys |
| Consumer lag growing while brokers have ample headroom | Consumer code, downstream database/API, or concurrency |
| Producer p99 rising due to batching/serialization | Producer config, compression, or client CPU |
| One broker filling disk due to skewed replica placement | Reassignment may suffice without adding more brokers |
| High network usage from many consumer groups | Consumer traffic pattern, compression, or network sizing |
| Request latency rising due to GC or serialization CPU | JVM, heap, compression codec, and workload |
| Frequent ISR shrinks | Disk/network instability, broker health, or replica fetchers |

Do not add brokers just to mask an application bottleneck. New brokers also add operational overhead for monitoring, security, patching, and capacity planning.

## 3. Essential Concepts

A topic is divided into partitions. Each partition has one leader replica and may have multiple follower replicas according to its replication factor.

- **Broker:** a Kafka server participating in the cluster that stores or serves partition replicas.
- **Partition:** the unit of log storage, ordering, and load distribution.
- **Replica:** a copy of a partition on a broker.
- **Leader replica:** the replica receiving produce requests and serving reads per configuration.
- **Follower replica:** a replica fetching data from the leader to stay synchronized.
- **ISR:** the set of replicas synchronized closely enough to be considered in-sync.
- **Replication factor (RF):** the number of replicas configured for each partition.
- **Preferred replica:** the first replica in the replica assignment list, typically the preferred leader candidate.
- **Partition reassignment:** changing the list of brokers holding replicas for a partition.
- **Rack awareness:** distributing replicas across racks or fault domains to reduce the risk of losing multiple replicas simultaneously.

Example of a partition with RF=3:

~~~text
Topic orders, partition 0
  Leader: broker 1
  Followers: broker 2, broker 3
  ISR: broker 1, broker 2, broker 3
~~~

After adding broker 4, this partition can still remain on brokers 1, 2, and 3. Broker 4 holds no replicas for this partition until a reassignment occurs.

### 3.1. RF, min.insync.replicas, and ISR

Replication factor defines the assigned number of replicas, whereas ISR reflects replicas currently keeping up with the leader. These two values are not the same.

Example:

- RF=3.
- min.insync.replicas=2.
- acks=all.

Under normal conditions, the producer requires acknowledgements from the entire current ISR, and the broker accepts writes only when ISR count meets min.insync.replicas. If ISR drops below the threshold, produce requests may fail instead of acknowledging a write that does not meet the durability policy.

Do not lower min.insync.replicas or change acks just to make reassignment run faster. Scaling the cluster is no reason to relax durability requirements.

### 3.2. Reassignment does not mean increasing partition count

Reassignment changes which brokers store replicas of existing partitions. It does not create new partitions and does not alter key-to-partition mapping.

Increasing partition count is a different change. For keyed records, adding partitions can route keys to different partitions in the future and affect key-based ordering. Only increase partitions with a dedicated design and consumer compatibility review.

## 4. Phased Cluster Expansion

A safe workflow can be divided into five phases:

~~~mermaid
flowchart TD
    A[Measure capacity and define target] --> B[Prepare new broker]
    B --> C[Join cluster and verify health]
    C --> D[Plan replica reassignment]
    D --> E[Execute in batches with throttle]
    E --> F[Verify ISR, disk, leader, and client SLO]
    F --> G{Cluster stable?}
    G -->|No| H[Pause/rollback per runbook]
    G -->|Yes| I[Close change and update inventory]
~~~

Do not bundle adding brokers, changing replication factors, increasing partition counts, and modifying security configs into the same change unless necessary. Separating changes makes root-cause identification easier during incidents and limits rollback scope.

## 5. Preflight: Checking the Cluster Before Adding Brokers

Before making changes, capture cluster state and confirm the cluster is healthy.

### 5.1. Checking brokers and topics

List topics:

~~~bash
kafka-topics.sh --bootstrap-server broker-1.internal:9092 --list
~~~

Describe critical topics:

~~~bash
kafka-topics.sh --bootstrap-server broker-1.internal:9092 --describe --topic orders
~~~

Check unavailable and under-replicated partitions if supported by the CLI version:

~~~bash
kafka-topics.sh --bootstrap-server broker-1.internal:9092 --describe --unavailable-partitions
kafka-topics.sh --bootstrap-server broker-1.internal:9092 --describe --under-replicated-partitions
~~~

Record:

- Broker IDs and individual broker status.
- Partition leader/replica counts per broker.
- Replication factor per topic.
- ISR sizes and under-replicated partitions.
- Offline partitions.
- Disk usage per log directory.
- Consumer lag, produce/fetch latency, and throughput.
- Controller quorum health if the cluster uses KRaft.

Do not start a large-scale reassignment while the cluster has offline partitions, continuous ISR shrinks, or nearly full disks. Restore current health first so you do not add replication traffic to an already degraded cluster.

### 5.2. Checking the KRaft quorum

The KRaft controller quorum manages cluster metadata. Before adding a broker, verify the quorum has a leader and stable metadata replication.

Example:

~~~bash
kafka-metadata-quorum.sh --bootstrap-server broker-1.internal:9092 describe --status
~~~

You can also inspect replication state if supported by the CLI version:

~~~bash
kafka-metadata-quorum.sh --bootstrap-server broker-1.internal:9092 describe --replication
~~~

Option names and output may vary across Kafka versions. Use the CLI bundled with the running distribution. Do not add an application broker by manually altering controller quorum membership.

### 5.3. Saving a pre-change snapshot

Before reassignment:

- Export topic lists and topic descriptions.
- Save current replica assignments.
- Record broker IDs, racks, listeners, and log directories.
- Save related ACLs and dynamic broker/topic configs.
- Record replication factors and min ISR for critical topics.
- Save baseline metrics and consumer lag.
- Record change ticket, owner, and rollback decision points.

The assignment snapshot serves as the basis for comparison and building a rollback plan. Protect snapshot files because they contain internal cluster topology.

## 6. Capacity and Placement Planning

Adding a broker only helps when the new broker has sufficient resources and placement is properly designed.

### 6.1. New broker capacity

Estimate:

- CPU for request handling, TLS, compression, and replica fetching.
- RAM and OS page cache for read/write workloads.
- Disk capacity for replicas, retention, compaction, and recovery headroom.
- Disk throughput and IOPS.
- Network bandwidth for client traffic and inter-broker replication.
- File descriptor, socket, thread, and process limits.
- Rack/switch capacity and cross-rack bandwidth.

Do not treat nominal disk capacity as usable capacity. Leave headroom for segment growth, log retention, replica movement, broker failures, and maintenance.

### 6.2. Balancing by replica count and storage size

Replica count is a simple indicator but insufficient. Two partitions can differ vastly in size.

Compare:

- Replica count per broker.
- Total log bytes per broker.
- Leader count and leader bytes.
- Ingress/egress bytes.
- Disk utilization and disk latency.
- Partition size distribution.
- Replica count per rack.

A broker with few replicas holding very large partitions can still be overloaded. The goal is balancing resources and fault domains, not achieving strictly identical replica counts.

### 6.3. Rack awareness

If the cluster spans multiple racks or availability zones, configure `broker.rack` accurately on the new broker. Replicas of the same partition should be spread across distinct fault domains whenever rack count and topology allow.

Example:

~~~text
broker 1 -> rack-a
broker 2 -> rack-b
broker 3 -> rack-c
broker 4 -> rack-a
broker 5 -> rack-b
broker 6 -> rack-c
~~~

During reassignment, verify replicas of the same partition are not concentrated on the same rack. If `broker.rack` is missing or wrong, rack-aware assignment may fail to achieve resilience goals.

## 7. Preparing the New Broker

The new broker needs a configuration compatible with the existing cluster. Never copy the data directory verbatim from another broker or reuse a broker identity.

### 7.1. Broker ID must be unique

In KRaft, `node.id` identifies a Kafka server. Each node must have a unique ID within the cluster.

For example, if the cluster already has `node.id` 1, 2, and 3, the new broker uses `node.id` 4. Do not reuse an existing broker's ID or change only the hostname while keeping an old identity.

### 7.2. Broker-only and combined roles in KRaft

KRaft supports different server roles:

- Broker-only: `process.roles=broker`.
- Controller-only: `process.roles=controller`.
- Combined: `process.roles=broker,controller`.

In production, a dedicated controller quorum and broker-only nodes typically isolate control plane resources from data plane resources. If the existing cluster uses dedicated controllers, add a broker-only node following that model; do not turn the new broker into a controller just to join the cluster.

If the existing cluster uses combined roles, the new broker must follow the chosen deployment pattern and capacity policy. Adding a controller alters quorum membership, which is a separate procedure and must not be done as a routine broker-addition step.

### 7.3. Sample broker-only configuration

Illustrative example for a broker-only node in a KRaft cluster using a static controller quorum:

~~~properties
process.roles=broker
node.id=4

controller.quorum.voters=1@controller-1.internal:9093,2@controller-2.internal:9093,3@controller-3.internal:9093
controller.listener.names=CONTROLLER

listeners=CLIENT://0.0.0.0:9092,INTERNAL://0.0.0.0:9094
advertised.listeners=CLIENT://broker-4.internal:9092,INTERNAL://broker-4.internal:9094
listener.security.protocol.map=CLIENT:SASL_SSL,INTERNAL:SASL_SSL,CONTROLLER:SSL

inter.broker.listener.name=INTERNAL
broker.rack=rack-b

log.dirs=/var/lib/kafka/data-1,/var/lib/kafka/data-2
~~~

This is an illustrative skeleton. Use the exact quorum mode, listener names, protocol maps, authentication, authorizer, principal mappings, log directories, and broker defaults of your existing cluster.

For dynamic controller quorums, use the bootstrap configuration and formatting procedure for your Kafka version. Do not convert a static-quorum cluster to dynamic quorum while adding a broker.

### 7.4. advertised.listeners

Clients bootstrap to one broker and then receive metadata containing broker addresses. Therefore `advertised.listeners` must advertise hostnames/ports reachable by clients in the respective network zones.

Verify:

- DNS resolution from client subnets.
- Firewall rules for client listeners.
- Inter-broker listener open only to brokers.
- Controller listener open only to brokers/controllers.
- Certificate SANs matching advertised hostnames.
- Controller endpoints not advertised to producers/consumers.

An incorrect `advertised.listeners` setting can allow the broker to start successfully while preventing clients from connecting after bootstrap.

### 7.5. Security identity

The new broker must have a compatible identity:

- TLS certificates and trust chain.
- SASL mechanisms or mTLS principals.
- Broker-to-broker authentication.
- ACL/authorizer configuration.
- Secret providers and file permissions.
- Protected JMX/metrics endpoints.

Do not use producer/consumer credentials for inter-broker traffic. Verify principal mappings so the new broker is recognized properly in internal operations.

### 7.6. Storage and filesystem

On the new broker:

- Create dedicated log directories with proper owner/group.
- Check mounts, filesystems, I/O schedulers, and capacity.
- Check permissions, inodes, and file descriptor limits.
- Confirm disks are not shared with logs/backups causing contention.
- Configure `log.dirs` to match mounted volumes.
- Never point `log.dirs` to directories containing leftover Kafka data of unknown origin.

If using KRaft storage formatting, format only the new, empty log directories using the exact cluster ID and procedure for the quorum mode. Do not run format on existing brokers' data directories. Do not generate a new cluster ID when joining an existing cluster.

## 8. Starting and Verifying the New Broker

Once configured, deploy compatible binaries/versions, certificates, secrets, and service units/container manifests. Start the broker according to your platform's procedure.

### 8.1. Checking startup logs

Confirm:

- The process is not crashing or in a restart loop.
- The broker connects to the controller quorum.
- Registration completes.
- Listeners bind to the expected addresses/ports.
- Internal authentication succeeds.
- Log directories open cleanly.
- No cluster ID or node ID errors occur.
- No certificate, authorization, or protocol mismatch errors occur.

Do not proceed to reassignment if the new broker is not yet stable.

### 8.2. Verifying cluster recognition of the broker

Use the version-appropriate CLI/API. For example, check broker API versions:

~~~bash
kafka-broker-api-versions.sh --bootstrap-server broker-4.internal:9092
~~~

You can use `AdminClient.describeCluster` to inspect nodes advertised by the controller. Additionally, check broker metrics and logs to confirm registration.

A new broker joining the cluster does not mean it has received replicas. After joining, the replica count on the broker can remain 0 until reassignment is executed.

### 8.3. Smoke test

Before moving replicas:

1. Confirm the new broker appears in cluster metadata.
2. Check client listeners and inter-broker listeners.
3. Verify TLS/SASL and principals.
4. Check rack and log directories.
5. Check disk/network/CPU baseline.
6. Verify the controller quorum remains healthy.
7. Confirm no severe errors in broker logs.
8. Do not create test topics in production unless authorized by the change plan.

## 9. Planning Replica Reassignment

Reassignment defines which brokers store replicas for each topic partition. You must consider durability, rack placement, disk, network, and leader placement simultaneously.

### 9.1. Selecting migration scope

You do not have to move every partition at once. Segment by:

- Topic or topic group.
- Partition size.
- Criticality.
- Current load.
- Rack/fault domain.
- Source and destination broker capacity.

Start with a small batch, observe the impact, and then expand to subsequent batches.

### 9.2. Preserving replication factor

Example partition with RF=3:

~~~text
Before:
  replicas = [1, 2, 3]

After:
  replicas = [1, 4, 3]
~~~

The replica count stays 3. Only the broker holding one replica changes. If your goal is increasing RF, that is a separate durability and storage change; do not mix it into a reassignment intended only to balance load.

### 9.3. Checking placement constraints

For each partition:

- The replica list contains no duplicate broker IDs.
- All broker IDs exist and are online.
- Replicas are distributed across racks when possible.
- Destination brokers have sufficient disk/network headroom.
- Failure of one broker/rack will not break min ISR capability.
- The new broker does not receive too many large replicas at once.
- Leader placement does not overload a single broker.

An assignment with balanced replica counts but all replicas in the same rack still fails rack resilience.

## 10. Generating a Reassignment Plan with CLI

Kafka provides `kafka-reassign-partitions.sh` to generate, execute, and verify replica reassignments.

### 10.1. Preparing the topic list

Create `topics-to-move.json`:

~~~json
{
  "topics": [
    { "topic": "orders" },
    { "topic": "payments" }
  ],
  "version": 1
}
~~~

List only topics within the change scope. Check internal topics, topics with special placement requirements, and topics managed by other systems before including them in the plan.

### 10.2. Generating a proposal

Suppose the cluster has brokers 1, 2, 3 and new broker 4:

~~~bash
kafka-reassign-partitions.sh --bootstrap-server broker-1.internal:9092 --topics-to-move-json-file topics-to-move.json --broker-list "1,2,3,4" --generate
~~~

The CLI prints the current assignment and a proposed assignment. Save the proposed assignment to a separate file, such as `reassignment-batch-01.json`. Do not execute unreviewed output immediately.

### 10.3. Reviewing the proposed assignment

Verify:

- Each topic partition has the intended replication factor.
- Replica lists contain no duplicate brokers.
- Broker 4 receives an appropriate amount of data.
- Replicas do not violate rack placement.
- Destination broker disk headroom is sufficient.
- Post-change leader counts and leader bytes are not excessively skewed.
- Critical topics retain enough replicas in independent fault domains.

`--generate` only produces a proposal. Operators must review and may edit the JSON file to match the approved plan.

### 10.4. Example reassignment JSON

~~~json
{
  "version": 1,
  "partitions": [
    {
      "topic": "orders",
      "partition": 0,
      "replicas": [1, 4, 3]
    },
    {
      "topic": "orders",
      "partition": 1,
      "replicas": [2, 4, 1]
    }
  ]
}
~~~

The example preserves RF=3 for both partitions. The order of brokers in the `replicas` list determines the preferred replica. If specifying log directories, some versions support a `log_dirs` field; check your CLI schema before adding it.

## 11. Executing Reassignment in a Controlled Manner

Reassignment causes new followers to copy data from leaders. Depending on partition size and disk/network capacity, this can generate substantial load.

### 11.1. Starting with a throttle

Example running a batch with a 50 MiB/s replication throttle:

~~~bash
kafka-reassign-partitions.sh --bootstrap-server broker-1.internal:9092 --reassignment-json-file reassignment-batch-01.json --execute --throttle 52428800
~~~

Choose throttle values based on actual capacity and the units used by your CLI version. Confirm via the `--help` output of the CLI bundled with your cluster. Never assume 50 MiB/s fits every environment.

A low throttle lengthens reassignment; a high throttle can contend for disk/network with producers, consumers, and existing replication traffic. Start conservatively and adjust based on metrics.

### 11.2. Splitting into batches

A runbook can:

1. Move a small group of partitions.
2. Monitor ISR, disk, network, and client latency.
3. Wait for the batch to complete.
4. Confirm the new broker holds replicas stably.
5. Proceed to the next batch.

Do not run multiple large reassignments concurrently without understanding network, disk, and replica fetcher limits. Many partitions copying simultaneously can create I/O bursts and degrade primary workload throughput.

### 11.3. Monitoring progress

Use `--verify`:

~~~bash
kafka-reassign-partitions.sh --bootstrap-server broker-1.internal:9092 --reassignment-json-file reassignment-batch-01.json --verify
~~~

Also monitor:

- UnderReplicatedPartitions.
- UnderMinIsrPartitionCount.
- OfflinePartitionsCount.
- IsrShrinksPerSec and IsrExpandsPerSec.
- ReplicaFetcherManager lag.
- Disk bytes, disk latency, and disk queue depth.
- Network throughput and retransmissions.
- Produce/fetch request latency.
- Consumer lag and end-to-end latency.

If ISR shrinks continuously or client SLOs degrade, reduce the throttle or pause expanding batches to investigate.

## 12. Verifying Reassignment Results

When `--verify` reports reassignment complete, you still need to confirm actual state.

### 12.1. Checking partition assignments

~~~bash
kafka-topics.sh --bootstrap-server broker-1.internal:9092 --describe --topic orders
~~~

Check the replica list, leader, and ISR. Confirm the new broker actually holds replicas for the selected partitions and that RF did not change unexpectedly.

### 12.2. Checking log directories

You can use `kafka-log-dirs.sh` to inspect replicas and log sizes per broker:

~~~bash
kafka-log-dirs.sh --bootstrap-server broker-1.internal:9092 --describe --broker-list "1,2,3,4" --topic-list "orders"
~~~

Option syntax may vary by version. Read the `--help` of the CLI bundled with your cluster and cross-check output per broker/log directory.

### 12.3. Checking ISR and min ISR

For critical topics:

- ISR meets the desired replication policy.
- Zero offline partitions.
- No prolonged under-replicated partitions.
- No partitions below min ISR.
- Producers with `acks=all` operate per durability policy.
- Consumer fetch latency and lag return to baseline.

Reassignment completion does not guarantee every replica is durable if the new broker has disk errors or keeps dropping out of ISR.

## 13. Balancing Leaders After Moving Replicas

Reassignment alters replica placement and can affect leader placement. A cluster may have balanced replica bytes while leader traffic remains concentrated on a few brokers.

Check:

- Leader count per broker.
- Leader bytes/s.
- Produce requests/s.
- Fetch requests/s.
- CPU/network per broker.
- Preferred replica assignment.

If leaders need to return to preferred replicas, run a preferred leader election after replicas and ISR have stabilized. Example:

~~~bash
kafka-leader-election.sh --bootstrap-server broker-1.internal:9092 --election-type preferred --all-topic-partitions
~~~

This is a separate operation that can change leaders and generate additional traffic. Do not run it en masse during reassignment or while ISR is unstable. You can scope it to specific topics/partitions if supported by your CLI version.

Do not try to balance leaders by moving them back and forth repeatedly. The goal is distributing requests and bytes appropriately while keeping leader placement stable.

## 14. Monitoring During and After Expansion

A monitoring dashboard should define baselines, alert thresholds, and owners.

| Group | Signal | Observation target |
|---|---|---|
| Cluster health | OfflinePartitionsCount | Equal to 0 |
| Replication | UnderReplicatedPartitions | Returns to 0 after batch |
| Durability | UnderMinIsrPartitionCount | Equal to 0 |
| ISR | ISR shrink/expand | No sustained oscillation |
| Broker load | CPU, heap, GC, request handler idle | Headroom remaining |
| Disk | Used bytes, IOPS, latency, queue depth | Below thresholds |
| Network | Ingress/egress, packet drops, retransmits | No congestion |
| Leader | Leader count/bytes per broker | No abnormal concentration |
| Client | Produce/fetch p95/p99 | Within SLO |
| Consumer | Lag and end-to-end processing age | No sustained growth |
| KRaft | Quorum leader, voter lag, and metadata replication | Stable |

Some metrics have different names depending on the exporter and version. Standardize dashboards around the JMX sources/exporters in use.

### 14.1. When to pause or slow down

Pause adding further batches or lower the throttle when:

- ISR shrinks increase continuously.
- Under-replicated partitions grow instead of decreasing.
- Destination brokers show high disk latency/queue depth.
- Produce p99 or consumer lag breaches SLO.
- Network saturation or packet loss occurs.
- Controller quorum or broker registration becomes unstable.
- Destination broker disk headroom is no longer sufficient.

Do not wait for partitions to go offline before acting. Leading indicators such as disk queue, replica lag, and request queue enable earlier intervention.

## 15. Handling Slow or Failed Reassignments

| Symptom | Possible cause | Remediation |
|---|---|---|
| New broker does not appear | Wrong node.id, cluster ID, listener, or controller connection | Check configs, registration, and broker logs |
| Broker joined but has no replicas | Reassignment not run or topic outside scope | Check plan and assignments |
| Reassignment runs very slowly | Low throttle, disk/network bottleneck, or large partitions | Check replica lag and raise throttle cautiously |
| ISR shrink | Follower falling behind leader, disk/network error | Reduce batch size, investigate broker/follower |
| New broker disk fills quickly | Plan moved too many replicas or high retention | Stop next batch and recalculate capacity |
| Produce latency increases | Replication traffic competing with client requests | Lower throttle and reduce reassignment concurrency |
| Consumer lag increases | Broker fetch slowed or downstream loaded | Check fetch latency and downstream systems |
| Incorrect rack placement | Missing/wrong `broker.rack` or invalid plan | Fix inventory and reassignment plan |
| Verify reports still ongoing | Replicas have not caught up or broker unstable | Check ISR, replica fetchers, and disk |
| Leader skew after reassignment | Preferred replica distribution or election not aligned | Evaluate leader bytes and run selective election |
| Controller quorum unstable | Independent network or controller issue | Stop change and restore quorum health |
| Reassignment timeout | CLI lost response or cluster busy | Check actual state before retrying |

### 15.1. Timeout does not mean the request did not run

If the CLI disconnects after sending `--execute`, the controller may already have accepted the reassignment. Before re-running:

1. Run `--verify` with the exact reassignment file.
2. Check current partition assignments.
3. Check broker logs and controller state.
4. Determine whether the reassignment is running, finished, or failed.
5. Resubmit only after understanding the current state.

Do not blindly repeat `--execute` without knowing whether the previous request was applied.

## 16. Rollback and Handling New Broker Failures

Rollback must be based on the assignment snapshot and actual state, not solely on the initial plan file.

### 16.1. Before executing

If the plan has not been executed yet, you can modify or discard the plan file with no cluster impact. Verify no other reassignment is running.

### 16.2. While reassignment is running

If adverse load or instability on the new broker is detected:

- Stop expanding to subsequent batches.
- Lower the throttle if needed.
- Gather reassignment status and ISR state.
- Identify which replicas finished copying and which are catching up.
- Choose to continue, adjust the plan, or reverse based on actual state.

Do not arbitrarily delete log directories or shut down brokers while they hold needed replicas.

### 16.3. Reassigning back to the old assignment

If you must revert, use the saved assignment snapshot to create a reverse reassignment. Execute it in batches with throttling just like a new move.

Reverting also generates replication traffic and can raise client latency. Never assume rollback is always fast or risk-free.

### 16.4. New broker loses connectivity

If the new broker disconnects after receiving replicas:

- Check broker process, disk, network, and controller registration.
- Identify under-replicated or under-min-ISR partitions.
- Do not remove replica assignments immediately if the broker can recover quickly.
- Restore the broker or move replicas to other brokers under a controlled plan.
- Verify ISR and durability before proceeding.

Once the new broker is included in a replica set, the cluster may rely on it to maintain RF. Shutting down the broker does not immediately move replicas elsewhere.

## 17. When Is Decommissioning a Broker Allowed?

This lesson focuses on adding brokers, though some expansions accompany replacing old brokers. Remove an old broker only after all replicas have been moved off and zero dependent resources remain.

Checklist before decommissioning:

1. Zero partition replicas remain on the broker to be removed.
2. Zero leaders remain on that broker.
3. Reassignment `--verify` is complete.
4. ISR and min ISR are stable.
5. No log directories hold active replicas in use.
6. The broker is no longer referenced in connector/client configs.
7. The broker is not part of the controller quorum unless following a separate controller procedure.
8. Inventory, monitoring, and automation are updated.
9. A rollback or restore path exists if leftover replicas are discovered.
10. Change approval and maintenance window are in place.

Use `kafka-log-dirs` and topic descriptions to confirm. Do not rely solely on the broker process being stopped or no longer serving client requests.

## 18. Sample Cluster Expansion Runbook

### Phase A — Preparation

- Define capacity goals and new broker IDs.
- Confirm cluster health, KRaft quorum, and baseline SLOs.
- Verify rack, disk, network, and security settings.
- Save a snapshot of replica assignments.
- Prepare configs, certificates, secrets, and log directories.
- Define batch size, throttle, and abort thresholds.

### Phase B — Join Broker

- Deploy compatible binaries.
- Format only the new log directories per existing KRaft procedure.
- Start the broker.
- Verify registration, listeners, rack, and storage.
- Monitor broker health before reassignment.

### Phase C — Reassignment

- Create `topics-to-move` JSON.
- Generate the proposed assignment.
- Review RF, rack, disk, and leader placement.
- Execute a small batch with throttling.
- Monitor ISR, disk, network, latency, and lag.
- Verify batch completion before moving to the next batch.

### Phase D — Completion

- Inspect replica assignments and log directories.
- Check ISR, under-replicated, and offline partitions.
- Check leader distribution.
- Evaluate client SLOs and capacity headroom.
- Update inventory, dashboards, and runbooks.
- Close the change once stable through the defined observation window.

## 19. Production Checklist

Before adding a broker:

1. Capacity rationale supported by metrics and workload forecasts.
2. Current cluster healthy, zero offline partitions or ISR instability.
3. KRaft quorum has a leader and stable metadata replication.
4. New broker ID/`node.id` is unique.
5. Quorum mode and `process.roles` match the existing cluster.
6. Listeners, `advertised.listeners`, DNS, and certificate SANs are accurate.
7. TLS/SASL, principal mappings, and authorizer configured.
8. `broker.rack` accurately reflects the fault domain.
9. Disks, mounts, permissions, IOPS, and network verified.
10. Storage formatting run only on new, empty log directories.
11. Baseline and pre-change assignment snapshot captured.
12. Owner, approval, maintenance window, and rollback decision points defined.

Before reassignment:

13. Only in-scope topics/partitions selected.
14. Target replication factor preserved.
15. Replica lists contain no duplicate brokers and obey rack placement.
16. Destination brokers have sufficient disk/network headroom.
17. Batch size and throttle defined.
18. Dashboards ready for ISR, disk, network, latency, and consumer lag.
19. Timeout and broker failure handling plan ready.
20. Snapshot available to construct a reverse reassignment.

After reassignment:

21. Verify confirms reassignment complete.
22. Replica assignments and log directories match the plan.
23. ISR stable with zero under-replicated/offline partitions.
24. No partitions below min ISR.
25. Reasonable leader distribution.
26. Producer/consumer SLOs back to baseline.
27. New broker retains capacity headroom.
28. Inventory, alerts, and runbooks updated.

## 20. Hands-On Exercises

### Exercise 1: Add a broker-only node in a KRaft lab

1. Stand up a KRaft cluster with an existing controller quorum.
2. Prepare a broker-only node with a new `node.id`.
3. Configure controller connection, client/internal listeners, and rack.
4. Prepare new, empty log directories.
5. Format using the lab's cluster ID and quorum mode.
6. Start the broker.
7. Verify broker registration and metadata.
8. Explain why controller quorum membership is unchanged when adding only a broker-only node.

### Exercise 2: Generate a reassignment plan

1. Create topic `orders-lab` with multiple partitions and RF=3.
2. Save the current assignment.
3. Create `topics-to-move.json`.
4. Run `--generate` with the new broker included in the broker list.
5. Review the proposed JSON.
6. Check RF, rack, and broker load.
7. Edit the assignment to avoid concentrating large partitions on a single broker.

### Exercise 3: Execute with throttling

1. Select a small batch.
2. Execute with a low throttle in the lab environment.
3. Track reassignment progress.
4. Observe ISR and replica fetcher lag.
5. Try raising the throttle while the cluster has headroom.
6. Compare before/after throughput and latency.
7. Verify batch completion.

### Exercise 4: Simulate a new broker failure

1. Start reassigning a group of partitions.
2. In the lab, disconnect the new broker.
3. Observe under-replicated partitions and ISR.
4. Identify affected partitions.
5. Restore the broker or create a reverse reassignment.
6. Verify ISR and min ISR return to normal.
7. Document the rollback decision.

### Exercise 5: Evaluate leader and rack placement

1. Set up brokers across three racks.
2. Create a topic with RF=3.
3. Inspect replica placement.
4. Execute a rack-aware reassignment.
5. Check leader count and leader bytes.
6. Run selective preferred leader election if needed.
7. Confirm no ISR loss or durability violation occurred.

### Exercise 6: Write a runbook

1. Document preflight commands and metrics.
2. Document the broker config checklist.
3. Document generate/execute/verify commands.
4. Define batch size and throttle.
5. Define stop thresholds.
6. Write timeout and broker failure procedures.
7. Write rollback steps using the assignment snapshot.
8. Define change closure criteria.

## 21. Self-Check Questions

1. When should you add a broker rather than only tuning producers/consumers?
2. Why does adding a broker not automatically move existing replicas?
3. How do broker, partition, replica, leader, and ISR differ?
4. What do RF=3 and `min.insync.replicas=2` mean when using `acks=all`?
5. How does reassignment differ from increasing partition count?
6. Why must `node.id` be unique?
7. How do broker-only and combined broker/controller nodes differ in KRaft?
8. Why should you not add a controller when you only want to add a broker?
9. How does `advertised.listeners` affect client connections after bootstrap?
10. How does `broker.rack` affect replica placement?
11. Why do you need an assignment snapshot before reassignment?
12. What is `topics-to-move.json` used for?
13. How do generate and execute differ in role?
14. Why must the proposed assignment be reviewed before executing?
15. How does throttling affect replication and client latency?
16. Which metrics show that reassignment is putting pressure on the cluster?
17. When the CLI times out after execute, why should you not immediately resubmit?
18. When is preferred leader election needed?
19. What must be verified before decommissioning an old broker?
20. What costs and risks can a reassignment rollback incur?

## Conclusion

Scaling a Kafka cluster requires separating two tasks: bringing the new broker into the cluster and moving replicas onto that broker. The new broker must have a unique identity, a KRaft configuration matching the cluster model, appropriate listeners/security, an accurate rack, and prepared storage. Once the broker is recognized by the controller, operators plan reassignments for selected topic/partition groups.

Reassignment must preserve the target replication factor, respect rack awareness, cap speed with throttling, and monitor ISR, disk, network, request latency, and consumer lag. Advance to the next batch only when the current batch is stable. If a timeout or broker error occurs, inspect actual state before retrying or rolling back with the assignment snapshot.

An expansion is complete only when replica placement matches the plan, ISR is stable, zero prolonged offline/under-replicated partitions exist, leader traffic is reasonably distributed, and client SLOs remain met. Update inventory, monitoring, and runbooks so the expanded cluster can be operated reliably long-term.

## Key Terms

| Term | Meaning |
|---|---|
| Broker | A Kafka server that stores and serves partition replicas. |
| Broker ID / node.id | Unique identifier of a Kafka server within the cluster. |
| Partition | Unit of log storage, ordering, and load distribution. |
| Replica | Copy of a partition on a broker. |
| Leader replica | Replica receiving produce requests and serving reads per configuration. |
| Follower replica | Replica fetching data from the leader. |
| ISR | Set of eligible in-sync replicas. |
| Replication factor | Number of replicas assigned to each partition. |
| min.insync.replicas | Minimum ISR count needed to accept writes per durability policy. |
| Reassignment | Changing the list of brokers holding replicas of a partition. |
| Rack awareness | Distributing replicas across racks/fault domains. |
| broker.rack | Property identifying a broker's rack. |
| advertised.listeners | Broker addresses advertised to clients via metadata. |
| KRaft | Kafka architecture managing metadata via a controller quorum. |
| Broker-only | Server running only the broker role in KRaft. |
| Combined role | Server running both broker and controller roles. |
| Throttle | Rate limit on replication/reassignment to protect workloads. |
| Under-replicated partition | Partition whose replicas have not caught up or lack desired ISR state. |
| Offline partition | Partition currently lacking an available leader. |
| Preferred replica | First replica in the assignment list, typically the preferred leader. |
| Headroom | Reserve resource capacity for traffic spikes and recovery. |
