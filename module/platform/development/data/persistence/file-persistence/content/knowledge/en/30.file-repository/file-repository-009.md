# Designing Fault Injection Points for Testing Write Protocols

A file write protocol is trustworthy only if the system preserves data invariants when operations are interrupted mid-way. Happy-path tests prove an application writes files when every syscall succeeds; they say nothing about what happens if a process halts halfway through a record, `force()` throws an error, an atomic rename completes before the caller sees a result, or a worker loses its lock right before publishing a manifest.

Fault injection enables repeatable testing of these boundaries. Rather than waiting for disks to fill up or pulling power in uncontrolled environments, we place named fault points at critical steps in the write protocol. Tests can instruct a fault to fire once, on the Nth invocation, after writing a specific byte count, or after an effect takes hold but before the caller observes the outcome.

In a Java file persistence module, fault points must reflect the actual protocol: `Path` and `Files` for path management, `FileChannel` for writing/forcing, record framing and checksums for detecting incomplete data, atomic replacement for file publication, journals/checkpoints for recovery, and locks for protecting writers. This article covers designing failpoints, test seams, crash scenarios, and post-restart verification criteria.

## 1. Objectives of Fault Injection

Fault injection is not just about making tests fail. Its goal is to prove that every fault at a specific boundary transitions the system into a protocol-permitted state.

For example, when replacing a configuration file:

1. The old version is valid, published data.
2. The application creates a temporary file on the same filesystem.
3. Writes new content and checks the checksum.
4. Forces the temp file per durability contract.
5. Renames the temp file to the current file.
6. Forces directory metadata if required by platform and protocol.
7. Returns ACK to the caller.

If the process halts at step 2 or 3, the old current file must remain usable. If it halts after the rename, the current file may already be the new version; recovery must determine the state without accepting a half-written file. If the rename succeeded while the API raised an error, callers must treat the outcome as uncertain and look up the operation ID instead of re-writing under a new ID.

A strong test suite must answer:

- Was the fault injected before or after the side effect?
- How many bytes were written before the failure occurred?
- Did the caller receive an exception, a timeout, or an unknown outcome?
- What state are the current file, journal, and manifest in?
- Which version does recovery select upon reopening storage?
- Do ACKed transactions survive restarts?
- Are uncommitted transactions prevented from replaying or being mistakenly published?
- Does retrying with the same operation ID create duplicates?

## 2. Define Invariants Before Placing Failpoints

Do not invent a list of failpoints first and decide afterward what tests should prove. Document the write contract and storage engine invariants upfront.

### 2.1. Invariants for Safe Replace

For temp-file-and-atomic-replace protocols, typical invariants include:

1. The current file is always a complete, parseable version with a valid checksum.
2. Before publication, readers continue observing the old version.
3. After successful publication, readers observe the new version per visibility contract.
4. No state ever exists where the current file is truncated prior to writing new content.
5. ACKs reflect the exact durability contract: accepted, written, and durably committed remain distinct.
6. Unpublished temp files are never treated as current after recovery.
7. Cleanup never deletes a version still referenced by a manifest or active reader.

### 2.2. Invariants for Append-Only Journals

For framed journals:

- Every frame includes length, version, sequence or transaction ID, and checksum per format.
- Recovery accepts only complete records meeting the commit rule.
- Truncated tails or bad checksums are never interpreted as valid records.
- Committed sequences are never reused for different contents.
- Durable ACKs are returned only after the protocol's force/commit point.
- Retries with the same transaction ID never apply the transaction twice.
- A new writer must complete recovery and acquire storage ownership before accepting writes.

If the format uses separate commit markers, specify the exact force order between record data and commit markers. If frames carry commit status directly and are forced as a unit, tests must mirror that model accurately.

### 2.3. Invariants for Manifests and Multi-File Commits

When a transaction publishes multiple files:

- Manifests reference only files that have been written and verified.
- Newly created unpublished files may be treated as orphans and cleaned up after recovery.
- Old manifests remain valid if publishing the new manifest has not finished.
- Input files are never deleted before the new manifest commits and all reader/backup pins clear.
- Checkpoints never advance past the durable data watermark.

### 2.4. ACKs Are a Critical Boundary

Tests must distinguish at least three outcomes:

| Outcome | Meaning |
|---|---|
| `NOT_ACCEPTED` | Request never entered the storage queue/protocol; caller can safely resend as a new request. |
| `OUTCOME_UNKNOWN` | Request was accepted or side effects may have occurred, yet the caller cannot confirm commit. |
| `COMMITTED` | Storage reached the commit/durability point promised by the API. |

Never convert every `IOException` into `NOT_ACCEPTED`. Exceptions after atomic move or after `force` can occur when side effects already finished. In such cases, stable operation IDs and status lookups are essential.

## 3. How Fault Injection Differs from Mocking the Filesystem

Mocks help exercise logic branches, yet mocking the entire filesystem easily misses real provider behavior: short writes, file locking, renames, caching, quotas, and forcing.

| Testing Approach | Strengths | Limitations |
|---|---|---|
| Pure unit tests | Fast; verifies parsers, state transitions, and error mapping. | Does not simulate real filesystem semantics. |
| Mocked FileOps | Controls errors on every individual call. | Can diverge from real provider behavior. |
| Boundary fault injector | Runs mostly real code, injecting faults at exact points. | Requires clean seams and keeping production unaffected. |
| Filesystem test environment | Exercises real quotas, permissions, mounts, and locking. | Slower; depends on OS/runner. |
| Process crash tests | Tests restart/recovery after abrupt JVM termination. | Does not equal power loss or lost device caches. |
| Power-loss/block-device tests | Verifies low-level durability. | Requires dedicated VMs/hardware/testbeds. |

Combine layers. Fault injectors control failure locations; real filesystems validate provider behavior; subprocess crash tests verify recovery across process boundaries.

## 4. Placing Seams at Protocol Boundaries

Avoid scattering `if (testMode)` checks throughout the storage engine. Define a small seam invoked by the protocol at critical points. In normal operation, the seam is a no-op.

### 4.1. Use Named Enums Instead of Numbers

Failpoint names should convey both operation and timing:

~~~java
enum FaultPoint {
    BEFORE_TEMP_CREATE,
    AFTER_TEMP_CREATE,
    BEFORE_DATA_WRITE,
    AFTER_DATA_WRITE,
    BEFORE_FILE_FORCE,
    AFTER_FILE_FORCE,
    BEFORE_ATOMIC_MOVE,
    AFTER_ATOMIC_MOVE,
    BEFORE_DIRECTORY_FORCE,
    AFTER_DIRECTORY_FORCE,
    BEFORE_JOURNAL_APPEND,
    AFTER_JOURNAL_APPEND,
    BEFORE_JOURNAL_FORCE,
    AFTER_JOURNAL_FORCE,
    BEFORE_COMMIT_MARKER,
    AFTER_COMMIT_MARKER,
    BEFORE_MANIFEST_PUBLISH,
    AFTER_MANIFEST_PUBLISH,
    BEFORE_CHECKPOINT_PUBLISH,
    AFTER_CHECKPOINT_PUBLISH,
    BEFORE_ACK,
    AFTER_ACK,
    BEFORE_LOCK_ACQUIRE,
    AFTER_LOCK_ACQUIRE,
    BEFORE_LOCK_RELEASE,
    AFTER_LOCK_RELEASE
}
~~~

Omit points whose steps do not exist in a given protocol. For example, a simple safe replace has no journal commit marker; tests should exercise only failpoints relevant to the actual code path.

### 4.2. Context Helps Tests Target Specific Calls

Passing only an enum is sometimes insufficient. A storage engine may write multiple files in one transaction or call `force()` multiple times. Context can carry:

- Operation ID or transaction ID.
- Logical file role such as `TEMP_DATA`, `JOURNAL`, `MANIFEST`.
- Sequence number.
- Stage/batch ID.
- Bytes written so far in the current operation.
- Number of times the failpoint has been hit in the test.

Never pass payloads or secrets inside context. Avoid using transaction IDs, paths, or filenames as metric labels; they belong in controlled test logs.

### 4.3. No-Op Interface in Production

Minimal seam:

~~~java
import java.io.IOException;

record FaultContext(
        String operationId,
        String fileRole,
        long sequence,
        long bytesCompleted) {}

@FunctionalInterface
interface FaultInjector {
    void hit(FaultPoint point, FaultContext context) throws IOException;

    static FaultInjector none() {
        return (point, context) -> { };
    }
}
~~~

The storage engine receives `FaultInjector` via constructor:

~~~java
final class FileRepository {
    private final FaultInjector faults;

    FileRepository(FaultInjector faults) {
        this.faults = faults;
    }
}
~~~

In production wiring, pass `FaultInjector.none()`. In tests, inject scenario-specific implementations. Never use a mutable global singleton, as parallel tests would contaminate each other's fault plans.

### 4.4. Prevent Test Hooks from Becoming Operational Vulnerabilities

Fault injection must be locked down to test environments:

- Enable only via constructor/package-private test wiring or dedicated test profiles.
- Production configurations must never accept arbitrary failpoint names from requests or public environment variables.
- Never expose HTTP endpoints letting external users trigger halts, exceptions, or disk fills.
- Never run `HALT_PROCESS` inside the test runner's own process.
- Clearly log test ID and fault plan, never payloads.
- On production startup, verify the fault injector is a no-op if required by architecture.

A fault injector is a testing tool, not a runtime storage control API.

## 5. Choosing Fault Semantics: Before or After the Side Effect?

Each fault point must specify whether the side effect has already occurred. These two cases test distinct branches.

| Position | Side Effect | Test Purpose |
|---|---|---|
| `BEFORE_TEMP_CREATE` | Temp file not yet created. | No new artifact exists. |
| `AFTER_TEMP_CREATE` | Temp file exists. | Cleanup/recovery must recognize orphan temp. |
| `BEFORE_DATA_WRITE` | Current chunk not yet written. | Verifies chunk has not started. |
| `AFTER_DATA_WRITE` | Chunk written to channel/page cache. | Partial unforced data may exist. |
| `BEFORE_FILE_FORCE` | Force not yet called. | Data is not confirmed durable. |
| `AFTER_FILE_FORCE` | Force returned success. | Caller/process may not have published result. |
| `BEFORE_ATOMIC_MOVE` | Current not yet replaced. | Old version must stay intact. |
| `AFTER_ATOMIC_MOVE` | Rename occurred. | Caller may see an exception even though current is now the new version. |
| `BEFORE_MANIFEST_PUBLISH` | New manifest not yet published. | New data files may be orphans. |
| `AFTER_MANIFEST_PUBLISH` | New manifest replaced old one. | Recovery must read the new manifest or matching commit state. |
| `BEFORE_ACK` | Commit completed per protocol, ACK not sent. | Verifies retry/lookup by operation ID. |
| `AFTER_ACK` | Caller may have received ACK. | Process crash must never lose ACKed data. |

Include both `BEFORE_*` and `AFTER_*` for critical side effects. Injecting errors only before calls misses bugs where operations succeed yet the returned outcome is lost.

## 6. Fault Points for Safe Replace

A typical safe replace progresses through:

~~~text
OLD_CURRENT
    |
    v
CREATE_TEMP
    |
    v
WRITE_TEMP
    |
    v
VERIFY_TEMP
    |
    v
FORCE_TEMP
    |
    v
ATOMIC_MOVE_TO_CURRENT
    |
    v
FORCE_PARENT_DIRECTORY (when supported/required)
    |
    v
ACK
~~~

### 6.1. Safe Replace Failpoint Table

| Failpoint | Fault Simulated | Post-Restart Assertion |
|---|---|---|
| `BEFORE_TEMP_CREATE` | Temp creation fails. | Old current remains valid. |
| `AFTER_TEMP_CREATE` | Crash after creating temp. | Old current valid; temp classified as orphan by recovery. |
| `AFTER_DATA_WRITE` at byte N | Partial write to temp file. | Old current unchanged; partial temp never published. |
| `BEFORE_FILE_FORCE` | Force not called. | No durable ACK; old current valid. |
| `AFTER_FILE_FORCE` | Force succeeded, process halted before publish. | Old current remains valid; temp verified and cleaned up or resumed per policy. |
| `BEFORE_ATOMIC_MOVE` | Rename did not happen. | Old current still exists. |
| `AFTER_ATOMIC_MOVE` | Rename happened, caller sees error/crash. | Current must be either complete old or complete new version per contract; never half-written. |
| `BEFORE_DIRECTORY_FORCE` | Rename finished, directory metadata unforced. | Verify recoverability per filesystem contract; do not claim portable guarantees. |
| `AFTER_DIRECTORY_FORCE` | Directory force returned. | New version retained per chosen durability contract. |
| `BEFORE_ACK` | Commit finished, ACK not sent. | Operation ID lookup returns committed state. |
| `AFTER_ACK` | ACK handed to transport/caller boundary. | On connection drop, same ID lookup returns committed; ACKed writes never lose data. |

### 6.2. Instrumenting Operations in Exact Order

Condensed example showing seams at boundaries. `forceParentDirectory` is separated because directory channel/force support varies by provider and OS.

~~~java
Path temp = null;
boolean published = false;
try {
    faults.hit(FaultPoint.BEFORE_TEMP_CREATE, context);
    temp = Files.createTempFile(parent, ".data-", ".tmp");
    faults.hit(FaultPoint.AFTER_TEMP_CREATE, context);

    try (FileChannel channel = FileChannel.open(
            temp, StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        writeFullyWithFaults(channel, payload, faults, context);
        verifyTempFile(temp, expectedChecksum);

        faults.hit(FaultPoint.BEFORE_FILE_FORCE, context);
        channel.force(true);
        faults.hit(FaultPoint.AFTER_FILE_FORCE, context);
    }

    faults.hit(FaultPoint.BEFORE_ATOMIC_MOVE, context);
    Files.move(
            temp,
            current,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
    published = true;
    faults.hit(FaultPoint.AFTER_ATOMIC_MOVE, context);

    faults.hit(FaultPoint.BEFORE_DIRECTORY_FORCE, context);
    forceParentDirectory(parent);
    faults.hit(FaultPoint.AFTER_DIRECTORY_FORCE, context);

    faults.hit(FaultPoint.BEFORE_ACK, context);
    acknowledgeCommitted(operationId);
    faults.hit(FaultPoint.AFTER_ACK, context);
} finally {
    if (!published && temp != null) {
        Files.deleteIfExists(temp);
    }
}
~~~

This structure is illustrative, not a complete portable implementation. `ATOMIC_MOVE` when the target exists can have provider-specific behavior; the Java specification permits implementation-specific behavior in that scenario. If the protocol requires replacing an existing `current`, test the exact `ATOMIC_MOVE`/`REPLACE_EXISTING` combination on the target filesystem. `forceParentDirectory` also needs a platform-specific implementation.

Crucially, `AFTER_ATOMIC_MOVE` runs after the side effect. If the injector throws an `IOException` there, the method fails while `current` may already hold the new version. Never clean up temp as if the move had not occurred; `published` and recovery state must reflect that the operation crossed the publish boundary.

Distinguish `THROW_IO` from `CRASH_PROCESS` at `AFTER_TEMP_CREATE` or `AFTER_FILE_FORCE`: a normal exception runs through `finally`, so this illustrative code deletes the unpublished temp file; a process halt skips `finally`, leaving the temp file for recovery to classify. Tests exercising orphan temp handling must use a subprocess crash or explicitly trigger cleanup failure rather than merely throwing an `IOException` after creation.

### 6.3. Assert Old-or-New, Not a Single Fixed Outcome for Every Crash Point

At crash points prior to rename, expect old `current`. After rename, expect new `current` if the filesystem/recovery contract guarantees rename committed; at directory metadata boundaries, the outcome depends on the selected durability guarantee.

Key assertions:

- `current` parses completely.
- `current` checksum passes.
- `current` matches one of the allowed generations: old or new.
- `current` never contains a prefix of the new file joined to a suffix of the old file.
- Manifest/`current` pointers never reference deleted temp files.
- Recovery never promotes a temp file merely because it exists.

## 7. Fault Points for Append-Only Journals

Journals typically write framed records. A frame includes header, payload, and checksum; the protocol may add a commit marker or dedicated commit record.

~~~text
FRAME HEADER
    |
    v
PAYLOAD BYTES
    |
    v
CHECKSUM / TRAILER
    |
    v
COMMIT RULE
    |
    v
FORCE
    |
    v
ACK
~~~

Place failpoints at each boundary:

| Position | Scenario | Expectation |
|---|---|---|
| Before header | No bytes of the new record exist. | Recovery sees no transaction. |
| After partial header | Header truncated. | Recovery stops at incomplete tail. |
| After header, before payload | Frame lacks payload. | Record not replayed. |
| Mid-payload | Partial record. | Checksum/length detects incomplete tail. |
| After payload, before checksum | Incomplete frame. | Not committed. |
| After checksum, before commit marker | Record parses but lacks commit per protocol. | Recovery does not apply transaction. |
| After commit marker, before force | Marker written but not confirmed durable. | Crash tests verify recovery per durability contract. |
| After force, before ACK | Durable transaction, lost ACK. | Lookup/retry with same ID does not duplicate. |
| After ACK | Caller received outcome. | Transaction must persist across restarts. |

If a journal uses checksums to detect torn tails, tests must truncate across every structural region: header, length, payload, checksum, and marker. Truncating only at the end of payloads misses parser bugs when length fields are corrupted.

### 7.1. Partial Writes Must Use Deterministic Byte Counts

`FileChannel.write()` does not guarantee draining the buffer in one call. Production code must loop until the buffer drains. Tests should wrap the channel or writer seam to cap bytes written per call and throw at predetermined offsets.

A test wrapper can:

- Allow at most 3 bytes per `write` call to force the production loop through short writes.
- Throw `IOException` after N total bytes.
- Record the exact last byte offset before failure.
- Optionally return `0` a bounded number of times to verify loops do not busy-spin.

Never use `Thread.sleep()` to simulate partial writes. Byte offsets are deterministic and reproducible.

### 7.2. Do Not Confuse Post-Force Exceptions with Force Failures

These two tests cover distinct scenarios:

- `BEFORE_JOURNAL_FORCE`: `force` was never invoked; durability is unconfirmed.
- `AFTER_JOURNAL_FORCE`: `force` returned success, yet a fault occurred before the caller received the ACK.

Testing only exceptions thrown by `force()` misses scenarios where the transaction became durable while the ACK was lost.

## 8. Fault Types to Support

A single failpoint can trigger multiple actions. Never hardcode a one-to-one mapping between a failpoint and a single exception type.

| Action | Simulation | Used to Verify |
|---|---|---|
| `THROW_IO` | Throws `IOException` before/after operation. | Error mapping and cleanup. |
| `PARTIAL_WRITE` | Writes N bytes then fails. | Torn records and write loops. |
| `SHORT_WRITE` | Writes fewer bytes than buffered per call. | Handling `ByteBuffer.hasRemaining()`. |
| `ZERO_PROGRESS` | Returns `0` a finite number of times. | Avoiding infinite busy loops and hangs. |
| `TRUNCATE` | Cuts file at a specific offset. | Journal recovery and checksums. |
| `CORRUPT_BYTE` | Flips a byte at a specific position. | Checksums and integrity checks. |
| `DELAY` | Pauses controllably at boundary. | Timeouts, cancellation, and concurrency. |
| `CRASH_PROCESS` | Halts child JVM immediately. | Post-crash recovery. |
| `BARRIER` | Blocks two threads at a specific point. | Race conditions and lock ownership. |
| `RESOURCE_EXHAUSTION` | Exhausts test space/inodes/quotas. | `ENOSPC` and cleanup. |

### 8.1. Exceptions Can Occur Before or After Side Effects

A synthetic `IOException` does not automatically mirror hardware failures. Document whether it occurs before the syscall or after the syscall took effect. For example:

- `BEFORE_ATOMIC_MOVE` throws: target has not been replaced.
- `AFTER_ATOMIC_MOVE` throws: target may already have been replaced.
- `BEFORE_FILE_FORCE` throws: `force` has not been called.
- `AFTER_FILE_FORCE` throws: `force` returned success.

Name fault points after boundaries so tests never guess side-effect state.

### 8.2. Simulating `ENOSPC` and Quotas

A wrapper throwing `IOException("No space left")` exercises error paths but does not reproduce full filesystem exhaustion behavior. Real failures can happen:

- While creating a file.
- Mid-way through a large write.
- While writing metadata or extending a directory.
- During `force`/`flush`.
- During atomic rename or manifest publication.
- While creating cleanup/recovery files.

For realistic environment tests, use size-limited test volumes, dedicated test quotas, or loopback filesystems in isolated CI jobs. Never fill disks on developer workstations or shared runners.

### 8.3. Delays and Timeouts

Delays belong at named boundaries controlled by latches/barriers when tests need synchronization. Avoid long arbitrary sleeps that make tests flaky.

Tests should verify:

- Callers time out while writers may finish.
- Timeouts are not misinterpreted as rollbacks.
- Shutdown never releases locks while the writer still runs.
- Retries create no duplicates.
- Thread interruptions never leave futures hanging forever.

### 8.4. Process Crashes

`Runtime.getRuntime().halt(exitCode)` in a child JVM simulates an abrupt process exit without running shutdown hooks. Invoke it only inside a test-harness-managed subprocess; never call it inside the main test runner or production.

Process crashes leave the OS and storage stack running. They do not simulate power loss, controller battery failures, or storage server disconnects. Power-loss durability requires dedicated VM/hardware/block-device fault tests.

## 9. Building a Deterministic Fault Injector

Tests must reproduce the same failure across reruns. A fault plan should specify:

- Target failpoint.
- Action.
- Occurrence count.
- Target operation ID or file role.
- Byte offset for partial write/truncate/corrupt.
- Required delays or barriers.
- One-shot vs. repeating behavior.

### 9.1. Scripted Injector Example

The following injector throws only at the exact designated occurrence:

~~~java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

final class ThrowOnceAt implements FaultInjector {
    private final FaultPoint target;
    private final int targetOccurrence;
    private final AtomicInteger seen = new AtomicInteger();
    private final String operationId;

    ThrowOnceAt(
            FaultPoint target,
            int targetOccurrence,
            String operationId) {
        if (targetOccurrence < 1) {
            throw new IllegalArgumentException("occurrence must be positive");
        }
        this.target = target;
        this.targetOccurrence = targetOccurrence;
        this.operationId = operationId;
    }

    @Override
    public void hit(FaultPoint point, FaultContext context)
            throws IOException {
        if (point != target) {
            return;
        }
        if (!operationId.equals(context.operationId())) {
            return;
        }

        int occurrence = seen.incrementAndGet();
        if (occurrence == targetOccurrence) {
            throw new IOException(
                    "Injected failure at " + point
                    + " occurrence " + occurrence);
        }
    }
}
~~~

`AtomicInteger` counts safely when multiple threads invoke the injector. However, when concurrent operations run, occurrence counts vary with scheduling. For full determinism, filter by `operationId` and synchronize ordering with barriers, or instantiate separate injectors per operation.

### 9.2. Testing Short Writes with a Channel Wrapper

Wrap `WritableByteChannel` to cap bytes per write call:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.WritableByteChannel;

final class ShortWriteChannel implements WritableByteChannel {
    private final WritableByteChannel delegate;
    private final int maxBytesPerCall;

    ShortWriteChannel(WritableByteChannel delegate, int maxBytesPerCall) {
        if (maxBytesPerCall < 1) {
            throw new IllegalArgumentException("maxBytesPerCall must be positive");
        }
        this.delegate = delegate;
        this.maxBytesPerCall = maxBytesPerCall;
    }

    @Override
    public int write(ByteBuffer source) throws IOException {
        int originalLimit = source.limit();
        int allowed = Math.min(source.remaining(), maxBytesPerCall);
        source.limit(source.position() + allowed);
        try {
            return delegate.write(source);
        } finally {
            source.limit(originalLimit);
        }
    }

    @Override
    public boolean isOpen() {
        return delegate.isOpen();
    }

    @Override
    public void close() throws IOException {
        delegate.close();
    }
}
~~~

This wrapper induces short writes without throwing errors on its own. Compose it with another wrapper that throws `IOException` after N total bytes written. Tests verify the production loop calls `write` repeatedly until the buffer empties and the resulting file checksum passes.

Never leave `ByteBuffer.limit()` permanently modified by a test wrapper. Always restore the original limit inside `finally`, even if the delegate throws.

In the safe replace snippet earlier, `finally` cleanup is kept concise for illustration. Real implementations must preserve the primary exception and attach temp-deletion errors as suppressed exceptions; otherwise, cleanup errors mask the original write/force/rename failure. If cleanup fails, record the temp path so recovery or operations can handle it per policy.

## 10. Subprocess Crash Testing

Crash tests need a child process executing the real storage implementation. The parent process:

1. Creates an isolated test directory.
2. Writes a valid initial generation.
3. Launches a child JVM with `operationId` and failpoint flags.
4. Child executes the write protocol and halts at the chosen point.
5. Parent asserts the expected exit code.
6. Opens storage with a fresh instance and runs recovery.
7. Reads files/manifests/journals and verifies invariants.

Never reuse the same repository instance after a simulated crash because it retains in-memory state. Recovery tests must open a fresh instance—preferably a fresh process—to eliminate static state and leftover buffers.

### 10.1. Subprocesses Need Explicit Failpoint Arguments

A child JVM might accept test arguments such as:

~~~text
--storage-root=<temporary-directory>
--operation-id=test-op-17
--fault-point=AFTER_ATOMIC_MOVE
--fault-action=HALT_PROCESS
--exit-code=73
~~~

This argument parser must exist strictly in the test launcher/profile. Never include it in production entrypoints or configurations.

### 10.2. Parent Processes Must Not Only Wait for Exit Codes

The exit code proves the process stopped, not that storage is valid. Post-restart checks must verify:

- Manifest parses and checksum passes.
- All files referenced by the manifest exist and validate.
- Journal scans stop cleanly at incomplete tails.
- Last committed sequence matches the protocol.
- Uncommitted transactions do not replay.
- Transactions ACKed before the crash remain present.
- Transactions committed with lost ACKs are retrievable by operation ID.
- Orphan temp files are retained or cleaned up per recovery policy.

### 10.3. Why Is `Runtime.halt()` Not a Power-Loss Test?

`halt()` stops the JVM without running shutdown hooks, yet the kernel can still flush dirty page caches afterward. Passing a `halt()` test does not prove the hardware survived power loss. Distinguish:

| Test Type | What Stops | What May Continue |
|---|---|---|
| Exception injection | One operation/code branch. | JVM and OS. |
| Thread interruption | One thread requested to stop. | JVM, other threads, and OS. |
| `Runtime.halt()` | JVM process. | Kernel, page cache, and storage device. |
| VM hard reset / power cut | Guest VM or virtual machine. | Hypervisor/backend depending on simulation. |
| Storage fault tests | Device/server/link. | Remaining layers depending on testbed. |

Test reports must state the exact fault model tested; never label a process halt a power-loss test.

## 11. Fault Injection for Concurrency and Locks

Many bugs appear only when two writers or a reader and writer meet at a boundary. Never use `sleep` to try provoking races; use `CountDownLatch`, `CyclicBarrier`, or signaled test hooks.

Sample scenario:

1. Writer A acquires the lock.
2. A writes the temp file and pauses at `AFTER_FILE_FORCE`.
3. Writer B attempts to acquire the same lock.
4. Test asserts B cannot begin publishing.
5. A finishes the atomic move, forces metadata, and releases the lock.
6. B proceeds only after acquiring valid ownership.

Additional scenarios:

- A crashes while holding the lock; B acquires it after OS release and runs recovery before writing.
- Lock acquisition returns `null`; service refuses to accept writes.
- Overlapping locks within the same JVM; exceptions are handled properly.
- Lease/fencing token expires while an old writer resumes; storage rejects the stale epoch.
- Reader opens old manifest while writer publishes a new one; reader still reads its pinned generation intact.

### 11.1. Placing Barriers at Meaningful Moments

A test can pause a writer right after writing and forcing temp:

~~~java
CountDownLatch tempForced = new CountDownLatch(1);
CountDownLatch allowPublish = new CountDownLatch(1);

FaultInjector injector = (point, context) -> {
    if (point == FaultPoint.AFTER_FILE_FORCE
            && "writer-A".equals(context.operationId())) {
        tempForced.countDown();
        try {
            if (!allowPublish.await(5, TimeUnit.SECONDS)) {
                throw new IOException("Test barrier timed out");
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException("Test barrier interrupted", interrupted);
        }
    }
};
~~~

The test controls ordering deterministically via latches rather than scheduler timing. Barrier timeouts must be finite so tests never hang indefinitely.

## 12. Fault Matrix Across the Entire Write Protocol

A test matrix reveals uncovered boundaries. Adjust step names to match your repository's real protocol.

| Stage | Fault Point | Observable State | What Must Be Verified |
|---|---|---|---|
| Admission | Before enqueue | Request not accepted | `NOT_ACCEPTED`; zero side effects. |
| Temp creation | After create | Temp exists | Old current intact; orphan recognized. |
| Write | After N bytes | Partial temp | Checksum/length fails; never published. |
| Verify | Before/after checksum | New content unpublished | Bad checksums rejected. |
| File force | Before/after force | Data unforced/forced | ACK obeys exact durability rule. |
| Rename | Before/after atomic move | Old or new current | Old-or-new, never partial. |
| Directory metadata | Before/after directory force | Rename visibility/durability | Matches filesystem contract. |
| Journal | Mid-header/payload/trailer | Incomplete tail | Recovery halts cleanly; no replay. |
| Commit marker | Before/after marker | Commit absent/present | Only valid transactions apply. |
| Manifest | Before/after publish | Old/new generation | Manifest never points to missing files. |
| Checkpoint | Before/after publish | Old/new watermark | Never exceeds last durable sequence. |
| ACK | Before/after ACK | Caller unsure/confirmed | Retries/lookups create no duplicates. |
| Cleanup | Before/after delete | Orphans left behind | Never deletes referenced files. |
| Lock | Before/after acquire/release | Ownership shifts | Two writers never publish concurrently. |
| Shutdown | Mid-drain/force/close | Pending work in flight | Recovery classifies transactions cleanly. |

### 12.1. Minimum Test Combinations

For every critical boundary, run at least:

- Synchronous fault before side effect.
- Fault after side effect but before ACK.
- Process crash directly at the boundary.
- Restart/recovery following the fault.
- Retry with the same operation ID.

Not every combination needs to run on every boundary on each CI commit. Partition into a fast suite (unit/in-process), integration suite (real filesystem), and scheduled crash suite (dedicated subprocesses/mounts).

## 13. Verifying Recovery After Faults

Fault injection has value only when tests inspect post-fault state. Never stop at asserting that a method threw `IOException`.

A recovery test should:

1. Initialize fixtures with known generation/sequence.
2. Execute an operation with a fault plan.
3. Capture caller result: `NOT_ACCEPTED`, `OUTCOME_UNKNOWN`, or `COMMITTED`.
4. Close or crash the process per action.
5. Open a fresh repository instance and run recovery.
6. Read all relevant manifests/journals/files.
7. Compare actual state against allowed state-machine states.
8. Retry or query the operation ID and verify idempotency.

### 13.1. Use an Independent Oracle

Expected state should be computed from test fixtures and operation logs rather than reading back through the same production code under test to validate itself. Keep a small in-memory model in the test tracking:

- Last ACKed sequence.
- Committed operation IDs.
- Expected content per key.
- Permitted generations after each crash point.

Post-recovery, read bytes/records directly or run an independent verifier against the model. Sharing the same parser and helpers in both implementation and assertions lets a shared bug produce false passes.

### 13.2. Verify Absent Data as Well

Alongside verifying committed data, verify invalid data does not appear:

- Uncommitted records never appear in queries.
- Temp files are never treated as current.
- Manifests never reference missing files.
- Retried transactions produce no duplicates.
- Uncommitted sequences never pass checkpoints.
- Files failing checksums are never returned as valid data.

Negative assertions routinely catch recovery bugs missed by happy-path assertions.

## 14. Seeds, Schedules, and Reproducibility

Randomized fault injection can uncover unexpected interleavings, yet every run must log enough metadata to replay deterministically.

Save test artifacts:

- Test case ID and build/version.
- Random generator seed.
- Ordered list of failpoints.
- Operation IDs and file roles.
- Byte offsets or occurrence numbers.
- Relative fault timing by monotonic clock.
- Subprocess exit codes.
- Recovery outcomes and invariant failures.

When a random seed triggers a bug, convert it into a named deterministic regression test. Never leave a flaky random test as your sole evidence.

### 14.1. Never Rely on Arbitrary Thread Ordering as an Oracle

For concurrency tests, log ordered events such as lock acquired, barrier reached, publish started, and lock released. Use latches to enforce desired interleavings. In multi-round stress tests, record seeds and iteration numbers for replayability.

### 14.2. Bound Test Timeouts

Every barrier, subprocess wait, and cleanup must have a finite deadline. On timeout:

- Log the last failpoint hit.
- Capture thread dumps if supported by the framework.
- Collect exit codes or confirm process liveness.
- Clean up subprocesses and test directories per policy.
- Fail with full context instead of hanging forever.

## 15. Organizing Test Suites by Layer

A sustainable test suite gives fast feedback daily and deep coverage in specialized runs.

| Suite | Scope | Cadence |
|---|---|---|
| Unit | Parsers, checksums, state machines, error mapping. | Every build. |
| In-process fault | Named failpoints, partial-write wrappers, cleanup. | Every build. |
| Local filesystem integration | Temp/create/force/move/delete/lock. | Every build on primary OS. |
| Multi-process | Lock ownership, crashes, recovery, retries. | CI or nightly. |
| Environment matrix | Windows/Linux, real filesystems/mounts, quotas/ACLs. | Per release or storage-class change. |
| Power-loss/storage fault | VM resets, block-device/network faults. | Periodic lab runs before major releases. |

Never run disk-filling tests or remount root filesystems read-only on shared runners. Tests impacting host environments must run inside isolated VMs/volume sandboxes.

## 16. Ensuring Tests Cannot Corrupt Real Data

Fault injection deliberately breaks state mid-transaction. Isolate execution strictly:

- Each test uses its own temporary directory.
- Never read production paths from shared environment variables.
- Assert canonical test roots lie inside allowed workspace/sandbox bounds.
- Use dedicated volumes/containers for `ENOSPC` and permission tests.
- Never share lock files or markers with running applications.
- Clean up test artifacts after capturing necessary logs.
- Never let crash actions hit parent processes.

For tests running on staging persistent volumes, provision isolated namespaces or PVCs with cleanup jobs. Never reuse directories belonging to developers or other staging workloads.

## 17. Mistakes in Fault Injector Design

| Mistake | Consequence | Proper Practice |
|---|---|---|
| Injecting faults randomly on every line | Hard to reproduce; hard to tie to invariants. | Choose named protocol boundaries. |
| Throwing faults only before syscalls | Misses completed side effects with lost responses. | Support both `BEFORE` and `AFTER` points. |
| Using a single global injector | Parallel tests pollute each other's fault plans. | Inject via constructor/isolated context. |
| Asserting only the exception | Unknown post-fault storage state. | Restart/recover and assert invariants. |
| Replacing all filesystem tests with mocks | Misses real provider behavior. | Pair seams with real filesystems. |
| Using `sleep()` to trigger races | Flaky tests sensitive to scheduler timing. | Use latches/barriers with timeouts. |
| Calling `Runtime.halt()` in test runner | Kills entire test suite. | Crash subprocesses only. |
| Calling process halt a power-loss test | Overstates durability evidence. | Separate process-crash and power-loss tests. |
| Simulating `ENOSPC` solely via exceptions | Fails to test real quotas/inodes. | Test bounded volumes/quotas in sandboxes. |
| Enabling failpoints via public production APIs | Allows remote storage corruption. | Default no-op; test-only wiring. |
| Unconditionally deleting temp on any failure | May delete recovery artifacts or mask root errors. | Clean up by ownership/state; preserve primary error. |
| Asserting only committed bytes | Misses replayed uncommitted records. | Include negative assertions. |

## 18. Fault Injection Design Checklist

- [ ] Write protocol invariants are codified as concrete assertions.
- [ ] Every failpoint has a name indicating operation and boundary.
- [ ] Context includes required operation ID, file role, and sequence.
- [ ] Faults can fire both before and after side effects.
- [ ] Writes can be capped by byte offset and forced into short writes.
- [ ] Force errors, rename errors, cleanup errors, and delays can be simulated.
- [ ] Crash actions operate strictly inside subprocesses.
- [ ] Fault plans are one-shot and deterministic by occurrence.
- [ ] Parallel tests never share mutable global injectors.
- [ ] Production defaults to a no-op injector.
- [ ] Safe replace tests old-or-new, never partial.
- [ ] Journal tests truncate header, payload, checksum, and commit marker.
- [ ] Manifest/checkpoint tests cover before and after publication.
- [ ] ACK-loss tests verify lookup/retry with identical operation ID.
- [ ] Lock tests use independent subprocesses for inter-process verification.
- [ ] Recovery tests instantiate a fresh repository instance.
- [ ] Tests verify both required present data and forbidden absent data.
- [ ] Real filesystem/quota/permission tests run inside sandboxes.
- [ ] Test artifacts capture seed, failpoint, byte offset, and exit code.
- [ ] Timeouts, cleanups, and subprocess lifecycles are bounded.
- [ ] Process crashes and power-loss tests are reported separately.

## Conclusion

Designing fault injection points starts with the write protocol and data invariants. Place named failpoints at boundaries for temp creation, byte writes, forcing, atomic moves, manifest/checkpoint publication, journal commits, ACKs, and locks. Each point must clarify whether the side effect occurred so tests verify both pre-operation errors and post-operation lost results.

Pair deterministic code injectors with real filesystems, subprocess crashes, and isolated environment tests covering quotas, permissions, and mounts. After every fault, open a fresh repository, run recovery, and verify data state, manifests, sequences, ACKs, and idempotency. `Runtime.halt()` proves recovery from process crashes only; it does not prove survival across power loss. A fault test earns its keep when it is reproducible, strictly sandboxed, and proves the storage engine upholds its contract under failure.
