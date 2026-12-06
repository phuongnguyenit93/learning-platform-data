# Full disks, offline replicas, and loss of controller quorum

In an Apache Kafka cluster, full log disks, lagging replicas, and loss of controller quorum majority can occur simultaneously. They impact distinct layers of the system: storage capacity, data replication, and cluster metadata management. Safe recovery requires first identifying which layers are failing, which nodes remain alive, and which nodes still retain valid data copies.

This lesson focuses on Kafka running KRaft, where controllers maintain metadata via a Raft quorum. Example commands use Kafka CLI on Linux; script names and certain flags vary across versions, so verify `--help` for your deployed Kafka release before running in production.

## 1. Distinguishing the three incidents

| Incident | Affected component | Typical symptoms | Primary risk |
|---|---|---|---|
| Full disk | Broker log directories or controller metadata log directory | `No space left on device`, offline log directory, record write failures | Broker cannot append records; replicas or partitions may go offline |
| Offline replica | A replica stops or cannot sync with the leader | ISR shrinks, `UnderReplicatedPartitions` rises, replica fetch errors | Reduced redundancy; producers may get write rejections if ISR drops below threshold |
| Loss of controller quorum | Majority of controller voters unreachable or down | Cannot elect controller leader, metadata operations hang or fail | Cannot manage metadata stably; failover and cluster state changes are restricted |

These three phenomena can be linked yet are not identical. For example, a full disk on a broker forces replicas on that broker offline. If that broker is also a controller voter in a combined broker/controller KRaft deployment, the storage failure can cost the quorum a vote. Conversely, a replica going offline due to a network outage does not mean a disk is full.

Kafka may continue serving partial read/write traffic during certain controller quorum outages if brokers still retain metadata and active leaders remain up. However, electing new leaders, registering brokers, updating metadata, and modifying partitions can be impacted. Never treat a few succeeding requests as proof the cluster has recovered.

## 2. Assessing blast radius before acting

When an alert fires, establish scope first:

1. How many brokers and controllers are alive? Distinguish a running process from a node reachable on the right listener.
2. Is the incident isolated to one broker, one log directory, one rack, or multiple nodes simultaneously?
3. Are any partitions leaderless, or are replicas merely lagging behind leaders?
4. How many replicas remain in ISR, and has any partition dropped below `min.insync.replicas`?
5. Does the controller quorum have a leader, is the high watermark advancing, and are voters keeping up with the log?
6. Which errors are producers seeing: timeouts, `NOT_ENOUGH_REPLICAS`, `NOT_ENOUGH_REPLICAS_AFTER_APPEND`, metadata errors, or connection failures?

Never perform a simultaneous cluster-wide restart of brokers or controllers before knowing which nodes hold the newest data. Bulk restarts can knock out quorum further, complicate leader elections, and wipe diagnostic traces.

## 3. Reading critical metrics and states

Useful metrics typically include:

| Metric or state | Interpretation |
|---|---|
| `OfflinePartitionsCount` | Partitions currently lacking an available leader; any value above 0 demands top priority |
| `UnderReplicatedPartitions` | Partitions with fewer replicas in ISR than configured replication factor |
| `UnderMinIsrPartitionCount` or version-equivalent metric | Partitions with ISR below `min.insync.replicas`; exact metric name varies by version and monitoring stack |
| `IsrShrinksPerSec` | Rate of ISR shrinkage; sudden spikes usually indicate disconnected or lagging replicas |
| `IsrExpandsPerSec` | Rate of ISR expansion as replicas catch up |
|Disk usage and inode usage| Remaining bytes and inodes per filesystem hosting logs or metadata |
| KRaft quorum leader and high watermark | Current controller leader and metadata log position committed by quorum |

Metrics are triage signals, not substitutes for broker/controller logs and per-partition state. A broker process may report alive even while a log directory is marked offline. Likewise, a controller process may stay up yet fail to participate in quorum due to networking, voter configuration, or metadata log errors.

## 4. Handling full disks

### 4.1. Identifying the exact filesystem and directory

Kafka stores partition logs across one or more `log.dirs` paths. KRaft controllers also maintain a metadata log directory; if not configured explicitly, metadata may reside in a version- and config-dependent default path. Inspect the actual filesystem backing each directory rather than checking only `/`.

On Linux, check free space, inodes, and top space consumers:

```bash
df -h
df -i
du -xhd1 /var/lib/kafka
```

Replace `/var/lib/kafka` with your actual `log.dirs` and metadata log paths. If `df -h` shows a full filesystem while `du` across visible files does not account for the space, check for deleted files still held open by a process:

```bash
lsof +L1
```

Log files unlinked from a directory yet still held open continue consuming disk space until the process closes them. Never restart a broker solely to reclaim space before evaluating the impact on replicas and quorum.

Check service and kernel logs to confirm I/O or disk exhaustion errors:

```bash
journalctl -u kafka -n 200 --no-pager
dmesg -T | tail -n 100
```

Systemd unit names may differ. Look for messages like `No space left on device`, `Disk quota exceeded`, mount errors, read-only filesystems, I/O errors, or log directories marked offline.

### 4.2. Distinguishing data logs from metadata logs

- **Data log directories** store partition segments. When a path in `log.dirs` becomes unwritable, the broker can mark that log directory offline, affecting replicas stored there. If all log directories on a broker go offline, the broker may shut down.
- **Metadata log directory** stores the KRaft metadata log on controllers. If this filesystem fills up or becomes unwritable, the controller can fail to append metadata entries or drop out of quorum. On combined-role nodes, a failure can disrupt both data plane and control plane at once.

Never assume `log.dirs` and metadata logs share the same filesystem. Inspect deployed configs, actual mounts, and node startup logs. When sharing findings, include only relevant config lines; never paste passwords or credentials into tickets.

### 4.3. Freeing disk space safely

Prioritize controlled actions:

1. Expand the volume or filesystem per your storage platform's procedure.
2. Clean up temporary files, core dumps, rotated application logs, or non-Kafka artifacts sharing that filesystem.
3. Tighten log rotation for application and OS logs if they consume major space.
4. If Kafka data logs genuinely must shrink, review topic retention policies, segment sizes, and archival requirements; adjust configs in a controlled manner and let Kafka manage segment deletion.
5. Verify inodes, quotas, directory ownership, and mount status after freeing space.

**Never manually delete segment, index, checkpoint, or metadata log directory files to free space.** Direct file deletion can corrupt logs, lose data, or prevent nodes from starting. Never delete `meta.properties`, never reformat storage on a node holding live data, and never run `kafka-storage.sh format` as a full-disk recovery step.

Lowering retention can also delete data consumers have not read yet. Before changing `retention.ms`, `retention.bytes`, or related settings, confirm replay needs, retention SLAs, consumer lag, compliance rules, and backups. Expanding capacity is usually safer when data requirements are unclear.

### 4.4. Confirming broker recovery

Once the filesystem has sufficient space and normal write permissions:

- Check broker logs to verify log directories initialize or return online.
- Verify the broker registers with the cluster and partition metadata updates.
- Verify replica fetchers resume copying data; monitor gradual ISR expansion.
- Monitor `OfflinePartitionsCount`, `UnderReplicatedPartitions`, disk usage, and growth rate.

A newly recovered broker may take substantial time to catch up replicas. Avoid running bulk partition reassignments or restarting other nodes while recovery generates heavy I/O load.

## 5. Diagnosing and recovering offline replicas

### 5.1. Offline partitions vs under-replicated partitions

A partition can still have an active leader while missing one or more replicas from its ISR. In that state, it continues serving requests with reduced redundancy. An offline partition has no available leader at all; this is far more severe because requests targeting that partition fail.

With producer `acks=all`, brokers accept writes only when ISR and `min.insync.replicas` are satisfied. When ISR falls below threshold, producers receive `NOT_ENOUGH_REPLICAS` or `NOT_ENOUGH_REPLICAS_AFTER_APPEND`. This is a durability safeguard; lowering `min.insync.replicas` or switching to `acks=1` just to silence errors increases data-loss risk if the leader fails.

### 5.2. Listing affected partitions and replicas

Connect to a healthy bootstrap broker:

```bash
bin/kafka-topics.sh --bootstrap-server broker-1:9092 --describe --under-replicated-partitions
bin/kafka-topics.sh --bootstrap-server broker-1:9092 --describe --unavailable-partitions
```

If your Kafka release lacks one of those flags, check `kafka-topics.sh --help` and use `--describe` per topic. Inspect `Leader`, `Replicas`, and `Isr`:

- `Leader: -1` indicates the partition currently has no leader.
- `Replicas` lists brokers assigned replicas for that partition.
- `Isr` lists replicas currently considered in sync.
- Brokers present in `Replicas` yet absent from `Isr` require investigation across broker, network, disk, and replica fetchers.

Inspect log directory usage per broker:

```bash
bin/kafka-log-dirs.sh \
  --bootstrap-server broker-1:9092 \
  --describe \
  --broker-list 1,2,3
```

Substitute your cluster's broker IDs. Output shows log directory health and partition replicas stored on each broker. Combine this with broker logs to separate full disks, offline directories, replica lag, and connectivity errors.

### 5.3. Finding why a replica left ISR

Check each affected replica:

1. Is the broker hosting the replica alive and reachable on the internal listener?
2. Does the filesystem hosting the replica have free space and inodes? Is the log directory offline or read-only?
3. Do broker logs show `ReplicaFetcherThread` errors, timeouts, auth/authorization failures, network errors, or I/O errors?
4. Is the replica throttled by bandwidth, CPU, or I/O so it cannot keep up with the leader?
5. Did config changes, rolling restarts, reassignments, or partition expansions occur around the failure time?
6. Are there Kafka version or listener/security mismatches following an upgrade?

Replicas are removed from ISR when they fall behind the leader beyond a configured window, such as `replica.lag.time.max.ms`. Never raise timeouts solely to mask disk or network faults; fix why the replica cannot fetch first.

### 5.4. Bringing replicas back into ISR

Once the broker and log directory stabilize, Kafka usually resumes fetching missing log segments automatically. Monitor replica fetcher logs, lag, ISR, and disk usage. Once a replica catches up to the leader and satisfies sync conditions, it is re-added to ISR.

If replicas must move to other brokers due to hardware failure or uneven load, plan a partition reassignment for the exact partitions and verify target capacity, rack awareness, replication factor, and network load. A two-stage CLI workflow builds a reassignment JSON per your Kafka version's schema, then runs execute and verify:

```bash
bin/kafka-reassign-partitions.sh \
  --bootstrap-server broker-1:9092 \
  --reassignment-json-file reassignment.json \
  --execute

bin/kafka-reassign-partitions.sh \
  --bootstrap-server broker-1:9092 \
  --reassignment-json-file reassignment.json \
  --verify
```

Never apply untested example JSON to a real cluster. Verify partitions, target replicas, free capacity, and rollback plans before executing. Reassignment adds network and disk I/O, so avoid starting it while the cluster suffers severe resource exhaustion or an unstable controller quorum.

Avoid enabling unclean leader election as a default firefighting measure. If an out-of-ISR replica becomes leader, records previously acknowledged on the old leader yet un-replicated to that follower can be lost. Consider it only within a disaster recovery plan with explicit approval for potential data loss.

## 6. Diagnosing controller quorum in KRaft

### 6.1. Understanding quorum and majority

KRaft uses a group of controller voters to replicate the metadata log. A quorum requires a majority of voters alive and able to communicate. For `N` voters, the minimum vote count is:

\[
\text{majority} = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Voters | Minimum voters for quorum | Max tolerable failures |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

This counts voters, not total brokers in the cluster. Broker-only nodes cast no votes in the controller quorum. In combined broker/controller deployments, a node holds partition data while also acting as a voter; losing that node impacts both roles.

Three or five controller voters spread across independent failure domains generally offer better fault tolerance than an even-sized group of similar scale. Still, exact topology must account for racks, zones, networking, and operational capacity. Adding brokers does not automatically add controller votes.

### 6.2. Checking quorum status

If broker listeners remain reachable, run:

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1:9092 \
  describe --status

bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1:9092 \
  describe --replication
```

Some versions or topologies allow bootstrapping directly against the controller listener via `--bootstrap-controller`. Run `kafka-metadata-quorum.sh --help` on your exact version to use the matching endpoint and flags.

Key fields in `--status` include current controller leader, leader epoch, high watermark, and voter/observer lists if displayed by your version. In `--replication`, verify each voter's log end offset advances without severe lag behind the leader.

- No leader: quorum has not elected a leader or lacks a reachable majority of voters.
- Leader exists yet followers lag: check network, disk I/O, metadata log, and controller logs on followers.
- High watermark frozen: metadata log cannot commit new entries; check voter availability and disk write errors.
- CLI fails to connect through brokers: try the controller endpoint per version docs; CLI connection failure alone does not prove quorum loss.

### 6.3. Inspecting configuration and logs on each controller

On each controller node, verify relevant configuration settings:

```properties
process.roles=controller
node.id=1
controller.listener.names=CONTROLLER
listeners=CONTROLLER://controller-1:9093
```

This is an abbreviated example; nodes may use combined roles `broker,controller`. For static quorums, verify `controller.quorum.voters` matches across nodes with exact `node.id`, host, and port. For dynamic quorums on supported versions, check bootstrap controller configs and current membership per that release's docs. Never mix static config rules into a dynamic cluster or vice versa.

Inspect step by step:

- Is the controller process running and bound to the right controller listener?
- Do DNS, routing, firewalls, and security protocols permit bidirectional communication across all voters?
- Does the metadata log filesystem have free space, inodes, proper ownership, and write access?
- Do logs show election errors, request timeouts, auth failures, I/O errors, corruption, or mismatched node/cluster IDs?
- Do all nodes use the exact cluster identity and metadata directory initialized for this cluster?
- Did any node boot from a stale snapshot or old volume, rolling its metadata log backward?

KRaft records storage identity inside `meta.properties`. During investigation, cross-check `cluster.id`, `node.id`, and directory IDs against deployment records. Never hand-edit this file and never copy a metadata directory from another node to replace a broken controller.

### 6.4. Recovering quorum with minimal disruption

1. Identify which voters still retain valid metadata and hold the latest log based on logs, offsets, and replication status.
2. Fix network, DNS, mounts, or disk space on failing voters. If a process crashed for a fixable cause, resolve the cause first, then restart only that node.
3. Bring back recovering voters one by one per your version's runbook, watching leader election and replication at each step.
4. Once quorum elects a leader, confirm high watermark advances and voters catch up before making major metadata changes.
5. Only afterward address data replicas, reassignments, or broker rolling restarts if required.

Never restart all controllers simultaneously. Never arbitrarily delete metadata logs, delete `meta.properties`, reformat storage, change `cluster.id`, add voters by editing config files blindly, or force a stale node into quorum. Those steps can fork cluster identity, erase metadata history, or split node consensus.

If not enough voters retain valid metadata to form a quorum, you are in a disaster recovery scenario. Halt any actions that could overwrite data, preserve disk images and logs, locate recoverable metadata backups, and execute a recovery procedure tailored to your exact Kafka version and topology. There is no universal safe format command for every quorum loss scenario.

## 7. Handling all three incidents occurring together

When a full disk forces replicas offline and also costs the controller quorum majority, prioritize preserving metadata and remaining valid data copies:

1. **Freeze non-essential changes:** pause reassignments, rolling upgrades, topic edits, and deferrable admin ops. Record timestamps, nodes, broker IDs, controller voters, and application errors.
2. **Identify surviving quorum:** list living voters, reachable voters, and nodes with healthy metadata logs. If majority still holds, keep those voters untouched and stable.
3. **Locate full filesystems:** inspect data logs and metadata logs on every node; check bytes, inodes, quotas, mounts, and I/O errors.
4. **Restore minimal disk space:** expand volumes or safely clear non-Kafka files. Never manually delete segment or metadata logs.
5. **Restore controller majority:** bring affected voters back in a controlled sequence; wait for leader and high watermark stability.
6. **Restore brokers and replicas:** verify broker registration, log directories, partition leaders, replica lag, and ISR. Wait for replication to catch up before rebalancing.
7. **Verify applications:** run approved produce/consume tests, confirm `NOT_ENOUGH_REPLICAS` clears, and verify consumers advance offsets.
8. **Monitor post-recovery:** watch disk growth, ISR shrink/expand, offline partitions, quorum replication, request latency, and consumer lag over an extended window.

If maintaining quorum conflicts with preserving data, prioritize data preservation and evidence for controlled disaster recovery. Never force a cluster back online by relaxing durability guarantees without quantifying potential data loss.

## 8. Isolation decision diagram

```mermaid
flowchart TD
    A[Kafka alert triggered] --> B{Controller quorum has leader?}
    B -->|No| C[Inspect voters, network, and metadata log]
    C --> D{Healthy majority available?}
    D -->|Yes| E[Restore failing voters and verify high watermark]
    D -->|No| F[Preserve data; switch to disaster recovery]
    B -->|Yes| G{Any Kafka filesystem full or I/O error?}
    G -->|Yes| H[Inspect data logs and metadata logs]
    H --> I[Free space safely or expand volume]
    G -->|No| J[Inspect replicas and connectivity]
    I --> J
    E --> J
    J --> K{Offline partitions or low ISR?}
    K -->|Yes| L[Restore brokers, log directories, and replica fetch]
    K -->|No| M[Verify produce, consume, and metrics]
    L --> M
```

This diagram shows a general triage sequence. In real incidents, controllers and brokers may need interleaved recovery depending on which nodes run combined roles and what quorum remains.

## 9. Example partition status interpretation

Suppose `kafka-topics.sh --describe` outputs:

```text
Topic: orders  Partition: 4  Leader: 2  Replicas: 1,2,3  Isr: 2,3
```

The partition still has leader broker 2. The replica on broker 1 is missing from ISR, so the partition is under-replicated yet not offline. Inspect broker 1, its replica filesystem, and replica fetcher logs. Once broker 1 recovers and catches up to the leader, ISR can return to `1,2,3`.

If the state is:

```text
Topic: orders  Partition: 4  Leader: -1  Replicas: 1,2,3  Isr: 2
```

The partition has no leader. Only one replica remains in ISR, yet no leader has been elected. Verify replica, broker, and controller states before deciding recovery steps. Never force an out-of-ISR replica to become leader without assessing the risk of losing acknowledged records.

The two snippets above are illustrative examples for reading output, not status from a live cluster.

## 10. Recovery verification checklist

### Storage

- [ ] All filesystems hosting `log.dirs` and metadata logs have free space and inode headroom.
- [ ] No read-only mounts, quotas, or device I/O errors remain.
- [ ] Required log directories are recognized and online on brokers.
- [ ] No segments, indexes, checkpoints, or metadata files were manually deleted.

### Controller and metadata

- [ ] Controller quorum has an elected leader and healthy voter majority.
- [ ] High watermark advances; follower replication shows no abnormal lag.
- [ ] `cluster.id`, `node.id`, and metadata directories match cluster records.
- [ ] No recurring election or controller connection errors in logs.

### Brokers and replicas

- [ ] Required brokers are registered and serving requests.
- [ ] No unplanned offline partitions remain.
- [ ] `UnderReplicatedPartitions` and under-min-ISR counts return to baseline.
- [ ] Replica lag shrinks; ISR expands steadily.
- [ ] No unplanned reassignments are running.

### Applications

- [ ] Producers write successfully under expected durability settings.
- [ ] Consumers read records and steadily advance offsets.
- [ ] No abnormal spikes in retries or timeouts.
- [ ] Dashboards, alerts, and logs reflect healthy recovery state.

## 11. Preventing recurrence

- Configure disk and inode alerts per mount, not only machine-wide totals. Set early warning thresholds leaving enough time to expand volumes or adjust retention.
- Reserve headroom for compaction, segment rolling, reassignments, and recovery. Never operate filesystems near 100% under normal load.
- Isolate or size storage separately for data logs, metadata logs, and OS logs based on workload needs.
- Display `OfflinePartitionsCount`, `UnderReplicatedPartitions`, ISR shrinks, replica lag, and KRaft quorum health alongside disk dashboards.
- Distribute controller voters across independent failure domains; verify quorum after every topology change or maintenance window.
- Rehearse runbooks for losing a voter, losing a broker, and filling a filesystem in staging with synthetic load.
- Plan retention, replication factor, `min.insync.replicas`, producer `acks`, and backups around agreed RPO/RTO targets.
- Document Kafka version, quorum config, node inventory, metadata paths, and recovery steps so on-call responders never have to guess during an incident.

A full disk is a storage resource failure; an offline replica is a replication and redundancy failure; losing controller quorum majority is a metadata coordination failure. Diagnosing each layer accurately, preserving Kafka data intact, and recovering in controlled order lowers the risk of turning an operational incident into data loss or an unbootable cluster.
