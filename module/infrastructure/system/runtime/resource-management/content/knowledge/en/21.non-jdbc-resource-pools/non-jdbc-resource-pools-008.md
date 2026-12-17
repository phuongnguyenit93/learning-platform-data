# Resetting State Before Passing a Resource to Another Borrower

## Why must a resource pool reset state before lending again?

Resource pools retain and reuse objects or handles that are expensive to create anew, such as buffers, parsers, compressors, native contexts, client sessions, or I/O resources. When a borrower returns a resource, the object may still hold data, configuration, and state from the prior usage.

If the pool hands that resource to the next borrower without resetting it, stale state can corrupt the new request:

- Buffers still retain `position`, `limit`, or old payload bytes.
- Parsers still hold tokens, namespaces, error flags, or references from the previous document.
- Compressors/decompressors still retain old dictionaries or stream state.
- Mutable objects still hold collections, callbacks, tenant IDs, or credentials from the previous borrower.
- Temporary files still have old content at the end of the file or the file pointer is not rewound to the beginning.
- Protocol sessions still hold unread responses, transactions, or unclosed authentication contexts.

This is not merely a logic bug. If stale data contains sensitive information, the new borrower can read the previous borrower's data. If the resource carries lingering error state, subsequent operations can fail in hard-to-reproduce ways. Therefore, a pool needs an explicit contract: **the borrower finishes and relinquishes usage rights; the pool resets/passivates; the pool verifies invariants; only then does the resource return to idle to be issued to another borrower**.

## 1. Lifecycle of a pooled resource

A typical lifecycle includes:

1. **Create**: create the resource and initialize baseline configuration.
2. **Borrow**: the pool issues the resource to exactly one borrower; the borrower holds exclusive usage rights for the lease.
3. **Activate**: prepare the resource for the new turn, if the resource type requires this step.
4. **Use**: the borrower performs work within the lease scope.
5. **Return**: the borrower stops all synchronous and asynchronous operations on the resource, then returns the lease.
6. **Passivate/reset**: the pool clears state per contract, restoring the resource to baseline.
7. **Validate**: verify the resource remains safe to reuse.
8. **Idle**: the resource enters the pool awaiting the next borrower.
9. **Destroy**: if the resource is broken, reset fails, or it aged out, the pool closes/frees the resource instead of reusing it.

```mermaid
flowchart TD
    A[Create resource] --> B[Borrow exclusive lease]
    B --> C[Activate]
    C --> D[Borrower uses resource]
    D --> E[Borrower stops all operations]
    E --> F[Return resource]
    F --> G[Passivate / reset state]
    G --> H{Reset and validation pass?}
    H -->|Yes| I[Idle pool]
    I --> B
    H -->|No| J[Destroy resource]
    J --> K[Create replacement when needed]
```

`Activate` and `passivate` are common terms in object pool libraries. Not every resource needs both. What matters is that the pool defines clear state guarantees before a borrower receives the resource and after the borrower returns it.

## 2. Distinguishing reset, cleanup, validation, and destroy

These steps serve distinct purposes:

| Activity | Purpose | Example |
|---|---|---|
| Reset/passivate | Clear prior borrower-specific state and restore object to baseline | Clear buffer, clear collections, reset parser |
| Cleanup | Terminate auxiliary resources created during the lease | Close streams, delete temp files, unregister listeners |
| Validation | Verify the resource remains valid and meets reuse invariants | Buffer still writable, native handle unclosed |
| Activate | Prepare baseline for the new borrower | Set default mode, attach new context |
| Destroy/invalidate | Evict resources that cannot be reset or are unsafe | Close channel, free native memory |

Reset cannot replace cleanup. For example, resetting a parser does not automatically close a file stream opened by the borrower. Cleanup also does not necessarily erase state inside the object: closing a temporary stream does not wipe data in a retained buffer.

Validation does not mean testing every business operation. It verifies sufficient invariants to decide whether the resource can be re-issued. A resource can pass validation at check time and break right afterward; borrowers must still handle runtime errors.

## 3. Defining baseline and reset contracts

Before pooling a resource type, document the clean state that a new borrower is permitted to see. The contract should answer:

1. Which fields must return to default values?
2. Which old data must be erased from heap/off-heap or storage?
3. Which auxiliary resources must be closed or unregistered?
4. Which states are unresettable and force destruction?
5. Can reset throw errors or time out?
6. Is reset idempotent—that is, safe to invoke repeatedly?
7. Can the resource be reset while I/O or callbacks are still running?
8. Which invariants must validation check after reset?

Example baseline for a buffer pool:

| Property | Baseline before lending |
|---|---|
| `position` | `0` |
| `limit` | `capacity` |
| `mark` | Discarded / none |
| Byte contents | Zeroed if the buffer ever held sensitive data |
| Ownership | No prior borrower or active I/O accessing it |
| Status | Writable, unclosed, matching expected capacity |
| Metadata | No lingering request IDs, tenant IDs, or old callbacks |

Not every resource needs full content erasure. Resetting only `position`/`limit` may suffice for buffers holding non-sensitive data if code always overwrites before reading. However, if buffers hold tokens, PII, secrets, or tenant payloads, wipe old bytes before handing to another borrower.

## 4. Resetting `ByteBuffer` properly

`ByteBuffer.clear()` does not erase data. It only sets `position = 0`, `limit = capacity`, and discards the mark. Bytes from previous uses remain intact in memory.

Example resetting a reusable buffer:

```java
import java.nio.ByteBuffer;

static void resetForNextBorrower(ByteBuffer buffer, boolean containsSensitiveData) {
    if (buffer.isReadOnly()) {
        throw new IllegalStateException("Pooled buffer must be writable");
    }

    buffer.clear();
    if (containsSensitiveData) {
        while (buffer.hasRemaining()) {
            buffer.put((byte) 0);
        }
    }
    buffer.clear();
}
```

After writing zeros, call `clear()` again so the new borrower sees a writable region from the start. This works for writable heap or direct buffers. Read-only buffers cannot be zeroed.

### 4.1. When is zeroing necessary?

Zeroing has CPU cost proportional to capacity. Enable it only for buffer classes that may hold sensitive data or when contracts forbid exposing stale bytes. If data is non-sensitive, resetting position/limit and ensuring writes precede reads may be more suitable.

Never rely on `ByteBuffer.clear()` to erase secrets. Also never return a buffer to the pool while asynchronous I/O or native operations may still read/write that memory region; premature reset can corrupt in-flight data and leak contents to another consumer.

### 4.2. Heap and direct buffers

With heap buffers, data resides in a backing array that may be exposed via `array()` if permitted. With direct buffers, data resides off-heap; zeroing can still be done via `put()` calls when writable, though CPU cost and native memory lifecycle must be accounted for.

If the pool uses buffer slices/duplicates, understand that views share the same backing memory. Resetting one view does not isolate memory from another view; no old aliases may survive after the lease returns to the pool.

## 5. Resetting mutable objects and parsers

Mutable objects may retain state beyond primary payload data:

- Collections/lists/maps holding items from the previous borrower.
- Error flags or stale exceptions.
- Locales, timezones, tenants, or authorization contexts.
- Callbacks, listeners, or references to requests/responses.
- Counters, offsets, sequence numbers, or parser state.
- Thread-locals or execution-bound contexts.

Reset should clear both data and references so GC can reclaim unused objects. In particular, never retain references to large requests inside a long-lived pooled object; one stale field can keep an entire object graph alive.

Example:

```java
import java.util.ArrayList;
import java.util.List;

final class ReusableParser {
    private final StringBuilder text = new StringBuilder();
    private final List<String> tokens = new ArrayList<>();
    private String tenantId;
    private RuntimeException previousFailure;
    private boolean failed;

    void begin(String tenant) {
        if (failed) {
            throw new IllegalStateException("Parser must be reset before reuse");
        }
        tenantId = tenant;
    }

    void reset() {
        text.setLength(0);
        tokens.clear();
        tenantId = null;
        previousFailure = null;
        failed = false;
    }

    void markFailed(RuntimeException failure) {
        previousFailure = failure;
        failed = true;
    }
}
```

This example illustrates simple state only. If the underlying parser is a library with its own `reset()`, invoke that API per contract. If the parser fails into an unrecoverable state or holds indeterminate native state, destroying it and creating a new instance is safer.

### 5.1. Resetting `CharsetDecoder` and codecs

Decoders/encoders can retain state across calls, especially when a character or frame spans multiple chunks. When reusing, invoke the API's `reset()` after the previous operation finishes and flushes/finalizes per the codec protocol.

Never reset a decoder while input bytes or output from the previous operation remain unprocessed. Never share one decoder concurrently across borrowers.

## 6. Resetting compressors, inflaters, and native contexts

Resources with native state typically have distinct reset and destroy APIs.

Java `Deflater` example:

```java
import java.util.zip.Deflater;

Deflater deflater = new Deflater();
deflater.setInput(inputBytes);
deflater.finish();
while (!deflater.finished()) {
    int count = deflater.deflate(outputBuffer);
    consume(outputBuffer, count);
}

// Passivation for reuse: reset only after output has been consumed.
deflater.reset();
// Destroy on eviction from pool: call deflater.end() exactly once.
```

`Deflater.reset()` returns the compressor to initial state for reuse; `Deflater.end()` frees native state and must not be called if the instance is going to be reused. `Inflater` follows similar semantics with `reset()` and `end()`.

For other native contexts, check carefully which API resets state and which frees the handle. If reset fails or the native handle may be corrupted, do not put the object back in the pool. Call destroy once according to ownership.

## 7. Resources with file, socket, or protocol state

Not every resource is safe to reuse simply by resetting a few fields.

### 7.1. Files and file handles

If a pool reuses a file handle, determine:

- Is the file pointer/position reset to the expected offset?
- Is the file truncated or old data cleared?
- Are output buffers flushed and closed?
- Have old locks/file mappings been released?
- Is the filename isolated per borrower without colliding across tenants?

If a file holds data from a previous borrower, seeking back to offset 0 is not enough. Safe truncation/overwriting or using a fresh file is required. For temporary files, creating a new unique file per lease and deleting it upon completion is usually safer than reusing files with complex state.

### 7.2. Sockets and protocol connections

An open TCP socket carries both protocol state and peer state. To reuse a connection, ensure the previous request consumed the full response, no trailing frames remain, no old transaction/session context lingers, and the protocol allows reuse. For HTTP, connection pools/clients manage framing and reuse; do not take raw sockets and merely clear buffers.

If you cannot prove the stream rests on a valid message boundary, close the connection. Even one leftover response byte can be misinterpreted as the response to the next request.

### 7.3. Authentication and tenant context

Never allow credentials, tenant IDs, authorization headers, trace contexts, or session variables from a prior borrower to persist in a re-issued resource. If a resource represents an authenticated session whose identity cannot be safely reset, the pool must partition by identity or destroy the session upon return.

Never use a shared pool to reuse an authenticated session across different tenants unless the protocol has an explicit logout/reset API and the pool verifies post-reset state.

## 8. Return contract: borrower must stop before reset

A pool can only reset safely once the borrower stops accessing the resource. A common mistake is returning a buffer/resource right after submitting an async task:

```java
PooledBuffer buffer = pool.borrowObject();
executor.submit(() -> writeToNetwork(buffer));
pool.returnObject(buffer); // Wrong: task may still be using the buffer.
```

The network task may still read the buffer after the pool has handed it to another borrower. The result is data races, overwritten data, or cross-request data leaks.

Wait until completion/cancellation actually ends before returning the lease:

```java
PooledBuffer buffer = pool.borrowObject();
boolean reusable = false;
try {
    CompletionStage<Void> write = writeToNetworkAsync(buffer);
    write.toCompletableFuture().join();
    reusable = true;
} finally {
    if (reusable) {
        pool.returnObject(buffer);
    } else {
        pool.invalidateObject(buffer);
    }
}
```

This example assumes `writeToNetworkAsync` completes only when no further access to the buffer occurs. If the API only signals caller cancellation while native I/O still accesses the memory, do not return the buffer yet; wait for the callback/contract confirming the operation has terminated.

## 9. Reset failure: invalidate and destroy

Reset can fail because a stream cannot close, a native handle errored, a parser sits in an unrecoverable state, or validation catches a broken invariant. Never catch the exception and still put the resource back into idle.

Safe sequence:

1. Mark the resource ineligible for reuse.
2. Prevent new borrowers from receiving it.
3. Attempt to clean up auxiliary resources that can still close safely.
4. Invoke destroy/free/close per ownership.
5. Record metrics/logs with the cause and resource type.
6. Pool creates a replacement when needed and capacity permits.

If destroy also fails, log the cleanup error and track the leaked resource. Never silently treat it as freed.

### 9.1. Reset should be idempotent

When possible, design reset so repeated calls still leave the resource at the same baseline. This helps when cleanup runs from multiple error branches or retries. However, idempotent reset does not allow multiple borrowers to call reset concurrently; leases must remain exclusive.

### 9.2. Distinguish borrower errors from resource errors

A borrower may throw an exception while the resource remains resettable. Conversely, a borrower may exit normally while leaving the resource in an unsafe state. Do not base reuse solely on whether the operation succeeded or failed; verify the reset/validation contract.

## 10. Example with Apache Commons Pool

Apache Commons Pool provides lifecycle hooks for object pools. `PooledObjectFactory`/`BasePooledObjectFactory` lets you define create, activate, passivate, validate, and destroy.

Example buffer pool:

```java
import java.nio.ByteBuffer;
import org.apache.commons.pool2.BasePooledObjectFactory;
import org.apache.commons.pool2.PooledObject;
import org.apache.commons.pool2.impl.DefaultPooledObject;

final class PooledBuffer implements AutoCloseable {
    private final ByteBuffer buffer;
    private boolean closed;

    PooledBuffer(int capacity) {
        this.buffer = ByteBuffer.allocateDirect(capacity);
    }

    ByteBuffer buffer() {
        if (closed) {
            throw new IllegalStateException("Buffer resource is closed");
        }
        return buffer;
    }

    void resetForNextBorrower() {
        if (closed || buffer.isReadOnly()) {
            throw new IllegalStateException("Buffer cannot be reused");
        }
        buffer.clear();
        while (buffer.hasRemaining()) {
            buffer.put((byte) 0);
        }
        buffer.clear();
    }

    boolean isUsable() {
        return !closed && !buffer.isReadOnly() && buffer.capacity() > 0;
    }

    boolean isAtBaseline() {
        return isUsable()
                && buffer.position() == 0
                && buffer.limit() == buffer.capacity();
    }

    @Override
    public void close() {
        closed = true;
        // Direct buffer native memory is managed and reclaimed by the JVM later;
        // do not use internal APIs to force unmap/free.
    }
}

final class BufferFactory extends BasePooledObjectFactory<PooledBuffer> {
    private final int capacity;

    BufferFactory(int capacity) {
        this.capacity = capacity;
    }

    @Override
    public PooledBuffer create() {
        return new PooledBuffer(capacity);
    }

    @Override
    public PooledObject<PooledBuffer> wrap(PooledBuffer buffer) {
        return new DefaultPooledObject<>(buffer);
    }

    @Override
    public void activateObject(PooledObject<PooledBuffer> pooled) {
        if (!pooled.getObject().isAtBaseline()) {
            throw new IllegalStateException("Invalid pooled buffer");
        }
    }

    @Override
    public void passivateObject(PooledObject<PooledBuffer> pooled) {
        pooled.getObject().resetForNextBorrower();
    }

    @Override
    public boolean validateObject(PooledObject<PooledBuffer> pooled) {
        return pooled.getObject().isUsable();
    }

    @Override
    public void destroyObject(PooledObject<PooledBuffer> pooled) {
        pooled.getObject().close();
    }
}
```

`passivateObject()` is where reset happens before returning to idle; `activateObject()` verifies/prepares before lending to a borrower; `validateObject()` checks invariants; `destroyObject()` frees the object when evicted. Pool configuration determines when validation runs on borrow/return; check your exact Commons Pool version and do not assume callback ordering without verification.

In the example, `validateObject()` only checks usability rather than requiring baseline state, because some pools validate-on-return prior to calling passivation. `activateObject()` checks baseline after the resource has gone through passivation. Confirm callback order for your specific pool version and configuration.

In the example, `close()` marks the wrapper unusable; direct memory is reclaimed by the JVM according to the direct buffer lifecycle rather than necessarily at the instant `destroyObject()` runs. If your application requires deterministic off-heap deallocation per scope, choose an abstraction with an officially supported close/scope API instead of calling internal cleaners.

Callers must always return or invalidate borrowed objects:

```java
PooledBuffer buffer = pool.borrowObject();
boolean invalidate = false;
try {
    fillAndProcess(buffer.buffer());
} catch (Exception failure) {
    invalidate = true;
    throw failure;
} finally {
    if (invalidate) {
        pool.invalidateObject(buffer);
    } else {
        pool.returnObject(buffer);
    }
}
```

In real applications, a borrower may throw an exception while the resource remains clean after reset; the decision to invalidate can depend on error type and resource state. The pool invokes passivation/validation according to configuration. If passivation throws, the resource must not be deemed reusable; verify the pool version's contract for destruction/replacement handling.

### 10.1. Closing the pool with the application lifecycle

A pool is a long-lived resource and requires explicit owner shutdown:

```java
GenericObjectPool<PooledBuffer> pool =
        new GenericObjectPool<>(new BufferFactory(64 * 1024), config);

try {
    runService(pool);
} finally {
    pool.close();
}
```

Never close the pool from a request handler. On shutdown, stop accepting new borrows, drain/cancel borrowers per policy, and then close the pool. Active leases must be handled per the library's contract.

## 11. Resetting state must preserve data safety

Resetting clears old data, but it must happen at the right time and on the right memory regions.

- Never zero a buffer while an async consumer is still reading.
- Never reset a parser while old callbacks can still mutate state.
- Never return objects holding credentials/tenant context before clearing or partitioning identity.
- Never merely clear a collection if its elements remain retained by other fields/callbacks.
- Never log sensitive payloads while debugging resets.
- Never treat `ByteBuffer.clear()` as proof that contents were erased.

For secrets, zeroing in Java is not an absolute guarantee that every copy vanished: data might have been copied into immutable `String`s, heap snapshots, logs, or other buffers. Designs should minimize copies, keep secrets in short-lived mutable regions, and avoid passing secrets into shared object pools unless necessary.

## 12. Reset and thread safety

Object pools normally ensure one object is borrowed by one borrower at a time when used via the proper API. Yet if a borrower retains a reference after returning, it can continue accessing an object now owned by the pool or a new borrower.

Rules:

1. Never retain aliases after returning a resource.
2. Never pass resources to another thread unless the lease explicitly transfers ownership.
3. For async operations, extend the lease until completion/cancellation confirmation.
4. Run reset only after the prior borrower has ceased all access.
5. Never run reset concurrently with validation/activation or a new borrower.
6. If quiescence cannot be proven, destroy the resource instead of reusing it.

### 12.1. Double return and stale borrowers

Returning the same object twice can cause a pool to create two logical leases pointing to one object or raise an error depending on implementation. Use a lease wrapper/ownership token with `OPEN`, `RETURNING`, `RETURNED`, `INVALIDATED` states; return succeeds at most once.

If the system runs async tasks and resource IDs can be reused, attach a generation/version to the lease. Old callbacks must verify the generation before mutating state or returning the resource, preventing stale callbacks from affecting new borrowers.

## 13. Metrics and diagnosing resets

Monitor by pool and resource type:

| Metric | Purpose |
|---|---|
| Active/borrowed | Number of resources currently held by borrowers |
| Idle/available | Number of reset resources ready |
| Pending borrows | Number of borrowers waiting on the pool |
| Borrow duration | Detect overly long leases |
| Reset/passivation duration | Measure cost of restoring baseline |
| Reset failures | Number of resources that could not be reset |
| Validation failures | Number of resources failing invariants |
| Destroy count/reason | Resources evicted due to error, age, or shutdown |
| Recreate rate | Rate of fresh creations triggered by reset/validation failures |
| Resource bytes/capacity | Total heap/off-heap retained by the pool |
| Sensitive wipe bytes/time | Cost of zeroing sensitive data |

Signals to watch:

- Rising reset duration: reset is doing I/O or zeroing huge memory regions.
- Rising validation failures after idle: infrastructure closed resources or state was not reset.
- Rising active with low idle: long-held leases, leaks, or high concurrency.
- Rising destroy/recreate: overly strict reset contract or frequent resource breakage.
- High idle pool with high memory: keeping too many idle resources or oversized objects.
- Old data appearing in a new borrower: reset missed fields/regions or resources were returned before operations finished.

Never log full resource contents to debug stale-data bugs. Use resource IDs, generations, owner IDs, state transitions, and safe checksums/markers.

## 14. Testing the reset contract

Each pooled resource type needs tests for baseline and failure paths:

1. Borrower A writes data and returns; borrower B receives the resource and sees none of A's state.
2. Buffer has non-default `position`/`limit`/`mark` prior to return.
3. Buffers holding secrets are zeroed before another borrower receives them.
4. Parser errors mid-stream and is returned; error state does not leak to the next borrow.
5. Compressor/decoder is reset after operation completes and reused many times.
6. Cleanup of auxiliary resources throws an exception; pool must invalidate/destroy.
7. Validation fails; resource is not re-issued.
8. Borrower returns while async I/O still runs; tests detect and prevent premature reuse.
9. Double return or stale callback; only one lease is released.
10. Reset invoked repeatedly; does not corrupt resource if contract declares idempotence.
11. Pool shuts down with active leases; memory in use is not freed prematurely.
12. Load tests measure reset latency, recreate rate, pool wait, and memory footprint.

A useful test writes borrower A's distinct marker data into every field/buffer, returns the resource, borrows for B, and verifies baseline. Inspect full references/object graphs and byte contents, not just a few visible fields.

## 15. Common reset mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling only `ByteBuffer.clear()` | Old bytes remain in memory | Zero out for sensitive data; reset position/limit |
| Forgetting to clear collections/references | Retains large object graphs or prior borrower data | Clear collections and reference fields |
| Resetting while async I/O is unfinished | Data race and overwritten data | Hold lease until actual completion |
| Reset fails yet still returning | Next borrower receives broken resource | Invalidate/destroy |
| Using validation instead of reset | Resource remains valid yet retains stale state | Separate reset contract followed by validation |
| Using cleanup instead of reset | Stream closed while buffers/metadata stay dirty | Handle both auxiliary resources and internal state |
| Reusing socket with unread response bytes | Leftover bytes parsed as new message | Drain per framing or close connection |
| Retaining tenant/credential context | Cross-tenant data leak | Clear identity or partition pool |
| Calling `Deflater.end()` on return | Native state freed, cannot reuse | `reset()` on reuse; `end()` on destroy |
| Returning resource twice | Pool may issue same object to multiple borrowers | Lease token and return-once guard |
| Unbounded idle objects | Retains unnecessary heap/off-heap memory | Max idle, eviction, and memory budget |

## 16. Review checklist before returning a resource to the pool

1. Has the prior borrower stopped all synchronous and asynchronous access?
2. Was lease ownership returned exactly once?
3. Have auxiliary resources such as streams, listeners, timers, callbacks, and temp files been cleaned up?
4. Are buffer `position`/`limit`/`mark` back to baseline?
5. Must sensitive data be zeroed?
6. Have collections, references, tenant IDs, credentials, and error state been cleared?
7. Have parsers/codecs/native contexts been reset via official APIs?
8. Is the socket/protocol stream on a valid message boundary?
9. Does reset finish within deadline without blocking pool workers too long?
10. Does validation verify the resource is healthy and of the expected type?
11. If reset/validation fails, is the resource invalidated/destroyed?
12. Are reset duration/failures, validation failures, and recreate rates measured?
13. Have borrower A/B isolation, cancellation, double return, stale callbacks, and shutdown been tested?
14. Does the pool enforce max idle, total capacity, and memory footprint limits?

## Conclusion

Reused resources must return to baseline before the next borrower receives them. A pool must cleanly separate auxiliary resource cleanup, state reset/passivation, invariant validation, and destruction when recovery is impossible. `ByteBuffer.clear()` only resets position/limit without erasing bytes; parsers, codecs, mutable objects, files, and protocol sessions each have distinct state requiring handling per their contracts.

Borrowers must stop all operations before returning; especially with async I/O, a lease ends only when the operation truly stops accessing the resource. If reset or validation fails, invalidate/destroy instead of putting a broken resource back in the pool. Combine exclusive ownership, tested resets, passivation metrics, and pool limits to avoid state leakage, data races, and resource leaks across borrowers.
