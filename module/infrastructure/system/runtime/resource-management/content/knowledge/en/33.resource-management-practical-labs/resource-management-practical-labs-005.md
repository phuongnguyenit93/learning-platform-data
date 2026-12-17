# Bounding Direct Buffers and Verifying Release on Error Paths

Direct buffers let Java I/O work with native memory without always copying data through heap buffers. In exchange, direct memory resides outside the heap, can have its own limit, and can push a container into its memory limit even when the heap still has headroom. An application may allocate properly yet hold buffers too long in queues, fail to return leases on exception branches, or keep using a buffer after returning it to the pool.

This lab builds a fixed-capacity direct buffer pool that bounds both buffer count and total bytes retained. Each acquire returns a lease; the borrower must close the lease on every path. The lab verifies that leases are returned on successful processing, exceptions, capacity exhaustion, or shutdown. It also uses `BufferPoolMXBean` to observe direct memory and distinguishes **returning a lease to the pool** from **freeing a native allocation**.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: learning to manage application runtime resources including CPU, heap and off-heap, threads, files, sockets, connection pools, and buffers. Learners control allocation and reclamation lifecycles, set timeouts, limit load, monitor JVM/container metrics, and handle bottlenecks or leaks. The focus of this lab is managing direct buffers by ownership, bounding capacity, and proving cleanup still occurs on error branches.

## 1. Objectives and Expected Outcomes

After this lab, you will be able to:

1. Distinguish heap memory, direct memory, and container memory.
2. Configure a direct memory cap at the JVM level and a separate budget in the application.
3. Build a pool with fixed buffer count and total capacity.
4. Model ownership using a lease and `AutoCloseable`.
5. Return buffers exactly once on success, exception, and rejection.
6. Prevent the pool from closing while borrowers still hold leases.
7. Measure direct buffer count, total capacity, and memory used.
8. Verify release logic without assuming GC frees native memory immediately.

**Expected outcome:** after each completed or failed branch, `leasedCount` returns to 0 and `availableCount` returns to the pool's capacity. While the pool remains open, total direct capacity stays stable at the configured level.

## 2. Resource Model and Limits

A `ByteBuffer.allocateDirect()` call allocates memory outside the heap. The `ByteBuffer` object itself is a Java object on the heap, but its backing data region lives in native memory.

Three layers of limits must be distinguished:

| Layer | Mechanism | Meaning |
|---|---|---|
| JVM | `-XX:MaxDirectMemorySize` | Limit for JVM-managed direct buffer allocations |
| Application | Pool capacity/byte budget | Limit on direct buffers this workload is allowed to hold |
| Container/OS | cgroup memory limit, process/native limits | Total memory limit the process/container can consume |

Do not set `MaxDirectMemorySize` equal to the entire container memory. The process also needs heap, metaspace, thread stacks, code cache, native libraries, mapped memory, socket buffers, and other overhead.

### 2.1. Budget Breakdown Example

Suppose a container has a 1 GiB memory limit:

| Item | Example Budget |
|---|---:|
| Max heap | 512 MiB |
| Max direct memory | 128 MiB |
| Metaspace, code cache, and JVM native | 96 MiB |
| Thread stacks and native runtime | 64 MiB |
| Native libraries, sockets, and others | 64 MiB |
| Headroom for page cache, fluctuations, and safety margin | 160 MiB |
| **Total** | **1,024 MiB** |

This is an example capacity plan, not a universal sizing formula. You must measure the real working set under load, including RSS/cgroup memory, GC, thread counts, direct buffers, and native allocations. Do not add heap/RSS/cgroup metrics as independent items if they measure overlapping regions.

With a 128 MiB direct budget, you can allocate 64 MiB to this pool, 32 MiB to other clients/libraries, and keep 32 MiB in reserve. The JVM cap remains the aggregate limit; the app pool must sit below the cap so the rest of the process retains headroom.

### 2.2. JVM Cap

Launch example:

~~~bash
java -Xms256m -Xmx512m -XX:MaxDirectMemorySize=128m -jar app.jar
~~~

`MaxDirectMemorySize` caps total direct buffer memory per JVM mechanics. Exceeding the limit can fail allocations with an `OutOfMemoryError` related to direct buffer memory. Do not use forcing allocation up to OOM as a normal test; test admission/pool limits before hitting the hard cap.

A JVM cap does not replace an app-level budget. If multiple components allocate direct buffers, one component can exhaust the shared budget. A pool bounds the workload under its management; quotas must be allocated across components and process-wide direct memory must be monitored.

## 3. Direct Buffers Have No Universal Close Contract

`ByteBuffer.allocateDirect()` returns a `ByteBuffer`, but `ByteBuffer` does not implement `AutoCloseable` and has no public `close()`/`release()` API to deterministically free native memory.

The following operations do not free the native allocation:

- `clear()` only resets position/limit/mark.
- `flip()` switches read/write state.
- `compact()` shifts remaining data.
- Setting the variable to `null` only drops one reference.
- `System.gc()` only hints GC; it is not a guarantee of immediate reclamation.

In this lab, the pool pre-holds a number of direct buffers and reuses them. `Lease.close()` returns the buffer to the pool; that is **releasing the borrow right**, not freeing native memory. When the pool closes and drops all references, direct memory becomes eligible for cleanup per JVM implementation/GC. Do not assert that `BufferPoolMXBean` drops immediately after `pool.close()`.

If deterministic native memory lifetimes are required, consider the Foreign Function & Memory API with `Arena`/`MemorySegment` on supported JDKs. If using a reference-counted library such as Netty, follow `retain()`/`release()` according to the library's ownership reference rules. Do not invoke internal cleaners via reflection as a substitute for a lifecycle contract.

## 4. Designing a Fixed Pool

The lab uses a simple pool with these properties:

- Fixed number of buffers.
- Fixed capacity per buffer.
- Precomputed total capacity: `bufferCount × bufferSize`.
- `acquire(timeout)` waits at most a finite duration.
- When buffers are exhausted, reject instead of allocating unboundedly.
- Each lease can only be returned once.
- The pool does not close while leases remain active.
- After the pool closes, no new leases are granted.

Example configuration: 32 buffers × 1 MiB = 32 MiB direct capacity. If buffers of different sizes are needed, use separate size classes or a weighted byte budget; avoid a single queue holding arbitrary sizes without tracking total bytes.

The pool preallocates all buffers at initialization. If the pool is configured too large or the JVM is already near the direct-memory cap, the constructor may fail during allocation; the pool is not fully constructed and partially created buffers can only be cleaned up by the JVM once references are gone. Pick a budget with headroom and initialize the pool with verified capacity rather than using OOM as an admission mechanism.

### 4.1. Implementing DirectBufferPool

~~~java
import java.nio.ByteBuffer;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DirectBufferPool implements AutoCloseable {
    private final ArrayBlockingQueue<ByteBuffer> available;
    private final int bufferCount;
    private final int bufferSize;
    private int leased;
    private boolean closed;

    public DirectBufferPool(int bufferCount, int bufferSize) {
        if (bufferCount <= 0 || bufferSize <= 0) {
            throw new IllegalArgumentException(
                    "bufferCount and bufferSize must be positive");
        }
        this.available = new ArrayBlockingQueue<>(bufferCount);
        this.bufferCount = bufferCount;
        this.bufferSize = bufferSize;
        for (int i = 0; i < bufferCount; i++) {
            available.add(ByteBuffer.allocateDirect(bufferSize));
        }
    }

    public Lease acquire(Duration timeout) throws InterruptedException {
        Objects.requireNonNull(timeout, "timeout");
        if (timeout.isNegative()) {
            throw new IllegalArgumentException("timeout must not be negative");
        }

        synchronized (this) {
            ensureOpen();
        }

        ByteBuffer buffer = available.poll(
                timeout.toNanos(), TimeUnit.NANOSECONDS);
        if (buffer == null) {
            synchronized (this) {
                ensureOpen();
            }
            throw new RejectedExecutionException(
                    "Direct buffer pool is exhausted");
        }

        synchronized (this) {
            ensureOpen();
            leased++;
        }
        buffer.clear();
        return new Lease(this, buffer);
    }

    private synchronized void release(ByteBuffer buffer) {
        if (leased <= 0) {
            throw new IllegalStateException("No outstanding lease");
        }
        leased--;
        buffer.clear();
        if (!closed && !available.offer(buffer)) {
            throw new IllegalStateException(
                    "Pool invariant violated: no slot for returned buffer");
        }
    }

    public int availableCount() {
        return available.size();
    }

    public synchronized int leasedCount() {
        return leased;
    }

    public int bufferSize() {
        return bufferSize;
    }

    public long configuredCapacityBytes() {
        return (long) bufferCount * bufferSize;
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("Direct buffer pool is closed");
        }
    }

    @Override
    public synchronized void close() {
        if (closed) {
            return;
        }
        if (leased != 0) {
            throw new IllegalStateException(
                    "Cannot close pool while leases are outstanding: " + leased);
        }
        closed = true;
        available.clear();
    }

    public static final class Lease implements AutoCloseable {
        private final DirectBufferPool owner;
        private final ByteBuffer buffer;
        private final AtomicBoolean released = new AtomicBoolean();

        private Lease(DirectBufferPool owner, ByteBuffer buffer) {
            this.owner = owner;
            this.buffer = buffer;
        }

        public ByteBuffer buffer() {
            if (released.get()) {
                throw new IllegalStateException("Lease has been released");
            }
            return buffer;
        }

        @Override
        public void close() {
            if (released.compareAndSet(false, true)) {
                owner.release(buffer);
            }
        }
    }
}
~~~

### 4.2. Reading the Invariants in Code

| Invariant | How It Is Protected |
|---|---|
| No extra allocation when pool is exhausted | `acquire` pulls only from the bounded queue |
| Never exceeds configured buffer count | Queue capacity equals preallocated buffer count |
| Each lease releases at most once | `AtomicBoolean.compareAndSet` in `Lease.close()` |
| Pool cannot close while borrowers hold buffers | `close` checks `leased == 0` |
| No leases issued after close | `ensureOpen` before and after `poll` |
| Buffer is reset on reuse | `clear()` in `acquire` and `release` |
| Buffers are not retained after successful pool close | `available.clear()` drops references from the queue |

This pool is an educational example. A `Lease` is designed for one borrower at a time; do not use the same lease concurrently across threads and do not keep the `ByteBuffer` after the lease has been closed. If a caller retains a reference to the buffer after `Lease.close()`, the pool cannot prevent the caller from continuing to access the memory region being used by another borrower. Encapsulation and the ownership contract must be respected.

### 4.3. Why Does capacityBytes() Not Simply Read Queue Size?

While a buffer is leased, it is not in `available`. Total pool capacity must include both available and leased buffers. Because the pool is fixed, the capacity allocated at pool creation does not change during the pool's lifetime:

\[
\text{poolCapacityBytes}=\text{bufferCount}\times\text{bufferSize}
\]

The `configuredCapacityBytes()` method returns configured capacity, not currently leased bytes. Because the pool is fixed, this value does not change while the pool is alive and remains configuration metadata after the pool closes. If you need to measure bytes currently held by borrowers, use `leasedCount() * bufferSize`; do not use this metric as a substitute for `BufferPoolMXBean` because it only measures capacity belonging to the application's pool.

Note: `buffer.clear()` does not erase old data. If a buffer previously held credentials, tokens, or sensitive payloads, the owner needs to zero the data region before returning the buffer to the pool per security policy. Zeroing the full capacity incurs CPU cost; weigh size, threat model, and whether storing sensitive data in direct buffers can be avoided.

## 5. Using Leases with try-with-resources

The borrower must close the lease whether processing succeeds or throws an exception:

~~~java
try (DirectBufferPool.Lease lease =
             pool.acquire(Duration.ofMillis(100))) {
    ByteBuffer buffer = lease.buffer();
    buffer.put(payload);
    buffer.flip();
    writeToChannel(buffer);
}
~~~

When the block ends, `Lease.close()` returns the buffer to the pool. If `writeToChannel` throws `IOException`, Java still invokes `close`. This is the cleanup path that must be verified in the lab.

Do not close the pool inside a request scope. Requests close only leases. Only the application lifecycle owner closes the pool after stopping admission and waiting for all borrowers to return their leases.

## 6. Verifying Release on Exception Paths

This is the most important test. Intentionally throw an exception after acquiring and writing data into the buffer:

~~~java
@Test
void returnsBufferWhenProcessingFails() throws Exception {
    try (DirectBufferPool pool = new DirectBufferPool(1, 1024)) {
        assertEquals(1, pool.availableCount());
        assertEquals(0, pool.leasedCount());

        assertThrows(IllegalStateException.class, () -> {
            try (DirectBufferPool.Lease lease =
                         pool.acquire(Duration.ofMillis(50))) {
                lease.buffer().put((byte) 7);
                throw new IllegalStateException("simulated processing failure");
            }
        });

        assertEquals(1, pool.availableCount());
        assertEquals(0, pool.leasedCount());
    }
}
~~~

Expected results:

- The exception from processing propagates out.
- `try-with-resources` still invokes `Lease.close()`.
- `leasedCount` drops from 1 back to 0.
- `availableCount` rises back to 1.
- The pool can be closed normally after the lease has been returned.

This test verifies that lease ownership is returned on the error branch. It does not prove the native allocation has been freed; the pool still retains the buffer for reuse.

The test snippets use JUnit Jupiter 5 and static imports for `assertEquals`/`assertThrows`. Run tests in a lab project with the JUnit dependency configured; do not use tests that allocate until hard OOM.

### 6.1. Verifying a Lease Does Not Double-Release

~~~java
@Test
void closingLeaseTwiceDoesNotReturnTwoBuffers() throws Exception {
    try (DirectBufferPool pool = new DirectBufferPool(1, 1024)) {
        DirectBufferPool.Lease lease =
                pool.acquire(Duration.ofMillis(50));

        lease.close();
        lease.close();

        assertEquals(0, pool.leasedCount());
        assertEquals(1, pool.availableCount());
    }
}
~~~

If `close()` is called twice, only the first call transitions ownership state and returns the buffer. The second call is a no-op. This is idempotency of the lease wrapper; do not generalize that every pool/client API shares these close semantics.

### 6.2. Verifying a Buffer Cannot Be Used After Release

~~~java
@Test
void leaseRejectsAccessAfterClose() throws Exception {
    try (DirectBufferPool pool = new DirectBufferPool(1, 1024)) {
        DirectBufferPool.Lease lease =
                pool.acquire(Duration.ofMillis(50));
        lease.close();

        assertThrows(IllegalStateException.class, lease::buffer);
        assertEquals(1, pool.availableCount());
    }
}
~~~

This guard blocks access via `lease.buffer()` after close. It cannot revoke raw `ByteBuffer` references the caller obtained earlier. Therefore, do not store raw references beyond the lease scope and do not share a lease across threads without a clear synchronization protocol.

## 7. Verifying Pool Limits and Rejection

The pool has only one buffer. Hold the first lease and then request a second lease with a short timeout:

~~~java
@Test
void rejectsWhenAllBuffersAreLeased() throws Exception {
    try (DirectBufferPool pool = new DirectBufferPool(1, 1024);
         DirectBufferPool.Lease first =
                 pool.acquire(Duration.ofMillis(50))) {

        assertEquals(0, pool.availableCount());
        assertEquals(1, pool.leasedCount());

        assertThrows(RejectedExecutionException.class,
                () -> pool.acquire(Duration.ofMillis(20)));

        assertEquals(1, pool.leasedCount());
    }
}
~~~

Expected results:

- The pool does not allocate a second buffer.
- The second acquire request waits up to the timeout and is then rejected.
- The first lease still belongs to the first borrower.
- When `try-with-resources` closes the first lease, the buffer returns to available.

Do not turn the acquire timeout into an unbounded wait queue. If a workload needs longer waits, there must be a total deadline, a queue bound, and pending-borrower metrics.

### 7.1. Pool Cannot Close While Leases Remain

~~~java
@Test
void poolCannotCloseWithOutstandingLease() throws Exception {
    DirectBufferPool pool = new DirectBufferPool(1, 1024);
    DirectBufferPool.Lease lease =
            pool.acquire(Duration.ofMillis(50));

    assertThrows(IllegalStateException.class, pool::close);
    assertEquals(1, pool.leasedCount());

    lease.close();
    pool.close();
    assertEquals(0, pool.availableCount());
}
~~~

The first close fails intentionally and the pool remains open. After the borrower returns the lease, the owner closes the pool; the queue is cleared and no buffers remain available. Direct allocations now become eligible for JVM cleanup once no references remain, though the exact time native memory is returned to the OS is not immediately guaranteed.

## 8. Release When I/O Processing Fails

In real code, exceptions typically come from files/sockets/channels rather than an artificial throw statement:

~~~java
void copyPayload(
        DirectBufferPool pool,
        ReadableByteChannel source,
        WritableByteChannel target) throws IOException, InterruptedException {

    try (DirectBufferPool.Lease lease =
                 pool.acquire(Duration.ofMillis(100))) {
        ByteBuffer buffer = lease.buffer();
        int read;
        while ((read = source.read(buffer)) >= 0) {
            if (read == 0) {
                continue;
            }
            buffer.flip();
            while (buffer.hasRemaining()) {
                target.write(buffer);
            }
            buffer.clear();
        }
    }
}
~~~

If `source.read()` or `target.write()` throws `IOException`, the lease is still closed. With non-blocking channels, both `read` and `write` can return 0; real code must wait for readiness via a `Selector` (`OP_READ`/`OP_WRITE`), apply deadlines, and resume when the channel is ready instead of spinning in a busy loop. Do not hold a lease across unbounded I/O waits if doing so would starve the pool.

### 8.1. Error Paths to Test

| Path | Lease Expectation |
|---|---|
| Processing succeeds | Returned to pool |
| Encode/decode throws exception | Returned to pool |
| Source read error | Returned to pool |
| Target write error | Returned to pool |
| Acquire timeout | No lease created, `leased` does not increase |
| Acquire interrupted | No lease created; interrupt handled per policy |
| Executor rejects before task takes ownership | Producer returns lease |
| Task cancelled before starting | Coordinator cleans up task resources |
| Task cancelled while running | Consumer returns lease after actual termination |
| Shutdown | Owner waits for borrowers to return leases before closing pool |

If a task receives ownership of a lease upon successful submission, the producer must not close the lease again after transfer. If submission fails or the task is discarded without running, the party still holding ownership must release it. For executors with rejection handlers that run tasks on the caller, discard, or use shutdown policies, you must know precisely whether the handler executes the task or drops it.

## 9. Observing Direct Memory with BufferPoolMXBean

The JVM provides `BufferPoolMXBean` to observe buffer pools such as `direct` and `mapped`:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public final class DirectBufferMetrics {
    public static void printPools() {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            System.out.printf(
                    "name=%s count=%d capacity=%d memoryUsed=%d%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getTotalCapacity(),
                    pool.getMemoryUsed());
        }
    }
}
~~~

Meanings:

- `getCount()`: number of buffers in the pool observed by the MXBean.
- `getTotalCapacity()`: total capacity of those buffers.
- `getMemoryUsed()`: estimated memory used for the pool; may differ from total capacity due to alignment/overhead and implementation semantics. Some implementations may return `-1` if the value cannot be determined.

Monitor the pool named `direct` to see JVM direct buffers; the `mapped` pool lets you observe mapped buffers separately. Do not equate these two pools with the app pool in the lab, and do not assume they cover all native allocations from third-party libraries.

### 9.1. Snapshots Before and After Tests

Record snapshots:

1. Before creating the application pool.
2. After preallocating direct buffers.
3. While all buffers are leased.
4. After leases are returned.
5. After the application pool closes.

Expectations:

| Moment | App Pool | Direct BufferPoolMXBean |
|---|---|---|
| Before pool creation | No buffers | Baseline |
| After preallocation | Available = N, leased = 0 | Count/capacity increases |
| While all leased | Available = 0, leased = N | Capacity roughly unchanged |
| After release | Available = N, leased = 0 | Capacity still roughly unchanged |
| After pool close | Available = 0, leased = 0 | May not drop immediately |

Key point: releasing a lease does not reduce direct capacity because buffers are reused. After pool close, references are dropped, but native memory cleanup may occur asynchronously depending on the JVM/GC. Do not write flaky tests requiring the MXBean to drop immediately after `close()`.

### 9.2. Recommended Application Metrics

| Metric | Type | Meaning |
|---|---|---|
| `app_direct_pool_capacity_bytes` | Gauge | Total bytes reserved by pool |
| `app_direct_pool_available_buffers` | Gauge | Available buffer count |
| `app_direct_pool_leased_buffers` | Gauge | Currently held leases |
| `app_direct_pool_acquire_total` | Counter | Successful acquires |
| `app_direct_pool_rejected_total` | Counter | Capacity exhaustion/timeouts |
| `app_direct_pool_release_total` | Counter | Returned leases |
| `app_direct_pool_acquire_wait_seconds` | Histogram | Time spent waiting to acquire |
| `app_direct_pool_cleanup_failure_total` | Counter | Cleanup/invariant failures |
| JVM direct buffer count/capacity/used | Gauge | JVM-level observation |

Do not put buffer IDs, request IDs, or object identities into metric labels. Use low-cardinality labels such as pool name, component, and outcome.

## 10. Distinguishing Pool Release, GC Cleanup, and OS Memory Return

There are three distinct events:

1. **Lease release:** the borrower returns the buffer to the pool; the buffer is ready for another borrower.
2. **Java reference release:** the owner drops references to the `ByteBuffer`; the object can become unreachable if no other references exist.
3. **Native memory reclamation:** the JVM cleaner/GC or scoped-memory API actually reclaims the native memory region.

These events do not occur simultaneously. In a reusing pool, step 1 does not trigger step 2 or 3. After pool close, step 2 may occur, but step 3 depends on the JVM implementation and cleanup timing. Process RSS/container memory may also not drop immediately because the allocator or OS keeps pages for reuse.

If deterministic release is required, choose an abstraction with explicit lifetimes:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment memory = arena.allocate(1024 * 1024);
    use(memory);
}
~~~

When the `Arena` closes, the segment is invalidated and the native memory lifetime ends per the FFM contract. Do not pass `MemorySegment` outside the scope after the arena closes. For a specific JDK/API, verify the version and thread-access rules before applying.

## 11. Error Handling and Alertable Invariants

Failures worth monitoring:

- Forgotten lease: `leasedCount` never returns to 0.
- Double release: available count risks exceeding pool capacity.
- Use-after-release: a borrower continues accessing the buffer after returning the lease.
- Premature pool close: shutdown begins while borrowers remain active.
- Continuous acquire timeouts: demand exceeds capacity or borrowers hold buffers too long.
- Direct memory growth outside the app pool: other components allocating direct buffers or mappings.
- Container OOM despite headroom in the direct pool: heap/native/page cache/thread stacks or other memory accounting consuming the budget.

Alerts can be based on:

- `leased_buffers == capacity_buffers` sustained alongside acquire rejections.
- Lease age p95/p99 exceeding budget.
- `leased_buffers` failing to drain after traffic stops.
- Direct `memoryUsed` rising across multiple cycles while app pool capacity stays stable.
- Low cgroup memory headroom even when heap usage does not rise correspondingly.

Do not alert merely because direct buffer count is high if it is a preallocated pool with bounded capacity and stable usage. Compare against configured budgets and trends.

## 12. Steps to Execute the Lab

1. Choose a small JVM direct memory cap sufficient for the lab, e.g., 128 MiB.
2. Create a pool with 4 buffers, 1 MiB each.
3. Record `BufferPoolMXBean` snapshots before and after creating the pool.
4. Write a test for successful acquire/use/release.
5. Write a test throwing an exception after acquire; verify available/leased return to their initial states.
6. Write a test closing a lease twice; verify the pool does not receive a duplicate buffer.
7. Write a test holding all buffers; verify subsequent acquires are rejected after timeout.
8. Write a test closing the pool while a lease is held; verify close is rejected and the pool continues working.
9. Return the lease and then close the pool; verify no buffers remain in the queue.
10. Observe the direct pool MXBean before/after close and note that native cleanup does not necessarily happen immediately.
11. Add I/O exception and task rejection/cancellation tests if the pool is used via an executor.
12. Run repeated workload rounds; verify `leasedCount` returns to 0 and direct capacity never exceeds budget.

## 13. Acceptance Criteria

- The pool never allocates beyond configured buffer count and byte budget.
- Acquire has a finite timeout and rejects when the pool is exhausted.
- All success/error branches return the lease exactly once.
- Failed acquires do not increment `leasedCount`.
- Pool close is rejected while leases remain active.
- After borrowers return all leases, the pool closes successfully.
- No rejected/discarded task loses lease ownership.
- Buffers are not used after a lease is closed.
- JVM direct memory metrics are recorded before/after the workload.
- Lease release is not claimed to mean native memory has been freed.
- Load tests do not cause `leasedCount` to grow unboundedly or direct capacity to exceed budget.

## 14. Extension Exercises

1. Replace the fixed-size pool with two size classes, 64 KiB and 1 MiB; compute total byte budget accurately.
2. Add a fairness policy or semaphore to limit borrowers by priority.
3. Track lease age and alert on borrowers holding buffers too long.
4. Integrate the pool with `WritableByteChannel` and test write failures.
5. Test cancellation before a task runs and while a task is writing; prove which owner releases in each case.
6. Compare a fixed pool against per-request `allocateDirect()`; measure allocation rate, latency, and direct memory.
7. Write an FFM `Arena` version to compare explicit lifetimes with direct `ByteBuffer`.
8. Simulate another component using direct memory outside the pool; verify an app budget does not replace JVM/container monitoring.

## 15. Production Readiness Checklist

- Single designated owner for the pool and a clear contract for borrowers.
- Pool capacity accounted in bytes, not only object count.
- JVM direct memory cap is below the remaining native budget of the process/container.
- Acquire timeout and rejection policy defined.
- Leases closed via `try-with-resources` or matching completion handlers.
- Every exception, rejection, cancellation, and shutdown branch has cleanup.
- Tasks discarded/removed from queues have cleanup hooks.
- Buffers are not released before actual I/O/operation termination.
- Pool shutdown occurs only after borrowers have drained.
- Metrics separate app pool usage from JVM direct buffer usage.
- Alerts are based on saturation, age, and trends, not a single snapshot.
- Load tests and fault tests prove release on error paths.

The lab is complete when all error paths return ownership to the proper owner, the pool never exceeds its byte budget, borrowers cannot use leases after release, and JVM metrics show direct memory remaining stable within budget. With `ByteBuffer.allocateDirect()`, release results must be interpreted accurately: the lab verifies that leases are returned and the pool is bounded; native memory becomes eligible for cleanup only after all references are dropped, unless an API with deterministic lifetimes such as FFM `Arena` is used.
