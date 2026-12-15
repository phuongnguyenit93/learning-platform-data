# Asynchronous File Channels in Java: File Region Locking and Completion Error Handling

## 1. Real-World Problem: Multiple Processes Accessing the Same File

A Java application stores fixed-size records in the same binary file `records.bin`. Process A is updating the beginning of the file, while another process might also read or write this file. Creating an `AsynchronousFileChannel` lets the program **initiate asynchronous I/O operations**, yet **does not automatically guarantee** that two processes will not modify the same byte range or that operations complete in the desired order.

When a protocol is needed to coordinate file access with other programs, Java NIO.2 enables:

- Requesting an **exclusive** or **shared** lock on a specific byte region.
- Using `AsynchronousFileChannel.lock(...)` to request a lock as **`Future<FileLock>`** or **`CompletionHandler<FileLock,A>`**.
- Using `tryLock(...)` when wanting to **attempt acquiring a lock immediately**, without waiting for another process's lock to be released.
- Distinguishing errors thrown **immediately at method invocation** from errors of the **asynchronous completion operation**.
- Holding and **releasing the `FileLock` object** across the right lifecycle, even when callbacks or business tasks fail.
- Handling timeouts, channel closing, I/O errors, overlapping locks, cancellation, and OS limitations.

These APIs have existed since **Java 7**, remain supported in modern JDKs, and do not belong to deprecated knowledge. The demo program in this lesson uses **JDK 17+**, compiled with `javac --release 17 -Xlint:all -Werror` and actually tested.

**Core idea:** file region locking is a **coordination contract for access with other programs**, not an automatic mutex protecting threads within the same JVM, nor a data-writing transaction. You must handle **both receiving success/failure results** and the **lock-release lifecycle**.

## 2. Roles of `AsynchronousFileChannel`, `FileLock`, and `CompletionHandler`

| Component | Role | Typical Members / Values |
| --- | --- | --- |
| `AsynchronousFileChannel` | Channel for positional reading/writing and asynchronous file lock requests | `open`, `read`, `write`, `lock`, `tryLock`, `close` |
| `FileLock` | Token representing an acquired lock on a file region | `position()`, `size()`, `isShared()`, `isValid()`, `release()` |
| `Future<FileLock>` | Represents the future result of a `lock` request | `get()`, `get(timeout,unit)`, `cancel()` |
| `CompletionHandler<FileLock,A>` | Receives result or failure cause when lock operation completes | `completed(FileLock,A)`, `failed(Throwable,A)` |
| `attachment` | Context data passed by caller, returned unchanged in callback | Task name, request ID, state container object |
| `OverlappingFileLockException` | Overlapping lock error in the same JVM or pending overlapping lock request | Typically thrown synchronously when calling `lock`/`tryLock` |
| `ExecutionException` | Wraps asynchronous operation failure when calling `Future.get()` | Inspect `getCause()` to determine underlying error |

`AsynchronousFileChannel` does not maintain a shared **current file position** like some usages of `FileChannel`: read/write operations take **explicit byte positions**. File region locking likewise takes `position` and `size` in bytes; do not base them on character offsets in a Java string.

### 2.1. Opening the channel with appropriate permissions

```java
import java.nio.channels.AsynchronousFileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("records.bin");

try (AsynchronousFileChannel channel =
        AsynchronousFileChannel.open(
                file,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {
    // Request locks and operate on the file within this scope.
}
```

This is an **illustrative in-method snippet with `IOException` handling**, assuming the file exists and the provider supports asynchronous file channels. `Path.of` was added in Java 11; Java 7/8 can use `Paths.get`. Having both READ and WRITE options lets the example request shared or exclusive locks; however, **providers and operating systems may impose restrictions**.

If the channel is opened only with `READ` and an **exclusive** lock is requested, `lock` usually throws `NonWritableChannelException`. If opened only with `WRITE` and a **shared** lock is requested, it may throw `NonReadableChannelException`. Choose open options matching the lock type actually needed.

## 3. File Region Locks Are Defined by Byte Offset and Length

Key overload:

```java
Future<FileLock> future =
        channel.lock(position, size, shared);
```

Three parameters:

- `position`: starting position from **byte 0**, type `long`, must be non-negative.
- `size`: length of the locked region in **bytes**, type `long`, must be non-negative.
- `shared`: `true` to request a shared lock; `false` to request an exclusive lock.

For positive length, picture the region as **half-open `[position, position + size)`**.

```text
Bytes:       0   1   2   3   4   5   6   7   8   9
Lock A:     [0--------------4)
Lock B:                     [4--------------8)
Lock C:             [2------5)
             A and B: non-overlapping
             A and C: overlap on bytes 2, 3
```

If lock A covers `[0,4)`, a region starting at `4` does not overlap because **they share no bytes**. However, `[2,3)` overlaps A.

### 3.1. Lock region may extend beyond end of file

`FileLock` records the **requested region**, not necessarily only bytes currently present in the file. A 16-byte file can still have a lock requested starting past byte 16 if the provider permits. Hence, never use `FileLock.size()` as "current file size".

That is why you must distinguish:

- `channel.size()`: current file size (in bytes), which may change.
- `lock.position()`: starting byte of the locked region.
- `lock.size()`: size of the **locked region**, not the file size.
- `lock.isValid()`: whether the lock remains valid.

### 3.2. Special case `size == 0`

For `lock(position,size,shared)` or `tryLock(position,size,shared)`, `size = 0` means requesting a lock **from the given position to the end of the file**, even if the file later grows or shrinks — **not** locking an empty region. This is counterintuitive yet critical under the API contract.

```java
Future<FileLock> tail =
        channel.lock(100L, 0L, false);
```

This is an illustration inside a method with `channel` opened for WRITE. Do not call `tail.get()` unboundedly on request-handling threads without a timeout policy; once acquired, the `FileLock` must be released.

### 3.3. Locking the entire file

`channel.lock()` is equivalent to requesting an **exclusive lock** over the region:

```java
channel.lock(0L, Long.MAX_VALUE, false);
```

And the callback overload `channel.lock(attachment,handler)` is equivalent to locking the whole file with that configuration. When locking the entire file, remember this can block other cooperating processes for a long time; in systems needing better concurrency, smaller region locks may be more suitable.

### 3.4. Invalid argument values

Java may throw `IllegalArgumentException` **immediately at call time** if:

- `position < 0` or `size < 0`.
- The sum `position + size` is invalid per API rules, e.g., overflowing `long` range.

Do not take values from untrusted sources and pass them directly to `lock` without validation. You can use `Math.addExact` if checking addition in business logic, while still honoring the lock contract for `size==0`.

## 4. Shared vs Exclusive: How Lock Requests Differ

| Type | `shared` | Channel Open Requirement | Typical Coordination Contract |
| --- | --- | --- | --- |
| **Exclusive** | `false` | Channel opened for **WRITE** | Prevents other cooperating programs from acquiring overlapping locks, whether shared or exclusive |
| **Shared** | `true` | Channel opened for **READ** | Multiple readers can acquire overlapping shared locks; an exclusive writer will wait or fail |
| **Unlocked** | Do not call lock | Per I/O operations | No coordination mechanism from the file-lock API |

### 4.1. Shared locks are not always supported by the platform

Some systems do not support shared file locks and may **convert a shared request into an exclusive lock**. Therefore, after `lock` completes, check `lock.isShared()` to see the **actual lock type granted**, instead of assuming passing `shared=true` guarantees the OS granted a shared lock.

### 4.2. Locks should generally be treated as advisory

Java's file locking API maps to native OS mechanisms. In some places locks are **advisory** — programs must voluntarily follow the protocol. In other places locks may exert **mandatory** enforcement on certain operations. Java recommends **programming for the advisory model** for more consistent cross-platform behavior.

This means:

- A file lock is not a security wall against programs intentionally ignoring the protocol.
- A file lock **does not encrypt** or authenticate data.
- Another application not honoring locking can still modify the file on platforms supporting only advisory locks.
- Locking behavior on network filesystems, shared storage, or mapped files may vary.
- Even with locks, the application must still verify read/written bytes and handle I/O errors.

### 4.3. Do not use file locks to synchronize threads within the same JVM

File locks in Java are held **on behalf of the entire JVM**, not per individual `Thread`. Java also **forbids overlapping file locks on the same file within one JVM**, even if created through different channels.

Consequently, two threads in the same JVM needing to synchronize a variable or byte range **must use an appropriate in-process synchronization mechanism**, such as `Lock`, `synchronized`, `Semaphore`, queues, or an ownership model. File locks are for coordinating with external processes, not replacing internal mutexes.

## 5. `Future<FileLock>` Style: Acquiring and Releasing Results

Overload:

```java
Future<FileLock> future = channel.lock(0L, 4L, false);
```

**Initiates a request** for an exclusive lock on `[0,4)` and returns `Future<FileLock>`. When the method returns, do not assume the lock has already been acquired.

Use `get` to wait for the result:

```java
import java.nio.channels.FileLock;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

Future<FileLock> future = channel.lock(0L, 4L, false);

FileLock lock = future.get(5, TimeUnit.SECONDS);
try (lock) {
    System.out.println("Locked region " + lock.position());
}
```

This is an illustrative snippet inside a method handling **`InterruptedException`, `ExecutionException`, and `TimeoutException`**, in addition to synchronous errors that may occur when starting the lock. The `try (lock)` syntax with an already-declared variable was introduced in **Java 9**; on Java 7 you can use `try (FileLock held = future.get())` with appropriate exception/initialization structure.

### 5.1. `Future.get()` differs from `channel.lock()`

- `channel.lock(...)` may **quickly return a `Future`** while the operation is still pending.
- `future.get()` may **block the calling thread** waiting for the lock.
- `future.get(timeout,unit)` bounds the **caller's wait time**, without guaranteeing the underlying operation is cancelled upon expiration.
- `future.get()` returns `FileLock` upon successful completion.
- If the asynchronous lock operation fails, `get()` throws **`ExecutionException`**, with the cause inside `getCause()`.
- If the waiting thread is interrupted, `get()` can throw **`InterruptedException`**.
- If the Future was cancelled, `get()` can throw **`CancellationException`**.

### 5.2. Error-handling pattern with `Future`

```java
try {
    FileLock lock = future.get(5, TimeUnit.SECONDS);
    try (lock) {
        useProtectedRegion(); // Application-defined method.
    }
} catch (java.util.concurrent.ExecutionException ex) {
    Throwable cause = ex.getCause();
    reportAsyncFailure(cause); // Application-defined method.
} catch (java.util.concurrent.TimeoutException ex) {
    reportTimeout(ex); // Application-defined method.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    reportCancellation(ex); // Application-defined method.
}
```

This is **non-standalone illustrative code** because `future` and the three business handlers must be defined, and synchronous initiation errors must also be controlled. The learning point is to **separate error categories**, rather than collapsing them into a single "cannot open file" message.

### 5.3. Timeout does not mean the lock request ended

`get(5,SECONDS)` throwing `TimeoutException` only means **the caller waited more than 5 seconds**. The lock request may still be pending and **later acquire the lock**. If code drops the reference to the Future, when the operation completes a lock may remain unreleased.

You need an ownership and cleanup policy:

1. Track still-pending requests.
2. Decide whether to call `future.cancel(...)` or close the channel according to that task's lifecycle.
3. Understand asynchronous I/O cancellation is implementation-dependent; **do not assume `cancel` cleanly revokes native locks immediately**.
4. Ensure that if the operation still succeeds after a timeout/cancel race, the `FileLock` is received and released by its true owner.
5. Avoid closing a channel shared by other tasks just to resolve a local timeout.

This is a **real lifecycle design problem** that cannot be solved by a simple `catch (TimeoutException) { return; }` when resources have been or are being granted.

## 6. `CompletionHandler<FileLock,A>` Style: Receiving Asynchronous Completion

API:

```java
channel.lock(
        position,
        size,
        shared,
        attachment,
        new CompletionHandler<FileLock, String>() {
            @Override
            public void completed(FileLock lock, String label) {
                // Own the newly granted lock: process and release.
            }

            @Override
            public void failed(Throwable error, String label) {
                // Lock operation completed with failure.
            }
        });
```

This is **illustrative code**, not standalone since `channel`, `position`, `size`, `shared`, and success/failure handling must be provided. The attachment type `A` is chosen by the application; the example uses `String` for simplicity.

### 6.1. `completed(FileLock,A)`

When the lock request completes **successfully**, the callback receives a `FileLock`. That object is a **resource that must be released**, not just a value to print to the console.

Handling pattern:

```java
@Override
public void completed(FileLock lock, String requestId) {
    try (FileLock owned = lock) {
        System.out.println("Lock acquired for " + requestId);
        // Schedule protected processing per contract here.
    } catch (IOException ex) {
        // Release/cleanup may fail: report error to owner.
    }
}
```

This is an illustrative method inside a class implementing `CompletionHandler<FileLock,String>`. In practice, offload long work to managed threads/tasks, yet **do not release the lock before the protected work genuinely finishes**. If the callback merely puts data on a queue and releases immediately, downstream threads are no longer protected by the lock.

### 6.2. `failed(Throwable,A)`

If the **asynchronous I/O operation** fails to acquire the lock due to an error reported at completion, callback:

```java
@Override
public void failed(Throwable error, String requestId) {
    System.err.println("Lock failed: " + requestId
            + ", type=" + error.getClass().getSimpleName());
    // Notify caller via appropriate CompletableFuture/queue/state.
}
```

This is an illustrative method inside a callback class. Since `failed` receives `Throwable`, classify the error and propagate the cause to the task management layer. Do not merely log and leave the caller waiting indefinitely without a result.

**Important:** `failed` is not the only place errors can surface. Argument violations, channel mode errors, or same-JVM lock conflicts can be **thrown synchronously when calling `channel.lock(...)`**, before the callback is even registered.

### 6.3. Which thread does the callback run on?

`AsynchronousFileChannel` is associated with a thread pool serving completion handlers. Callbacks typically run on a thread from that pool; do not assume it is the thread that called `lock`, an HTTP request thread, or a fixed UI thread.

Therefore:

- Variables shared between callback and caller require synchronization/thread-safe structures.
- Do not block the callback for long because it can stall dispatching other completions.
- Do not mutate UI elements directly from the callback if the framework requires a dedicated UI thread.
- Do not rely on callback order matching operation initiation order.
- When using a custom pool, the owner must manage shutdown timing and overload handling.

### 6.4. Managing exceptions thrown by **callback code itself**

If `completed` is invoked and **application code inside the callback** throws an exception, that **does not guarantee** the provider will invoke `failed` again for the same operation. The callback must have `try/finally` to release resources and report errors through the application's state channel.

In this lesson's test program, the callback uses `CountDownLatch` and `AtomicReference` to:

- Signal the coordinator thread that the callback has finished running.
- Capture the outcome or failure cause, including errors during release.
- Avoid depending on scheduler ordering.
- Avoid infinite waits via a 5-second timeout.

## 7. Distinguishing Request-Initiation Errors from Completion Errors

This is the area most prone to severe bugs.

| When? | Example | Where Can the Error Surface? |
| --- | --- | --- |
| **Immediately on calling `lock`** | `position < 0`, `size < 0`, invalid range sum | Synchronous `IllegalArgumentException` |
| **Immediately on calling `lock`** | Request overlaps lock held/pending by JVM | Synchronous `OverlappingFileLockException` |
| **Immediately on calling `lock`** | Requesting exclusive on channel without WRITE | Synchronous `NonWritableChannelException` |
| **Immediately on calling `lock`** | Requesting shared on channel without READ | Synchronous `NonReadableChannelException` |
| **After successful initiation** | Native I/O/lock acquisition encounters error | `CompletionHandler.failed(Throwable,A)` or `Future.get()` wrapping `ExecutionException` |
| **While waiting on `Future.get()`** | Waiting thread is interrupted | `InterruptedException` from `get()` |
| **While waiting on `Future.get(timeout)`** | Caller's wait deadline expires | `TimeoutException` from `get()` |
| **Future cancelled** | Consumer calls `get` on cancelled Future | `CancellationException` |
| **Closing channel while operation pending** | `channel.close()` while lock unfinished | Async operation may fail with `AsynchronousCloseException` |
| **After obtaining `FileLock`** | `release`/`close` of lock encounters I/O error | `IOException` on release operation |

**Do not write**:

```java
channel.lock(position, size, false, requestId, handler);
// And assume handler.failed() will catch every error of the call.
```

because several exceptions are **synchronous**. To classify properly, wrap request initiation in `try/catch`, **and** handle `failed`/`completed` inside the handler.

### 7.1. Example handling synchronous errors before callback

```java
try {
    channel.lock(0L, 4L, false, "task-1", handler);
} catch (OverlappingFileLockException ex) {
    // Same JVM already holds or has pending overlapping lock.
    // Do not assume callback.failed was or will be called.
} catch (IllegalArgumentException ex) {
    // Position/size range calculation error.
} catch (NonWritableChannelException ex) {
    // Channel open mode does not permit exclusive lock.
}
```

This is an illustrative snippet with `channel`, `handler`, and appropriate imports. You still need failure-handling policy at the call layer, including knowing whether the request was initiated, without retrying infinitely.

### 7.2. With Future, inspect cause

```java
try {
    FileLock lock = future.get();
    try (lock) {
        // Protected work.
    }
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    // Classify cause: I/O, closed channel, etc.
}
```

This is an illustrative snippet inside a method declaring `throws InterruptedException` or catching it. Do not match `ExecutionException.getMessage()` as a fixed string: the cause itself is the technical data to handle.

### 7.3. Channel-close error scenario

If an asynchronous operation is still **pending** and the channel is closed, per the asynchronous channel contract the operation may complete with **`AsynchronousCloseException`**.

However, if the channel was **already closed before initiation** or an argument error occurred earlier, the error can surface at a different time depending on API/provider. Do not write flaky tests that intentionally close the channel "exactly 1 ms after lock" and hardcode a single exception type. To test a callback's `failed` branch, unit-test by **invoking the callback directly with a synthetic error**, while separately integration-testing real filesystem errors.

## 8. `tryLock(...)`: Trying to Acquire a Lock Immediately Without Waiting

`AsynchronousFileChannel.tryLock` is **not** an asynchronous I/O call. It tries to acquire the lock immediately per contract:

```java
FileLock lock = channel.tryLock(0L, 4L, false);
if (lock == null) {
    // Another program holds an overlapping lock: cannot acquire immediately.
} else {
    try (lock) {
        // Protected work.
    }
}
```

This is an illustrative snippet inside a method handling `IOException` and any synchronous errors that may occur.

### 8.1. Different-JVM case

When **another program** holds an overlapping lock, `tryLock` can return `null` instead of waiting. This is genuine lock contention between processes. However, the filesystem and OS can still produce `IOException` or platform constraints.

### 8.2. Same-JVM case

If the JVM **already holds an overlapping lock** or has a pending overlapping request, `tryLock` typically throws **`OverlappingFileLockException`**, rather than returning `null`. Reason: Java forbids **overlapping locks within the same process**, even across two different threads or channel objects.

### 8.3. Two semantics must not be conflated

| Result | Meaning |
| --- | --- |
| Valid `FileLock` | Lock acquired: must have an owner and must be released |
| `null` | Could not acquire immediately because another program holds an overlapping lock |
| `OverlappingFileLockException` | Conflict with a held/pending lock in the same JVM |
| `IOException` / `ClosedChannelException` | I/O or channel/lifecycle error |
| `IllegalArgumentException` | Invalid lock range |

Do not write a delay-free `while (tryLock(...) == null) { }` loop: it causes a **busy loop**, burns CPU, and can starve other work. Use retry with backoff, deadlines, and cancellation if business logic needs to wait.

## 9. Region Overlap and `FileLock.overlaps`

`FileLock.overlaps(candidatePosition,candidateSize)` returns a boolean indicating whether the queried region overlaps by at least **one byte** with the region represented by the lock.

```java
FileLock lock = /* successfully acquired lock */;

boolean inside = lock.overlaps(2L, 1L);
boolean nextTo = lock.overlaps(4L, 1L);
```

This is an illustrative snippet where `lock` represents `[0,4)`. Then `inside == true` and `nextTo == false`. Do not rely on `overlaps` checks on an object to replace lock-region allocation logic across threads, because state can change concurrently.

### 9.1. Two non-overlapping locks can coexist

Example on the same file:

```text
Future lock A:   [0, 4)       exclusive
Handler lock B:  [4, 8)       exclusive
```

The locks share no bytes, so they are not prohibited by the same-JVM overlap rule. The complete program below uses these exact two regions and verifies the callback is invoked successfully.

### 9.2. Overlapping regions are rejected within the same JVM

While lock A `[0,4)` is still valid, calling `channel.tryLock(2L,1L,false)` throws `OverlappingFileLockException` in the test environment and per the overlap-checking contract. An external process is not needed for this error to occur.

**Do not immediately retry the exact same region without changing state**: if thread A still holds the lock, thread B in the same JVM will keep receiving exceptions. You need an internal protocol specifying who owns which region and when it is released.

## 10. `FileLock` Lifecycle and Ownership

A `FileLock` starts valid upon successful acquisition. It remains valid until:

- The application calls `lock.release()` or `lock.close()`.
- The channel used to acquire the lock is closed.
- The JVM terminates.
- Or an applicable condition invalidates the lock per environment contract.

Use:

```java
try (FileLock lock = channel.lock(0L, 4L, false).get()) {
    // Perform only the lock-protected work within this scope.
}
```

This is an illustrative snippet in a method handling `InterruptedException` and `ExecutionException`, along with lock initiation errors. `FileLock` implements `AutoCloseable`; exiting the block calls `close()`, which calls `release()`.

### 10.1. Releasing locks is mandatory even when code errors

If processing inside the locked region throws an exception and you lack `finally`/`try-with-resources`, the lock can remain held longer than intended. Consequences include other processes continuing to wait or the application hitting overlap errors when re-requesting that region.

A safe principle:

1. Request the lock.
2. On success, **hand over ownership** explicitly to an object/task.
3. Wrap protected processing in `try-with-resources` or `finally` guaranteeing release.
4. If release fails, report the error; do not assume the lock was cleaned up.
5. Do not keep locks alive for the server's entire lifetime by forgetting to close channels.

### 10.2. Closing the channel affects locks

`channel.close()` invalidates locks acquired through that channel. While an async lock is pending, closing also affects the completion outcome.

Do not proactively close a channel from one callback just to clean up one lock if the channel serves other tasks. Conversely, when the owner closes the channel during shutdown, tasks must know their lock I/O can no longer proceed as before.

### 10.3. One file, one dedicated lock channel is easier to control

On **some operating systems**, closing **any channel** pointing to a file can release **all locks held by the JVM** on that file, even locks acquired via another channel. Java recommends using **a single channel to own locks on a given file** within a program whenever feasible.

This is a critical note when multiple components in an application open the same file. Closing an "unrelated" channel can affect lock coordination on certain platforms.

### 10.4. `acquiredBy()` and `channel()`

`FileLock.acquiredBy()` returns the channel that granted the lock as a `Channel`, working for both `FileChannel` and `AsynchronousFileChannel`.

`FileLock.channel()` returns a `FileChannel` and may be **`null` if the lock came from `AsynchronousFileChannel`**. When handling locks from an async channel, use `acquiredBy()` rather than relying on `channel()`.

### 10.5. Do not use `isValid()` as a race-prevention mechanism

`isValid()` reflects state at the moment of the call. Another thread can close the channel right after you check `isValid()==true`. Therefore, I/O operations must still handle runtime errors; pre-checking validity does not replace synchronization protocols and ownership.

## 11. Cancellation, Timeouts, Shutdown, and Pending Tasks

### 11.1. Caller timeout

When calling `future.get(5,SECONDS)`:

- If the lock completes before the deadline, you receive `FileLock`.
- If it expires, `TimeoutException` only states the caller did not receive the result within that period.
- The Future and native operation **may still continue**.
- You must decide whether to keep tracking, cancel, or close the channel according to ownership.

When using callbacks, you can set an external deadline, mark the request expired, and **if `completed` arrives late, release the lock immediately or transfer it to the proper owner**. Never drop references to a granted lock.

### 11.2. Cancelling a Future

`Future.cancel(boolean mayInterruptIfRunning)` can cause waiting threads to receive `CancellationException`, while the effect on the underlying asynchronous operation depends on the implementation. Some post-cancellation channel states can be affected in provider-dependent ways.

Do not make a general promise that `cancel(true)` immediately releases every native lock or stops every callback on cue. Design cleanup and test on your actual JDK and filesystem.

### 11.3. Channel shutdown

When closing `AsynchronousFileChannel`:

- Outstanding async operations may complete with `AsynchronousCloseException`.
- Existing `FileLock`s granted through the channel become invalid.
- Callbacks may execute on the thread pool to report completion; do not assume the thread calling `close` executes all callbacks itself.
- Business tasks must handle "lock not acquired / lock lost / operation cancelled" states per service contract.

If the application must ensure accepted tasks finish before shutting down, include a mechanism to **wait for tasks/workers**, rather than merely calling `channel.close()`.

### 11.4. Do not use file locks as a replacement for transactions

File locks can coordinate with other programs following a protocol, yet do not guarantee:

- Every write is atomic or will roll back if the process crashes.
- Buffers are automatically flushed to the device on release.
- Readers see the file at a single immutable version across all OSes.
- Threads within the same JVM cannot corrupt data if uncoordinated.

If durability is required, consider `channel.force(true/false)` per contract, logs/checksums, and publish/snapshot workflows. **`force`, file locks, and transactions are distinct mechanisms**.

## 12. Complete Java 17+ Example Compiled and Executed

The program `AsyncRegionLockDemo` is designed to demonstrate **both completion styles succeeding** and several deterministic error categories **without depending on random timing of cross-process contention**:

1. Create a temporary directory and a 16-byte temporary binary file.
2. Open `AsynchronousFileChannel` with READ and WRITE.
3. Request exclusive lock `[0,4)` via `Future<FileLock>`, waiting up to 5 seconds.
4. Check `isValid/position/size/isShared` and `overlaps` against an overlapping region and an adjacent region.
5. Attempt `tryLock` on overlapping region `[2,3)` in the same JVM; catch `OverlappingFileLockException`.
6. Request a lock on **non-overlapping** region `[4,8)` via `CompletionHandler<FileLock,String>`. The `completed` callback releases the lock and records the result.
7. After releasing the first lock, `tryLock(0,4,false)` succeeds again.
8. Verify invalid parameter `position=-1` throws `IllegalArgumentException` immediately at call time.
9. Directly invoke the `failed` callback with a test-constructed `IOException` to verify the error branch — **this is a simulated callback unit test, not a real OS I/O error**.
10. Open a READ-only channel and request an exclusive lock; receive `NonWritableChannelException` synchronously.
11. Close channels/locks and clean up all temporary fixtures.

**Real-lock output lines** are verified on the default Windows filesystem; the `failed` error path is verified using **deliberately simulated input**, avoiding ACL tampering or launching another process for nondeterministic contention.

Create file **`AsyncRegionLockDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.channels.CompletionHandler;
import java.nio.channels.FileLock;
import java.nio.channels.NonWritableChannelException;
import java.nio.channels.OverlappingFileLockException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class AsyncRegionLockDemo {
    private static void check(boolean value, String reason) {
        if (!value) throw new AssertionError(reason);
    }

    private static final class LockHandler
            implements CompletionHandler<FileLock, String> {
        final CountDownLatch done = new CountDownLatch(1);
        final AtomicReference<String> outcome =
                new AtomicReference<>("pending");
        final AtomicReference<Throwable> failure = new AtomicReference<>();

        @Override
        public void completed(FileLock lock, String attachment) {
            try (FileLock owned = lock) {
                check(owned.isValid(), "lock must be valid");
                check(owned.position() == 4L && owned.size() == 4L,
                        "handler region");
                outcome.set("completed:" + attachment);
            } catch (Throwable error) {
                failure.set(error);
                outcome.set("cleanup-failed:" + attachment);
            } finally {
                done.countDown();
            }
        }

        @Override
        public void failed(Throwable error, String attachment) {
            failure.set(error);
            outcome.set("failed:" + attachment + ":"
                    + error.getClass().getSimpleName());
            done.countDown();
        }

        String await() throws InterruptedException {
            check(done.await(5, TimeUnit.SECONDS), "handler timed out");
            return outcome.get();
        }
    }

    public static void main(String[] args) throws Exception {
        Path directory = Files.createTempDirectory("async-region-lock-");
        Path file = directory.resolve("record.bin");
        try {
            Files.write(file, new byte[16], StandardOpenOption.CREATE_NEW);

            try (AsynchronousFileChannel channel =
                    AsynchronousFileChannel.open(
                            file,
                            StandardOpenOption.READ,
                            StandardOpenOption.WRITE)) {
                Future<FileLock> future = channel.lock(0L, 4L, false);
                FileLock first = future.get(5, TimeUnit.SECONDS);

                try (first) {
                    check(first.isValid() && first.position() == 0L
                            && first.size() == 4L && !first.isShared(),
                            "future lock");
                    System.out.println("future lock valid = " + first.isValid());
                    System.out.println("future lock range = " + first.position()
                            + ".." + (first.position() + first.size()));
                    System.out.println("overlaps 2..3 = "
                            + first.overlaps(2L, 1L));
                    System.out.println("overlaps 4..5 = "
                            + first.overlaps(4L, 1L));

                    try {
                        channel.tryLock(2L, 1L, false);
                        throw new AssertionError(
                                "overlapping lock unexpectedly acquired");
                    } catch (OverlappingFileLockException expected) {
                        System.out.println("same-JVM overlap = "
                                + expected.getClass().getSimpleName());
                    }

                    LockHandler handler = new LockHandler();
                    channel.lock(4L, 4L, false, "other-region", handler);
                    String result = handler.await();

                    check(handler.failure.get() == null, "handler error");
                    check(result.equals("completed:other-region"),
                            "handler completion");
                    System.out.println("callback outcome = " + result);
                    check(first.isValid(), "first lock remains valid");
                }

                System.out.println("first valid after release = "
                        + first.isValid());

                try (FileLock reacquired =
                        channel.tryLock(0L, 4L, false)) {
                    check(reacquired != null && reacquired.isValid(),
                            "reacquire after release");
                    System.out.println("tryLock after release = "
                            + reacquired.isValid());
                }

                try {
                    channel.lock(-1L, 1L, false);
                    throw new AssertionError("invalid position accepted");
                } catch (IllegalArgumentException expected) {
                    System.out.println("invalid range = "
                            + expected.getClass().getSimpleName());
                }

                LockHandler simulated = new LockHandler();
                simulated.failed(new IOException("synthetic failure"), "unit-test");
                String simulatedResult = simulated.await();
                check(simulatedResult.equals("failed:unit-test:IOException"),
                        "simulated failure callback");
                System.out.println("simulated failure callback = "
                        + simulatedResult);
            }

            try (AsynchronousFileChannel readOnly =
                    AsynchronousFileChannel.open(
                            file, StandardOpenOption.READ)) {
                try {
                    readOnly.lock(0L, 1L, false);
                    throw new AssertionError(
                            "exclusive lock on READ channel");
                } catch (NonWritableChannelException expected) {
                    System.out.println("exclusive on READ-only = "
                            + expected.getClass().getSimpleName());
                }
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }

        System.out.println("cleanup = done");
    }
}
```

Compile and run with Java 17 or newer:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 AsyncRegionLockDemo.java
java AsyncRegionLockDemo
```

**Exact verified stdout:**

```text
future lock valid = true
future lock range = 0..4
overlaps 2..3 = true
overlaps 4..5 = false
same-JVM overlap = OverlappingFileLockException
callback outcome = completed:other-region
first valid after release = false
tryLock after release = true
invalid range = IllegalArgumentException
simulated failure callback = failed:unit-test:IOException
exclusive on READ-only = NonWritableChannelException
cleanup = done
```

### 12.1. Why can locks `[0,4)` and `[4,8)` coexist?

The two regions are adjacent yet share no bytes. The Future for the first region completes successfully; the callback for the second region is also invoked successfully. This is why lock scope should be defined by exact offset/size instead of locking the entire file out of habit.

### 12.2. Is `overlaps` always accurate for every position?

For `[0,4)`, querying `overlaps(2,1)` shares byte 2, so it returns `true`. Querying `overlaps(4,1)` refers only to byte 4, outside region A, so it returns `false`.

### 12.3. Why does `OverlappingFileLockException` come from `tryLock`?

While still holding lock A, the program calls `tryLock` on a region inside A. Within the same JVM, Java forbids two overlapping locks. **This is a synchronous exception**, not a `failed` callback.

Do not interpret this as "an external process holds the lock". The **same-JVM** and **external-process** situations exhibit different behaviors.

### 12.4. Why does the callback use `CountDownLatch`?

Completion callbacks can execute on a thread pool. The coordinator thread may only assert completion after receiving the completion signal. `CountDownLatch.await(5,SECONDS)` has a timeout so the test does not hang forever if the callback is never invoked; `AtomicReference` safely passes results across threads.

### 12.5. Why did the callback release `FileLock`?

Upon `completed`, the callback receives a real lock resource. In this example, the goal is solely to verify completion and release; thus it releases immediately inside `try-with-resources`. In a production application with work needing protection, **do not release before the protected work finishes**; formally transfer ownership if processed by another worker.

### 12.6. Why was the same region re-acquirable after `first` released?

Exiting `try(first)` invokes `FileLock.close()`/`release()`. Since the old lock is no longer valid, `tryLock(0,4,false)` can acquire that region again if no other process holds a conflicting lock. The test shows `first.isValid()==false` and the new lock is valid.

### 12.7. Was testing `failed` a real lock error?

**No.** The `simulated failure callback` line comes from **directly** calling `simulated.failed(new IOException("synthetic failure"), "unit-test")` to verify the error-handling code. It does not prove the OS rejected an async lock operation.

To genuinely test the callback invoked by an I/O error requires a controlled integration test simulating error conditions, timeouts, channel lifecycle, or competing processes; such tests are typically provider-dependent and should be separate from a standalone demo.

### 12.8. Why does `catch(Throwable)` appear in the demo callback?

This is a **test harness** capturing both assertion errors and cleanup errors so `CountDownLatch` is always released, letting the coordinator thread know the callback failed. In production code, avoid a broad `catch(Throwable)` that swallows serious errors; classify exceptions properly, report through a thread-safe result structure, and preserve critical failures.

### 12.9. Is the test safe with real files?

The example creates only a 16-byte temporary file inside a temporary directory created by the program itself. All locks are released/closed through their lifecycle; afterward, the temp file/directory is deleted in `finally`. It never attempts to lock/delete a user's file or tamper with system permissions to simulate errors.

In environments where the filesystem does not support locking, on other providers, or when an external process touches the fixture, operations may fail; the stdout above is the actual output of the tested environment, not a promise every OS responds identically.

## 13. Designing a Record-Protecting Workflow with Locks

A simple model for fixed-size records:

```text
request
   |
   v
validate record offset and byte length
   |
   v
acquire AsynchronousFileChannel lock for [position, position+size)
   |
   +-- failed synchronously? --> report parameter/mode/overlap error
   |
   +-- pending asynchronous? --> await Future or CompletionHandler
                                 |
                                 +-- failed --> classify/propagate cause
                                 |
                                 +-- completed(FileLock)
                                      |
                                      v
                                process protected region
                                      |
                                      v
                                release FileLock in finally
                                      |
                                      v
                                publish result to caller
```

This diagram is a **conceptual workflow**, not a default prescription for every system. It is only effective if all participating processes respect the defined locking protocol.

### 13.1. Separating lock acquisition from actual I/O

After acquiring the lock, the program still has to **read/write the file** and verify actual bytes processed. `AsynchronousFileChannel.write(ByteBuffer, position)` also returns a Future and completed bytes written may be fewer than desired per contract; do not assume a single write call transfers the whole buffer.

Pattern example:

```java
Future<FileLock> pendingLock =
        channel.lock(recordOffset, recordBytes, false);

// Only after the lock completes successfully:
FileLock lock = pendingLock.get();
try (lock) {
    // Read/write bytes within the range per protocol;
    // mind each read/write completion and buffer contents.
}
```

This is an illustrative snippet requiring `channel`, `recordOffset`, `recordBytes`, and full exception handling. If an async write is initiated and you **release the lock right before write completion**, the write may still be pending after the lock is dropped. Enforce ordering: **wait for I/O to complete before releasing** whenever the application requires the region to stay protected throughout the write.

### 13.2. Locks do not make I/O sequential automatically

With an async channel, multiple read/write operations can be outstanding; completion order is not guaranteed to match initiation order. To update multiple records sequentially, the application layer must coordinate futures, callbacks, or use an appropriate queue/serial executor.

An exclusive lock against external programs **does not automatically resolve** races between threads in the same JVM submitting writes at the same offset. Use internal synchronization if threads can access the same data region concurrently.

### 13.3. Never share a `ByteBuffer` currently used by I/O

While async I/O is using a `ByteBuffer`, do not modify or reuse that buffer before the operation completes. File region locks do not replace buffer ownership rules. The buffer must be kept alive for the exact duration of the operation without improper concurrent access.

## 14. Reliability, Performance, and Platform Limits

### 14.1. Network filesystems

Some network filesystems have restrictions on lock ranges, memory page alignment, or cross-machine coordination. Do not assume a program that runs well on a local SSD will have identical lock semantics, latency, and race protection on every network share.

When an application needs file locking in a distributed system, validate on the real filesystem and consider a dedicated **coordination/lease service** if file locking does not fully satisfy system guarantees.

### 14.2. Lock hold duration

Holding locks too long increases contention, slowing down or timing out other processes. For short protected operations, confine lock scope strictly to the necessary I/O region and release promptly **once related I/O operations finish**.

If a callback must perform heavy CPU work, dispatch to a separate worker with clear ownership responsibility for `FileLock`. Do not pass a lock across multiple tasks without a guarantee of who releases it.

### 14.3. Application-level deadlock prevention

Two processes can hold regions A and B respectively and wait for each other's region. Java does not order lock regions for you. When acquiring multiple locks:

- Establish a consistent acquisition order (e.g., ascending offsets).
- Set timeouts, backoff, and cancellation policies.
- Avoid holding one lock while waiting long on unrelated resources.
- Release already-acquired locks when a task is rejected.
- For same-JVM conflicts, use in-process synchronization to avoid improper overlapping requests.

### 14.4. Not a substitute for ACLs or malicious-data protection

FileLock is an access-coordination mechanism, not access control. A program with write permission can ignore advisory locks. Meanwhile, files can be replaced/renamed between separate operations.

Handling untrusted input requires path controls, ownership, OS permissions, data integrity checks, size validation, and recovery capabilities. Do not treat a successful lock as proof the file is safe to parse.

## 15. Classifying Completion Errors and Corresponding Actions

| Signal | What to Verify | Appropriate Response |
| --- | --- | --- |
| `IllegalArgumentException` | Negative offset/size, overflowed addition | Fix validation; do not retry raw input |
| `NonWritableChannelException` | Exclusive lock on channel lacking WRITE | Open with proper mode if permitted; do not silently switch to shared |
| `NonReadableChannelException` | Shared lock lacking READ | Open with proper mode if permitted |
| `OverlappingFileLockException` | Same JVM holds/awaits overlapping region lock | Coordinate internal ownership; do not treat as external lock contention |
| `tryLock(...) == null` | Another process holds overlapping lock | Retry/backoff within deadline or return busy status |
| `ExecutionException` from `get` | Async error inside `getCause()` | Log cause and operation type; do not hide error source |
| `CompletionHandler.failed(Throwable,A)` | Operation reported failure completion | Forward error to owner; ensure no caller waits forever |
| `InterruptedException` | Waiting thread interrupted | Restore status or propagate per policy |
| `TimeoutException` | Caller got no result before deadline | Track cancellation/pending lock and cleanup |
| `CancellationException` | Future cancelled | Manage lifecycle; do not assume native lock always cancels instantly |
| `AsynchronousCloseException` | Channel closed while operation pending | Distinguish intentional shutdown from lifecycle bug |
| `IOException` in `release` | Could not release as expected | Report error; manage channel/lock state |
| Timeout waiting on callback latch | Handler has not finished running | Do not report success; check executor and operation lifecycle |

**Logging rule:** record operation, safe file identifier, region position/size, lock type, request ID, and error type. Do not expose sensitive absolute paths or unfiltered stack traces in public interfaces. Do not use OS-dependent `getMessage()` strings for error classification.

## 16. Common Design Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Calling `lock` and assuming lock is immediately held | I/O is still pending | Use `Future.get` or `completed` callback |
| Mixing sync and async errors in one catch | Errors get missed | Catch at initiation and handle Future/handler |
| Assuming `failed` catches every error | Argument/mode/overlap can throw immediately | Handle synchronous exceptions separately |
| Confusing `tryLock` for async because it's on async channel | Wrong waiting/callback logic | Remember `tryLock` tries immediately and returns `FileLock/null` |
| Confusing `tryLock()==null` with same-JVM overlap | Misguided retry | Distinguish external `null` from `OverlappingFileLockException` |
| Locking whole file when editing 4 bytes | Increases contention | Lock specific region with exact offset/size |
| Treating `size=0` as an empty region | Unexpectedly huge lock | Remember `size=0` locks from `position` to EOF |
| Using `String.length()` as byte offset | Wrong position with Unicode | Compute bytes in actual encoding/protocol |
| Treating `lock.size()` as file size | Wrong data calculations | Use `channel.size()` to query file size |
| Using `shared=true` and assuming shared is guaranteed | Some providers upgrade to exclusive | Check `lock.isShared()` |
| Using file locks as an in-JVM mutex | Unsuitable because locks are JVM-wide | Use internal `Lock`/`synchronized`/queues |
| Forgetting release when callback errors | Holds lock, blocking other processes | Owner-managed try-with-resources/`finally` |
| Timing out Future and forgetting pending request | Lock may later be granted with no one releasing | Explicit cancellation/lifecycle/cleanup |
| Releasing lock before async write finishes | Region left unprotected during write | Await I/O completion before release |
| Thinking `close` affects only one lock | Closing channel invalidates associated locks | Define owner; avoid closing shared channels |
| Using multiple channels per file uncontrollably | Platforms may release locks when one channel closes | One lock-owning channel per file when feasible |
| Thinking locks are mandatory on every OS | Advisory locks can be ignored by other programs | Design cooperative protocol; do not replace ACLs |
| Relying on callback order to sequence writes | Completions can arrive out of initiation order | Coordinate ordering at application layer |
| Blocking callback pool long with heavy work | Reduces throughput, raises latency | Short callbacks, backpressured worker pool |
| Using `FileLock.channel()` and casting to async channel | Can return `null` for async locks | Use `acquiredBy()` |
| Unit-testing callbacks with fake errors and claiming native error coverage | Misleading conclusions about provider | Clearly distinguish unit vs integration |
| Demo `catch(Throwable)` swallowing silently | Can hide severe errors | Only use in reporting test harnesses; classify in production |
| Ignoring close/cancel races | Unstable pending/valid states | Clear state machine and ownership |
| Trying to lock user files for tests | Can disrupt other applications | Create dedicated fixtures in temp directory |

## 17. Exercises with Answers

### Exercise 1 — Locking a four-byte region

To exclusively lock byte offsets 8, 9, 10, 11 using an async channel, what arguments do you pass?

**Answer:** `channel.lock(8L,4L,false)`. The region is `[8,12)`. Do not pass `size=12`, as that would lock up to offset 20.

### Exercise 2 — Two adjacent regions

Already holding exclusive lock `[0,4)`, can you also acquire exclusive lock `[4,8)` in the same JVM?

**Answer:** By overlap rules, yes, because **no bytes are shared**. Provider support and I/O/lifecycle handling are still required.

### Exercise 3 — Overlapping region in the same JVM

Already holding `[0,4)`, does `tryLock(2L,1L,false)` return `null` or throw an exception?

**Answer:** Throws `OverlappingFileLockException` within the same JVM; `null` occurs when `tryLock` cannot acquire immediately because another program holds an overlapping lock.

### Exercise 4 — Completion errors and initiation errors

Is `channel.lock(-1L,1L,false,attachment,handler)` guaranteed to invoke `handler.failed`?

**Answer:** No. Range errors can throw **`IllegalArgumentException` immediately at the call site**. Synchronous exceptions and async completion must be handled at two layers.

### Exercise 5 — Future timed out

`future.get(1,SECONDS)` throws `TimeoutException`. Can you drop the Future and conclude nobody holds the lock?

**Answer:** No. The operation may still be pending and later be granted the lock. Track lifecycle and enforce cancellation/cleanup policies to avoid orphaned held locks.

### Exercise 6 — Shared mode

If a channel is opened only `READ`, can it request a shared lock? What about exclusive?

**Answer:** Shared locks require READ and can be requested; exclusive locks require WRITE, so a READ-only channel will encounter `NonWritableChannelException`. A provider may grant an actual exclusive lock for a shared request if shared locks are unsupported; check `isShared()`.

### Exercise 7 — Callback received the lock

`completed(FileLock lock, ...)` receives the result. The code only logs and returns without releasing. What is wrong?

**Answer:** The lock can remain held far too long, blocking other processes. The callback or the owner receiving ownership transfer must release it via `try-with-resources`/`finally`.

### Exercise 8 — Two threads in one JVM

One thread holds file lock `[0,4)`, and a second thread wants to lock the same region and edit it. Should file locks be used as a mutex to coordinate them?

**Answer:** No. File locks are held on behalf of the JVM; Java forbids overlaps and throws an exception instead of queuing threads like `ReentrantLock`. Use internal synchronization for threads, and file locks when coordinating across processes.

### Exercise 9 — `size=0`

Does `channel.lock(100L,0L,false)` lock zero bytes?

**Answer:** No. `size=0` means locking from offset 100 to the end of the file, even if the file later changes size.

### Exercise 10 — Protecting an asynchronous write

After acquiring a lock, code calls `channel.write(buffer,position)` and immediately releases without waiting for completion. Why is that wrong?

**Answer:** The write operation may still be running after the lock is dropped. If the protocol requires protecting the entire write, wait for write completion and honor buffer lifecycle before releasing.

### Exercise 11 — Another process ignoring locks

Another program intentionally writes to the file while an advisory lock is held. Does Java's `FileLock` guarantee blocking it?

**Answer:** Not on all operating systems. File locking can be advisory. Programs must cooperate by protocol; do not substitute locks for permissions/security.

### Exercise 12 — `FileLock.acquiredBy`

For a `FileLock` obtained from `AsynchronousFileChannel`, is calling `lock.channel()` and casting to an async channel correct?

**Answer:** No. `channel()` can return `null` for locks issued by an async channel. Use `lock.acquiredBy()` when the owning channel is needed.

### Exercise 13 — Why did the test not force a native error?

The lesson program directly calls `handler.failed(new IOException(...),"unit-test")`. Can you claim you proved the provider always invokes `failed` with that `IOException`?

**Answer:** No. That is a **unit test of the callback branch**; proving native errors requires controlled integration tests on the real provider/environment.

### Exercise 14 — Waiting on Future and interruption

If a thread blocked in `future.get()` is interrupted, how should it handle it?

**Answer:** Per contract, propagate `InterruptedException` or restore the flag via `Thread.currentThread().interrupt()` and stop; also manage the **pending lock operation** by ownership rather than assuming waiter interruption cancelled I/O.

### Exercise 15 — Closing channel while pending

A task requests a lock that has not completed yet, and the owner calls `channel.close()`. What should the task conclude?

**Answer:** The operation may terminate with `AsynchronousCloseException`, or other races may occur depending on start/completion timing. Never report the lock as acquired; inspect the callback/Future and clean up allocated resources.

### Exercise 16 — Tracking release across multiple threads

A callback receives `FileLock` and hands it off to another worker to perform work. Who releases it?

**Answer:** There must be one explicit owner. Once ownership transfers successfully, the worker holds the lock until the protected work finishes and then releases it; if handoff fails, the callback must release it. Do not let both callback and worker release arbitrarily without a contract, and never leak the lock.

## 18. Pre-Production Checklist

- [ ] Verified you truly need **inter-process coordination** via file locks, not confusing it with thread synchronization.
- [ ] Opened `AsynchronousFileChannel` with `READ`/`WRITE` matching the lock type.
- [ ] Computed `position`/`size` in bytes, checking non-negativity and avoiding range overflow.
- [ ] Understood `size==0` locks from `position` to EOF; `lock()` locks the whole file exclusively.
- [ ] Distinguished shared/exclusive and checked `lock.isShared()` when actual behavior matters.
- [ ] Knew lock regions can extend past EOF; never use `FileLock.size()` for file size.
- [ ] Used `Future.get` or `CompletionHandler.completed` to know when the lock is **actually** granted.
- [ ] Caught synchronous errors at lock call site and async errors via `ExecutionException.getCause()`/`failed()`.
- [ ] Distinguished same-JVM `OverlappingFileLockException` from `tryLock()==null` caused by another process.
- [ ] Enforced explicit deadline/backoff if waiting for locks; no busy-spinning.
- [ ] When Future times out or cancels, maintained policies for pending operations, late completions, and cleanup.
- [ ] Every granted `FileLock` has an owner and is released via `try-with-resources`/`finally`.
- [ ] When the protected region contains async reads/writes, waited for completion of protected I/O before releasing the lock.
- [ ] Did not assume file locks guarantee atomic writes, durability, rollback, or mandatory enforcement.
- [ ] Kept callbacks short, thread-safe, and capable of reporting errors back to the owner.
- [ ] Did not assume callback order equals operation initiation order.
- [ ] Did not share mutable `ByteBuffer`s while operations remain outstanding.
- [ ] Managed channel lifecycle: closing can invalidate locks and fail pending operations.
- [ ] Considered the recommendation to use **one lock-owning channel per file** due to OS constraints.
- [ ] Tested sync errors, callback success/failure, release, overlap, shared mode, and environment provider integration.
- [ ] Never forced native lock errors on real user files; used temp fixtures and controlled test processes.
- [ ] Distinguished Java 7 APIs from Java 9 `try(resourceReference)` syntax and `--release 17` compilation.

## 19. Official API Sources and Conclusion

Official Java SE sources to verify contracts:

- [AsynchronousFileChannel — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): opening channels, `lock`/`tryLock`, Future, CompletionHandler, close handling, and error conditions.
- [FileLock — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileLock.html): lock regions, shared/exclusive, validity, release, and platform dependencies.
- [CompletionHandler — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed`/`failed` and attachment type.
- [OverlappingFileLockException — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/OverlappingFileLockException.html): overlapping lock conflicts within the JVM.

**In summary:** With `AsynchronousFileChannel`, file-region lock requests can be initiated via `lock(position,size,shared)` returning `Future<FileLock>`, or via overloads taking `CompletionHandler<FileLock,A>`. **Two layers of errors must be managed**: synchronous errors at API invocation (parameters, mode, overlap) and errors occurring when asynchronous I/O completes (failed Future or `failed` callback). Once granted, `FileLock` is a **resource that must be released at the proper time**, especially when the protected work performs its own async I/O.

Do not use file locks to replace in-JVM mutexes, do not assume every file lock is mandatory across all OSes, and do not let timeouts/cancellations leave late-granted locks unowned. Choosing exact byte regions, handling error causes, establishing ownership, closing channels responsibly, and testing on real filesystems form the foundation for safe file-region locking in modern Java.
