# Testing Reads and Writes with an Isolated Temporary Directory per Scenario

Reliability testing for file persistence must prove that data remains intact after writing, closing, reopening, failing mid-operation, and running concurrently. A test that writes a file and immediately reads it back through the same object is not enough: the data may still sit in a buffer, the index may not have been durably updated, or in-memory state may mask a recovery bug.

Each test scenario needs its own temporary directory. That directory is the test boundary: every data file, journal, index, lock, backup, and temporary file created by the test lives inside it. When the test finishes, the framework cleans up the directory; when a test fails, it can be configured to preserve the directory for investigation. This organization prevents tests from overwriting each other's data, avoids execution-order dependencies, and enables parallel execution in CI.

This article explains how to design independent tests for durable storage in Java using JUnit 5 and NIO. It progresses from basic read/write testing to atomic replace, fault injection, corruption, concurrency, crash recovery, and backup/restore. Every test must state the invariant it protects and verify state after reopening the store.

The snippets use APIs from Java 11 or later; record fixtures require Java 16 or later. If a project targets an older source level, replace records with regular classes and use the corresponding read/write APIs.

## 1. Why does each test need its own directory?

Suppose multiple tests share `build/test-data/store.bin`. When run sequentially, they might pass by accident because an earlier test created data that a later test expects. When run in parallel, one test might truncate the file while another is reading it. A failed run can also leave stale files behind, causing subsequent runs to produce different results.

A dedicated temporary directory solves these issues:

- **Isolation:** a test reads and writes only the data it creates.
- **Repeatability:** results do not depend on previous runs.
- **Parallel safety:** tests can run concurrently without pathname contention.
- **Cleanup:** temporary files are reclaimed even when assertions fail.
- **Debugging:** a failing test's directory can be retained to inspect files and manifests.
- **Clear scope:** every delete operation targets only the root owned by the test.

Each test should construct its own initial state. Do not rely on files created by another test as implicit fixtures, and do not use `target`, `build`, or the repository working directory to store test data.

## 2. Boundaries of a test case

A well-structured test typically has four parts:

1. **Arrange:** create a dedicated root, build fixtures, and configure the clock/failpoint.
2. **Act:** invoke the read/write API or simulate a failure.
3. **Reopen:** close resources, create a new instance, and reopen data from disk.
4. **Assert:** verify bytes, records, checksums, indexes, journals, and recovery state against the invariant.

For example, a record-write test should not only check that the write call returned normally. It needs to close the channel, construct a new store, reopen the file, and confirm that the committed record still reads back with the exact bytes. If the store maintains an index, verify the index after reopening or verify that the index can be rebuilt from the authoritative data.

Each test case should focus on one primary failure mode. If a single test simultaneously exercises encoding, locking, backup, compaction, and recovery, it becomes difficult to tell which invariant broke when it fails.

## 3. Using JUnit 5 @TempDir

JUnit 5 provides `@TempDir` to create a temporary directory and clean it up according to the test lifecycle. The clearest approach is to accept a `Path` as a method parameter:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileRoundTripTest {
    @Test
    void writesAndReadsExactBytes(@TempDir Path testDir) throws IOException {
        Path dataDir = Files.createDirectory(testDir.resolve("data"));
        Path record = dataDir.resolve("record.bin");
        byte[] expected = {0, 1, 2, 10, 13, 127, (byte) 0xff};

        Files.write(
            record,
            expected,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE);

        assertTrue(Files.exists(record));
        assertArrayEquals(expected, Files.readAllBytes(record));
    }
}
~~~

Each method execution receives a fresh directory. Using `CREATE_NEW` for fixtures helps a test catch accidental reuse of an existing file instead of silently overwriting it.

You can use a field if a root needs to be shared within a test class:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class StoreTest {
    @TempDir
    Path testDir;

    @Test
    void createsOneStore() throws IOException {
        Path data = Files.createDirectory(testDir.resolve("data"));
        // Arrange and assert within this test instance.
    }
}
~~~

With the default `PER_METHOD` lifecycle, the test instance and the `@TempDir` field are created per test method. If you switch to `@TestInstance(PER_CLASS)`, an instance field can be shared across methods; in that case, do not assume each method gets its own root. Prefer method parameters to make isolation explicit, especially for parallel tests or multi-invocation tests.

## 4. Organizing the layout inside the temporary directory

A complex test can create subdirectories by role:

~~~text
<temp-root>/
  data/
  staging/
  journal/
  index/
  locks/
  backup/
  restore-staging/
  expected/
~~~

You do not need to create every directory for every test. Create only the components that the scenario exercises. Directory names should describe their role; do not embed personal data or secrets into filenames.

Layout creation can be grouped into a small fixture:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

record StoreTestLayout(
        Path root,
        Path data,
        Path staging,
        Path journal,
        Path index,
        Path backup) {

    static StoreTestLayout create(Path root) throws IOException {
        return new StoreTestLayout(
            root,
            Files.createDirectory(root.resolve("data")),
            Files.createDirectory(root.resolve("staging")),
            Files.createDirectory(root.resolve("journal")),
            Files.createDirectory(root.resolve("index")),
            Files.createDirectory(root.resolve("backup")));
    }
}
~~~

The fixture should only create the directory structure. It must not hold mutable state shared across tests, open channels and forget to close them, or delete the root via a hard-coded path.

## 5. Never share files across tests

Practical rules:

- Do not use `static Path STORE = Path.of("test-store")`.
- Do not store test files next to source code or in the application's runtime directory.
- Do not share a single temp directory across multiple test classes.
- Do not reuse the same filename in a global directory.
- Do not leave background threads writing after a test finishes.
- Do not depend on a preceding test to create backups, indexes, or journals.
- Do not delete another test's temporary directory to "clean up the environment."

If you need multi-process testing, processes may share a single scenario-specific root when the goal is to test intentional file sharing. Even then, that scenario must still have a root independent of all other tests. Place lock files, data files, and process markers under the same root so the test can inspect and clean them up easily.

## 6. Verifying exact bytes and encoding

For file persistence, comparing strings after decoding can mask byte differences. For example, `LF` and `CRLF` newlines may produce the same displayed text while having different byte representations. When a format specifies exact bytes, compare byte arrays or digests.

Cases to include:

- Empty file.
- Single byte and minimal record.
- Byte `0x00`, bytes that are negative when signed as `byte`, and `0xff`.
- UTF-8 with Vietnamese diacritics and characters outside the BMP.
- Format-mandated `LF`/`CRLF` newlines.
- Large records and multiple consecutive records.
- Bytes truncated in the header, length, or payload.
- Data with a valid checksum and an invalid checksum.

Example UTF-8 round-trip test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class Utf8RecordTest {
    @Test
    void preservesVietnameseText(@TempDir Path testDir) throws IOException {
        String expected = "Lưu trữ bền vững — đọc ghi chính xác";
        Path file = testDir.resolve("record.txt");

        Files.writeString(file, expected, StandardCharsets.UTF_8);
        String actual = Files.readString(file, StandardCharsets.UTF_8);

        assertEquals(expected, actual);
    }
}
~~~

If the format requires valid UTF-8, use `CharsetDecoder` with `CodingErrorAction.REPORT` to detect invalid byte sequences. Default decoding APIs may replace invalid bytes with a replacement character, which can hide corruption.

## 7. Tests must verify state after reopening

A common mistake is reusing the same object that wrote the data. That object may retain records in a cache or an index on the heap, causing the test to pass even when the file on disk is insufficient for recovery.

Testing pattern:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileRecordStoreReopenTest {
@Test
void committedRecordSurvivesReopen(@TempDir Path testDir) throws IOException {
    Path root = Files.createDirectory(testDir.resolve("store"));
    byte[] expected = "record-001".getBytes(StandardCharsets.UTF_8);

    try (FileRecordStore store = FileRecordStore.open(root)) {
        store.append(expected);
        store.force();
    }

    try (FileRecordStore reopened = FileRecordStore.open(root)) {
        assertArrayEquals(expected, reopened.readRecord(0));
    }
}
}
~~~

`FileRecordStore` here represents the application's API. Replace it with the actual production class. The key point is that the first instance is closed and the second instance reconstructs state from disk.

If the store supports caching, run an additional test with a fresh/empty cache. If the index is derived data, test both paths: loading the persisted index and rebuilding the index from the journal/data files when the index is deleted or corrupted.

## 8. Testing atomic writes with failpoints

A safe-replace write typically consists of these steps:

1. Create a temp file on the same filesystem as the target file.
2. Write all bytes.
3. Force the file contents according to the durability contract.
4. Close the channel.
5. Move the temp file to publish it.
6. Force directory metadata if supported by the platform and implementation, per the chosen durability contract.

Place failpoints between steps to verify post-failure state. A small hook enables intentional fault injection:

~~~java
enum WriteStage {
    TEMP_CREATED,
    BYTES_WRITTEN,
    FILE_FORCED,
    PUBLISHED
}

@FunctionalInterface
interface WriteHook {
    void reached(WriteStage stage) throws IOException;
}
~~~

Example minimal writer with a hook. This is illustrative code for a test harness; a production implementation must add the directory-sync protocol and handle atomic replacement according to the actual filesystem/provider:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class AtomicFileWriter {
    static void write(Path target, byte[] bytes, WriteHook hook)
            throws IOException {
        Path absoluteTarget = target.toAbsolutePath().normalize();
        Path parent = absoluteTarget.getParent();
        if (parent == null) {
            throw new IOException("Target must have a parent directory");
        }
        Files.createDirectories(parent);
        Path temp = Files.createTempFile(parent, ".pending-", ".tmp");
        boolean published = false;
        try {
            hook.reached(WriteStage.TEMP_CREATED);
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                hook.reached(WriteStage.BYTES_WRITTEN);
                channel.force(true);
                hook.reached(WriteStage.FILE_FORCED);
            }

            Files.move(
                temp,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
            published = true;
            hook.reached(WriteStage.PUBLISHED);
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
~~~

A test for failure before publish must prove that the old file remains intact and that the temp file is cleaned up or recognized by recovery:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class AtomicReplaceTest {
    @Test
    void failureBeforePublishKeepsOldValue(@TempDir Path testDir)
            throws IOException {
        Path target = testDir.resolve("record.bin");
        byte[] oldValue = {1, 2, 3};
        byte[] newValue = {9, 8, 7};
        Files.write(target, oldValue);

        assertThrows(IOException.class, () ->
            AtomicFileWriter.write(target, newValue, stage -> {
                if (stage == WriteStage.BYTES_WRITTEN) {
                    throw new IOException("Injected failure");
                }
            }));

        assertArrayEquals(oldValue, Files.readAllBytes(target));
        try (Stream<Path> children = Files.list(testDir)) {
            assertEquals(1, children.count(), "No temp file should remain");
        }
    }
}
~~~

This example test assumes `AtomicFileWriter` deletes the temp file when a failure occurs before publish. If the application design intentionally retains temp files for recovery, the assertion must verify that the temp state is identifiable and safely handled rather than mandating immediate deletion.

A hook throwing `IOException` simulates a software error at a boundary. It is not equivalent to a killed process or power loss. To test crashes, you need a separate-process test or a dedicated fault-injection environment.

## 9. Testing temp files and atomic moves

The temp file must reside on the same filesystem as the target if the design relies on atomic rename. Tests must verify:

- The temp file is created in the expected parent or on the same `FileStore`.
- The old target remains readable before the publish point.
- After publish, readers observe only the old or the new generation per the contract.
- Temp files are never exposed as valid records.
- Failures before publish have clear cleanup/recovery behavior.
- Failures after publish but before the caller receives the result are handled as uncertain outcomes.

`Files.move` with `ATOMIC_MOVE` can throw `AtomicMoveNotSupportedException`. In addition, semantics when the target already exists may be provider-dependent when using `ATOMIC_MOVE`; do not assume all filesystems replace targets identically. Integration tests must run on the actual deployment filesystem and verify the exact behavior the store requires.

If atomic move is unsupported, the application must have an explicit policy: reject the operation, use another proven protocol, or intentionally accept a lower durability guarantee. Never silently fall back to copy/delete while still claiming atomicity.

## 10. Force and durability

Durability tests must distinguish between levels:

- Writing into an application buffer.
- Writing through the kernel/page cache.
- Calling `FileChannel.force(false)` or `force(true)`.
- Publishing a directory entry via move/rename.
- Survival across a process crash.
- Survival across an OS crash or power loss.

`FileChannel.force(true)` requests that file contents and metadata be written to storage according to the provider's semantics. Java does not provide a uniform portable guarantee for forcing directory entries across all OSes/filesystems. Therefore, do not write unit tests assuming that calling `force(true)` alone proves survival across every type of power loss.

Practical tests should verify:

- The write method invokes `force` at the contractually required points.
- The file can be reopened and read after the channel closes.
- Recovery handles temp files and unpublished manifests.
- Atomic move/rename has supported semantics on the target environment.
- Restore and crash tests do not lose committed and acknowledged records.

To verify power-loss durability, you need fault injection at the VM, block device, or storage test environment capable of simulating power cut. Killing a process does not discard the kernel page cache and therefore does not prove power-loss behavior.

## 11. Crash testing with failpoints

Choose boundaries where crashes can occur:

| Stage | Possible remaining state | Invariant to verify |
|---|---|---|
| Before creating temp | Old data only | Old target remains valid |
| After creating temp | Empty temp | Temp is not treated as a committed record |
| After partial write | Truncated temp | Recovery ignores or quarantines temp |
| After writing full bytes | Complete temp, not yet forced | Not yet considered committed |
| After forcing file | Durable temp, not yet published | Old target remains current generation |
| After atomic move | New target may be published | Reopen determines the exact generation |
| After publish, before response | Caller does not know outcome | Retry is idempotent, creates no duplicate record |
| After updating index | Index may be newer than or out of sync with journal | Rebuild/reconcile from authoritative source |

Test each point using the same independent fixture. When running the full matrix, create a separate `@TempDir` per test invocation so the state from an earlier failpoint does not affect a later one.

## 12. Process crash tests

To simulate process death, run the writer in a child JVM. The child JVM writes up to a failpoint and terminates abruptly; the main test JVM reopens the store and verifies recovery. Do not call `Runtime.halt()` inside the main JUnit JVM because it will terminate the entire test runner.

A helper process can accept:

- The scenario's root path.
- The failpoint name.
- The expected exit code.
- A marker file indicating the failpoint was reached.

The parent test waits for the process with a timeout, verifies the exit code, then opens a fresh store and checks invariants. Use a timeout to prevent CI from hanging if the child deadlocks. Capture the child's stdout/stderr for diagnostics, but do not rely on log timing to determine write ordering.

A process crash only simulates process termination. The kernel, filesystem cache, and storage device continue running. Thus it differs from an OS crash and power loss; document clearly the scope that the test proves.

## 13. Testing journals and recovery

If the store uses an append-only journal, create tests for:

- Complete record with a valid checksum.
- Complete header with a truncated payload.
- Negative or out-of-bounds length.
- Invalid magic/version.
- Invalid checksum.
- Duplicate or skipped sequence numbers.
- Journal ending cleanly on a record boundary.
- Journal with an incomplete tail after a crash.
- Checkpoint pointing to a valid offset and an offset past EOF.

Recovery must typically preserve valid committed records preceding a corrupted tail and handle the tail per the protocol. Do not automatically discard any mid-file checksum error as if it were merely a torn tail write; corruption in the middle of a journal may require quarantine and reporting a critical error.

Each test creates its own journal, closes the store, mutates bytes via an intentional corruption fixture, and reopens. Document the modified offset and reason. Never mutate a shared journal file repeatedly across tests, because later tests will no longer know what state the fixture is in.

## 14. Verifying corruption and checksums

Integrity tests should confirm:

- Valid bytes pass checksum verification.
- Flipping a single byte fails checksum verification.
- Truncated records are detected.
- Records with invalid checksums/headers are never returned as valid.
- Error reports identify the file, record/offset, and error type.
- Recovery does not overwrite the original before a recovery decision is made.

Example helper to flip one byte in a fixture:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class CorruptionFixtures {
static void flipByte(Path file, long offset) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
        ByteBuffer oneByte = ByteBuffer.allocate(1);
        int read = channel.read(oneByte, offset);
        if (read != 1) {
            throw new IOException("Offset is outside the file");
        }
        oneByte.flip();
        byte changed = (byte) (oneByte.get() ^ 0x01);
        channel.write(ByteBuffer.wrap(new byte[] {changed}), offset);
        channel.force(true);
    }
}
}
~~~

Call this helper only on files created inside the current test's `@TempDir`. Verify the offset before mutating so a test does not accidentally alter a different byte when the format changes.

## 15. Testing locks and concurrency within the same JVM

Use `ExecutorService`, `CountDownLatch`, or `CyclicBarrier` to produce repeatable concurrent orderings. Avoid `Thread.sleep()` to "hope" two threads collide.

Scenarios:

- Two writers appending to the same journal.
- A reader opening a snapshot while a writer publishes a new generation.
- Cleanup running while a reader holds a lease.
- Two workers claiming the same deletion candidate.
- Readers never seeing half-written records.
- Index never pointing to an uncommitted offset.

Example synchronization skeleton:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;

class WriterCoordinationTest {
@Test
void startsTwoWritersTogether() throws Exception {
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<Void> writer = () -> {
    ready.countDown();
    if (!start.await(5, TimeUnit.SECONDS)) {
        throw new TimeoutException("Start barrier timed out");
    }
    // Perform one bounded write operation here.
    return null;
};

ExecutorService executor = Executors.newFixedThreadPool(2);
try {
    Future<Void> first = executor.submit(writer);
    Future<Void> second = executor.submit(writer);
    assertTrue(ready.await(5, TimeUnit.SECONDS));
    start.countDown();
    first.get(10, TimeUnit.SECONDS);
    second.get(10, TimeUnit.SECONDS);
} finally {
    executor.shutdownNow();
}
}
}
~~~

This is a synchronization template; add the necessary imports and production write operations when applying it. Always wait for tasks to finish before `@TempDir` is cleaned up. Every `Future` must have its result retrieved so exceptions from background threads are not silently ignored.

## 16. Testing file locks across processes

Java's `FileLock` has OS- and filesystem-dependent semantics. Within the same JVM, attempting to acquire overlapping locks on the same file may throw `OverlappingFileLockException` rather than blocking as two separate processes would. Therefore:

- Same-JVM tests verify in-process exception/coordination behavior.
- Cross-process tests must run at least two child JVMs on the same lock file.
- Crash tests confirm that the lock is released when a process dies.
- Network filesystem tests must run on the actual production NFS/SMB mount and mount options.

Do not use a same-JVM test to conclude that inter-process locking works. Locks are typically advisory; all writers must follow the same protocol to avoid overlapping writes.

## 17. Testing paths and filesystem boundaries

Because tests run against real files, verify:

- Valid paths inside the root.
- Absolute paths rejected when the API requires relative paths.
- `..` segments rejected.
- Symlinks pointing outside the root are not followed.
- Directories are not deleted as files.
- Non-existent files are handled idempotently.
- The root itself cannot be selected as a deletion candidate.
- Files replaced between check and delete are handled per the threat model.

These tests must use a dedicated directory tree created by the test. Do not create arbitrary symlinks in shared repository directories. On platforms where symlink creation is unsupported due to permissions or configuration, use an explicit assumption/skip with a clear reason and run an appropriate integration job on a supported platform.

## 18. Testing backup and restore

Each backup/restore scenario should have independent roots under the temp root:

~~~text
<temp-root>/
  live-store/
  backup/
  restore-staging/
  restored-store/
~~~

Verify:

1. The backup manifest records the correct generation, sequence, checksum, and parent dependencies.
2. Backup snapshots are consistent and do not mix files from two generations.
3. Missing files or checksum mismatches halt restore before publish.
4. Restore writes to staging and verifies before publishing.
5. Recovery from backup + journal replays only the necessary portion.
6. Tombstones newer than the backup prevent deleted data from reappearing.
7. The old backup is never modified during restore tests.

Do not restore directly over a live store in tests. If restore fails mid-way, the test must prove that the active store remains intact and staging can be cleaned up or resumed per the protocol.

## 19. Checking file handles and cleanup

Before a test ends:

- Close every `FileChannel`, `FileLock`, `DirectoryStream`, and `InputStream`.
- Shut down executors and background workers.
- Wait for child processes to terminate.
- Do not retain live memory mappings or handles if the test needs to delete files.
- Do not manually delete the temporary directory while resources remain open.

Windows often forbids deleting or renaming certain open files; Unix may allow unlinking while the handle stays valid. Tests must close resources properly rather than relying on this difference.

`@TempDir` cleans up the root automatically per JUnit's lifecycle. If you need to retain the directory after a failed test for debugging, use the cleanup mode supported by the project's JUnit version, such as `ON_SUCCESS`; document how to clean it up manually after investigation. Do not leave `NEVER` cleanup mode in normal test suites because temp storage will grow unboundedly.

## 20. Avoiding flaky tests

Avoid:

- `Thread.sleep()` to wait for writes to complete.
- Using `mtime` to determine commit order.
- Relying on specific random temp filenames.
- Depending on test execution order within a class.
- Depending on data from a previous run.
- Depending on SSD or CI runner speed.
- Reading a file before the writer closes/forces if the protocol does not allow it.

Prefer:

- `Clock.fixed()` or a controllable clock.
- `CountDownLatch`, `CyclicBarrier`, and bounded timeouts.
- Explicit sequence numbers and revisions.
- Checksums and byte comparisons.
- Failpoints at specific boundaries.
- Assertions on invariants rather than unstable implementation details.

If a test generates random records, print the seed on failure so it is reproducible. Keep datasets small while covering boundaries such as 0, 1, max record length, offsets near EOF, and sequence wrap/overflow if the format has limits.

## 21. Running tests across multiple filesystems

JUnit's temporary directory usually resides on the runner's default filesystem. That may differ from the production filesystem in:

- `ATOMIC_MOVE` support.
- Lock behavior.
- Case sensitivity.
- Path separators and reserved names.
- Permission semantics.
- File attribute support.
- Directory force.
- Rename/delete while files are open.
- Network latency and cache coherence.

Split tests into two groups:

| Group | Purpose | Environment |
|---|---|---|
| Unit/contract | Verify logic, format, state transitions, retries | Local temp directory |
| Filesystem integration | Verify atomic move, lock, force, permissions, rename | Production-like filesystem |

Do not skip contract tests merely because a particular filesystem lacks a feature. If a feature is a mandatory requirement of the storage engine, the production environment must provide it or the implementation must have another verified protocol.

## 22. Invariant-driven test matrix

| Invariant | Test setup | Primary assertion |
|---|---|---|
| Committed bytes are immutable | Write then reopen | Bytes/digests match |
| Uncommitted records are not exposed | Fail before publish | Reader sees only the old generation |
| Truncated tail is detected | Truncate journal at multiple offsets | Recovery identifies incomplete tail |
| Corruption is never ignored | Flip byte/checksum | Integrity error is reported |
| Index is recoverable | Delete index in temp root | Rebuild produces identical lookup results |
| Two writers do not corrupt records | Barrier-synchronized writers | No lost or duplicated sequences |
| Lock is released after crash | Child process holds lock then halts | Another process acquires lock within timeout |
| Reader never sees partial file | Publish while reader opens snapshot | Reader observes a consistent generation |
| Backup restore is consistent | Restore into staging | Manifest/checksum/revision match |
| Cleanup never escapes root | Symlink/path-traversal fixture | Files outside root remain intact |
| Tests are independent | Run in parallel and reversed order | Results remain unchanged |

Each row in the matrix should map to one or more behavior-named tests, such as `keepsPreviousGenerationWhenPublishFails` or `rebuildsIndexAfterCorruptIndex`. Test names should describe the invariant, not merely the method invoked.

## 23. A sample test suite per scenario

The example below shows how to separate three scenarios. Each method receives a `@TempDir`, so each scenario gets an independent root:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class IsolatedFileScenariosTest {
    @Test
    void createsNewRecord(@TempDir Path scenarioDir) throws IOException {
        Path file = scenarioDir.resolve("record.bin");
        byte[] expected = {10, 20, 30};

        Files.write(
            file,
            expected,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE);

        assertArrayEquals(expected, Files.readAllBytes(file));
    }

    @Test
    void doesNotCreateFileWhenParentIsMissing(@TempDir Path scenarioDir)
            throws IOException {
        Path file = scenarioDir.resolve("missing/record.bin");

        assertFalse(Files.exists(file));
        assertThrows(IOException.class, () -> {
            try (OutputStream ignored = Files.newOutputStream(
                    file, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)) {
                // If the open unexpectedly succeeds, close it before the assertion fails.
            }
        });
        assertFalse(Files.exists(file));
    }

    @Test
    void createsOnlyInsideItsOwnRoot(@TempDir Path scenarioDir)
            throws IOException {
        Path file = scenarioDir.resolve("owned/record.bin");
        Files.createDirectory(file.getParent());
        Files.write(file, new byte[] {1}, StandardOpenOption.CREATE_NEW);

        assertTrue(file.normalize().startsWith(scenarioDir.normalize()));
        assertTrue(Files.exists(file));
    }
}
~~~

When applying this to a project, replace direct NIO calls with the production API to test the store's actual contract, while keeping `@TempDir` as the root passed into the store's constructor/configuration.

## 24. Verifying test isolation with parallel execution

Run the suite in parallel mode to uncover shared file paths and fixtures with global mutable state. Also run test classes in randomized or different orders if your build tool supports it. An independent test must pass:

- When run alone.
- When run as part of its class.
- When run across the full suite.
- When run in parallel.
- After a prior failed run that left logs behind.

Do not use `ResourceLock` to mask every file conflict. If two tests have no business reason to share a resource, fix the fixture so they get separate roots. Use resource locks only when intentionally testing a genuinely global resource, such as a system property configuration.

## 25. Testing file volume and file counts

Cleanup tests may create thousands of files or segments. Verify:

- Workers process in batches and do not retain all pathnames on the heap.
- Directory scans can resume after transient errors.
- One undeletable file does not lose the checkpoint for other files.
- Retries do not create unbounded temp files.
- Tests clean up the root after all handles are closed.

Do not create millions of files in unit tests. Use small tests to verify logic, then run separate stress/integration tests at near-production scale. Cap timeouts and storage sizes in stress tests to avoid filling CI disks.

## 26. Reporting on test failure

When a test fails, the output should make reproduction straightforward:

- Scenario name and failpoint.
- Temp root or instructions on how to retain the temp root on failure.
- OS, Java version, and filesystem/provider.
- Relevant sequence/offset/record ID.
- Expected and actual state.
- Problematic checksum or byte range.
- Process exit code and child process logs if applicable.
- Seed if random data generation was used.

Never print full sensitive payloads. Printing digests, byte offsets, and a few masked leading/trailing bytes is usually sufficient for investigation.

## 27. Checklist for each test case

- Does the test receive its own `@TempDir Path`?
- Do all files created by the test reside under that root?
- Does the test construct its own fixtures without relying on other tests?
- Are all file handles, streams, locks, and executors closed?
- Does the test verify exact bytes/digests or record state?
- Does the test reopen the store when proving durability/recovery?
- Are failpoints placed at well-defined boundaries?
- Do assertions verify invariants after failure?
- Are timeouts set on threads/processes to prevent hanging CI?
- Does the test run reliably in parallel and under reordered execution?
- Does the test distinguish process crash from OS/power-loss tests?

## Conclusion

A dedicated temporary directory per test case is the foundation of reliable file persistence testing. Use `@TempDir` to isolate data, staging, journal, index, lock, and backup paths; build self-contained fixtures for each scenario; and close resources and reopen the store before concluding that data is durable. Test with bytes, checksums, failpoints, and post-crash invariants; use child processes for process crashes, barriers/latches for concurrency, and filesystem integration tests for atomic move/lock/force. A unit test cannot prove a machine will survive power loss, and CI's temp filesystem does not represent every production filesystem. Clearly separate test tiers, run suites in parallel, and capture enough evidence to reproduce failures. When each scenario owns its own root and deterministic initial state, tests remain independent, repeatable, and pinpoint the exact failure modes the storage engine must handle.
