# Tiered Storage and Remote Storage Requirements

Kafka stores records as partitioned logs on broker disks. This works very well for recent data streams: producers append sequentially to the log, consumers typically read offsets near the tail, and the operating system can serve many reads from the page cache. However, when data must be retained for months, keeping the entire log on broker disks drives up disk costs, cluster size, and recovery time when brokers are replaced or partitions are rebalanced.

**Tiered storage** splits Kafka data into two tiers: a local tier on brokers for serving recent data and a remote tier on external storage systems for keeping older log segments. Consumers continue using the standard Kafka protocol and offsets; the broker decides which tier to read from.

This lesson explains the two-tier architecture, segment lifecycle, remote storage metadata, backend requirements, Kafka 4.4 configurations, and operational scenarios that must be controlled.

## 1. Why Is Tiered Storage Needed?

In many systems, most consumers read recent streaming data. These reads generally access the tail of each partition and leverage the OS page cache. Older data is read less frequently—mostly for backfills, investigations, pipeline reruns, or application recovery.

If all data resides on broker local disks, longer retention demands proportionally larger disk capacity. Increasing local capacity often requires adding brokers or disks, bringing extra CPU, RAM, network, and operational costs.

Tiered storage decouples long-term storage needs from broker local resources:

- Keeps recent data on local disks to maintain low-latency read/write paths.
- Offloads completed log segments to remote storage.
- Retains metadata and indexes so brokers can locate exact offsets in remote segments.
- Allows consumers to read historical data through the same Kafka APIs and offsets.

Tiered storage is helpful when long retention is required with large historical datasets and low read rates on older data. It can also reduce the amount of local data that must be copied during broker replacements or cluster rebalances.

Tiered storage keeps data inside Kafka longer and lets consumers keep reading via Kafka APIs; it does not replace ETL pipelines, batch processing, or dedicated analytics warehouses where systems still need them.

## 2. Two Storage Tiers in Kafka

| Tier | Where it resides | Typical data stored | Characteristics |
|---|---|---|---|
| **Local tier** | Broker disks and OS page cache | Active segment and recent segments | Serves tail reads, new writes, and local replication; typically low latency |
| **Remote tier** | External storage systems such as S3, HDFS, or compatible services | Completed segments and accompanying metadata/indexes | Suits long retention and historical reads; depends on network and backend |

A partition can be visualized as follows:

~~~text
Low offsets                                              High offsets
     |                                                       |
     v                                                       v
+--------------------------+-------------------------------+
|       Remote tier        |          Local tier           |
|  Segment 0  Segment 1    |  Segment 2   Segment 3 ACTIVE |
+--------------------------+-------------------------------+
          ^                              ^
          |                              |
 Historical reads/backfill          New data reads/writes
~~~

Once a local log segment rolls and ceases to be active, the Remote Log Manager can copy the segment along with its indexes and auxiliary state to remote storage. Only after the remote copy is confirmed successful and the segment satisfies local retention is the local copy eligible for deletion.

Importantly, Kafka does not push individual records to remote storage as they are written. The unit of transfer is a **completed log segment**, so segment size, roll speed, and upload timing govern the delay before data appears in the remote tier.

## 3. Components Involved in Tiered Storage

Kafka 4.4 provides the framework and interfaces for tiered storage. The remote storage backend implementation must be supplied separately.

### 3.1. Remote Log Manager

The Remote Log Manager (RLM) is an internal broker component that orchestrates the remote log segment lifecycle. It:

- Tracks which segments have rolled and become eligible for upload.
- Invokes the storage manager to copy segments and indexes to the remote tier.
- Records metadata for remote segments.
- Serves fetch requests requiring historical data from the remote tier.
- Handles deletion of remote segments when retention expires or topics are deleted.
- Maintains an index cache to reduce repeated index fetches from remote storage.

RLM is an internal Kafka component, not an API called directly by producer or consumer applications.

### 3.2. RemoteStorageManager (RSM)

`RemoteStorageManager` is the interface that a plugin must implement to manage remote segment data and corresponding indexes. Lifecycle operations include storing/copying segments, reading segments or byte ranges, reading indexes, and deleting remote data.

Apache Kafka **does not ship with a built-in production implementation for S3 or HDFS**. You must choose a plugin compatible with your running Kafka release or implement this interface yourself. The plugin and its dependencies are loaded via configured broker class names and class paths.

`LocalTieredStorage` in Apache Kafka's test fixtures only simulates remote storage using a local directory for integration tests. It is useful for labs, not as a distributed object storage backend for production deployment.

### 3.3. RemoteLogMetadataManager (RLMM)

`RemoteLogMetadataManager` manages metadata for remote log segments with strong consistency semantics. Metadata can include:

- Topic ID and partition.
- Remote log segment ID.
- Start/end offsets of the segment.
- Leader epoch and segment state.
- Information needed to locate the segment and its indexes.
- Copy or delete status in the segment lifecycle.

Kafka's default implementation stores metadata in the internal topic `__remote_log_metadata` using `TopicBasedRemoteLogMetadataManager`. Another implementation can be substituted if the system has a dedicated metadata store satisfying consistency requirements.

Do not treat object listings in S3 or remote directories as the sole source of metadata. Kafka separates segment management metadata from segment byte storage to ensure searching, updating, and deleting segments maintain consistent state.

### 3.4. Relationships Between Components

~~~mermaid
flowchart TD
    B["Kafka Broker"] --> RLM["Remote Log Manager"]
    RLM --> RSM["RemoteStorageManager plugin"]
    RLM --> RLMM["RemoteLogMetadataManager"]
    RSM --> RS["Remote storage: S3 / HDFS / compatible store"]
    RLMM --> MT["Internal topic __remote_log_metadata"]
    RLM --> IC["Remote index cache on broker disk"]
    C["Consumer Fetch request"] --> B
    B -->|Offset in local| LD["Local log segment"]
    B -->|Offset in remote| RLM
    RLM -->|Locate segment via metadata/index| RS
    RS --> RLM
    RLM --> B
    B --> C
~~~

RSM handles bytes and indexes in remote storage. RLMM holds strongly consistent metadata so brokers know which segments exist and where they are. RLM ties both to Kafka's logs, fetches, and retention.

## 4. Lifecycle of a Log Segment

A segment typically transitions through these stages:

1. **Active:** broker appends new records to the current segment. It is not yet uploaded because it can still change.
2. **Rolled:** when roll conditions are met via `segment.bytes`, `segment.ms`, or related triggers, Kafka closes the segment and opens a new one.
3. **Upload eligible:** the old segment is no longer active and meets time/size criteria for copying.
4. **Copying:** RLM calls RSM to transfer the log segment along with indexes and auxiliary state to remote storage.
5. **Remote metadata published:** after a successful copy, remote segment metadata is published via RLMM.
6. **Local deletion eligible:** once local retention allows and the segment has been copied successfully, the local copy can be deleted.
7. **Remote expiration:** when overall retention expires or the topic/partition is deleted per policy, RLM instructs RSM to delete the remote segment and RLMM updates metadata accordingly.

~~~mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Rolled: Segment rolls
    Rolled --> Eligible: Meets upload criteria
    Eligible --> Copying: RLM invokes RSM
    Copying --> Published: Copy succeeds and metadata recorded
    Copying --> Eligible: Transient error / retry
    Published --> LocalDeleted: Reaches local retention
    LocalDeleted --> RemoteExpired: Overall retention expires
    Published --> RemoteExpired: Remote retention expires
    RemoteExpired --> [*]
~~~

Kafka does not delete the local copy solely because local retention expired if remote upload has not completed. This avoids creating data gaps when the remote backend fails or copying has not finished. Consequently, during prolonged backend outages, local disks can keep accumulating old segments and approach full capacity.

When uploading a segment, Kafka must store corresponding indexes and auxiliary state as well, not just raw log bytes. Components may include the offset index, time index, transaction index, leader epoch cache, and producer ID snapshot. They support offset lookup, transaction handling, and consistency during replica catch-up or leader changes.

## 5. Local Retention and Overall Retention

Tiered storage has two retention groups with distinct meanings.

| Topic configuration | Meaning |
|---|---|
| `local.retention.ms` | Maximum time to retain the local copy before a segment becomes eligible for local tier deletion |
| `local.retention.bytes` | Local log size limit per partition before segments become eligible for local tier deletion |
| `retention.ms` | Overall data retention duration; once expired, remote data also becomes eligible for deletion |
| `retention.bytes` | Overall log size limit per partition |

`local.retention.ms` and `local.retention.bytes` default to `-2`, meaning they inherit the corresponding values from `retention.ms` and `retention.bytes`. Effective local retention values must be less than or equal to overall retention.

`retention.bytes` applies at the partition level. To estimate total topic size, account for partition count and replication in the local tier. Remote storage uses backend-provided storage mechanisms; do not assume remote storage consumption equals local size multiplied by Kafka's replication factor.

For example, a topic needing 30 days of overall retention while keeping only 6 hours locally:

~~~properties
remote.storage.enable=true
local.retention.ms=21600000
retention.ms=2592000000
local.retention.bytes=-1
retention.bytes=-1
~~~

In this example:

- Local copies can be deleted once 6 hours have elapsed and the segment has uploaded successfully.
- Remote copies are retained under the 30-day overall retention.
- `-1` means no size limit; time-based retention still applies.
- Recent segments may still persist longer than local retention if they have not rolled or finished uploading.

Do not set local retention overly short merely to shrink disk usage. Keep sufficient local capacity for active segments, upload backlogs, consumers reading recent data, replica catch-up, and tolerable backend outage windows.

### 5.1. Upload delay

By default, inactive segments are uploaded as soon as eligible, keeping the remote tier up to date quickly. This can cause a window of data to reside on both local and remote tiers simultaneously, increasing remote costs.

Kafka can delay uploads using:

- Topic configs `remote.copy.lag.ms` and `remote.copy.lag.bytes`.
- Broker configs `log.remote.copy.lag.ms` and `log.remote.copy.lag.bytes`.

The time and size conditions are evaluated with OR logic: a segment becomes eligible when either condition is satisfied. A value of `0` makes upload eligible immediately once a segment is no longer active; `-1` inherits the corresponding local retention condition.

For example, a topic with 3-day local retention that should upload only after a segment is at least one day old:

~~~properties
local.retention.ms=259200000
retention.ms=604800000
remote.copy.lag.ms=86400000
remote.copy.lag.bytes=-1
~~~

Account for both upload duration and local disk headroom. Longer upload delays leave the remote tier further behind recent data and require local disks to hold data longer.

## 6. Requirements for the Remote Storage Backend

Remote storage is not merely a place to dump files. The backend must satisfy the storage contract used by RSM and handle Kafka workloads.

### 6.1. API and consistency

The backend or plugin must support required segment lifecycle operations:

- Creating/storing segments and related indexes.
- Reading segments by ID or byte ranges needed for fetches.
- Reading indexes and auxiliary metadata.
- Deleting segments, indexes, and auxiliary objects when Kafka requests.
- Handling retries, timeouts, and idempotent operations without producing inconsistent state.

The remote log metadata manager requires strong consistency semantics. The byte storage backend should ensure an object is completely uploaded before metadata is published so consumers or other brokers can locate the segment. Understand read-after-write, delete, and retry semantics of the storage service or plugin in use.

### 6.2. Accessibility from all brokers

Any broker can become leader or follower for various partitions. Therefore, every broker must access the same remote storage namespace with proper permissions:

- Shared endpoint, bucket/container, and object naming conventions.
- DNS, routing, and firewall rules permitting connections from all brokers.
- TLS for data in transit.
- Automatically provisioned and rotatable credentials or workload identities.
- Read, write, and delete permissions scoped to plugin requirements.
- No reliance on local mounts that exist only on a single broker.

Do not embed long-lived credentials directly in config files if your environment offers a secret manager or workload identity. Never enable public bucket access merely so brokers can read objects.

### 6.3. Durability and capacity

The remote tier typically holds long-term historical data, so determine:

- Backend durability and redundancy.
- Versioning, backup, or disaster recovery policies if required by business.
- Object size, request rate, and throughput limits.
- Capacity to serve concurrent reads from multiple brokers.
- Storage, request, egress, and retrieval costs.
- Lifecycle policies that do not delete objects before Kafka retention expires.

Do not use independent bucket lifecycle rules to delete segments purely by object age while Kafka can still reference them. Remote segment expiration and deletion should stay coordinated with Kafka RLM/RLMM so metadata and bytes do not drift out of sync.

### 6.4. Read and write performance

Measure two separate load paths:

- **Copy path:** brokers upload segments from local disks to remote storage. If copy speed falls behind the rate segments become eligible, upload backlogs grow and local disks cannot reclaim space in time.
- **Fetch path:** brokers read segments/indexes from remote storage to serve consumers. Latency depends on network, backend, cache hits, concurrent requests, and payload sizes.

The backend must sustain concurrent loads from many brokers and partitions. Monitor p95/p99 latency, request errors, throttling, throughput, retries, and pending request counts. A backend with high throughput but high tail latency can still stall historical consumers.

## 7. Metadata Topic and Consistency Requirements

With the default `TopicBasedRemoteLogMetadataManager`, Kafka uses the internal topic `__remote_log_metadata` to store remote segment metadata.

Some defaults in Kafka 4.4:

| RLMM configuration | Default | Role |
|---|---:|---|
| `remote.log.metadata.topic.num.partitions` | 50 | Number of partitions in the internal metadata topic |
| `remote.log.metadata.topic.replication.factor` | 3 | Replication factor of the metadata topic |
| `remote.log.metadata.topic.min.isr` | 2 | Minimum replicas required to acknowledge metadata writes |
| `remote.log.metadata.topic.retention.ms` | -1 | Unlimited time retention by default |
| `remote.log.metadata.consume.wait.ms` | 120,000 ms | Wait timeout for local consumer to receive metadata events |

Properties for the default implementation are passed via `remote.log.metadata.manager.impl.prefix`, which defaults to `rlmm.config.`. Example:

~~~properties
remote.log.metadata.manager.class.name=org.apache.kafka.server.log.remote.metadata.storage.TopicBasedRemoteLogMetadataManager
remote.log.metadata.manager.listener.name=INTERNAL

rlmm.config.remote.log.metadata.topic.replication.factor=3
rlmm.config.remote.log.metadata.topic.min.isr=2
rlmm.config.remote.log.metadata.topic.num.partitions=50
rlmm.config.remote.log.metadata.topic.retention.ms=-1
~~~

`remote.log.metadata.manager.listener.name` must specify the listener used by the default implementation's internal clients to connect to brokers. The value `INTERNAL` is an example only; the actual listener must exist and be configured in the cluster.

The metadata topic is critical for reading remote segments. Its retention must exceed the longest retention of any tiered-storage-enabled topic to avoid deleting metadata while remote segments remain valid.

In production clusters, do not lower replication factor or `min.isr` just to bypass configuration errors. For a single-broker lab, setting RF and min ISR to 1 may be needed; such settings do not represent production fault tolerance.

## 8. Broker Configuration and Enabling Tiered Storage for Topics

Tiered storage is disabled by default. To use it, enable it on brokers and configure an RSM implementation.

### 8.1. Broker configuration

Example `server.properties` for Kafka 4.4:

~~~properties
# Enable tiered storage service on the broker
remote.log.storage.system.enable=true

# Plugin-supplied implementation
remote.log.storage.manager.class.name=com.example.kafka.storage.S3RemoteStorageManager
remote.log.storage.manager.class.path=/opt/kafka/plugins/s3-remote-storage-plugin.jar

# Prefix for RSM plugin configuration
remote.log.storage.manager.impl.prefix=rsm.config.

# Example plugin properties; exact names depend on the implementation
rsm.config.bucket=kafka-remote-logs
rsm.config.region=ap-southeast-1
rsm.config.endpoint=https://object-storage.example.internal
rsm.config.path.style.access=true
~~~

The class name, class path, and `rsm.config.*` properties above are illustrative placeholders. Replace them per your specific plugin's documentation. Apache Kafka does not include a default `S3RemoteStorageManager` class, nor can production tiered storage be enabled simply by specifying a bucket name.

With the default metadata manager implementation, listener settings and `rlmm.config.*` properties as shown earlier must also be declared.

### 8.2. Enabling for a topic

Once all brokers have the required plugins and configuration, enable tiered storage for a topic:

~~~bash
bin/kafka-topics.sh --create \
  --topic orders-history \
  --bootstrap-server localhost:9092 \
  --partitions 12 \
  --replication-factor 3 \
  --config remote.storage.enable=true \
  --config local.retention.ms=21600000 \
  --config retention.ms=2592000000
~~~

For an existing topic, alter configuration with:

~~~bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type topics --entity-name orders-history \
  --add-config remote.storage.enable=true,local.retention.ms=21600000,retention.ms=2592000000
~~~

Verify configuration:

~~~bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --describe --entity-type topics --entity-name orders-history
~~~

Even when brokers enable remote storage cluster-wide, topics must opt in via `remote.storage.enable=true`. The topic-level default is `false`.

## 9. Local and Remote Data Read Paths

When a consumer sends a Fetch request for an offset:

1. The broker determines whether the offset resides in the local log or has moved to the remote tier.
2. If the offset is still in the local tier, the broker reads the local segment through Kafka's normal path.
3. If the offset is in the remote tier, the broker consults metadata and indexes to identify the remote segment and read position.
4. The remote reader calls RSM to retrieve data from the backend.
5. The broker returns records to the consumer over the Kafka protocol.

Remote indexes can be downloaded and held in a local cache to avoid reading indexes from remote storage repeatedly. Kafka 4.4 provides notable configurations:

| Broker configuration | Default | Role |
|---|---:|---|
| `remote.log.index.file.cache.total.size.bytes` | 1 GiB | Local cache capacity for remote indexes |
| `remote.log.reader.threads` | 10 | Number of threads serving remote log reads |
| `remote.log.reader.max.pending.tasks` | 100 | Maximum pending remote read tasks queued |
| `remote.fetch.max.wait.ms` | 500 ms | Maximum time broker waits for remote partition fetch completion |
| `remote.log.manager.task.interval.ms` | 30,000 ms | Interval for running copy and cleanup tasks |

If the remote reader queue fills up, fetch requests may receive errors. If the backend is slow, historical consumers can experience elevated latency while tail-reading consumers continue operating smoothly. Monitor cache hits/misses, queued task counts, fetch times, and errors from remote storage.

## 10. Impact on Replication and Broker Recovery

Tiered storage does not eliminate Kafka replication. Local replicas must still maintain partition state, ISR, leader epochs, and existing consistency rules.

Once older segments are stored in the remote tier, followers do not need to keep all of that history on local disks. Followers must still maintain auxiliary state needed to keep up with the leader and handle log truncation or leader changes. When a follower stays offline for a long time, catching up may require consulting remote metadata and remote segment state before continuing to fetch remaining local portions.

This can reduce per-broker storage requirements and the volume of local data copied during broker replacements. However, recovery still depends on the remote backend and metadata manager. If the backend is unreachable, operations requiring historical remote data may be delayed.

Do not treat remote storage as the sole backup of the entire cluster. Maintain a backup/DR strategy, protect the metadata topic, protect plugin configurations, and test recovery capabilities against RPO/RTO requirements.

## 11. Common Incidents and Troubleshooting

| Symptom | Possible cause | Investigation steps |
|---|---|---|
| Broker fails to start when tiered storage is enabled | Missing RSM class, wrong class path, or incompatible plugin | Check class name, JARs, dependencies, and plugin startup logs |
| Topic does not upload segments | Topic missing `remote.storage.enable`, segments not rolled, or not yet upload eligible | Check topic config, segment rolls, local retention, and copy lag |
| Local disk does not shrink despite tiered storage enabled | Upload backlog, backend failure, or segments not yet confirmed in remote metadata | Check copy tasks, RSM errors, RLMM, and local usage |
| Consumers reading older offsets are slow or erroring | Remote backend latency, throttling, index cache misses, or full reader queue | Check remote fetch latency, request rates, cache, and reader threads |
| Prolonged follower catch-up | Short local retention, long follower outage, or out-of-sync remote metadata | Check replica lag, remote segment metadata, and backend connectivity |
| Broker starts but tiered topics error | Metadata topic unavailable or misconfigured listener/ACL | Check `__remote_log_metadata`, RF, min ISR, listener, and permissions |
| Missing remote objects | External lifecycle rule deleted objects outside Kafka or inconsistent plugin delete/copy | Check audit logs, bucket lifecycle rules, object keys, and metadata |
| Remote storage fills up or costs rise | Long overall retention, upload delay, or ineffective cleanup | Check retention, remote expiration, object count, and storage usage |

If the remote backend is temporarily unavailable, data still residing in the local tier can continue to be served within current capacity. Fetches requiring remote segments and copy/cleanup tasks are impacted. When uploads do not finish, Kafka retains local segments to avoid deleting data not yet remotely persisted. If an outage persists, local disks can fill up and impact producers.

## 12. Known Limitations in Kafka 4.4

Per Apache Kafka 4.4 documentation:

- Tiered storage **does not support compacted topics**.
- Tiered storage **does not support JBOD**.
- Topics with tiered storage enabled must be handled before disabling the feature at the broker level.
- Tiered-storage-related Admin operations are only supported with clients version 3.0 or newer.
- Legacy topics missing producer snapshot files (which can occur for topics created before Kafka 2.8.0) are not supported in tiered storage.

Therefore, verify topic cleanup policies and topic history before enabling. Do not convert a topic using `cleanup.policy=compact` to tiered storage, and do not rely on JBOD when designing the remote tier.

To stop new uploads while keeping remote logs read-only, Kafka supports `remote.log.copy.disable=true` alongside `remote.storage.enable=true`. In that case, set `local.retention.ms` and `local.retention.bytes` equal to `retention.ms` and `retention.bytes` respectively, or set both local retention settings to `-2`. Local retention will no longer apply as before; misconfiguration can fill local disks.

To disable tiered storage and delete a topic's remote logs, explicitly use `remote.log.delete.on.disable=true` alongside disabling at the topic level. This operation can delete remote data; verify retention policies, consumers, and replay requirements before executing.

Only disable `remote.log.storage.system.enable` on brokers after all topics using tiered storage have been handled or deleted per procedure. Kafka may refuse to start if tiered storage is disabled on a broker while topics still require remote storage.

## 13. Deployment and Testing Workflow

1. **Define the use case:** required retention duration, historical read ratio, latency targets, and local/remote costs.
2. **Select backend and plugin:** verify the plugin supports the exact Kafka release, APIs, authentication, region/endpoint, and operability.
3. **Design metadata:** select RLMM, ensuring the internal topic has appropriate replication factor, min ISR, listener, and retention.
4. **Design local retention:** keep enough hot data for tail reads, replication catch-up, and tolerable backend outage windows.
5. **Enable broker feature:** configure RSM, RLMM, class paths, credentials, and networking across all relevant brokers.
6. **Pilot on a dedicated topic:** choose a non-compacted topic and use small segments in test environments to easily produce rolled segments.
7. **Test uploads:** send enough records to roll segments, confirm log and index objects appear on the remote backend, and verify metadata publication.
8. **Test reads:** read both local offsets and remote offsets using console consumers or regular consumer applications.
9. **Test retention:** verify local segments are deleted only after successful copy and remote segments are deleted only when overall retention expires.
10. **Test failures:** revoke backend access, inject timeouts, restart brokers, verify follower catch-up, and restore backend connectivity.
11. **Load test:** measure copy throughput, remote fetch latency, index cache, queues, network, disk, and object storage costs.
12. **Roll out in phases:** enable for an initial set of topics, verify stability, then expand.

### Pre-Production Checklist

- [ ] Kafka brokers and RSM/RLMM plugins run compatible versions.
- [ ] All required brokers can access the shared remote storage namespace.
- [ ] Remote backend has read/write/delete permissions, TLS, and credential rotation.
- [ ] RSM handles segments, indexes, retries, and deletions.
- [ ] RLMM provides metadata with strong consistency semantics.
- [ ] Internal topic `__remote_log_metadata` has appropriate RF, min ISR, listener, and retention.
- [ ] Topics with tiered storage enabled do not use compact cleanup policy.
- [ ] `local.retention.*` does not exceed `retention.*`.
- [ ] Local disk has capacity for active segments and upload backlogs during remote storage outages.
- [ ] External object lifecycle policies do not delete segments earlier than Kafka retention.
- [ ] Verified reading both local and remote offsets with existing consumers.
- [ ] Tested follower catch-up, broker restarts, and remote backend outages.
- [ ] Configured alerts for upload lag, remote fetch latency, error rates, queues, and disk usage.
- [ ] Approved and tested procedure for disabling tiered storage and deleting remote data.

## 14. References

- [Apache Kafka 4.4 – Tiered Storage Operations](https://kafka.apache.org/44/operations/tiered-storage/)
- [Apache Kafka 4.4 – Tiered Storage Configs](https://kafka.apache.org/44/configuration/tiered-storage-configs/)
- [Apache Kafka – KIP-405: Kafka Tiered Storage](https://cwiki.apache.org/confluence/display/KAFKA/KIP-405%3A+Kafka+Tiered+Storage)
- [Apache Kafka – Tiered Storage GA Release Notes](https://cwiki.apache.org/confluence/display/KAFKA/Kafka+Tiered+Storage+GA+Release+Notes)

Tiered storage enables Kafka to retain data long-term without forcing entire logs onto broker local disks. For safe operation, treat remote storage, remote metadata, local retention, and replication as parts of one unified segment lifecycle; a gap in any one of these components can render old data unreadable or prevent local disks from reclaiming space in time.
