# Testing File Replacement While Readers Are Active

## Lesson Objectives

Replacing a file while multiple readers are actively using it is a frequent source of concurrency bugs in file-based storage systems. A writer may write new data into a temporary file and rename it to the main name; meanwhile, readers may hold the old file open, be mid-read, be resolving the path, or be opening a new channel. The outcome depends on how readers access data, how writers publish files, and the semantics of the filesystem and operating system.

A test that merely calls `Files.move` and checks that the target contains new contents is insufficient. Tests must verify whether active readers continue seeing the old version, whether new readers see the new version, whether requests ever mix two versions, whether replacement fails while handles are open, and how the system recovers if the process crashes between steps.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, file replacement happens when updating manifests, `CURRENT` pointers, indexes, snapshots, store configurations, or records published via atomic replace. This lesson focuses on building repeatable, observable concurrency tests executed on real filesystems.

This lesson covers:

- Read contracts during file replacement.
- Differences between in-place edits and temp-plus-rename.
- Open-handle readers, reopen-by-path readers, and generation-pinned readers.
- Crucial differences between POSIX and Windows.
- Limitations of `ATOMIC_MOVE`, `FileLock`, and `force`.
- Designing concurrency tests with explicit synchronization.
- Testing old-reader/new-reader behavior and snapshot consistency.
- Testing multiple readers, multiple writers, and multiple processes.
- Fault injection, crash recovery, and test matrices.
- Java NIO/JUnit examples and interpreting results.

The Java examples in this lesson require Java 11 or later.

## 1. Define the replacement contract before testing

Before writing tests, answer what readers are allowed to observe while a writer replaces a file.

A common contract for temp-plus-rename:

- Readers that already opened the old file may continue reading the old snapshot.
- Readers opening the file after a successful publish read the new snapshot.
- A single reader must never receive data mixed from two versions.
- Readers must never observe a newly written file in a partially written state.
- Writers publish only after the temporary file is fully written and forced per durability policy.
- If the filesystem does not support the required atomic replacement, the operation must fail explicitly or use another protocol.

This contract does not hold automatically across all OSes and filesystems. Define target semantics explicitly and test on every supported platform.

## 2. Distinguishing three reader styles

| Reader style | How it works | Replacement risk |
|---|---|---|
| Open-handle reader | Opens a channel once and reads through that handle | May keep seeing old object on POSIX; delete/replace behavior differs on Windows |
| Reopen-by-path reader | Reopens the same pathname on each read | May observe different versions between opens |
| Generation-pinned reader | Reads pointer once and retains immutable generation ID/path | Clear, easily testable snapshot that can be held long-term |

You cannot conclude a reader is safe merely because it uses `FileChannel`. You must know when the channel is opened, how long it is held, and whether the path is reopened between parts of a request.

## 3. In-place file modification vs. atomic replacement

In-place modification typically opens the target with `TRUNCATE_EXISTING` and writes new content. Readers may encounter:

- An empty file after truncate but before write.
- Partially written new content.
- Changing file size mid-read.
- A new header paired with an old payload, or vice versa.
- Checksum mismatches.
- Old readers and writers mutating the same file object.

Temp-plus-rename decouples construction from the active pathname:

~~~text
active.data       -> old version
active.data.tmp   -> writer building new version

write + force + validate temp
          |
          v
atomic move temp -> active.data
~~~

If the provider supports atomic replacement with the required semantics, the active pathname switches from the old version to the new version at a single point. Readers must never observe an incomplete temp file under the active name.

## 4. Atomic visibility does not equal durability

Atomic move concerns name/path changes appearing atomic to observers per provider semantics. It does not by itself prove that file contents and directory entries will survive power loss.

Distinguish:

- **Visibility:** readers see either the old or the new version.
- **File durability:** file contents have been forced within provider capabilities.
- **Directory durability:** rename/create/delete entries are durable.
- **Application consistency:** manifest, data, index, and pointer collectively describe a valid state.

A visibility test can PASS even when power-loss durability remains unproven. Record outcomes for each category separately.

## 5. POSIX and Windows have different semantics

On many POSIX filesystems, a process can rename a pathname while a reader holds an open file descriptor. The reader continues accessing the old inode; the renamed pathname points to the new file. However, exact behavior still depends on the filesystem and how files were opened.

On Windows, replacing or deleting an open file can be blocked by handle sharing modes. Java `FileChannel` does not expose a portable API for callers to customize all delete-sharing flags. Consequently, replacement may succeed in one environment and fail with `AccessDeniedException` or a provider error in another.

Never write tests assuming "replace while open always succeeds" or "replace while open always fails." Verify the contract on the target OS/filesystem and document the environment.

## 6. Understand the limits of ATOMIC_MOVE

`Files.move` with `StandardCopyOption.ATOMIC_MOVE` requests an atomic filesystem move. If the provider lacks support, it throws `AtomicMoveNotSupportedException`.

When `ATOMIC_MOVE` is specified, other options may be ignored and behavior when the target already exists is implementation-dependent. Do not rely on `REPLACE_EXISTING` combined with `ATOMIC_MOVE` as a portable guarantee across every provider.

Design options:

- Use unique, non-existent generation names and publish a separate pointer.
- Test replacing an existing target on the exact target provider.
- If replacing the active path directly is mandatory, define the explicit provider contract.
- Never silently fall back to copy/delete if atomic visibility is required.
- Fail explicitly if guarantees are unmet.

Generation-specific files paired with a `CURRENT` pointer are usually easier to control than replacing a large data file held open by readers.

## 7. Designing generations to reduce races

A sample layout:

~~~text
store/
  generations/
    gen-000041/
      data.bin
      manifest
    gen-000042/
      data.bin
      manifest
  CURRENT
~~~

The writer builds `gen-000042` completely, forces, and validates before publishing `CURRENT`. Readers read `CURRENT` once, pin the generation ID, and open files inside that generation.

Reader A can continue using `gen-000041` while Reader B starts using `gen-000042`. Cleanup deletes old generations only after no reader pins or retention references remain.

This turns replacing open files into publishing a small pointer and managing generation lifecycles.

## 8. Readers must pin a snapshot for the entire request

A common bug is having a reader read `CURRENT` before every file or page:

1. Read first page from generation 41.
2. Writer publishes generation 42.
3. Reader reads later page from generation 42.
4. Result mixes data from two snapshots.

Readers should:

1. Read `CURRENT` once.
2. Parse the generation ID and manifest digest.
3. Verify the manifest.
4. Acquire a pin/lease on the generation.
5. Execute the entire request against the chosen generation.
6. Release the pin when done.

For pagination across multiple requests, continuation tokens must carry the generation/snapshot ID or a time-bounded snapshot token.

## 9. Readers that reopen paths can observe different versions

Even when atomic replace works properly, a reader opening the path multiple times can see:

- First open retrieves the old file.
- Writer replaces the path.
- Subsequent open retrieves the new file.

This is not a torn file; each open receives a complete distinct file object. The problem is that logical request state mixes snapshots.

When consistency across multiple opens is required, use generation-pinned paths or hold an appropriate handle. Never use a mutable pathname as a snapshot identifier.

## 10. Does an open FileChannel preserve a snapshot?

A `FileChannel` represents an opened file object, yet how pathname changes affect that file object depends on the OS/filesystem. On POSIX, continuing to read the old object after rename generally works; on Windows, replacement may be blocked by sharing semantics.

Furthermore, if the file is modified in place, old handles still observe mutations on the same file object. Holding a channel does not turn in-place mutation into snapshot isolation.

For stable snapshots, use immutable generations or verified filesystem/database snapshot mechanisms.

## 11. MappedByteBuffer must be tested separately

Memory mapping has its own lifecycle and semantics. A `MappedByteBuffer` may continue referencing the mapped file region; changing a pathname does not switch the mapping to the new file. On some platforms, truncating or replacing a file while a mapping exists can cause errors or unexpected behavior.

If storage uses `FileChannel.map`:

- Test readers holding mappings across cutover.
- Test that writers never truncate mapped files.
- Test mapping close/unmap lifecycles within runtime capabilities.
- Never assume immediate unmapping just because buffer references drop.
- Retain old generations until all mappings/readers have finished per policy.

Java 11 has no portable public API to force immediate unmapping of a `MappedByteBuffer`. Designs should avoid depending on instantaneous unmapping.

## 12. Define explicit synchronization points in tests

Never use `Thread.sleep` to guess when a reader opened a file or when a writer published. Use `CountDownLatch`, `CyclicBarrier`, `Phaser`, or queues to enforce deterministic ordering.

A deterministic test can coordinate:

~~~text
Reader:
  open old file
  signal opened
  wait for writer published
  read remaining bytes from old handle

Writer:
  wait reader opened
  write and force temp
  replace active path
  signal published

New reader:
  wait published
  open active path
  read new content
~~~

Without barriers/latches, tests can pass or fail based on scheduler timing and become non-reproducible.

## 13. Tests must distinguish old readers from new readers

Embed explicit version markers in content:

~~~text
VERSION=41
PAYLOAD=old-value
CHECKSUM=...
~~~

New version:

~~~text
VERSION=42
PAYLOAD=new-value
CHECKSUM=...
~~~

The old reader holds a handle opened before publish. The new reader opens the path after publish. Assertions:

- The old reader observes the result matching defined platform semantics.
- The new reader receives version 42 after a successful publish.
- No outcome combines version 41 with payload 42.
- Checksums for every snapshot validate.
- The writer never exposes temporary files before completion.

If the platform disallows replacement while an old handle is open, the test must record that replacement was rejected per contract and verify the old active file remains intact.

## 14. Tests must not compare only final bytes

Reading the active file only after the writer finishes reveals nothing about what readers saw during replacement.

Observe outcomes at multiple points:

- Reader opens before temp is written.
- Reader opens after temp is written but before publish.
- Reader opens right after publish.
- Reader holds handle across publish.
- Reader reopens the path multiple times.
- Reader pauses between two reads.
- Reader holds a snapshot across multiple files in a generation.

Record the version/checksum observed by each reader to detect snapshot mixing.

## 15. Testing in-place replacement to prove the risk

A control test can deliberately truncate the active file and write piecemeal while readers read. Never use this pattern in production when atomic snapshots are required.

Test goals:

- Prove readers can observe short or partial files.
- Verify parsers/checksums reject incomplete data.
- Ensure the application never returns partial records as valid data.
- Contrast with temp-plus-rename or generation publication.

Do not require the test to always catch the race organically; races can be hard to hit with small payloads or fast caches. Use a barrier to pause the writer after truncate and before the next write.

## 16. Use large payloads with verifiable structure

Test payloads should include:

- Magic/version.
- Sequence or generation ID.
- Length.
- Repeated patterns or deterministic bytes.
- Trailing checksum.
- Optional record count and footer.

Payloads larger than one block force multiple reads. Every byte can be derived from its index or checksum to catch data mixing.

Example:

~~~text
header: version=42, length=1048576
payload: byte[i] = pattern(version, i)
footer: SHA-256(header || payload)
~~~

If a reader receives header 42 paired with payload 41, the checksum must fail. Never rely solely on file length because two versions can share identical sizes.

## 17. Java: helper to write a complete temp file

Example writer creating a temp file next to the target and forcing before publish:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static Path writeCompleteTemp(Path target, byte[] content)
        throws IOException {

    Path parent = target.toAbsolutePath().normalize().getParent();
    if (parent == null) {
        throw new IOException("Target has no parent directory");
    }

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, target.getFileName().toString(), ".tmp");

    boolean complete = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Temp write made no progress");
                }
            }
            channel.force(true);
        }

        complete = true;
        return temporary;
    } finally {
        if (!complete) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

This function only prepares the temp file; it does not publish it. Callers must verify contents and apply a tested replacement policy. Production code must also validate that the target resides under an allowed root and protect parent directories from untrusted modifications.

## 18. Java: publishing with atomic move

This example requires atomic move and fails if the provider does not support it:

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publishAtomic(Path temporary, Path target)
        throws IOException {

    try {
        Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException("Provider does not support atomic move", e);
    }
}
~~~

This snippet demonstrates the API, not a guarantee that every provider replaces existing targets identically. Test target-exists behavior, open-reader behavior, and actual exceptions on every OS/filesystem. For strong portability, publish uniquely named generations and switch a specially designed `CURRENT` pointer.

## 19. Testing readers keeping channels open

A JUnit 5 test can use `CountDownLatch` to hold a channel open across writer publication. Expected outcomes depend on the platform contract:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReplaceWhileReadingTest {
    @TempDir
    Path directory;

    @Test
    void readerHandleSeesOldSnapshotAfterAtomicReplace()
            throws Exception {

        Path active = directory.resolve("active.data");
        byte[] oldBytes = "version-41".getBytes(java.nio.charset.StandardCharsets.UTF_8);
        byte[] newBytes = "version-42".getBytes(java.nio.charset.StandardCharsets.UTF_8);
        Files.write(active, oldBytes);

        CountDownLatch opened = new CountDownLatch(1);
        CountDownLatch continueRead = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<byte[]> oldRead = executor.submit(() -> {
                try (FileChannel channel = FileChannel.open(
                        active, StandardOpenOption.READ)) {
                    opened.countDown();
                    if (!continueRead.await(10, TimeUnit.SECONDS)) {
                        throw new AssertionError("Timed out waiting for publish");
                    }

                    ByteBuffer buffer = ByteBuffer.allocate(oldBytes.length);
                    readFully(channel, buffer, 0L);
                    return buffer.array();
                }
            });

            assertTrue(opened.await(10, TimeUnit.SECONDS));

            Path temporary = writeCompleteTemp(active, newBytes);
            boolean published = false;
            try {
                publishAtomic(temporary, active);
                published = true;
            } finally {
                if (!published) {
                    Files.deleteIfExists(temporary);
                }
            }

            continueRead.countDown();
            byte[] observedByOldReader = oldRead.get(10, TimeUnit.SECONDS);

            assertArrayEquals(oldBytes, observedByOldReader);
            assertArrayEquals(newBytes, Files.readAllBytes(active));
        } finally {
            continueRead.countDown();
            executor.shutdownNow();
        }
    }

    private static void readFully(
            FileChannel channel,
            ByteBuffer buffer,
            long position) throws java.io.IOException {
        while (buffer.hasRemaining()) {
            int read = channel.read(buffer, position);
            if (read < 0) {
                throw new java.io.EOFException("Unexpected end of file");
            }
            if (read == 0) {
                throw new java.io.IOException("File read made no progress");
            }
            position += read;
        }
        buffer.flip();
    }
}
~~~

This test targets provider profiles guaranteeing replacement succeeds while an old reader holds a handle. On providers blocking that operation, write a dedicated test: assert replacement throws the confirmed exception/provider error, `active` still holds `oldBytes`, `temp` remains or is cleaned up per policy, and the old reader reads `oldBytes`. Never catch all `FileSystemException`s as expected outcomes; disk-full, permission, and unsupported-atomic-move errors must fail the test separately.

## 20. Avoid masking errors with overly broad catch blocks

Never write:

~~~java
try {
    publishAtomic(temp, active);
} catch (IOException ignored) {
    // Assume Windows behavior.
}
~~~

This turns disk full, permission denied, invalid paths, and unsupported atomic moves into passing test outcomes.

Instead:

- Catch only the exact exception confirmed for that environment.
- Inspect error codes/provider reasons when an adapter exists.
- Verify `active` retains its old contents.
- Verify `temp` remains or is cleaned up per policy.
- Fail the test on any error outside the allowed list.
- Record OS, filesystem, and JDK in test reports.

## 21. Testing new readers after publish

After a successful publish, a new reader must open the pathname and observe the new version.

Minimum assertions:

- File exists.
- Header version is the new version.
- Length matches.
- Checksum is valid.
- No temp file is mistaken for active data.
- Manifest/pointer references the right generation.
- No partial file is readable.

If publish fails, new readers must continue seeing the old active file or the application must report store unavailable per contract; they must never observe a half-written new file.

## 22. Testing readers opening while temp is being written

This moment is crucial to prove temp names never leak through the active API.

Procedure:

1. Writer creates temp.
2. Writer writes header and partial payload.
3. Writer pauses at a barrier.
4. Reader opens the active path.
5. Reader must read the complete old snapshot.
6. Writer finishes payload, forces, and publishes.
7. New reader opens the active path and reads the new snapshot.

If readers can enumerate directories, the test must confirm temp files are excluded from the active namespace or placed in a separate staging directory that readers never scan.

## 23. Testing multiple concurrent readers

One writer publishes consecutive generations while multiple readers perform lookups/scans.

Each reader should:

- Pin a generation once.
- Read one or more records within that generation.
- Verify version, sequence, and checksum.
- Record the observed generation.
- Release the pin.

A valid outcome means every request is consistent with a single generation. Do not require all readers to switch to the new generation simultaneously; readers pinned to an old generation may finish per contract.

## 24. Testing reopen-by-path to expose snapshot mixing

Create a reader that deliberately opens the active path for each portion of a record. The writer publishes between two opens.

This test should demonstrate that such a reader can observe two distinct versions, confirming why production APIs must pin generations or hold handles. It is an architectural test highlighting unsafe pattern behavior when snapshot consistency is required.

Do not conclude from this test that atomic move was torn. Each individual open returned a complete, distinct file.

## 25. Stress testing with generations and checksums

A stress test can run:

- One or more writers creating increasing generations.
- Multiple readers continuously opening `CURRENT` and reading data.
- Each generation tagged with header version, deterministic payload, and digest.
- Readers verifying all data belongs to the same version.
- Writers tracking publish counts and errors.
- Readers tracking checksum failures, missing files, and mixed versions.

Assertions:

- Zero checksum failures.
- Zero manifests pointing to unpublished files.
- Zero generations deleted while pinned by a reader.
- New readers never pick an old generation once a new pointer commits and cache policy demands reload.
- Old readers finish cleanly on old generations.

Run long enough across many iterations, yet never rely solely on stress tests; maintain deterministic tests for every key interleaving.

## 26. Testing reader pins and cleanup races

Scenario:

1. Reader A pins `gen-41`.
2. Writer publishes `gen-42`.
3. Cleanup sees `gen-41` is no longer `CURRENT`.
4. Cleanup must detect Reader A's pin and spare `gen-41`.
5. Reader A finishes and releases.
6. Cleanup runs again and may delete `gen-41` per retention policy.

Also test when a reader process crashes and its lease expires. Never delete solely because an in-memory reference count inside the writer process equals 0.

## 27. Testing two writers publishing concurrently

Two writers may read `CURRENT=41`, build candidate generations, and both attempt to publish.

Without coordination/CAS, the second writer can overwrite the pointer unaware that the first writer committed. Tests must verify:

- Only the writer whose expected base generation remains valid can publish.
- Stale writers are rejected or rebased.
- Generation IDs never collide.
- `CURRENT` never points to incomplete artifacts.
- Orphan generations are cleaned up per policy.

Use metadata locks or a compare-and-swap protocol based on pointer version. `FileLock` is only part of the protocol and requires inter-process testing.

## 28. Testing FileLock within one JVM and across processes

`FileLock` semantics depend on the OS and filesystem; on some providers locks are advisory. `OverlappingFileLockException` can be thrown when the same JVM requests overlapping locks on the same file region.

Test separately:

- Two threads inside one JVM contending for a lock.
- Two `FileChannel`s inside one JVM.
- Two separate processes opening the lock file.
- A process holding a lock and crashing.
- Network filesystems if supported.
- Lock timeouts and retries.
- Lock files being replaced or deleted.

Never treat the existence of a lock file as proof that a lock is held. OS locks and application lock metadata are separate concepts.

## 29. Multi-process testing with ProcessBuilder

Thread tests do not fully model process boundaries. Use `ProcessBuilder` to launch two independent JVMs:

- Process A opens a reader and holds the handle.
- Process B writes temp and attempts to publish.
- Both processes exchange barriers over pipes, localhost sockets, or sequenced coordination files.
- The parent process collects exit codes, stdout/stderr, and enforces timeouts.
- After the test, inspect the active file, temp files, manifest, and lock state.

Never use fixed sleeps for synchronization. Use ready markers created atomically, named pipes, or timed IPC protocols.

Test process crashes by terminating the child at a marked point. Do not rely solely on `kill -9`; on Windows use the corresponding termination mechanism and verify the OS releases handles.

## 30. Testing replacement while readers use Files.readAllBytes

`Files.readAllBytes` opens the file, reads contents, and closes the resource internally. If replacement happens concurrently, tests must determine which outcomes the provider permits.

Do not assume `readAllBytes` provides a transactional snapshot. If a file is modified in place, results may reflect mutated contents; if a path is replaced, the opened handle may keep pointing to the old object depending on the OS.

For small pointers, use a length/checksummed format and retry failed pointer reads per protocol. For large data, open immutable generations rather than reading a mutating active pathname.

## 31. Testing checksums and framing on partial data

If a reader encounters missing bytes or an invalid header:

- Never return a partial record.
- Never ignore a checksum failure.
- Distinguish abnormal EOF from valid end-of-file.
- Log the error code and generation ID.
- Never automatically overwrite the active file to "repair" it.
- Route to recovery/restore once corruption is confirmed.

A reader may read the header, allocate the payload, and read the footer. Tests must inject truncation between each step and verify the parser rejects the data.

## 32. Testing memory mappings and channel close

If the application uses `MappedByteBuffer`, verify:

- Readers mapping the old file before cutover.
- Writer publishing a new generation.
- Old reader mappings continuing or failing per platform contract.
- Cleanup never deleting generations while mappings remain needed.
- Closing the channel is not confused with unmapping.
- Repeated map/unmap cycles do not exhaust address space or handles.

If the application uses `FileChannel`, verify readers close channels after requests so cleanup can complete. Never depend on GC to release files promptly.

## 33. Testing renames when the target exists

`ATOMIC_MOVE` behavior when the target already exists is provider-dependent. Test:

- Target does not exist.
- Target exists and is not open.
- Target exists and a reader holds it open.
- Target exists and is locked.
- Source/target on the same filesystem.
- Source/target on different filesystems.
- Target is a directory.
- Target is a symbolic link if supported by the provider.

Record the exact exceptions thrown. If semantics fail requirements, switch the layout to unique generations and pointer publication.

## 34. Testing force and crashes around publish

Fault-injection points:

1. After creating temp.
2. After writing header.
3. Mid-payload.
4. After writing everything, before `force`.
5. After `force`, before validation.
6. After validation, before move.
7. Immediately after move.
8. After move, before updating manifest/state.
9. After `CURRENT` replace.
10. Before releasing lock.

After restart, verify:

- `CURRENT` points to either the old or new generation per the commit point.
- Pointers never reference missing files.
- Temp/orphan files are identifiable.
- Old generations are not deleted prematurely.
- New readers never observe partial data.
- Recovery can finish or roll back per the state machine.

Process-kill tests do not simulate every form of power loss. Durability requires testing on appropriate filesystems/hardware or a verified fault-injection layer.

## 35. Testing temp file cleanup

If a writer crashes before publish, temp files may remain. Cleanup must distinguish:

- Temp belonging to a live writer.
- Temp left by a crashed process.
- Temp already published whose marker has not yet updated.
- Temp belonging to another restore/migration job.
- Files sharing a name under a different owner.

Use job IDs, owner IDs, leases, and state markers. Never delete every `.tmp`-suffixed file solely because `mtime` looks old when jobs can pause long or clocks can skew.

## 36. Testing permissions and sharing violations

Run tests under accounts/ACLs matching production:

- Readers have read-only access.
- Writers have permissions to create temp files and publish.
- Cleanup has permissions to delete retired generations.
- Untrusted users cannot alter parent directories.
- Replacement while reader handles are open.
- Replacement while handles are open with restrictive sharing modes.
- Permissions changing between temp creation and move.

If tests run under administrator/root, many permission failures go undetected. Document the OS identity and test directory ACLs in the report.

## 37. Testing symlinks and path replacement

Test an attacker or concurrent process replacing:

- The active path with a symlink.
- The parent directory with a symlink.
- The temp path with a symlink.
- `CURRENT` with a file outside the root.
- The generation directory with a different path.

Use `NOFOLLOW_LINKS` where appropriate and protect parents via permissions. However, check-then-open still suffers TOCTOU if directories can be mutated concurrently. Tests must verify the threat model and directory-handle/`SecureDirectoryStream` mechanisms where supported by the provider.

## 38. Testing for no missing-file window

If the protocol requires readers to always be able to open the active pointer, test during publish:

- Readers opening before move.
- Readers opening right around move.
- Readers opening after move.
- Readers looping rapidly.
- Writers publishing consecutively.

With proper atomic replacement on supporting providers, the pathname should never disappear between states. With a two-step move (old-to-backup then temp-to-active), a missing window can arise; tests must catch and reject it if continuous availability is required.

## 39. Testing reader caches and stale metadata

Readers may cache `CURRENT`, manifests, or indexes. After publish:

- New readers must reload pointers per cache policy.
- Cache keys must include generation/version.
- Never pair an old index with a new data generation.
- Cache entries for old generations must remain available to pinned readers.
- Invalidation must never evict objects still in use by active requests.
- Stale caches should have bounded deadlines and metrics.

Tests should control cache hits/misses to verify no stale index points into a new file at old offsets.

## 40. Testing replace errors and retry policies

Do not retry every `IOException`. Classify:

- `AtomicMoveNotSupportedException`: provider lacks guarantee; do not retry infinitely.
- `AccessDeniedException`: may stem from sharing restrictions or permissions; requires provider-specific policy.
- `FileSystemException`: inspect reason/provider; do not assume transient automatically.
- `NoSuchFileException`: source temp or parent vanished; inspect ownership/state.
- `FileAlreadyExistsException`: possible collision or stale task.
- Disk full: reclaim space per policy; no tight retry loop.

Tests must assert that the active file stays valid after each error. If temp remains, cleanup must be safe and repeatable.

## 41. Testing with large files and multiple chunks

Small files can be read in a single syscall, hiding races. Use payloads larger than RAM caches or read in chunks separated by barriers.

Each test chunk records:

- Generation ID.
- Offset.
- Expected length.
- Checksum.
- Reader sequence.

Readers must pin the same generation across all chunks. If a reader reopens the pathname per chunk, the test exposes snapshot mixing after replacement.

## 42. Testing across multiple filesystems and environments

The environment matrix should include:

| Environment | What to verify |
|---|---|
| Windows + NTFS | Sharing violations, replace with open handles, ACLs |
| Linux + ext4/XFS | Rename with open descriptors, directory semantics |
| macOS + APFS | Replacement, memory mapping, and metadata behavior |
| Network filesystems | Locks, cache coherence, rename semantics |
| Container volumes | Mount types, permissions, atomic move |
| Cloud/synced folders | Eventual sync, external process interference |

Mark an environment supported only after testing on that exact volume/mount type. Never extrapolate network-share behavior from a local SSD.

## 43. Java: stress test with CountDownLatch and ExecutorService

A stress test can use multiple readers and one writer. Illustrative pseudocode:

~~~java
CountDownLatch start = new CountDownLatch(1);
ExecutorService pool = Executors.newFixedThreadPool(readerCount + 1);

for (int i = 0; i < readerCount; i++) {
    pool.submit(() -> {
        start.await();
        while (!stop.get()) {
            Snapshot snapshot = openCurrentSnapshot(storeRoot);
            verifyAllRecordsBelongTo(snapshot.generation());
        }
        return null;
    });
}

pool.submit(() -> {
    start.await();
    for (int version = 1; version <= publishCount; version++) {
        Path generation = buildAndVerifyGeneration(version);
        publishCurrent(generation);
    }
    stop.set(true);
    return null;
});

start.countDown();
~~~

This is a logic skeleton, not a standalone runnable test. A full implementation needs `Future` timeouts, `shutdown`/`awaitTermination` in `finally`, `AtomicBoolean`, error collection, and ensuring writer failure stops readers too. Never swallow exceptions in worker threads; collect failures and fail the test on the main thread.

## 44. Recording observation history to detect violations

Each reader can emit a test record:

~~~text
readerId=reader-07
requestId=req-00182
generation=gen-000042
firstRecordVersion=42
lastRecordVersion=42
checksum=...
outcome=PASS
~~~

The writer logs publication history:

~~~text
publishSequence=42
oldGeneration=gen-000041
newGeneration=gen-000042
expectedBase=gen-000041
outcome=COMMITTED
~~~

After the test, analyze history to catch:

- Readers selecting unpublished generations.
- Readers mixing versions.
- Generations deleted before reader release.
- Two writers committing against the same expected base.
- Pointer sequences regressing or repeating.
- Readers opening paths that no longer exist.

History is test telemetry, not a substitute for synchronization in code.

## 45. Pass/fail criteria

A test suite for replacing files while readers are active can establish these criteria:

- Never return partial or checksum-invalid content.
- Each reader request observes strictly one generation.
- New readers observe committed generations per contract.
- Old readers either finish cleanly or replacement is rejected per platform contract.
- Active paths/pointers remain valid at all times.
- Zero lost updates between two writers.
- Zero pinned generations cleaned up prematurely.
- Replacement failures are properly classified.
- Temp/orphan files are recoverable.
- Crash recovery identifies the right commit point.
- All timeouts and worker exceptions fail the test.
- Results record OS, filesystem, JDK, and mount details.

Never equate "test threw no exception" with `PASS`. Inspect content, versions, checksums, and lifecycles.

## 46. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Truncating active file in place and rewriting | Readers see partial/empty files | Temp + publish |
| Assuming rename works identically across OSes | Flaky tests or production bugs | Test provider-specific behavior |
| Checking only the final file | Misses readers that observed partial states | Barriers and reader history |
| Using `Thread.sleep` for synchronization | Non-deterministic tests | Latches/barriers/IPC |
| Readers reopening paths per chunk | Mixed generations | Pin snapshots |
| Reading `CURRENT` multiple times per request | Mixed data and index | Read once, pin generation |
| Catching and ignoring all `IOException`s | Masks disk full, permissions, bugs | Classify explicitly |
| Retrying atomic move indefinitely | Tight loops when unsupported by provider | Bounded policy |
| Assuming `FileLock` is mandatory | Non-conforming processes still write | Lock protocols and multi-process tests |
| Deleting old generations immediately | Old readers fail | Reader pins/leases |
| Using `mtime` for cleanup decisions | Deletes live objects | Lifecycle state and leases |
| Ignoring mapped buffers | Handles/mappings remain alive | Dedicated tests and retention |
| Testing on only one OS | Misses provider differences | Environment matrix |
| Skipping crash tests around move | Inconsistent pointers/files | Fault injection |

## 47. Implementation test workflow

When testing file replacement with active readers:

1. Define the old-reader/new-reader contract and consistency level.
2. Document OS, filesystem, JDK, and volume type.
3. Build versioned payloads with length/checksum.
4. Write an in-place mutation control test demonstrating partial reads.
5. Write temp-plus-rename tests with open-handle readers.
6. Test readers opening paths before, during, and after publish.
7. Test readers pinning generations across multiple files/pages.
8. Test multiple readers, multiple writers, and stale expected bases.
9. Test `FileLock` inside the JVM and across separate processes.
10. Test existing targets, open handles, permissions, and disk full.
11. Test symlink/path replacement and cleanup races.
12. Inject crashes around write, `force`, move, and `CURRENT` replace.
13. Restart and verify recovery state.
14. Run stress tests and analyze reader/writer histories.
15. Execute across all supported OSes/filesystems.
16. Record results, limits, and provider-specific behavior in test reports.

## Design checklist

Before considering a replacement protocol reliable, verify:

- Is the old/new reader contract defined?
- Are open-handle, reopen-by-path, and generation-pinned readers distinguished?
- Does the writer build temp completely before publishing?
- Is the file forced before publishing per durability policy?
- Have `ATOMIC_MOVE` and target-exists behaviors been tested on the provider?
- Have open-reader behaviors been tested on target Windows/POSIX environments?
- Do readers pin generations across entire requests/paginations?
- Do checksums/lengths/versions catch partial or mixed content?
- Are readers tested opening while temp is actively being written?
- Are concurrent writers and stale base generations tested?
- Is `FileLock` tested inter-process?
- Is `MappedByteBuffer` tested separately if used?
- Do temp/orphan files have recovery and cleanup ownership?
- Does crash injection cover pre/post `force` and move?
- Are old generations retained until readers release?
- Are network/container volumes tested if supported?
- Do all errors, timeouts, and worker exceptions fail tests?
- Do test reports record OS, filesystem, JDK, and observed outcomes?

## Conclusion

Testing file replacement while readers remain active must examine observable concurrent behavior, not merely pathname state after writers finish. Open-handle readers, reopen-by-path readers, and generation-pinned readers exhibit distinct semantics. Temp-plus-rename prevents exposing half-written files, though atomic moves, open-handle replacement, and durability depend on the provider, OS, and filesystem.

A solid test suite uses latches/barriers to control interleavings, versioned/checksummed payloads to catch data mixing, multi-process tests for locking, and crash tests around `force`/move/pointer publication. Immutable generations combined with a `CURRENT` pointer usually provide the easiest snapshot contract to verify: old readers keep their generation until completion while new readers select the committed generation.

Claim protocol reliability only for tested environments. Document limitations around `ATOMIC_MOVE`, `FileLock`, mapped buffers, and directory durability. When tests verify old-reader behavior, new-reader behavior, no missing-file windows, no mixed snapshots, and post-crash recovery, engineering teams gain concrete proof that file replacement does not corrupt active read requests.
