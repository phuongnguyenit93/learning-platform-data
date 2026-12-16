# Loading Required State Before Becoming Ready to Serve

An application backed by durable file storage cannot handle requests immediately when the process starts. Before serving traffic, it must locate the correct data directory, validate the format and manifest, load snapshots, replay committed journal entries, verify required indexes, and establish coordination locks. Skipping these steps can cause the first request to read an empty cache, observe unrecovered state, or overwrite existing data with defaults.

Application startup therefore requires an explicit lifecycle: **INITIALIZING**, **RECOVERING**, **VERIFYING**, and only then **READY**. Readiness is a commitment that advertised operations can execute against verified state. If storage cannot be read or the commit state cannot be determined, the service must remain not-ready or degraded per contract; it must never create an empty store to mask the error.

This lesson shows how to integrate file persistence into the Java application lifecycle: configuration and layout, ownership locks, `CURRENT`/manifest verification, snapshot loading, committed journal replay, index building, migration compatibility checks, readiness gates, multi-instance coordination, and orderly shutdown.

## 1. Why Must State Be Loaded Before Accepting Requests?

Suppose an application stores account balances in a snapshot and journal:

~~~text
snapshot:
  account-A = 500
  lastCommittedSequence = 120

journal:
  sequence 121: debit 40
  sequence 122: credit 10
  sequence 123: debit 20
~~~

The state that should be served after recovery is `450`. If the HTTP server starts accepting requests before replay completes, a read for `account-A` might return `500`, while a request after recovery returns `450`. A new write could be even more dangerous if it reuses sequence `121` while the existing journal already contains that sequence.

Startup must establish a single transition point from “loading” to “ready”. Storage-dependent components must not serve data before this point.

## 2. Overall Lifecycle

A typical startup flow:

~~~text
PROCESS START
     |
     v
LOAD CONFIGURATION
     |
     v
VALIDATE PATH, VOLUME AND FORMAT POLICY
     |
     v
ACQUIRE STORAGE OWNERSHIP / RECOVERY LOCK
     |
     v
READ CURRENT AND VERIFY MANIFEST
     |
     v
LOAD SNAPSHOT
     |
     v
REPLAY COMMITTED JOURNAL
     |
     v
REBUILD REQUIRED INDEXES
     |
     v
VERIFY STATE AND DURABILITY METADATA
     |
     v
PUBLISH RECOVERED CHECKPOINT IF NEEDED
     |
     v
REGISTER COMPONENTS AND OPEN REQUEST GATE
     |
     v
READY
~~~

Steps must execute in dependency order. For instance, indexes cannot be built accurately until the generation and state watermark are known; the request gate cannot open before required read/write paths have been restored.

## 3. Distinguishing Process Liveness from Service Readiness

Health states should separate at least:

| State | Meaning | Accept business requests? |
|---|---|---|
| `INITIALIZING` | Reading configuration and creating components | No |
| `RECOVERING` | Loading snapshot and replaying logs | No |
| `VERIFYING` | Validating indexes, manifest, and invariants | No |
| `READY` | Satisfies serving contract | Yes |
| `DEGRADED` | Only a subset of operations is permitted | Per policy |
| `FAILED` | Cannot serve safely | No |
| `STOPPING` | Draining and closing resources | Reject new requests |

Liveness indicates only that the process is alive. Readiness indicates the service can receive traffic. A process may pass liveness checks while storage is recovering; load balancers must not route business requests to it yet.

## 4. Storage Configuration Must Be Verified First

Before opening files:

- Determine the data root from explicit configuration.
- Clarify whether paths are absolute or resolved relative to a working/config directory.
- Verify the directory sits on the expected volume.
- Verify the mount point is attached.
- Verify the service account holds necessary permissions.
- Verify free space and quotas suffice for recovery and checkpoints.
- Verify the format version is supported by the running binary.
- Verify required encryption keys or credentials are available.

Do not create the data directory by default if the path is missing. In some deployments, a missing directory indicates an unmounted volume; creating a directory at the mount point can cause the application to write onto the root filesystem by mistake.

If the system supports bootstrapping a new store, explicitly distinguish **CREATE_NEW_STORE** from **OPEN_EXISTING_STORE**. Only create-new mode may initialize an initial manifest, and only when explicitly configured and authorized.

## 5. Never Mistake an Unreadable Store for a New Store

The following cases must be distinguished:

| Observation | Interpretation | Action |
|---|---|---|
| Data root exists, `CURRENT` valid | Store can be opened | Proceed to verify |
| Data root exists, `CURRENT` missing | Store may be uninitialized or metadata lost | Halt and verify mode/catalog |
| Data root does not exist | Misconfigured or volume unmounted | Not-ready; do not auto-create by default |
| `CURRENT` exists, manifest missing | Inconsistent metadata | Integrity/recovery failure |
| Manifest valid, segment missing | Incomplete store | Stop serving or restore |
| Store format newer than binary | Incompatible binary | Refuse to open to prevent destructive writes |

Never handle every open failure by creating an empty snapshot. Any automatic repair action must not erase evidence or move the commit point before identifying the authoritative data source.

## 6. Ownership Locks Across Multiple Processes

If the architecture allows only one process to own the store for writes, that process must acquire a stable lock before recovery or opening writers:

~~~text
Process A                  Process B
---------                  ---------
open storage.lock
acquire exclusive lock
                           open storage.lock
                           wait or fail fast
recover and serve
hold ownership lock
                           cannot become writer
~~~

The lock file must have a stable path and must never be replaced or deleted while a process could hold the lock. Deleting and recreating the lock file allows two processes to lock two different file objects and both believe they own the store.

Java `FileLock` coordinates processes following the same protocol; its semantics depend on the filesystem/provider and are typically advisory. Within the same JVM, overlapping locks throw `OverlappingFileLockException`; use a local mutex to coordinate threads.

If the system supports multiple writers or concurrent multi-instance readers and writers, a dedicated distributed or inter-process protocol is required. A brief startup lock does not protect active writers.

## 7. Recovery Locks and Ownership Locks Differ

Both roles can share one lock in a single-writer architecture, yet they are conceptually distinct:

- A recovery lock prevents two processes from concurrently replaying or publishing checkpoints during recovery.
- An ownership lock prevents another process from becoming a writer for as long as the current process owns the store.

In a single-writer setup, holding an exclusive ownership lock from before recovery until shutdown is a straightforward way to prevent dual writers. With multi-process readers/writers, reader leases, writer fencing, and a commit protocol are needed; holding a lock only for a few seconds at startup does not solve runtime races.

## 8. Verifying CURRENT and the Manifest

`CURRENT` is the commit pointer of the active generation. Startup should:

1. Read `CURRENT` using a versioned, checksummed format.
2. Validate the generation name and prevent path traversal.
3. Open the referenced manifest.
4. Verify the manifest digest.
5. Check schema and format versions.
6. Verify required artifacts exist with expected sizes.
7. Verify checksums or integrity metadata per startup policy.
8. Confirm generation and watermark consistency.

If `CURRENT` points to an incomplete candidate, do not load it as a committed generation. If `CURRENT` is corrupted, follow the defined recovery/fallback policy; never arbitrarily choose “the newest file by timestamp”.

## 9. Checking the Manifest Before Opening Payloads

A manifest should identify:

- Generation ID.
- Parent/base generation if any.
- Snapshot file or segment inventory.
- Corresponding index.
- Last committed sequence/watermark.
- Format version and schema version.
- Checksums and sizes.
- Encryption/compression metadata.

All paths in the manifest must be relative paths beneath the storage root, subject to naming rules and length bounds. Never resolve arbitrary paths from unverified metadata.

If an artifact is missing or fails checksum checks, startup must classify an integrity failure and preserve the data for investigation. Never silently drop an artifact from the manifest and continue with partial state.

## 10. Loading Snapshots into Memory

Snapshots may be loaded into:

- Lookup maps or caches.
- In-memory indexes.
- State machines or aggregate caches.
- Generation, sequence, and deduplication metadata.

Loading should build an isolated candidate state. Swap the live state referenced by the service only after the entire snapshot and metadata have been verified.

Example:

~~~text
current in-memory state
        |
        | service not yet READY
        v
load snapshot into candidate
        |
        v
validate records and indexes
        |
        v
replay committed journal
        |
        v
verify invariants
        |
        v
publish candidate state to application
~~~

Do not incrementally mutate a cache being served to requests during startup. If the service must serve read-only early, that must be an explicit mode with its own contract and a snapshot verified before opening the read gate.

## 11. Replaying the Journal Past the Watermark

Snapshots typically record `lastCommittedSequence`. Recovery replays only committed records past that watermark:

~~~text
snapshot watermark = 120

journal:
  118 committed  -> already covered
  119 committed  -> already covered
  120 committed  -> already covered
  121 committed  -> replay
  122 committed  -> replay
  123 incomplete -> do not apply
~~~

The parser must validate framing, length, checksum, transaction ID, and commit marker. An incomplete tail may be discarded only when the format/protocol proves it uncommitted. Corruption inside the committed region must halt startup or transition to degraded mode per policy.

Replay must be deterministic and idempotent. Operation IDs, sequences, and deduplication metadata prevent double application when an older checkpoint is reloaded after a crash.

## 12. Checkpoint State and Deduplication Metadata Must Share a Generation

If a snapshot includes sequence `120` while the deduplication index covers only up to sequence `115`, a caller retrying operation `118` could cause the change to apply twice. If the deduplication index leads the snapshot, an operation not yet reflected in state could be skipped.

Checkpoint manifests must confirm that state, watermark, and deduplication metadata belong to the same generation and commit boundary. When recovery creates a new checkpoint, write all artifacts to staging, force and verify them, and publish through a single manifest/`CURRENT` commit point.

## 13. Building Required Indexes Before Readiness

An index may be:

- Mandatory for serving requests per contract.
- Rebuildable from snapshots/segments.
- Derived and used solely for optimization.

If requests require the index for correctness or to meet latency contracts, the index must be ready before readiness turns `true`. If the index can rebuild lazily without sacrificing correctness, the service may enter an explicitly defined partial-readiness mode while bounding requests and tracking rebuild progress.

Index rebuilds should write new files in staging bound to a generation/watermark, verify checksums, and publish upon completion. Never overwrite an active index incrementally in place.

## 14. Schema and Format Compatibility

Startup must verify that the binary can read and write the existing format:

| Situation | Action |
|---|---|
| Older format supported for read/write | Open normally |
| Older format supported read-only | May open read-only if contract allows |
| Rollback-capable migration needed | Execute migration protocol with backup |
| Format newer than binary | Refuse to open |
| Unsupported manifest version | Not-ready; require compatible binary |
| Older index version that is rebuildable | Rebuild candidate index |

Never automatically downgrade a format when an older binary starts. Downgrading can strip fields or metadata needed by the newer binary.

## 15. Migrations During Startup

Migrations can be long-running and touch many files. Avoid burying large migrations inside constructors or lifecycle callbacks without observable state.

A safe migration typically:

1. Checks source and target versions.
2. Verifies backup and rollback prerequisites.
3. Writes migration intent and a transaction ID.
4. Builds the new generation in staging.
5. Transforms data in checkpointed batches.
6. Verifies record counts, checksums, and invariants.
7. Publishes the new manifest.
8. Retains the old generation for the rollback window.
9. Only then allows the application to serve under the new schema.

During rolling deployments, old and new binaries may run concurrently. Use expand-contract: expand the schema compatibly first, deploy compatible readers/writers, backfill, and drop old fields only in a later release.

## 16. Never Run Migrations Concurrently Across All Replicas

When multiple instances boot together, each might try to run a migration. Use one of these mechanisms:

- An elected migration leader with a fencing token.
- A stable inter-process lock on shared storage if the filesystem guarantees required semantics.
- A dedicated migration job completed prior to deploying application replicas.
- A central coordinator tracking migration state.

Instances without the migration lock must wait, or open read-only if the protocol permits. Never allow two instances to publish `CURRENT` from competing candidates based on the same base generation.

## 17. Java: Bootstrap Holding the Ownership Lock

The example below illustrates a single-writer architecture: the process acquires an exclusive lock before checking and recovering the store, then holds the lock for the lifetime of the service. Specific storage steps are supplied via `BootstrapWork` to decouple lifecycle from parser/format implementations.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class StorageBootstrap implements AutoCloseable {
    private final FileChannel lockChannel;
    private final FileLock ownershipLock;

    private StorageBootstrap(
            FileChannel lockChannel, FileLock ownershipLock) {
        this.lockChannel = lockChannel;
        this.ownershipLock = ownershipLock;
    }

    static StorageBootstrap start(
            Path configuredRoot,
            BootstrapWork work) throws IOException {

        Path root = configuredRoot.toAbsolutePath().normalize();
        if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException(
                    "Data root does not exist or is not a directory");
        }

        Path lockPath = root.resolve("storage.lock");
        FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE);
        FileLock lock = null;

        try {
            lock = channel.lock();
            work.verifyLayoutAndConfiguration(root);
            work.verifyCurrentAndManifest(root);
            work.loadSnapshot(root);
            work.replayCommittedJournal(root);
            work.rebuildRequiredIndexes(root);
            work.verifyServingState(root);

            return new StorageBootstrap(channel, lock);
        } catch (IOException | RuntimeException | Error failure) {
            if (lock != null) {
                try {
                    lock.release();
                } catch (IOException releaseFailure) {
                    failure.addSuppressed(releaseFailure);
                }
            }
            try {
                channel.close();
            } catch (IOException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    @Override
    public void close() throws IOException {
        try {
            ownershipLock.release();
        } finally {
            lockChannel.close();
        }
    }

    interface BootstrapWork {
        void verifyLayoutAndConfiguration(Path root) throws IOException;
        void verifyCurrentAndManifest(Path root) throws IOException;
        void loadSnapshot(Path root) throws IOException;
        void replayCommittedJournal(Path root) throws IOException;
        void rebuildRequiredIndexes(Path root) throws IOException;
        void verifyServingState(Path root) throws IOException;
    }
}
~~~

This is a lifecycle skeleton for a single-writer store. `BootstrapWork` must perform actual validations and load state into a candidate; the example does not provide parser, checksum, or transaction implementations. If `start` throws an exception, the caller must not enable readiness. On success, retain `StorageBootstrap` as a managed resource of the application context and close it during shutdown.

Never delete or replace `storage.lock`. `FileLock` does not defend against processes that ignore the protocol and must be tested on the deployment filesystem. For multi-writer setups or network filesystems without lock guarantees, use an appropriate coordinator/fencing protocol instead of copying this pattern verbatim.

## 18. Java: Readiness Gate

Readiness should open only after bootstrap succeeds:

~~~java
enum ServiceState {
    INITIALIZING,
    RECOVERING,
    VERIFYING,
    READY,
    DEGRADED,
    FAILED,
    STOPPING
}

final class ReadinessGate {
    private volatile ServiceState state =
            ServiceState.INITIALIZING;

    ServiceState state() {
        return state;
    }

    boolean isReady() {
        return state == ServiceState.READY;
    }

    void markRecovering() {
        state = ServiceState.RECOVERING;
    }

    void markVerifying() {
        state = ServiceState.VERIFYING;
    }

    void markReady() {
        state = ServiceState.READY;
    }

    void markFailed() {
        state = ServiceState.FAILED;
    }

    void markStopping() {
        state = ServiceState.STOPPING;
    }
}
~~~

HTTP middleware, message consumers, and schedulers must check readiness before processing business work. Flipping a single state flag is insufficient if other entry points such as background jobs start early; every ingress path must share the same lifecycle gate.

## 19. Starting in Dependency Graph Order

An application may have dependencies such as:

~~~text
Configuration
     |
     v
Storage bootstrap and recovery
     |
     +------> Snapshot/state repository
     |                 |
     |                 v
     |             Domain services
     |
     +------> Required indexes
                       |
                       v
                Query services
                       |
                       v
             HTTP / RPC / consumers
                       |
                       v
                   READY
~~~

Repositories and services may be constructed ahead of time, provided they do not process requests before dependent state is loaded. Separating object construction from activation avoids hard-to-control I/O inside constructors.

## 20. Avoid Hidden Recovery I/O in Constructors

Constructors should:

- Validate local arguments.
- Assign dependencies.
- Create objects in an inactive state.

Dedicated lifecycle methods should:

- Open channels and locks.
- Read `CURRENT`.
- Verify the manifest.
- Replay the journal.
- Publish state into components.
- Report contextualized errors.

If a constructor throws halfway through opening multiple files, resource cleanup becomes difficult to track. A bootstrap orchestrator defines ordering and rolls back opened resources cleanly.

## 21. Background Jobs Must Also Wait for READY

Schedulers, compaction, backups, cleanup, and message consumers may auto-start when beans are constructed. They must register without activating until storage readiness is reached.

Examples:

- Do not run GC before the root catalog is loaded.
- Do not run compaction before the journal has replayed.
- Do not back up a snapshot before the active generation is verified.
- Do not consume write-producing messages before the writer holds its ownership lock.
- Do not rebuild indexes concurrently with recovery if both publish metadata.

When the service transitions from `READY` to `DEGRADED` or `STOPPING`, pause jobs that write or delete data.

## 22. Startup Can Take Substantial Time

With large stores, verifying all files and rebuilding indexes can take a long time. Ensure you:

- Expose progress and current phase.
- Configure operational timeouts and alerts—never use timeouts to skip integrity checks.
- Bound I/O concurrency to avoid saturating the volume.
- Checkpoint migration/rebuild progress if safe resumption is possible.
- Keep readiness `false` until the serving contract is met.
- Distinguish a slow startup from a hung startup.

If certain endpoints can serve from a verified snapshot while secondary indexes rebuild, define explicit partial readiness and restrict routes/operations accordingly. Never report generic `READY` while advertised APIs could still return incorrect results.

## 23. Degraded Mode Requires a Contract

Example:

| Condition | What may be permitted | What must be blocked |
|---|---|---|
| Secondary index not yet rebuilt; safe scan fallback exists | Bounded scan reads | Index-dependent queries |
| Backup service down; primary store healthy | Business requests per policy | New backup jobs |
| Volume read-only; snapshot verified | Read-only APIs if contract supports | All writes and migrations |
| Committed segment checksum bad | Serve from verified replica if available | Reading corrupt artifact |
| `CURRENT` indeterminate | Do not serve store-dependent state | Business reads/writes |

Degraded mode needs an explicit state machine and clear metrics. Never expose `ready=true` while critical operations are unsafe.

## 24. Readiness When Multiple Replicas Serve Together

In a cluster, each replica may hold a local cache while sharing a store or receiving updates via replication. Readiness must verify that the replica has applied up to the required watermark:

- Current generation/epoch.
- Last applied sequence.
- Replication lag.
- Index generation.
- Schema compatibility.
- Writer ownership or lease if the replica can write.

A replica holding an older snapshot may serve eventual-consistent reads if the API explicitly documents those semantics. For read-after-write or strong consistency, readiness must require the appropriate watermark.

## 25. Startup Locks Do Not Replace Distributed Fencing

`FileLock` only coordinates processes on filesystems supporting those semantics. Across multiple nodes, network filesystems, or failover volumes, verify:

- Are locks consistently visible across all nodes?
- Are locks released when a client dies or drops off the network?
- Can two clients both believe they acquired the lock?
- Is there a monotonic fencing token to block stale writers?
- Does the commit pointer enforce compare-and-swap or generation checks?

If these questions cannot be answered affirmatively, do not rely on `FileLock` alone for distributed single-writer safety. Use a cluster-designed coordinator or restrict the store to a single node.

## 26. Checking Capacity Before Recovery and Migration

Recovery may need to write new checkpoints, rebuild indexes, or stage temporary generations. Before starting:

- Calculate peak space, including source and candidate coexisting.
- Check usable space on the exact `FileStore`.
- Check quotas and inode limits where exposed by the platform.
- Reserve headroom for journals and recovery metadata.
- Reject migration/compaction if headroom is insufficient.

Read-only recovery needs less capacity checking; however, if recovery truncates, repairs, or writes checkpoints, enforce an explicit space budget. Never delete the old generation to free space before the new candidate commits.

## 27. Handling Startup Failures

A startup failure should record:

- Failed phase.
- Generation and manifest digest.
- Exception class and cause.
- Path/volume identifier.
- Commit state.
- Recovery run ID.
- Whether retrying is safe.

Classification:

| Failure | Action |
|---|---|
| Misconfigured path | `FAILED`, fix configuration |
| Volume unmounted | `NOT READY`, wait for/fix mount |
| Access denied | Check service identity/ACLs |
| Bad manifest checksum | Preserve artifacts, integrity incident |
| Uncommitted journal tail truncated | Handle per recovery protocol |
| Corruption in committed range | Stop serving or restore |
| Lock held by another process | Wait or reject per policy |
| Format newer than binary | Run compatible binary |
| Insufficient space for checkpoint | Halt migration/recovery writes and free capacity |

Never retry infinitely. Retries apply only when the failure is classified as transient and the operation can safely repeat.

## 28. Never Reset the Store on Startup Failure

An anti-pattern:

~~~java
try {
    loadStore();
} catch (IOException failure) {
    createEmptyStore();
}
~~~

This turns mount, permission, or corruption errors into logical data loss. An empty store should be created only through a dedicated bootstrap command that verifies an empty directory, confirms configuration, and logs an audit record. When opening an existing store fails, report the error and preserve the data.

## 29. Shutting Down in Reverse Dependency Order

Safe shutdown:

1. Transition readiness to `STOPPING`.
2. Stop accepting new requests and messages.
3. Pause schedulers, compaction, backups, and cleanup.
4. Drain in-flight requests and writes.
5. Commit accepted transactions or persist required recovery state.
6. Force journals/checkpoints per durability policy.
7. Close repositories, channels, mappings, and workers.
8. Release reader/writer leases and the ownership lock.
9. Shut down the application context.

Never release the ownership lock before writers stop; another process could acquire the lock and run recovery while the previous process is still writing.

## 30. Shutdown Hooks Are Not a Durability Protocol

Shutdown hooks may not run during forced kills, power loss, or runtime crashes. Therefore:

- Every transaction must have an independent durable commit protocol.
- Journals must support recovery after sudden process death.
- Never rely on a shutdown hook to write a final commit marker.
- Hooks only assist with draining and closing resources when given the chance.

Crash tests must verify scenarios where shutdown hooks never execute.

## 31. Testing the Startup Lifecycle

Tests should cover:

- Valid data root and valid `CURRENT`.
- Missing data root or unmounted volume.
- `CURRENT` pointing to a missing manifest.
- Corrupted manifest checksum.
- Snapshot with unsupported version.
- Journal with committed records past the watermark.
- Uncommitted journal tail.
- Corruption within the committed range.
- Missing but rebuildable index.
- Missing mandatory index where rebuild fails.
- Another process holding the ownership lock.
- Two instances booting concurrently.
- Interrupted migration left after a crash.
- Insufficient capacity for checkpointing.
- Access denied on reads or writes.
- Failed startup before readiness refuses business requests.
- Successful startup opens the request gate.
- Shutdown drains before releasing the lock.

## 32. Crash Testing During Startup

Insert crash points:

~~~text
after lock acquired
after CURRENT read
after manifest verification
after snapshot load
after journal replay
after index rebuild
after candidate checkpoint force
after CURRENT publish
before readiness open
~~~

After each crash, start a new process and verify:

- `CURRENT` still points to a valid generation.
- Unpublished candidates are not treated as current.
- Replay does not duplicate operations.
- Indexes and state match the same generation/watermark.
- Locks are released when the process dies.
- Readiness stays closed until state is verified.

Use child processes to verify process death and lock release. Killing a process does not fully simulate power loss because the OS page cache may continue flushing; durability requiring power-loss guarantees must be tested at the filesystem/block-device layer.

## 33. Observing Startup Progress

Useful metrics and events:

| Metric/event | Meaning |
|---|---|
| `storage_startup_phase` | Current phase |
| `storage_startup_duration` | Per-phase and total duration |
| `storage_lock_wait_seconds` | Wait duration for ownership/recovery lock |
| `storage_snapshot_bytes_loaded` | Snapshot bytes loaded |
| `storage_journal_records_replayed` | Number of replayed records |
| `storage_recovery_watermark` | Last recovered sequence |
| `storage_index_rebuild_progress` | Index rebuild progress |
| `storage_manifest_verify_failures` | Manifest errors |
| `storage_integrity_failures` | Checksum/invariant failures |
| `storage_startup_failures_total` | Total startup failures |
| `application_readiness_state` | `INITIALIZING`/`RECOVERING`/`READY`/... |

Logs should include `startupRunId`, `instanceId`, generation, phase, and exception class. Never log payloads or key material.

## 34. Common Mistakes

- **Starting the HTTP server and serving immediately:** requests can observe unrecovered state. Use a readiness gate.
- **Loading a snapshot but skipping journal replay:** state lags behind the commit log.
- **Replaying the entire journal:** operations already in the checkpoint can apply twice. Use watermarks and deduplication.
- **Building indexes before knowing the generation:** indexes may point to the wrong snapshot. Bind indexes to generation/watermark.
- **Creating an empty store when `CURRENT` fails:** masks data loss or bad mounts. Halt startup.
- **Running migrations on every replica:** multiple candidates race to publish. Use leader/lock/fencing.
- **Holding the startup lock briefly then allowing multiple writers:** fails to protect runtime ownership. Pick the right single-writer or multi-writer protocol.
- **Opening files and recovering inside constructors:** lifecycle becomes hard to coordinate and resource cleanup hard to control.
- **Letting schedulers run before `READY`:** jobs can read or delete unloaded state.
- **Treating shutdown hooks as commits:** hooks may not run. Commits must already be durable.
- **Reporting `READY` when required indexes are missing:** requests fail or return bad answers. Define readiness per contract.
- **Retrying startup indefinitely:** masks integrity failures. Classify and bound retries.

## 35. Recommended Integration Sequence

When integrating file persistence into a Java application:

1. Load and validate storage configuration.
2. Verify data root, mount, `FileStore`, permissions, and capacity.
3. Acquire ownership/recovery lock appropriate for the topology.
4. Read `CURRENT` and verify manifest, format version, and checksums.
5. Load the snapshot into candidate state.
6. Replay the committed journal past the watermark, checking framing and deduplication.
7. Rebuild required indexes into candidate artifacts.
8. Verify state, indexes, sequences, checksums, and invariants.
9. Publish a new checkpoint if recovery/migration produced a candidate.
10. Register repositories and domain services.
11. Activate consumers, schedulers, and background jobs.
12. Open the readiness gate and accept requests.
13. On shutdown, close ingress, drain writers, force, and close resources.
14. Release the ownership lock only after all writers have stopped.

## Conclusion

An application should become ready to serve only after required state is loaded and verified. Startup must validate configuration and volumes, acquire the appropriate ownership/recovery lock, verify `CURRENT`/manifest, load snapshots, replay the committed journal, build required indexes, and verify format compatibility. The readiness gate must cover HTTP handlers, message consumers, schedulers, and background jobs. If startup cannot determine commit state or integrity, the service must remain not-ready or degraded per contract and preserve data for investigation; never auto-reset the store. Shutdown must drain and stop writers before releasing locks. Across multiple instances, locking, migrations, and readiness require topology-aware protocols rather than assuming a local `FileLock` solves all coordination.
