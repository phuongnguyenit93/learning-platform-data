# Testing Multi-Thread and Multi-Process Concurrency

A file store may work cleanly when only one thread writes data, yet corrupt itself when multiple requests update the same record simultaneously, when two JVMs open the same data directory, or when cleanup runs concurrently with backups. Common failures include lost updates, mutual overwrites, reading half-written data, locks failing across processes, and deadlocks causing tasks to hang indefinitely.

Concurrency testing must prove that concurrent operations preserve data invariants. Testing multiple threads inside a single JVM verifies coordination only within that process; it does not prove inter-process locking works. To test multiple processes, launch independent JVMs accessing the same test data directory while following the locking protocol.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable data storage using Java `Path`, `Files`, record formats, and directory organization. Learners practice atomic writes, `fsync`, inter-process locks, integrity controls, crash recovery, backups, and testing to protect data when applications fail. Examples use Java 11 or later.

## Objectives

After this lesson, you can:

- Distinguish race conditions between threads from race conditions between processes.
- Identify invariants to preserve when multiple actors read/write files concurrently.
- Produce controlled interleavings using latches and barriers.
- Test lost updates and read-modify-write transactions.
- Combine JVM locks with `FileLock` to protect both threads and processes.
- Launch child JVMs to test real inter-process locking.
- Verify readers never observe half-written files while writers publish new generations.
- Test append, positional I/O, manifests, and multi-file generations.
- Test timeouts, deadlocks, cancellations, and post-crash lock release.
- Distinguish deterministic tests, stress tests, and fault injection.
- Execute tests on filesystems/providers matching deployment environments.

## 1. Why test concurrency?

When multiple threads or processes access the same file store, execution order varies across runs. A bug triggered only when two operations overlap within a narrow window often never surfaces in sequential unit tests.

Consider a counter stored in a file:

~~~text
Initial value = 10

Thread A: read 10
Thread B: read 10
Thread A: write 11
Thread B: write 11

Expected after two increments: 12
Actual: 11
~~~

Each individual read and write succeeds. The bug lies in the read-modify-write transaction: both actors read the same stale value and write updates based on it. Calling `Files.writeString` or using `FileChannel` does not automatically make the overall transaction atomic.

Concurrency tests must observe business-level outcomes, not merely check that APIs throw no exceptions.

## 2. Distinguishing thread concurrency from process concurrency

| Scope | Actors | Coordination typically required | How to test |
|---|---|---|---|
| Within one JVM | Multiple threads | `synchronized`, `Lock`, semaphores, concurrent collections | Executors, latches, barriers, futures. |
| Across multiple JVMs | Multiple processes on same host | File locks, lock services, or inter-process protocols | `ProcessBuilder` launching child JVMs. |
| Across multiple hosts | Multiple machines accessing storage | Distributed locks/leases or supported storage protocols | Integration tests on real network environments. |

`synchronized` and `ReentrantLock` coordinate threads only within one JVM. They do not stop another JVM from writing to the same file.

`FileLock` is managed by the OS/provider and can coordinate processes sharing storage if the filesystem supports the required semantics. Whether locks are advisory or mandatory depends on the OS and filesystem. Regardless of whether the OS enforces locks mandatorily, every writer, recovery worker, backup worker, and maintenance tool must obey the same protocol.

Never conclude from a two-thread test that two JVMs running concurrently are safe. Those are two separate test layers.

## 3. Identify invariants before writing tests

An invariant is a condition that must always hold regardless of execution order. Without defined invariants, concurrency tests easily run many tasks without detecting corrupted data.

Examples:

| Data type | Invariant to verify |
|---|---|
| Counter | Final value equals initial value plus total successful increments. |
| Append-only log | Every committed record appears exactly once, with valid sequence and checksum. |
| Snapshot | Readers observe only a complete generation. |
| Index and data | Index generation matches the data file's generation. |
| `CURRENT` manifest | Pointer references only a published and verified generation. |
| Cleanup | Never delete files still referenced by `CURRENT`, manifests, leases, or backup dependencies. |
| Backup | Every file in the manifest is present with expected size and checksum. |
| Lock | At most one actor holds an exclusive critical section at a time. |

A good test can assert several invariants together, yet each assertion should pinpoint the class of failure it catches.

## 4. Classifying race conditions in file stores

### Lost update

Two actors read the same old value and overwrite each other's updates.

### Torn or partial write

A reader observes a truncated file before the writer finishes writing the new contents.

### Stale read

A reader keeps using an old channel or generation after the path has been published to a new generation.

### Check-then-act race

Cleanup checks that a file is unreferenced, a writer adds a reference immediately afterward, and cleanup deletes the file anyway.

### Duplicate append

Two processes concurrently write records or sequences without clear ID allocation and commit mechanisms.

### Split lock

Two processes believe they are locking the same resource yet lock two distinct file objects, commonly caused by deleting and recreating lock files or using path aliases.

### Deadlock or starvation

Actors acquire locks in conflicting orders, wait on each other, or one actor is perpetually delayed.

## 5. Designing repeatable tests

Do not rely on running a test repeatedly hoping the OS scheduler creates the right race. Control ordering at critical points:

- `CountDownLatch`: wait for one or more actors to reach a checkpoint.
- `CyclicBarrier`: force multiple actors to converge at a point before proceeding.
- `Phaser`: coordinate multi-phase interactions in complex tests.
- `Future.get(timeout, unit)`: enforce time bounds and propagate worker exceptions.
- Marker files or pipes: coordinate independent processes.

A deterministic test can force two threads to read the same old value before either writes. This reproduces a lost update under the exact interleaving under test.

Avoid `Thread.sleep()` to assume Thread A finished a step before Thread B. Sleeping merely alters race probability and ties tests to machine speed. Express synchronization conditions with latches and barriers.

## 6. Example: deterministically reproducing a lost update

The snippet below uses two latches to guarantee both workers read the same value before writing. The two writes are serialized so the outcome does not depend on overlapping truncate/write calls:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

void demonstrateLostUpdate(Path counterFile) throws Exception {
    Files.writeString(counterFile, "0", StandardCharsets.UTF_8);

    CountDownLatch bothRead = new CountDownLatch(2);
    CountDownLatch firstWriteDone = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    try {
        Future<?> first = pool.submit(() -> {
            int value = Integer.parseInt(
                    Files.readString(counterFile, StandardCharsets.UTF_8).trim());
            bothRead.countDown();
            if (!bothRead.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Second worker did not reach read checkpoint");
            }
            writeCounter(counterFile, value + 1);
            firstWriteDone.countDown();
            return null;
        });

        Future<?> second = pool.submit(() -> {
            int value = Integer.parseInt(
                    Files.readString(counterFile, StandardCharsets.UTF_8).trim());
            bothRead.countDown();
            if (!bothRead.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("First worker did not reach read checkpoint");
            }
            if (!firstWriteDone.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("First write did not finish");
            }
            writeCounter(counterFile, value + 1);
            return null;
        });

        first.get(10, TimeUnit.SECONDS);
        second.get(10, TimeUnit.SECONDS);
    } finally {
        pool.shutdownNow();
        if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Lost-update test workers did not stop");
        }
    }

    int actual = Integer.parseInt(
            Files.readString(counterFile, StandardCharsets.UTF_8).trim());
    if (actual != 1) {
        throw new AssertionError("Expected lost update result 1, got " + actual);
    }
}

void writeCounter(Path path, int value) throws Exception {
    Files.writeString(path, Integer.toString(value), StandardCharsets.UTF_8,
            StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING);
}
~~~

Both workers read `0`. The first worker writes `1`; then the second worker also writes `1` from its previously read value. The test demonstrates that both individual operations succeeded while the overall transaction was unprotected.

This test illustrates a race condition, not a production counter implementation. Writing directly with `TRUNCATE_EXISTING` can also leave an empty file if the process crashes between truncate and write.

## 7. Protecting read-modify-write transactions

When an operation consists of reading, computing, and writing, the lock must span all three steps:

~~~text
Acquire lock
    |
    v
Read current value
    |
    v
Calculate new value
    |
    v
Write and force
    |
    v
Release lock
~~~

Locking only the write step is insufficient. If two actors read before either acquires the write lock, both can still compute updates from the same stale value.

Across multiple files, the critical section must span the protocol updating all related files, or use immutable generations and a single commit pointer to publish the result.

## 8. Combining in-JVM locks with FileLock

`FileLock` does not replace thread locks. Within the same JVM, overlapping file-lock regions can cause `tryLock()` to throw `OverlappingFileLockException` rather than waiting for the other thread to release as many expect.

A common pattern:

1. Use a `ReentrantLock` to serialize threads within the same JVM per lock path.
2. Once holding the JVM lock, open the stable lock file.
3. Acquire `FileLock` to coordinate with other processes.
4. Read, modify, and write data inside the critical section.
5. Close the `FileLock` and channel.
6. Release the JVM lock in `finally`.

Java 11 example:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

final class FileCounter {
    private static final ConcurrentMap<Path, ReentrantLock> JVM_LOCKS =
            new ConcurrentHashMap<>();

    private final Path lockPath;
    private final Path counterPath;
    private final ReentrantLock jvmLock;

    FileCounter(Path lockPath, Path counterPath) {
        this.lockPath = lockPath.toAbsolutePath().normalize();
        this.counterPath = counterPath.toAbsolutePath().normalize();
        this.jvmLock = JVM_LOCKS.computeIfAbsent(
                this.lockPath, ignored -> new ReentrantLock(true));
    }

    void increment() throws IOException {
        jvmLock.lock();
        try (FileChannel lockChannel = FileChannel.open(
                     lockPath, StandardOpenOption.CREATE,
                     StandardOpenOption.WRITE);
             FileLock ignored = lockChannel.lock()) {

            int current = Integer.parseInt(
                    java.nio.file.Files.readString(
                            counterPath, StandardCharsets.UTF_8).trim());
            byte[] bytes = Integer.toString(Math.addExact(current, 1))
                    .getBytes(StandardCharsets.UTF_8);

            try (FileChannel dataChannel = FileChannel.open(
                    counterPath, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    int written = dataChannel.write(buffer);
                    if (written == 0) {
                        throw new IOException("Counter write made no progress");
                    }
                }
                dataChannel.force(true);
            }
        } finally {
            jvmLock.unlock();
        }
    }
}
~~~

All instances inside one JVM share `JVM_LOCKS` keyed by normalized lock path. On systems with aliases or symbolic links, canonicalize lock paths at configuration time so all callers use the same identifier. `normalize()` handles only lexical path segments; it does not resolve filesystem aliases.

A static map works for a bounded set of lock paths. If the system dynamically creates millions of lock IDs, the registry needs a lifecycle eviction strategy to avoid unbounded memory growth.

This example overwrites the counter file directly to focus on critical-section correctness. To also protect against crashes between truncate and write, write to a temp file, force, and publish using a separately tested atomic-replace or journal protocol.

## 9. Testing multiple threads in one JVM

The test below starts multiple workers concurrently and verifies the total increment count:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

void verifyThreadConcurrency(Path testDirectory) throws Exception {
    Files.createDirectories(testDirectory);
    Path lockPath = testDirectory.resolve("counter.lock");
    Path counterPath = testDirectory.resolve("counter.txt");
    Files.writeString(counterPath, "0", StandardCharsets.UTF_8);

    int workerCount = 8;
    int iterations = 500;
    FileCounter counter = new FileCounter(lockPath, counterPath);
    ExecutorService pool = Executors.newFixedThreadPool(workerCount);
    CountDownLatch ready = new CountDownLatch(workerCount);
    CountDownLatch start = new CountDownLatch(1);
    List<Future<?>> futures = new ArrayList<>();

    try {
        for (int worker = 0; worker < workerCount; worker++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                start.await();
                for (int i = 0; i < iterations; i++) {
                    counter.increment();
                }
                return null;
            }));
        }

        if (!ready.await(10, TimeUnit.SECONDS)) {
            throw new AssertionError("Workers did not reach the start barrier");
        }
        start.countDown();

        for (Future<?> future : futures) {
            future.get(60, TimeUnit.SECONDS);
        }
    } finally {
        pool.shutdownNow();
        pool.awaitTermination(10, TimeUnit.SECONDS);
    }

    int actual = Integer.parseInt(
            Files.readString(counterPath, StandardCharsets.UTF_8).trim());
    int expected = workerCount * iterations;
    if (actual != expected) {
        throw new AssertionError(
                "Expected " + expected + " but got " + actual);
    }
}
~~~

`ready` ensures every worker is ready before starting. `start` provides a synchronized starting gun. `Future.get` propagates worker exceptions to the test and enforces a timeout to prevent hanging.

In a real test suite, give each test its own temporary directory, such as JUnit 5 `@TempDir`. Never allow parallel tests to share a counter or lock file.

## 10. Why multi-threaded tests do not prove inter-process FileLock

Threads inside one JVM share:

- Heap and static state.
- The `ReentrantLock` registry.
- Class loaders and singletons.
- A single JVM lock manager for `FileLock`.

Two independent JVMs have separate heaps and static lock registries. Only an inter-process mechanism can coordinate them.

Therefore, multi-process tests must spawn fresh Java processes rather than merely adding an `ExecutorService` or class loaders.

## 11. Testing processes with ProcessBuilder

`ProcessBuilder` can launch child JVMs using the current Java executable. Each process receives the same lock path and data path via arguments:

~~~java
Path javaExecutable() {
    String executable = System.getProperty("os.name")
            .toLowerCase().contains("win") ? "java.exe" : "java";
    return Path.of(System.getProperty("java.home"), "bin", executable);
}

Process startCounterWorker(Path lockPath, Path counterPath,
                           int iterations, Path logFile) throws IOException {
    String classPath = System.getProperty("java.class.path");
    return new ProcessBuilder(
            javaExecutable().toString(),
            "-cp", classPath,
            CounterWorker.class.getName(),
            lockPath.toString(),
            counterPath.toString(),
            Integer.toString(iterations))
            .redirectErrorStream(true)
            .redirectOutput(logFile.toFile())
            .start();
}
~~~

`CounterWorker` is a class with `public static void main` compiled alongside the test code:

~~~java
import java.nio.file.Path;

public final class CounterWorker {
    public static void main(String[] args) throws Exception {
        Path lockPath = Path.of(args[0]);
        Path counterPath = Path.of(args[1]);
        int iterations = Integer.parseInt(args[2]);

        FileCounter counter = new FileCounter(lockPath, counterPath);
        for (int i = 0; i < iterations; i++) {
            counter.increment();
        }
    }
}
~~~

The parent test initializes the counter, launches multiple processes with the same two paths, waits for all processes to exit within a timeout, checks exit codes, and asserts:

\[
final = initial + processCount \times iterations
\]

For example: 4 processes, 300 increments each, starting from 0 must result in 1200. Each child is an independent JVM, so their static `JVM_LOCKS` are not shared; `FileLock` alone coordinates across the processes.

To improve repeatability, add ready and start markers: each child writes a `ready-<id>` file and waits for `START`; the parent creates `START` only once every child is ready. Enforce deadlines when polling markers and verify child processes remain alive. Never wait in an unbounded loop.

## 12. Testing FileLock contention directly

Beyond the counter integration test, include a focused test verifying lock behavior:

1. Process A opens the lock file and acquires an exclusive lock.
2. A writes a `LOCK_HELD` marker so the parent knows the lock is held.
3. Process B opens the same lock file and calls `tryLock()`.
4. B must observe that the lock is busy (or receive the provider-appropriate outcome).
5. The parent tells A to release the lock.
6. B retries and must acquire the lock.

For two channels inside the same JVM, `tryLock()` may throw `OverlappingFileLockException` when lock regions overlap. This differs from another process holding the lock. Tests must distinguish:

- `null`: lock unavailable because it is held elsewhere per provider semantics.
- `OverlappingFileLockException`: overlapping lock detected by the JVM.
- `IOException`: file open/lock failure or provider error.

Never collapse all cases into one generic "lock failed" assertion. Exception details tell you whether JVM locking is missing or the storage provider encountered a problem.

## 13. Testing two processes updating one file

The counter test can expand into a broader integration test:

1. Create a fresh temp directory.
2. Create a stable lock file path and counter file.
3. Launch multiple independent `CounterWorker` processes.
4. Use a start marker so they begin nearly simultaneously.
5. Enforce timeouts per process and for the overall test.
6. If any process exits non-zero, read its child log for error reporting.
7. Assert the exact final counter.
8. Re-run with varying process counts and iteration counts.

Run the test with two worker variants:

- Variant with `FileLock`.
- Variant without `FileLock`.

The unlocked variant serves as a negative control. Under suitable interleaving, it can lose updates; do not require every random run to fail. To reproduce deterministically, insert a barrier between read and write in the child protocol.

## 14. Testing file lock release after process crash

A process may die while holding a lock. On typical filesystems supporting file locking, the OS releases the lock when the process/channel closes, yet file contents mid-write may remain incomplete.

Test:

1. Launch process A; let A acquire the lock and write a marker.
2. Parent confirms A is inside the critical section.
3. Parent forcibly terminates A inside the isolated test environment.
4. Launch process B and attempt to acquire the same lock.
5. B must acquire the lock once A has exited, if the provider supports those semantics.
6. Run recovery and verify data is strictly in a valid committed state.

Separate two distinct outcomes:

- Lock released: access does not stay permanently wedged.
- Data recovered: journal/manifest/atomic replace restores valid data state.

The OS releasing a lock does not automatically roll back written bytes. Never treat a file lock as a transaction or crash-recovery mechanism.

## 15. Testing atomic replace with concurrent readers and writers

A common pattern has the writer write a temp file and publish via atomic move. Tests should run multiple readers while the writer continuously replaces contents.

Test data design:

- Each payload contains a generation ID.
- Payloads have fixed lengths or checksummed structures.
- The writer creates a unique temp file in the same directory.
- The writer writes all bytes and forces the file per the durability contract.
- The writer closes the channel and moves temp onto target with `ATOMIC_MOVE`.
- Readers open the target, read all contents, and verify checksum/generation.

Invariant: every reader observes a complete payload from either the old generation or the new generation. A reader must never see a prefix from the new generation mixed with a suffix from the old generation.

Do not assume atomic move works on every provider. Tests must handle `AtomicMoveNotSupportedException` and run on the deployment filesystem. If a provider lacks support, the publish protocol must use a different mechanism with its own tests.

## 16. Testing multi-file generations

A file store may consist of data, index, and manifest files. Atomic replace per individual file does not make the multi-file group transactional.

A testable pattern:

~~~text
store/
  generations/
    gen-104/
      data.bin
      index.bin
      manifest.json
    gen-105/
      data.bin
      index.bin
      manifest.json
  CURRENT
~~~

Writer:

1. Create a new generation directory.
2. Write data and index.
3. Verify checksums and generation ID.
4. Write the manifest last.
5. Atomically publish the `CURRENT` pointer.

Reader:

1. Read `CURRENT` once.
2. Resolve the selected generation.
3. Open manifest, data, and index inside that generation.
4. Verify generation ID consistency.

Tests run multiple writers/readers and assert that a reader never mixes generation 105 data with generation 104 index. Readers must pin the generation during use so cleanup does not delete old generations prematurely.

## 17. Testing append-only logs with multiple writers

Append-only logs can corrupt if multiple writers append without explicit framing and serialization.

Invariants to verify:

- Records have valid headers/lengths.
- Sequence numbers never duplicate.
- Per-record checksums match.
- Committed records parse completely.
- Incomplete tails are detected by recovery per protocol.
- No writer's bytes interleave inside another writer's record.

Test multiple writers emitting records containing `writerId`, `sequence`, payload length, and checksum. Once all writers finish, scan the entire log and assert the record set matches expectations.

Do not check only line counts if the format permits newlines inside payloads. Use a parser respecting the format's true framing.

If relying on `FileChannel` append mode, test on the exact target provider. Never assume append operations on every filesystem guarantee atomicity for multi-byte records. Writers can be serialized via locks or funneled through a single writer thread consuming from a queue.

## 18. Testing positional I/O and overlapping write regions

`FileChannel.read(buffer, position)` and `write(buffer, position)` do not modify the shared channel position. They are useful when multiple workers operate on independent offsets.

Test:

- Partition the file into non-overlapping ranges.
- Assign each range to a worker.
- Give each worker its own `ByteBuffer`.
- Write patterns encoding worker ID and offset.
- Once complete, read back the entire file and verify every range.

Then create a negative test with two workers writing the same range. Verify that locking or data partitioning prevents conflicting updates. Positional I/O does not inherently protect two writers editing the same byte range.

Never share a single `ByteBuffer` across threads without synchronization. Mutable `ByteBuffer` instances are not thread-safe.

## 19. Testing check-then-act in cleanup

Races between writers and cleanup rarely reproduce by simply running two tasks randomly. Insert test hooks at these points:

~~~text
Cleanup                         Writer
   |                              |
   | read metadata: EXPIRED       |
   |                              | acquire lock
   |                              | add reference
   |                              | publish metadata
   | acquire lock                 |
   | re-read metadata             |
   | sees ACTIVE/reference        |
   | skip deletion                |
~~~

Tests must prove cleanup re-reads metadata after acquiring the lock. If cleanup checks only once before locking, a writer can update state in between and cleanup will delete live data.

Cases to test:

- Writer adds a reference before cleanup claims the candidate.
- Reader acquires a lease right before cleanup runs.
- A legal hold is enabled while the candidate is queued.
- A backup worker pins a generation while cleanup runs.
- Two cleanup workers claim the same candidate simultaneously.

## 20. Testing lock ordering and deadlocks

If an operation needs locks A and B, every code path must acquire locks in the same global order, such as sorting by lock ID. If Worker 1 acquires A then waits for B while Worker 2 acquires B then waits for A, both can deadlock.

Test:

1. Launch multiple workers operating on pairs of resources.
2. Induce contention at a checkpoint after acquiring the first lock.
3. Set a timeout for the overall test.
4. On timeout, capture thread dumps and process logs.
5. Verify locks are released after exceptions/cancellations.

Never simply set a timeout and report "test failed." Log actors, lock paths, wait durations, and phases for diagnosis.

## 21. Timeouts and handling hung workers

Every concurrency test should enforce deadlines:

- Wait time for workers to become ready.
- Wait time at barriers/latches.
- Wait time on futures.
- Wait time for child processes.
- Wait time for executor shutdown.

On timeout:

1. Collect logs and marker states.
2. Capture thread dumps if possible.
3. Cancel futures or shut down executors.
4. Forcibly kill hung child processes inside the test directory.
5. Preserve artifacts needed for investigation.
6. Mark the test failed; never reuse the fixture.

Never leave child processes or worker threads running after a test exits; they can mutate files in subsequent tests and trigger false failures.

## 22. Testing exceptions and cancellation inside critical sections

Inject exceptions at these points:

- After acquiring the JVM lock.
- After opening the lock channel.
- After acquiring `FileLock`.
- After reading data.
- After writing a partial payload.
- After forcing the file.
- Before publishing manifest/pointer.
- After publishing but before writing the audit completion entry.

Verify:

- `ReentrantLock` is always unlocked in `finally`.
- `FileLock` and channels are closed via try-with-resources.
- Permits/semaphores are released exactly once.
- Temporary files are retained or deleted per recovery policy.
- Commit markers never appear before valid payloads.
- Recovery can proceed after restart.

Cancellation does not automatically revert already-written bytes. Inspect disk state after cancellation rather than checking only `Future.isCancelled()`.

## 23. Testing crashes at commit points

For atomic writes or multi-file generations, build a fault-injection hook:

~~~text
write temp payload
       |
       v
force payload
       |
       v
write manifest
       |
       v
force manifest
       |
       v
publish CURRENT
       |
       v
write audit
~~~

Halt the process at each checkpoint and restart recovery. For each point, define the permitted observable states:

| Crash point | Expected outcome |
|---|---|
| Before temp payload completes | Old `CURRENT` intact; partial temp detected by recovery. |
| After payload force, before manifest | Payload unpublished; never treated as active generation. |
| After manifest, before `CURRENT` | Generation can be verified and published or quarantined per protocol. |
| After `CURRENT`, before audit | New generation stays valid; audit is reconciled. |
| During old-generation cleanup | `CURRENT` and pinned generations are preserved. |

Run a child JVM so the process can genuinely terminate. An exception thrown and caught on the same thread is not equivalent to a process crash or power loss.

## 24. Distinguishing process crash, OS crash, and power loss

Failure levels differ:

- Thread exception: process keeps running and can run cleanup.
- Process termination: OS stays running; kernel closes handles and releases locks.
- OS crash/reboot: kernel caches and filesystem state may be lost or replayed.
- Power loss/storage failure: protection depends on filesystem, controller, device, and write caches.

Tests using `destroyForcibly()` simulate mainly process termination. They do not prove durability across power loss. Verifying power-loss durability requires fault injection or a dedicated test environment capable of simulating crashes/storage faults.

Never perform power-cut testing on machines or volumes containing real data.

## 25. Testing lock file paths and lock lifecycles

Lock files must have stable names/paths used consistently by every process.

Test:

- Two processes open the exact same lock path and contend for an exclusive lock.
- Path aliases/symlinks do not accidentally create two distinct lock files.
- The lock file is not deleted and recreated while another process holds a lock.
- Closing the channel releases the lock per provider semantics.
- Process crashes do not leave locks permanently stuck.
- Every code path opens the same lock file with compatible lock ranges.

The mere existence of a lock file does not prove a lock is held. The file may remain after all processes close their channels. Never delete a lock file merely to "unlock" it.

## 26. Advisory locks and filesystems/providers

Whether `FileLock` is advisory or mandatory depends on the OS and filesystem. On systems using advisory locks, a non-conforming process that skips locking can still write to the file. Therefore, tests should include:

- A lock-respecting writer.
- An intentionally non-conforming writer to prove locks are not ACLs.
- Verification that all production code paths invoke the same coordinator.

Semantics can differ between local filesystems and network filesystems. NFS, SMB, container volumes, cloud-mounted filesystems, or custom providers must be tested individually. Never treat results from NTFS/ext4 as proof for all environments.

Also verify behavior for:

- Blocking locks.
- `tryLock()` returning `null`.
- `OverlappingFileLockException`.
- Interrupted locks or closed channels.
- Process losing storage connectivity.
- Providers lacking support for the requested lock type.

If the application runs across multiple hosts, verify that file locking operates consistently across the network filesystem. Otherwise, a distributed lock service or a different storage architecture is required.

## 27. Testing that readers never see partial data

Run one writer continuously publishing checksummed generations alongside multiple concurrent readers.

Readers should:

1. Read the pointer once.
2. Open the specified generation.
3. Read the manifest.
4. Verify generation IDs of data and index.
5. Verify checksums.
6. Record results and close resources.

Invariant: readers observe only complete generations. Never read a new pointer and combine files from an old generation by resolving paths repeatedly across mutating pointers.

If a reader fails because a generation was cleaned up prematurely, check reader leases/pins. An atomic pointer alone does not keep old generations alive while readers use them.

## 28. Testing concurrent backup and cleanup

Backups and cleanup frequently run in the background while writers remain active. Tests must verify:

- Backups pin the generation before starting to copy.
- Cleanup never deletes a generation pinned by backup.
- Writers publishing new generations never cause backups to mix two generations.
- Backup manifests record the correct generation and checksums.
- Cleanup deletes only generations past retention with zero remaining references.
- A crashed backup worker leaves identifiable staging artifacts.
- A crashed cleanup worker never deletes commit markers or tombstones.

Run multiple rounds with latch-controlled interleavings. After each round, restore the backup into a fresh directory and verify invariants; checking merely that backup files exist is insufficient.

## 29. Stress tests and their limits

Stress tests run many workers, processes, and iterations under varying schedules. They help surface rare races yet cannot prove the absence of races.

A stress test should:

- Select a reusable random seed.
- Log worker/process IDs and operation sequences.
- Gradually ramp up concurrency and iteration counts.
- Run across the supported storage/provider types.
- Enforce timeouts and test disk limits.
- Verify invariants after each phase or at the end of the run.
- Save artifacts on failure for reproduction.

On failure, log the seed, worker count, iteration count, OS, filesystem/provider, JVM version, and logs. Re-running the same seed reproduces the data-generation sequence, though the OS scheduler may still pick different interleavings.

Stress tests should supplement deterministic tests, never replace them.

## 30. Property-based and model-based testing

Property-based tests generate diverse operation sequences, such as:

- Create record.
- Update record.
- Read record.
- Replace generation.
- Append event.
- Snapshot.
- Cleanup.
- Restart/recover.

After each sequence, assert invariants such as non-decreasing sequences, valid checksums, `CURRENT` pointing to a manifested generation, and zero lost committed records.

Model-based tests can keep a simple in-memory model as an oracle. The test submits the same operations to both the model and the file store, then compares outcomes. For concurrent operations, define the valid sequential orderings (linearizable/serializable behavior) permitted for the implementation.

Tools like JCStress are useful for checking memory models and thread coordination within a JVM. They do not replace integration tests with real filesystems or multiple JVMs.

## 31. Testing operation ordering and linearizability

For APIs expected to behave atomically, record:

- Operation start time.
- Operation completion time.
- Inputs and outputs.
- Actor/thread/process ID.
- Generation or sequence before/after.

Then check whether a sequential ordering exists consistent with real-time precedence. If two operations overlap, either order may be valid; if A finishes before B starts, B must not observe an older state than A when the contract requires linearizability.

In a file store, not every API needs to be linearizable. Define the contract: can reads be eventual/stale, do appends share a global sequence, and do snapshots guarantee point-in-time consistency? Tests must follow the chosen contract.

## 32. Testing that data does not mix across writers

Construct recognizable payloads:

~~~text
generation=42
writer=process-3
sequence=108
payloadLength=4096
checksum=...
<payload bytes>
~~~

Each writer uses a distinct payload pattern, such as bytes derived from writer ID and sequence. Readers verify:

- Valid header.
- Exact payload length.
- Matching checksum.
- Writer ID/sequence within the issued set.
- Zero bytes interleaved from another payload.

Never check only file size. Two interleaved payloads can still sum to the expected size.

## 33. Path and fixture isolation

Every test must have its own:

- Temp directory.
- Lock file.
- Counter/data file.
- Backup/staging/quarantine directories if needed.
- Process logs.
- Marker files.

Never hard-code a path like `D:\temp\store-test` across an entire suite. Parallel tests can delete, overwrite, or lock each other's files.

Use `Files.createTempDirectory` or JUnit `@TempDir`. After the test, close all channels/streams before deleting the directory. On Windows, open handles can cause delete/replace failures; this also exposes resource-lifecycle bugs that must be checked.

Do not use `Files.exists` as synchronization. Marker files should signal only when the writer creates the marker after completing a defined step and the reader checks with explicit deadlines/conditions.

## 34. Verifying resource limits under rising concurrency

Increasing workers/processes can push open channel counts past system limits. Track:

- Open channels/handles.
- Active locks held and lock wait durations.
- Queue depth and permit wait times.
- Open failures.
- Processes/threads still alive after timeouts.
- Temporary files remaining after tests.
- Uncleaned generations or staging directories.

Tests must verify that concurrency limits work: once permits are exhausted, new workers wait or get rejected per policy rather than opening files unboundedly.

## 35. Testing performance under contention

Correctness tests and performance tests answer different questions. Once correctness is established, measure:

- Throughput with 1, 2, 4, 8... workers.
- P50/P95/P99 read/write latencies.
- Wait times on JVM locks and `FileLock`.
- Context switches and I/O queue depths where environment tools allow.
- Performance on a hot lock file vs. multiple independent resources.

Never use a benchmark to prove correctness. Never optimize by dropping locks if invariants demand serialized transactions.

## 36. Recommended testing matrix

| Test | Threads | JVM processes | Goal |
|---|---:|---:|---|
| Sequential baseline | 1 | 1 | Verify core logic. |
| Shared instance | N | 1 | Verify JVM locking and transactions. |
| Multiple instances | N | 1 | Verify path-keyed lock registry. |
| Independent JVMs | 1 per process | N | Verify inter-process `FileLock`. |
| Mixed workload | N | N | Reader/writer/cleanup running together. |
| Crash holder | 1 | 2+ | Lock release and recovery after process death. |
| Atomic publish | N readers + writers | 1 or N | Never read half-written payloads. |
| Backup/cleanup | N | 1 or N | Generation pinning and retention. |
| Provider matrix | N | N | Semantics on deployment filesystems. |

Run critical tests on the OS, filesystem, mount options, and JVM version closest to production. Local filesystem tests do not replace network filesystem tests if production uses NFS/SMB or a different storage provider.

## 37. Interpreting results and diagnosing failures

When a test fails, collect:

- Test name, seed, and concurrency settings.
- Operation log with sequences and actor IDs.
- Thread dumps on timeouts.
- Exit codes and output of child processes.
- File inventory, sizes, checksums, and manifests.
- Lock path, lock range, and lock hold duration.
- OS/JVM/filesystem/provider versions.
- Temporary artifacts and recovery state.

Never log sensitive payloads. Logging IDs, generations, checksums, and offsets is usually sufficient to pinpoint the broken record.

Classify failures:

- Assertion/invariant mismatch.
- Timeout/deadlock.
- `OverlappingFileLockException`.
- `AccessDeniedException` or sharing violation.
- `AsynchronousCloseException`.
- `NoSuchFileException` caused by race or cleanup.
- `Too many open files`.
- Checksum mismatch or record parse failure.

Each category requires a distinct investigation path; do not blindly retry every error identically.

## 38. Common mistakes in concurrency tests

### Running many threads without asserting invariants

Completed tasks alone do not prove data correctness. Verify final values, record sets, checksums, and generations.

### Using sleep to force ordering

Tests become flaky depending on machine speed. Use latches, barriers, and markers with timeouts.

### Using same-JVM tests to claim cross-process FileLock safety

Static state and the JVM lock manager are shared. Spawn child JVMs.

### Locking only the write step

Read-modify-write can still lose updates. Locks must cover the entire transaction.

### Deleting lock files after releasing locks

Other processes may still hold handles to the old file object. Keep lock paths stable.

### Testing only on a laptop filesystem

Network filesystem/provider semantics can differ. Test on deployment storage.

### Letting child processes run indefinitely

Suites can hang and leak orphan processes. Use timeouts, separate logs, and destroy hung processes.

### Testing only process crash and claiming power-loss safety

Process death does not simulate OS crashes or power loss. Separate fault levels.

### Replacing deterministic tests with stress tests

Races can be rare and miss a run. Control interleavings at checkpoints.

### Treating FileLock as a transaction

Locks neither roll back written bytes nor create atomic multi-file commits. Use journals, generations, and recovery protocols.

## 39. Test-suite construction workflow

1. Explicitly document invariants and concurrency contracts for each file type.
2. Separate thread-level tests from process-level tests.
3. Give every test its own temporary directory.
4. Create deterministic interleavings for lost updates and check-then-act races.
5. Test the JVM lock registry and `FileLock` separately.
6. Launch child JVMs to verify cross-process behavior.
7. Run reader/writer tests for atomic replace and multi-file generations.
8. Inject exceptions, cancellations, and process crashes at every commit checkpoint.
9. Enforce timeouts, collect logs/thread dumps, and clean up child processes.
10. Run stress/property tests with reproducible seeds.
11. Execute the provider matrix on production-like storage.
12. Measure contention/performance once correctness passes.

## Hands-on exercise

Create a file counter initialized to 0. First, write a deterministic test using `CountDownLatch` to force two threads to both read 0 before writing. Prove that the final value equals 1 despite two increments. Next, implement `FileCounter` using a shared in-JVM `ReentrantLock` and `FileLock` on a stable lock file; run 8 threads with 500 increments each and verify the result equals 4000.

Next, create a `CounterWorker` class with `main` and launch 4 child JVMs using `ProcessBuilder`. Have each process perform 300 increments on the same data file and lock file. Use ready/start markers to synchronize startup, timeouts to avoid hangs, separate logs per child, and verify the final result equals 1200. Also run a negative control omitting `FileLock` and observe lost updates when interleavings occur.

Finally, write a reader/writer test for atomic generation publication: the writer builds a generation-tagged, checksummed payload and publishes the pointer; multiple readers read the pointer once and verify data and index belong to the same generation. Inject process crashes before and after the commit marker, run recovery, and prove readers never see half-built generations. Run these tests on your target filesystem, recording the OS, provider, thread/process counts, iteration counts, lock wait times, and every invariant verified.
