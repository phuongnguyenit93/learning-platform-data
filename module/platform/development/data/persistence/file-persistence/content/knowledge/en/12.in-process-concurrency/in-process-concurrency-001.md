# Distinguishing Thread Safety and Persistent Data Safety

A Java application may work properly when only a single thread writes data, yet start producing corrupt records or losing updates when multiple threads operate concurrently. Conversely, an application with very strict thread locking can still lose data if the process terminates before bytes are synchronized to the storage device. These two concerns are related but not identical: **thread safety** protects state while multiple threads run concurrently; **persistent data safety** protects stored state across write errors, crashes, or power loss.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, Java `Path`, `Files`, streams, and `FileChannel` provide file read/write operations. However, a successful API call does not automatically guarantee that multiple threads update in the right order, and a `synchronized` block does not automatically make bytes durable. Proper design requires combining in-process synchronization mechanisms with write, verification, and recovery protocols on the filesystem.

## 1. Two Kinds of Safety Protect Two Different Boundaries

**Thread safety** answers the question: if multiple threads concurrently call a component or access a data structure, does the in-memory state remain consistent? Mechanisms such as `synchronized`, `Lock`, `AtomicInteger`, `volatile`, and classes in `java.util.concurrent` help solve this problem.

**Persistent data safety** answers the question: after the application reports a successful save, can the data be read back accurately after process termination, OS crash, or device power loss according to the chosen guarantee level? Mechanisms such as writing temporary files, checksum verification, `FileChannel.force(...)`, atomic move, journaling, commit markers, and recovery help solve this problem.

| Aspect | Thread safety | Persistent data safety |
|---|---|---|
| Protected state | In-memory objects and data while threads run concurrently | Bytes, metadata, filenames, and commit state on storage |
| Failures to prevent | Race conditions, visibility bugs, lost updates across threads | Partial writes, corrupted data, lost updates after crash, non-durable namespaces |
| Common mechanisms | `synchronized`, `Lock`, atomic classes, concurrent collections | Temp file, checksum, `force`, atomic move, journal, backup, recovery |
| Scope | Usually within a single JVM | Across multiple runs; may require coordination across multiple processes |
| What it does not guarantee by itself | Data being written down to the storage device | Threads in the JVM not overwriting or reading inconsistent state |

A reliable file storage system needs both layers when multiple threads concurrently update data.

## 2. Race Conditions When Multiple Threads Update a File Concurrently

Suppose a file `counter.txt` currently contains the number `10`. Two threads increment the counter concurrently:

```text
Thread A: read 10
Thread B: read 10
Thread A: compute 11
Thread B: compute 11
Thread A: write 11
Thread B: write 11
```

The final result is `11`, even though two increments occurred and the expected result is `12`. This is a lost update. Each individual read and write operation may succeed, but the read → compute → write sequence is not protected as a single logical operation.

Another failure occurs when two threads open the file in truncate mode concurrently. One thread can wipe out the content the other thread just wrote; or two byte sequences can be interleaved depending on the API, buffer, and how the file is opened. One should not assume a call to `Files.writeString(...)` automatically coordinates with every other writer.

For record-based data, race conditions can also cause:

- Two threads issuing the same sequence number.
- A record length header belonging to thread A while the payload belongs to thread B.
- Two threads picking the same temporary filename or target segment.
- One thread updating the manifest while another thread is replacing a segment.
- A reader observing a new index before the data file has been published.

The solution must identify the operation region that needs protection, rather than locking only the final write statement.

## 3. `synchronized` Protects State Within the JVM

The `synchronized` keyword allows one thread at a time to enter a synchronized region on the same monitor. When a thread exits a synchronized block and another thread later acquires the same monitor, the happens-before relationship makes memory changes visible under the Java Memory Model.

Example with a shared object:

```java
final class InMemoryCounter {
    private int value;

    public synchronized int increment() {
        value = Math.addExact(value, 1);
        return value;
    }

    public synchronized int get() {
        return value;
    }
}
```

If all threads call the same `InMemoryCounter` instance, the two methods are synchronized on that instance's monitor. However, if two different instances are created, each instance has its own monitor and they do not coordinate with each other.

This point is especially important when an application creates multiple repositories or stores pointing to the same file. Instance-method `synchronized` on two separate stores does not protect the shared file. A shared lock for the same resource or a single writer component must be used instead.

`synchronized` only coordinates threads within the same JVM. Another Java process or an external program is not locked by that monitor.

## 4. `Lock` and Per-Resource Lock Scope

`ReentrantLock` allows explicit locking, supporting `tryLock`, timeouts, interruptible locking, and various coordination features. Whether using `synchronized` or `Lock`, what matters is that every write path to the same resource follows the same protocol.

```java
import java.util.concurrent.locks.ReentrantLock;

final class SharedResource {
    private final ReentrantLock lock;
    private int value;

    SharedResource(ReentrantLock sharedLock) {
        this.lock = sharedLock;
    }

    int increment() {
        lock.lock();
        try {
            value = Math.addExact(value, 1);
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

Passing the same `ReentrantLock` into objects that protect the same resource enables them to coordinate within the JVM. `finally` ensures the lock is released even if the computation or operation inside throws an exception.

Do not lock a different object in each repository and assume they are protecting the same file. You can organize a singleton store, a lock injected from a lifecycle manager, or a single writer service that receives all write requests.

Locking too broadly reduces parallelism; locking too narrowly fails to protect the logical operation. Define the right critical section—for example, the entire sequence of reading current state → computing new state → writing new version → publishing version.

## 5. Locks Must Cover the Read-Modify-Write Operation

If each thread performs an update based on the current value of the file, the lock must cover reading, computing, and publishing. Locking only the write statement still leaves a lost-update window.

The following example uses an abstraction for durable reading and publishing:

```java
import java.io.IOException;
import java.util.concurrent.locks.Lock;

interface CounterFile {
    int readCurrent() throws IOException;

    // Must implement the store's durable write protocol:
    // write temp, verify, force, and publish according to the chosen policy.
    void publish(int value) throws IOException;
}

final class PersistentCounter {
    private final Lock lock;
    private final CounterFile file;

    PersistentCounter(Lock sharedLock, CounterFile file) {
        this.lock = sharedLock;
        this.file = file;
    }

    int increment() throws IOException {
        lock.lock();
        try {
            int current = file.readCurrent();
            int next = Math.addExact(current, 1);
            file.publish(next);
            return next;
        } finally {
            lock.unlock();
        }
    }
}
```

This example assumes every `PersistentCounter` operating on the same file receives the same `Lock` and follows the same protocol. `publish` is the boundary between concurrency logic and the persistence layer; it must handle temp files, data validation, force, move, and recovery according to the durability policy. In-JVM locks do not replace those steps.

If `publish` fails, the method throws `IOException` and the lock is still released. The caller should not infer that the data definitely has not changed: the failure might occur after the rename succeeded but a subsequent directory sync or confirmation step failed. The store needs to define commit states and idempotent retry behavior.

## 6. Thread Safety Does Not Equal Durability

The `InMemoryCounter` example can be thread-safe, yet when the JVM terminates, the value on the heap disappears if it has not been written to storage. Conversely, a file that has been properly written and forced can still be updated by two threads based on the same stale snapshot.

| Mechanism | Solves | Does not solve |
|---|---|---|
| `synchronized` | Mutual exclusion and visibility among threads using the same monitor | Does not force bytes; does not lock other processes |
| `ReentrantLock` | Coordinates threads using the same lock | Does not automatically make files atomic or durable |
| `AtomicInteger` | Atomic update of a single value in memory | Does not automatically write the value to a file |
| `ConcurrentHashMap` | Thread-safe map access/updates per API | Not a database or persistent index |
| `FileChannel.force(true)` | Requests synchronization of file content and metadata | Does not coordinate threads; does not automatically sync directory entries |
| `ATOMIC_MOVE` | Requests an atomic move operation if supported by the provider | Does not prevent lost updates; does not by itself guarantee durability after power loss |
| `FileLock` | File-locking coordination mechanism across processes as supported by the platform | Does not replace in-JVM locks and does not create multi-file transactions |

A proper write protocol typically combines an appropriate lock, writing a new version, verifying content, forcing the file, publishing the version, and synchronizing the namespace according to the required guarantee level.

## 7. `volatile` and Atomic Classes Do Not Replace File Locks

`volatile` helps threads see the latest value of a variable and establishes certain memory ordering relationships. It does not make a sequence consisting of reading a file, computing, and writing a file atomic.

Example:

```java
private volatile int currentValue;

void incrementAndPersist() throws IOException {
    int next = currentValue + 1;
    writeFile(next);
    currentValue = next;
}
```

This snippet still has a race condition: two threads can read the same old value, compute the same new value, and overwrite each other's result. `volatile` does not turn `currentValue++` into an atomic read-modify-write operation.

`AtomicInteger.incrementAndGet()` protects the in-memory increment, but if multiple threads then concurrently write the returned values to a file, the I/O completion order may differ from the sequence-issuance order. The file may end up with an older value if a slow write completes after a newer write.

If an atomic class is used to issue sequence numbers, commit ordering and recovery must be designed carefully. A sequence number issued on the heap but not yet committed to the file can be lost after a crash; if sequences must not repeat across runs, they must be persisted and recovered with a durable protocol.

## 8. Buffers and Channels Also Need Ownership Rules

`ByteBuffer` has mutable state consisting of `position`, `limit`, and `mark`. A buffer should not be mutated concurrently by multiple threads without synchronization. If one thread calls `flip()` while another thread is calling `put()` or `get()`, data can be misread or written to the wrong region.

Simple rules:

- Each I/O operation should own its own buffer, or borrow a buffer from a pool with a clear acquire/release protocol.
- Do not return a buffer to the pool while the channel is still using it.
- Do not share a mutable buffer across multiple threads without a lock protecting the entire operation.
- If using direct buffers, manage both native memory limits and pool lifecycle.
- Do not assume a thread-safe channel implies the buffer passed into the channel is also thread-safe.

`FileChannel` can be used from multiple threads according to the API contract, but operations depending on the channel position and file size have their own coordination rules. Positional reads/writes taking an explicit offset avoid sharing the current position, but they do not prevent two threads from overwriting the same byte range. Offset ownership or locking over potentially conflicting data regions must be managed.

## 9. In-Process Locks and Inter-Process Locks

`synchronized` and `ReentrantLock` only coordinate threads within a single JVM. If two Java processes open the same file concurrently, each process has its own monitors and lock objects; they do not see each other's locks.

`FileChannel`'s `FileLock` provides locking over file regions and can be used to coordinate across processes if the filesystem/provider supports it. However:

- Locks may be advisory; all writers need to follow the same protocol.
- Two threads in the same JVM requesting overlapping locks may encounter `OverlappingFileLockException` rather than waiting like an ordinary internal lock.
- Byte-range locking does not automatically turn multi-file operation sequences into transactions.
- Behavior on network filesystems and across operating systems can differ; it must be tested in the actual target environment.
- You should still use an in-JVM lock to coordinate threads before acquiring `FileLock` and avoid internal conflicts.

For a file shared across multiple processes, the model usually needs two layers: an in-JVM lock to coordinate threads, followed by `FileLock` to coordinate with other processes. A consistent lock acquisition order must be established to avoid deadlocks.

## 10. Single-Writer and Write Queues

One way to reduce complexity is to funnel all write requests through a single writer. Business threads submit commands to a queue; the writer processes them sequentially, assigns sequences, writes records, and commits under a single protocol.

```mermaid
flowchart TD
    A[Business Thread A] --> Q[Write command BlockingQueue]
    B[Business Thread B] --> Q
    C[Business Thread C] --> Q
    Q --> W[Single writer]
    W --> R[Read state / assign sequence]
    R --> T[Write temp or append frame]
    T --> F[Force and verify]
    F --> P[Publish commit]
    P --> D[Data file]
```

Advantages:

- Reduces the number of places that can write to the same file.
- Makes sequence ordering and commit ordering easy to guarantee.
- Makes it easy to batch multiple records to reduce the number of `force` calls.
- Makes queue depth, wait time, and write throughput easy to measure.

Disadvantages:

- The writer can become a bottleneck.
- The queue must be bounded to avoid unbounded memory consumption.
- When the writer fails, the system needs clear backpressure, retry, or command rejection.
- You must define when the caller is acknowledged: when the command enters the queue, when bytes are written, or when the commit satisfies the durability policy.

Do not return a "durably saved" result immediately upon enqueue. If the API is asynchronous, return a completion stage/future so the caller knows when the commit finishes and whether an error occurred.

## 11. Distinguishing Completion Milestones of a Write

A data write has multiple milestones:

1. **Accepted:** the request is accepted into the queue or service.
2. **Serialized:** the request has been ordered and assigned a sequence.
3. **Written:** bytes have been transferred to the channel/stream.
4. **Forced:** file content/metadata synchronization has been requested via `force` or an equivalent option.
5. **Published:** filename, manifest, or commit marker has been published.
6. **Namespace durable:** directory entry has been synchronized according to platform capabilities if required by policy.
7. **Acknowledged:** the application confirms to the caller according to the published guarantee level.

These milestones are not synonymous. For example, `OutputStream.write()` succeeding only indicates data was handed to the API; the data may still sit in buffers. `flush()` pushes data past Java's buffer layer but is not equivalent to `fsync`. `FileChannel.force(true)` requests synchronization of file content and metadata, whereas directory entry changes require platform-specific mechanisms.

The store API should clearly specify when a future completes or a method returns. If the caller needs data to survive crashes, acknowledge only after the durability milestone the system actually supports.

## 12. Sequence Combining Thread Safety and Persistence Safety

A state update operation can be structured as follows:

```text
Thread acquires shared lock
        |
        v
Read committed version
        |
        v
Compute new state
        |
        v
Encode and validate data
        |
        v
Write temporary file / new segment
        |
        v
Force file content
        |
        v
Publish via move/commit marker/manifest
        |
        v
Directory sync if required by durability policy
        |
        v
Update in-memory cache and acknowledge caller
        |
        v
Release lock
```

Cache update order must be designed carefully. If the cache is updated before durable commit, a reading thread may see the new value while the file still holds the old version. If the cache is updated only after commit, readers in the JVM will see state more consistent with published data.

If commit fails mid-way, do not update the cache as if it succeeded. However, if the failure occurs after the move, filesystem state may have changed; you must re-read the generation/manifest to determine the outcome before retrying.

## 13. Concurrent Reads While the Writer Updates

Readers can run concurrently with the writer. If the writer overwrites a file directly while a reader has it open, the reader may observe changing content mid-read, depending on open flags and the filesystem. A common strategy is to create an immutable new version and publish it via a verified rename or pointer update.

With the generation model:

```text
store/
  generation-0041.dat  <- old reader is using
  generation-0042.tmp  <- writer is preparing
```

Once the new generation is complete and committed, the writer publishes it. New readers pick the new generation; old readers can continue reading the old generation while their handles remain valid. Cleanup of old generations must wait until no readers are using them, via reference counting, leases, or an appropriate lifecycle mechanism.

Atomic move only protects publishing a single entry if the provider supports it; it does not manage reader lifecycles, synchronize in-JVM caches, or replace directory durability.

## 14. Deadlocks and Lock Acquisition Ordering

If an operation needs to lock multiple resources, every thread must acquire the locks in the same order. For example, thread A acquires the tenant lock then the manifest lock, while thread B acquires the manifest lock then the tenant lock; the two threads can wait on each other indefinitely.

Principles for reducing deadlocks:

- Establish a global order for locks, such as by sorted resource ID.
- Keep critical sections as short as possible while still covering the logical operation.
- Avoid invoking arbitrary callbacks or performing unbounded I/O while holding multiple locks.
- Use `tryLock(timeout)` when deadlock detection and timeout handling are needed.
- Log resource names, threads, and wait times when locks are held or waited on for a long time.
- Do not release locks before shared state reaches a consistent point.

With a single writer, many deadlocks among writers can be eliminated, yet you still must avoid having the writer wait on a callback that itself waits for the writer to finish.

## 15. Testing Both Safety Layers

Testing thread safety and durability requires separate test suites, followed by combining them:

**Thread safety:**

- Multiple threads increment a value concurrently; verify the final result equals the total number of calls.
- Multiple store instances use the same file; verify they share a lock.
- Two threads issue sequences concurrently; no duplicate sequences occur.
- Multiple readers run while the writer publishes new generations.
- Verify a buffer pool never hands the same buffer to two threads at the same time.
- Use timeouts to detect deadlocks or starvation.

**Persistent data safety:**

- Terminate the process mid-way through temp write, force, and publish.
- Simulate write, force, move, or directory sync errors.
- Corrupt header, checksum, or manifest and verify recovery.
- Restart and verify only committed generations are used.
- Verify retries after errors do not create duplicate records.
- Verify backup/restore and post-recovery data.

**Combined testing:**

- Multiple threads submit updates while the process is stopped at commit points.
- Restart and verify every update acknowledged as durable survives, while unacknowledged updates follow the recovery policy.
- Run multiple processes if the store is shared across processes; in-JVM locks alone are insufficient.

Do not use `Thread.sleep()` as proof of execution order. Use latches, barriers, executors, futures, and test hooks at points that need deterministic control.

## 16. Common Pitfalls

| Mistake | Why it is wrong | How to handle |
|---|---|---|
| Thinking `synchronized` makes data durable | Monitor only coordinates threads and visibility within the JVM | Combine with a write/force/recovery protocol |
| Thinking `force(true)` prevents lost updates | Force does not coordinate read-compute-write threads | Lock the entire read-modify-write sequence |
| Each repository has its own `ReentrantLock` | Locks do not coordinate even when pointing to the same file | Inject a shared lock or use a single writer |
| Locking only the final write statement | Two threads can still read the same stale snapshot | Lock from before reading until after commit |
| Using `volatile` for increments | Read-modify-write remains non-atomic | Use an atomic class or an appropriate lock |
| Using `ConcurrentHashMap` as a persistent index | The map lives only on the heap and does not sync to files automatically | Implement an index persistence and rebuild protocol |
| Sharing a mutable `ByteBuffer` across threads | Position/limit and contents can race | Dedicated buffers or an ownership-managed pool |
| Using JVM locks to coordinate two processes | Each process has its own memory and monitors | Add `FileLock` or an IPC mechanism |
| Acknowledging caller right on enqueue | Command may not yet be written or committed | Acknowledge upon completion per the durability policy |
| Updating cache before commit | Readers in the JVM observe non-durable state | Update cache after successful publish |

## 17. Design Checklist

- [ ] Identify resources shared by multiple threads: objects, buffers, channels, files, or manifests.
- [ ] Use the same lock for all update paths to the same resource within the JVM.
- [ ] Lock the entire read-modify-write sequence, not just the write statement.
- [ ] Always use `finally` to release locks.
- [ ] Define `ByteBuffer` ownership and lifecycle.
- [ ] Separate in-JVM locks from inter-process `FileLock`.
- [ ] Design the durable write protocol independently of thread-safety mechanisms.
- [ ] Only acknowledge "saved" after the published commit/durability milestone.
- [ ] Update the cache after commit succeeds or via an equivalent synchronization mechanism.
- [ ] Provide recovery and idempotent retry for failures occurring between commit steps.
- [ ] Consider a single-writer queue when multiple writers make the protocol overly complex.
- [ ] Test concurrency, crashes, restarts, and multiple processes if needed.

## 18. Self-Check

1. Which protected states differentiate thread safety from persistent data safety?
2. Why does `synchronized` not replace `FileChannel.force(true)`?
3. Why does `force(true)` not prevent two threads from reading the same value and overwriting each other?
4. If two repositories have two separate `ReentrantLock`s but write to the same file, what can happen?
5. Why must the entire read-modify-write sequence be locked?
6. What are the limitations of `volatile` and `AtomicInteger` when combined with file I/O?
7. When are both an in-JVM lock and `FileLock` needed?
8. Why should a request not be acknowledged as durably saved as soon as it enters the queue?
9. If publish succeeded but directory sync failed, what must be done before retrying?

Thread safety protects in-memory operations from race conditions; persistent data safety protects stored content and published state from storage errors and failures. For file persistence, both layers must work together: a shared lock encompasses the logical operation, while the writer executes the write, verify, force, publish, and recovery protocol. When the scope of each mechanism is clearly distinguished, the application can handle concurrent threads consistently while making accurate data-persistence guarantees.
