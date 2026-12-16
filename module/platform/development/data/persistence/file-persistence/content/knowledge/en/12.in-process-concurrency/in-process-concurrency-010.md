# Handling Cancellation, Timeouts, and Errors Inside Lock-Held Regions

When multiple threads update a data file concurrently, locks protect read-modify-write operations from threads overwriting one another's results. However, holding a lock also creates a region where errors, timeouts, or cancellation requests can occur. If a thread exits this region improperly, the lock can remain held forever; if a thread stops mid-update, data can be left in an ambiguous state.

In Java, task cancellation is normally **cooperative cancellation**: one thread sends an interrupt signal, while the running thread must check the signal and decide to stop at safe points. A timeout while waiting for a lock also differs from a timeout for the entire write operation. Once data publication has begun, the application must complete or recover the transaction rather than abandoning it arbitrarily.

This lesson places these concerns in the context of persistent file storage: multiple threads may concurrently read and update records; writes may include creating temporary files, syncing, verifying, backing up, and replacing target files. The goal is to guarantee locks are always released, errors are communicated clearly, and data remains recoverable after cancellation or failure.

After this lesson, learners can:

- Explain why an interrupt does not automatically release locks or safely halt a task.
- Choose between `lock()`, `lockInterruptibly()`, and `tryLock(timeout, unit)`.
- Distinguish a lock-wait timeout from an operation-wide deadline.
- Use `try/finally` to always release locks.
- Identify safe cancellation points before and inside lock-held regions.
- Handle I/O errors, publish errors, and indeterminate commit states.
- Retain journals, temporary files, or backups needed for recovery.
- Test cancellation, timeouts, exceptions, and multiple writers.

## 1. Why Does Cancellation Inside a Lock-Held Region Need Design?

Suppose an application updates `customer-001.json`. One thread acquires a lock, reads the current file, builds new content, and replaces the file. Meanwhile, another request wants to cancel the task because the user closed the screen or a wait budget expired.

If the updating thread stops immediately at an arbitrary line of code, several situations can happen:

- The thread acquired the lock but exited without unlocking; other threads wait forever.
- The temporary file was partially written without being verified.
- A backup was created without being marked complete.
- The target file was replaced, yet the journal has not recorded the commit.
- A cleanup exception masks the original I/O failure.
- A timeout applied only to lock waiting, yet the application assumed the whole operation was time-bounded.

Therefore, cancellation cannot be treated merely as calling `Future.cancel(true)`. The system must define safe stopping points, resources to close, transaction state to preserve, and how to recover if failure occurs at the commit step.

## 2. Locks Must Always Be Released

With `ReentrantLock`, a thread calling `lock()` or a successful `tryLock()` must call `unlock()` the exact matching number of times. The standard practice is placing `unlock()` inside `finally`:

    private final ReentrantLock lock = new ReentrantLock();

    void updateRecord() throws IOException {
        lock.lock();
        try {
            readModifyWrite();
        } finally {
            lock.unlock();
        }
    }

The `finally` block runs whether the method finishes normally, throws an exception, or returns early. This is the fundamental safeguard against locks staying held indefinitely when a branch forgets to unlock.

### 2.1. Unlock Only When Acquired Successfully

Never call `unlock()` if `tryLock()` returned `false`. The following pattern is wrong:

    if (lock.tryLock()) {
        updateRecord();
    }
    lock.unlock(); // Wrong: current thread may not own the lock

Place `unlock()` inside `finally` nested inside the branch that acquired the lock:

    if (!lock.tryLock()) {
        return;
    }
    try {
        updateRecord();
    } finally {
        lock.unlock();
    }

`ReentrantLock` is reentrant: the same thread can reacquire a lock it already owns. Each successful acquisition requires one unlock. Never let acquire and unlock counts get out of balance.

### 2.2. `synchronized` Also Releases the Monitor Automatically

With `synchronized`, the JVM automatically releases the monitor when the thread leaves the block or method, even when an exception occurs:

    synchronized (monitor) {
        updateRecord();
    }

However, `synchronized` provides no timed lock-wait API and is not interruptible while waiting to acquire the monitor. An interrupt does not cause a thread waiting on a monitor to exit. When timeouts or cancellation while waiting for a lock are needed, a `Lock` such as `ReentrantLock` is usually more suitable.

## 3. Task Cancellation in Java Is Cooperative

`Thread.interrupt()` sets the thread's interrupt status or wakes up certain blocking operations that support interruption. It does not forcibly halt a thread at arbitrary locations.

Example:

    worker.interrupt();

This call sends a signal. The worker thread must:

- Be inside a blocking operation that supports interruption; or
- Check interrupt status at an appropriate point; or
- Call an interruptible API such as `lockInterruptibly()`.

If the thread is executing ordinary Java code, a CPU loop, or a filesystem operation without interrupt guarantees, it may keep running until it checks status or the operation ends.

### 3.1. `Future.cancel(true)` Does Not Guarantee the Task Has Stopped

`Future.cancel(true)` requests interrupting the running thread if the task has already started. A `true` return means the cancellation request was accepted per `Future` state; it does not prove running code has stopped or the transaction was rolled back.

The application should not delete temporary files, backups, or journals solely because `cancel(true)` returned `true`. Let the task reach a safe stopping point and report its final state.

### 3.2. Do Not Use `Thread.stop`

Never use `Thread.stop()` to cancel a task holding a lock. Forcibly stopping a thread can leave objects in inconsistent states, bypass cleanup procedures, and break application invariants. Use interrupts, cancellation tokens, or deadlines checked at safe points.

### 3.3. `isInterrupted` and `interrupted` Differ

- `Thread.currentThread().isInterrupted()` checks interrupt status without clearing it.
- `Thread.interrupted()` checks the current thread's status and clears the interrupt flag.

Example:

    if (Thread.currentThread().isInterrupted()) {
        return CANCELLED;
    }

This check preserves the interrupt flag. By contrast:

    if (Thread.interrupted()) {
        throw new InterruptedException("Task was cancelled");
    }

`Thread.interrupted()` clears the flag before throwing the exception. This matches the convention of a method throwing `InterruptedException`: the interrupt state is represented by the propagating exception.

## 4. Choosing a Lock Acquisition Method Based on Cancellation Needs

`ReentrantLock` offers these common acquisition methods:

| API | Waits? | Timeout? | Cancellable while waiting? |
| --- | --- | --- | --- |
| `lock()` | Yes | No | No; call does not throw `InterruptedException` |
| `lockInterruptibly()` | Yes | No | Yes; throws `InterruptedException` |
| `tryLock()` | No | No | Does not wait so no interrupt needed to exit |
| `tryLock(time, unit)` | Yes | Yes | Yes; throws `InterruptedException` |

### 4.1. `lock()`

`lock()` waits until the lock is acquired. If the thread is interrupted while waiting, the call keeps waiting; once acquired, the interrupt status remains preserved. This fits when waiting does not need cancellation and the application wants to wait its turn.

Do not use `lock()` if users must be able to cancel quickly while waiting behind another writer.

### 4.2. `lockInterruptibly()`

`lockInterruptibly()` lets a thread exit waiting via `InterruptedException`:

    lock.lockInterruptibly();
    try {
        updateRecord();
    } finally {
        lock.unlock();
    }

If an interrupt occurs before or during the wait, the method throws `InterruptedException` and does not acquire the lock. Thus, the `try/finally` block starts only after acquisition succeeds.

### 4.3. `tryLock` with Timeout

`tryLock(timeout, unit)` waits at most the specified duration:

    boolean acquired = lock.tryLock(500, TimeUnit.MILLISECONDS);
    if (!acquired) {
        return UpdateResult.BUSY;
    }

    try {
        updateRecord();
        return UpdateResult.UPDATED;
    } finally {
        lock.unlock();
    }

If time expires before acquiring the lock, the method returns `false`. If interrupted while waiting, it throws `InterruptedException`. When it returns `false`, the thread does not own the lock and must not call `unlock()`.

### 4.4. Fair Locks Do Not Replace Timeouts

You can construct `ReentrantLock(true)` to request a fairer policy among waiting threads. Fairness can reduce starvation risk, but does not guarantee a maximum wait time. To bound waiting time, timed acquisition APIs are still required.

Additionally, zero-argument `tryLock()` does not respect the fairness queue in the same way blocking methods do; if fairness is a requirement, understand the exact behavior of the APIs used.

## 5. Lock-Wait Timeout Differs from Operation Deadline

A common design mistake is using `tryLock(1, SECONDS)` and assuming the update operation finishes within one second. This timeout bounds only how long the thread waits to acquire the lock. Once granted, reading files, creating backups, hashing, forcing, and publishing can take much longer.

Distinguish:

- **Lock wait timeout:** caps time spent waiting to enter the critical section.
- **Operation deadline:** the final point in time at which the task is allowed to start or continue safely cancellable steps.
- **I/O timeout:** caps time a specific I/O call can block; not all filesystem APIs offer this type of timeout.

### 5.1. Use a Monotonic Clock

To measure durations and deadlines within the same process, use `System.nanoTime()`. Never use `System.currentTimeMillis()` to measure timeouts because the system wall clock can be adjusted.

Example computing remaining time:

    long deadline = System.nanoTime() + timeoutNanos;

    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        return UpdateResult.TIMED_OUT;
    }

Comparing the difference between `deadline` and `nanoTime()` works for practical durations smaller than roughly half the 64-bit integer range. In applications, timeouts should be reasonable and not span hundreds of years.

### 5.2. Share the Same Deadline Across Multiple Waits

If a task waits on a lock, then waits on a semaphore or retry, do not grant the full initial timeout again at each step. Compute a single deadline and pass the remaining time:

    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        return UpdateResult.TIMED_OUT;
    }

    if (!lock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
        return UpdateResult.TIMED_OUT;
    }

If each step receives a fresh timeout, total elapsed time can far exceed the deadline requested by the caller.

### 5.3. Deadlines Do Not Automatically Interrupt I/O

After acquiring the lock, check the deadline before safely cancellable steps. However, a call to `Files.copy`, `Files.move`, or another filesystem operation can block longer than expected. Java NIO does not provide a general timeout across all `Files.*` operations.

`FileChannel` implements `InterruptibleChannel`. If a thread is interrupted while blocked in channel I/O, the channel may be closed and the operation may throw `ClosedByInterruptException` with the thread's interrupt flag set. Closing the channel from another thread can also cause waiting threads to receive `AsynchronousCloseException`. Do not extrapolate this behavior to every filesystem call or every provider.

If an I/O call has no interruptibility guarantee, application timeouts can only be checked before/after the call or rely on provider-specific mechanisms. Never claim I/O was cancelled merely because the caller stopped waiting for the result.

## 6. Defining Safe Cancellation Points

In a file update operation, not every point can stop the same way. Divide the transaction into phases and define invariants after each phase.

| Phase | Immediately cancellable? | Action to take |
| --- | --- | --- |
| Before acquiring lock | Yes | Return or throw cancellation |
| Waiting on interruptible lock | Yes | Let API throw `InterruptedException` |
| Lock held, no data changed yet | Yes | Exit via `finally`, unlock |
| Writing temporary file | Conditionally | Close resources, delete/quarantine temp |
| Temp file verified, not committed | Yes | Keep old version, clean temp if safe |
| Commit intent written or publish started | Should not abandon arbitrarily | Complete commit step or let recovery classify state |
| Publish completed | Do not roll back solely for late interrupt | Record commit, return updated state |

The critical transition is the **commit boundary**. Before that boundary, cancellation can generally discard the new version and keep the old version. After the boundary, the operation may have altered published state; determine the actual outcome and record commit or run recovery.

### 6.1. Check Cancellation Before Acquiring the Lock

If the request is already cancelled before starting, do not create temporary files or perform unnecessary I/O:

    if (Thread.currentThread().isInterrupted()) {
        throw new InterruptedException("Task was already cancelled");
    }

This check does not replace timed/interruptible locking; it simply avoids starting work when a cancellation signal is already present.

### 6.2. Check After Acquiring the Lock

A thread can receive an interrupt right after acquiring the lock. Check before beginning data modifications:

    lock.lockInterruptibly();
    try {
        if (Thread.interrupted()) {
            throw new InterruptedException("Cancelled before updating");
        }
        prepareAndCommit();
    } finally {
        lock.unlock();
    }

In the example, `Thread.interrupted()` clears the interrupt flag and throws the exception. If a method does not propagate `InterruptedException` to callers, consider restoring the flag with `Thread.currentThread().interrupt()` before returning.

### 6.3. Do Not Check Cancellation Between Indivisible Commit Steps

Do not mechanically insert interrupt checks after every line. If a sequence of operations must complete to maintain an invariant, checking mid-sequence can leave the transaction half-done.

For instance, after writing a `COMMITTING` journal entry and starting to swap the current pointer, an arriving interrupt should not cause the application to delete the journal or backup. Finish the commit if possible; if an operation fails, retain evidence for recovery.

## 7. Handling `InterruptedException` Properly

APIs such as `lockInterruptibly()`, `tryLock(timeout, unit)`, `Thread.sleep()`, and many waiting calls throw `InterruptedException`. When this exception is thrown, the interrupt status is typically cleared.

If the method can propagate the exception, declare it:

    UpdateResult update() throws InterruptedException, IOException {
        lock.lockInterruptibly();
        try {
            return doUpdate();
        } finally {
            lock.unlock();
        }
    }

If it cannot propagate the exception, restore the interrupt status:

    try {
        update();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return UpdateResult.CANCELLED;
    }

Never swallow the exception and continue working normally:

    try {
        lock.lockInterruptibly();
    } catch (InterruptedException e) {
        // Wrong: ignoring cancellation signal
    }

If an interrupt is ignored, callers may assume the task was cancelled while it keeps updating the file.

## 8. Handling Errors While Holding the Lock

An I/O error inside the critical section does not automatically release `ReentrantLock`. `finally` must still call `unlock()`. At the same time, the application must distinguish pre-commit errors from errors occurring after commit begins.

### 8.1. Pre-Commit Errors

If a failure occurs while creating or validating the temporary file, the old target file remains untouched. The application can:

1. Close streams/channels.
2. Leave the target file intact.
3. Delete or quarantine the temporary file.
4. Log and return the error to the caller.
5. Release the lock in `finally`.

Never delete backups or other staging data if they are needed by an ongoing recovery.

### 8.2. Errors During or After Commit

If `Files.move` or a publish operation throws an error, you cannot always deduce final state solely from the exception. The provider might have made partial changes before reporting an error, or the caller might have lost connection while state updated.

Keep the journal and related files. Whenever possible, compare the target's hash against the old and new hashes:

- Target matches old hash: the old version is still active.
- Target matches new hash: publish completed.
- Target matches neither: invalid state, recovery needed.
- Target missing while backup is valid: restore or roll forward per journal.

Never automatically delete temp/backup files in indeterminate state cases.

### 8.3. Cleanup Errors Must Not Mask the Primary Error

Suppose writing throws `IOException`, and then `Files.deleteIfExists(temp)` inside `finally` also throws an error. Without handling, the cleanup error masks the original root cause.

Add cleanup errors as suppressed exceptions:

    Throwable failure = null;
    try {
        writeAndPublish();
    } catch (IOException | InterruptedException
             | RuntimeException | Error e) {
        failure = e;
        throw e;
    } finally {
        try {
            cleanupTemporaryFiles();
        } catch (IOException cleanupError) {
            if (failure != null) {
                failure.addSuppressed(cleanupError);
            } else {
                throw cleanupError;
            }
        }
    }

This assumes `cleanupTemporaryFiles()` deletes only files definitely no longer needed for recovery. If the transaction entered an indeterminate commit state, cleanup must retain artifacts rather than deleting them.

## 9. Implementation Pattern: Lock-Wait Timeout

The following example bounds lock-wait time. Processing time inside the lock can still take longer:

    UpdateResult updateWithLockTimeout(
            byte[] content,
            long lockWait,
            TimeUnit unit)
            throws IOException, InterruptedException {

        boolean acquired = lock.tryLock(lockWait, unit);
        if (!acquired) {
            return UpdateResult.BUSY;
        }

        try {
            if (Thread.interrupted()) {
                throw new InterruptedException(
                    "Cancelled after acquiring lock"
                );
            }
            return writeAndPublish(content);
        } finally {
            lock.unlock();
        }
    }

The method returns `BUSY` when the lock cannot be acquired within the allowed time. If interrupted while waiting or right before processing, it propagates `InterruptedException` to the caller. Even if `writeAndPublish` throws `IOException`, the lock is still released.

## 10. Implementation Pattern: Deadline Across Cancellable Steps

A deadline can be passed into preparation steps. When time expires, stop before commit and leave the old version intact:

    static void checkDeadline(long deadlineNanos)
            throws TimeoutException {
        if (System.nanoTime() - deadlineNanos >= 0) {
            throw new TimeoutException("Update time expired");
        }
    }

A workflow can check at stages:

    checkDeadline(deadlineNanos);
    writeTemporaryFile(temp, content);

    checkDeadline(deadlineNanos);
    forceTemporaryFile(temp);

    checkDeadline(deadlineNanos);
    validateTemporaryFile(temp);

    // Commit starts here; do not cancel arbitrarily.
    writeCommitIntent();
    publishNewVersion();
    writeCommitComplete();

These functions illustrate ordering only. If an active call is blocked, a deadline does not interrupt it midway. Design I/O, size caps, retries, and providers appropriately so actual durations stay controllable.

If `TimeoutException` occurs before commit, temporary files can be cleaned up after closing resources. If timeout arrives after commit intent was written or publish started, never assume the transaction left data unchanged; read the journal and verify state.

## 11. Separating Preparation from Commit to Shorten Lock Hold Time

Avoid holding a lock during heavy CPU or I/O work when it can be safely separated. One way to structure this:

1. Read the current snapshot and version.
2. Serialize, validate schema, and create a separate temporary file outside the lock.
3. Acquire the lock with a timeout.
4. Re-read the current version under the lock.
5. If the version changed, reject or rebuild from the new data.
6. Write commit intent, publish, and verify.
7. Release the lock.

Temporary files must have unique names and never be treated as active. Upon entering the locked region, the writer must check optimistic version or hash to avoid publishing results computed from a stale snapshot.

Example:

    PreparedUpdate prepared = prepareOutsideLock(input);
    try {
        if (!lock.tryLock(250, TimeUnit.MILLISECONDS)) {
            return UpdateResult.BUSY;
        }
        try {
            if (!currentVersion().equals(prepared.expectedVersion())) {
                return UpdateResult.CONFLICT;
            }
            return commitPrepared(prepared);
        } finally {
            lock.unlock();
        }
    } finally {
        prepared.closeIfNotCommitted();
    }

`PreparedUpdate` is an application-defined type managing temporary files and metadata. `closeIfNotCommitted()` deletes the temporary file only when certain its ownership has not been handed off to recovery. If commit ends in an indeterminate state, mark artifacts to be retained.

Separating phases shortens lock duration, but cannot be applied blindly. If preparation depends on old file contents, verify the version/hash under the lock before committing.

## 12. Do Not Hold Locks While Waiting on Unnecessary Work

Long lock hold times increase contention and timeout risk. Avoid:

- Calling network APIs or waiting for user responses inside locked regions.
- Calling `Thread.sleep()` for retry backoff while still holding a lock.
- Waiting on a `Future` whose task needs that same lock to finish.
- Hashing the entire data store when only a single record needs verification.
- Holding a lock while compressing or transferring backups to remote storage when an immutable snapshot can be used.

When retrying, release the lock before backing off, then retry with the remaining deadline. For consistent backups, capture a snapshot or retain an immutable version instead of locking the entire store during transfer.

## 13. Deadlocks and Multi-Lock Acquisition Order

Timeouts and cancellation do not replace lock ordering design. Two threads can deadlock if they acquire multiple locks in opposite orders:

- Thread A acquires the customer lock and waits for the index lock.
- Thread B acquires the index lock and waits for the customer lock.

To reduce risk:

- Enforce a global order when acquiring multiple locks.
- Keep locked regions small.
- Avoid calling callbacks or external code while holding locks.
- Use timed acquisition when needing an escape from long waits.
- Log thread and lock info when timeouts occur.

When using multiple locks, if the next lock cannot be acquired, release already-held locks in reverse order and retry outside the locked region. Never keep waiting while holding a partial set of locks if the protocol could form a deadlock cycle.

## 14. In-JVM Locks and Inter-Process Locks

`ReentrantLock` only coordinates threads using the same lock object within the same JVM. It does not stop another Java process or external program from modifying the same file.

Java's `FileLock` coordinates access at the file level per OS/provider capabilities. File locks may be advisory; every process must obey the same protocol. Some network filesystems have differing lock behavior.

If an application must protect data against both multiple threads and multiple processes, two coordination layers may be required:

1. In-JVM locks to coordinate threads.
2. File locks or an inter-process protocol to coordinate processes.

Never acquire the two locking layers in different orders across code paths. Define a consistent acquisition order to avoid deadlocks.

When a thread is interrupted while waiting in `FileChannel.lock()`, the channel lock call can throw `FileLockInterruptionException` and close the channel per NIO's interruptible channel contract. Close resources and handle lock state per the API; never use a `ReentrantLock` as if it replaced an inter-process file lock.

## 15. Testing Cancellation, Timeouts, and Errors

Tests should prove both lock state and data state after every scenario.

### 15.1. Testing Lock Waiting

- One thread holds the lock; a second thread calls `tryLock(timeout)` and gets `false`.
- One thread waits via `lockInterruptibly()` and is interrupted.
- One thread waits on a timed lock and is interrupted before the timeout expires.
- After each case, verify the thread that did not acquire the lock never calls `unlock()`.
- Verify the owning thread still releases the lock in `finally`.

### 15.2. Testing Errors Inside the Locked Region

- Reading the file throws `IOException`.
- Writing the temporary file fails mid-way.
- `force(true)` throws an error.
- Parsing or checksum validation of the temporary file fails.
- Creating backup fails.
- Publish throws an error or produces an indeterminate outcome.
- Cleanup also throws an error while a primary failure already exists.

After each test, verify another thread can acquire the lock and the target file is in a valid state or marked as needing recovery.

### 15.3. Testing Cancellation at Every Point

- Before acquiring the lock.
- While waiting for the lock.
- After acquiring the lock but before creating temp.
- While writing temp.
- After temp is verified but before commit.
- After writing commit intent.
- During or immediately after publish.

Expectations vary by cancellation point. Before commit, the old version must remain intact. Once commit starts, the journal and hashes must allow determining whether the old or new version is active.

### 15.4. Testing Deadlines

- Lock is not granted before the lock-wait timeout.
- Task hits deadline during preparation; does not publish.
- Task hits deadline after commit intent; recovery resolves the outcome.
- Multiple retries share one deadline without resetting the timeout each time.
- A slow I/O call demonstrates that lock timeout does not bound I/O duration.

### 15.5. Testing Multiple Writers

Run two or more writers updating the same record concurrently. Verify:

- Zero lost updates outside policy.
- Version/hash is rechecked before commit.
- Temporary files are never shared.
- Backups are never overwritten.
- Locks are released when a writer is interrupted or throws an exception.
- Readers never observe half-written content.

## 16. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Calling `unlock()` outside `finally` | Exceptions leave lock held | Place `unlock()` in `finally` after acquisition |
| Calling `unlock()` when `tryLock()` returns `false` | `IllegalMonitorStateException` | Unlock only inside the successful acquisition branch |
| Using `lock()` when wait cancellation is needed | Interrupt does not abort wait | Use `lockInterruptibly()` or timed `tryLock` |
| Assuming `cancel(true)` immediately halts task | Task may keep running | Design cooperative cancellation |
| Using lock timeout as operation timeout | I/O can overrun limit | Pass a deadline and check at safe points |
| Catching and ignoring `InterruptedException` | Task continues unintentionally | Propagate or restore interrupt flag |
| Cancelling mid-commit | Target/journal may become inconsistent | Define commit boundaries and recovery |
| Deleting temp/backup on ambiguous failure | Loss of recovery evidence | Retain artifacts when commit is indeterminate |
| Holding lock while sleeping/retrying | Increases contention or deadlocks | Release lock before backoff |
| Using `ReentrantLock` for multiple processes | Other processes still edit file | Add file locks or inter-process protocol |

## 17. Principles to Remember

- Always release `ReentrantLock` in `finally` after successful acquisition.
- `synchronized` releases monitors automatically, yet lacks timeouts and interruptible acquisition.
- Interrupts are cooperative signals; `Future.cancel(true)` does not prove a task has stopped.
- Use `lockInterruptibly()` or `tryLock(timeout, unit)` when waiting must be cancellable.
- Lock acquisition timeouts limit only lock wait time, not I/O duration.
- Use `System.nanoTime()` for deadlines and pass remaining time across steps.
- Check cancellation at safe points, especially before commit.
- Once commit starts, complete it or let recovery resolve state; never delete artifacts blindly.
- Propagate `InterruptedException` to callers or restore the interrupt flag if propagation is impossible.
- Preserve primary errors and attach cleanup errors as suppressed exceptions.
- Keep locked regions short; prepare outside locks when possible and re-verify versions before commit.
- `ReentrantLock` protects within a JVM; `FileLock` handles inter-process coordination within provider limits.
- Test timeouts, interrupts, I/O failures, commit ambiguity, and multiple writers.

Handling cancellation, timeouts, and errors properly ensures lock-held regions always have clean exit paths. When locks are released with discipline, cancellation points align with transaction boundaries, and journals support recovery, the application keeps protecting data even when update tasks fail to finish as planned.
