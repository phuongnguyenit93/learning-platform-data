# Managing Volumes, Access Permissions, and Storage Requirements

> **Chapter:** Operations  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis in asynchronous communication with queues, topics, routing, and JMS; operating producers/consumers, persistence, acknowledgment, transactions, redelivery, DLQ, and security.  
> **Scope:** Capacity/I/O design, volume layout, filesystem permissions for the broker process, storage limits, and backup/restore. Examples cover **ActiveMQ Classic/KahaDB** and **ActiveMQ Artemis/file journal**.

## 1. Storage Determines Message Reliability

When persistence is enabled, the broker must write messages and related state to storage. For persistent messages, transaction commits, and acknowledgments, the quality of the durable write path directly affects crash recovery. A broker may still accept connections normally yet stop serving when a volume fills up, a filesystem switches to read-only, or the process loses write permissions to the journal.

Three requirement groups must be managed together:

1. **Capacity:** enough space for backlog, large messages, paging, DLQ, transaction/recovery, logs, and operational headroom.
2. **Storage behavior:** write/flush latency, IOPS, filesystem, write cache, mounts, and failure recovery capability.
3. **Access control:** the proper service account has required permissions on data directories; other processes/users cannot arbitrarily modify or delete the journal.

~~~mermaid
flowchart TD
    P["Producer sends persistent message"] --> B["Broker receives and checks policy"]
    B --> J["Persistence journal / message store"]
    J --> C["Commit confirmed"]
    C --> W["Consumer receives and processes"]
    W --> A["Broker records ACK / reclaim"]
    V["Volume: capacity, permissions, I/O, mount"] -.-> J
    X["Paging / large messages / temp / logs"] -.-> V
    R["Backup + restore"] -.-> V
~~~

Storage does not hold only message bodies. The broker also needs index/bindings, metadata, transaction state, acknowledgment records, duplicate-detection state, page files, and large-message payloads. Simply summing JSON sizes in a queue browser will underestimate capacity.

## 2. Data Areas of Classic and Artemis

### 2.1. ActiveMQ Classic: KahaDB

KahaDB is a file-based persistence adapter and the default choice for modern ActiveMQ Classic. The KahaDB directory holds the message journal/store and index. The default path may depend on the `activemq.data` configuration variable; production operations need to know the **actual absolute path** the broker opens.

Example layout:

~~~text
/etc/activemq/                  configuration, root-managed
/var/log/activemq/              broker logs
/srv/activemq/kahadb/           KahaDB persistence
/srv/activemq/tmp/              temporary data if configured
/srv/activemq/archive/          journal archive if enabled
~~~

Classic 5.x configuration fragment in `conf/activemq.xml`:

~~~xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="orders-classic"
        persistent="true"
        schedulePeriodForDiskUsageCheck="60000">
    <persistenceAdapter>
        <kahaDB directory="/srv/activemq/kahadb"
                journalMaxFileLength="32mb"/>
    </persistenceAdapter>
</broker>
~~~

- `directory` is where KahaDB creates the journal/index; the service account needs read, write, and execute/traverse permissions on the directory.
- `journalMaxFileLength` controls the size of each journal data log; it is not a total quota and does not replace `storeUsage.limit`.
- `schedulePeriodForDiskUsageCheck="60000"` instructs Classic to re-check store/temp disk limits every 60 seconds. Periodic checking was added in Classic 5.12; it does not run by default unless configured.
- Do not set `persistent="false"` on a broker with durability requirements.
- Options such as `indexDirectory`, `directoryArchive`, and compaction should only be separated or tuned after understanding backup and recovery. Do not move individual journal/index files while the broker is running.

### 2.2. Artemis: Bindings, Journal, Paging, and Large Messages

Artemis file journal typically uses four data directories:

| Directory | Contents | When Does It Grow? |
|---|---|---|
| `bindings-directory` | Queue/address bindings, destination attributes, ID counters | Creating/deleting queues, changing bindings |
| `journal-directory` | Message journal, ACKs, transactions, and persistence records | Persistent sends, ACKs/commits, transactions |
| `paging-directory` | Page files when an address offloads messages to disk | Large backlog or paging triggered |
| `large-messages-directory` | Large message payloads stored outside the journal | Messages exceeding the large-message threshold |

Default paths are usually relative under the instance `data/` directory. In production, you must know which volume hosts each directory. Large bodies may live outside the journal, while page files store messages per address; therefore monitoring only the journal is insufficient.

Artemis 2.x configuration fragment in `ARTEMIS_INSTANCE/etc/broker.xml`:

~~~xml
<configuration xmlns="urn:activemq">
    <core xmlns="urn:activemq:core">
        <persistence-enabled>true</persistence-enabled>
        <bindings-directory>/srv/artemis/bindings</bindings-directory>
        <journal-directory>/mnt/mq-journal/journal</journal-directory>
        <paging-directory>/mnt/mq-paging/pages</paging-directory>
        <large-messages-directory>/mnt/mq-large/large-messages</large-messages-directory>
        <journal-type>NIO</journal-type>
        <journal-sync-transactional>true</journal-sync-transactional>
        <journal-sync-non-transactional>true</journal-sync-non-transactional>
        <journal-file-size>10485760</journal-file-size>
        <journal-min-files>4</journal-min-files>
    </core>
</configuration>
~~~

This is a fragment inside an existing configuration. Do not replace the entire `broker.xml` file or create a second `<core>` element. If changing paths after the broker already holds data, perform a clean broker stop and migrate/restore the entire data set; starting with an empty journal directory can make the broker appear to have lost old queues/messages.

Key points to remember:

- `journal-type=NIO` is the portable baseline using Java NIO. Artemis also supports `ASYNCIO` on Linux when compatible `libaio` is present, and `MAPPED` in supported versions. If ASYNCIO is unavailable, the broker may fall back to NIO; check startup logs to confirm the active type.
- `journal-sync-transactional=true` and `journal-sync-non-transactional=true` preserve flushes at their respective boundaries. Do not disable these two settings for faster benchmarks if business requirements still demand durability.
- `journal-file-size` is the size of each individual journal file, not a total capacity limit.
- `journal-min-files` controls the number of pre-allocated files; increasing it excessively consumes space immediately upon startup.
- Each Artemis node in a cluster must have its own bindings/journal/paging/large-messages data. Do not copy one node's journal to another to "form a cluster."

### 2.3. When Using JDBC Persistence

If Classic or Artemis uses a JDBC store, message data resides in a database instead of a local file journal. Storage operations must additionally account for data tables, indexes, large-message/BLOB tables, transaction logs/WAL/redo logs, temporary space, vacuum/compaction, DB user permissions, backup/PITR, connection pools, lock waits, and replication lag.

JDBC does not eliminate local storage needs: the broker still has logs, configuration, temporary files, and auxiliary components. "The broker host has free disk" does not mean "the database message store has enough space."

## 3. Volume Layout and I/O Requirements

### 3.1. Separating Workloads with Different Characteristics

The journal is a critical write path, typically involving frequent appends/flushes. Paging and large messages can generate heavy read/write streams; OS and application logs can spike abruptly. If all share one volume, they contend for IOPS and bandwidth.

Reference layout:

~~~text
/etc/activemq/              configuration, read-only to broker
/var/log/activemq/          logs and log rotation
/mnt/mq-journal/            journal/KahaDB persistence
/mnt/mq-paging/             Artemis paging
/mnt/mq-large/              large-message payloads
/mnt/mq-backup/             backup exports if appropriate
~~~

For Artemis, documentation recommends placing the message journal on a dedicated physical volume to reduce I/O contention; the large-message directory should also be separated from journal or paging when large-message traffic is significant. Separating volumes only helps when they are genuinely independent storage performance domains. Multiple mounts on the same physical disk do not create additional IOPS.

For Classic KahaDB, a dedicated volume for the store helps isolate capacity and separate it from logs/temp. If using archiving, avoid letting the archive grow unbounded on the same volume as the live journal.

### 3.2. Device Quality and Filesystem

The persistence path should have low and consistent durable write latency, IOPS/throughput suited for send/ACK/compaction/paging, a write cache with power-loss protection or configured per vendor recommendations, a filesystem/driver supporting locking/fsync/recovery, sufficient block space and inodes, plus monitoring for device errors, latency, queue depth, read-only filesystem transitions, and mount state.

SSDs/NVMe or high-performance block storage usually suit journals better than slow volumes under random workloads. However, device category names do not guarantee durability; check write cache, flush semantics, provisioned IOPS, and cloud volume limits.

**Do not place the journal in a temporary directory, container writable layer, or filesystem wiped on pod/container replacement.** Persistent volumes must be mounted accurately onto all data directories and persist across process lifecycles.

### 3.3. Network Filesystems and Shared Storage

Network filesystems are not automatically safe for every journal. Shared-store HA may require specific supported filesystem and locking semantics; that is a dedicated design with fencing/locking, not a reason to mount the same journal into multiple independent brokers.

If using SAN/NFS/cloud file services, test on the exact storage class and mount options: do two processes contending for a file lock yield exactly one owner; is the lock released when a host crashes or loses network; does fsync/flush ensure committed data is durably written; how does the broker stop/fence when storage loses connectivity; do snapshots/restores produce a consistent set of journal/index files.

Do not use NFS/SMB/object storage as a "shared folder" for journals unless version documentation and the provider confirm proper semantics.

## 4. Estimating Capacity Based on Backlog and Outage

### 4.1. Initial Formula

~~~text
backlogBytes ≈ max(0, ingressRate - ackDrainRate)
               × outageSeconds
               × avgStoredBytesPerMessage
~~~

Where `ingressRate` is the number of persistent messages the broker receives per second; `ackDrainRate` is the number of messages processed/ACKed and freed from persistence per second; `outageSeconds` is the duration consumers/downstream stop processing; `avgStoredBytesPerMessage` is the average measured storage footprint per message, including body/header/metadata overhead rather than just raw JSON size.

If all consumers stop, `ackDrainRate` is 0. If only a subset of consumers is slow, calculate backlog per destination and required retention.

Add:

~~~text
requiredCapacity =
    steadyStateStore
  + outageBacklog
  + DLQAndExpiredRetention
  + largeMessageAndPaging
  + journalCompactionOrRecoveryHeadroom
  + logsAndTemporaryData
  + operationalReserve
~~~

Do not apply a single overhead ratio across all brokers. Measure actual disk usage before and after a representative batch of messages, inspect journal/page/large-message directories, and verify after ACK/compaction.

### 4.2. One-Hour Outage Example

Assume ingress is 2,000 messages/second, consumers stop completely for one hour, and measured average stored size is 4 KiB/message:

~~~text
2,000 × 4,096 bytes = 8,192,000 bytes/s
8,192,000 × 3,600 s = 29,491,200,000 bytes
                    ≈ 27.47 GiB
~~~

This is an initial estimate. Adding 35% headroom for metadata/index, journal cleanup/compaction, and size variance:

~~~text
27.47 GiB × 1.35 ≈ 37.08 GiB
~~~

You must also add steady-state backlog, DLQ, large messages, paging, logs/temp, and the unusable operational reserve. Therefore, do not conclude a 40 GiB volume is sufficient from this calculation alone. Heavy payloads, slow durable topic subscriptions, or long DLQ retention can significantly increase capacity requirements.

### 4.3. Commonly Overlooked Components

Unacknowledged/in-flight messages; slow durable topic subscriptions; DLQ/expiry queues; large messages; Artemis page files; pre-created journal files; index/bindings; transaction/ACK records; compaction headroom; temporary/scheduled messages; broker/audit logs; crash/heap dumps; filesystem metadata/inodes; reserved blocks/quotas; backups/snapshots if placed on the same filesystem as the live store.

**Queue depth is not an accurate storage measurement.** The same 100,000 messages at 1 KiB/message versus 1 MiB/message create vastly different storage demands.

## 5. Filesystem Permissions: Broker Writes Under a Service Account

### 5.1. Separating Configuration Permissions and Data Permissions

A typical Linux deployment uses a dedicated user, such as `activemq`:

| Path | Suggested Owner/Group | Suggested Permissions | Purpose |
|---|---|---:|---|
| `/etc/activemq/` | `root:activemq` | Directory 0750, file 0640 | Broker reads config, operator manages |
| `/srv/activemq/kahadb/` | `activemq:activemq` | Directory 0750 | Broker writes KahaDB |
| `/var/log/activemq/` | `activemq:activemq` | Directory 0750 | Broker writes logs |
| `/mnt/mq-journal/` | `artemis:artemis` | Directory 0750 | Artemis journal |
| `/mnt/mq-paging/` | `artemis:artemis` | Directory 0750 | Artemis paging |
| `/mnt/mq-large/` | `artemis:artemis` | Directory 0750 | Artemis large messages |

Only the broker process and administrative group should have required permissions on persistence data. The user running the broker does not need root privileges. The broker needs read/write on data files and read/write/execute on directories to create, rename, delete, and traverse files. Every parent directory in the path must have execute permission. Configuration files generally do not need to be writable by the broker; keeping them managed by root/operator reduces the risk of the broker/plugin inadvertently modifying config.

Do not use `chmod -R 777` on a data directory to fix permission errors.

### 5.2. Creating Directories and Granting Permissions

~~~bash
sudo install -d -o activemq -g activemq -m 0750 /srv/activemq/kahadb
sudo -u activemq test -r /srv/activemq/kahadb
sudo -u activemq test -w /srv/activemq/kahadb
sudo -u activemq test -x /srv/activemq/kahadb
~~~

Creating Artemis directories:

~~~bash
sudo install -d -o artemis -g artemis -m 0750 /srv/artemis/bindings
sudo install -d -o artemis -g artemis -m 0750 /mnt/mq-journal/journal
sudo install -d -o artemis -g artemis -m 0750 /mnt/mq-paging/pages
sudo install -d -o artemis -g artemis -m 0750 /mnt/mq-large/large-messages
~~~

If the broker already has data, cleanly stop the broker before changing ownership on the data tree. Only run `chown -R` on verified data directories; do not arbitrarily change ownership of the entire installation directory, binaries, management scripts, or config files.

Check parent directory permissions:

~~~bash
namei -l /mnt/mq-journal/journal
stat -c '%U:%G %a %n' /mnt/mq-journal/journal
sudo -u artemis test -r /mnt/mq-journal/journal
sudo -u artemis test -w /mnt/mq-journal/journal
sudo -u artemis test -x /mnt/mq-journal/journal
~~~

Write permission on a directory does not guarantee all existing child files are writable. Check owner/mode on old files and read-only mounts if the broker still reports permission denied.

### 5.3. umask and systemd

If the broker runs under systemd, the service unit should specify the right user/group and umask. Reference drop-in example:

~~~ini
[Service]
User=artemis
Group=artemis
UMask=0027
ReadWritePaths=/srv/artemis /mnt/mq-journal /mnt/mq-paging /mnt/mq-large
~~~

- `User`/`Group` ensures the broker does not run as root.
- `UMask=0027` typically creates files inaccessible outside the group; actual permissions also depend on the mode requested by the application.
- `ReadWritePaths` is only needed when the unit uses systemd sandboxing like `ProtectSystem=...`; it is not mandatory for every service.
- If using `StateDirectory=` or systemd's directory management, understand the path created and the ownership systemd assigns.

After changing a drop-in, operators must reload systemd and restart the broker per the change procedure. Do not edit vendor unit files directly if the system supports drop-in overrides.

### 5.4. SELinux and AppArmor

A directory with correct Unix modes can still be denied by SELinux/AppArmor. When logs report permission denied:

- Check audit/AVC logs or kernel logs to identify policy blocks.
- Verify the mount/path label and policy assigned to the service.
- Use the distribution's policy procedure to assign the proper label; then re-test as the service account.
- Do not disable SELinux/AppArmor system-wide or switch to permissive mode just to get the broker to start.

~~~bash
sudo ausearch -m AVC -ts recent
sudo journalctl -k --since "15 minutes ago"
~~~

`restorecon` only restores labels already defined in policy; if a custom path has no file-context rule yet, create a rule following the distribution's policy mechanism rather than guessing types.

### 5.5. Containers/Kubernetes

When running the broker in a container:

- Mount persistent volumes onto **all data directories**; do not mount only the journal and forget paging/large messages.
- `runAsUser`/`runAsGroup` must match the volume owner or group.
- `fsGroup` can assist with group access depending on the CSI driver/filesystem; do not assume every driver recursively changes ownership.
- If an init container is needed to prepare permissions, only adjust permissions on the broker's volume; avoid running the main broker as root.
- Broker data must not land in ephemeral storage if it needs to survive pod replacement.
- Pod rescheduling must not launch a new broker pointing to another node's volume with an un-detached/un-fenced old journal.

Example security context:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 10001
~~~

UID/GID are example values; they must match the deployed image and storage class.

## 6. Filesystem Permissions Are Distinct from JMS/Broker Permissions

| Layer | What Does It Control? | Example |
|---|---|---|
| **OS filesystem permission** | Which processes can read/write/delete journals, page files, logs | User `artemis` can write `/mnt/mq-journal` |
| **Broker authentication/authorization** | Which JMS clients can connect/send/consume/create destinations | Role `orders-producer` can only send to the orders address |

A JMS user permitted to consume a queue does **not** need permission to read journal files directly. Conversely, an OS user with read access to persistence files can read sensitive data outside JMS authorization controls.

Do not grant filesystem permissions for broker data to application developers or client runtimes. Protect backups/snapshots because they contain message bodies, properties, and metadata. Use encryption-at-rest at the volume/database/backup layer if required; TLS protects data in transit but does not automatically encrypt the journal on disk. Do not share OS accounts between the broker and producer/consumer applications.

## 7. Capacity Limits and Behavior When Disk Approaches Full

### 7.1. Classic: storeUsage, tempUsage, and Producer Flow Control

~~~xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="orders-classic"
        persistent="true"
        schedulePeriodForDiskUsageCheck="60000">

    <persistenceAdapter>
        <kahaDB directory="/srv/activemq/kahadb"/>
    </persistenceAdapter>

    <systemUsage>
        <systemUsage>
            <memoryUsage>
                <memoryUsage limit="512 mb"/>
            </memoryUsage>
            <storeUsage>
                <storeUsage limit="80 gb"/>
            </storeUsage>
            <tempUsage>
                <tempUsage limit="20 gb"/>
            </tempUsage>
        </systemUsage>
    </systemUsage>
</broker>
~~~

- `memoryUsage` controls broker memory allocated for message cursors/cache.
- `storeUsage` limits persistence store capacity before flow control slows/blocks producers.
- `tempUsage` limits temporary store space.

`80 gb` and `20 gb` are examples; they must be smaller than the actual volume capacity dedicated to the broker, leaving headroom for metadata, logs, recovery/compaction, and other processes. If KahaDB is on a 100 GiB volume but `storeUsage` allows 100 GiB, the broker may exhaust the filesystem before protective policies take effect.

Classic producer flow control typically causes producer `send()` to wait when usage hits the threshold and resume when consumers free storage. This is **backpressure**, not automatic message deletion. Do not disable producer flow control just to let the broker write until the volume is completely full.

Since Classic 5.12, `schedulePeriodForDiskUsageCheck` allows the broker to re-evaluate store/temp limits against free disk space. This helps if logs or other processes sharing the same filesystem consume space after the broker starts.

### 7.2. Artemis: Global Disk Guard

Configuration fragment inside `<core>`:

~~~xml
<max-disk-usage>85</max-disk-usage>
<min-disk-free>20GB</min-disk-free>
<disk-scan-period>5000</disk-scan-period>
<disk-full-policy>BLOCK</disk-full-policy>
~~~

- `max-disk-usage` is the percentage of disk used threshold.
- `min-disk-free` is the absolute minimum free disk space threshold.
- If both are set, `min-disk-free` takes precedence/overrides `max-disk-usage` per Artemis documentation.
- `disk-scan-period` is the disk check interval.
- `disk-full-policy` determines behavior when the threshold is hit: `BLOCK`, `FAIL`, or `DROP` depending on version. The common default is BLOCK.

For protocols that do not support flow control in the way the broker expects, clients may receive an exception or be disconnected when the disk guard activates. Producers must handle errors/timeouts and backpressure; do not retry infinitely without rate limiting.

### 7.3. Address Full Policy vs. Disk Full Policy

~~~xml
<address-settings>
    <address-setting match="orders.#">
        <max-size-bytes>536870912</max-size-bytes>
        <page-size-bytes>10485760</page-size-bytes>
        <address-full-policy>PAGE</address-full-policy>
    </address-setting>
</address-settings>
~~~

- `max-size-bytes` is the memory/address size threshold for matching addresses.
- `address-full-policy=PAGE` instructs the broker to page messages to disk when the address exceeds the threshold.
- `BLOCK` blocks producers via flow control; `FAIL` returns an error; `DROP` discards messages per policy.
- PAGE shifts pressure from memory to disk—it does not make messages disappear or create extra volume capacity.

Artemis 2.28+ supports limiting paging volume via `page-limit-bytes` or `page-limit-messages` alongside `page-full-policy`:

~~~xml
<address-setting match="orders.#">
    <max-size-bytes>536870912</max-size-bytes>
    <page-size-bytes>10485760</page-size-bytes>
    <page-limit-bytes>21474836480</page-limit-bytes>
    <page-full-policy>FAIL</page-full-policy>
    <address-full-policy>PAGE</address-full-policy>
</address-setting>
~~~

`page-limit-bytes` must be at least equal to `page-size-bytes`; paging limits do not replace the global disk guard. Choose `FAIL` when producers must know no further messages can be stored; `DROP` may discard messages without throwing an exception to the producer in some page-limit paths, so do not use DROP for mandatory commands/events without business-level auditing.

### 7.4. Choosing a Policy Based on Contract

| Policy | Behavior | Best Suited When |
|---|---|---|
| **BLOCK** | Slows/blocks producers waiting for capacity | Message retention is prioritized and producers have timeouts/backpressure |
| **FAIL** | Rejects send operations when limit is reached | Producers need explicit errors to handle retries/outbox |
| **DROP** | Discards messages per policy | Only for data that can be lost and is approved by business requirements |
| **PAGE** | Writes messages to paging store when address memory exceeds limit | Large backlogs need retention and the volume has enough capacity |

Artemis `PAGE` belongs to `address-full-policy`; `disk-full-policy` is a broker-wide disk guard with its own set of values. Read the exact configuration layer before deciding.

## 8. I/O and Durability Requirements: Do Not Optimize by Dropping Flushes

The Artemis file journal is append-oriented. When a transaction commits or a message/ACK is written, the broker may need to flush data per settings and protocol. The defaults `journal-sync-transactional=true` and `journal-sync-non-transactional=true` reflect durability requirements.

ActiveMQ Classic KahaDB also has journal disk-sync behavior. Some older options like `enableJournalDiskSyncs` are deprecated in newer Classic versions; consult version-specific documentation for replacement settings.

**Do not set sync=false just to benchmark faster** when the workload requires committed messages to survive power loss. Reducing durability changes the data contract and RPO, requiring business approval and corresponding crash/power-loss testing.

| Artemis Journal Type | Requirements | Notes |
|---|---|---|
| `NIO` | Java NIO, portable | Good baseline to verify configuration |
| `ASYNCIO` | Linux and compatible `libaio` | Can reduce I/O overhead; missing dependencies may fall back to NIO |
| `MAPPED` | Java memory-mapped file, version-dependent | Requires benchmarking/testing against OS and workload |

The large-message volume needs space for payloads awaiting ACK; the paging volume needs space for backlogs during outages/consumer lag; the journal volume needs headroom for appends, reclaim/compaction, and recovery. A single slow durable topic subscriber can hold references preventing page files from being reclaimed even after other subscribers have finished processing.

## 9. Verifying Permissions, Mounts, and Capacity

### 9.1. Verify Mounts Before Starting the Broker

Example for KahaDB:

~~~bash
findmnt -T /srv/activemq/kahadb
df -hT /srv/activemq/kahadb
df -i /srv/activemq/kahadb
namei -l /srv/activemq/kahadb
stat -c '%U:%G %a %n' /srv/activemq/kahadb
sudo -u activemq test -r /srv/activemq/kahadb
sudo -u activemq test -w /srv/activemq/kahadb
sudo -u activemq test -x /srv/activemq/kahadb
~~~

For Artemis, check journal, paging, and large-message separately:

~~~bash
findmnt -T /mnt/mq-journal/journal
findmnt -T /mnt/mq-paging/pages
findmnt -T /mnt/mq-large/large-messages
df -hT /mnt/mq-journal/journal
df -hT /mnt/mq-paging/pages
df -hT /mnt/mq-large/large-messages
df -i /mnt/mq-journal/journal
df -i /mnt/mq-paging/pages
df -i /mnt/mq-large/large-messages
~~~

`df -h` shows block space; `df -i` shows inodes. A broker can fail to create files even with many GiB free if the filesystem runs out of inodes or quota. `findmnt` detects missing mounts where paths unexpectedly fall onto the root filesystem.

### 9.2. Verify the Broker Uses the Right Volume

1. Cross-check absolute paths in XML against actual mounts.
2. Verify which UID/GID systemd or the container runs under.
3. Check startup logs confirming the broker opened the expected journal/store directories.
4. Verify the newest files in the data directory have the expected owner/mode.
5. In lab, send persistent messages, commit, cleanly restart the broker, and confirm messages persist.
6. If a mount is missing, the broker must not silently write to a local directory on the root filesystem. Design startup dependencies/volume checks to fail fast if a required mount is missing.

You can use `lsof` to find unlinked files still held open by a process:

~~~bash
sudo lsof +L1
~~~

If log/journal files are deleted while a process still holds file descriptors, `df` may show disk space not yet freed even though `du` no longer sees the files. Restart the service per the runbook to close descriptors; do not delete more open files.

### 9.3. Measuring I/O

Monitor p50/p95/p99 journal write/fsync latency; IOPS, throughput, queue depth; paging read/write throughput; broker commit latency; send blocking time; oldest queue age; free disk/inodes and growth rate.

`iostat -xz 1` helps observe Linux block devices. If running `fio`, use a separate test volume and configure the matching workload; do not run random/destructive write tests on a live KahaDB/journal.

## 10. Backup, Restore, and Data Directory Migration

Journals have dependencies across journal files, index/bindings, page files, and large-message files. Copying a single directory while the broker is running can produce an inconsistent backup.

Basic procedure:

1. Record the broker version, data paths, persistence configuration, and volume mapping.
2. Select a backup/snapshot mechanism supported for the version and storage.
3. If file-level copying lacks consistent snapshots, **cleanly stop the broker** before copying.
4. Back up the entire required dataset: KahaDB store or Artemis bindings/journal/paging/large-messages per configuration.
5. Preserve ownership, modes, ACL/SELinux labels, and necessary encryption keys.
6. Restore to an instance with broker/version compatibility; ensure the service account has permissions.
7. Start, verify queues/durable subscriptions/message counts, consume a test set, and reconcile business event IDs.

Do not copy the data directory of Artemis node A to node B to "clone a node" in a cluster. Use proper node provisioning and replication/HA procedures; the journal contains node-specific identity and state.

Backups do not replace DLQ/expiry/retention policies. If queues hold backlog too long, volumes can still fill up before the backup schedule runs. Purging DLQ to free disk can destroy evidence and replay data; a business runbook is needed to authorize who can replay/purge and how auditing is recorded.

When migrating volumes, stop producers/consumers or drain/shift traffic per the maintenance plan; cleanly stop the broker; sync the full dataset and permissions/ownership; update XML/systemd/container mounts; verify mounts; start and verify recovery; send/receive persistent test messages; only reopen full traffic after verification. Never start the broker simultaneously on both old and new paths pointing to the same dataset.

## 11. Common Symptoms and Investigation Paths

| Symptom | Possible Cause | First Check |
|---|---|---|
| Broker startup fails with `Permission denied` | Wrong owner/mode/ACL/SELinux | `namei -l`, `stat`, service UID, audit logs |
| `No space left on device` even though `df -h` shows free space | Out of inodes, quota, reserved blocks, or wrong mount | `df -i`, quota, `findmnt`, log filesystem |
| Artemis reports disk full and blocks producers | `max-disk-usage`/`min-disk-free` hit | Broker disk scan, volume free space, `disk-full-policy` |
| Classic producer send blocks for a long time | `storeUsage`/`tempUsage` hit limit and flow control active | JMX SystemUsage, store/temp usage, consumer drain |
| Queue depth is low but disk keeps growing | Large messages, paging, DLQ, durable subscribers, or logs | Inspect each data directory and subscriptions |
| Broker restarts and queues are empty | Wrong path/volume, persistence off, data not mounted | Effective XML paths, startup logs, `findmnt` |
| Journal open/read/write error | Read-only filesystem, I/O error, disk/controller issue | Kernel logs, `iostat`, mount state |
| Artemis paging does not shrink | Slow consumers, lingering queue refs, durable subscriber holding pages | Queue/address counts, subscription backlog |
| `df` usage does not drop after deleting log files | Process still holds deleted file descriptors | `lsof +L1`, restart service per runbook |
| Permissions look right but broker is still denied | SELinux/AppArmor policy | AVC/kernel audit log |
| Snapshot restored but broker fails to start | Inconsistent snapshot or missing companion directories | Restore full dataset, version, and ownership |
| Only one cluster node has unexpected data | Data directory copied/shared improperly | Check unique journal/node identity and HA config |

### 11.1. Disk Approaching Full: Ordered Response

1. **Stop further growth:** check producer flow control, disk-full policy, and traffic; rate-limit producers per runbook if needed.
2. **Identify the full mount:** journal, paging, large-message, KahaDB, temp, or logs.
3. **Find the source of growth:** backlog/consumer lag, DLQ, large messages, page files, log rotation, backups sharing the volume.
4. **Controlled cleanup:** process only data approved by business owners; do not manually delete journal/index/page files.
5. **Restore headroom:** expand the volume or reduce ingress/recover consumers; confirm the broker resumes properly.
6. **Investigate root cause:** capacity forecast, alert thresholds, retention, flow control, and disk growth rate.

**Do not directly delete files in KahaDB journal or Artemis journal/paging to free space.** Those files may contain unacknowledged messages, index/transaction state, or referenced page data. Manual deletion can cause message loss or prevent the broker from starting.

## 12. Lab Exercises: Permissions, Thresholds, and Recovery

### 12.1. Classic Lab Setup

Use a dedicated test instance, service account `activemq`, and a disposable test volume. Create the directory:

~~~bash
sudo install -d -o activemq -g activemq -m 0750 /srv/activemq-lab/kahadb
sudo -u activemq test -r /srv/activemq-lab/kahadb
sudo -u activemq test -w /srv/activemq-lab/kahadb
sudo -u activemq test -x /srv/activemq-lab/kahadb
~~~

In the lab's `activemq.xml`, set the KahaDB directory to the path above and small `storeUsage`:

~~~xml
<persistenceAdapter>
    <kahaDB directory="/srv/activemq-lab/kahadb"/>
</persistenceAdapter>

<systemUsage>
    <systemUsage>
        <storeUsage>
            <storeUsage limit="256 mb"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="128 mb"/>
        </tempUsage>
    </systemUsage>
</systemUsage>
~~~

Run only on a lab queue. Send persistent messages with known body sizes; do not run until the real filesystem runs out of space. Observe the producer slowing/blocking when `storeUsage` hits the threshold; after consumers ACK and the store reclaims space, observe the producer resuming. Do not use DROP or disable flow control just to finish the test faster.

### 12.2. Artemis Lab Setup

Create four separate directories and grant ownership to the broker user:

~~~bash
sudo install -d -o artemis -g artemis -m 0750 /srv/artemis-lab/bindings
sudo install -d -o artemis -g artemis -m 0750 /srv/artemis-lab/journal
sudo install -d -o artemis -g artemis -m 0750 /srv/artemis-lab/paging
sudo install -d -o artemis -g artemis -m 0750 /srv/artemis-lab/large-messages
~~~

Configure these paths in the lab instance's `broker.xml`; configure the disk guard:

~~~xml
<max-disk-usage>80</max-disk-usage>
<min-disk-free>2GB</min-disk-free>
<disk-scan-period>5000</disk-scan-period>
<disk-full-policy>BLOCK</disk-full-policy>
~~~

In `address-settings` for the lab queue, configure PAGE when address memory is full. Generate controlled load, stop consumers, and watch the page directory grow; restart consumers to verify page files are reclaimed once messages are ACKed. Test a low disk threshold on a **test volume** to observe producers being blocked; do not deliberately fill the root/system volume.

### 12.3. Lab PASS Criteria

- Broker runs under a dedicated service account, not root.
- Process has proper read/write/execute permissions on data directories; config directory is not writable by the broker unless needed.
- Classic KahaDB or Artemis journal is created on the expected mount/path.
- Committed persistent messages survive a clean restart.
- When hitting store/address/disk limits, the broker responds per policy; producers must not silently treat a send as successful if the broker FAILed.
- After consumers ACK/drain backlog, usage decreases via reclaim/compaction; no manual deletion of persistence files.
- Lab backup/restore succeeds on an independent data directory.
- Metrics alert before disk exhaustion with headroom for expected outages.

## 13. Production Operations Checklist

### Volumes and Capacity

- [ ] Each broker has an absolute list of data directories and corresponding mounts.
- [ ] Journal/store uses volumes with benchmarked latency/fsync/IOPS.
- [ ] Paging, large-message, temp, logs, and backups are included in the capacity plan.
- [ ] Backlog forecast exists based on ingress, ACK drain rate, and outage duration.
- [ ] Headroom exists for compaction/recovery, DLQ, durable subscriptions, and disk reserve.
- [ ] Both block space and inodes/quotas are monitored.

### Access Permissions

- [ ] Broker runs under a non-root service account.
- [ ] Correct owner/group/mode on data dirs and all parent directories.
- [ ] Config is operator-managed and read-only to the broker unless write access is needed.
- [ ] umask/systemd/container UID/GID verified.
- [ ] SELinux/AppArmor policies are properly configured, not disabled to bypass errors.
- [ ] OS filesystem permissions are separated from JMS roles/authorization.
- [ ] Backups and volume encryption are protected on par with message data.

### Durability and Recovery

- [ ] Persistence enabled; journal sync not disabled contrary to RPO requirements.
- [ ] Disk guard/producer flow control policies are explicitly defined.
- [ ] Artemis address paging policy is not confused with global disk policy.
- [ ] No manual deletion of journal/page/index files while the broker is running.
- [ ] Consistent backups taken and restore drills performed regularly.
- [ ] For HA/cluster, each node has proper storage topology and fencing; no arbitrary data directory sharing/copying.
- [ ] Runbooks exist for disk full, read-only filesystem, I/O errors, and permission denied.

## 14. Self-Check Questions

1. Why do `journal-directory` and `paging-directory` need to be monitored separately?
2. Why are a KahaDB directory and two identically named directories on two local disks not a shared store?
3. What permissions does the broker process need on data directories to create and delete files?
4. `df -h` shows free space, yet the broker cannot create files; what should be checked next?
5. Is Classic's `storeUsage.limit` equivalent to Artemis's `max-disk-usage`? **No**: one is a broker store usage/flow control limit, and the other is a disk-level threshold.
6. Does Artemis `address-full-policy=PAGE` mean data stops consuming disk? **No**, messages are paged to disk.
7. If both `max-disk-usage` and `min-disk-free` are configured, which setting takes precedence? **min-disk-free**.
8. Why shouldn't `journal-sync-transactional` be disabled just to increase throughput?
9. Why can backing up by copying a few journal files while the broker is running be inconsistent?
10. Why shouldn't a JMS role with consume permission be granted OS read permission on persistence directories?
11. Can a slow durable subscription keep paging files around even after other subscribers have finished processing? **Yes**, message references have not all been released yet.
12. Why must you not copy the entire `journal` directory from one Artemis node to another to create a new cluster node?

**Answer Key:** (1) journal and page have different workloads/retention; (2) no common backing storage/locking; (3) read/write/execute; (4) inodes/quota/mount/ACL/SELinux; (5) different limit layers; (6) PAGE converts memory pressure into disk usage; (7) min-disk-free; (8) alters durability/RPO; (9) lacks consistency across journal/index/bindings/pages; (10) OS permission bypasses broker authorization; (11) yes; (12) journal holds node-specific identity and state.

## 15. Official Documentation

- [ActiveMQ Classic — KahaDB](https://activemq.apache.org/components/classic/documentation/kahadb): KahaDB directory, journal/index, archive, and compaction.
- [ActiveMQ Classic — Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control): `systemUsage`, `storeUsage`, `tempUsage`, and backpressure.
- [ActiveMQ Classic — Periodically Checking Disk Limits](https://activemq.apache.org/components/classic/documentation/periodically-checking-disk-limits): `schedulePeriodForDiskUsageCheck` since 5.12.
- [ActiveMQ Classic — XML Configuration](https://activemq.apache.org/components/classic/documentation/xml-configuration): XBean broker config and persistence adapter.
- [Apache ActiveMQ Artemis 2.57 — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence): journal files, journal type, sync, and file size.
- [Apache ActiveMQ Artemis — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging): page files, disk usage, min-disk-free, max-disk-usage, and page limits.
- [Apache ActiveMQ Artemis — Large Messages](https://artemis.apache.org/components/artemis/documentation/latest/large-messages): large-message directory, sync, and volume separation.
- [Apache ActiveMQ Artemis — Configuration Reference](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): bindings/journal/paging/large-message paths, disk settings, and defaults.
- [Apache ActiveMQ Artemis — Clusters](https://artemis.apache.org/components/artemis/documentation/latest/clusters.html): per-node journal/bindings/paging/large-messages data.

**Conclusion:** Broker storage must be designed as part of the durability contract. Explicitly determine **persistence paths, volumes, I/O, capacity, and ownership**; keep journal sync enabled per requirements; distinguish **Classic storeUsage** from **Artemis disk guard/address paging policy**; grant least-privilege permissions to the service account; and verify backup/restore with real data. When a volume fills up or permissions are wrong, backpressure and alerts must trigger before the broker loses the ability to write safely.
