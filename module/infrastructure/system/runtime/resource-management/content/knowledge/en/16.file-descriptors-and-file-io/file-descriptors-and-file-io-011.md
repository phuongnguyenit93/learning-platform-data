# Testing File Closing on Error and Task Cancellation Paths

## 1. Why Must File Closing Be Tested?

Opening a file, creating a stream, or opening a channel causes a process to hold an operating system resource. That resource can consume a file descriptor (FD), handle, kernel memory, and I/O state. If an application closes files only when processing succeeds, an exception, timeout, or cancellation can skip the close call and leave the resource alive longer than the task's lifecycle.

A small leak per request can accumulate into an FD leak. When a process hits its open-file limit, opening logs, reading configs, creating sockets, or accepting new connections can also fail. Therefore, file I/O testing must prove resources are closed on every exit path, not merely assert that output data is correct.

In the `RUNTIME_RESOURCE_MANAGEMENT` module, file closing relates to managing file descriptors, sockets, connection pools, threads, heap, and off-heap memory. This lesson focuses on testing file resource lifecycles in scenarios such as:

- Success processing, read/write exceptions, and errors during close.
- Initializing multiple resources with mid-way failures.
- Tasks interrupted or `Future`s cancelled before and during I/O.
- Async operations still using files after caller timeouts.
- Executor rejecting tasks or cancelling tasks before they start.
- Verifying closing exactly once and verifying FDs do not grow across multiple iterations.
- Distinguishing files deleted from the filesystem from descriptors actually closed.

The goal of testing is to verify ownership and cleanup according to the application's contract. A test checking only that a temporary file was deleted is insufficient to prove the FD was closed.

## 2. Clearly Define Resource Ownership Before Writing Tests

Every stream, reader, writer, or channel needs an owner responsible for closing it. Another component may borrow the resource, but it must be clear whether it has permission to close or only to use it within a bounded window.

Examples of ownership:

| Scenario | Typical Owner | Responsibility |
|---|---|---|
| Stream opened inside a method | That method | Close before the method returns |
| Stream received from caller | Caller, unless API explicitly transfers ownership | Method must not arbitrarily close borrowed streams |
| `FileChannel` created inside a service | Service creating the channel | Close when service stops or operation ends |
| Response body received from HTTP client | Caller receiving the body | Consume and close per client contract |
| Async task opening a file | Task or component managing the task | Close after operation completes/cancels safely |
| Pool holding long-lived files/channels | Pool | Close on eviction or pool shutdown |

Tests should reflect this exact contract. If a method is designed to borrow an `InputStream` from the caller, the test should not expect the method to close the stream. Conversely, if a method opens a file itself, the test must verify the method closes the file even when errors occur.

### 2.1. Distinguishing Close from Ownership Transfer

An API can return a resource for the caller to assume ownership. In that case, the component creating the resource must not close it before the caller finishes using it. If ownership transfers through callbacks or executors, tests must prove the resource closes only after the final completion.

Do not infer ownership merely because an object has a `close()` method. State explicitly in the API contract: who creates, who closes, whether ownership transfers, whether close is idempotent, and how running operations behave when the owner wants to close.

## 3. try-with-resources Is the Foundation for Deterministic Cleanup

For resources implementing `AutoCloseable` or `Closeable`, Java code should use try-with-resources:

    try (InputStream input = Files.newInputStream(path)) {
        process(input);
    }

Java invokes `close()` upon exiting the block, whether `process()` returns normally or throws an exception. With multiple resources, they close in reverse order of declaration.

    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(target)) {
        copy(input, output);
    }

In this example, `output` is closed first, then `input`. Reverse order usually matches nested resources: a resource created later may depend on one created earlier.

### 3.1. Primary Exceptions and Suppressed Exceptions

If the body throws an exception and `close()` also throws an exception, the exception from the body remains the primary exception; the close error is attached to suppressed exceptions. This preserves both the processing error and the cleanup error.

Tests can verify:

- The exception from the body propagates out.
- `close()` was invoked.
- The close error appears in `getSuppressed()`.
- No cleanup error is silently swallowed.

Example of a test resource:

    final class FailingCloseInputStream extends InputStream {
        private boolean closed;

        @Override
        public int read() throws IOException {
            return -1;
        }

        @Override
        public void close() throws IOException {
            closed = true;
            throw new IOException("close failed");
        }

        boolean isClosed() {
            return closed;
        }
    }

When the body throws `IOException("read failed")`, the test can verify the primary error is `read failed` and the suppressed exception contains `close failed`. Specific exception names and types depend on test code, yet both events must be verified.

### 3.2. close() Does Not Mean Data Is Durable on Disk

Closing a stream typically flushes wrapper buffers per API contract, but does not necessarily guarantee data has been persisted durably to the device. If durability is required, understand the semantics of `FileChannel.force()`, `FileDescriptor.sync()`, or the corresponding API.

Cleanup tests should separate two assertions:

- The resource was closed and the FD was released.
- Data was flushed/forced per durability requirements.

Do not use an assertion on file contents as a substitute for an assertion on close.

## 4. Creating Observable Resources for Testing

A reliable approach is using a test-double resource with a close counter. It verifies close counts without depending on the OS.

    final class TrackingInputStream extends ByteArrayInputStream {
        private int closeCount;

        TrackingInputStream(byte[] data) {
            super(data);
        }

        @Override
        public void close() throws IOException {
            closeCount++;
            super.close();
        }

        int closeCount() {
            return closeCount;
        }
    }

Tests can use this resource to verify `closeCount` equals 1 after success or exception. If the contract requires idempotent closing, call `close` multiple times and verify that behavior separately.

For APIs accepting external resources, tests can inject `TrackingInputStream`. For APIs opening files internally via `Files.newInputStream()`, separate a factory or opener so test resources can be injected without mocking the entire filesystem.

### 4.1. Do Not Use Mocks to Replace All Real I/O Testing

Mocks help reproduce read errors, write errors, and close errors deterministically. However, they cannot verify OS FDs, file channel semantics, file locking, or filesystem behavior.

Use a combination:

- Unit tests with `TrackingInputStream`/`OutputStream` to verify code paths.
- Integration tests with temporary directories and real files.
- Tests on Linux/Windows if the product supports multiple platforms.
- Process-level tests to observe FDs/handles under repetition and high load.

## 5. Testing Success and Exception Paths

A basic test should prove the resource is closed both when work succeeds and when the body throws an exception.

### 5.1. Success Path

Typical assertions needed:

- Read/written content is correct.
- Resource `close` was called exactly once.
- No streams/channels remain retained in registries.
- The file can be reopened or renamed/deleted per OS and API semantics.
- No unexpected cleanup exceptions occurred.

### 5.2. Read Failure

Inject an `InputStream` that throws `IOException` after a few bytes. Verify:

- The method propagates or translates the error per contract.
- `close()` was still called.
- Partially read data is not treated as complete.
- Temporary output or partial files are handled per policy.
- No FD is held after the method ends.

Example failing stream:

    final class FailingInputStream extends InputStream {
        private int remaining = 3;
        private boolean closed;

        @Override
        public int read() throws IOException {
            if (remaining-- > 0) {
                return 'x';
            }
            throw new IOException("simulated read failure");
        }

        @Override
        public void close() {
            closed = true;
        }

        boolean isClosed() {
            return closed;
        }
    }

### 5.3. Write Failure

Inject an `OutputStream` or channel that can throw `IOException` after several writes. Check:

- The output resource is closed.
- The input resource is also closed if owned by the same operation.
- The target file is kept, deleted, or renamed per contract.
- Partial output is not published as a complete file.
- The original write error is still reported.

If writing files with atomic publishing, you may write to a temporary file and rename upon completion. Mid-way failure tests must verify the old target file remains intact and the temporary file is cleaned up.

### 5.4. Close Failure

Some resources can throw `IOException` on close. Tests should verify the application:

- Propagates the close exception if no other error occurred.
- Keeps the body error as primary and attaches the close exception as suppressed.
- Records metrics/logs and marks the resource broken when appropriate.

Do not catch `IOException` from close and ignore it if doing so can lose data or hide unreleased resources.

## 6. Testing Failures During Multi-Resource Initialization

A common bug happens before try-with-resources is fully established. For instance, input opens successfully, yet output fails to open:

    InputStream input = Files.newInputStream(source);
    OutputStream output = Files.newOutputStream(target);

If the line creating `output` throws an exception, `input` is already open outside try-with-resources and can leak.

Declare resources inside `try`:

    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(target)) {
        copy(input, output);
    }

If initializing `output` fails, Java still closes the successfully initialized `input` resource.

Tests should inject a factory so the first open succeeds and the second open fails. Then verify the first resource was closed. This is one of the most important tests for partial initialization.

### 6.1. Multiple Resources with Ordering Dependencies

If resource B depends on resource A, declare them in creation order A then B; Java closes B before A. Tests can record close order to verify dependencies close safely.

For example, a writer may depend on a channel; the wrapper should close before the underlying channel per contract. Do not close the channel before flushing/closing the writer.

### 6.2. Initialization Failure Before Ownership Transfers

If a method creates a resource to return to the caller, but a configuration step after creation fails, the creating method still must close the resource because ownership has not yet transferred successfully. Only after returning the object successfully per contract does close responsibility shift to the caller.

## 7. Testing Task Cancellation: Understand Cancellation Before Testing Close

Cancelling a `Future` does not automatically prove resources were closed. For tasks running on threads, `cancel(true)` typically requests interrupting the executing thread. The task must respond to the interrupt and exit through `finally` or try-with-resources.

Points to distinguish:

- Task cancelled before starting: the body may never run, so `finally` inside the body also never runs.
- Task waiting in an interruptible API: the API may throw `InterruptedException`.
- CPU-bound task: must check interrupt or a cancellation token itself.
- Task blocked in I/O: behavior depends on the API, channel, and provider.
- Task making a native call that does not support cancellation: interrupt may not stop the operation.
- `Future` reporting cancelled: does not mean all cleanup has completed.

Tests must wait for an actual cleanup signal, not just assert `Future.isCancelled()`.

## 8. Testing Cancellation in Blocking File I/O

Java NIO `InterruptibleChannel` has specific interruption semantics. When a thread is interrupted while waiting on I/O on an `InterruptibleChannel`, the channel can be closed and the operation throws `ClosedByInterruptException`; the interrupt status is set. `AsynchronousFileChannel` and other APIs have different contracts, so read the documentation of the API in use.

Do not assume every `InputStream` or file library wakes up solely from `Thread.interrupt()`. For I/O that does not support interruption, you may need:

- Closing the socket/channel from the owner to wake up the operation.
- Timeouts on the API.
- Library-specific cancellation APIs.
- A coordinator thread responsible for closing the resource when a task is cancelled.
- Process isolation if native calls can hang with no safe stop mechanism.

Tests must exercise the actual production API. A test using `ByteArrayInputStream` cannot simulate the blocking behavior of `FileChannel` or sockets.

### 8.1. Do Not Close Resources Prematurely While Operations Still Use Them

If one thread times out and calls `close` while another thread is still reading, behavior depends on resource type and API. It can cause `IOException`, cancellation, or races. The contract must specify who may close and how running operations confirm completion.

Do not release permits or delete temporary files before the worker has stopped using them. Use latches, completion stages, or state machines to determine when ownership ends.

## 9. Testing Tasks Cancelled Before Starting

If a resource is opened externally before submitting a task:

    InputStream input = Files.newInputStream(path);
    Future<?> future = executor.submit(() -> process(input));

    future.cancel(true);

If the task is cancelled before the executor runs the body, try-with-resources inside the body is never entered and `input` may remain unclosed.

A better design is opening the resource inside the task:

    Future<?> future = executor.submit(() -> {
        try (InputStream input = Files.newInputStream(path)) {
            process(input);
        }
    });

While the task has not started, no resource has been opened. Once the task starts, it owns the resource and closes it on every exit path.

If forced to open prior to submission, the caller remains owner until the task starts and ownership transfer completes. Handle executor rejection and cancel-before-start so the caller closes the resource if the task never receives ownership.

### 9.1. Executor Rejection Is Also an Error Path

An executor can reject a task due to shutdown or a full queue. If a resource was opened prior to submission, code must close it when `submit` throws `RejectedExecutionException`.

Do not test only `cancel`. Tests must cover synchronous rejection, cancel before start, and shutdown races between submission and execution.

## 10. Designing Deterministic Cancellation Tests with Latches

Do not rely on `Thread.sleep()` to guess whether a task entered I/O or completed cleanup. Use `CountDownLatch` or `Phaser` to coordinate milestones.

Skeleton test example:

    CountDownLatch started = new CountDownLatch(1);
    CountDownLatch cleanupDone = new CountDownLatch(1);
    AtomicBoolean closed = new AtomicBoolean();

    Future<?> future = executor.submit(() -> {
        try (InputStream input = new TrackingInputStream(data)) {
            started.countDown();
            new CountDownLatch(1).await();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            closed.set(true);
            cleanupDone.countDown();
        }
    });

    assertTrue(started.await(2, TimeUnit.SECONDS));
    future.cancel(true);

    assertTrue(cleanupDone.await(2, TimeUnit.SECONDS));
    assertTrue(closed.get());

This is an illustrative skeleton. In real tests, `TrackingInputStream` must expose close state safely across threads; do not use non-volatile or unsynchronized variables to read state from another thread.

The key point is that `cleanupDone` confirms `finally` ran. `Future.cancel(true)` only sends a cancellation request and updates `Future` state; it does not replace cleanup assertions.

### 10.1. Do Not Let Tests Hang

Every `latch.await` in tests should have a timeout. If an assertion fails, the test must shut down its executor in `finally` so live workers do not hang the test suite.

When a test fails, capturing thread dumps or latch states helps find blocked tasks. Do not use timeouts so short that tests become flaky on slow CI.

## 11. Async Operations and File Ownership

With asynchronous file operations, the initiating method may return before I/O completes. The channel or stream must remain alive until the completion handler finishes.

Skeleton example:

    AsynchronousFileChannel channel =
        AsynchronousFileChannel.open(path, StandardOpenOption.READ);

    try {
        channel.read(buffer, 0, null, new CompletionHandler<Integer, Void>() {
            @Override
            public void completed(Integer count, Void attachment) {
                finishRead(count);
            }

            @Override
            public void failed(Throwable error, Void attachment) {
                recordFailure(error);
            }
        });
    } catch (RuntimeException submitFailure) {
        channel.close();
        throw submitFailure;
    }

In production code, the owner must close the channel after completion or confirmed cancellation per contract. Do not close immediately after submission because the callback may not have finished reading.

### 11.1. Caller Timeout Is Not I/O Completion

The caller may stop waiting after a deadline while I/O is still running. If the timeout cancels only a `Future` wrapper without cancelling the underlying operation, the channel still must stay alive.

Tests should distinguish:
- Caller timeout.
- Cancellation request sent to the operation.
- Operation reporting completion/cancel.
- Channel closed.
- Callback no longer using the buffer or channel.

Only once the operation ends and no consumers remain can resources be safely released.

### 11.2. Callbacks Must Close Exactly Once

If the success callback, failure callback, and timeout handler can race, they must not jointly close or release resources in a way causing double close or double release outside contract.

You can use a state machine or `AtomicBoolean` to transition from `OPEN` to `CLOSING`/`CLOSED`. Idempotent closing should be guaranteed in the owner wrapper when multiple termination paths can invoke cleanup.

## 12. Testing Real Files with Temporary Directories

Unit tests using test doubles are insufficient to test filesystems. Create real temporary directories and files in tests:

    Path directory = Files.createTempDirectory("file-io-test");
    Path source = directory.resolve("source.bin");
    Path target = directory.resolve("target.bin");

    try {
        Files.write(source, payload);
        copyFile(source, target);
        assertArrayEquals(payload, Files.readAllBytes(target));
    } finally {
        deleteRecursively(directory);
    }

In production test suites, use JUnit's `@TempDir` or an equivalent fixture to clean up automatically after tests. Ensure cleanup runs even when assertions fail.

Real-file tests should cover:
- Empty files and large files.
- Non-existent paths or missing permissions.
- Simulated disk full or write failures.
- Files deleted/renamed while open if supported by the platform.
- Multiple consecutive open/close cycles.
- Concurrent read/write per contract.
- Cancellation while operations are waiting or processing.

Do not rely on `chmod`-based permission tests if the suite runs as a privileged user where permission denial does not trigger. Check the test environment or inject filesystem errors.

## 13. Verifying Closed FDs at the Operating System Level

On Linux, process FDs can be observed via:

    ls -1 /proc/<pid>/fd | wc -l
    ls -l /proc/<pid>/fd

You can use `lsof -p <pid>` to inspect descriptors and targets. In an isolated test process, record baseline before the workload, run multiple open/close cycles, wait for all tasks to finish, and compare FD counts.

### 13.1. Counting FDs Is an Integration Check, Not an Absolute Unit Assertion

The JVM, test framework, logging, JIT, profilers, and libraries can open/close FDs during tests. Consequently, FD counts can fluctuate even when code is correct.

A more reliable approach:

- Run the test in a separate process.
- Disable or stabilize unrelated background components.
- Record baseline after warm-up.
- Run the same workload for multiple rounds.
- Wait for tasks and cleanup to finish.
- Compare trends and FD types rather than a single number.
- On abnormal growth, inspect symlinks in `/proc/PID/fd` or `lsof` to identify the owner.

Do not conclude a leak from a single snapshot.

### 13.2. Deleting a File Does Not Prove Its Descriptor Closed

On Unix/Linux, `unlink()` can remove a filename from a directory while the file remains open; disk space and the open-file description are freed only when the last reference closes. Thus, a test succeeding in deleting a file does not prove the FD was closed.

On Windows, deleting or renaming an open file depends on sharing flags and APIs; tests may behave differently. Write portable tests based on Java contracts, and separate platform-specific FD/handle tests.

## 14. Repeating Tests to Detect Cumulative Leaks

An FD leak often does not appear in a single run. Loop with a sufficiently large count:

    for (int i = 0; i < 10_000; i++) {
        service.processFile(path);
    }

After each batch, wait for operations to finish and record FD count, heap, thread count, and open resource counts. If FDs rise roughly linearly with loop iterations, look for open paths lacking matching close paths.

Not every metric must return strictly to exact baseline right after every batch. Pools or runtimes may retain legitimate resources for reuse. Distinguish bounded pool retention from unbounded growth.

### 14.1. Soak Tests and Concurrent Load

Soak tests run workloads over long durations to expose slow leaks. Stress tests increase concurrency to expose races between cancellation, close, and callbacks.

Monitor:
- Open count and close count.
- FD count by type.
- Active, queued, and cancelled tasks.
- Time from cancel to cleanup.
- Open channels/streams.
- Connection pool active/idle/pending.
- Heap and RSS if wrapper/resource retention grows.

## 15. Testing Cancellation, Shutdown, and Cleanup Races

Several races require dedicated tests:

| Scenario | What to Verify |
|---|---|
| Cancel before task starts | No resource opened, or caller cleans up reserved resource |
| Cancel right after task starts | Task exits and close runs |
| Cancel during read/write | API responds per contract; resource closes on time |
| Concurrent timeout and completion | Only one owner ends the lifecycle |
| Executor rejects on submit | Resource opened before submit is closed |
| `shutdownNow` while tasks run | Tasks respond to interrupt or timeout |
| Shutdown while callbacks are pending | Channel is not closed before completion |
| `close` throws exception | Error is recorded; primary error is not lost |
| Multiple tasks sharing a resource | Owner does not close while another consumer uses it |

### 15.1. Using Barriers to Control Races

Place a latch immediately before a read/write operation or callback. The test thread can:
1. Wait for the worker to signal it reached the checkpoint.
2. Issue cancel or timeout.
3. Let the worker proceed or let the interrupt wake it.
4. Wait for the cleanup signal.
5. Verify close counts and resource state.

Do not use long sleeps to engineer races because thread ordering depends on the scheduler and CI load. Latches/barriers create repeatable orderings.

### 15.2. Do Not Release Resources While Consumers Still Use Them

If a channel is shared across multiple operations, use reference counting, leases, or an owner coordinator. Tests must verify that one cancelled consumer does not close another consumer's channel.

A single close is correct when the last owner finishes; closing immediately at each caller can be an ownership bug.

## 16. Common Testing Mistakes

1. Testing only the happy path.
2. Asserting only file contents and ignoring close.
3. Asserting `Future.isCancelled()` and assuming cleanup finished.
4. Using `Thread.sleep()` instead of latches to synchronize tests.
5. Opening resources before submit without testing rejection and cancel-before-start.
6. Assuming every `InputStream` stops when its thread is interrupted.
7. Closing channels immediately on caller timeout while async I/O still runs.
8. Failing to check suppressed exceptions when body and close both fail.
9. Using file deletion as proof that an FD closed on Linux.
10. Counting FDs in JVM tests without warm-up or process isolation.
11. Mocking all tests without filesystem integration tests.
12. Failing to test partial initialization when opening the second resource fails.
13. Failing to test close failures or repeated closes.
14. Failing to check `ThreadLocal`/callbacks retaining resources after cancellation.
15. Leaving test executors alive after assertion failures, hanging the suite.
16. Assuming `cancel(true)` forcibly stops native I/O.

## 17. Review and Testing Checklist

Before releasing file I/O code with cancellation, confirm:

- Ownership of streams/channels/files is clearly documented.
- Resources opened by a method are closed via try-with-resources or `finally`.
- Resources borrowed from callers are not closed outside contract.
- Partial initialization failures close all successfully created resources.
- Body exceptions and close exceptions preserve primary/suppressed relationship.
- Success, read failure, write failure, and close failure all have tests.
- Cancel-before-start and executor rejection do not leak reserved resources.
- Cancel-while-running has a separate cleanup signal with a timeout.
- Blocking APIs are tested under real semantics.
- Async channels stay alive until operations/callbacks finish.
- Caller timeouts are distinguished from underlying I/O cancellation.
- Resources currently used by other consumers are never closed.
- Real files are tested in temporary directories.
- FD/handle counts are checked in process-level tests when appropriate.
- Repeated-load/soak tests show no unbounded FD growth.
- Tests use latches/barriers instead of sleep to control races.
- Executors and temporary resources are cleaned up even when tests fail.
- Metrics/logs exist for open, close, cancellation, cleanup duration, and I/O errors.

Testing file closing must prove resources are released on every task exit path. Use try-with-resources to protect synchronous paths, define owners when transitioning to async, and verify cancellation with actual cleanup signals. Combine fault-injecting unit tests, real-file integration tests, and process-level FD monitoring to catch cumulative leaks before they exhaust a process's descriptors.
