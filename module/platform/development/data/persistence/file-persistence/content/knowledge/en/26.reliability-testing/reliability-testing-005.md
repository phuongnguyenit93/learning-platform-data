# Simulating Partial Reads/Writes and Failures at Every Operation Boundary

Durable storage must handle situations where I/O operations do not complete as expected: a read returns only a few bytes, a write persists only part of a record, a file is truncated mid-payload, `force` throws an `IOException`, an atomic move fails, or the process terminates after data is written but before the caller receives an ACK. If tests only cover cases where every operation succeeds, the most dangerous file-persistence bugs go undetected.

Reliability testing must simulate realistic I/O outcomes and inject faults at every boundary of the protocol. After each fault, verify the data on disk, the journal/manifest, the status returned to the caller, and recovery behavior. The goal is to prove that the store always remains in a valid state or stops safely with an investigable error.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, these tests apply to `Path`/`Files`, `FileChannel`, record framing, append-only logs, atomic replace, `force`, inter-process locks, backups, and crash recovery. This lesson guides you through building repeatable fault injection, testing partial reads/writes, and verifying invariants at every stopping point.

## 1. Why simulate incomplete I/O?

A single I/O call does not mean the entire request was processed:

- A read may return fewer bytes than the remaining capacity of the buffer.
- A write may consume only part of the buffer.
- A read may return EOF mid-header or mid-payload.
- A write may throw `IOException` after some bytes have already been written.
- `force` may fail even though part of the data has reached storage.
- A move may fail, or the filesystem may not support atomic move.
- A process may die after commit but before ACK.

These outcomes expose false assumptions such as "a single write always writes everything," "`IOException` means zero bytes were written," or "if `force` fails, the transaction definitely did not commit."

## 2. Distinguishing returned errors from crashes

| Scenario | Process still running? | Can run cleanup? | Recovery needed? |
|---|---:|---:|---:|
| Read/write returns short | Yes | Yes | Depends on protocol |
| Caught `IOException` | Yes | Possibly | Usually yes if write state is uncertain |
| `force` throws `IOException` | Yes | Possibly | Yes; outcome may be unknown |
| Runtime exception before write | Yes | Possibly | Depends on point of occurrence |
| Process killed | No | Not guaranteed | Yes |
| JVM crash | No | Not guaranteed | Yes |
| Power loss | No | No | Yes |

A test throwing `IOException` inside the same process does not fully simulate a process crash or power loss. Multiple test layers are needed to separate logic errors, I/O errors, and process loss.

## 3. Designing records to detect incomplete writes

Records on disk should have explicit framing. For example:

~~~text
+----------------+----------------+----------------+----------------+
| length         | header         | payload        | checksum       |
+----------------+----------------+----------------+----------------+
  4 bytes          version, type    length bytes     fixed length
~~~

The header can contain the format version, record type, sequence, and transaction ID. Length must be validated before allocating buffers. The checksum covers the header and payload per format rules. In a transactional log, a commit marker determines which transactions are eligible for replay.

When a record is truncated, recovery must distinguish EOF on a clean record boundary from mid-record EOF. Even a record with a complete valid checksum is not necessarily committed if the protocol requires a separate commit marker.

## 4. Partial reads are valid behavior

Never assume a single `FileChannel.read` fills the buffer. Reads can return fewer bytes than requested. Loop until enough data is read or EOF is encountered:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.ReadableByteChannel;

static void readFully(
        ReadableByteChannel channel,
        ByteBuffer target) throws IOException {

    while (target.hasRemaining()) {
        int count = channel.read(target);
        if (count < 0) {
            throw new EOFException("Record truncated before reading fully");
        }
        if (count == 0) {
            throw new IOException("Read made no progress");
        }
    }
}
~~~

This example accepts a `ReadableByteChannel` so it works directly with `FileChannel` or test channel wrappers. It reads at the current channel position; if multiple threads read the same channel, synchronize or use separate channels. If a channel abstraction can legitimately return 0 temporarily under its contract, implement bounded retries or readiness waits instead of an infinite spin. For normal file channels, zero progress while the buffer has remaining space should be treated as an abnormal condition to test and handle explicitly.

## 5. Boundary EOF vs. mid-record EOF

When scanning a log sequentially:

- EOF before the first byte of a new record can be normal end-of-file.
- EOF after reading part of a header is a truncated header.
- EOF after the header but before reading the full payload/checksum is a truncated record.
- A record with all bytes present but a bad checksum is corruption.
- A record with a valid checksum but a missing commit marker must not be replayed if the protocol requires the marker.

The reader API should distinguish "no more records" from "last record was truncated." Never convert every `EOFException` into a clean end-of-file.

## 6. Checking length before allocating

Lengths read from files may be corrupted or intentionally forged. Never allocate directly from an unchecked length:

~~~java
import java.io.IOException;

static int checkedRecordLength(int length, int maxRecordBytes)
        throws IOException {
    if (length < 0 || length > maxRecordBytes) {
        throw new IOException("Record length out of bounds");
    }
    return length;
}
~~~

Tests should exercise negative lengths, 0 if disallowed by the format, exact limit, one byte over the limit, and `Integer.MAX_VALUE`. Verify `offset + headerLength + payloadLength` using overflow-checked arithmetic.

## 7. Partial writes are also valid behavior

`FileChannel.write` may consume only part of a buffer. Writers must continue until the buffer is empty:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static long writeFully(
        FileChannel channel,
        ByteBuffer source,
        long startPosition) throws IOException {

    long position = startPosition;
    while (source.hasRemaining()) {
        int count = channel.write(source, position);
        if (count < 0) {
            throw new IOException("Write returned negative value");
        }
        if (count == 0) {
            throw new IOException("Write made no progress");
        }
        position += count;
    }
    return position;
}
~~~

Positional writes let the caller manage offsets explicitly. If a write throws `IOException` after a partial write, the final offset may not be returned to the caller. Never guess the offset from file size and immediately append further; mark the writer as needing recovery or inspect the tail per protocol before resuming writes.

## 8. Simulating short reads and short writes

To test read/write loops, use channel wrappers that allow at most N bytes per call. For example:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.ReadableByteChannel;
import java.nio.channels.WritableByteChannel;

final class ShortWriteChannel implements WritableByteChannel {
    private final WritableByteChannel delegate;
    private final int maxBytesPerCall;

    ShortWriteChannel(WritableByteChannel delegate, int maxBytesPerCall) {
        if (maxBytesPerCall <= 0) {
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

This wrapper intentionally caps the bytes passed to the delegate. The corresponding read wrapper:

~~~java
final class ShortReadChannel implements ReadableByteChannel {
    private final ReadableByteChannel delegate;
    private final int maxBytesPerCall;

    ShortReadChannel(ReadableByteChannel delegate, int maxBytesPerCall) {
        if (maxBytesPerCall <= 0) {
            throw new IllegalArgumentException("maxBytesPerCall must be positive");
        }
        this.delegate = delegate;
        this.maxBytesPerCall = maxBytesPerCall;
    }

    @Override
    public int read(ByteBuffer target) throws IOException {
        int originalLimit = target.limit();
        int allowed = Math.min(target.remaining(), maxBytesPerCall);
        target.limit(target.position() + allowed);
        try {
            return delegate.read(target);
        } finally {
            target.limit(originalLimit);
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

In tests, set `maxBytesPerCall` to 1, 2, 3, 7, and a value larger than the buffer to verify that the code does not depend on chunk sizes.

## 9. Fault injection at operation boundaries

A storage operation typically comprises several steps:

~~~text
CREATE_TEMP
    |
WRITE_HEADER
    |
WRITE_PAYLOAD
    |
WRITE_CHECKSUM
    |
FORCE_TEMP
    |
ATOMIC_MOVE
    |
FORCE_DIRECTORY_OR_PUBLISH_METADATA
    |
ACK_CALLER
~~~

Place fault hooks before and after each step. A fault before an operation tests the system when the step has not started. A fault after an operation tests recovery when the change may have occurred but the next step has not run.

Example:

~~~java
import java.io.IOException;

enum FaultPoint {
    BEFORE_CREATE,
    AFTER_CREATE,
    AFTER_HEADER,
    MID_PAYLOAD,
    AFTER_PAYLOAD,
    AFTER_CHECKSUM,
    BEFORE_FORCE,
    AFTER_FORCE,
    BEFORE_MOVE,
    AFTER_MOVE,
    BEFORE_MANIFEST,
    AFTER_MANIFEST,
    BEFORE_ACK
}

@FunctionalInterface
interface FaultHook {
    void hit(FaultPoint point) throws IOException;
}
~~~

Production uses a no-op hook. Tests pass a deliberate hook to throw `IOException` or halt a child process at the desired point. Never scatter global test flags across production code; inject dependencies per instance so parallel tests do not interfere with each other.

## 10. Building a fault-point matrix

| Fault point | State that may exist | Expectation |
|---|---|---|
| Before `CREATE_TEMP` | No artifacts | No changes |
| After `CREATE_TEMP` | Empty temp | Recovery identifies and cleans up if transaction uncommitted |
| After `HEADER` | Header may be complete, payload missing | Do not replay record |
| Mid `PAYLOAD` | Truncated record | Tail detected, not replayed |
| After `CHECKSUM` | Frame may be complete | Still uncommitted if commit marker missing |
| Before `FORCE` | Bytes may sit in page cache | No durable ACK |
| `FORCE` throws error | Some or all bytes may have reached storage | Outcome unknown; recovery checks |
| After `FORCE` | File meets durability policy | Can proceed to publish |
| Before `MOVE` | Temp is durable, old target intact | Recovery decides to retry move or abort per commit state |
| After `MOVE` | New target may exist | Reconcile manifest/journal |
| After `MANIFEST` | Store may be published | Retry creates no duplicates |
| Before `ACK` | Commit may already be durable | Caller retry must use idempotency key |

The matrix must match the store's specific protocol. Never apply one generic expectation across all architectures because the commit point could be a log marker, a manifest replace, or a transaction coordinator.

## 11. Distinguishing failures before and after the commit point

Every write operation must define a single commit point or commit-determination rule. For example, with atomic replace:

1. Write temp.
2. Force temp.
3. Validate.
4. Atomically move onto target.
5. Sync directory metadata per platform policy.
6. ACK.

If the move is the logical commit point, crashing after the move but before the ACK leaves the caller unaware of the outcome even though the new target is already present. Retries must recognize the old operation ID and return the committed result.

If a journal commit decision is the authority, the move can be a roll-forward step after commit. Recovery must follow the journal rather than guessing solely from the presence of the target file.

## 12. Failing after a partial byte write

When a write fails mid-payload:

- Do not write a checksum or commit marker for the incomplete frame.
- Do not ACK success.
- Do not reuse a partially consumed buffer without properly resetting `position`/`limit`.
- Do not append further at a guessed offset.
- Record the operation ID and that the writer requires recovery.
- During recovery, validate framing, length, checksum, and commit markers.

For an append-only log, recovery typically stops at an invalid tail and truncates back only if the protocol confirms that tail is uncommitted, the writer has stopped, and the backup/repair policy allows it.

## 13. A failed force does not mean nothing was written

If `force` throws `IOException`, the application cannot conclude that all bytes were lost. Storage may have persisted part or all of the data before reporting the error.

Therefore:

1. Do not ACK durable.
2. Mark the outcome as `UNKNOWN`.
3. Do not automatically re-write under a new transaction ID.
4. Close or isolate the writer if the tail is no longer trustworthy.
5. Have recovery inspect transaction IDs, sequences, checksums, and commit markers.
6. Retry with the same idempotency key to prevent duplicates if the commit actually succeeded.

`force`-failure tests must simulate both possibilities: bytes not yet durable, and bytes durable while the caller never received confirmation. Simply checking that an exception was thrown is insufficient.

## 14. Testing every truncation point of a record

For a record of length `L` bytes, build test fixtures truncating the file at each offset:

~~~text
0, 1, 2, ... L-1, L
~~~

Expectations:

- Offset 0: clean empty log if no prior records exist.
- Offset inside header: truncated header.
- Offset inside payload: truncated record.
- Offset inside checksum: incomplete checksum.
- Offset `L`: complete frame; still verify commit marker per format.

For small records, test every offset. For large records, test header boundaries, start/end of payload, checksum bytes, and fixed-seed random offsets. Recovery must produce deterministic results for identical inputs.

## 15. Corruption tests vs. truncation tests

Truncation removes the tail. Corruption alters bytes while preserving size. Test separately:

- Flip a bit in the header.
- Replace length with an out-of-bounds value.
- Flip a payload byte.
- Flip a checksum byte.
- Change the transaction ID.
- Change the sequence.
- Delete or modify a commit marker.
- Splice frames from two different transactions.
- Repeat a previously seen sequence.

Checksums catch many byte mutations, yet do not replace semantic validation. A record with a valid checksum can still violate transaction ordering or business invariants.

## 16. Testing offsets and overflow

All offset/length calculations must be checked:

~~~java
import java.io.IOException;

static long checkedEndOffset(long offset, long length)
        throws IOException {
    if (offset < 0 || length < 0) {
        throw new IOException("Negative offset/length");
    }
    try {
        return Math.addExact(offset, length);
    } catch (ArithmeticException exception) {
        throw new IOException("Offset overflow", exception);
    }
}
~~~

Test negative values, 0, `Long.MAX_VALUE`, additions right at the limit, and additions that overflow. Never cast `long` to `int` before checking bounds.

## 17. Simulating failures by byte count

A fault injector can throw after a total of N bytes have passed through a wrapper:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.WritableByteChannel;

final class FailAfterBytesChannel implements WritableByteChannel {
    private final WritableByteChannel delegate;
    private long remaining;

    FailAfterBytesChannel(WritableByteChannel delegate, long allowedBytes) {
        if (allowedBytes < 0) {
            throw new IllegalArgumentException("Negative allowedBytes");
        }
        this.delegate = delegate;
        this.remaining = allowedBytes;
    }

    @Override
    public int write(ByteBuffer source) throws IOException {
        if (remaining == 0) {
            throw new IOException("Injected write failure");
        }
        int originalLimit = source.limit();
        int allowed = (int) Math.min(source.remaining(), remaining);
        source.limit(source.position() + allowed);
        try {
            int written = delegate.write(source);
            remaining -= written;
            return written;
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

Run tests with `allowedBytes` set to `0`, `1`, `headerLength - 1`, `headerLength`, `headerLength + 1`, mid-payload, right before checksum, and full frame length. This wrapper reproduces partial writes deterministically without filling a real disk.

## 18. Simulating disk-full failures

Disk-full failures must be tested at multiple points: during temp creation, mid-payload, writing checksums, writing manifests, and writing journals. Wrappers can simulate `IOException`, though they cannot replicate all filesystem semantics.

Integration tests can use quota-limited filesystems/volumes or size-bounded disk images in an isolated environment. Never fill a development disk or a volume storing user data.

Expectations:

- Incomplete temp files are never published.
- Commit evidence is never deleted to free space.
- The writer transitions to an observable error state.
- Recovery never mistakes an `UNKNOWN` transaction for `ABORTED`.
- Once space is restored, recovery can rerun safely.

## 19. Simulating permissions and missing files

Other faults to test:

- Access denied when creating or opening a file.
- Parent directory deleted or renamed.
- Source file vanishing between scan and open.
- Target already exists when using `CREATE_NEW`.
- Symbolic link placed at a staging path.
- `AtomicMoveNotSupportedException`.
- File truncated externally by another process.
- Lock file unopenable or lock contention.

Do not assert only the exception class. Inspect store state, cleanup, logs, and retry capability after every fault.

## 20. Testing atomic replace

Atomic replace typically comprises:

~~~text
write temp -> force temp -> validate -> atomic move -> publish metadata
~~~

Inject faults before and after each step. After recovery, the target must be either the valid old version or the valid new version per protocol. Half-written target files are unacceptable.

If the provider does not support `ATOMIC_MOVE`, tests must confirm that the application reports a clear error or uses an explicitly designed fallback protocol. Never silently fall back to copy/delete while still claiming atomicity.

## 21. Testing crashes with a child process

To simulate process death, run the writer inside a child JVM with an isolated temporary data directory. The child JVM writes up to a fault point and terminates abruptly. The parent JVM launches recovery and checks the results.

A test-only hook can be used inside the child process:

~~~java
static void stopAtFaultPoint(String configuredPoint, String currentPoint) {
    if (configuredPoint.equals(currentPoint)) {
        Runtime.getRuntime().halt(91);
    }
}
~~~

Use only in isolated test processes. `halt` bypasses `finally` blocks, shutdown hooks, and cleanup—which is precisely what needs testing. The test harness must wait for the child exit code, preserve separate logs, and never run against real data directories.

Killing a process simulates process loss, not power loss or device cache loss. Testing power-loss durability requires VM/storage fault tests or an environment capable of simulating crashes at the filesystem/device layer.

## 22. Post-crash tests must verify invariants

Do not check only that the recovery process exited with code 0. Verify:

- Every acknowledged transaction survives recovery.
- No uncommitted transaction is replayed.
- No duplicate records exist by idempotency key.
- Sequences have no disallowed gaps.
- Indexes point only to valid records/offsets.
- Manifests point to published generations.
- Record checksums and framing are valid.
- Temp artifacts are cleaned up or quarantined per state.
- Locks are released when the process terminates.
- Retrying the same request ID returns a consistent outcome.

If the store cannot recover automatically, it must halt in an explicit state and preserve artifacts for investigation.

## 23. Building a repeatable test harness

A solid harness should:

1. Create a dedicated test directory per case.
2. Seed the store with deterministic data and transaction IDs.
3. Select the fault point and byte limit from test inputs.
4. Execute operations through channel wrappers or fault hooks.
5. Record exceptions, bytes read/written, and the stopping point.
6. Close or kill the process per the scenario.
7. Run recovery on the exact same fixture.
8. Verify invariants using an independent oracle.
9. Preserve fixtures/logs when a test fails.
10. Delete the test directory after collecting results.

Use fixed seeds for randomized tests so failures are reproducible. When a test fails under a new seed, print the seed and re-run that exact seed before fixing.

## 24. Property-based testing

Instead of writing only a few fixed records, generate operation sequences:

~~~text
append(A)
append(B)
replace(snapshot)
append(C)
force()
backup()
crash()
recover()
readAll()
~~~

Generators vary operation order, payload sizes, fault points, and chunk sizes. After each recovery, compare the store against a reference model that applies only committed transactions.

Key properties:

- Running recovery twice produces the same result as running it once.
- Every durable ACK persists.
- Uncommitted transactions never appear.
- Record order obeys sequence numbers.
- Bad checksums are always caught.
- Idempotent retries create no duplicates.

Bound sizes and operation counts for stable test runs; save seeds and operation traces on failure.

## 25. Model-based testing for state machines

Transactions can be modeled as a state machine:

~~~text
NEW -> WRITING -> PREPARED -> COMMIT_DECIDED -> PUBLISHED
             \-> ABORTED
~~~

Tests generate valid transitions and deliberately submit invalid transitions. For instance:

- Disallow `PUBLISHED` before `COMMIT_DECIDED` if the protocol requires it.
- Disallow `CLEANED` while a backup/reader still holds a pin.
- Disallow durable `ACK` before `force` succeeds.
- Disallow a writer from appending while recovery holds an exclusive lock.
- Disallow `ABORTED` from transitioning back to `COMMIT_DECIDED`.

After every fault, recovery must transition state back to a valid state or report `UNKNOWN`/`NEEDS_REPAIR`.

## 26. Testing concurrency and inter-process locks

Have multiple threads and multiple JVM processes access the store concurrently:

- Two writers attempting to append simultaneously.
- Recovery running while a writer holds a lock.
- Backup pinning a generation while compaction attempts to retire it.
- Two recovery processes starting concurrently.
- A writer crashing while holding a lock.
- A new process taking over once the lock is released.

Assert no interleaved records, no duplicate offsets, no manifest generation regressions, and no premature deletion of in-use artifacts. `FileLock` is advisory and semantics depend on the filesystem; test on the target filesystem rather than solely on a RAM filesystem.

## 27. Testing force and durability

`force` tests should separate three outcomes:

1. `force` returns normally: the caller may ACK per the durability contract.
2. `force` throws before data is durable: the caller does not ACK and recovery does not replay transactions lacking commit evidence.
3. `force` throws even though data/markers were already persisted: the caller still receives no ACK; retrying with the same ID must recognize that the commit occurred.

An injectable durability interface can simulate return/throw behavior, but only storage/VM tests evaluate real power-loss behavior. Document the filesystem, mount options, hardware, and provider in test reports.

## 28. Testing backup and restore

Fault injection also applies to backups:

- Crash after pinning a generation.
- Read error mid-file-copy.
- Disk full in backup staging.
- Checksum mismatch.
- Manifest missing a file.
- Crash before `COMPLETE` marker.
- Remote upload failing before commit.
- Restore missing a WAL segment.
- Encryption key unavailable.

Unverified backups must never be declared complete. Restore must execute in an isolated directory and verify records, indexes, sequences, schemas, and business invariants.

## 29. Distinguishing deterministic tests from chaos tests

| Test type | Purpose | Characteristics |
|---|---|---|
| Unit fault injection | Verify a specific error branch | Fast, deterministic |
| Integration fault test | Verify real provider/filesystem behavior | Potentially slower, environment-dependent |
| Process crash test | Verify recovery after process death | Uses child JVMs and isolated fixtures |
| Power-loss/storage test | Verify storage-layer durability | Requires VMs or specialized infrastructure |
| Chaos test | Uncover unexpected fault interactions in live systems | Does not replace deterministic tests |

Chaos testing should never be the sole means of validating a protocol. Every bug discovered must become a deterministic regression test.

## 30. Test reporting and observability

Each test run should record:

- Test ID and random seed.
- Filesystem/provider and environment configuration.
- Store format version.
- Fault point and byte count.
- Operation/transaction ID.
- Bytes read/written before failure.
- Exception class and cause.
- Recovery action taken.
- Counts of ACKed, committed, aborted, and unknown transactions.
- Checksum/invariant verification results.
- Recovery duration.

Production metrics should track partial reads/writes, `IOException`s, `force` failures, atomic move failures, recovery tail truncations, quarantine counts, lock contention, and backup verification failures. Logs must omit sensitive payloads.

## 31. Common pitfalls

| Pitfall | Consequence | Remedy |
|---|---|---|
| Assuming one read/write handles the whole buffer | Truncated records or missing bytes | Loop until buffer exhausted or EOF |
| Treating every EOF as normal termination | Silently swallows truncated records | Distinguish pre-record EOF from mid-record EOF |
| Allocating from unchecked length | OOM or overflow | Bound lengths and use checked arithmetic |
| Treating `IOException` as zero bytes written | Duplicate appends or corrupted tails | Mark outcome unknown and run recovery |
| Asserting exceptions without checking disk state | Misses on-disk corruption | Restart/recover and assert invariants |
| Treating process kill as power-loss safe | Overstates durability guarantees | Run storage/VM fault tests |
| Global mutable state in fault injection | Parallel tests pollute each other | Inject hooks per instance |
| Running recovery only once in tests | Misses lack of idempotency | Run recovery repeatedly |
| Testing only on RAM filesystems | Masks real lock/`force` semantics | Test on the target filesystem |
| ACKing before the commit point | Callers assume durability prematurely | ACK only after the durability boundary |

## 32. Implementation checklist

- [ ] Readers handle short reads and mid-record EOF.
- [ ] Writers handle partial writes via loops.
- [ ] Lengths, offsets, and additions are overflow-checked.
- [ ] Records have appropriate framing, checksums, and commit markers.
- [ ] Fault hooks exist before/after every operation boundary.
- [ ] Channel wrappers simulate short reads/writes and fail after N bytes.
- [ ] Every critical record truncation offset is tested.
- [ ] Corruption is tested separately from truncation.
- [ ] `force` failures with unknown outcomes are tested.
- [ ] Atomic move, permissions, missing files, and disk-full conditions are tested.
- [ ] Process crashes are tested via child JVMs and isolated directories.
- [ ] Process crash tests are distinguished from power-loss tests.
- [ ] Recovery is executed repeatedly and verified idempotent.
- [ ] Assertions cover ACKs, sequences, checksums, manifests, indexes, and transaction invariants.
- [ ] Seeds, fault points, and operation traces are saved on test failure.
- [ ] Integration tests run on the target filesystem/provider.

## 33. Self-check questions

1. Why can `FileChannel.read` return fewer bytes than the remaining space in the buffer?
2. How does a reader distinguish a clean EOF from a mid-record EOF?
3. Why must a writer loop while a `ByteBuffer` still has remaining data?
4. If `write` throws `IOException` after writing partially, how can the next offset be determined?
5. Why does a `force` failure create an unknown outcome?
6. What two different states do faults before and after an atomic move test?
7. Why does a process-kill test not prove power-loss durability?
8. What bugs does testing record truncation at every offset uncover?
9. How is idempotent recovery verified?
10. Why is testing on the target filesystem necessary instead of relying solely on a RAM filesystem?

Reliability testing must simulate short I/O outcomes, failures after partial bytes, and crashes at every operation boundary. Readers and writers must handle short reads/writes, EOF, and overflow explicitly; fault injection must be reproducible via seeds and byte counts. After every failure, run recovery and verify invariants over records, sequences, manifests, indexes, commits, and ACKs. Only when deterministic tests, integration tests, and restore tests all pass do you have credible evidence of how storage behaves when failures strike.
