# Controlled Shutdown, Rolling Restarts, and Order of Operations

Operating a Kafka cluster often requires stopping brokers for OS maintenance, certificate rotation, configuration updates, or restarts after resource changes. Stopping nodes in the wrong order can cause the cluster to lose partition leaders, drop ISR counts below write thresholds, lose KRaft quorum, or subject clients to prolonged timeouts.

Safe procedures must distinguish three scenarios: **rolling restarts** while the cluster continues serving traffic, **planned full cluster shutdown**, and **cluster startup**. In KRaft, the controller quorum is a separate control plane that must maintain majority. For brokers, partitions must retain replicas in ISR without dropping ISR below `min.insync.replicas` on critical topics.

## 1. Distinguishing Three Operation Types

| Operation | Goal | Operational conditions |
|---|---|---|
| Graceful/controlled shutdown | Stop a broker or process after completing controlled close steps | Clients can retry; other brokers and quorum remain healthy |
| Rolling restart | Restart nodes one by one while the cluster continues serving | Each step drops at most one node/replica set within safe limits; wait for recovery before the next node |
| Full cluster shutdown/startup | Stop and restart the entire Kafka cluster | Downtime accepted; stop clients first, keep controllers up until brokers stop, start controllers before brokers |

Rolling restart is not synonymous with rolling upgrade. Changing binary versions or feature levels requires additional compatibility checks and adherence to the target Kafka version's upgrade guide. Avoid combining major version upgrades, quorum changes, and replication config changes into the same maintenance window without a dedicated plan.

## 2. Two Planes to Keep Safe: Brokers and KRaft Quorum

KRaft Kafka has two related but distinct operational planes:

- **Broker/data plane:** handles Produce/Fetch, stores partition replicas, and serves leader and follower replication.
- **Controller/control plane:** maintains the metadata log, elects the controller leader, and coordinates metadata/partition state.

A node can run `broker`, `controller`, or both (`broker,controller`). Before scheduling, you must know each node's exact roles. Restarting a combined-role node impacts both a broker and a quorum voter simultaneously.

```mermaid
flowchart TB
    subgraph DATA[Broker data plane]
        B1[Broker 1]
        B2[Broker 2]
        B3[Broker 3]
        P[Partition replicas / ISR]
        B1 --- P
        B2 --- P
        B3 --- P
    end
    subgraph CONTROL[KRaft controller quorum]
        C1[Controller voter 1]
        C2[Controller voter 2]
        C3[Controller voter 3]
        C1 <--> C2
        C2 <--> C3
        C1 <--> C3
    end
    C1 -. metadata .-> B1
    C2 -. metadata .-> B2
    C3 -. metadata .-> B3
```

### Controller quorum majority

The quorum requires a majority of configured voters:

\[
Majority = \lfloor N/2 \rfloor + 1
\]

| Voter count | Required majority | Maximum voters that can be lost simultaneously |
|---:|---:|---:|
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

In a rolling restart, the simplest and safest practice is restarting one controller voter at a time. Proceed to the next voter only after the previous node has returned, the quorum has a stable leader, and metadata log replication has caught up.

Do not infer majority from the number of processes running on hosts. Base it strictly on the quorum's actual voter list. Observers do not count toward voter majority.

## 3. Preconditions Before Restarting a Broker

Before each broker restart, verify at minimum:

- All remaining brokers are active and the cluster has zero offline partitions.
- No prolonged under-replicated partitions exist; replicas of critical partitions are in ISR.
- For topics requiring `acks=all`, remaining ISR after stopping the broker will still be at least `min.insync.replicas`.
- No other broker is currently restarting, undergoing rolling maintenance, reassigning partitions, or performing heavy recovery.
- The controller quorum has majority and the metadata log is advancing.
- Remaining brokers have sufficient disk, network, CPU, and capacity to absorb transferred leaders/replication traffic.
- Consumer lag, producer errors, and request latency are within acceptable baseline levels.
- Backups of configs, listeners, ACLs, quotas, topic configs, and a rollback plan are ready.

For example, take a topic with replication factor 3 and `min.insync.replicas=2`. If ISR currently has all 3 replicas, stopping one broker temporarily leaves ISR at 2 and `acks=all` writes continue succeeding. If ISR is already 2 before the restart, stopping another broker drops ISR to 1, below min ISR; `acks=all` writes may be rejected with `NOT_ENOUGH_REPLICAS`.

A topic with replication factor 1 has no replacement replica. When the broker holding that replica stops, the partition becomes unavailable until the broker returns. This limitation cannot be overcome by adding consumers or increasing timeouts.

## 4. Health Check Commands Before Maintenance

Run commands from a host with the Kafka CLI and connectivity to the cluster. Adjust bootstrap endpoints, TLS/SASL client configs, and paths for your environment.

Check KRaft quorum status:

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1.internal:9092 \
  describe --status
```

Check metadata quorum replication:

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1.internal:9092 \
  describe --replication
```

Check under-replicated and unavailable partitions:

```bash
bin/kafka-topics.sh --bootstrap-server broker-1.internal:9092 \
  --describe --under-replicated-partitions

bin/kafka-topics.sh --bootstrap-server broker-1.internal:9092 \
  --describe --unavailable-partitions
```

Check consumer group lag:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server broker-1.internal:9092 \
  --describe --all-groups
```

These commands provide point-in-time snapshots. Monitor repeatedly over an interval to confirm ISR and quorum are stable rather than relying on a single output. On large clusters, `--all-groups` can generate many requests; inspect critical groups individually if needed.

## 5. Graceful Shutdown of a Broker

Graceful shutdown gives a broker the chance to close listeners, stop accepting new requests, finish internal operations, and perform controlled shutdown to transfer partition leadership to eligible replicas whenever possible.

General sequence:

1. Confirm the chosen broker is the only node currently under maintenance.
2. Confirm partition leaders on the broker have other replicas in ISR and the cluster has sufficient capacity.
3. Issue a soft stop signal via the service manager or orchestration platform; the process should receive `SIGTERM` and have adequate shutdown time.
4. Monitor broker logs to confirm controlled shutdown / partition leadership movement and shutdown progress.
5. Wait for the process to exit completely; confirm the broker has left cluster metadata per operational status.
6. Check partition availability, ISR, and request errors on remaining brokers.

Example with systemd:

```bash
sudo systemctl stop kafka
sudo systemctl status kafka
```

For containers, set a termination grace period long enough for the broker to complete shutdown. Verify that the entrypoint forwards `SIGTERM` to the JVM; a shell wrapper that fails to forward signals can cause the JVM to be forcibly killed after timeout.

Do not use `kill -9` as a routine stop method. If graceful shutdown hangs, read logs and identify which partition/replica/network operation is blocking shutdown. Forced termination is a last resort in risk-assessed situations, as the broker may have to perform log and replica recovery on restart.

Controlled shutdown cannot create a replacement replica if a partition has no other replica in ISR. For partitions lacking eligible replicas, fix the replication issue before expecting safe leader transfer.

## 6. Node-by-Node Broker Rolling Restart

This is a sample workflow for broker-only nodes or brokers in a cluster with an independent controller quorum. Each broker must complete restart and replica recovery before moving to the next broker.

```mermaid
flowchart TD
    A[Pre-check cluster and quorum] --> B{ISR, quorum, and capacity healthy?}
    B -- No --> X[Cancel/postpone maintenance and resolve issue]
    B -- Yes --> C[Select one broker]
    C --> D[Graceful stop]
    D --> E[Check leader movement and partition availability]
    E --> F[Restart broker]
    F --> G[Wait for broker registration and replica catch-up]
    G --> H{ISR recovered, URP = 0, quorum stable?}
    H -- No --> I[Hold node, investigate, do not restart next node]
    I --> G
    H -- Yes --> J{More brokers to restart?}
    J -- Yes --> C
    J -- No --> K[Check leader balance and finish]
```

### Detailed steps

**Step 1 — Select a broker.** Prefer a node that is not simultaneously a disk/network bottleneck and does not hold the sole replica of critical data. Check partition leader/replica placement and rack awareness.

**Step 2 — Graceful stop.** Stop the broker via the tested service manager or orchestration method. Monitor logs to confirm controlled shutdown and leader movement.

**Step 3 — Check the cluster while the node is stopped.** Confirm partitions still have leaders, ISR remains sufficient per policy, zero unavailable partitions appear, and request errors stay below thresholds. If a critical topic drops below min ISR, stop the procedure here.

**Step 4 — Restart the broker.** Use the exact existing configuration and data directories. Never format storage, generate a new cluster ID, or delete log directories during a routine restart.

**Step 5 — Wait for replica recovery.** The broker must re-register, and replicas must fetch and catch up with leaders. Proceed only after the broker has rejoined stably, ISR returns to target levels, under-replicated partitions equal 0 (or the approved baseline), and latency/throughput stabilize.

**Step 6 — Move to the next broker.** Repeat from Step 1. Do not restart the next broker just because the previous process came up; wait for replication recovery to complete.

If a broker fails to return or replicas fail to catch up, leave remaining brokers untouched and investigate disk, log recovery, network, authentication, and replication fetchers. Do not continue a rolling restart while the cluster is degraded.

## 7. Rolling Restart of Controller-Only Nodes in KRaft

Controller-only nodes do not serve Produce/Fetch traffic, but they maintain the metadata quorum. Controller restarts should not be judged by broker request rates; monitor leader status, voter membership, metadata log high watermark, and replication progress.

Sequence per voter:

1. Confirm the quorum has a leader and majority.
2. Confirm metadata log replication has no abnormal lag.
3. Stop one controller voter with a graceful signal.
4. Confirm the quorum maintains majority and elects/retains a controller leader.
5. Restart that voter with the exact `node.id`, cluster ID, listeners, and metadata storage.
6. Wait for the voter to rejoin and catch up on the metadata log.
7. Verify stable quorum status/replication before moving to the next voter.

For a 3-voter quorum: stop only one voter, leaving two voters to maintain majority. Never stop the second voter before the first has returned and caught up. If the quorum loses majority, metadata operations can stall and recovery requires dedicated quorum recovery procedures.

Checks after each controller restart:

- Is `LeaderId` valid and stable?
- Does the current voter count match configuration?
- Is the high watermark advancing?
- Has the restarted voter caught up on the metadata log?
- Are brokers still connected to the controller and receiving metadata updates normally?

If the controller leader is restarted, the quorum must elect a new leader. This can cause a brief pause in metadata operations; avoid performing other cluster changes while election/replication is still stabilizing.

## 8. Rolling Restart of Combined Broker/Controller Nodes

In small clusters, nodes may run `process.roles=broker,controller`. Restarting such a node affects both the data plane and a voter in the KRaft quorum.

The workflow must satisfy both simultaneously:

- Remaining brokers have sufficient replicas/ISR and capacity.
- The controller quorum retains majority.
- No second combined-role node is currently restarting.
- Once the node returns, both broker replica recovery and controller metadata catch-up finish before moving to the next node.

With 3 combined nodes, restarting one node leaves 2 voters in the quorum; majority holds. Proceed only after that node restores both roles and the quorum stabilizes. Restarting two nodes simultaneously leaves only one voter and breaks majority.

When designing a restart schedule, count actual voters rather than brokers alone. For dual-role nodes, one maintenance slot consumes both a broker slot and a controller voter slot.

## 9. Planned Full Cluster Shutdown

A full shutdown accepts downtime, yet ordering still matters so clients stop generating load and controller metadata remains available while brokers shut down.

### Step 1 — Stop or drain applications

- Stop accepting new upstream requests or switch the system into maintenance mode.
- Producers flush records awaiting callbacks, then close.
- Consumers stop fetching new records, finish in-flight work, and commit offsets cleanly per application semantics.
- Kafka Streams calls `close()` with an appropriate timeout to finish shutdown/transactions.
- Kafka Connect pauses connectors if you want to preserve task state and avoid ongoing polling/writing during system shutdown; wait until status reflects the paused state.
- Stop Kafka-dependent services such as Schema Registry or REST APIs per dependency plan if required by maintenance.

Do not simply kill client processes immediately if buffered events or incomplete side effects remain. Clarify which events were broker-acknowledged, which were fully processed, and which offsets were committed.

### Step 2 — Stop broker nodes

In clusters with separate controller-only nodes, stop brokers first while the controller quorum remains running. Brokers can be stopped sequentially via graceful shutdown to keep closing controlled; once the cluster is intentionally going completely offline, every partition does not need to retain a leader throughout the whole teardown.

### Step 3 — Stop controller nodes last

Once brokers have stopped, stop controller-only nodes. For the controller quorum, stop voters according to the tested full-shutdown plan; stopping the final voter intentionally brings the quorum offline.

### Combined broker/controller case

If all nodes run both broker and controller roles, there is no separate controller group to stop after brokers. Stop nodes incrementally, maintaining majority during the early steps and intentionally losing quorum majority only as the final step of full shutdown. Document the exact point where the metadata quorum goes offline in the runbook.

## 10. Full Cluster Startup

With separate controller-only nodes:

1. Start controller voters first.
2. Wait for the quorum to reach majority, elect a leader, and stabilize metadata log replication.
3. Start broker nodes.
4. Wait for all brokers to register, partition leaders to be elected, and replicas to catch up.
5. Verify offline partitions equal 0, ISR meets requirements, and under-replicated partitions return to 0/baseline.
6. Start Schema Registry, Kafka Connect, Kafka Streams, and dependent services in dependency order.
7. Re-enable producer traffic and consumer workloads; monitor lag, retries, latency, and error rates.

With combined nodes, start enough nodes to form majority before waiting for the full cluster. For instance, a 3-voter quorum needs at least 2 active nodes for majority; then start the remaining node and wait for broker replication recovery.

Never reformat storage directories when starting an existing cluster. `kafka-storage.sh format` is for provisioning storage on new nodes/clusters or dedicated rebuild procedures; running it accidentally on metadata/log directories holding existing data can destroy cluster identity and data.

## 11. Restoring Preferred Leaders After a Rolling Restart

Controlled shutdown normally transfers partition leadership to another eligible replica. When the broker returns, it may become a follower; the cluster does not necessarily return every partition to its preferred replica immediately.

Once all brokers are healthy, ISR is full, and no significant recovery remains, you can:

- Let the cluster's automatic preferred leader election rebalance per configuration.
- Or run controlled preferred leader election if leadership distribution needs to be restored per replica assignments.

CLI example:

```bash
bin/kafka-leader-election.sh \
  --bootstrap-server broker-1.internal:9092 \
  --election-type preferred \
  --all-topic-partitions
```

Do not run preferred election while brokers are still restarting or ISR is incomplete. Preferred replicas outside ISR cannot be elected; restore replication first. Leader rebalancing can generate extra traffic and brief latency, so observe afterward.

Do not use partition reassignment as a substitute for a routine rolling restart. Reassignment changes replica placement and can generate heavy network/disk traffic; use it only when the real goal is changing replica distribution or removing brokers.

## 12. Conditions That Require Stopping the Procedure

| Signal | Action |
|---|---|
| Controller quorum lacks a leader or majority | Stop maintenance; restore quorum first |
| Offline partitions appear | Do not restart next node; identify replicas/leaders and restore availability |
| Critical topic ISR falls below min ISR | Stop procedure; restore replicas and check write availability |
| Under-replicated partitions rise continuously | Wait/investigate replication, disk, and network; do not stack restarts |
| Broker restart loop or prolonged log recovery | Leave remaining nodes untouched; check storage, permissions, cluster ID, and logs |
| Consumer lag or producer errors breach SLO | Pause next step and assess load/recovery capacity |
| Metadata high watermark stops advancing | Check controller replication and network before continuing |
| Disk nearly full on remaining brokers | Postpone restart; remaining brokers may lack space for replicas/segments |
| Another reassignment or maintenance is running | Wait for completion or coordinate a single unified plan |

The rule is never to consume additional failure budget when the cluster has already lost part of its redundancy. Resume restarts only after the root cause is resolved and preconditions return to acceptable states.

## 13. Pre-, During-, and Post-Maintenance Runbook Checklist

### Before maintenance

- [ ] Specify operation type: rolling restart or full shutdown/startup.
- [ ] List nodes, roles, broker IDs, controller voter IDs, and execution order.
- [ ] Confirm quorum majority, leader, and healthy metadata replication.
- [ ] Confirm offline partitions = 0 and ISR/under-replicated partitions match baseline.
- [ ] Verify `replication.factor` and `min.insync.replicas` of critical topics.
- [ ] Verify capacity, disk, network, and rack placement of remaining nodes.
- [ ] Confirm no overlapping reassignments, recoveries, or maintenance.
- [ ] Record producer/consumer error, latency, throughput, and lag baselines.
- [ ] Back up configurations and confirm rollback/restore procedures.
- [ ] Communicate maintenance window and the person authorized to make go/no-go decisions.

### During rolling restart

- [ ] Restart only one broker or controller voter at a time per failure domain.
- [ ] Use graceful stop and monitor controlled shutdown logs.
- [ ] Verify partition leader movement and controller quorum after stopping.
- [ ] Start the node with exact identity, cluster ID, listeners, and data directories.
- [ ] Wait for broker/voter to rejoin and replication to catch up.
- [ ] Confirm ISR, quorum high watermark, latency, and errors return to baseline.
- [ ] Do not proceed if any safety precondition fails.

### After maintenance

- [ ] All broker/controller nodes registered and stable.
- [ ] Controller quorum has a leader and majority.
- [ ] Zero offline/under-replicated partitions outside accepted baseline.
- [ ] Critical topic ISR satisfies min ISR.
- [ ] Consumer lag stabilized or draining toward target.
- [ ] Producer success rate, request latency, and throughput meet baseline/SLO.
- [ ] Kafka Connect/Streams tasks and state stores ready.
- [ ] Preferred leader distribution checked; rebalance only if needed.
- [ ] Document restart duration, any incidents, and before/after metrics.

## 14. Sample Order of Operations by Topology

| Topology | Rolling restart | Full shutdown | Startup |
|---|---|---|---|
| 3 broker-only + 3 controller-only | Brokers one node at a time; controllers one voter at a time, waiting for recovery/quorum | Stop clients → brokers → controllers | Controllers to majority → brokers → clients |
| 5 broker-only + 5 controller-only | Each group restarts one node at a time; preserve controller majority and broker ISR | Stop clients → brokers → controllers | At least 3 controller voters → brokers → clients |
| 3 combined broker/controller | Restart one node at a time; wait for both broker and quorum recovery | Stop clients → stop combined nodes per plan, quorum loses majority on final steps | Start at least 2 nodes for majority, then remaining node and wait for replication |

This order assumes no pre-existing cluster failures and properly configured quorum/replication. If the cluster has controller observers, cluster links, tiered storage, or custom orchestrators, add those dependencies to the runbook.

## 15. Common Mistakes

- Restarting multiple brokers simultaneously just because each broker has multiple replicas on paper, without checking current ISR.
- Forgetting that `acks=all` combined with `min.insync.replicas` rejects writes when ISR drops below the threshold.
- Restarting two controller voters back-to-back before the first voter has caught up.
- Confusing broker count with controller voter count in combined-role clusters.
- Stopping controllers before brokers during a full shutdown, taking down the metadata control plane while brokers are still closing.
- Starting brokers before the KRaft quorum reaches majority in controller-only topologies.
- Using `kill -9` or overly short container grace periods that prevent controlled shutdown from completing.
- Deleting log directories or formatting storage when only a process restart was needed.
- Running preferred leader election or partition reassignment while ISR has not recovered.
- Marking a node healthy as soon as its process opens a port, even though replicas and metadata logs have not caught up.
- Continuing maintenance while consumer lag, producer errors, or under-replicated partitions are climbing.

## 16. References

- [Apache Kafka 4.4 Operations: Basic Kafka Operations](https://kafka.apache.org/44/operations/basic-kafka-operations/)
- [Apache Kafka 4.4 KRaft Operations](https://kafka.apache.org/44/operations/kraft/)
- [Apache Kafka 4.4 Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/)
- [Apache Kafka 4.4 Metadata Quorum CLI](https://kafka.apache.org/44/operations/kraft/)

Safe controlled shutdown and rolling restarts depend on preserving sufficient ISR for the data plane and majority for the KRaft control plane. During a rolling restart, handle only one node per failure domain and wait for broker replicas or controller voters to catch up before the next step. For full shutdown, stop clients first and brokers before controllers; on startup, restore the controller quorum before brokers and reopen traffic only after partitions, ISR, and consumers have stabilized.
