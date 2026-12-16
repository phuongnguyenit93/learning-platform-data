# Distinguishing Blocking Lock Acquisition and Non-Blocking Lock Attempts

When multiple processes access a data file concurrently, they need a coordination protocol to avoid modifying the same data region simultaneously or reading incomplete state. Java NIO provides `FileChannel.lock()` and `FileChannel.tryLock()` to acquire a lock on a byte region of a file. Both methods share the same goal, but differ in how they handle a lock region currently held by another process:

- `lock()` **blocks** until the lock can be acquired, or until the operation is interrupted or the channel closes.
- `tryLock()` **attempts immediately**; if another process holds the lock region, the method typically returns `null` so the caller can decide whether to wait, retry, or skip the work.

Which approach you choose affects latency, throughput, cancellation, deadlock risk, and how the application responds to contention. A blocking lock API fits when work must be executed in order and the caller can wait. Non-blocking lock attempts fit when the caller can skip work, return a busy status, or enforce its own deadline.

`FileLock` is a filesystem-level lock and primarily coordinates processes adhering to the same protocol. It does not replace in-JVM locks, does not make writes atomic, and does not guarantee every network filesystem shares the same semantics as a local filesystem.

## What Problem Does File Locking Solve?

Suppose two processes concurrently update a file containing a counter. Both read `10`, both increment to `11`, and both write it back. The final result remains `11`, whereas it should be `12`. This is a *lost update*.

```text
Process A                         Process B
---------                         ---------
read value = 10
                                  read value = 10
calculate 11
                                  calculate 11
write 11
                                  write 11

Final result: 11 (one increment lost)
```

If both processes acquire a lock before reading, updating, and writing, they execute the critical section sequentially:

```text
Process A                         Process B
---------                         ---------
acquire lock
read 10
write 11
release lock
                                  acquire lock
                                  read 11
                                  write 12
                                  release lock
```

The crucial condition is that every writer must use the same lock file, the same byte region, and the same ordering rules. A process that does not acquire the lock can still modify the file while another process holds the lock, especially on systems using advisory locks.

## `FileChannel.lock()` and `tryLock()`

Both APIs have overloads to lock the whole file or a byte region:

```java
FileLock lock() throws IOException;
FileLock lock(long position, long size, boolean shared) throws IOException;

FileLock tryLock() throws IOException;
FileLock tryLock(long position, long size, boolean shared)
        throws IOException;
```

`lock()` defaults to requesting an exclusive lock over the entire file, equivalent to the region starting at byte 0 with size `Long.MAX_VALUE`. Zero-argument `tryLock()` also attempts an exclusive lock over the entire file.

| Property | `lock()` | `tryLock()` |
|---|---|---|
| When the lock region is held by another process | Blocks until acquired or interrupted/channel closed | Returns `null` to report acquisition failure |
| When the lock is acquired | Returns a valid `FileLock` | Returns a valid `FileLock` |
| Automatic retry with deadline? | No timeout parameter | No; caller implements retry/deadline if needed |
| Suitable for | Work that must enter the critical section | Work that can skip, return busy, or retry by policy |
| Latency control | May block unboundedly | Caller controls by not looping or setting a deadline |

`tryLock()` is not a "faster" version of `lock()` in all situations. It merely avoids blocking on filesystem-level lock contention; opening the channel, accessing the provider, or other I/O operations can still incur latency or fail.

## Outcomes of `tryLock()`: `FileLock`, `null`, and Exceptions

When calling `tryLock()`, distinguish three outcomes:

1. **Received `FileLock`:** the caller holds the lock and must release it upon completion.
2. **Received `null`:** the lock region is unavailable because another program holds the lock; the caller can return a busy status or retry later.
3. **Received an exception:** there is a configuration or I/O error—for example, the channel lacks appropriate permissions, the provider does not support locking, or the lock region overlaps a lock already held in the same JVM.

A common exception is `OverlappingFileLockException`. Java tracks overlapping locks within the same JVM; if another thread in the same JVM already holds an overlapping lock, calling `tryLock()` does not necessarily return `null` and may instead throw this exception. Therefore, do not treat every failed acquisition as `null`.

Single-attempt example:

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE)) {

    FileLock lock = channel.tryLock();
    if (lock == null) {
        System.out.println("Resource is busy");
        return;
    }

    try (lock) {
        updateProtectedData();
    }
}
```

This example makes a single attempt. If `lock` is `null`, no critical section runs. If the lock is acquired, `try (lock)` ensures release whether the operation finishes normally or throws an exception.

Do not catch `OverlappingFileLockException` and simply return `false` in all cases. That exception usually indicates that multiple threads or instances in the same JVM are requesting overlapping lock regions without in-process lock coordination.

## Blocking for a Lock with `lock()`

When every update request must be processed and the caller can wait, use `lock()`:

```java
try (FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = lockChannel.lock()) {

    updateProtectedData();
}
```

The thread blocks when another program holds the lock region. After acquiring the lock, the code inside `try` executes the critical section; upon exiting the block, `FileLock` is closed and the lock is released.

### Advantages of Blocking

- Callers do not need to write retry loops themselves.
- Mandatory work resumes once the lock is released.
- Critical section code is easy to read with fewer `null`-handling branches.
- Suitable for background tasks or administrative commands that can wait.

### Risks of Blocking

- `FileChannel.lock()` has no built-in timeout; callers may block for a long time if the lock-holding process hangs or fails to release.
- Many processes waiting on the same lock can form a long wait queue.
- The operating system/provider does not guarantee FIFO fairness; one process may wait longer than another.
- If the caller holds other resources while waiting for the lock, deadlocks or thread-pool exhaustion can occur.
- Interrupting a waiting thread can close the channel and throw `ClosedByInterruptException`; interruption must be handled in accordance with resource lifecycles.

Do not hold monitors, database connections, semaphores, or other locks while waiting on a `FileLock` unless a uniform lock acquisition order has been designed. Multiple lock types require a global ordering to prevent deadlock.

## Non-Blocking Attempts with `tryLock()`

If a task can be skipped when the resource is busy, `tryLock()` lets the caller respond immediately:

```java
try (FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE)) {

    FileLock lock = lockChannel.tryLock();
    if (lock == null) {
        return false;
    }

    try (lock) {
        performMaintenance();
        return true;
    }
}
```

This pattern fits periodic maintenance tasks: if another instance is already compacting data, the current instance can skip this run and try again in the next cycle.

Non-blocking attempts also have a cost. If the caller repeatedly invokes `tryLock()` in a tight loop without sleeping, it creates a busy-wait, consumes CPU, and adds extra load to the system. When retries are needed, include pauses, backoff, or a deadline.

## In-JVM Locks Remain Necessary

`FileLock` is not a substitute for `synchronized`, `ReentrantLock`, or primitives in `java.util.concurrent`. Java tracks overlapping file locks at the JVM scope; two threads in the same JVM cannot rely on `tryLock()` waiting cleanly like an ordinary mutex.

The common coordination pattern is:

1. Acquire the in-JVM lock to serialize threads in the same process.
2. Acquire `FileLock` to coordinate with other processes.
3. Perform read–modify–write inside the critical section.
4. Release `FileLock`.
5. Release the in-JVM lock.

Example:

```java
private static final ReentrantLock JVM_LOCK = new ReentrantLock();

static void updateWithBlockingLock(Path lockPath) throws IOException {
    JVM_LOCK.lock();
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock fileLock = channel.lock()) {

        updateProtectedData();
    } finally {
        JVM_LOCK.unlock();
    }
}
```

The example uses a shared `ReentrantLock` for the resource. If an application has multiple lock files, it must manage JVM locks per resource; never create a separate `ReentrantLock` in each instance assuming they coordinate with each other. Every code path accessing the same file must acquire the same JVM lock before calling `FileChannel.lock()` or `tryLock()`.

In applications that must respond to thread interruption, `lockInterruptibly()` can replace `lock()` at the JVM layer. When waiting on `FileChannel.lock()`, handle `ClosedByInterruptException` and check channel state because interruption can close the channel.

## Trying with a Deadline Instead of Waiting Forever

`FileChannel` does not offer a `lock(timeout, unit)` overload. To wait at most a bounded duration, callers can combine `ReentrantLock.tryLock(timeout, unit)` for the JVM layer and a deadline-bounded `FileChannel.tryLock()` loop for other processes.

The example below waits up to the supplied duration. `localLock` must be a lock shared by all threads in the JVM accessing that lock file.

```java
@FunctionalInterface
interface IoAction {
    void run() throws IOException;
}

static boolean withLockWithin(
        Path lockPath,
        ReentrantLock localLock,
        long timeout,
        TimeUnit unit,
        IoAction action) throws IOException, InterruptedException {

    if (timeout <= 0) {
        throw new IllegalArgumentException("timeout must be greater than 0");
    }

    long timeoutNanos = unit.toNanos(timeout);
    long startedAt = System.nanoTime();
    if (!localLock.tryLock(timeoutNanos, TimeUnit.NANOSECONDS)) {
        return false;
    }

    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        while (true) {
            long remaining = timeoutNanos - (System.nanoTime() - startedAt);
            if (remaining <= 0) {
                return false;
            }

            FileLock lock;
            try {
                lock = channel.tryLock();
            } catch (OverlappingFileLockException e) {
                throw new IllegalStateException(
                    "Overlapping FileLock exists in the same JVM; check localLock", e);
            }

            if (lock != null) {
                try (lock) {
                    action.run();
                    return true;
                }
            }

            remaining = timeoutNanos - (System.nanoTime() - startedAt);
            if (remaining <= 0) {
                return false;
            }

            long pause = Math.min(
                remaining, TimeUnit.MILLISECONDS.toNanos(10));
            TimeUnit.NANOSECONDS.sleep(pause);
        }
    } finally {
        localLock.unlock();
    }
}
```

If it returns `true`, the action executed inside the lock region. If it returns `false`, the caller failed to acquire the lock within the deadline and the action did not run. `InterruptedException` propagates so the caller can decide whether to stop, retry, or restore state.

This example is an illustrative pattern. The timeout must be greater than 0; time spent waiting on the JVM lock and opening the channel counts against the deadline budget. An I/O call or OS thread rescheduling can overshoot the deadline slightly, so this is a best-effort wait bound rather than a hard real-time guarantee. In real applications, validate `unit` and timeout, and pick an appropriate sleep interval. `System.nanoTime()` is used to measure elapsed time; never use `currentTimeMillis()` because the wall clock can jump. `TimeUnit.toNanos()` can saturate at very large values, so bound input timeouts.

Never use a `tryLock()` loop with no sleep. A short pause reduces busy-waiting; exponential backoff can be appropriate when many processes contend. Random jitter can reduce synchronized retry waves across processes.

## Choosing Exclusive or Shared Locks

`FileChannel.lock(position, size, shared)` and `tryLock(position, size, shared)` allow requesting:

- **Exclusive lock (`shared=false`):** only one party can hold the lock on that region; appropriate for writes or read–modify–write.
- **Shared lock (`shared=true`):** multiple readers can hold the lock concurrently as long as there is no overlapping exclusive lock; appropriate for read-only workloads when supported by the provider.

Shared locks require a channel with read permission. The filesystem or provider may not support shared locks and convert the request into an exclusive lock. Therefore, do not rely on shared locks to guarantee concurrent readers on every platform.

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock(0, Long.MAX_VALUE, true)) {

    readConsistentSnapshot();
}
```

If readers only need to read an immutable snapshot published via atomic replace, a shared file lock may not be necessary; the choice depends on the storage protocol. Shared locks are useful only if every writer also respects exclusive locks on the same region.

## Whole-File Locking or Byte-Range Locking?

The default lock of `lock()`/`tryLock()` applies to the entire file. If the format allows multiple writers to update independent records, a specific byte region can be locked:

```java
long position = recordIndex * RECORD_SIZE;
long size = RECORD_SIZE;

try (FileLock lock = channel.lock(position, size, false)) {
    updateRecordAt(position);
}
```

Range locking is safe only if all processes compute the same offset, size, and record-mapping rules. Use overflow-checked multiplication such as `Math.multiplyExact()` when calculating offsets. Overlapping regions can cause contention; non-overlapping regions might still share metadata or a common index requiring a separate lock.

Some platforms or filesystems have lock granularity different from the application's logical record size. Do not assume locking 20 bytes always corresponds to exactly 20 bytes physically locked on every platform. Test provider semantics and keep the protocol simple if range locking is not genuinely needed.

## Using a Separate Lock File or Locking the Data File Directly?

There are two common organizational approaches:

| Approach | Advantages | Risks and Notes |
|---|---|---|
| Lock the data file directly | Fewer auxiliary files; lock attaches to the open data channel | Atomic replace can swap the object behind the name; another process may lock the old handle while a new process opens the new file |
| Use a separate, stable lock file | Decouples lock lifecycle from data file; fits atomic replace | Must keep the lock file stable; do not delete/replace while processes use it |

With a write-temp-then-atomic-replace design, a separate lock file is usually easier to manage. All processes must open the exact same lock file and acquire the lock before reading or replacing the data file name.

Do not delete the lock file simply because no process appears to hold the lock at the moment. If process A already opened the old lock file and process B deletes that name and creates a new file with the same name, A and B may end up locking two different objects. Having the same name does not guarantee the same file object. Treat the lock file as a stable part of the protocol and modify it only during coordinated maintenance procedures.

## What Does `FileLock` Guarantee and What Does It Not?

`FileLock` is an advisory lock on many systems. It helps protocol-compliant programs avoid concurrent access to a data region, but it does not automatically block another program from opening and writing to the file without acquiring the lock.

It also does not:

- Automatically flush data to the storage device.
- Turn a read, modify, write sequence into a rollback-capable transaction.
- Lock a directory pathname against being renamed, deleted, or replaced by a symbolic link.
- Provide fairness or guaranteed wait ordering.
- Guarantee identical behavior across NFS, SMB, container volumes, and custom providers.
- Replace `synchronized`/`ReentrantLock` for threads within the same JVM.

If durability is required, you must still use `FileChannel.force()` or `FileDescriptor.sync()` per policy. If atomic replace is required, you must still write a temp file and publish via `ATOMIC_MOVE` when supported. If uncooperative writers must be blocked, proper filesystem permissions and service boundaries are required; advisory locks are insufficient.

## `FileLock` Lifecycle

A `FileLock` remains valid until it is released, the associated channel is closed, or the process terminates. Use try-with-resources so you never forget to release the lock:

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    if (!lock.isValid()) {
        throw new IOException("FileLock is no longer valid");
    }
    performCriticalSection();
}
```

`FileLock.release()` can be called explicitly, though try-with-resources usually handles it. Closing the channel also releases locks held by that channel. Do not hold `FileLock` longer than the critical section, as it can cause other processes to wait unnecessarily.

A terminated process normally causes the OS to release its locks, but an application must not rely on that to auto-recover data. A process can die mid-frame; releasing the lock does not make the contents valid. Upon acquiring the lock after a crash, readers/writers must still inspect the journal, checksums, and incomplete tails before continuing.

## Multi-Lock Ordering and Deadlock Avoidance

If an operation needs to lock multiple files, two processes can deadlock:

```text
Process A: holds lock-X, waits for lock-Y
Process B: holds lock-Y, waits for lock-X
```

A common rule is to acquire locks in a global order, such as sorting resource IDs lexicographically and acquiring them sequentially. All processes must use the same rule. If the next lock cannot be acquired within the deadline, release already-acquired locks in reverse order and retry the entire operation.

Do not hold file locks while making network calls, waiting for user input, or performing long unrelated tasks. The longer a lock is held, the higher the latency for other processes and the greater the risk of deadlock.

## When to Block vs. When to Try Non-Blocking?

| Scenario | Suitable Approach | Reason |
|---|---|---|
| Transactional write that must execute once in order | `lock()` or deadline wait | Cannot be skipped merely because the resource is busy |
| Maintenance job that can run on the next cycle | `tryLock()` | If another process is running it, skip the current run |
| Endpoint needing fast response when data is busy | `tryLock()` or short deadline retry | Can return busy/retryable status |
| Background worker able to wait long | `lock()` | Simple; avoids writing polling logic |
| System needing bounded latency | `tryLock()` with deadline/backoff | Caller controls waiting time |
| Reader able to read immutable snapshots | May need no lock or shared lock | Not every read requires an exclusive lock |
| Updating multiple records in one file | Exclusive whole-file or range lock | Must protect the entire read–modify–write |

A practical choice is using three policies: unbounded blocking for administrative tasks that can hang/wait; single try for skippable jobs; deadline-bounded retry for interactive requests. Do not choose merely by API name; base the choice on the caller's contract and work criticality.

## Testing and Observing Contention

Lock tests must run multiple real processes, not just multiple threads in one JVM. Useful test cases:

1. Process A holds an exclusive lock; process B calls `lock()` and proceeds only after A releases.
2. Process A holds a lock; process B calls `tryLock()` and receives `null` without waiting for A to release.
3. Two threads in the same JVM request overlapping lock regions; verify the JVM lock coordinates them or `OverlappingFileLockException` is handled explicitly.
4. A process is killed while holding a lock; another process can acquire the lock after OS release and run data recovery.
5. A thread waiting for a lock is interrupted; verify the channel and interrupt status are handled cleanly.
6. The lock file is deleted/replaced in a test environment; verify management procedures prevent two groups of processes from locking two different objects.
7. Multiple processes increment a counter; the final total must equal the total number of updates.
8. Test on the actual FileStore, including a network filesystem if the deployment uses one.
9. Hold a lock longer than the timeout; verify the caller returns busy/timeout and does not execute the action.
10. Acquire multiple locks in different orders; verify the global ordering rule avoids deadlock.

Log wait start time, lock acquisition time, release time, hold duration, and timeout counts. Do not log on every high-frequency polling iteration; aggregate metrics so logging itself does not increase contention.

## Common Pitfalls

| Mistake | Consequence | Remedy |
|---|---|---|
| Using `tryLock()` without checking for `null` | Executes critical section without holding a lock | Run the action only when a valid `FileLock` is received |
| Assuming `tryLock()` always returns `null` when busy | May miss `OverlappingFileLockException` within the same JVM | Add a JVM lock and handle the exception appropriately |
| Blocking on `lock()` without a timeout policy | Requests may hang too long | Use `tryLock()` with a deadline if latency must be bounded |
| Polling `tryLock()` continuously with no pause | Busy-wait, high CPU and contention | Use backoff, sleep, or a scheduler |
| Using only `FileLock` for multiple threads in a JVM | Lacks proper mutex/fairness; risks overlap exceptions | Use `ReentrantLock` or a single writer |
| Deleting the lock file after each use | Processes may lock different objects under the same name | Keep the lock file stable |
| Thinking holding a lock guarantees durable data | Power loss can still lose unforced bytes | Combine with `force()` and a commit protocol |
| Locking only write, not read–modify–write | Lost updates still occur | Lock the entire critical section |
| Allowing other processes to write without acquiring the lock | Advisory locks cannot stop such writers | Require all writers to comply or restrict permissions |

## Lock Acquisition Strategy Selection Workflow

Before implementing, answer:

1. **Can the work be skipped when busy?** If yes, try `tryLock()`; if not, use blocking or a deadline.
2. **How long can the caller tolerate waiting?** `lock()` has no timeout; use a `tryLock()` loop if a deadline is needed.
3. **Are there multiple threads in the same JVM?** Use a shared `ReentrantLock` for the resource before acquiring `FileLock`.
4. **Are there multiple processes?** All processes must open the same stable lock file and use the same lock region.
5. **Whole-file or region lock?** Use region locking only when offsets and mappings are standardized.
6. **Are shared locks supported?** Check the provider and do not assume reader concurrency is always available.
7. **What happens on interrupt or timeout?** Determine whether the action started and release all acquired locks.
8. **Does data need to be durable?** Combine locking with force/journal; locking does not replace syncing.
9. **Is the lock file stable?** Never delete or replace it while processes may hold handles.
10. **Have you tested multi-process behavior on the target filesystem?** Verify real-world wait, try, crash, overlap, and fairness.

## Conclusion

`FileChannel.lock()` waits to acquire the lock region, suiting work that must execute; `tryLock()` attempts immediately and returns `null` when another process holds the region, suiting callers that can skip work or set deadlines. Within the same JVM, overlapping locks can throw `OverlappingFileLockException`, so coordinate threads with `ReentrantLock` or a single writer. Keep the lock file stable, use the same lock region across all processes, release via try-with-resources, and hold locks only as long as necessary. File locking is an access coordination mechanism and does not replace atomic writes, durability, filesystem permissions, or crash recovery procedures.