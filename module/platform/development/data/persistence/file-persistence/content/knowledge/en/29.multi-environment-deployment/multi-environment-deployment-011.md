# Verifying Durability Guarantees on Real Deployment Infrastructure

An application can pass unit tests on a developer machine and still lose data when running on virtual machines, containers, network filesystems, or cloud volumes. The reason is that a Java write call travels across multiple layers: application buffers, kernel, filesystem, hypervisor, controller, and storage devices. Each layer has its own caches, synchronization rules, and failure modes.

To claim data is durable, operations teams must explicitly define what is guaranteed after each failure type, verify the actual storage configuration, and run tests against the exact volume type and mount options used in production. A test proves only filesystem behavior in the test environment; it does not automatically prove production semantics.

In module `DATA_PERSISTENCE_FILE_PERSISTENCE`, durability spans `FileChannel`, `Files`, `force`, atomic move, journals, manifests, inter-process locking, backups, and crash recovery. This lesson helps you build a durability contract, inspect infrastructure layers, and verify that acknowledged data survives the failure models the system commits to support.

## 1. Define the Durability Contract Before Deployment

Durability is not a vague attribute. Write it as testable commitments:

- When the API returns an ACK, which commit point has the transaction reached?
- Does ACK mean data survives a process crash, a kernel crash, or power loss?
- Does data survive VM termination or host disconnection?
- Is the volume replicated across nodes or availability zones?
- Is a bounded window of data loss acceptable under asynchronous replication?
- How long can recovery take, and how much data at most can be lost?

For example, a contract might state: after ACK, the record and commit marker have been forced per the storage contract; after a process crash or host reboot on a supported volume, recovery must retain all ACKed transactions. If the volume is completely lost, restore from backups per the defined RPO/RTO.

Never write a blanket statement like "data is always safe". Specify the failure model, storage tier, synchronization method, and verified boundaries.

## 2. Failure Models to Distinguish

| Failure | What stops or is lost? | What must be verified |
|---|---|---|
| Application exception | One operation or request fails | No false ACK; state can retry/recover |
| Process kill | JVM halts abruptly | Committed data survives restart |
| JVM crash | Runtime runs no cleanup | Recovery does not rely on `finally`/shutdown hooks |
| Kernel panic | Kernel and page cache are lost | Filesystem and device `force`/flush contracts |
| Power loss | Machine loses power | Volatile caches, controllers, and devices are protected |
| VM termination | Guest halts or is destroyed | Virtual disk durability contract |
| Host failure | Hypervisor or physical host lost | Volume replication/failover |
| Volume loss | Block device or filesystem gone | Independent backups and restores |
| Availability-zone loss | An entire failure domain unreachable | Replicas/backups in another failure domain |

Process kills do not simulate power loss. VM restarts do not necessarily simulate host loss. Volume snapshots do not necessarily simulate availability zone loss. Each tier requires its own testing method.

## 3. Path of a Single Write

~~~text
Application ByteBuffer
        |
        v
Java FileChannel / Files
        |
        v
Kernel system call and page cache
        |
        v
Filesystem journal / writeback
        |
        v
Virtual block device / hypervisor
        |
        v
Storage controller and cache
        |
        v
Physical media or replicated storage
~~~

A write call may merely copy bytes into kernel memory or caches. `FileChannel.write` returning successfully does not prove bytes rest on durable media. Durability depends on both `force`/flushing in the application and how lower layers honor those requests.

## 4. Visibility, Atomicity, and Durability Are Three Distinct Properties

| Property | Question | Example |
|---|---|---|
| Visibility | Can readers observe the new content? | Bytes read back via channel |
| Atomicity | Do readers see either complete old or new versions rather than intermediate states? | Atomic rename |
| Durability | Do changes survive crashes or power loss? | File data and metadata synced per contract |

Atomic move does not automatically mean durable. Forcing a file does not automatically make renames atomic. An application needs both a publication protocol and rules for syncing data and directory metadata.

## 5. `FileChannel.force` in Java

`FileChannel.force(metadata)` requests flushing written file contents to the storage device per the API contract. Java documentation guarantees flushing to the underlying device only when the file resides on local storage; for non-local storage, the API provides no equivalent guarantee. With `metadata=true`, implementations also request flushing file metadata; `metadata=false` focuses on content. Exact support and guarantees still depend on storage type and provider.

A write loop must drain the buffer before forcing:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path file, ByteBuffer data) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        while (data.hasRemaining()) {
            int written = channel.write(data);
            if (written <= 0) {
                throw new IOException("Write made no progress");
            }
        }
        channel.force(true);
    }
}
~~~

This example uses `CREATE_NEW` to avoid overwriting existing files. In real applications, files are typically written within transactions or generations; forcing payload alone is insufficient if commit markers, manifests, or directory entries are not yet published per protocol.

## 6. Limitations of `force`

Do not over-infer from `force` returning successfully:

- It does not sync other files the application has not forced.
- It does not guarantee a newly added directory entry is durable.
- It does not provide multi-file atomicity.
- It does not guarantee remote filesystems or unsupported providers share local-disk semantics.
- It cannot fix firmware or controllers that misreport flush completion.
- It does not replicate data across failure domains.

If the application must survive power loss, verify whether the filesystem, mount, hypervisor, volume, and hardware honor flushes per contract.

## 7. Atomic Move and Directory Entry Durability

`Files.move` with `ATOMIC_MOVE` asks the provider for an atomic move if supported. Atomic moves are generally available only within the same filesystem. If unsupported by the provider, `AtomicMoveNotSupportedException` may be thrown.

Atomicity describes how changes are observed; durability describes whether changes survive crashes. After renaming, directory metadata may need separate syncing to ensure the new name persists across power loss.

Java NIO offers no portable directory-`fsync` API that works uniformly across all OSes and providers. Some platforms permit opening directories and forcing via platform-specific APIs; others disallow that approach. When directory durability is mandatory, use a verified platform/provider-specific implementation and document limitations.

## 8. Writing Immutable Generations Before Publishing

A useful organization writes a new generation file under a unique name, forces it, and then publishes metadata referencing the generation:

~~~text
1. Create temp in target filesystem
2. Write complete generation
3. Force generation file
4. Rename temp to unique immutable generation name
5. Commit manifest/pointer using tested publication protocol
6. Make directory metadata durable according to platform contract
~~~

Immutable generation files prevent backups or readers from seeing a file mutated mid-read. Manifests or journals decide which generation is committed. Recovery can identify orphaned generation files if a crash happens after rename and before manifest commit.

## 9. Example: Publishing a New Generation File

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static Path publishUniqueGeneration(
        Path generationDirectory,
        String generationId,
        ByteBuffer payload) throws IOException {

    if (generationId == null
            || !generationId.matches("[A-Za-z0-9_-]{1,80}")) {
        throw new IOException("Invalid generation ID");
    }

    // Caller must hold a shared writer lock throughout check and publish.
    Path temp = Files.createTempFile(
            generationDirectory, ".generation-", ".tmp");
    Path target = generationDirectory.resolve(generationId + ".seg");

    try {
        if (Files.exists(target)) {
            throw new IOException("Generation ID already exists");
        }
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE)) {
            while (payload.hasRemaining()) {
                int count = channel.write(payload);
                if (count <= 0) {
                    throw new IOException("Write made no progress");
                }
            }
            channel.force(true);
        }

        // generationId must be unique; target is not yet in use.
        Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
        return target;
    } catch (IOException | RuntimeException | Error failure) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException | RuntimeException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

This example publishes only a unique generation name and never replaces an existing file. Checking that target does not exist is safe only while the caller holds a writer lock obeyed by all other writers; `Files.exists` alone does not eliminate races without coordination. It requires a provider supporting `ATOMIC_MOVE`; if unsupported, the operation fails and the caller handles it per policy. Once the generation appears, the application still must commit the manifest via a separate protocol. If a crash happens after move, the generation may exist unreferenced; recovery must classify it rather than assuming it is committed.

## 10. Why Not Use This Pattern to Replace the Current Manifest?

Replacing an existing manifest has different semantics from publishing a new uniquely named file. When `ATOMIC_MOVE` is requested, existing-target behavior depends on the provider; never assume all filesystems overwrite identically.

Manifest designs require a publication strategy verified on the target provider, such as versioned manifests plus a commit pointer updated via a dedicated protocol. Test existing targets, post-rename crashes, and unsynced directory metadata.

## 11. Inspecting Filesystem and `FileStore`

At startup or deployment, record:

- Active filesystem/provider.
- `FileStore` name/type if supplied by provider.
- Mount point and mount options.
- Read-only versus read-write.
- Capacity, quotas, and free space.
- Whether atomic move is supported within the same volume.
- Whether file locks operate across processes.
- Under which contract `force`/flush is backed by the storage backend.

`Files.getFileStore` and `FileStore.type()` expose useful descriptors, yet do not prove durability semantics. Two mounts of the same filesystem type can have different mount options, caches, controllers, and failure domains.

## 12. Never Treat Identical `FileStore` as Proof of Atomicity

Comparing `FileStore` between source and target parents is a useful screening check. However, it does not prove the provider supports atomic move for every path pair or scenario. Only an actual `ATOMIC_MOVE` operation on the target filesystem confirms the provider accepts the request under test conditions.

Never silently fall back to copy/delete while continuing to claim atomicity. If a fallback is designed, it needs its own protocol and explicitly documented semantics.

## 13. Local Disk Infrastructure

On physical hosts, inspect:

- Filesystem and mount options.
- Disk/controller write caches.
- Whether devices have power-loss protection.
- Whether firmware honors flush/FUA.
- Whether RAID/controllers have battery-backed or protected cache.
- Filesystem journal and barrier semantics.
- Service account permissions and quotas.

Never disable barriers or alter mount options to boost benchmarks without evaluating durability impact. Faster benchmarks can come at the price of losing data after power failures.

## 14. Virtual Machines and Virtual Disks

In VMs, guest filesystems forward flush requests through virtual block devices to the hypervisor and storage backend. Verify the full chain:

- Is the virtual disk persistent or ephemeral?
- Does the hypervisor pass flush/discard semantics down to the backend?
- Does host caching use write-through or write-back?
- Is write-back cache protected if the host loses power?
- Do snapshots/clones affect consistency?
- Do live migration or host failovers preserve acknowledged writes?

Never use guest filesystem tests to conclude the host storage executes flushes without platform documentation or testing.

## 15. Containers and Persistent Volumes

Container filesystems may be copy-on-write writable layers. Data in those layers can vanish when containers are replaced. Persistent data should live on volumes with container-independent lifecycles.

At deployment, verify:

- The right volume is mounted at the storage root.
- Mounts are not missing at container start.
- Volumes are not unintentionally read-only.
- UID/GID and ACLs permit service operations.
- Storage classes have appropriate durability and replication.
- Rescheduling a Pod to another node still sees the intended volume.
- CSI drivers honor flushes, snapshots, and detach/attach per contract.

If the volume is unmounted, the application must never auto-create an empty directory of the same name in the container layer and boot as a valid store.

## 16. Kubernetes PersistentVolume and StorageClass

Attributes to verify per cluster and CSI driver:

- `StorageClass` and provisioner.
- Volume mode: filesystem or block.
- Access mode and concurrent attachment behavior.
- Reclaim policy.
- Topology/zone binding.
- Snapshot support and consistency semantics.
- Expansion, detach/attach, and fencing.
- Encryption at rest and replication.

An access mode allowing mounts does not mean the application can safely multi-write. If multiple Pods mount the same volume, the store still needs inter-process coordination and matching filesystem semantics.

## 17. Network Filesystems

NFS and SMB add servers, networks, protocol caches, and server-side storage to the I/O path. Verify:

- Versions and protocol options.
- Client caching and close-to-open consistency.
- Server export/share configurations.
- Synchronous versus asynchronous write behavior.
- Lock managers and lease recovery.
- Server-side stable storage contracts.
- Network partitions and reconnection behavior.

`FileLock`, atomic renames, and `force` can differ from local filesystems. Test across multiple clients/hosts and server restarts. Never use a network filesystem for a multi-writer store solely because a single-process test passed.

## 18. Cloud Block Volumes

Cloud block storage provides VM-attached volumes with distinct durability, replication, and performance tiers. Read vendor contracts and verify:

- Where are acknowledged writes replicated before completion?
- How are guest flush/FUA calls handled?
- Can the volume attach to another host after host failure?
- Are there IOPS/throughput limits and burst credits?
- Are snapshots crash-consistent or application-consistent?
- Is replication synchronous or asynchronous?
- Are availability zone and regional failures covered?

Never infer durability from service names or advertised replica counts. Confirm the exact tier, region, encryption, snapshot policy, and SLA governing the volume.

## 19. Object Storage Is Not a Filesystem

Object storage typically exposes PUT/GET/versioning APIs rather than `FileChannel` and POSIX renames. If storing backups or segments on object storage, build a dedicated adapter:

- Uploads complete when the provider confirms commit per API.
- Incomplete multipart uploads must never be treated as whole objects.
- Version IDs and ETags are not necessarily content checksums.
- Conditional writes or generation preconditions protect concurrent updates.
- Manifests publish only after all object dependencies are verified.
- Restores verify content checksums independently.

Never assume `Files.move` or `FileChannel.force` applies to object stores mounted via adapters without verifying the adapter's contract.

## 20. Volume Snapshots and Backups

Volume snapshots may be crash-consistent: reflecting the volume as if the machine stopped abruptly. That does not guarantee application consistency if transactions span multiple files or unforced buffers.

To produce an application-consistent snapshot:

1. Block or coordinate writers at a transaction boundary.
2. Flush/force journals and data per protocol.
3. Seal manifests/generations/high-water marks.
4. Trigger volume or snapshot-group snapshots.
5. Verify snapshot completion.
6. Resume writers.
7. Restore snapshots into an isolated environment and run recovery.

If data spans multiple volumes, use snapshot groups or an application protocol ensuring all volumes share a consistency point.

## 21. Replication Does Not Replace Backups

Replication helps survive node or volume failures per design, yet can propagate logical bugs, accidental deletions, corruption, or ransomware. Backups require separate retention and failure domains.

Verify:

- Replica acknowledgement policies.
- Replication lag.
- Failover/fencing.
- Split-brain prevention.
- Immutable or protected backups.
- Restores independent of production credentials.
- Actual RPO/RTO after failover and restore.

With asynchronous replication, acknowledged writes may not have reached replicas when the primary fails. Contracts must state this boundary clearly.

## 22. Durability in Multi-Instance Environments

When multiple instances access a store:

- All must use the same storage root and format version.
- Writer protocols must use locks or a coordinator.
- Lock semantics must be tested across hosts.
- Leases require fencing tokens to block stale owners from continuing writes.
- Recovery runs only under an exclusive barrier.
- Backup pins must survive process restarts.

If the filesystem lacks strong enough coordination, use a writer service or multi-node storage engine instead of assuming `FileLock` is a distributed lock.

## 23. Auditing the Real Deployment Configuration

Each deployment needs a versioned inventory:

| Item | Values to record |
|---|---|
| Environment | dev, test, staging, production |
| Runtime | OS, kernel, JVM version |
| Deployment | bare metal, VM, container, Kubernetes |
| Storage | device/volume class, provider, region/zone |
| Filesystem | type, version, mount point |
| Mount | options, read-only, cache behavior |
| Identity | UID/GID or service account, ACLs |
| Coordination | local lock, network lock, lease/fencing |
| Durability | `force` contract, replication acknowledgement |
| Backup | schedule, snapshot type, retention, restore target |

Do not record only environment names. Staging should match production on properties affecting durability; if they differ, document the differences and run additional tests.

## 24. Failure-Domain Test Matrix

| Test | Appropriate environment | Evidence to gather |
|---|---|---|
| Process kill mid-write | Real test volume or equivalent | Recovery retains ACKs, drops uncommitted tail |
| JVM crash before/after `force` | Child JVM on target filesystem | Journal and record state after restart |
| Kernel reboot | Dedicated test VM/host | Forced records remain intact |
| Power loss | Controlled hardware lab | Acknowledged writes and filesystem consistency |
| VM termination | Virtual disk test | Reattached volume recovers cleanly |
| Host failure | Cluster/lab or provider fault test | Failover, fencing, and acknowledged data |
| Network partition | NFS/SMB/cluster test | Timeouts, lock recovery, zero split-brain |
| Volume detach/reattach | Staging cloud environment | Store identity and data integrity |
| Snapshot restore | Isolated restore environment | Manifest, WAL replay, and checksums |
| Zone failure | Provider DR exercise | RPO/RTO and replica/backup recovery |

Never run arbitrary power-loss, host-termination, or volume-detachment tests in production. These tests require isolated environments, recovery plans, and operational approvals.

## 25. Testing Durability with Operation Logs

A harness should log operation IDs and outcomes:

~~~text
BEGIN tx-101
WRITE tx-101
FORCE tx-101
COMMIT tx-101
ACK tx-101
BEGIN tx-102
WRITE tx-102
CRASH
~~~

After restart, inspect the store and compare:

- Every transaction with `ACK` must exist.
- Un-ACKed transactions may exist if commit persisted; retries must be idempotent.
- Transactions lacking commit evidence must never replay.
- Sequences and indexes must match.
- Manifests reference only published generations.

Do not require every un-ACKed transaction to vanish; callers can lose an ACK after a commit already succeeded. APIs need idempotency keys to resolve ambiguous outcomes.

## 26. Measuring Durability and Performance Separately

Benchmarking write latency does not prove durability. Cached configurations can run very fast while failing to flush down to storage as required.

Measure separately:

- Unforced write throughput.
- `force` latency and P95/P99.
- Group-commit throughput.
- Latency when volumes approach IOPS caps.
- Latency when caches/burst credits deplete.
- Error rates and timeouts.
- Post-crash recovery duration.

Compare configurations only under equivalent durability contracts. Never strip `force` during benchmarks and use those numbers to predict production latency with `force` enabled.

## 27. Inspecting Devices and Write Caches

Devices, controllers, or hypervisors may have volatile write caches. Flush commands must propagate and execute properly. If a lower layer reports flush completion before bytes hit durable media, the application cannot fix that by calling `force` repeatedly.

Work with vendors/platform teams to confirm:

- Write cache policies.
- Power-loss protection.
- Flush/FUA propagation.
- Controller battery/capacitor health.
- Firmware and driver versions.
- Storage backend acknowledgement semantics.

Never change cache modes in production solely to improve benchmarks without evaluating failure behavior.

## 28. Checking Space, Quotas, and Writeback Pressure

Nearly full disks or exhausted quotas can cause writes, forces, journal updates, and recovery to fail together. Monitor:

- Free bytes and inode availability.
- Project/user quotas.
- Volume capacity and expansion status.
- Writeback errors.
- IOPS/throughput throttling.
- Queue depth and latency.
- Space needed for recovery and temporary files.

Leave reserve space for journals, manifests, and recovery metadata. Never delete commit evidence or backup dependencies merely to free immediate disk space.

## 29. RPO, RTO, and Durability Objectives

RPO defines maximum acceptable data loss measured in time or sequence. RTO defines target service recovery time.

A local volume's durability contract may protect acknowledged writes against process/host restarts without protecting against total volume loss. For larger failure domains, backups/replication govern RPO and RTO.

Measure RPO from the latest verified backup/replica, not a backup job that merely started. Measure RTO through restore drills matching production data sizes, networking, and compute.

## 30. Signals to Monitor

- `force` latency and `force` failures.
- Write/flush error rates.
- Read-only filesystem remounts.
- Volume detach/attach events.
- IOPS, throughput, queue depth, and throttling.
- Free space, inodes, and quotas.
- Replication lag and replica health.
- Snapshot/backup completion and verification.
- Recovery duration and corruption/quarantine counts.
- Store generation, sequence, and manifest consistency.

Combine application metrics with OS, hypervisor, CSI driver, storage provider, and network telemetry. A single Java dashboard cannot see the full storage stack.

## 31. Procedure for Qualifying a New Environment

1. Record OS, JVM, filesystem, volume, and mount options inventory.
2. Verify the storage root points to the intended persistent volume.
3. Run read/write and `force` probes in a dedicated test directory.
4. Test atomic move and existing-target behavior.
5. Test `FileLock` across processes/hosts if sharing volumes.
6. Run process crash tests at each commit boundary.
7. Run VM/host/power-loss tests in a lab matching the failure model.
8. Create a snapshot and restore into an isolated environment.
9. Verify records, checksums, sequences, indexes, and manifests.
10. Measure RPO/RTO, throughput, and tail latency.
11. Archive evidence alongside exact environment configurations.
12. Promote the environment to production only when the contract is accepted.

## 32. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `write` return as durable | ACK before data syncs | Force per commit protocol |
| Treating atomic move as durable | Renames lost after crash | Sync file and directory metadata per platform |
| Assuming `force` guarantees all storage | Remote/providers have different semantics | Verify provider contracts |
| Testing process kills and claiming power-loss safety | Misses volatile caches | Power-loss tests in labs |
| Using container layers as data stores | Data lost on recreation | Persistent volumes |
| Trusting `FileLock` on all network FS | Locks may not coordinate as expected | Cross-host testing and fencing |
| Treating snapshots as application-consistent | Partial transactions captured | Flush/barriers and recovery-aware restores |
| Treating replication as backups | Bugs/deletes replicated | Independent immutable backups |
| Comparing environments solely by filesystem name | Mounts/caches/providers differ | Full deployment inventories |
| Omitting `force` in benchmarks | Underestimates production latency | Benchmark under the same durability contract |

## 33. Deployment Acceptance Checklist

- [ ] Durability contract defines failure models and ACK boundaries clearly.
- [ ] `FileChannel` write loops handle partial writes.
- [ ] `force` is invoked per transaction protocol.
- [ ] Atomicity and durability are evaluated separately.
- [ ] Directory metadata durability has a platform-appropriate solution.
- [ ] Filesystem/provider/mount options are documented.
- [ ] VM/hypervisor flush behavior is verified.
- [ ] Containers use persistent volumes with proper lifecycles.
- [ ] Network filesystem locks/renames/forces are tested across hosts.
- [ ] Cloud volume tiers and replication acknowledgements are verified.
- [ ] Object storage uses dedicated adapters and commit semantics.
- [ ] Backups/snapshots are verified via restore drills.
- [ ] Power-loss tests run in isolated labs when required by contract.
- [ ] All ACKed transactions survive their corresponding failure tests.
- [ ] RPO/RTO and evidence are archived per environment.

## 34. Self-Check

1. Why do process crash tests not prove power-loss durability?
2. What does `FileChannel.force(true)` guarantee, and what does it not guarantee?
3. How does atomic move differ from directory entry durability?
4. Why does Java NIO not provide a portable directory `fsync`?
5. Which properties must be verified on VMs and cloud block volumes?
6. Why do containers require persistent volumes?
7. How do NFS/SMB affect `FileLock` and `force`?
8. How does object storage differ from filesystems in commit semantics?
9. Why does replication not replace backups?
10. What evidence must be gathered before accepting a production environment?

Durability verification must start from explicit failure models and ACK commitments. Java can request writes and flushes, yet final durability depends on the filesystem, kernel, hypervisor, controller, volume, and provider. Evaluate atomicity, file durability, directory metadata, and replication as distinct properties; then run fault tests on matching infrastructure and execute restore drills. Only when ACKed data survives the committed failure models—backed by measured RPO/RTO—is there sound basis to accept a deployment environment.
