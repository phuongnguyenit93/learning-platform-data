# Crash-Stop Testing Before and After Publication Points

A storage operation may behave properly under normal conditions yet lose data when the process terminates mid-flight. For example, an application writes a new snapshot, renames the file successfully, and then halts before updating the manifest; or the manifest is replaced, yet the process stops before returning an ACK to the caller. If tests cover only happy paths and ordinary thrown exceptions, these intermediate states are easily missed.

Crash-stop testing deliberately halts the process at critical points of a storage transaction. After restarting, the test verifies that recovery selects the right generation, never reads incomplete files, never loses committed transactions, never applies partial transactions, and can safely re-run cleanup. In Java file persistence, the points to examine typically lie around journal appends, forcing data, writing temp files, atomic moves, replacing the manifest/current pointer, and deleting old generations.

This article aims to establish a repeatable testing approach: identifying the commit point, placing intentional failpoints, executing the operation in a subprocess, halting without running shutdown hooks, restarting recovery, and asserting invariants. It also distinguishes process crashes from power loss, since those two failure classes leave different states in the page cache and filesystem.

## 1. What does crash-stop testing verify?

A crash-stop test simulates a process disappearing abruptly at a chosen point. The test denies the application any chance to execute normal shutdown logic such as flushing buffers, writing checkpoints, releasing locks in shutdown code, or completing open transactions.

A storage operation typically passes through these stages:

1. Prepare new data.
2. Write files/records into staging or a journal.
3. Force data according to the durability contract.
4. Create or update metadata referencing the data.
5. Publish the commit point so readers see the new state.
6. Return the result to the caller.
7. Clean up old files/generations once no readers use them.

Crash-stop tests halt before and after each critical boundary to answer:

- Which data is considered committed?
- After restart, do readers see the old state or the new state?
- Can a mixed state occur between old files and new metadata?
- Is an incomplete transaction replayed as committed?
- Is a committed transaction lost or applied twice?
- Do temporary/orphan files cause recovery to fail?
- Can cleanup resume safely after being interrupted mid-way?

Crash-stop testing is not limited to atomic replace. It applies to journal appends, snapshot creation, manifest publication, index swaps, multi-file generations, backup publication, and cleanup.

## 2. Distinguishing process crash, OS crash, and power loss

Not every way of stopping a process simulates the same failure model.

| Failure type | Examples | What is simulated | What is not simulated |
|---|---|---|---|
| Controlled exception | Throw `IOException` then close channel. | In-process error handling. | Abrupt process disappearance; shutdown/`close` may still run. |
| Graceful termination | Call `close`, shutdown hooks, `SIGTERM`. | Normal shutdown flow. | Abrupt loss mid-write. |
| Process crash | `Runtime.halt`, `SIGKILL`, or external process kill. | JVM skips `finally`/shutdown hooks after halt point. | Kernel and filesystem stay alive; page cache may remain intact. |
| OS/kernel crash | VM reset or kernel panic. | Process and kernel stop abruptly. | Does not necessarily simulate device power loss. |
| Power loss | Cutting power to machine/VM host in a test lab. | Loss of non-durable data in caches and devices. | Cannot be inferred from a single `Runtime.halt`. |

In Java, `Runtime.getRuntime().halt(code)` terminates the JVM immediately without running shutdown hooks. This is useful for testing process crashes. However, the OS may still flush dirty pages to disk after the JVM dies. Therefore, `halt`-based tests do not prove that `force`/rename survived power loss.

Maintain two test tiers:

- **Process-crash suite:** runs frequently in CI using subprocesses and hard halts.
- **Power-loss/durability suite:** runs on VMs, filesystems, and devices representative of production; resets VMs or test environments under controlled scenarios to verify write ordering, directory metadata, and device caches.

Never label a `Runtime.halt` test as a power-loss test. Clearly document the failure model each test actually covers.

## 3. Identify the commit point before writing tests

Crash testing makes sense only when the system defines the exact moment a change becomes committed.

For storage using immutable generations and manifests, a common flow is:

~~~text
Write new data files into temporary generation
             |
             v
Force each data file
             |
             v
Verify checksums and record metadata
             |
             v
Publish immutable generation name
             |
             v
Write temporary manifest referencing new generation
             |
             v
Force manifest
             |
             v
Atomically replace current manifest/pointer
             |
             v
Commit point published
             |
             v
ACK caller and clean up old generation later
~~~

In this protocol, the manifest/current pointer is the publication point of the read view. Before the new pointer is published, the old manifest remains the source of truth. After the new pointer is published, the new manifest must reference only complete files that have already been forced and verified.

With an append-only journal, the commit point may be a valid forced commit marker. In other protocols, it may be a root page, catalog entry, or transaction record. Never assume every system commits on rename; derive the commit point from the real storage design.

### 3.1. Distinguishing visibility from durability

Atomic rename/replace can provide atomic visibility for a directory entry per filesystem/provider semantics: readers observe either the old name or the new name, never a half-replaced name. That does not automatically guarantee the rename is durable across power loss.

Durability requires proper write ordering:

1. Write data.
2. Force data and required file metadata.
3. Publish file generation.
4. Ensure directory entry durability within platform capabilities.
5. Write and force the new manifest.
6. Publish the current pointer/manifest.
7. Ensure pointer directory metadata durability per platform capabilities.

Java NIO does not offer a portable way to sync directories across every filesystem. `FileChannel.force(true)` on a file does not necessarily sync directory entries after a rename. Determine the actual semantics of your OS, filesystem, provider, and hardware.

### 3.2. Expected outcomes around the commit point

An API presents three possible outcomes to the caller:

- **Committed:** the commit point completed per the durability contract; after restart, the transaction must be visible.
- **Not committed:** the commit point had not occurred; after restart, the transaction must not be applied.
- **Unknown to caller:** the process halted after the commit point but before returning an ACK; recovery may find the transaction committed. The caller must retry using a transaction ID/idempotency key to look up the outcome.

You cannot always guarantee the caller knows the exact outcome if the process dies between commit and ACK. What must be guaranteed is that storage recovery reaches a single deterministic outcome and retries never apply duplicate side effects.

## 4. Listing failpoints per operation

A failpoint is a test-only location where the program can halt immediately after a defined step. Failpoint names should reflect completed states, such as `AFTER_DATA_FORCE` or `AFTER_POINTER_REPLACE`.

### 4.1. Failpoints for safe replace

| Failpoint | State immediately before halting | Expected recovery result |
|---|---|---|
| `BEFORE_TEMP_CREATE` | No temp file yet. | Old generation remains current. |
| `AFTER_TEMP_CREATE` | Empty temp file created. | Old generation current; temp ignored/cleaned later. |
| `AFTER_PARTIAL_DATA_WRITE` | Temp file holds only partial payload. | Temp never referenced; recovery still uses old generation. |
| `AFTER_DATA_WRITE_BEFORE_FORCE` | Bytes written via API, not yet forced. | Temp not published; old generation remains valid. |
| `AFTER_DATA_FORCE` | Temp file forced. | Old generation still current; temp can be verified and resumed or cleaned. |
| `AFTER_DATA_RENAME` | Data file has final immutable name. | If manifest unpublished, old generation current; new file is a valid orphan for resume or cleanup. |
| `AFTER_DATA_DIRECTORY_SYNC` | Data generation directory entry synced per platform. | Old generation still current; new data file name durable but unreferenced. |
| `AFTER_MANIFEST_WRITE` | Temp manifest written, not yet forced. | Old manifest current. |
| `AFTER_MANIFEST_FORCE` | Temp manifest forced, not yet published. | Old manifest current; new manifest not yet active. |
| `BEFORE_POINTER_REPLACE` | About to replace current pointer. | Old manifest current. |
| `AFTER_POINTER_REPLACE` | New pointer replaced in current namespace. | Process-crash recovery uses new manifest; power-loss outcome depends on directory durability. |
| `AFTER_DIRECTORY_SYNC` | Directory metadata synced per test platform. | New manifest must survive under the tested failure model. |
| `AFTER_COMMIT_BEFORE_ACK` | Commit completed, caller has no ACK yet. | Recovery observes new state; retrying transaction ID does not re-apply. |
| `DURING_OLD_GENERATION_CLEANUP` | Some old files deleted. | New generation stays current; cleanup can re-run. |

### 4.2. Failpoints for journal append

- Before the first record.
- After the header but before the payload.
- After the payload but before the checksum/footer.
- After the complete record but before the commit marker.
- After the commit marker but before `force`.
- After `force` but before ACK.
- After rotating segments but before updating the manifest.
- After updating the manifest but before cleaning up old segments.

### 4.3. Failpoints for multi-file transactions

If an operation publishes multiple files:

- After forcing the first file.
- After forcing the second file.
- After creating the index.
- After writing a temp manifest referencing all files.
- After forcing the manifest.
- After switching the current pointer.
- After opening the new reader generation.
- While deleting old source files.

Crucially, place failpoints around state-transition boundaries rather than scattering them randomly after arbitrary lines of code.

## 5. Invariants to verify after restart

Do not verify only that the process restarts cleanly. Define observable invariants.

### 5.1. Atomicity invariant

After recovery, the read view must be one of the defined valid states: the entire old generation or the entire new generation. A new manifest must never point to a missing file, an invalid checksum, or half of a transaction.

### 5.2. Durability invariant

If the API acknowledged commit before the process stopped, the data must be present after recovery per the durability contract. If the process died before the commit point, the data must not appear as a committed transaction.

### 5.3. No partial transactions

Multi-record transactions must appear all-or-nothing. If a journal contains three records plus a commit marker and crashes before the marker, recovery must not apply the first two records as independent transactions unless the format defines them as separate operations.

### 5.4. No duplicate effects

Running recovery multiple times must yield the same result. Retrying the same transaction ID must never increment a balance twice, append duplicate events, or create two current generations.

### 5.5. Referential integrity

Every path in the current manifest must exist and point to a verified file. Index offsets must belong to their corresponding segment/generation. The manifest must never point to temp paths or deleted files.

### 5.6. Cleanup safety

Cleanup must never delete files still referenced by the current manifest, reader leases, backup catalogs, or valid restore points. If a crash happens mid-cleanup, the next run must resume without harming the new generation.

## 6. Building a subprocess test harness

In-JVM tests struggle to simulate sudden process death because the test runner stays alive, `finally` blocks may close channels, and static state persists. A proper harness runs the writer in a child process:

1. The parent creates a temporary storage root and writes a valid initial generation.
2. The parent launches a child JVM with a specific operation and failpoint.
3. The child executes the real operation.
4. Upon reaching the failpoint, the child calls `Runtime.halt(exitCode)`.
5. The parent asserts the expected exit code.
6. The parent runs recovery in a fresh process.
7. The parent reads the read view and verifies invariants.
8. The parent can run recovery a second time to verify idempotency.

Use a dedicated storage root per test so prior tests cannot pollute results. Child and parent share no Java objects; they communicate solely via disk files and exit codes.

### 6.1. Test-only failpoints

Never allow external requests to trigger a production process halt. Failpoints must be enabled exclusively in test harnesses, such as via a child process command-line argument under a test profile.

~~~java
final class CrashPoint {
    private final String selected;

    CrashPoint(String selected) {
        this.selected = selected;
    }

    void hit(String name) {
        if (name.equals(selected)) {
            Runtime.getRuntime().halt(86);
        }
    }
}
~~~

Exit code 86 is a test convention. If the process exits with that code, the parent knows the child halted at the failpoint. Never use a shutdown hook to write a marker after `halt`, since the entire point is bypassing shutdown hooks.

### 6.2. Placing failpoints in storage code

Condensed example of a generation publication workflow:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishGeneration(Path root,
                              byte[] encodedData,
                              byte[] encodedManifest,
                              CrashPoint crash) throws IOException {
    Path tempData = root.resolve("generation-12.data.tmp");
    Path finalData = root.resolve("generation-12.data");
    Path tempManifest = root.resolve("current.manifest.tmp");
    Path currentManifest = root.resolve("current.manifest");

    crash.hit("BEFORE_TEMP_CREATE");
    try (FileChannel channel = FileChannel.open(
            tempData,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        crash.hit("AFTER_TEMP_CREATE");

        ByteBuffer source = ByteBuffer.wrap(encodedData);
        int half = source.remaining() / 2;
        int oldLimit = source.limit();
        source.limit(source.position() + half);
        while (source.hasRemaining()) {
            channel.write(source);
        }
        crash.hit("AFTER_PARTIAL_DATA_WRITE");

        source.limit(oldLimit);
        while (source.hasRemaining()) {
            channel.write(source);
        }
        crash.hit("AFTER_DATA_WRITE_BEFORE_FORCE");
        channel.force(true);
    }
    crash.hit("AFTER_DATA_FORCE");

    Files.move(tempData, finalData, StandardCopyOption.ATOMIC_MOVE);
    crash.hit("AFTER_DATA_RENAME");
    syncDirectoryIfSupported(root);
    crash.hit("AFTER_DATA_DIRECTORY_SYNC");

    try (FileChannel channel = FileChannel.open(
            tempManifest,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer manifest = ByteBuffer.wrap(encodedManifest);
        while (manifest.hasRemaining()) {
            channel.write(manifest);
        }
        crash.hit("AFTER_MANIFEST_WRITE");
        channel.force(true);
    }
    crash.hit("AFTER_MANIFEST_FORCE");
    crash.hit("BEFORE_POINTER_REPLACE");

    Files.move(tempManifest, currentManifest,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
    crash.hit("AFTER_POINTER_REPLACE");

    // Directory sync after replacing the current pointer requires an OS/provider-specific implementation.
    syncDirectoryIfSupported(root);
    crash.hit("AFTER_DIRECTORY_SYNC");
    crash.hit("AFTER_COMMIT_BEFORE_ACK");
}

static void syncDirectoryIfSupported(Path directory) throws IOException {
    // Pseudocode hook: implement and test per platform/provider.
    // Java NIO does not guarantee opening/forcing directories on every system.
}
~~~

This is an illustrative failpoint skeleton, not a complete storage engine. In production code, the manifest must contain the checksum and identity of `finalData`, and that file must be verified prior to pointer replacement. Generation names must be unique or generated from monotonically increasing IDs/UUIDs. Replacing the current manifest must be serialized by a writer lock. `ATOMIC_MOVE` requires the same filesystem and provider support; behavior when the target already exists must be verified on the real provider. Leaving `syncDirectoryIfSupported` empty does not constitute forcing the directory.

One important detail: the example intentionally writes half the buffer and halts to create an incomplete temp file. Recovery must never treat `.tmp` files as the current generation. `finalData` is referenced only after completion, forcing, and verification.

### 6.3. Parent test launching the child JVM

~~~java
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

static int runCrashChild(Path storageRoot, String failpoint)
        throws Exception {
    String javaExecutable = Path.of(
            System.getProperty("java.home"), "bin",
            isWindows() ? "java.exe" : "java").toString();

    Process process = new ProcessBuilder(
            javaExecutable,
            "-cp", System.getProperty("java.class.path"),
            "example.CrashWriterMain",
            storageRoot.toAbsolutePath().toString(),
            failpoint)
            .redirectOutput(storageRoot.resolve("child.log").toFile())
            .redirectErrorStream(true)
            .start();

    boolean exited = process.waitFor(30, TimeUnit.SECONDS);
    if (!exited) {
        process.destroyForcibly();
        throw new AssertionError("Crash child timed out");
    }
    return process.exitValue();
}

static boolean isWindows() {
    return System.getProperty("os.name")
            .toLowerCase(java.util.Locale.ROOT).contains("win");
}
~~~

The child entry point reads the root and failpoint from arguments, opens the store, and executes the operation. Redirecting stdout/stderr to `child.log` prevents the child from blocking on a full output pipe and lets the parent inspect logs after termination. In real tests, assert exit code 86 for selected failpoints and normal exit code when failpoints are disabled.

Do not use `destroyForcibly()` as the primary stopping mechanism when you can control the child via failpoints. External forcible termination from the parent is a useful supplementary test for harness or timing behavior, though it cannot guarantee the child stopped at the exact target line.

## 7. Recovery must be part of the test

A failpoint test is incomplete when the child dies. The essential next step is running the exact recovery path the application uses on restart.

### 7.1. Generation and manifest recovery

A typical recovery procedure:

1. Acquire the writer/process lock before modifying metadata.
2. Read the current pointer/manifest.
3. Verify manifest checksum, format version, and generation identity.
4. Verify that every file referenced by the manifest exists and passes checksums.
5. Select the committed read view per protocol.
6. Ignore temp files and unpublished outputs.
7. Identify orphan generations for cleanup only after confirming they are unreferenced.
8. Open readers/writers once state is consistent.

Never pick the highest-numbered generation merely because its filename is larger. A generation may have finished writing without ever being published. The current pointer/commit record is authoritative unless the protocol explicitly defines a different recovery rule.

### 7.2. Journal recovery

Journal scanners must validate:

- Magic/header and format version.
- Valid record length within bounds.
- Full payload bytes present.
- Valid checksum.
- Valid transaction boundaries.
- Valid commit marker.
- Monotonic sequence or compliance with gap/partition rules.

Incomplete tails can be truncated or skipped per format rules. If truncation is a recovery step, it also requires proper `force` ordering and crash testing mid-truncate/checkpoint-rewrite.

Never replay a record solely because its header contains a sequence number. Replay only transactions confirmed committed by the journal protocol.

### 7.3. Repeated recovery runs

Execute recovery two or three times consecutively with no new writers. The read view, current generation, and transaction counts must remain identical. Cleanup may continue removing orphan files, yet must never alter business data.

Idempotent recovery is especially vital because the process can crash during recovery itself. Tests should place failpoints inside:

- After selecting the manifest.
- After truncating a journal tail.
- After rebuilding the index.
- After publishing the recovery manifest.
- While deleting orphans.

## 8. Pre- and post-publication test matrix

For an operation upgrading generation `G10` to `G11`, the minimum matrix:

| Stop point | Current pointer before crash | Result after process restart | What to assert |
|---|---|---|---|
| Before writing temp | `G10` | `G10` | Old records intact; new records absent. |
| Mid-write of data temp | `G10` | `G10` | Temp is never read as current data. |
| After data force, before rename | `G10` | `G10` | `G11` temp may verify, yet is not current. |
| After data rename, before manifest | `G10` | `G10` | `G10` reads normally; `G11` is an unpublished orphan. |
| After data directory sync, before manifest | `G10` | `G10` | `G11` name durable, yet unreferenced by current manifest. |
| After temp manifest force | `G10` | `G10` | Temp manifest does not alter read view. |
| Right before pointer replace | `G10` | `G10` | No partial switch. |
| Right after pointer replace | `G11` | `G11` in process-crash test | `G11` has all files/checksums and is readable. |
| After directory sync, before ACK | `G11` | `G11` | Caller may not know outcome; retry creates no duplicates. |
| During `G10` cleanup | `G11` | `G11` | `G11` files untouched; `G10` cleanup can retry. |

In power-loss tests, results around rename before directory sync depend on the filesystem/provider and durability protocol. If the platform contract allows either the old or new pointer after power loss, recovery must handle both states; if the contract mandates the new state after ACK, post-ACK tests must always observe the new state. Never assert expectations stronger than the platform's actual guarantees.

### 8.1. Journal append tests

| Stop point | Expected outcome |
|---|---|
| Mid-record payload | Incomplete record ignored; transaction uncommitted. |
| After complete record, before commit marker | Transaction not replayed. |
| After commit marker, before `force` | Outcome depends on durability contract and failure model; caller may be uncertain. |
| After `force`, before ACK | Transaction must recover; retrying same ID returns original result. |
| After ACK | Transaction must survive recovery. |

### 8.2. Multi-file transaction tests

Create a transaction updating two records A and B, halting between writing A/B, after the commit marker, and after manifest publication. After recovery, accept only:

- Both A and B at the new version; or
- Both A and B at the old version.

Reject new A with old B if the API promises atomic transactions. When the design uses staging files and a manifest as the commit point, readers must see the new generation as a whole only after the pointer switch.

## 9. Verifying ACKs and retries on uncertain outcomes

A common mistake is inspecting only the process exit code to conclude whether a transaction committed. A process can die after the commit point before sending an ACK.

Use stable transaction IDs:

~~~text
Caller sends transaction tx-900
          |
          v
Storage writes and commits tx-900
          |
          v
Process halts before ACK
          |
          v
Caller retries tx-900
          |
          v
Storage finds committed tx-900
          |
          v
Return original result; do not apply twice
~~~

Tests must verify:

- The transaction ID is durably persisted alongside the commit record.
- Recovery rebuilds the lookup from transaction ID to outcome.
- Retrying returns the committed outcome or an equivalent status.
- Sequence numbers and business counters do not increment a second time.
- If the transaction did not commit, retrying can safely execute it again.

If the API lacks idempotency keys, an equivalent mechanism must allow callers to distinguish timeouts from new transactions. Never assume networks or clients always receive ACKs reliably.

## 10. How to test atomic moves and filesystems

Java NIO allows requesting `StandardCopyOption.ATOMIC_MOVE`, yet providers may reject it or exhibit distinct semantics when the target exists. Tests must run on the actual filesystem used by the application.

### 10.1. Same filesystem

Atomic moves can typically be guaranteed only within the same filesystem. Create temp files in the same directory or filesystem as the destination. If staging sits on a different volume, moves may fail with `AtomicMoveNotSupportedException` or break the protocol.

### 10.2. Replacing an existing target

When combining `ATOMIC_MOVE` with `REPLACE_EXISTING`, the Java API notes that some provider behaviors are implementation-specific. Test:

- Target does not exist.
- Target already exists.
- Process halts right before and after the move.
- Two writers race to replace.
- File is held open by a reader.
- Filesystem/provider lacks atomic move support.

Without reliable atomic replace, use an alternative protocol such as immutable manifest generations plus a checksummed pointer slot/commit record with explicit recovery rules. Never assume `Files.move` is always atomic by default.

### 10.3. Directory metadata

Renaming a file modifies directory entries. Some platforms allow opening a directory with `FileChannel` and forcing it; others reject or differ on that operation. Build a platform-specific adapter and test capabilities at startup or during deployment validation.

Process-crash tests verify namespace state only while the kernel stays alive. To test whether renames survive power loss, run tests in an environment that discards caches and verify after reboot.

## 11. Testing file locks across multiple processes

Crash-stop tests can also verify lock recovery:

1. Child A acquires a `FileLock` on the writer lock file.
2. Child A halts via `Runtime.halt`.
3. Child B attempts to acquire the lock.
4. Verify the OS released the lock after process A terminated.
5. Verify child B reads the manifest and valid writer epoch before writing.

`FileLock` is managed by the OS/provider; sentinel lock files can remain on disk after a process dies. Never delete a lock file to "release the lock." All processes must open the same stable lock path and obey the protocol.

Within the same JVM, overlapping locks throw `OverlappingFileLockException` instead of blocking as independent processes do. Therefore, multi-threaded tests require JVM locks or separate serialization; multi-process tests require real subprocesses.

For leases/fencing, also test the case where process A pauses for a long time, its lease expires, process B receives a new epoch, and A wakes up. A's writes must be rejected because of its stale fencing token. Checking only that `FileLock` auto-releases on crash is insufficient to prove lease safety.

## 12. Randomized and repeated crash testing

Once deterministic failpoints pass, add randomized tests:

- Randomly pick a failpoint within an operation.
- Randomize payload sizes and record counts.
- Randomize batch transaction counts.
- Randomize restart timing.
- Repeat recovery multiple times.
- Run readers concurrently while writers publish.

Every test needs a reproducible seed. On failure, log the seed, operation, failpoint, transaction ID, before/after generations, and manifest checksum.

Never replace the failpoint matrix with random tests. Random tests uncover unexpected interleavings; failpoint tests deliver reliable coverage of commit boundaries.

### 12.1. Crash storms

Run a sequence of operations:

1. Write a batch.
2. Pick a failpoint.
3. Halt the child.
4. Restart recovery.
5. Assert invariants.
6. Proceed to the next operation.

Repeat hundreds or thousands of times on fresh storage roots per seed or on a properly recovered root across rounds. Track disk usage to catch unbounded accumulation of orphans/temp files.

### 12.2. Reader/writer interleaving

Have a test reader open generation `G10` and hold a pin. Writer publishes `G11`. Cleanup runs while the `G10` reader remains active. Verify:

- Old reader continues reading `G10` without error.
- New reader reads `G11`.
- Cleanup does not delete `G10` files before the reader releases.
- After release, cleanup can delete `G10`.
- Crashing mid-cleanup does not affect `G11`.

## 13. Collecting diagnostic evidence from tests

When a test fails, you need to know where the process stopped and what recovery chose. Persist minimal metadata without relying on child log flushes because `Runtime.halt` may drop buffered logs.

The parent test should capture:

- Test case ID and random seed.
- Isolated storage root.
- Operation/transaction ID.
- Selected failpoint.
- Child exit code.
- Captured stdout/stderr.
- Manifest generation/checksum before the test.
- Manifest generation/checksum after recovery.
- Journal committed watermark.
- Post-recovery file inventory.
- Which invariant failed.

Do not rely on a marker file written by the child right upon reaching the failpoint as sole proof; the process might halt before the marker is forced. The `halt` exit code plus on-disk state serve as the primary evidence.

## 14. Common pitfalls

| Pitfall | Why it is insufficient | Right approach |
|---|---|---|
| Throwing `IOException` only | `finally`/`close` can still run and flush data. | Terminate child process with hard `halt`. |
| Testing in the same JVM | Static state, threads, and channels leak across boundaries. | Use subprocesses with isolated storage roots. |
| Treating `Runtime.halt` as power loss | Kernel/page cache remain active. | Separate process-crash and power-loss suites. |
| Testing only after operations finish | Misses intermediate states between steps. | Place failpoints before/after write, force, rename, and commit. |
| Asserting only file existence | Files can miss records or have bad checksums. | Verify manifest, checksums, sequences, and business invariants. |
| Picking highest-named generation | May be an unpublished output. | Follow the current pointer/commit protocol. |
| ACKing before `force` | Caller assumes durability but restart may lose data. | ACK after commit point per contract. |
| Deleting source right after pointer switch | Old readers may still use files. | Pin/lease/grace period before cleanup. |
| Testing recovery only once | Recovery itself can crash and fail idempotency. | Repeat recovery and inject crashes during recovery. |
| Not testing retries after lost ACKs | Can apply transactions twice. | Use transaction IDs/idempotency keys and replay tests. |
| Assuming `ATOMIC_MOVE` always works | Provider/filesystem may reject or differ in semantics. | Test on target platform with explicit fallback protocols. |

## 15. Crash-stop testing checklist

- [ ] Defined failure model: exception, graceful stop, process crash, or power loss.
- [ ] Defined commit point and durability contract.
- [ ] Distinguished visibility atomicity from persistence across power loss.
- [ ] Failpoints before/after data write, `force`, rename, manifest `force`, and pointer replace.
- [ ] Failpoints after data-generation directory sync and after current-pointer directory sync.
- [ ] Failpoints before/after ACK and during cleanup.
- [ ] Failpoints enabled only in test harnesses, never exposed via production endpoints.
- [ ] Child process uses `Runtime.halt` or appropriate hard-kill mechanism.
- [ ] Parent checks exit code and preserves diagnostic output.
- [ ] Recovery executes in a fresh process on the same storage root.
- [ ] Current manifest references only complete files with valid checksums.
- [ ] Journal recovery replays only committed transactions.
- [ ] Multi-record transactions are never partially applied.
- [ ] Transaction IDs support retries after lost ACKs.
- [ ] Repeated recovery yields identical results.
- [ ] Orphan/temp cleanup never deletes files referenced by manifests or backups.
- [ ] Old readers are protected while new generations publish and clean up.
- [ ] `FileLock` is tested across processes; leases include fencing if required.
- [ ] `ATOMIC_MOVE` is tested on the deployment filesystem/provider.
- [ ] Separate tests exist for directory durability/power loss when required.
- [ ] Tests log seeds, failpoints, and manifest evidence to reproduce failures.

## Conclusion

Crash-stop testing before and after publication points verifies storage protocols in states that happy-path tests never touch. Before the commit point, recovery must retain the old read view and ignore unpublished data. After the commit point, recovery must expose the complete new read view even if the caller never received an ACK. Journal scanners, manifest validation, checksums, transaction IDs, and idempotent cleanup work together to protect these invariants.

Place failpoints around write, `force`, rename, manifest/pointer replace, ACK, and cleanup; run operations in a subprocess so the JVM stops without executing shutdown hooks; then launch recovery in a fresh process and inspect real on-disk data. Finally, distinguish process crashes from OS crashes and power loss. Only testing on representative filesystems, providers, and failure models reveals the true durability guarantees a system delivers.
