# Decoupling the Data Synchronizer to Test Durability Policies

A file-backed repository often performs several steps: creating a temporary file, writing all bytes, syncing contents to storage, publishing the file, and syncing directory metadata when supported by the platform and required by policy. Scattering `FileChannel.force()` calls directly inside repository methods tightly couples storage logic to filesystem synchronization details. Unit tests then struggle to verify whether the repository chose the right durability level, called force at the right moment, or handled post-publish sync failures properly.

Synchronization can be extracted into a dedicated dependency, commonly called a durability synchronizer. The repository owns record formatting, write ordering, and publication; the synchronizer executes force calls per policy; the policy describes the guarantees required by the use case. With dependency injection, tests can swap the real synchronizer for a fake to verify policy choices and call ordering without simulating power loss in every unit test.

Extracting a synchronizer does not automatically make a filesystem more durable. Fakes prove only that the repository requested synchronization per contract. Verifying that data genuinely survives process crashes, OS crashes, or power loss still requires integration tests on the target filesystem and hardware. This lesson establishes that boundary, durability levels, atomic write ordering, failure handling, and testing strategies suited to Java file persistence.

## 1. The Repository Is Doing Too Much

A simple repository might embed every step:

~~~java
try (FileChannel channel = FileChannel.open(
        temp, StandardOpenOption.WRITE)) {
    channel.write(ByteBuffer.wrap(bytes));
    channel.force(true);
}
Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
~~~

Though brief, this code mixes multiple responsibilities:

- Converting objects into formatted bytes.
- Writing complete buffers and handling short writes.
- Choosing `force(false)` vs. `force(true)`.
- Deciding whether directory metadata needs syncing.
- Publishing the temp file as the target.
- Determining when an operation counts as committed.
- Handling failures before and after publication.

When these decisions live inside the repository, tests often have to inspect filesystem side effects to infer policy behavior. Supporting a different filesystem injects platform branches directly into repository code.

Extracting a synchronizer lets the repository express synchronization requirements through an interface while implementations handle platform API calls.

## 2. Separating Responsibilities

A clean design might look like:

~~~text
Application / Domain
        |
        v
  FileRepository
   |         |
   |         +------------------+
   v                            v
RecordCodec              DurabilityPolicy
   |                            |
   v                            v
Serialized bytes        DurabilitySynchronizer
                                |
                    +-----------+-----------+
                    |                       |
                    v                       v
             FileChannel.force       DirectorySyncer
                    |                       |
                    +-----------+-----------+
                                |
                           Filesystem
~~~

The repository orchestrates the protocol and enforces invariants. The codec converts records to bytes and back. `DurabilityPolicy` reflects application or store configuration. `DurabilitySynchronizer` forces files; `DirectorySyncer` handles syncing directory entries where supported by the platform.

Never let the codec call `force` or publish files itself. Never let the synchronizer decide which records are valid or which transactions commit. Narrow contracts allow independent testing of every component.

## 3. Distinguishing Flush, Force, and Publish

Three operations are frequently lumped together as "writing to disk," yet they differ:

| Operation | Meaning |
|---|---|
| Flush buffer | Pushes bytes from application buffers into a channel or stream |
| `FileChannel.force` | Requests that file updates be pushed past OS caches to storage per provider semantics |
| Publish/rename | Makes the new filename the active file referenced by the repository |
| Directory sync | Requests synchronization of directory entry changes if supported by the filesystem/provider |

Calling `flush` on a `BufferedOutputStream` does not equal `force`. Calling `force` on a temporary file does not automatically guarantee the renamed filename survives power loss. Publication and directory metadata durability are distinct steps.

## 4. Define the Durability Contract Before Writing Code

The policy must answer:

- When the API returns success, which bytes must be forced?
- Does file metadata need forcing alongside content?
- Must directory entries be synced after create/rename/delete?
- If the provider does not support directory sync, may the repository proceed?
- If `force` fails before publish, what outcome does the repository return?
- If directory sync fails after publish, the operation is visible yet durability is unconfirmed—how is that handled?

No single policy fits every file. Rebuildable caches can tolerate data loss. Transaction logs or critical metadata typically require stronger guarantees. Choose policies based on failure consequences, RPO/RTO, and storage properties.

## 5. File Synchronization Modes

Java's `FileChannel.force(boolean metaData)` offers two main options:

| Mode | API Call | Requested Meaning |
|---|---|---|
| `NONE` | Do not call `force` | Application makes no force request via synchronizer |
| `DATA` | `force(false)` | Force file contents; metadata is not fully requested |
| `DATA_AND_METADATA` | `force(true)` | Force both file contents and metadata |

`NONE` does not mean data never reaches storage; the OS writes back naturally. It only means the application issues no explicit force under this protocol.

`force(true)` neither creates a multi-file transaction nor syncs the file's directory entry. On non-local storage, the Java API also cannot guarantee bytes reached physical media with local-disk semantics. Consult provider and filesystem documentation.

## 6. Directory Sync Is a Separate Capability

After renaming temp to target, the directory entry has changed. Some platforms allow opening a directory and forcing its channel to strengthen rename durability; other providers reject it or follow different semantics.

Java NIO offers no portable directory sync that works identically across every OS and filesystem. Model this capability with a dedicated interface and plug in tested implementations per target platform.

Never write a generic helper assuming `FileChannel.open(directory, READ)` always works. Likewise, never swallow every `IOException` and report sync success. If policy requires directory sync and the provider lacks support, startup validation or operations must reject that guarantee level.

## 7. Defining Typed Policies

A small policy can use enums:

The examples use `record` and arrow `switch` expressions, assuming JDK 17 or later.

~~~java
enum FileSyncMode {
    NONE,
    DATA,
    DATA_AND_METADATA
}

enum DirectorySyncMode {
    NONE,
    BEST_EFFORT,
    REQUIRED
}

record DurabilityPolicy(
        FileSyncMode fileSync,
        DirectorySyncMode directorySync) {

    DurabilityPolicy {
        if (fileSync == null || directorySync == null) {
            throw new IllegalArgumentException("Sync modes are required");
        }
    }
}
~~~

`BEST_EFFORT` allows providers without directory sync support while recording the missing capability. Only an explicitly returned `NOT_SUPPORTED` counts as an acceptable missing capability; `IOException` caused by permissions, media, or I/O failures must still propagate. `REQUIRED` demands that the step succeed; otherwise, the repository must not report the durability contract fulfilled.

Configure policies by data type or operation. Avoid letting every call site pass raw boolean force flags, which breeds inconsistent durability guarantees.

## 8. Extracting the Synchronizer Interface

The interface takes only an open channel and an explicit policy:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;

enum DirectorySyncResult {
    SYNCED,
    NOT_SUPPORTED
}

interface DurabilitySynchronizer {
    void syncFile(FileChannel channel, FileSyncMode mode)
            throws IOException;

    DirectorySyncResult syncDirectory(Path directory)
            throws IOException;
}
~~~

The repository needs no knowledge of whether the implementation uses `FileChannel.force`, native APIs, or provider-specific hooks. The interface does not accept `byte[]`, preventing the synchronizer from turning into another file writer.

`DirectorySyncResult` explicitly models lack of provider support. `IOException` remains reserved for genuine I/O failures. Never map all errors to `NOT_SUPPORTED`, because permission denied or I/O errors are not missing capabilities.

## 9. File Channel Implementation

A Java NIO file-sync implementation can be minimal:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;

final class NioDurabilitySynchronizer {
    void syncFile(FileChannel channel, FileSyncMode mode)
            throws IOException {
        switch (mode) {
            case NONE -> {
                // No force request.
            }
            case DATA -> channel.force(false);
            case DATA_AND_METADATA -> channel.force(true);
        }
    }
}
~~~

This minimal class illustrates only mapping modes to `FileChannel.force`. When combining directory sync and a test seam for the metadata flag, use `DefaultDurabilitySynchronizer` in the following section instead.

Never call `force` after closing the channel. The repository must keep the channel open until the synchronizer returns.

## 10. Platform-Specific `DirectorySyncer`

Isolate directory sync behind an interface:

~~~java
import java.io.IOException;
import java.nio.file.Path;

interface DirectorySyncer {
    DirectorySyncResult sync(Path directory) throws IOException;
}

final class UnsupportedDirectorySyncer implements DirectorySyncer {
    @Override
    public DirectorySyncResult sync(Path directory) {
        return DirectorySyncResult.NOT_SUPPORTED;
    }
}
~~~

`UnsupportedDirectorySyncer` suits providers lacking a directory sync implementation. When policy is `REQUIRED`, the repository refuses to report success. When `BEST_EFFORT`, the repository may proceed while emitting metrics and warnings. Implementations must never convert normal `IOException`s into `NOT_SUPPORTED`.

OS/provider-specific implementations can use platform-supported APIs. Keep those separate from portable code and test them on the actual production filesystem.

## 11. Composing Both Adapters into the Synchronizer

Coordinating implementation example:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;

@FunctionalInterface
interface ChannelForce {
    void force(FileChannel channel, boolean metadata) throws IOException;
}

final class DefaultDurabilitySynchronizer implements DurabilitySynchronizer {

    private final DirectorySyncer directorySyncer;
    private final ChannelForce channelForce;

    DefaultDurabilitySynchronizer(
            DirectorySyncer directorySyncer,
            ChannelForce channelForce) {
        this.directorySyncer = directorySyncer;
        this.channelForce = channelForce;
    }

    @Override
    public void syncFile(FileChannel channel, FileSyncMode mode)
            throws IOException {
        if (mode == FileSyncMode.NONE) {
            return;
        }
        channelForce.force(
                channel, mode == FileSyncMode.DATA_AND_METADATA);
    }

    @Override
    public DirectorySyncResult syncDirectory(Path directory)
            throws IOException {
        return directorySyncer.sync(directory);
    }
}
~~~

In production, inject `ChannelForce` as a lambda invoking `channel.force(metadata)`. When `mode` is `DATA`, `metadata` is `false`; `DATA_AND_METADATA` passes `true`. `NONE` returns before calling `ChannelForce`.

In adapter unit tests, inject a `ChannelForce` that records the `metadata` boolean to verify both modes map accurately. Fake synchronizer tests later check that the repository passes the right `FileSyncMode`; those test two distinct boundaries.

Example verifying the mapping with a fake `ChannelForce`:

~~~java
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.List;

static void verifyForceModeMapping(
        Path existingTempFile,
        DirectorySyncer directorySyncer) throws Exception {
    List<Boolean> metadataFlags = new ArrayList<>();
    ChannelForce recorder =
            (channel, metadata) -> metadataFlags.add(metadata);
    var synchronizer =
            new DefaultDurabilitySynchronizer(directorySyncer, recorder);

    try (FileChannel channel = FileChannel.open(
            existingTempFile, StandardOpenOption.WRITE)) {
        synchronizer.syncFile(channel, FileSyncMode.DATA);
        synchronizer.syncFile(channel, FileSyncMode.DATA_AND_METADATA);
        synchronizer.syncFile(channel, FileSyncMode.NONE);
    }

    if (!metadataFlags.equals(List.of(false, true))) {
        throw new AssertionError("Unexpected force metadata flags");
    }
}
~~~

This tests adapter mapping without invoking a real `force`. In a test suite, `existingTempFile` should be a temporary file created and cleaned up by JUnit.

## 12. The Repository Owns Operation Ordering

Writing a new file or replacing an existing one typically follows:

1. Validate key and serialize the record.
2. Create a unique temp file in the same directory as the target.
3. Write all bytes, handling short writes.
4. Force the temp file per `FileSyncMode`.
5. Close the channel.
6. Validate checksum/length if required by protocol.
7. Atomically move temp to target per provider contract.
8. Sync the parent directory if required by policy.
9. Record the commit and return `Stored`.

This order matters. Publishing before forcing the temp file can expose a target pointing to unforced data. With `ATOMIC_MOVE`, existing-target behavior depends on the implementation; the repository must verify the provider's target-replacement semantics. Returning success before directory sync under `REQUIRED` policy promises durability that has not been confirmed.

## 13. Writing the Entire `ByteBuffer`

`FileChannel.write` can write fewer bytes than remain. Never assume a single `write` writes the whole payload:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, byte[] bytes)
        throws IOException {
    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written < 0) {
            throw new IOException("Unexpected end while writing");
        }
        if (written == 0) {
            throw new IOException("Write made no progress");
        }
    }
}
~~~

With standard blocking `FileChannel`s, the loop handles short writes. For non-blocking channels or other abstractions, handle `write` returning `0` carefully to avoid busy loops; this example is not a non-blocking writer.

## 14. Repository Pseudocode with a Synchronizer

The orchestration flow can be written as:

~~~java
Path temp = createTempBeside(target);
boolean published = false;

try {
    try (FileChannel channel = openForWrite(temp)) {
        writeFully(channel, serializedRecord);
        synchronizer.syncFile(channel, policy.fileSync());
    }

    validateTemp(temp, expectedDigest);
    atomicPublish(temp, target);
    published = true;

    if (policy.directorySync() != DirectorySyncMode.NONE) {
        DirectorySyncResult result =
                synchronizer.syncDirectory(target.getParent());

        if (result == DirectorySyncResult.NOT_SUPPORTED
                && policy.directorySync() == DirectorySyncMode.REQUIRED) {
            throw new DirectorySyncRequiredException();
        }
    }

    return Stored.INSTANCE;
} finally {
    if (!published) {
        try {
            deleteTempIfPresent(temp);
        } catch (IOException cleanupFailure) {
            logCleanupFailure(cleanupFailure);
        }
    }
}
~~~

This pseudocode illustrates order; helper methods and result types must be implemented in the real repository. Production cleanup should preserve the original exception and attach temp-deletion failures as suppressed/logged errors. `DirectorySyncRequiredException` occurs after publication, meaning the target may already be visible; never confuse it with pre-publish failures. The next section covers preserving that state.

## 15. Distinguishing Pre-Publish and Post-Publish Failures

File-sync failures occur before publication: the old target remains intact when the protocol publishes only after forcing succeeds. Temp files can be cleaned up per policy after verification.

Directory-sync failures occur after the atomic move: the new target may already be published and visible to readers, yet required durability has not been confirmed. Never blindly delete the new target and restore the old one; doing so can lose data or create inconsistent state.

The repository should return an uncertain-outcome or unconfirmed-durability status accompanied by the operation ID and stage. Callers reconcile via manifest/operation ledger before issuing new writes.

## 16. Write State Model

A write operation can follow a state machine:

~~~text
NEW
 |
 v
TEMP_CREATED
 |
 v
BYTES_WRITTEN
 |
 v
FILE_SYNCED
 |
 v
PUBLISHED
 |
 v
DIRECTORY_SYNCED
 |
 v
COMMITTED

Failure before PUBLISHED -> NOT_PUBLISHED
Failure after PUBLISHED  -> OUTCOME_OR_DURABILITY_UNKNOWN
~~~

States must be recorded in a journal/operation ledger if the application needs recovery across process crashes. An in-RAM boolean controls cleanup only within the current run; it is not a durable recovery record.

## 17. Do Not Delete Temp Files That May Be Under Recovery

Temp cleanup must verify operation ownership, age, generation, and leases. If a crash occurred after forcing but before publication, the temp file may be a candidate to resume or discard. Never delete based solely on `.tmp` suffixes.

When temp files are named after operation IDs:

- Manifests/journals identify which operation owns each temp file.
- Recovery verifies checksums and commit state.
- Unpublished temp files can be verified and then resumed or cleaned up.
- Temp files belonging to active operations are left untouched by cleanup workers.

The synchronizer is not responsible for cleanup; the repository and recovery coordinator understand file lifecycles.

## 18. Policy by Data Category

Examples:

| Data Category | File Sync | Directory Sync | Rationale |
|---|---|---|---|
| Rebuildable cache | `NONE` or `DATA` | `NONE` | Cache loss is acceptable |
| Intermediate temp | `DATA` if resumable | `BEST_EFFORT` | Depends on recomputation cost |
| Critical snapshot | `DATA_AND_METADATA` | `REQUIRED` if platform supports & contract requires | Must protect contents and publication |
| `CURRENT` manifest | `DATA_AND_METADATA` | `REQUIRED` per platform contract | Determines active generation |
| Debug log | Batched or `NONE` | `NONE` | Not authoritative data |

These are examples, not universal defaults. If the platform does not support directory sync when policy requires it, choose a different architecture or durability contract instead of silently downgrading.

## 19. Policy Is Part of Store Configuration

Do not let every call site choose sync levels ad hoc. Configure policy per store or record type:

~~~yaml
storage:
  durability:
    recordFileSync: DATA_AND_METADATA
    directorySync: REQUIRED
    unsupportedDirectorySync: FAIL_STARTUP
~~~

Field names are illustrative. Startup validation must verify platform capabilities before accepting writes if policy is `REQUIRED`. Detecting missing capability only on the first write risks publishing a change before discovering the durability contract cannot be satisfied.

`BEST_EFFORT` is viable for some workloads, provided metrics are emitted and limitations are documented in the operational contract.

## 20. Dependency Injection to Swap Synchronizers in Tests

The repository receives the interface via constructor:

~~~java
final class FileDocumentRepository {
    private final DurabilitySynchronizer synchronizer;
    private final DurabilityPolicy policy;

    FileDocumentRepository(
            DurabilitySynchronizer synchronizer,
            DurabilityPolicy policy) {
        this.synchronizer = synchronizer;
        this.policy = policy;
    }
}
~~~

Production wires `DefaultDurabilitySynchronizer` with a verified `DirectorySyncer`. Unit tests wire `RecordingSynchronizer` or `FailingSynchronizer`.

Never instantiate synchronizers with `new` inside repository methods. Doing so prevents test substitution and fragments policy enforcement.

## 21. Fake Synchronizers for Policy Verification

A fake can record invocations:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

final class RecordingSynchronizer implements DurabilitySynchronizer {
    final List<String> events = new ArrayList<>();
    FileSyncMode lastFileMode;

    @Override
    public void syncFile(FileChannel channel, FileSyncMode mode) {
        events.add("file-sync");
        lastFileMode = mode;
    }

    @Override
    public DirectorySyncResult syncDirectory(Path directory) {
        events.add("directory-sync");
        return DirectorySyncResult.SYNCED;
    }
}
~~~

The fake executes no real `force`. It verifies that the repository requested the expected mode and invoked directory sync when required by policy. Never use fake test passes to claim data is durable on physical devices.

## 22. Testing `NONE`, `DATA`, and `DATA_AND_METADATA` Policies

Unit tests should verify:

- `NONE` may be passed to the synchronizer without calling `FileChannel.force`.
- `DATA` requests `force(false)`.
- `DATA_AND_METADATA` requests `force(true)`.
- `DirectorySyncMode.NONE` skips directory sync.
- `BEST_EFFORT` logs `NOT_SUPPORTED` without turning it into `SYNCED`.
- `REQUIRED` rejects completion when directory sync is unsupported.

Fake synchronizers verify that the repository passes the expected mode. Fake `ChannelForce` verifies that the adapter maps `DATA` to `false` and `DATA_AND_METADATA` to `true`. Contract tests against a real `FileChannel` verify the adapter works on the provider, though reading bytes back cannot by itself prove which metadata flag was passed.

## 23. Verifying Force and Publish Ordering

A key test verifies the sequence:

~~~text
write temp
   |
   v
file sync
   |
   v
atomic publish
   |
   v
directory sync
   |
   v
return committed
~~~

You can inject a publisher or test observer recording publication events. Alternatively, a fake synchronizer can verify the temp file already exists with the expected size when `syncFile` is called, and verify the target already exists when `syncDirectory` is called.

Never assert solely that the target exists at the end. That assertion fails to catch a repository publishing before forcing.

## 24. Testing File Sync Failures

`FailingSynchronizer` throws an `IOException` during file sync:

~~~java
final class FailingFileSynchronizer
        implements DurabilitySynchronizer {

    @Override
    public void syncFile(FileChannel channel, FileSyncMode mode)
            throws IOException {
        throw new IOException("injected file sync failure");
    }

    @Override
    public DirectorySyncResult syncDirectory(Path directory) {
        return DirectorySyncResult.SYNCED;
    }
}
~~~

Assertions:

- Atomic publish is never called.
- Old target remains intact.
- Repository does not return `Stored`.
- Temp file is handled per cleanup policy.
- Error report identifies stage `FILE_SYNC`.

This tests control flow in unit tests. It does not simulate disk controllers or power loss.

## 25. Testing Unsupported Directory Sync

Test both policies:

| Policy | `DirectorySyncer` Returns | Outcome |
|---|---|---|
| `BEST_EFFORT` | `NOT_SUPPORTED` | Can complete with warning/capability metric |
| `REQUIRED` | `NOT_SUPPORTED` | Must not report durability contract satisfied |

Under `REQUIRED`, if the target already published before receiving `NOT_SUPPORTED`, the outcome must reflect published-but-unconfirmed. Never claim the target does not exist.

## 26. Testing Directory Sync Failures After Publication

Inject an `IOException` at the directory sync step:

- Confirm atomic publish already happened.
- Confirm the new target is readable in the current process.
- Repository returns an appropriate outcome such as `PUBLISHED_DURABILITY_UNCONFIRMED`.
- `operationId` is preserved for reconciliation.
- Retries do not create a second logical record.

Never automatically roll back the target because directory sync failed. A rollback is itself a new write operation and can fail in the same way.

## 27. Testing Durability Policies Is Not Testing Physical Durability

Distinguish test layers:

| Test Type | What It Can Prove | What It Cannot Prove Alone |
|---|---|---|
| Unit tests with fakes | Policy selection and call ordering | Bytes reached the device |
| Real synchronizer contract tests | Adapter calls API and handles errors properly | Filesystem power-loss guarantees |
| Filesystem integration tests | Semantics on a specific OS/provider | Behavior on all other environments |
| Process crash tests | Recovery after process termination | Lost caches from OS/power loss |
| VM/host reset tests | Partial behavior after OS reset | All hardware failure modes |
| Hardware power-loss tests | Behavior on specific test hardware/setup | Every device/storage provider |

Never write in operational docs that "force unit tests passed so data survives power loss." Unit tests cannot prove that.

## 28. Contract Tests for Real Synchronizers

Contract tests can:

1. Create a temp file in a test directory.
2. Write a payload via `FileChannel`.
3. Call the synchronizer with `DATA` or `DATA_AND_METADATA`.
4. Close the channel.
5. Reopen the file and verify bytes.
6. Verify errors propagate cleanly.

This proves the implementation can execute the API call and read bytes back. It cannot simulate losing device write caches immediately after `force`.

`DirectorySyncer` needs separate contract tests on each supported OS/provider. Where unsupported, tests must assert `NOT_SUPPORTED` rather than faking success.

## 29. Integration Tests on Target Filesystems

Run tests on the exact filesystem type, mount options, and JDK/provider used in production:

- Local NTFS/ext4/XFS/APFS depending on supported platforms.
- Container platform persistent volumes.
- NFS/SMB if actually used.
- Storage with encryption or caching layers if they affect durability.

Measure force and publish latencies. Stronger policies can significantly increase tail latency. Set realistic timeouts and capacity budgets.

## 30. Fault Injection at Boundaries

Inject faults after each step:

| Fault Point | Outcome to Verify |
|---|---|
| After temp create | No new target exists |
| Mid-payload write | Partial temp is never published |
| After write, before force | Old target intact |
| File sync failure | Never published |
| After force, before rename | Recovery recognizes forced unpublished temp |
| Atomic move failure | Old target intact per provider contract |
| After move, before directory sync | Published outcome with unconfirmed durability |
| Directory sync failure | Never reports confirmed commit under `REQUIRED` |
| After directory sync, before ACK | Retries with same `operationId` do not duplicate |

Tests should keep an oracle to verify logical state after restarts.

## 31. Enforcing Ordering Between Data and Manifest

When a generation includes data files and a manifest:

1. Write data temp.
2. Force data.
3. Publish immutable data.
4. Write manifest temp pointing to new data.
5. Force manifest temp.
6. Publish manifest/`CURRENT`.
7. Sync directory metadata per policy.
8. Only now is the generation considered active per contract.

Never publish the manifest before data. On a crash after publishing data but before publishing the manifest, the new data is merely an orphan candidate and readers must never treat it as the active generation.

The synchronizer forces individual files; the repository/generation publisher coordinates protocol-wide ordering.

## 32. Batching and Performance

Forcing after every record can be very costly. Some workloads use group commit:

- Collect multiple records into a batch.
- Write the full batch to the log.
- Force once.
- Write a commit marker/checkpoint.
- Return results to operations in the batch.

Batching alters latency and failure semantics. Crashing before `force` can lose the whole batch; crashing after `force` but before ACK lets clients retry. Idempotency keys and recovery markers are required.

Never silently downgrade policy merely for throughput. Switching from per-record force to group commit requires updating the durability contract and testing RPO.

## 33. Distinguishing Data Force from Metadata Force

`DATA` may fit when appending to an existing pre-allocated file where file metadata changes are not needed by the workload. `DATA_AND_METADATA` is needed when file size, timestamps, or file metadata are part of the recovery contract.

`force(true)` does not guarantee parent directory metadata is durable. For create/rename/delete, directory sync is a separate concern.

Never assume `force(false)` always suffices for every append-only log. Headers, file lengths, allocations, and recovery markers may depend on metadata depending on format and filesystem.

## 34. Configuration and Policy Observability

Logs/metrics should capture:

- Store ID and record type.
- `FileSyncMode`.
- `DirectorySyncMode`.
- Directory sync capability.
- Force latency.
- Directory sync latency.
- Force failures by stage.
- Published-but-unconfirmed count.
- Group commit size and flush interval.

Never emit absolute paths, payloads, or secrets in metric labels. When a `REQUIRED` policy is unavailable, readiness should fail or the store should enter read-only mode per contract.

## 35. Testing Policy Migrations

When changing policies:

- Test old configs retain compatible defaults.
- Test configs with missing fields.
- Test `REQUIRED` policy on providers lacking directory sync.
- Test rolling deployments to ensure no instance inadvertently runs a weaker policy.
- Test backup/restore preserves durability contracts.
- Test group commit changes to RPO/RTO.

When rolling instances share a store and write concurrently, they must use compatible policies. One writer forcing `DATA_AND_METADATA` while another skips forcing leaves store guarantees ambiguous.

## 36. Design Checklist

- Repository does not scatter direct `force` calls across methods.
- `DurabilitySynchronizer` is injected via an interface.
- Directory sync has its own interface/capability model.
- Policies distinguish `NONE`, `DATA`, and `DATA_AND_METADATA`.
- Directory policies distinguish `NONE`, `BEST_EFFORT`, and `REQUIRED`.
- Unsupported providers never pretend sync succeeded.
- Repository writes full buffers before forcing.
- File forcing happens prior to atomic publication.
- Directory sync runs after publication when required.
- Post-publish errors are distinguished from pre-publish errors.
- Operation IDs and reconciliation resolve uncertain outcomes.
- Fake synchronizers test policy selection and call ordering.
- Integration tests run real synchronizers on target filesystems.
- Crash tests distinguish process crashes from OS/power loss.
- Metrics measure latencies and failures by stage.
- Policy changes undergo RPO/RTO and group commit reviews.

Extracting a data synchronizer lets the repository focus on formats, transactions, and publication ordering while the synchronizer executes force requests per durability policy. Fake synchronizers let unit tests verify modes and call sequences; `DirectorySyncer` makes platform differences explicit. Maintain a strict boundary between "called force," "published," and "confirmed durability." Pre-publish failures can preserve the old target; post-publish failures require an uncertain outcome and reconciliation. Ultimately, only integration and crash tests on the target filesystem provide real evidence of deployment-environment semantics.
