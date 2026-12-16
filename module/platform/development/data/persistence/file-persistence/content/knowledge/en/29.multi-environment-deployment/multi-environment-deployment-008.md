# Preventing Multiple Application Instances from Writing Shared Files Without a Proper Protocol

When an application runs as a single process, writing data to a directory is usually straightforward. When deploying multiple replicas, blue/green deployments, or multiple environments mounting the same storage area, each instance can see the same files and believe it has the right to update them. Two writers can read the same old revision, generate new contents independently, and publish one after another; the final outcome can lose an update, interleave records, or leave indexes and data out of sync.

Placing multiple instances behind a load balancer does not automatically create a write coordination mechanism. Atomic rename only makes a single file rename atomic within the filesystem's capabilities; it does not resolve contention between two writers. `FileLock` can help on local filesystems, yet it is not a portable distributed locking protocol across every NFS, SMB, or storage provider.

This lesson analyzes deploying file persistence across multiple processes, multiple hosts, and multiple environments. The goal is to establish clear data ownership, select a single-writer model or fenced coordination mechanism, isolate storage across dev/staging/production, and establish rollout, backup, restore, and testing workflows to prevent multiple application instances from unintentionally writing shared files.

## 1. Distinguishing Multiple Instances and Multiple Environments

These two concepts are related but distinct:

- Multiple instances: multiple processes or containers running the same application, typically serving the same environment and dataset.
- Multiple environments: development, test, staging, production, or independent deployment zones with separate configurations, data, and lifecycles.

A production cluster may have multiple instances sharing one store. A staging environment may have multiple instances using a separate staging store. Danger arises when multiple writers lack a coordination protocol, or when environments accidentally point to the same storage root.

Answer three questions before deploying:

1. Do instances need to see the same data state?
2. How many writers are allowed to update the same logical store or partition?
3. What mechanism guarantees two writers do not commit conflicting changes concurrently?

Without concrete answers, never mount a directory containing mutable data into all replicas and let every replica write freely.

## 2. Common Storage Topologies

| Topology | Data seen | Main risk | Mitigation |
|---|---|---|---|
| Each instance has its own local disk | Each replica holds its own copy | Requests routed to another replica see different data; data lost on instance replacement | Use only for cache/scratch or add a replication protocol |
| Multiple processes on same host, same local filesystem | Same files on one machine | Lost updates, inter-process races | Single writer or tested lock/version protocol |
| Multiple hosts mounting NFS/SMB | Shared namespace over network | Locks, caches, renames, and durability depend on provider | Dedicated writer or fenced coordinator |
| Multiple read-only replicas | Same immutable data | Stale caches or generation changes mid-read | Publish immutable generations and pin versions |
| One writer service, many readers | Single writing authority | Writer is a scaling/HA focal point | Queues, partitioning, and fenced failover |
| Each environment has its own store | Isolated data | Misconfiguration or unsafe data copying | Environment identity, permissions, and clear pipelines |

Separate local disks are not shared storage. If a load balancer sends the next read to another replica, the application can return stale data or miss a newly written file. Sticky sessions change only the probability of hitting the issue; they create neither durability nor replication.

## 3. Invariants to Preserve with Multiple Writers

A multi-instance design must protect at least these invariants:

- A logical commit must never be applied twice.
- Two updates based on the same revision must never silently overwrite each other.
- Readers observe only completely published generations.
- Data, indexes, manifests, and operation ledgers must align on the same recovery point.
- An old writer must not continue writing after ownership transfers to a new writer.
- One environment must never write to another environment's storage.
- Backups and restores must not mutate the active store outside a cutover protocol.

Atomic file replacement protects only a single file-publish step. It does not automatically enforce invariants across multiple files, requests, or hosts.

## 4. Why Two Writers Can Cause Lost Updates

Suppose a file is at revision 12 and two instances read it concurrently:

~~~text
Time        Instance A              Instance B
---------   ----------------------  ----------------------
t1          read revision 12
t2                                  read revision 12
t3          compute new content A
t4                                  compute new content B
t5          write temp-A
t6                                  write temp-B
t7          rename temp-A -> data
t8                                  rename temp-B -> data

Result: content A is replaced by content B.
        A's update may already have been reported as succeeded.
~~~

Both renames can succeed and the file at every instant remains structurally complete. Yet A's logical update is lost. This is a lost update, not a torn write.

The solution must verify revisions or serialize write ownership. Making temp files safer does not resolve this contention.

## 5. Atomic Move Is Not a Distributed Transaction

`ATOMIC_MOVE`, when supported by the provider, makes a move observable as an atomic change within the semantics committed by the provider. It does not:

- Compare revisions prior to publishing.
- Lock a logical key across multiple writers.
- Guarantee atomic moves across all filesystems.
- Create an atomic transaction across data files, indexes, and manifests.
- Stop an old writer from publishing after a new leader takes ownership.
- Guarantee directory metadata durability across power loss on all platforms.

Temp files should reside on the same filesystem as targets to avoid cross-device moves. Adapters must catch and handle `AtomicMoveNotSupportedException` per policy. Never silently fall back to copy-then-delete when the contract requires atomic replacement.

## 6. Prefer the Single-Writer Model When Possible

For file storage, single-writer is usually the simplest and most verifiable model:

~~~text
                 +------------------+
HTTP / jobs ---> | Application APIs |
                 +--------+---------+
                          |
                          v
                 +------------------+
                 | Writer service   |
                 | serialize writes |
                 +--------+---------+
                          |
                          v
                 +------------------+
                 | Shared file store|
                 +------------------+

Read replicas ----------------------> immutable/read-only store
~~~

Multiple application instances send commands to a writer service or durable queue. Only the writer owns the right to publish data. Readers can scale independently as long as they read committed generations.

Single-writer does not mean running a single machine for the entire system forever. You can run multiple writer services if each writer owns a dedicated partition and never writes across another's partition. Ownership transfers must follow an explicit protocol.

## 7. When to Use One Writer Process and Multiple Reader Processes

This model fits when:

- The file format requires a single append ordering.
- Indexes or catalogs are updated synchronously with data.
- The lock provider lacks reliable distributed semantics.
- Write workload is small enough that one writer does not bottleneck.
- Readers can operate on snapshots or immutable generations.

The writer can batch commands, append to the journal, force in batches, and publish checkpoints. Readers use completed generations or checkpoints; never open mutable files while a writer is modifying them unless the format explicitly supports concurrent reads.

If write throughput must scale, partition the data or migrate to a storage engine supporting concurrent writers. Increasing the number of processes writing to the same file usually increases only contention and recovery complexity.

## 8. `FileLock` on the Same Host

Java NIO `FileLock` can coordinate processes on the same host on filesystems supporting the required semantics. Locks are typically advisory: other processes must obey the same protocol. File locks are held on behalf of the entire JVM, so use `synchronized` or `ReentrantLock` to coordinate threads inside the same process. Two overlapping file lock regions in the same JVM can cause `tryLock` to throw `OverlappingFileLockException`; across processes, `tryLock` returns `null` if the lock is held.

The example below illustrates an exclusive process lock on a local filesystem:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class WriterAlreadyRunningException extends Exception {
    WriterAlreadyRunningException(Throwable cause) {
        super("Another writer owns the local store", cause);
    }

    WriterAlreadyRunningException() {
        super("Another writer owns the local store");
    }
}

static void runAsLocalWriter(Path lockPath) throws Exception {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        final FileLock lock;
        try {
            lock = channel.tryLock();
        } catch (OverlappingFileLockException overlap) {
            throw new WriterAlreadyRunningException(overlap);
        }

        if (lock == null) {
            throw new WriterAlreadyRunningException();
        }

        try (FileLock held = lock) {
            runWriterLoop();
        }
    }
}

static void runWriterLoop() throws IOException {
    // Process commands and commit them through the store protocol.
}
~~~

If the lock cannot be acquired, the process must fail fast or wait according to a bounded deadline policy. Never keep writing as if the lock had succeeded. The lock file must sit in a stable directory with proper access permissions.

This example is solely a coordination mechanism on a tested local filesystem. Never generalize that the same code forms a safe distributed lock over NFS or SMB.

## 9. Never Delete a Lock File to Release a Lock

`FileLock` binds to the open file/channel held by the process. If one process unlinks the lock file pathname while another still holds a handle, and then creates a new file with the same name, the two processes may be locking two distinct file objects.

Therefore:

- Create a stable lock file once.
- Never atomically replace the lock file.
- Never delete the lock file just because the owner process appears dead.
- Let the OS release locks when channels/processes close.
- Use separate metadata to diagnose ownership, without treating that metadata as a lock.

The existence of a lock file does not mean a lock is currently held. Conversely, deleting and recreating a lock file does not prove no old process still holds a handle.

## 10. `FileLock` Does Not Automatically Become a Distributed Lock

With network filesystems, lock semantics depend on protocol, server, client, mount options, failover, and provider implementation. Client caches or server reboots can change behavior in ways local unit tests miss.

Before using `FileLock` across multiple hosts, run integration tests on the exact:

- Filesystem type and server version.
- Client OS and JDK/provider.
- Mount options and cache behavior.
- Network partitions and reconnects.
- Server failovers/restarts.
- Two processes on two hosts contending for the lock.

If locking cannot be proven safe across fault scenarios, use a dedicated writer service or specialized coordinator. Do not take two processes failing to collide during normal operation as sufficient proof of distributed safety.

## 11. Leases and Fencing Tokens

Distributed leases let an owner hold rights for a bounded period. However, lease expiration does not automatically halt the old process. A host experiencing a long pause can wake up after its lease expired and resume writing.

Fencing tokens solve this using a monotonically increasing epoch:

~~~text
Coordinator issues token 41 to writer A
Writer A pauses
Lease A expires
Coordinator issues token 42 to writer B
Writer B writes with token 42
Writer A wakes up, tries to write with token 41
Storage/commit gate rejects token 41
~~~

Critical condition: the commit target must check the token and reject stale tokens. Merely issuing tokens from a coordinator and writing directly to files without a token-checking gate does not achieve fencing.

Ordinary filesystems lack general-purpose compare-and-set on metadata records to enforce epochs natively. You can place the commit gate in a writer service, metadata store, or coordinator supporting atomic conditional updates. Without a token-enforcing gate, prefer a fixed single writer or an alternative storage solution.

## 12. Leader Election Is Insufficient Without Fencing

Leader election determines who the coordinator currently considers leader. It does not guarantee the old process has stopped writing in all situations.

A safe protocol requires:

1. Issuing ownership with a monotonically increasing epoch.
2. Allowing the new writer to begin only after new ownership is confirmed.
3. Checking the current epoch on every commit.
4. Rejecting commits carrying old epochs.
5. Disallowing speculative self-renewal by a writer when the coordinator is unreachable.

Never use local machine timestamps as fencing tokens. Clocks can skew, jump, or be adjusted. Use sequences issued by a consistent coordinator.

## 13. Partitioning for Safe Multi-Writer Scaling

If workloads require multiple writers, divide the store into partitions with clear ownership:

~~~text
Partition 00 -> Writer A -> files/00/
Partition 01 -> Writer B -> files/01/
Partition 02 -> Writer C -> files/02/
Partition 03 -> Writer D -> files/03/
~~~

Each key maps deterministically to one partition. Each partition has at most one active writer at any time. Distinct partitions can be written in parallel.

Define:

- Hash/routing function and its version.
- Partition count and rules for changing partitions.
- Owner/epoch per partition.
- Partition handoff and old-writer draining procedures.
- Per-partition snapshots/backups and global consistency points.
- Handling of transactions touching multiple partitions.

Changing partition counts can shift key ownership. Never change routing functions casually during rolling deployments if two versions might compute different partitions.

## 14. Queues with One Consumer Writer per Partition

A durable queue can serialize commands:

~~~text
API replicas
    |
    v
Durable command queue
    |
    +---- partition 00 ---> consumer 00 ---> store/00
    |
    +---- partition 01 ---> consumer 01 ---> store/01
    |
    +---- partition 02 ---> consumer 02 ---> store/02
~~~

Consumers ACK commands only after the commit protocol meets the durability contract. If a consumer crashes after commit and before ACK, the command may be redelivered; hence consumers still require idempotency keys and a deduplication ledger.

Queues do not solve everything on their own. You still need retention, backpressure, poison-message handling, ordering keys, replay policies, and queue backups alongside the file store.

## 15. When to Move to a Database or Object Storage

File persistence fits when data has simple structure, clear write ownership, and application-controlled protocols. Consider another storage engine when:

- Multiple hosts must update the same records concurrently.
- Complex multi-record transactions are needed.
- Conditional writes/CAS, versioning, or distributed coordination are required.
- Flexible querying/indexing is needed.
- Built-in replication and failover are required.
- Shared filesystem semantics cannot be controlled.

Databases offer transactions and concurrency control. Object storage often provides object versioning and conditional requests depending on the service. Those choices still require consistency, retry, and idempotency design, yet are generally better suited than building a distributed write protocol on top of a file share.

## 16. Separating Storage Roots Across Environments

Development, test, staging, and production must have distinct storage identities:

~~~text
/srv/app-data/dev/
/srv/app-data/test/
/srv/app-data/staging/
/srv/app-data/prod/
~~~

This is an illustrative layout. Separate volumes, buckets, shares, or accounts can be used. What matters is that a staging configuration cannot accidentally point to the production root.

Each environment should have its own:

- Storage root or volume identity.
- Service account and ACLs.
- Encryption key/key ID per separate policy.
- Backup retention and restore targets.
- Environment ID recorded in the manifest.
- Production permissions restricted away from dev/test pipelines.

Do not rely solely on directory names. Mount aliases, symlinks, or environment variables can make two different paths resolve to the same data area.

## 17. Verifying Storage Identity at Startup

Store metadata may record:

~~~yaml
environment: staging
storeId: file-store-staging-01
formatVersion: 4
generation: 182
writerEpoch: 27
ownerService: file-writer-staging
~~~

This is illustrative metadata; `writerEpoch` provides fencing only if the commit gate actually checks it. Environment and store ID must be compared against deployment configuration before permitting writes.

Startup validation should fail closed if:

- The environment in the manifest mismatches the configured environment.
- The store ID is not in the allowlist.
- The actual root is not the expected mount/volume.
- The format version is unsupported by the binary.
- Writer ownership is unconfirmed.
- The process is permitted only to read while configuration requests writes.

Never auto-create fresh metadata or initialize a store when an unexpected root is detected. It could be misattached production data.

## 18. Identical Paths Do Not Mean Identical Storage

The path `/data/app` can point to:

- Each container's local disk.
- A persistent volume attached to a single node.
- An NFS export.
- An SMB share.
- A bind mount to a host directory.
- A symlink to another area.

Conversely, two different paths can point to the same filesystem object. Deployment manifests must specify volume/share identities, not merely path strings.

In Java, `toRealPath` can help uncover symlinks and canonical paths in some cases, yet does not prove two hosts see the same remote object or share the same cache state. Check mount metadata via deployment/platform tooling and confirm via integration tests.

## 19. Read-Only Mounts for Non-Writing Replicas

One way to reduce risk is mounting read-write only into the writer service. Other API replicas use read-only mounts or read via a service:

- The writer has permissions to create temps, force, publish, and update metadata.
- Readers cannot accidentally modify or delete files.
- Readers pin verified generations.
- When a new generation is published, readers transition to it per protocol.

Read-only permissions do not replace integrity checks. Readers must still detect checksum mismatches, schema incompatibilities, and missing files.

If readers hold an older generation open, do not delete that generation immediately upon publishing a new one. Use retention/grace periods or reference tracking so active readers do not lose files.

## 20. Rolling Deployments with Two Versions Running Concurrently

During a rolling deployment, old and new instances can coexist briefly. If both write to the same store, ensure:

- Only one writer owner exists at a time.
- The new schema remains compatible with old readers during the overlap window.
- The old writer stops writing once ownership transfers.
- Migrations do not run concurrently across all replicas.
- Rollbacks do not cause old binaries to write a new format they do not understand.

Isolate migrations into a dedicated job/owner. Application replicas must not auto-run migrations at startup if multiple instances can boot simultaneously.

## 21. Expand-and-Contract for Schema Changes

A rollout typically has three phases:

1. Expand: add new fields/record formats such that old binaries can ignore or still read them.
2. Migrate: convert data via a job with clear ownership and checkpoints.
3. Contract: drop old format support only after all old readers/writers have stopped and backup/rollback policies permit.

If the format lacks backward compatibility, build a new immutable generation and perform a controlled cutover. Retain the old generation for rollback per policy, while forbidding old binaries from writing to the new generation.

## 22. Blue/Green Deployments Cannot Share a Writer Unconditionally

Blue and green can both serve traffic during transition. If both write to the same store:

- The two versions may serialize differently.
- One version may drop fields added by the other.
- Indexes or checkpoints may use incompatible formats.
- Rollbacks may fail to read data written by green.

Safer options:

- Only one color holds the writer role; the other runs read-only.
- Pause writes during a brief cutover.
- Route through a command queue with a single writer owner.
- Write to an independent generation, verify, and switch the pointer.
- Ensure pre-tested backward/forward compatibility.

Never let a load balancer decide writer ownership. Traffic routing is neither locking nor leader election.

## 23. Shutdown and Writer Ownership Transfer

Before stopping a writer:

1. Stop accepting new commands.
2. Drain queues or persist pending offsets/sequences.
3. Finish or explicitly mark in-flight transactions.
4. Force and publish a checkpoint per durability protocol.
5. Record final owner/epoch state.
6. Close channels and release locks.
7. Only then allow the new writer to claim ownership via the coordinator.

If shutdown times out, the new process must never assume the old writer has stopped. Verify lock/lease/epoch per protocol. With fencing, the old writer may still be alive, yet commits carrying the old epoch will be rejected.

## 24. Preventing Split-Brain When Coordinator Connectivity Fails

Split-brain occurs when two nodes both believe they hold write ownership—for example, two nodes lose contact with the coordinator and each keeps running independently.

Safety rules:

- Never self-grant write ownership when ownership cannot be verified.
- Stop committing once the lease expires.
- New writers receive new epochs.
- The storage commit gate rejects old epochs.
- Alert on `ownership unknown` conditions.

Availability may drop while the coordinator is impaired. On file storage without fencing, halting writes is generally safer than letting two writers proceed.

## 25. Backups with Multiple Instances

Backups must follow the store's protocol:

- Only the writer or snapshot coordinator creates checkpoints.
- Record store ID, environment, generation, and committed sequence.
- Snapshot data/index/manifest at a single recovery point.
- If using a WAL, record the exact sequence range needed for replay.
- Keep the backup source immutable during copy/verification.
- Prevent one environment from backing up to or overwriting another environment's backup catalog.

Never let every replica run a cron backup job to the same destination using fixed filenames. Use a dedicated scheduler/leader or backup service with idempotent job IDs and ownership.

## 26. Restores Must Not Overwrite the Active Store Outside Cutover

Restores must happen in a dedicated staging root:

~~~text
active generation: gen-182
restore staging:   gen-183-candidate
verification:      checksum + WAL + logical invariants
cutover:           update active pointer under writer ownership
retention:         keep gen-182 until rollback window ends
~~~

Publish the candidate only after verification passes and writer ownership is held. If restoring into a different environment, issue a new store ID or explicitly confirm identity cloning per policy; prevent two independent stores from sharing an identity and emitting commands together.

Never run restores concurrently from multiple replicas. Restore jobs require dedicated locks/ownership, progress state, and crash recovery.

## 27. Deployment Configuration Must Declare Write Mode

Illustrative configuration:

~~~yaml
storage:
  environment: production
  storeId: file-store-prod-01
  root: /srv/app-data/prod
  accessMode: READ_ONLY
  writerPartition: null
  requireOwnership: true
  formatVersion: 4
~~~

Read replicas can use `READ_ONLY`. Writers receive `WRITE_SINGLE_OWNER` or `WRITE_PARTITIONED` with verified partition/epoch assignments. Never rely on a standalone `writeEnabled` boolean without checking ownership.

Validation should reject contradictory configs—such as `accessMode` set to `READ_ONLY` when a worker attempts to publish, or `WRITE_PARTITIONED` with no partition assignment.

## 28. Enforcing Permissions at Filesystem and Orchestration Layers

Apply least privilege:

- Only the writer service account has write access to the data root.
- Reader service accounts have read-only access.
- Backup agents have read access to snapshots and write access to a separate backup destination.
- Restore jobs have write access to the staging root; cutover permissions are granted separately.
- Dev/test lack production write credentials.

In container orchestration, mounting the same persistent volume read-write into multiple Pods does not make the write protocol safe. Volume access modes may limit node attachment, without necessarily limiting processes on a node or providing distributed locks.

Orchestration permissions and POSIX/ACL permissions complement each other. Verify both layers.

## 29. Do Not Share Temp Directories Across Stores Without Namespacing

Temp files require:

- Unique, unpredictable names outside client control.
- Residence on the same filesystem as targets when atomic move is needed.
- Prefixes containing store/partition/generation or an isolated namespace.
- Restricted file permissions.
- Cleanup that deletes only temps verified stale and outside active operations.

Never use fixed temp names like `data.tmp` across instances. Two writers could overwrite each other's temp files before publication.

## 30. Append-Only Logs Under Multiple Writers

Multiple processes appending to the same log file can interleave records or break framing depending on write calls, buffer sizes, and providers. Never assume a single `write` call produces one atomic record.

When using an append-only log:

- Serialize appends through a single writer.
- Include record length, sequence, checksum, and commit marker.
- Handle short writes and partial tails.
- Prevent readers from parsing records still being appended before commit boundaries.
- Advance checkpoints only after records/transactions commit.
- Have recovery truncate tails only when the protocol proves the tail is uncommitted.

If multiple writers are required, use a partitioned log or a log service supporting multi-producer ordering semantics.

## 31. Managing Indexes and Caches Across Instances

Indexes can be rebuilt from data, yet per-replica caches can go stale after writes on another replica.

Pick a strategy:

- Readers reload whenever the generation ID changes.
- Publish sequenced invalidation events.
- Use immutable per-generation indexes.
- Each request reads against a consistent snapshot token.
- TTL caches only when staleness is acceptable to the business.

Never use file `mtime` as the sole version. Timestamp resolution and caching behavior vary. Use committed generations or sequences stored in manifests.

## 32. Read-After-Write Consistency

If an API returns `Stored` after a writer commits, a subsequent read request may be routed by the load balancer to a reader that has not yet observed the new generation.

Approaches:

- Return the revision/generation in the write response and let clients read with a minimum revision.
- Route read-after-write traffic briefly to the writer.
- Have readers wait until the requested generation is loaded.
- Use shared metadata/notifications to update readers.

Do not promise strong read-after-write if the architecture offers only eventual consistency. Document the API contract clearly.

## 33. Transferring Partition Ownership

Rebalancing partitions requires a protocol:

1. Mark the partition as transferring ownership and pause new writes.
2. Drain commands up to committed sequence `S`.
3. Force checkpoints and snapshot the partition.
4. Issue a new epoch to the destination owner.
5. Destination owner verifies the snapshot and resumes from `S+1`.
6. Commit gate rejects old tokens.
7. Update routing maps once the new owner is ready.

If transactions span multiple partitions, use a coordinator or application-level saga/transaction protocol. Never assume renaming multiple directories forms a global transaction.

## 34. Testing Multiple Processes on the Same Host

Integration tests should spawn two separate JVMs:

- Both open the same lock path.
- Process A holds the lock and writes.
- Process B must receive `LOCK_BUSY` or fail startup.
- Process A crashes; the OS releases the lock.
- Process B acquires the lock and runs recovery before writing.
- The lock file is never deleted/recreated during the test.

Also test races on create-if-absent, revision checks, atomic replace, and shutdown. Single-JVM unit tests are insufficient to verify inter-process locks.

## 35. Testing Multiple Hosts and Shared Filesystems

If deploying on NFS/SMB or network volumes:

- Use at least two independent hosts/VMs.
- Inject network partitions, latency, and reconnects.
- Restart or fail over the server/export.
- Test lock ownership and stale handles.
- Test visibility after renames from another host.
- Test cache invalidation and read-after-write.
- Test `force`/durability per provider guarantees.
- Test stale writers after lease expiry and fencing.

If tests cannot be executed on the exact production filesystem and mount options, never claim distributed locking is verified. Keep a single writer or choose another storage/coordinator.

## 36. Fault Injection for Ownership and Rollouts

Scenarios to test:

| Failure point | Expectation |
|---|---|
| Two replicas start simultaneously | Only one writer obtains ownership |
| Writer dies while writing temp | Unpublished temp is never read as data |
| Writer dies after publish, before ACK | Retry with same operation ID creates no duplicate |
| Coordinator disconnects | Writer does not self-grant new ownership |
| Lease expires, stale writer wakes | Commit gate rejects old epoch |
| Rolling deployment overlap | Only valid owner writes |
| Two migration jobs launched | One job holds migration lock/epoch |
| Staging accidentally mounts production | Startup validation fails closed |
| Restore runs while writer is active | Restore cannot cut over without ownership |
| Reader holds old generation | Retention preserves files until grace period ends |

Fault injection should carry test IDs, seeds, stage logs, and an oracle verifying final data state.

## 37. Observing Multi-Instance Behavior

Each writer should emit metrics and logs:

- Store ID and environment ID.
- Writer identity and epoch/partition.
- Ownership acquired/lost events.
- Lock wait duration and lock failures.
- Write conflicts and duplicate operation counts.
- Stale epoch rejection counts.
- Active generation and committed sequence.
- Queue lag and pending command counts.
- Read replica generation lag.
- Storage errors by provider and operation.

Never use document keys or full paths as metric labels. Alert when two owners simultaneously report active for one partition, epochs regress, reader lag exceeds budget, or a writer keeps committing after losing ownership.

## 38. Runbook When Multiple Writers Are Detected

When split-brain or concurrent writes are suspected:

1. Halt new writes or switch APIs to read-only per policy.
2. Identify store ID, partition, owner, and epoch of each process.
3. Preserve all files, WALs, manifests, lock files, and relevant logs.
4. Never manually delete lock files or temp files.
5. Determine the last committed sequence and operations with unknown outcomes.
6. Choose a verified generation/backup as the recovery base.
7. Replay the journal per protocol and reconcile the idempotency ledger.
8. Re-issue writer ownership only after commit gates and fencing are confirmed.
9. Run integrity checks and targeted restore drills before reopening writes.

Never pick the file with the newest timestamp as the truth. Two writers can publish out of order, or machine clocks can skew.

## 39. Topology Decision Examples

| Need | Design to consider |
|---|---|
| Single app instance, single host | Local file store, atomic replace, and recovery |
| Multiple processes on same host, light writes | Tested local `FileLock` or dedicated writer |
| Multiple hosts reading, light writes | Writer service + immutable generations/read-only replicas |
| Multiple hosts writing independently by key | Partition ownership + one writer per partition |
| Multiple hosts writing same records | Database/transactional store or service with CAS |
| Multiple dev/stage/prod environments | Isolated storage roots/accounts/keys and identity validation |
| Blue/green serving concurrently | Single writer role or controlled generation cutover |

Choose topologies according to the semantics that must be guaranteed, not merely replica count or deployment speed.

## 40. Pre-Production Checklist

- Identified whether storage is local disk, persistent volume, or network filesystem.
- Defined store identity and environment identity.
- No multiple writers sharing a file/partition outside the protocol.
- Atomic move used only within verified provider boundaries.
- `FileLock` used only in environments with tested semantics.
- Lock files remain stable and are never deleted/recreated while in use.
- Leases carry fencing tokens verified by a commit gate.
- Stale writers are rejected after ownership transfers.
- Partition routing is versioned with a migration plan.
- Queues ACK only after commit and consumers implement idempotency.
- Readers pin generations with an explicit read-after-write contract.
- Rolling/blue-green deployments never run two unintended writers.
- Migrations have dedicated ownership and checkpoints.
- Dev/test/staging/production use proper storage identities, ACLs, and keys.
- Startup fails closed on invalid mount or store identity.
- Backups and restores have generation, sequence, and separate staging roots.
- Two-process, two-host, and network failure tests match the topology.
- Metrics, alerts, and runbooks cover ownership/split-brain.

Prevent multiple application instances from writing shared files without a proper protocol by defining ownership and consistency contracts before scaling. For file persistence, single-writer is usually the easiest model to verify; if multiple writers are needed, partition ownership or use a fenced coordinator enforced by a commit gate. `FileLock` fits only verified filesystem scopes, and atomic rename does not replace concurrency control. Separate storage identities across environments, control rolling deployments and backups/restores, and run multi-host tests to protect data against lost updates, split-brain, and wrong mounts.
