# Managing a Shared Writer and Resource Lifecycle

## 1. Why Does an Application Need a Shared Writer?

In an application backed by a file store, multiple components often need to write data: business services, message consumers, schedulers, background workers, and audit streams. If each component opens its own `FileChannel` and manages flushing and closing independently, the application ends up with multiple writers competing over the same data root.

That approach introduces several problems:

- Record ordering becomes unpredictable.
- Multiple buffers may flush at different times.
- One component may close a channel while another is still writing.
- Different writers may apply inconsistent durability policies.
- File descriptor counts grow with the number of components.
- Shutdown must coordinate many independent resources.
- A write error in one writer can leave others continuing to write to an unsafe store.

A shared writer establishes a unified control point for appending, flushing, thread synchronization, error tracking, and resource closing. Business components call a single interface; the writer owns the `FileChannel` and executes the write protocol.

## 2. What Does “Shared” Mean in Scope?

Three scopes must be distinguished:

| Scope | How it is shared | Required mechanism |
| --- | --- | --- |
| Multiple components in one application context | Receive the same instance via dependency injection | Singleton scope and thread-safe API |
| Multiple threads in one JVM | Call the same instance concurrently | Locking, single-writer executor, or queue |
| Multiple processes/JVMs sharing a data root | Each process may instantiate its own writer | Process lock or a dedicated writer service |

A Spring singleton is a singleton only within that application context. It does not prevent another JVM or an administrative process from opening the same file.

If the architecture mandates a single writer per data root, that rule must be enforced at the process or service level. Never confuse DI singleton scope with a distributed singleton.

## 3. Clearly Defining Resource Ownership

One component must own the `FileChannel` and be responsible for closing it. Other components interact only through the write interface.

Ownership model:

~~~text
Application lifecycle
       |
       v
SharedFileWriter (single instance)
       |
       +-- Data FileChannel
       |
       +-- Lock FileChannel
       |
       +-- Process ownership FileLock
       |
       +-- Buffer / writer executor (if used)
       |
       +-- Metrics and error state
       |
       v
Data root
~~~

Do not let individual services call `FileChannel.open()` on the same file. Never expose the internal `FileChannel` to callers, because a caller could alter the channel position, close the channel, or write unframed bytes.

The public API should express domain-level write operations such as `append`, `appendDurably`, `flush`, and `close`.

## 4. Designing a Writer State Machine

The writer needs explicit lifecycle states:

| State | Meaning | Permitted actions |
| --- | --- | --- |
| `NEW` | Resources not yet opened | `open` only |
| `OPEN` | Ownership acquired and ready for writes | `append`, `flush` |
| `CLOSING` | Stopping new writes and releasing resources | Wait for in-flight operations to finish |
| `CLOSED` | Closed cleanly | Reject writes |
| `FAILED` | An I/O failure left data state uncertain | Reject new writes; recovery required |

Typical state transitions:

~~~text
NEW -> OPEN -> CLOSING -> CLOSED
          |
          +------ I/O error ------> FAILED -> CLOSING -> FAILED
~~~

Never allow an `append` call to reopen a `FAILED` writer automatically. Before opening a new instance, run the recovery protocol to verify the record tail, checksums, manifest, and commit state.

## 5. Opening the Writer During Startup

Startup should follow an explicit sequence:

1. Read and validate data root configuration.
2. Create required parent directories.
3. Verify filesystem capabilities and access permissions.
4. Acquire the process lock if only one writer is allowed.
5. Run required recovery/checkpoint checks before appending.
6. Open the data file and set a safe append position.
7. Initialize metrics and worker threads if used.
8. Transition the writer to `OPEN`.
9. Only then mark the application ready.

If the writer has not opened cleanly, the application must not accept write requests. Liveness and readiness are distinct: the process may be alive while not yet ready to serve writes.

## 6. Sharing the Instance via Dependency Injection

In a Java application, construct the writer at the composition root and inject it into components that write.

Spring example:

~~~java
@Configuration
class StorageConfiguration {
    @Bean(destroyMethod = "close")
    SharedFileWriter sharedFileWriter(StorageProperties properties)
            throws IOException {
        return SharedFileWriter.open(
                properties.dataFile(),
                properties.writerLockFile());
    }
}

@Service
final class OrderEventStore {
    private final SharedFileWriter writer;

    OrderEventStore(SharedFileWriter writer) {
        this.writer = writer;
    }

    void append(byte[] encodedEvent) throws IOException {
        writer.appendDurably(encodedEvent);
    }
}
~~~

Spring manages a single bean instance in the application context and invokes the destroy method when the context closes. With other frameworks, use the corresponding lifecycle callback.

Never create a new writer per request, never use global static fields to bypass dependency injection, and never let borrowing services close the shared writer themselves.

## 7. Avoid Static Singletons for Lifecycle Management

Static singletons cause recurring issues:

- It is unclear who creates and who closes the resource.
- Unit tests struggle to swap data roots or isolate temporary directories.
- Multiple application contexts may accidentally share state.
- Hot reloads or new classloaders can leak previous resources.
- Startup and shutdown are decoupled from framework lifecycles.
- A one-time initialization failure can stay cached for the lifetime of the process.

An instance managed by the application context gives dependencies, configuration, startup, and shutdown a clear owner.

If a registry is truly needed, the registry itself must have a lifecycle and be scoped by data root; avoid static maps without cleanup mechanisms.

## 8. Serializing Writes Across Multiple Threads

A `FileChannel` can be invoked by multiple threads, yet operations relying on the channel's current position still require synchronization. Two threads appending by reading `size` and setting `position` can overwrite each other or reverse record order.

Options:

- Use a lock around the entire append operation.
- Use a dedicated writer thread owning the channel.
- Use a queue that serializes records prior to writing.
- Use a batch writer with a single explicit commit boundary.

Do not lock only the `write` syscall if encoding headers, payloads, checksums, and allocating sequences must preserve the same order.

The guaranteed order should match the order in which the writer accepts commands or the sequence order assigned by the storage engine.

## 9. Single-Writer Thread Model

A single writer thread is straightforward to reason about when many components write concurrently:

~~~text
Service A ----\
Service B -----+--> bounded queue --> writer thread --> FileChannel
Scheduler -----/                         |
                                         v
                                  force / commit batch
                                         |
                                         v
                                  complete acknowledgements
~~~

The writer thread is the sole owner of the `FileChannel`. Producers simply submit immutable commands into the queue.

Advantages:

- Clear append ordering.
- No thread contention over channel position.
- Multiple records can be grouped into a single batch.
- Backpressure can be enforced cleanly.
- Shutdown can stop accepting commands and drain the queue.

The queue must be bounded. An unbounded queue turns slow storage into uncontrolled heap growth.

## 10. Backpressure When the Writer Falls Behind

When producers outpace the writer, backlog grows. The API needs an explicit policy when the queue is full:

- Block up to a bounded deadline.
- Return an overload error so callers retry per policy.
- Throttle consumers or pause accepting requests.
- Shed non-critical workloads early.
- Use separate quotas for priority classes if needed.

Never silently drop a record that the caller already considers accepted. Distinguish:

- `REJECTED`: writer has not accepted the write obligation.
- `ACCEPTED`: command is queued, though not yet durable.
- `WRITTEN`: bytes have been written to `FileChannel`.
- `DURABLE`: forcing per the durability contract has completed.

State names and API responses must make the guarantee explicit.

## 11. Distinguishing Append from Durable Acknowledgement

A successful `channel.write()` call does not mean data will survive power loss.

Two API levels can be provided:

~~~java
writer.append(frame);        // Transferred bytes to FileChannel
writer.appendDurably(frame); // Write and force per durability contract
~~~

If the application confirms success to users after a non-forced `append`, it responds before data is forced. That is valid only if the business domain accepts that durability window.

For critical data, return a durable acknowledgement only after `force` succeeds. With group commit, multiple records can be acknowledged together after one `force`.

## 12. Group Commit and Flush Policy

Forcing after every single record is simple but can reduce throughput. Group commit batches multiple records:

1. The writer pulls a batch.
2. All frames are written in order.
3. `force(true)` runs per policy.
4. Only after `force` succeeds are acknowledgements completed for all records in the batch.
5. If `force` fails, never report any record in that batch as durable.

Policies can trigger on:

- Force every record.
- Force by batch size.
- Force by maximum elapsed interval.
- Force whenever a record requires strong durability.
- Force prior to publishing a manifest or checkpoint.

Bound batch wait times so latency does not grow unboundedly. `force` semantics still depend on the filesystem, provider, device, and storage configuration.

## 13. Record Framing Supports Recovery After Partial Writes

If a process stops mid-record, the file can end with an incomplete tail. Records should use explicit framing, for example:

~~~text
[length][sequence][payload][checksum]
~~~

During recovery:

- Read `length` and check bounds before allocating.
- Verify the record has full payload and checksum bytes.
- Accept only complete frames.
- Identify a truncated trailing tail per the format protocol.
- Truncate incomplete tails only when recovery policy permits.
- Force metadata after truncation per the durability contract.
- Never skip corruption in the middle of a file as if it were a normal tail.

The writer does not infer commit status merely because bytes exist in the file. Commit markers, sequences, and manifests must define valid boundaries.

## 14. Preventing Multiple Processes from Writing the Data Root

An in-JVM singleton does not protect files from other processes.

If the architecture mandates a single writer process, use a stable lock file:

- Open the lock file.
- Call `FileChannel.tryLock()`.
- If the lock cannot be acquired, fail startup or enter read-only mode per policy.
- Hold `FileLock` for the entire lifetime of the active writer.
- Release it only after flushing and closing the data channel.

Do not delete the lock file when the process stops. Processes must lock the same stable file identity; deleting and recreating a lock file can let two processes lock different inodes/file objects.

`FileLock` is typically advisory. All processes must adhere to the protocol, and filesystem semantics—especially on network filesystems—must be verified.

## 15. Java 17 Example for SharedFileWriter

The example below illustrates a synchronous writer with process locking, thread locking, and error state tracking. The input `encodedFrame` must already be a complete encoded record with length/checksum per the application's format.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;
import java.util.concurrent.locks.ReentrantLock;

final class SharedFileWriter implements AutoCloseable {
    enum State {
        OPEN, CLOSING, CLOSED, FAILED
    }

    private final FileChannel dataChannel;
    private final FileChannel lockChannel;
    private final FileLock processLock;
    private final ReentrantLock gate = new ReentrantLock();

    private State state = State.OPEN;
    private IOException writeFailure;
    private IOException closeFailure;
    private boolean resourcesReleased;

    private SharedFileWriter(
            FileChannel dataChannel,
            FileChannel lockChannel,
            FileLock processLock) {
        this.dataChannel = dataChannel;
        this.lockChannel = lockChannel;
        this.processLock = processLock;
    }

    static SharedFileWriter open(Path dataFile, Path lockFile)
            throws IOException {

        Path data = Objects.requireNonNull(dataFile)
                .toAbsolutePath().normalize();
        Path lock = Objects.requireNonNull(lockFile)
                .toAbsolutePath().normalize();

        if (data.equals(lock) || data.getParent() == null
                || lock.getParent() == null) {
            throw new IOException("Invalid data path or lock path");
        }

        Files.createDirectories(data.getParent());
        Files.createDirectories(lock.getParent());

        FileChannel lockChannel = FileChannel.open(
                lock, StandardOpenOption.CREATE, StandardOpenOption.WRITE);
        FileLock processLock = null;
        FileChannel dataChannel = null;

        try {
            try {
                processLock = lockChannel.tryLock();
            } catch (OverlappingFileLockException alreadyLockedInJvm) {
                throw new IOException(
                        "Writer is already open in this JVM",
                        alreadyLockedInJvm);
            }

            if (processLock == null) {
                throw new IOException("Data root is held by another writer process");
            }

            dataChannel = FileChannel.open(
                    data, StandardOpenOption.CREATE, StandardOpenOption.WRITE);
            dataChannel.position(dataChannel.size());

            return new SharedFileWriter(
                    dataChannel, lockChannel, processLock);

        } catch (IOException | RuntimeException failure) {
            closeOnFailure(dataChannel, failure);
            closeOnFailure(processLock, failure);
            closeOnFailure(lockChannel, failure);
            throw failure;
        }
    }

    public void append(byte[] encodedFrame) throws IOException {
        appendInternal(encodedFrame, false);
    }

    public void appendDurably(byte[] encodedFrame) throws IOException {
        appendInternal(encodedFrame, true);
    }

    private void appendInternal(byte[] encodedFrame, boolean force)
            throws IOException {

        byte[] stableFrame = Objects.requireNonNull(encodedFrame).clone();
        if (stableFrame.length == 0) {
            throw new IllegalArgumentException("Empty record frame");
        }

        gate.lock();
        try {
            ensureOpen();

            try {
                writeFully(dataChannel, ByteBuffer.wrap(stableFrame));
                if (force) {
                    dataChannel.force(true);
                }
            } catch (IOException failure) {
                state = State.FAILED;
                writeFailure = failure;
                throw failure;
            }
        } finally {
            gate.unlock();
        }
    }

    public void flushDurably() throws IOException {
        gate.lock();
        try {
            ensureOpen();
            try {
                dataChannel.force(true);
            } catch (IOException failure) {
                state = State.FAILED;
                writeFailure = failure;
                throw failure;
            }
        } finally {
            gate.unlock();
        }
    }

    private void ensureOpen() throws IOException {
        if (state != State.OPEN) {
            throw new IOException(
                    "Writer is not OPEN: " + state,
                    writeFailure);
        }
    }

    private static void writeFully(
            FileChannel channel,
            ByteBuffer buffer) throws IOException {

        int zeroWrites = 0;
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count < 0) {
                throw new IOException("Unable to complete record frame");
            }
            if (count == 0) {
                if (++zeroWrites > 16) {
                    throw new IOException("FileChannel write made no progress");
                }
                Thread.onSpinWait();
            } else {
                zeroWrites = 0;
            }
        }
    }

    @Override
    public void close() throws IOException {
        gate.lock();
        try {
            if (resourcesReleased) {
                if (closeFailure != null) {
                    throw closeFailure;
                }
                return;
            }

            State previous = state;
            state = State.CLOSING;
            IOException problem = null;

            // Force only if the writer has not entered a failed state.
            if (previous == State.OPEN) {
                try {
                    dataChannel.force(true);
                } catch (IOException failure) {
                    problem = failure;
                }
            }

            try {
                dataChannel.close();
            } catch (IOException failure) {
                problem = combine(problem, failure);
            }

            try {
                processLock.release();
            } catch (IOException failure) {
                problem = combine(problem, failure);
            }

            try {
                lockChannel.close();
            } catch (IOException failure) {
                problem = combine(problem, failure);
            }

            resourcesReleased = true;
            closeFailure = problem;
            state = (previous == State.FAILED || problem != null)
                    ? State.FAILED : State.CLOSED;

            if (problem != null) {
                throw problem;
            }
        } finally {
            gate.unlock();
        }
    }

    private static IOException combine(
            IOException first,
            IOException next) {
        if (first == null) {
            return next;
        }
        first.addSuppressed(next);
        return first;
    }

    private static void closeOnFailure(
            AutoCloseable resource,
            Throwable primary) {
        if (resource == null) {
            return;
        }
        try {
            resource.close();
        } catch (Exception closeError) {
            primary.addSuppressed(closeError);
        }
    }
}
~~~

This is a synchronous illustrative pattern, not a complete storage engine. Production requires recovery prior to opening appends, frame size limits, sequence allocation, checksums, a manifest/commit protocol, metrics, and tests on the deployment filesystem.

## 16. Understanding Limits When a Write Fails Mid-Way

A write call can write part of a frame before encountering an `IOException`. Callers cannot infer that zero bytes were written.

When a failure occurs:

- Mark the writer `FAILED`.
- Reject new appends.
- Never blindly retry the same record on the old channel.
- Record the operation ID and sequence for recovery reconciliation.
- On restart, scan the frame tail and commit metadata.
- Truncate the tail only per a verified recovery protocol.

If a caller retries with a new record ID, duplicates may occur. Use an idempotency key or stable transaction ID so reconciliation detects the prior write.

## 17. Close Must Be Idempotent and Wait for In-Flight Operations

`close` must synchronize with `append`. If an append holds the lifecycle lock, `close` must wait for that operation to complete. Once `close` transitions state to `CLOSING`, all new appends must be rejected.

Required properties:

- Calling `close` multiple times does not release resources twice.
- `close` does not run concurrently with writes.
- `force` executes before closing if the writer is still healthy.
- All resources are released even if one close step fails.
- Close errors are returned or recorded, never swallowed.
- `FAILED` never transitions back to `OPEN`.

Do not hold the lifecycle lock while waiting indefinitely on external work. If using a queue, draining must have a deadline and cancellation policy.

## 18. Ordered Graceful Shutdown

A safe shutdown sequence executes:

1. Mark the application unready to stop accepting new write requests.
2. Stop schedulers and consumers from generating new records.
3. Stop admitting new commands into the writer queue.
4. Wait for in-flight requests to complete within the configured deadline.
5. Drain accepted commands.
6. Force the final batch per durability policy.
7. Write checkpoints/commit markers if required by the protocol.
8. Close the data channel.
9. Release the process lock.
10. Close the lock channel and auxiliary resources.
11. Mark the application terminated.

Never release the process lock before the data channel has been handled and closed. If another process acquires the lock and appends while the old writer is still flushing, two writers can corrupt ordering or metadata.

## 19. Shutdown Timeouts and Incomplete Operations

Applications typically have a shutdown deadline. If queue draining does not finish within that deadline, an explicit policy is required:

- Continue waiting if data is critical and the orchestrator permits.
- Report a shutdown failure and preserve unclean state.
- Cancel commands not yet picked up by the writer if the contract allows.
- Never report commands that have not been forced as durable.
- Preserve the journal so recovery can reconcile unfinished obligations.

Never treat a queue as drained merely because shutdown was invoked. Verify counts of accepted, completed, and failed commands.

For orchestrators, configure the graceful termination grace period to exceed expected peak-load drain/force time with headroom.

## 20. Shutdown Hooks Do Not Replace Lifecycle Managers

Java shutdown hooks are useful as a last line of defense, but are not guaranteed to run in all situations:

- Forced process kill (`SIGKILL`).
- Power loss.
- Kernel crash.
- Immediate runtime termination.
- Hung hooks or contention with other threads.

Use framework lifecycle callbacks or service manager hooks as the primary shutdown path. A shutdown hook is only best-effort and must never replace a WAL, recovery, or atomic commit protocol.

## 21. Integrating with Spring Lifecycle

In Spring, a bean can declare a destroy method so the context invokes `close`:

~~~java
@Bean(destroyMethod = "close")
SharedFileWriter sharedFileWriter(StorageProperties properties)
        throws IOException {
    return SharedFileWriter.open(
            properties.dataFile(),
            properties.writerLockFile());
}
~~~

Services receive the writer via constructor injection. Never let individual services call `close` when stopping; the writer closes only when the application context shuts down.

If consumers must stop before the writer, declare explicit lifecycle ordering or a coordinator that stops producers, drains the queue, and only then closes the writer. Never rely on arbitrary bean destruction order.

## 22. Resource Ownership Across Multiple Components

Components calling the writer own only API invocations, not the underlying resources.

Convention:

| Component | Responsibility |
| --- | --- |
| Application lifecycle coordinator | Startup/shutdown and readiness |
| `SharedFileWriter` | `FileChannel`, locks, `force`, and state |
| Business services | Create records and handle outcomes |
| Queue/producer | Backpressure and command lifecycle |
| Recovery manager | Validate data before opening writer |
| Metrics collector | Read state and counters; never closes writer |

Never expose `getFileChannel()` to external services. For reading data, use dedicated readers with independent lifecycles.

## 23. Separating Writers and Readers

Readers typically have different lifetimes from writers. A reader may keep a snapshot or channel open while the writer continues appending.

Provide:

- A shared writer managing appends.
- A reader factory opening read-only channels against snapshots.
- Snapshots/manifests defining the generation and sequence visible to readers.
- Reader leases or pins so cleanup does not delete in-use files.
- Reader `close` independent of writer `close`.

Never let a component read directly through the writer's channel, as that can alter channel position or violate synchronization.

When the writer shuts down, open readers may continue reading immutable generations per policy; this behavior must be explicitly defined.

## 24. Rotation and Writer Reconfiguration

When rotating a data file or switching generations, never swap the channel reference and abandon the old channel.

Safe rotation typically includes:

1. Stop accepting writes for the current generation.
2. Drain the queue.
3. Force and seal the segment.
4. Write the manifest/checkpoint.
5. Publish the new generation/segment.
6. Open the new channel.
7. Transition writer state to the new generation.
8. Clean up old segments only once no reader or backup dependencies remain.

When changing the data root or lock path, create a new writer lifecycle after cleanly closing the previous instance. Never swap configuration while writes are in flight.

## 25. Lock Ordering and Deadlock Avoidance

If the writer uses multiple locks, establish a strict acquisition order. For example:

~~~text
Application lifecycle lock
          |
          v
Writer queue admission
          |
          v
Writer state lock
          |
          v
FileChannel operation
~~~

Never allow callbacks from the writer to invoke components holding the application lifecycle lock if those callbacks wait on the writer. Avoid holding locks while calling networks, KMS, or external services.

Never acquire a lock file after opening a data file in one code path while acquiring them in reverse order in another. Document lock ordering and test shutdown concurrently with appends.

## 26. Metrics for Monitoring Writer Lifecycle

Useful metrics:

| Metric | Type | Meaning |
| --- | --- | --- |
| `file_writer_state` | Gauge/enum | `NEW`, `OPEN`, `CLOSING`, `CLOSED`, `FAILED` |
| `file_writer_open_total` | Counter | Number of times writer opened |
| `file_writer_close_total` | Counter | Number of times writer closed |
| `file_writer_active` | Gauge | Active writer indicator |
| `file_writer_append_total` | Counter | Appended record count |
| `file_writer_append_failures_total` | Counter | Failed append count |
| `file_writer_force_total` | Counter | Force operation count |
| `file_writer_force_duration_seconds` | Histogram | Force latency |
| `file_writer_queue_depth` | Gauge | Queued command count |
| `file_writer_queue_rejected_total` | Counter | Rejected command count |
| `file_writer_in_flight` | Gauge | In-flight command count |
| `file_writer_shutdown_drain_seconds` | Histogram | Drain time during shutdown |
| `file_writer_lock_acquire_failures_total` | Counter | Process lock acquisition failures |

Do not use data paths or record IDs as metric labels. Detailed identifiers belong in structured logs with appropriate access control.

## 27. Testing Lifecycle and Concurrency

Minimum test matrix:

| Scenario | What to verify |
| --- | --- |
| Two services injected with same bean | Both share one writer instance |
| Multiple threads appending | Frames never interleave |
| Append concurrent with close | Close waits for active write; new writes rejected |
| Calling close twice | No double-close or unexpected error |
| Writer lock held by another process | Startup fails or enters read-only per policy |
| Write fails mid-frame | Writer enters `FAILED`; recovery detects tail |
| Force fails | Durable acknowledgement never returned |
| Queue full | Backpressure/rejection matches contract |
| Shutdown with queued commands | Drains or reports timeout accurately |
| Crash before force | Record not treated as durable |
| Crash after force before response | Retry creates no duplicates |
| Lock release fails | Error reported; clean shutdown not claimed |

Use temporary directories for unit/integration tests and also run against filesystems/providers matching production. Test `FileLock` separately on network filesystems if deployment uses them.

## 28. Integrating with Multi-Instance Deployments

When running multiple replicas, each replica creates its own application context and `SharedFileWriter`.

Architectural options:

- Designate one replica as the writer owner.
- Run a standalone writer service receiving commands from application replicas.
- Have each process write its own log and merge via a protocol.
- Use a shared filesystem with `FileLock` if semantics are verified and all processes comply.

Never mount the same data root across multiple pods and assume a DI singleton bean protects data. When writer ownership transfers, use fencing/lease or lock protocols to prevent two owners from overlapping during handoff.

Readiness of non-writer instances must accurately reflect their role: they may be ready to serve reads or forward commands to the writer service.

## 29. Runbook When the Writer Fails to Open or Close

When startup fails to acquire the lock:

1. Identify the owning process and data root.
2. Verify lock file identity and filesystem.
3. Determine whether the old process is still active or shutting down.
4. Never delete the lock file to force startup.
5. If the owner died, verify the OS released the lock.
6. Run recovery before opening a new writer.

When shutdown hangs:

1. Check queue depth and in-flight commands.
2. Collect thread dumps and inspect pending I/O.
3. Determine whether `force` or `close` is stalled on a slow filesystem.
4. Verify the process lock is still held.
5. Capture error state and recovery status.
6. Force-terminate only per incident procedure; run recovery afterward.

Never treat process disappearance as proof that data was flushed. Recovery must determine the commit point from logs and manifests.

## 30. Production Readiness Checklist for Shared Writers

| Question | Required evidence |
| --- | --- |
| Is there exactly one owner per data root? | DI scope and process lock |
| Is `FileChannel` kept encapsulated? | Clear API ownership |
| Are writing threads serialized? | Locking or single-writer executor |
| Is the queue bounded? | Backpressure policy |
| Are append and durable ACK separated? | API contract |
| Do records include framing and checksums? | Recovery protocol |
| Do write/force failures transition to `FAILED`? | State machine |
| Does close wait for in-flight writes? | Concurrency tests |
| Is close idempotent? | Lifecycle tests |
| Does startup run recovery before appending? | Startup sequence |
| Is the process lock held until data channel closes? | Lock lifecycle |
| Does shutdown drain and force? | Graceful shutdown tests |
| Is there a shutdown timeout policy? | Deployment configuration |
| Are multi-process/multi-instance scenarios handled? | Integration tests |
| Are queue, force, failure, and drain metrics collected? | Dashboards/alerts |
| Have crash and restart been tested on target filesystem? | Recovery evidence |

Managing a shared writer is an application-wide ownership and lifecycle problem. Creating a single instance at startup, sharing it via dependency injection, serializing writes, separating append from durable acknowledgement, holding the process lock, and closing after draining allows components to write to the file store under a single consistent contract. Whenever an I/O failure leaves state uncertain, the writer must halt writes and let recovery establish the commit point before reopening, preventing the application from appending onto a file with an unverified tail.
