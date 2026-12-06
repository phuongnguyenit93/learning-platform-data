# Broker Replacement, Disk Replacement, and Handling Failed Log Directories

Kafka brokers store partition replicas on disk. When replacing a server, replacing a disk, or recovering from a failed directory in `log.dirs`, the operational goal is to preserve enough data copies, restore replicas to an in-sync state, and return the broker to the cluster without unintended data loss.

Three scenarios must be distinguished:

- **Replacing a host while keeping broker identity**: the new machine reuses the old broker's `node.id`, cluster assignments stay unchanged, and missing replica data is synchronized from healthy leaders.
- **Replacing a broker with a new node.id**: add a new broker, move replicas via partition reassignment, verify ISR, and only then remove the old broker.
- **Replacing one log directory/disk**: the broker may continue running with healthy directories; move replicas off the failing disk or recover them from other replicas before swapping the drive.

Never delete log directories, reformat storage, or start two machines with the same `node.id` without verifying data copies and cluster state. A seemingly simple disk cleanup can destroy the last remaining copy of a partition.

## 1. Where Does Kafka Store Data?

Each topic partition is an independent log. The broker stores partition segments and indexes in one of the directories declared by `log.dirs`.

~~~properties
node.id=2
process.roles=broker
log.dirs=/data/kafka-1,/data/kafka-2
~~~

With this configuration, the broker can store replicas across both mount points. Kafka distributes new replicas among directories using the active log directory selection mechanism; each specific partition replica resides in one directory at a time.

Common files found inside a partition directory:

| File | Role |
|---|---|
| `00000000000000000000.log` | Segment containing records by offset |
| `.index` | Offset index for locating record positions |
| `.timeindex` | Timestamp index |
| `.txnindex` | Transaction index when needed |
| `leader-epoch-checkpoint` | Leader epoch metadata used during recovery |
| `partition.metadata` | Partition replica metadata on supported versions |

Never delete individual `.log`, `.index`, `.timeindex`, or checkpoint files to "fix" a partition. These files are interdependent; improper deletion can cause data loss or recovery failures.

### Distinguishing log.dirs and metadata.log.dir in KRaft

`log.dirs` holds broker topic partition data. `metadata.log.dir` stores the KRaft controller metadata log. If not configured separately, the metadata log location depends on storage configuration and node roles for that Kafka version.

Do not treat the metadata log like ordinary topic data. On controllers or combined broker/controller nodes, metadata storage failures can impact the metadata quorum and cluster-wide management. Controller replacement procedures must account for quorum membership rather than merely moving partition replicas as in broker-only replacement.

## 2. Deciding Whether to Replace a Broker with the Same or a New node.id

Before taking action, choose the replacement strategy:

| Approach | Identity | Partition assignment | When appropriate |
|---|---|---|---|
| Replace host, keep `node.id` | Preserved | Preserved | Old machine failed; new machine takes over the exact broker slot |
| Replace with a new broker | Uses new `node.id` | Reassign replicas to new broker | Cluster expansion or replacing a broker with an identity change |
| Replace a disk on a broker | `node.id` unchanged | Preserved or replicas moved between log dirs | Only one mount point failed |

For a broker-only node in KRaft, `node.id` is the broker's identity. The replacement broker must use the exact cluster ID of the existing cluster. Never create a new cluster by formatting with a different cluster ID.

If the node runs `process.roles=broker,controller` or `process.roles=controller`, node replacement also involves the metadata quorum. Static quorums require updating voter configuration per the appropriate procedure; dynamic quorums require changing membership via tools/APIs for the running version. Never apply a broker-only runbook verbatim to a controller.

## 3. Preflight Before Replacing a Broker or Disk

Record configuration and state before stopping the machine:

- `node.id`, `process.roles`, cluster ID, `broker.rack`.
- Listeners, advertised listeners, TLS/SASL, and replication configuration.
- `log.dirs`, `metadata.log.dir`, filesystems, and mount points.
- Topic/partition replicas currently residing on the broker.
- Leaders, replica assignments, and ISR of each partition.
- Offline partitions, under-replicated partitions, and active reassignments.
- Free space, inodes, IOPS, latency, and SMART status of disks.
- Backups/snapshots or independent data copies if required by policy.

Inspect broker partitions:

~~~bash
bin/kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe
~~~

Inspect consumer groups and lag if workloads are active:

~~~bash
bin/kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --all-groups --describe
~~~

Inspect broker log directories:

~~~bash
bin/kafka-log-dirs.sh --bootstrap-server kafka-1:9092 \
  --describe --broker-list "1,2,3"
~~~

Check KRaft metadata quorum status:

~~~bash
bin/kafka-metadata-quorum.sh --bootstrap-server kafka-1:9092 \
  describe --status
~~~

Before swapping drives or wiping old data, confirm each partition has at least one other healthy replica containing the data to preserve. If a partition's only remaining copy sits on the broker/disk about to be replaced, stop the procedure and recover or back up that copy first.

## 4. Replacing a Host While Keeping the Same node.id

This approach fits when the old host failed and the new host will assume the exact broker identity. The steps below assume a broker-only node; controller nodes require a dedicated quorum procedure.

### Step 1: Fence the old machine

Ensure the old broker process is stopped and cannot restart automatically. Never allow two hosts to run with the same `node.id`; the new broker could be fenced or register erratically.

If the old host is reachable, stop Kafka cleanly. If it lost power, confirm infrastructure has fenced the VM/instance or network identity before bringing up the new host.

### Step 2: Confirm healthy data copies remain

Check ISR and offline partitions. If the old broker holds the only replica with the latest data for any partition, do not format or discard the old drive. Prioritize recovering the old disk/host or taking a forensic copy before attempting recovery.

With RF=3, the remaining two replicas in ISR can normally serve data and synchronize the new replica. However, inspect every partition; RF=3 does not guarantee every partition actually had two healthy replicas at the moment of failure.

### Step 3: Prepare the new host

Deploy the exact:

- Kafka version and configuration compatible with the cluster.
- Same `node.id` as the replaced broker.
- Same `process.roles=broker` if broker-only.
- Appropriate listeners, advertised listeners, rack, and security configs.
- Mount points and `log.dirs` with write permissions and sufficient capacity.
- Cluster ID of the existing cluster.

Do not blindly copy `meta.properties` from the old disk without understanding directory IDs and storage state. For fresh disks, prepare storage per KRaft instructions for your exact version, using the existing cluster ID and without initializing a new quorum/cluster.

Example formatting storage for new log directories, performed only on empty directories after confirming replicas can be rebuilt from other brokers:

~~~bash
bin/kafka-storage.sh format \
  --cluster-id <EXISTING_CLUSTER_ID> \
  --config config/server.properties \
  --no-initial-controllers
~~~

This example illustrates a broker-only node joining an existing KRaft cluster in releases supporting `--no-initial-controllers`. Depending on the Kafka release, syntax and metadata quorum bootstrap options during format may differ. Follow KRaft guidance for your deployed version; never use options that create a standalone/initial quorum when joining an existing cluster. Never run format on directories still containing data needing recovery.

### Step 4: Start the new broker

Start the broker and watch logs. The broker must register with the cluster, connect to the controller, receive partition assignments, and start fetching missing replicas.

~~~bash
bin/kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic orders.events

bin/kafka-log-dirs.sh --bootstrap-server kafka-1:9092 \
  --describe --broker-list "2"
~~~

Wait for replicas to synchronize, ISR to return to desired levels, and zero unexpected offline partitions. Do not declare success merely because the Kafka process is running or its port is open.

### Step 5: Post-replacement verification

- New broker appears with the expected node ID.
- Replicas on the new broker show `error: null` in log-dir descriptions.
- Partition leader/replica assignments match expectations.
- Under-replicated partitions return to 0 after recovery finishes.
- Producers/consumers operate normally and lag returns to normal.
- No recurring storage, authentication, or registration errors appear.

## 5. Replacing a Broker with a New node.id

If the replacement broker uses a different identity, replicas must be moved off the old broker. Do not simply add the new machine and power off the old one; the cluster may still hold assignments pointing to the old broker.

### Step 1: Add the new broker

Provision the new broker with an unused `node.id`, the same cluster ID, and appropriate listeners, rack, and storage capacity. Start it and confirm it registers with the cluster.

### Step 2: Create the list of topics to move

Create `topics-to-move.json`:

~~~json
{
  "topics": [
    { "topic": "orders.events" },
    { "topic": "payments.events" }
  ],
  "version": 1
}
~~~

Generate a reassignment plan to distribute replicas across the target broker list. For example, old broker is 2; selected target brokers are 1, 3, and 4:

~~~bash
bin/kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1:9092 \
  --topics-to-move-json-file topics-to-move.json \
  --broker-list "1,3,4" \
  --generate
~~~

`--generate` prints a proposed plan and the current assignment. Save the new plan JSON into a separate file, review every partition to ensure no replicas are unintentionally dropped, and verify target broker capacity.

### Step 3: Execute reassignment

Example reviewed `reassignment.json`:

~~~json
{
  "version": 1,
  "partitions": [
    {
      "topic": "orders.events",
      "partition": 0,
      "replicas": [1, 3, 4]
    }
  ]
}
~~~

Execute:

~~~bash
bin/kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --execute
~~~

Kafka creates new replicas and synchronizes data before finalizing assignment changes. Reassignment consumes network and disk I/O and can impact workload latency. For large clusters, apply throttling and split into batches per your CLI version's guidance; do not move all replicas at once if brokers are near thresholds.

### Step 4: Monitor and verify

~~~bash
bin/kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --verify
~~~

Also check `kafka-topics --describe`, ISR, offline partitions, and broker disk space. Stop the old broker only after all retained partitions have new assignments, target replicas are in sync, and zero replica assignments point to the old broker.

### Step 5: Decommission the old broker

After verification:

1. Check all topic assignments and related internal topics.
2. Confirm the old broker has zero assigned replicas.
3. Stop the old broker.
4. Revoke DNS, certificates, secrets, and access to the old host per infrastructure procedures.
5. Monitor the cluster after the broker leaves.

Do not delete old data until the observation window and retention/rollback policies permit.

## 6. Replacing One Disk in a Multi-log.dir Broker

With JBOD, a broker can use multiple log directories across multiple volumes. If one disk shows signs of failure yet remains readable, moving replicas off that volume before swapping the drive is usually safer than waiting for total disk failure.

Suppose:

~~~properties
log.dirs=/data/kafka-a,/data/kafka-b,/data/kafka-c
~~~

Drive `/data/kafka-b` shows SMART warnings or abnormal latency spikes. Procedure:

1. Check which partition replicas reside on `/data/kafka-b`.
2. Confirm target log directories have sufficient free space.
3. Move replicas off `/data/kafka-b` to healthy log directories on the same broker or to other brokers.
4. Monitor copy/recovery progress and ISR.
5. Confirm no retained replicas remain on the old volume.
6. Stop the broker as planned, remove/replace the volume, and mount the new volume at the exact path.
7. Check filesystem, ownership, permissions, and capacity.
8. Start the broker and verify log directories and partition health.

### Checking which directory holds a replica

~~~bash
bin/kafka-log-dirs.sh --bootstrap-server kafka-1:9092 \
  --describe --broker-list "2" \
  --topic-list orders.events
~~~

The output breaks down by broker and log directory, showing partition, size, offset lag, future replica status, and any error. Cross-check the actual path against `log.dirs` before detaching the volume.

### Moving replicas between log directories

The Kafka Admin API provides `alterReplicaLogDirs` to request moving a replica to another log directory on the same broker. Illustrative Java example:

~~~java
import java.util.Map;
import java.util.Properties;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.common.TopicPartitionReplica;

Properties props = new Properties();
props.put("bootstrap.servers", "kafka-1:9092");

try (Admin admin = Admin.create(props)) {
    TopicPartitionReplica replica =
        new TopicPartitionReplica("orders.events", 0, 2);

    admin.alterReplicaLogDirs(
        Map.of(replica, "/data/kafka-c")
    ).all().get(30, TimeUnit.SECONDS);
}
~~~

This command submits the move request; it does not prove data transfer has finished. Continue polling `describeReplicaLogDirs` or `kafka-log-dirs.sh --describe` to confirm the replica now resides at the new path and no future replica is still copying. The API requires appropriate administrative permissions, and the target log directory must be listed in the broker's `log.dirs`.

If the disk has already failed and replicas on it are unreadable, local replica movement may not succeed. In that case, rebuild replicas from a healthy broker via partition reassignment or an appropriate recovery procedure. Do not assume Kafka can copy data from a dead volume.

## 7. Handling a Failed Log Directory While the Broker Is Running

In multi-`log.dirs` setups, Kafka can mark a log directory offline upon encountering I/O errors. Partition replicas stored in that directory may become offline, while the broker keeps serving replicas in other healthy directories. Exact behavior depends on the error type, node role, and Kafka version.

Common symptoms:

- Broker logs report `KafkaStorageException`, `StorageException`, or I/O errors.
- `kafka-log-dirs.sh --describe` returns an error for a path.
- Some partition replicas show an offline log directory.
- `OfflineLogDirectoryCount` increases.
- `UnderReplicatedPartitions` rises or consumers/producers report errors for affected partitions.
- Broker shuts down if no usable log directories remain or the error impacts metadata storage.

### Remediation workflow

1. Identify the exact failing path and the partition replicas stored on it.
2. Check filesystem, kernel logs, SMART, mount status, inodes, and permissions.
3. Determine whether the broker still has healthy log directories.
4. Check whether each partition has healthy replicas on other brokers.
5. If the disk is still readable, prioritize moving replicas off the failing path.
6. If the disk is unreadable, recover replicas from healthy brokers via reassignment.
7. Once all needed replicas are recovered, stop the broker and replace the volume.
8. Restart, then verify log directory status, ISR, and broker metrics.

If the error occurs on a controller/combined node and the failing path is `metadata.log.dir`, stop broker-only procedures. Protect the metadata quorum and recover per the KRaft controller procedure for your deployed version.

## 8. When a Broker Loses All Log Directories

If every directory in `log.dirs` on a broker goes offline, the broker may be unable to keep serving. Do not repeatedly restart by deleting directories or formatting storage to "clean up."

Handling sequence:

1. Fence the broker if the process is restart-looping or the filesystem is corrupted.
2. Preserve any still-readable drives; take snapshots/clones if forensic recovery might be needed.
3. Check offline partitions and cluster ISR.
4. Identify which partitions still have healthy replicas on other brokers.
5. Restore filesystems/volumes or replace the broker with the same identity when appropriate.
6. If needed, reassign to build new replicas from healthy data sources.
7. Reopen traffic only once partitions have valid leaders and ISR satisfies durability policy.

If a partition has no remaining replica holding the needed data, Kafka cannot reconstruct lost records from metadata alone. Restore from backups/upstream sources or accept data loss per business decision. Unclean leader election can select an out-of-sync replica and discard previously acknowledged records; do not enable it as a default fix.

## 9. Distinguishing Offline Replica, Under-Replicated, and Offline Partition

| State | Meaning | Severity |
|---|---|---|
| Offline log directory | Broker cannot use one storage path | May affect a subset of partitions on the broker |
| Offline replica | Replica unavailable on broker/path | Partition may still have a leader and other replicas |
| Under-replicated partition | ISR count is below replica assignment | Data can still be served, but redundancy is reduced |
| Offline partition | No available leader | Clients cannot normally read/write the partition |
| Under-min-ISR | ISR is below `min.insync.replicas` | Producers using `acks=all` may have writes rejected |

A partition can be under-replicated while still having a leader serving traffic. An offline partition is more severe because no leader exists to serve clients.

## 10. Post-Replacement Checks

Verification checklist:

- Broker registered with exact cluster ID and `node.id`.
- Listeners/advertised listeners and security handshakes work.
- All expected `log.dirs` report healthy.
- `kafka-log-dirs.sh` reports no errors on the new path.
- No retained replicas remain on the old disk.
- Partition leader and replica assignments are accurate.
- ISR returned to required levels.
- Offline partitions equal 0.
- Under-replicated partitions return to 0 after catch-up.
- Producers with `acks=all` write successfully.
- Consumers resume from proper offsets with stable lag.
- Kafka Streams state store/changelog restoration completes if tasks moved hosts.
- Kafka Connect source/sink tasks run without recurring errors.
- Disk utilization, IOPS, network, and request latency are normal.

Consolidated check commands:

~~~bash
bin/kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --under-replicated-partitions

bin/kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --unavailable-partitions

bin/kafka-log-dirs.sh --bootstrap-server kafka-1:9092 \
  --describe --broker-list "1,2,3"
~~~

Option names and filtering capabilities can vary by Kafka version; check `--help` for your running distribution if the CLI rejects an option.

## 11. Operations to Avoid

| Operation | Risk |
|---|---|
| Formatting a disk before verifying other replicas | Destroys the last copy of data |
| Running two brokers with the same `node.id` | Broker fencing, registration conflicts, or instability |
| Changing cluster ID during host replacement | Node no longer belongs to the existing cluster |
| Manually deleting partition directories on a running broker | Metadata/log inconsistency and data loss |
| Deleting all `log.dirs` to fix a single disk error | Loses all local replicas |
| Shutting down the old broker before reassignment finishes | Replica assignments still point to an inactive broker |
| Enabling unclean leader election to bring partitions online | May lose records absent on the elected replica |
| Unmounting a volume while the broker is still writing | Segment/index corruption and filesystem errors |
| Mounting the wrong path and starting Kafka | Kafka may write onto the root filesystem at the mount point |

In particular, verify mount points before starting a broker. If a volume is not mounted, `/data/kafka-b` may still exist on the root filesystem; Kafka could write data there, only for it to be hidden when the real volume is later mounted over it.

## 12. Compact Runbook

~~~mermaid
flowchart TD
    A["Detect broker/disk failure"] --> B["Fence and determine scope"]
    B --> C["Check ISR, offline partitions, log dirs"]
    C --> D{"Healthy data copy remains?"}
    D -->|No| E["Preserve disks/backups, halt replacement"]
    D -->|Yes| F{"Replace host or only disk?"}
    F -->|Host, keep node.id| G["Prepare new host and storage with same cluster ID"]
    F -->|New broker node.id| H["Add new broker, reassign"]
    F -->|Single log dir| I["Move replicas off failing volume"]
    G --> J["Start and catch up replicas"]
    H --> K["Verify reassignment and ISR"]
    I --> L["Replace volume, mount, and verify"]
    J --> M["Health checks"]
    K --> M
    L --> M
    M --> N["Close incident and save audit"]
~~~

When an incident occurs, record timestamps, broker/node IDs, failing paths, affected partitions, before/after ISR, commands run, and verification results. This log helps distinguish hardware faults, mount misconfigurations, storage failures, and replication issues in future investigations.

## 13. Self-Check Exercises

1. How does `log.dirs` differ from `metadata.log.dir` in KRaft?
2. When should you replace a host while preserving `node.id`?
3. Why must you confirm ISR before formatting storage on an old broker?
4. When replacing a broker with a new `node.id`, why is replica reassignment required?
5. How can you determine which log directory holds a partition replica?
6. What is `alterReplicaLogDirs` used for, and why must you verify after submitting the request?
7. Distinguish offline log directory, under-replicated partition, and offline partition.
8. Why must mount points be checked before starting a broker?
9. Why should unclean leader election not be enabled as a default fix?
10. When a broker is also a controller in KRaft, why is a separate quorum procedure required?

## Conclusion

Replacing brokers, swapping disks, and handling failed log directories must all begin by identifying where healthy copies of the data reside. Replacing a host with the same `node.id` preserves assignments, provided the old host is fenced and new storage uses the exact cluster ID. Replacing with a new broker ID requires reassignment and ISR verification before decommissioning the old broker. Replacing one disk in a JBOD array requires moving or rebuilding replicas off the failing volume before removing the drive.

In KRaft, distinguish broker data logs from the controller metadata log. Never format storage, delete partition directories, or enable unclean leader election merely to turn the cluster "green" again. Close an incident only when brokers, log directories, replicas, ISR, and clients all operate properly, data is preserved per durability policy, and all changes are documented.
