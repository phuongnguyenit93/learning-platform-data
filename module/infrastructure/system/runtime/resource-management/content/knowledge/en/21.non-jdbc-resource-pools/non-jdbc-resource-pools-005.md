# Validating Resources on Creation, Borrow, and Return as Needed

## 1. Why must a pool validate at multiple points?

Non-JDBC resource pools retain objects or resources that are expensive to create in order to reuse them across multiple tasks. Examples include sockets/TCP connections, direct buffers, stateful parsers or codecs, compressors, sessions to external services, and tightly managed OS handles.

Reuse reduces creation cost, handshakes, native memory allocations, and pressure on dependencies. However, pooling also extends a resource's lifetime across many requests. A resource that was valid upon creation can break while idle; a resource alive when borrowed can be returned in a dirty state; a reset resource may still fail to satisfy original configuration or dependency invariants.

Therefore, validation is needed at three points:

- **On creation:** verify the newly allocated resource is usable and properly configured.
- **On borrow:** verify an idle resource is still valid, activate it for the new use, and avoid handing stale resources to callers.
- **On return:** verify the caller returned the right lease, reset state, and return the resource to idle only if postconditions pass.

These three checkpoints protect three distinct sets of invariants. Validating on creation does not replace validating on borrow; validating on return does not replace cleanup; and a passing health check does not guarantee the resource stays healthy during the next use.

## 2. Resource pools vs. object caches

A cache holds data for repeated reading. A pool holds resources with a lifecycle and exclusive or bounded usage rights. A pooled resource typically moves through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Creating
    Creating --> Validating: create succeeds
    Creating --> Destroyed: create fails
    Validating --> Idle: validation passes
    Validating --> Destroyed: validation fails
    Idle --> Activating: borrow
    Activating --> Leased: activate and validate pass
    Activating --> Destroyed: error or stale
    Leased --> Returning: caller returns lease
    Returning --> Idle: reset/passivate passes
    Returning --> Destroyed: reset/validation fails
    Idle --> Destroyed: eviction or shutdown
    Leased --> Destroyed: invalidate or shutdown policy
    Destroyed --> [*]
~~~

State meanings:

| State | Meaning | Usage right |
|---|---|---|
| Creating | Allocating resource | Factory |
| Validating | Checking configuration and initial state | Factory/pool |
| Idle | Valid resource waiting to be borrowed | Pool |
| Activating | Preparing for a new lease | Pool |
| Leased | Granted to caller | Caller owning the lease |
| Returning | Resetting and checking postconditions | Pool |
| Destroyed | Closed/freed or evicted | Nobody may use |

A correct pool must prevent issuing the same resource to two concurrent callers, returning a lease twice, or reusing an invalidated resource. For resources that can be safely shared—such as immutable configurations or thread-safe clients—use a shared singleton instead of an exclusive pool.

Do not pool every object. Cheap, stateless Java objects should normally be created fresh. Threads should also not be borrowed out of a pool for callers to drive manually; use an `ExecutorService` or scheduler with lifecycle and load bounds. An HTTP client is usually a service-level shared resource, while the client's internal connection pool manages physical sockets.

## 3. Distinguishing create, activate, validate, passivate, and destroy

A clean lifecycle separates these hooks:

- **create:** allocate the resource and establish baseline configuration.
- **validate on create:** confirm the newly created resource is usable.
- **activate:** prepare an idle resource for a caller—for example, opening an isolated transaction scope or setting a lease timeout.
- **validate on borrow:** check the resource before handing it to the caller.
- **passivate/reset:** clean up state generated during the usage turn and prepare for reuse.
- **validate on return:** check postconditions after reset, catching broken resources or lingering unsafe state.
- **destroy:** close connections, free native buffers, close handles, or return resources to the OS.

Some libraries combine activation and validation or execute hooks in a specific order. Read the contract of the pool implementation in use. Regardless of how the API groups them, the application must define clear conditions before a resource enters `Idle` and before it is handed out.

## 4. Validating on creation

Newly created resources must satisfy minimum conditions before entering the pool. Validation means more than checking non-null.

Depending on the resource type, checks may include:

- Configuration matches endpoint, protocol, TLS, codec, buffer size, or tenant scope.
- Native allocation succeeded with the expected capacity.
- Connection completed its handshake or protocol initialization.
- File handle opened the right file with the required mode and permissions.
- Parser/codec has the proper charset, dictionary, or compression level configured.
- No operations, callbacks, or buffers remain referenced from prior setup.
- The resource is unclosed and can execute a lightweight check proving usability.

For example, with a client connection, creation may involve DNS/connect/TLS handshakes. A lightweight protocol handshake or ping may be needed before marking the resource ready. However, health probes must have timeouts and must not flood dependencies with excessive requests.

### 4.1. Do not create resources only to discover missing configuration

Configuration errors should be caught before creating the pool: empty endpoints, missing credentials, out-of-range buffer sizes, or invalid timeouts. This avoids failing batches of resource creations in the exact same way.

Separate configuration validation from runtime validation:

| Check type | Example | Timing |
|---|---|---|
| Configuration validation | Endpoint, TLS mode, capacity, timeout | At component initialization |
| Allocation validation | Native memory allocated, file opened | During create |
| Operational validation | Handshake, ping, or channel state | After create or on borrow |
| State validation | Resource in clean state with valid owner | Before entering `Idle` or issuing lease |

Do not send network health checks for every resource merely to verify static config. Configuration can be checked once; network health must be verified according to lifecycle and policy.

### 4.2. Handling creation failures

If creation or validation fails:

1. Do not publish the resource into the pool.
2. If allocation partially created sub-resources, clean up those parts.
3. Record the failure cause and resource type.
4. Apply bounded retry/backoff if the failure is recoverable.
5. Never loop creation infinitely when a dependency or filesystem is down.
6. Return an explicit error to the caller if the borrow cannot be satisfied.

The factory must ensure mid-creation exceptions do not leak sockets, file descriptors, or native allocations. If a resource is constructed in multiple steps, clean up in reverse order of allocation.

## 5. Validating when borrowing resources

An `Idle` resource can become stale because the peer closed the socket, the server restarted, credentials expired, a file was replaced, a native handle was invalidated, or an idle eviction window passed.

On borrow, a pool typically executes:

1. Pick an `Idle` resource or create a new one if policy permits.
2. Mark the resource as issued to a single lease.
3. Activate the resource for the new turn.
4. Validate required state before returning to the caller.
5. If invalid, destroy the resource and try another or create a fresh one within the retry budget.
6. Return the lease only after required steps finish.

Activation and validation order depends on the library. What matters is checking state at the right moment: if activation modifies state that needs verification, validate after activation; if activation is only legal on known-valid resources, validate beforehand.

### 5.1. Local vs. remote checks

Validation can occur at multiple levels:

- **Local state:** object not closed, channel open, buffer capacity intact, file descriptor valid per API.
- **Protocol state:** channel active, handshake finished, session not expired.
- **Remote liveness:** small ping or lightweight query to peer.
- **Business readiness:** resource retains permissions or quota to serve the specific request type.

Not every borrow needs a remote probe. Probing dependencies adds load, increases latency, and can turn the pool into a source of probe traffic. Choose validation depth based on idle duration, resource type, creation cost, and the impact of handing out a stale resource.

### 5.2. Validation must have a timeout

Never let validation block indefinitely. A borrow may wait on the pool and then wait on a ping; total time will exceed the request deadline if each step uses a full independent timeout.

Use an overall deadline or remaining time budget across:

- Waiting for a resource from the pool.
- Activation.
- Health checks.
- Retrying when a resource is stale.
- Creating a replacement resource.

If validation times out, treat the resource as unusable for that turn, clean up per policy, and return an observable error.

### 5.3. Health checks do not eliminate race conditions

A socket ping that succeeds right before returning a lease can still be closed by the peer immediately afterward. This is a check-then-use race. Callers must still handle `IOException`, timeouts, or connection resets during operations.

Validation lowers the chance of issuing stale resources; it does not replace error handling at the point of use. Do not retry a non-idempotent operation merely because a socket reset unless you know the server never processed the request.

## 6. Validating when returning resources

Return is the critical boundary for preventing a previous caller's state from leaking to the next caller. A pool should not drop a resource straight into `Idle` upon receiving a return call.

Typical return flow:

1. Confirm the lease belongs to this pool and is in `Leased` state.
2. Transition the lease to `Returning` to stop further use.
3. Ensure the caller has stopped all operations, callbacks, and async tasks using the resource.
4. Reset state according to resource type.
5. Passivate the resource.
6. Validate postconditions if policy requires.
7. If all checks pass and pool capacity allows, move to `Idle`.
8. If reset/validation fails or the pool is closing, destroy the resource.
9. Complete the lease exactly once and update metrics.

### 6.1. Verify ownership before resetting

An invalid return can happen when:

- The caller returns a resource to the wrong pool.
- The lease was already returned earlier.
- The resource has already been invalidated or destroyed.
- Two threads invoke `close` on the lease concurrently.
- The caller kept a reference and keeps using it after return.
- An async callback is still reading/writing the resource.

The pool should hand out a lease handle rather than letting callers directly manipulate pool internals. The lease handle can carry atomic state to allow close/return only once. Double returns must be detected; never insert the same resource into the idle queue twice.

### 6.2. Resetting state by resource type

Reset actions vary by resource. Examples:

| Resource | Actions needed on return |
|---|---|
| Network connection | Finish request/stream, settle protocol state, clear pending operations, verify channel reusability |
| Direct `ByteBuffer` | Verify no consumers remain, reset position/limit/mark; zero sensitive data if policy requires |
| Parser/codec | Clear parser state, input/output buffers, error state, and request-specific context |
| Compressor/decompressor | Finish frame, reset dictionary/context, release temporary native buffers |
| File handle | Flush if contract demands, close/rewind, or verify offset/mode before reuse |
| Crypto/session object | Clear ephemeral keys/contexts, principals, or scoped credentials; do not reuse if unsafe to reset |
| External SDK session | End transaction/session and clear tenant/request context before return |

Never reset a buffer while an async operation still uses it. For direct buffers, verify no native I/O or component still holds references to the memory region prior to reuse.

### 6.3. Return validation is a postcondition check, not a future health check

Return validation should generally check:

- No operations are still running.
- No sub-leases or callbacks still retain the resource.
- The resource was not closed or invalidated by the caller.
- Protocol/session is back in a reusable state.
- Buffers, parsers, or contexts have been reset.
- No data/credentials from the prior request remain.
- The resource has not exceeded max age or usage count limits.

A remote ping on return rarely proves state is clean. What must be proven is that the resource can be safely retained by the pool without carrying old caller state. Remote liveness checks belong to idle validation or borrow validation per policy.

## 7. Java example: factory managing codec lifecycle

The example below uses Apache Commons Pool 2 to illustrate `create`, `activate`, `validate`, `passivate`, and `destroy` hooks. Assume `Codec` is a mutable stateful wrapper; its `reset`/`close` methods represent a specific codec library's API.

~~~java
import org.apache.commons.pool2.BasePooledObjectFactory;
import org.apache.commons.pool2.PooledObject;
import org.apache.commons.pool2.impl.DefaultPooledObject;
import org.apache.commons.pool2.impl.GenericObjectPool;
import org.apache.commons.pool2.impl.GenericObjectPoolConfig;

final class CodecFactory extends BasePooledObjectFactory<Codec> {
    @Override
    public Codec create() throws Exception {
        Codec codec = Codec.openConfigured();
        try {
            codec.initialize();
            return codec;
        } catch (Exception failure) {
            try {
                codec.close();
            } catch (Exception closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    @Override
    public PooledObject<Codec> wrap(Codec codec) {
        return new DefaultPooledObject<>(codec);
    }

    @Override
    public boolean validateObject(PooledObject<Codec> pooled) {
        Codec codec = pooled.getObject();
        return codec != null && codec.isOpen() && codec.hasExpectedConfiguration();
    }

    @Override
    public void activateObject(PooledObject<Codec> pooled) throws Exception {
        pooled.getObject().beginUse();
    }

    @Override
    public void passivateObject(PooledObject<Codec> pooled) throws Exception {
        Codec codec = pooled.getObject();
        codec.reset();
        codec.clearRequestContext();
    }

    @Override
    public void destroyObject(PooledObject<Codec> pooled) throws Exception {
        pooled.getObject().close();
    }
}

GenericObjectPoolConfig<Codec> config = new GenericObjectPoolConfig<>();
config.setMaxTotal(32);
config.setMaxIdle(16);
config.setMinIdle(2);
config.setTestOnCreate(true);
config.setTestOnBorrow(true);
config.setTestOnReturn(true);
config.setTestWhileIdle(true);

GenericObjectPool<Codec> pool =
    new GenericObjectPool<>(new CodecFactory(), config);
~~~

The `Codec` methods in this example are illustrative APIs, not built-in JDK classes. The Commons Pool test flags trigger validation hooks at the corresponding lifecycle points; verify the exact hook execution order for your library version. Idle validation requires configuring an eviction/test schedule to run periodically.

Borrowing and returning:

~~~java
Codec codec = pool.borrowObject();
boolean invalidated = false;

try {
    return codec.encode(input);
} catch (Exception failure) {
    invalidated = true;
    pool.invalidateObject(codec);
    throw failure;
} finally {
    if (!invalidated) {
        pool.returnObject(codec);
    }
}
~~~

This snippet illustrates separated return and invalidation paths: when encoding fails, the resource is invalidated and not returned again. In production code, wrap the operation in a lease handle so close/return/invalidation occurs at most once.

## 8. Lease handles protect ownership

A wrapper can hold the pool, resource, and lease state. Minimal idea:

~~~java
final class ResourceLease<T> implements AutoCloseable {
    private final T resource;
    private final java.util.function.Consumer<T> returnAction;
    private final java.util.concurrent.atomic.AtomicBoolean closed =
        new java.util.concurrent.atomic.AtomicBoolean();
    ResourceLease(
            T resource,
            java.util.function.Consumer<T> returnAction) {
        this.resource = resource;
        this.returnAction = returnAction;
    }

    T resource() {
        if (closed.get()) {
            throw new IllegalStateException("Lease is closed");
        }
        return resource;
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            returnAction.accept(resource);
        }
    }
}
~~~

This is a minimal skeleton illustrating idempotent close. A production lease needs an invalidation path when the resource breaks, exception handling around `returnAction`, pool identity tracking, and protections against post-close access. Consumers must also guarantee no other thread keeps using the resource after the lease closes.

Do not share the same lease across multiple threads unless the API explicitly guarantees thread safety. If multiple tasks must use the resource, the owner must wait for all tasks to finish before returning it.

## 9. Validation by non-JDBC resource type

### 9.1. Network connections or channels

On creation:

- Connect to the right endpoint and protocol.
- Complete TLS/protocol handshakes.
- Configure timeouts, keepalives, and authentication scope.
- Verify the channel is in a usable state.

On borrow:

- Check that the channel is not closed.
- If idle for a long time or if the dependency has an idle timeout, run a lightweight probe with a deadline.
- Ensure no stale requests/streams are running.
- Attach the new lease/request context.

On return:

- Ensure responses were consumed/closed.
- No pending streams or operations remain.
- Verify the protocol permits reuse.
- If the connection hit a reset, timeout, or framing error, invalidate instead of returning to the pool.

Do not issue an arbitrary ping if the protocol requires dedicated framing or a specific state machine. An invalid probe can corrupt the connection or be rejected by the peer as a malformed request.

### 9.2. Direct `ByteBuffer` and memory segments

On creation, check capacity, direct/heap mode, and native memory limits. On borrow, verify the buffer has no prior owner and set position/limit properly. On return, verify no I/O operation still accesses the memory region; reset state and wipe sensitive data per policy.

With traditional `DirectByteBuffer`, freeing native memory lacks a portable explicit API equivalent to closing a file. Buffer pools need a total byte limit, eviction, and safeguards against retaining idle buffers indefinitely. With `MemorySegment`/`Arena` in modern JDKs, lifecycle scopes are clearer; never close an `Arena` while segments are still in use.

### 9.3. Parsers, serializers, and codecs

A parser/codec may hold buffers, dictionaries, error flags, schema caches, or request contexts. On return, reset all state that could affect future turns. If the library lacks a complete reset or thread-safety guarantees, creating a new instance is often safer.

Validation on creation checks schema/configuration. Validation on borrow checks the instance is open and uncorrupted. Validation on return verifies state was reset and no input/output buffers remain active.

### 9.4. File handles and temporary resources

File handles can go stale if a file is replaced, unmounted, has permissions changed, or underlying storage fails. File handle pooling only makes sense with a measurable use case and strict policies. File handles are bound to path, identity, offset, and mode; one handle cannot be arbitrarily handed to another caller.

On return, verify offset, flush policy, locks, mappings, and pending I/O. If a handle holds locks or file descriptors that could affect other callers, destroying/reopening may be safer than reuse.

### 9.5. External SDK sessions and credential-bearing objects

Sessions or client wrappers can hold tenants, principals, tokens, locales, or request metadata. On return, clear sensitive context and ensure no credentials from the previous caller leak to the next caller.

If complete reset cannot be proven, do not pool sessions across callers. Use an immutable/shared client at an appropriate scope and pass identity per request rather than mutating shared state.

## 10. Lazy creation, warm pools, and on-demand creation

Pools can create resources under several strategies:

- **Lazy creation:** create only on borrow. Saves idle resources, though initial requests bear creation latency.
- **Prewarming:** pre-create some resources before traffic arrives. Cuts initial latency, though consumes capacity immediately.
- **Minimum idle:** maintain a minimum idle count to absorb bursts.
- **On-demand expansion:** grow the pool with demand up to max capacity.
- **Eviction:** close resources idle too long or exceeding max idle.

Choose strategies based on creation cost, target latency, dependency capacity, and local resources. Never set `minIdle` equal to `maxTotal` unless keeping every resource permanently open is required.

### 10.1. Pooling is not a reason for unbounded creation

If concurrent borrows exceed `maxTotal`, the pool must block, time out, or reject per policy. Never create resources outside the pool limit to satisfy every request; doing so turns the pool into an unbounded allocator and can exhaust dependencies.

### 10.2. Sizing the pool

A starting point for network connection pools is the concurrency limit allowed by the dependency, combined with target throughput/latency. Under steady workloads, Little's Law helps estimate in-flight operations: `L = throughput x latency`.

This is a workload estimate, not justification to exceed server capacity. For buffer pools, calculate by total bytes rather than object count alone. One hundred 16 MiB buffers consume 1.6 GiB of native memory if all are direct buffers. For parser/codec pools, base instance count on concurrency and reset cost.

## 11. Borrow timeouts, backpressure, and fairness

A pool must define behavior when no resources remain:

- Wait until a resource becomes available.
- Wait up to a borrow timeout.
- Reject immediately when workload exceeds capacity.
- Use a bounded queue and fairness policy.

Requests must never wait on a pool forever. Borrow timeout must fit inside the remaining request deadline. If only 100 ms remain on the request deadline, do not wait 5 seconds on the pool.

Apply backpressure before accumulating too many waiters. Every waiter retains request context, stack, `Future`, and potentially buffers; unbounded wait queues consume heap and increase latency.

Fairness can prevent callers from starving, though it sometimes lowers throughput. Choose based on workload and measure p95/p99 borrow wait, queue depth, and timeout rate.

## 12. When should you validate on create, borrow, return, or idle?

Do not enable every validation hook blindly. Each hook carries its own cost and purpose:

| Hook | Good at catching | Cost/risk |
|---|---|---|
| On create | Misconfiguration, allocation failure, handshake failure | Increases initialization latency |
| On borrow | Resource gone stale while idle, peer closed | Increases borrow latency, adds probe traffic |
| On return | Dirty state, unfinished lease, reset failure | Lengthens return time |
| While idle | Resource died while waiting, excessive idle age | Background I/O and contention with borrows |
| Before destroy | Necessary cleanup, logging failure reasons | Slow destroy; must not hold resources forever |

Suggested policy:

- Newly created resources: always verify config and allocation; remote probe depends on type.
- Long-idle network resources: validate on borrow or via periodic idle validation.
- Mutable resources: always reset/passivate before returning.
- Resources with sensitive state: validate postconditions after reset or destroy if reset cannot be proven.
- Simple, stateless resources: may not need pooling or complex validation at all.

## 13. Validation must be balanced against cost

If every borrow issues a remote ping, the pool can generate health-check traffic equal to real traffic. When the dependency slows down, probes add extra load and stretch borrow times.

Ways to reduce cost:

- Validate local state frequently; run remote probes only after idle duration crosses a threshold.
- Use cheap, bounded-timeout, rate-limited probes.
- Sample probabilistically if policy permits.
- Batch idle validation instead of scanning every resource at once.
- Avoid synchronizing the whole pool while a slow probe runs.
- Route broken resources to a fast destroy path with bounded retries.
- Measure validation time separately from borrow wait time.

Never cache health check results for too long. A resource that was healthy moments ago can break immediately after the probe; a check is only point-in-time evidence.

## 14. Reset or validation failures on return

If reset fails, the resource must not return to `Idle`. Common failure modes:

- Unrecoverable protocol state.
- Buffer still has an active operation.
- File handle fails to flush per policy.
- Parser cannot reset internal state.
- Credentials/context cannot be wiped clean.
- Caller closed the resource before returning it.
- Resource exceeded maximum lifetime or was marked unusable by the peer.

Safe behavior:

1. Mark the resource invalid.
2. Never issue the resource to another caller.
3. Attempt cleanup/destruction per contract.
4. Record the return failure and its cause.
5. Free the pool slot after destruction completes or via controlled cleanup.
6. Never retry reset indefinitely.

If destroy also fails, log a suspected resource leak and alert. Do not assume dropping references in Java immediately frees native handles or sockets.

## 15. Pool shutdown and borrowed resources

When a pool closes:

- Stop accepting new borrows.
- Mark the pool as closing.
- Close `Idle` resources.
- Wait for active leases within a grace period if supported by contract.
- After the deadline, ask callers to cancel operations or invalidate resources.
- Close remaining resources per policy.
- Prevent leases returned after pool closure from re-entering the idle queue.

Closing the pool does not automatically grant power to halt caller operations. Callers must cooperate with cancellation. For sockets, closing the socket can fail active operations using it; for direct buffers, never release memory while native I/O still holds references.

## 16. Observing the pool lifecycle

Metrics should reflect each step:

| Metric | Meaning |
|---|---|
| `pool_created_total` | Total resources created |
| `pool_destroyed_total` | Total resources destroyed |
| `pool_create_failures_total` | Allocation failures |
| `pool_validation_failures_total` | Validation failures per hook |
| `pool_active` | Resources currently leased |
| `pool_idle` | Resources waiting |
| `pool_waiters` | Callers waiting to borrow |
| `pool_borrow_wait_duration` | Time spent waiting to acquire a resource |
| `pool_lease_duration` | Time callers hold resources |
| `pool_activation_duration` | Activation duration |
| `pool_passivation_duration` | Reset/passivation duration |
| `pool_return_failures_total` | Return/reset failures |
| `pool_invalidated_total` | Resources evicted as broken |
| `pool_idle_age` | Age of resources while idle |
| `pool_resource_age` | Age since creation |
| `pool_destroy_duration` | Cleanup/destroy duration |

Split validation failures by hook: create, borrow, return, idle. High borrow validation failures may indicate idle timeout mismatch with the peer; high return validation failures may indicate callers leaving dirty state or breaking resources during use.

Use bounded labels such as pool name, resource type, and dependency. Never attach resource IDs, socket IDs, tenant IDs, or request IDs to metric labels if cardinality is uncontrolled.

### 16.1. Alerts and thresholds

Signals to watch:

- Active near max for sustained periods with rising waiters.
- Borrow wait p95/p99 exceeding budget.
- Sudden spikes in validation failures.
- Rising return/reset durations.
- Rapidly oscillating create/destroy rates.
- Idle count pinned at 0 continuously.
- Resource age exceeding max lifetime.
- Pool active failing to drop after traffic subsides.

A full pool is not always a leak; actual workload may have grown. Correlate lease duration, in-flight work, and dependency latency. If active rises while in-flight requests do not, hunt for unreturned leases.

## 17. Example: buffer pool with a byte budget

For direct buffers, capping object count is insufficient. Buffers vary in size, so the pool must track total bytes.

Illustrative policy:

~~~java
final class BufferPolicy {
    private final long maxPooledBytes;
    private long pooledBytes;

    BufferPolicy(long maxPooledBytes) {
        if (maxPooledBytes <= 0) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        this.maxPooledBytes = maxPooledBytes;
    }

    synchronized boolean canRetain(int capacity) {
        return capacity > 0
            && pooledBytes + capacity <= maxPooledBytes;
    }

    synchronized void retained(int capacity) {
        if (!canRetain(capacity)) {
            throw new IllegalStateException("Pool byte budget exceeded");
        }
        pooledBytes += capacity;
    }

    synchronized void released(int capacity) {
        pooledBytes -= capacity;
        if (pooledBytes < 0) {
            throw new IllegalStateException("Accounting underflow");
        }
    }
}
~~~

This illustrates simple accounting; production code must synchronize reservation and release within the same critical section and handle overflow, duplicate releases, and concurrent allocations. Never check capacity and increment the counter in two separate steps, as multiple threads can simultaneously cross the budget.

When returning a buffer:

1. Verify the lease is closed and no I/O still uses the buffer.
2. Reset position/limit.
3. Wipe sensitive contents if policy requires.
4. Check capacity and remaining pool byte budget.
5. Retain if within budget; otherwise evict via the appropriate release mechanism.

## 18. Example: idle-age-based validation

You do not necessarily have to ping every socket on every borrow. Idle age can decide when remote validation is needed:

~~~java
boolean shouldProbe(
        long nowNanos,
        long lastUsedNanos,
        long probeAfterNanos) {

    long idleNanos = nowNanos - lastUsedNanos;
    return idleNanos >= probeAfterNanos;
}
~~~

Use monotonic time to measure elapsed durations. Avoid wall-clock timestamps because the system clock can jump. `probeAfter` should be shorter than the peer's idle timeout if you want to catch stale connections before handing them to callers.

If the probe times out, invalidate the connection. If the probe succeeds, callers must still handle connection resets during use. Idle-age policies reduce probe volume; they do not guarantee live sockets.

## 19. Common mistakes

- **Validating only on create:** resources can go stale while idle.
- **Validating only on borrow:** fails to catch dirty state left by the previous caller without reset on return.
- **Validating only on return:** the next caller can still receive a resource that broke while idle.
- **Treating a passing ping as a guarantee:** the peer can close immediately after the health check.
- **Skipping reset/passivation:** request context, buffers, or credentials can leak to subsequent callers.
- **Returning resources before async operations finish:** two callers can use the same resource concurrently.
- **Double return:** the same resource appears twice in the idle queue.
- **Failing to invalidate after protocol errors:** broken resources keep getting handed out.
- **Unbounded validation timeouts:** borrow or return can block forever.
- **Probing every resource too frequently:** adds extra load to dependencies.
- **Pools without max capacity:** can exhaust sockets, native memory, or remote quotas.
- **Unbounded wait queues:** retain many request contexts and inflate heap.
- **Pooling cheap objects:** adds unnecessary locking, lifecycle, and validation overhead.
- **Using a pool instead of `ExecutorService`:** mixes thread lifecycle with task lifecycle.
- **Retaining direct buffers idle forever:** native memory sits outside the heap budget.
- **Not tracking destroy failures:** native/OS resources can leak silently.

## 20. Checklist for validating create, borrow, and return

- [ ] Validate pool configuration before creating resources.
- [ ] Create publishes resources only after allocation and validation pass.
- [ ] If creation fails midway, clean up all partially allocated parts.
- [ ] Configure `maxTotal`/`maxIdle`/`minIdle` and byte budgets appropriately.
- [ ] Borrow has timeouts and admission/backpressure controls.
- [ ] Activate resources before handing out leases per pool contract.
- [ ] Validate stale resources per local/protocol/remote policy.
- [ ] All validations have timeouts and retry budgets.
- [ ] Each resource has a single exclusive lease if the API is not thread-safe.
- [ ] Callers halt all operations/async tasks before returning.
- [ ] Return verifies pool identity, lease identity, and guards against double return.
- [ ] Reset/passivate all request-specific state.
- [ ] Wipe credentials or sensitive data per policy.
- [ ] Validate postconditions; invalidate/destroy if reset fails.
- [ ] Over-aged resources or closed pools never return resources to `Idle`.
- [ ] Monitor create/validate/borrow/return/destroy metrics.
- [ ] Test stale resources, reset failures, double returns, and concurrent borrows.
- [ ] Soak tests verify active/idle and native/FD usage return to baseline.

## 21. Principles of application

- A pool holds lifecycle-managed resources; callers borrow time-bounded leases.
- Creation validation checks allocation, configuration, and initial state.
- Borrow validation detects resources that went stale while idle before handing them to callers.
- Return must verify ownership, ensure operations finished, reset/passivate, and check postconditions.
- Validation, activation, and passivation ordering may vary across libraries; follow your implementation's contract.
- Health checks lower risk but do not eliminate race conditions; callers must still handle runtime errors.
- Resources that cannot be safely reset should be destroyed rather than reused.
- Pools need limits on capacity, borrow wait, idle retention, and retries.
- Direct buffers need byte-based budgets; threads/executors usually need service-level lifecycles rather than arbitrary object pools.
- Track create, borrow, return, validation, and destroy separately to pinpoint leaks or bottlenecks.
- Return a resource to `Idle` only after all operations and state from the previous lease have completely ended.

Validating resources on creation, borrow, and return forms three consecutive layers of defense. When a pool has clear lifecycle states, single-owner leases, bounded-timeout validation, and complete resets, the application can reuse sockets, buffers, or codecs on demand without leaking errors or state from prior turns to the next caller.
