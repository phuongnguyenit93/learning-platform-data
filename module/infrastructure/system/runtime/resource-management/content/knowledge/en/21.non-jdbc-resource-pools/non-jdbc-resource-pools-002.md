# Determining When Pooling Is Needed for Expensive-to-Create Resources

Pooling is a technique that pre-creates or retains a number of resource instances and lends them out to multiple tasks to use and return rather than creating and destroying a new instance on every use. This technique can reduce the cost of initialization, handshakes, native memory allocation, or expensive state setup. A pool can also cap the number of concurrent resources to protect downstream dependencies.

However, not every expensive resource should be placed in a pool. A pool is only beneficial when the resource can be safely reused, creation/destruction costs are significant compared to borrow/return and reset costs, and the workload has enough concurrency for sharing to pay off. For small Java objects that are cheap to allocate and collect, pooling can actually degrade performance.

## 1. What is pooling?

A pool manages a set of instances whose lifetime spans beyond a single use. A caller borrows an instance for as long as needed and returns it to the pool when finished. The pool can hand out an idle instance or create a new one if capacity allows.

~~~text
                  +----------------------+
                  |      Resource pool   |
                  |                      |
                  |  idle resources      |
                  |  active leases       |
                  |  max capacity        |
                  +----------+-----------+
                             |
                       acquire / lease
                             |
              +--------------+--------------+
              |              |              |
           Caller A       Caller B       Caller C
              |              |              |
           use R1          use R2          wait
              |              |
           release         release
              +--------------+--------------+
                             |
                         return/reset
                             |
                       idle resources
~~~

A pool is typically responsible for:
- Creating instances via a factory.
- Tracking idle and borrowed instances.
- Capping the total number of instances.
- Waiting or rejecting when capacity is exhausted.
- Validating and resetting instances before reuse.
- Evicting broken or aged-out instances.
- Closing all instances when the owner shuts down.

A pool does not make the resource itself cheaper. It shifts creation cost into the cost of holding resources, validating, resetting, coordinating, and managing their lifecycle.

## 2. Core criteria for deciding to pool

A resource is worth considering for pooling when most of the following conditions hold:

1. **High creation or destruction cost:** initialization takes significant time, requires handshakes, allocates native resources, loads large configurations, or sets up complex state.
2. **Safe reusability:** the resource can be returned to a clean state and handed to the next caller without leaking data or state.
3. **Repeated use:** the workload uses the resource frequently enough to amortize pool management and reset overhead.
4. **Useful concurrency bound:** concurrent instances need to be capped to protect databases, remote services, devices, or memory.
5. **Manageable lifecycle:** broken or expired resources can be detected, closed, and recovered after errors.
6. **Measurable benefit:** reduces latency, CPU, handshakes, or resource pressure in representative benchmarks.

If a resource is used only once, cannot be safely reset, or costs more to keep idle than to recreate, pooling is usually inappropriate.

### 2.1. Creation cost must actually be significant

Creation cost may include:
- Opening a socket and performing a TCP handshake.
- TLS handshake, authentication, and protocol negotiation.
- Initializing a native context or connecting to a device.
- Allocating large direct/off-heap buffers.
- Creating worker platform threads.
- Loading expensive metadata, models, or data structures.
- Establishing a session with an external service.

A fast Java constructor does not mean overall resource creation is cheap. For instance, creating an HTTP client may initialize a dispatcher, TLS state, and connection management; however, the right approach is usually to reuse the client at the application level rather than creating a pool of client objects.

### 2.2. The resource must be resettable

A previous caller may leave behind:
- Authentication identity or tenant context.
- Transaction/session state.
- Buffer position and limit.
- Compression dictionary or partial frames.
- Unfinished requests/responses.
- Listeners/callbacks.
- Native allocations or temporary files.
- Modified timeouts and socket options.

If state cannot be reset or verified before re-issuing, the resource can leak data or cause cross-caller corruption.

### 2.3. Workload must have repeated usage

If a resource is borrowed only a few times over the process lifetime, a pool may hold idle memory and file descriptors unnecessarily. If the workload has very short bursts, lazy creation and concurrency limits may suffice.

Evaluate against the actual distribution:
- Request rate and concurrency.
- Resource hold duration.
- Creation frequency.
- Reuse ratio.
- Idle duration.
- Resource footprint size.
- Error rate and stale resource rate.

Do not decide based solely on peak benchmarks or a single isolated call.

## 3. Comparing cost: create fresh or borrow from a pool?

A simple model:

~~~text
cost_without_pool
    = create_cost + use_cost + destroy_cost

cost_with_pool
    = acquire_cost + validate_cost + reset_cost
      + amortized_create_cost + use_cost
~~~

Pooling is beneficial when acquire, validate, reset, and amortized create costs are lower than per-use create and destroy costs. This is a conceptual model; in practice there are also contention, queue waits, idle retention, memory pressure, and tail latency.

### 3.1. Rough calculation example

Suppose:
- Resource creation takes 40 ms.
- Resource destruction takes 2 ms.
- Acquire/release from the pool takes 0.2 ms.
- Validate/reset takes 1 ms.
- Each resource is reused an average of 20 times before eviction.

Without a pool, each create and destroy costs about 42 ms. With a pool, amortized creation cost is roughly 2 ms per reuse, plus 1.2 ms of management overhead. The rough savings can be substantial.

However, if the resource only takes 0.05 ms to create while acquire/reset takes 0.3 ms and the pool introduces lock contention, pooling can actually be slower.

### 3.2. Account for idle holding costs

An idle resource can still occupy:
- File descriptors or sockets.
- Native memory/direct memory.
- Remote sessions or server-side quotas.
- Platform threads.
- GPU/device contexts.
- Memory for caches or buffers.
- Slots in system-wide resource limits.

An oversized pool can reduce creation time while increasing memory footprint, keeping stale connections, and overloading dependencies. Account for total cost across both active and idle periods.

### 3.3. Measure both throughput and tail latency

Benchmarks should compare:
- p50, p95, and p99 latency.
- Throughput under normal load and bursts.
- CPU and allocation rate.
- Heap, direct memory, and RSS.
- Active/idle resource counts.
- Acquire wait and rejections.
- Creation and destruction rates.
- Errors caused by stale resources or failed resets.

If average latency drops while p99 increases because callers wait on the pool, revisit max capacity, queueing, and admission policy.

## 4. How is a pool different from a cache, singleton, factory, and semaphore?

These mechanisms serve different goals. Choosing the wrong mechanism increases complexity without solving the actual problem.

| Mechanism | Goal | Grants caller exclusive instance lease? | Example |
| --- | --- | --- | --- |
| Pool | Reuse and limit the number of borrowed resources | Usually yes | Socket, native context, reusable buffer |
| Cache | Retain results or objects to avoid recomputation/reloading | Not necessarily | Metadata, DNS results, parsed config |
| Singleton/shared instance | One instance shared across a defined scope | No; typically shared concurrently | `HttpClient`, immutable codec/config |
| Factory/lazy creation | Create on demand, not necessarily reused | No | Creating a parser per request |
| Semaphore | Limit concurrent callers accessing a resource | Does not create or reuse resources itself | Limiting 20 operations to an API |
| Executor/thread pool | Reuse workers and schedule tasks | Workers are managed by the pool | Platform-thread executor |

### 4.1. When only a semaphore is needed

If a resource is fast to create but a dependency only allows 10 concurrent operations, a semaphore may be enough. It limits concurrency without pre-allocating 10 resource objects.

For example, if each request creates a small request object, but only 10 requests may call an external service concurrently, pooling request objects brings no benefit; a semaphore or bulkhead protects the quota better.

### 4.2. When a singleton or shared client is needed

An HTTP client is usually designed to be reused and serve many concurrent requests. If the library supports a thread-safe shared client, creating one application-scoped instance is typically better than pooling client objects.

The connection pool inside the HTTP client is a separate management layer: it reuses sockets/connections. Do not confuse connection pooling with client object pooling.

### 4.3. When a cache is needed

If creating the resource is effectively computing immutable configuration or metadata, a cache may fit better. A cache holds values for shared reading; a pool holds mutable resources that are borrowed and returned. A cache needs memory/TTL eviction; a pool needs leases, reset, and ownership.

## 5. Types of resources typically worth pooling

| Resource | When pooling helps | Key considerations |
| --- | --- | --- |
| TCP connection | Handshake or TLS setup is expensive, high request reuse | Idle timeout, stale validation, max lifetime, protocol semantics |
| HTTP connection/stream capacity | Client manages reuse and concurrency | Pool lives inside HTTP client; handle body and release properly |
| Native context | Native library or device initialization is expensive | Reset state, close native handles, thread affinity |
| Large direct buffer | Native memory allocation is costly or causes churn | Byte caps, ownership, and safe recycling |
| Compression/crypto context | Dictionary/key schedule setup is costly and API supports reset | Never share mutable contexts concurrently |
| Platform worker thread | Thread creation and scheduling overhead is significant | Bounded queue, shutdown; do not blindly apply to virtual threads |
| File handle/channel | Reopening is very costly in a specific workload with safe semantics | Stale files, file rotation, position, and ownership |
| GPU/device context | Context creation is expensive and count is limited | Thread affinity, device quota, cleanup |

This table is a guide for evaluation, not a recommendation to pool every resource type in every application. Individual libraries may already have internal reuse mechanisms.

### 5.1. TCP and HTTP connections

Physical connections can require TCP handshakes, TLS handshakes, authentication, and server-side sessions. Reusing connections reduces latency and CPU usage.

A pool needs:
- Limits on total connections and per-host/per-route connections.
- Bounded acquire wait time.
- Idle timeout and maximum lifetime.
- Validation or eviction of stale connections per client capability.
- Release after the response body is consumed/closed.
- Preventing two requests from sharing an HTTP/1.1 connection in violation of the client contract.
- Tracking HTTP/2 concurrent stream limits separately from TCP connection count.

Do not hand-roll a socket pool if your HTTP client already provides a reliable connection manager. The client must properly handle protocol framing, TLS state, cancellation, and connection reuse.

### 5.2. Native contexts and devices

A native context may initialize a runtime, allocate native memory, open a device handle, or load a model. If setup takes hundreds of milliseconds and the context can be reset between tasks, pooling can significantly reduce latency.

Determine:
- Does the context have thread affinity?
- Can it be completely reset after errors?
- Is there sensitive state that must be wiped?
- Can it become corrupted after a native exception?
- Can `close` block or fail?
- What is the device's maximum context count?

If a context cannot be reliably reset, creating one with a longer scope or using dedicated worker processes may be safer than pooling.

### 5.3. Direct buffers

A direct `ByteBuffer` can avoid certain copies between heap and native I/O, but allocation and reclamation are subject to native memory limits and cleaner/GC lifecycles. Buffer pooling can help in high-throughput workloads with relatively stable buffer sizes.

A buffer pool must be bounded by bytes, not just buffer count. Ensure buffers are only returned after I/O finishes, no threads still hold views/slices, and position/limit are reset. Reusing a buffer with leftover data can leak information across requests.

### 5.4. Compression and cryptographic contexts

Some APIs provide mutable stateful objects such as compressors, decompressors, ciphers, or digests. Initialization can have cost, but not all APIs support safe reset or reuse after errors.

Do not pool an object if:
- The API does not guarantee state reset.
- The object is bound to a specific key/session.
- State may retain sensitive data.
- Callers might hold references after returning it.
- Closing makes the object non-reusable.

Prefer official library APIs or wrappers with verified lifecycles.

### 5.5. Platform threads and virtual threads

Platform threads carry stack/native resource and scheduling costs; thread pools reuse workers for suitable workloads.

Virtual threads are lighter and designed around one virtual thread per task. Typically, you do not pool virtual threads like platform workers. Instead, bound the resources that tasks access using semaphores, connection pools, bounded queues, or admission control.

Even when using virtual threads, pools for connections, native contexts, buffers, and devices may still be necessary because those resources are finite.

## 6. When you should not pool

Pooling can be harmful in the following cases:

### 6.1. Cheap, easily allocated objects

Small, short-lived Java objects are allocated very quickly by the JVM in thread-local allocation buffers and efficiently collected by generational GC. Pooling them can:
- Introduce synchronization or lock contention.
- Keep objects alive longer, increasing the live set.
- Add reset overhead.
- Degrade locality and CPU cache behavior.
- Prevent JIT escape analysis or scalar replacement in some cases.
- Introduce bugs from leftover object state.

Do not build object pools for every DTO, `StringBuilder`, or request wrapper solely to cut allocations. Measure allocation rates and GC first; optimize data structures or reduce allocations where evidence exists.

### 6.2. Resources that cannot be safely reset

If a resource retains transaction state, tenant identity, security principal, or buffer contents that cannot be completely cleared, reuse can cause correctness bugs or data leaks.

Do not use a pool to reuse an authenticated session across different tenants unless the library provides full reset and verification mechanisms.

### 6.3. Low load and infrequent reuse

If a resource is rarely used, a pool still retains idle instances and runs health checks and eviction without amortizing creation cost. Lazy creation or a shared singleton may be simpler.

### 6.4. Long, unpredictable hold times

If callers hold a resource for minutes or may forget to return it, the pool exhausts quickly. Establish lease duration and ownership before pooling. For long-running tasks, creating the resource per job lifecycle or using quotas/semaphores may work better than a short-lease pool.

### 6.5. A pool already exists inside the library

An HTTP client, SDK, or native library may already manage connections/contexts/buffers internally. Wrapping an outer pool around it can create two queue layers, two timeouts, and two sources of truth for capacity.

Before building a pool, read the library documentation to learn:
- Is the client thread-safe?
- Does it perform internal connection reuse?
- Are there max connection/stream settings?
- Does it have a close/shutdown lifecycle?
- Does it have an internal buffer/context pool?

## 7. Decision questions before implementation

Use this table during design reviews:

| Question | If the answer is "no" |
| --- | --- |
| Is creation significantly more expensive than borrow/return? | No pool needed because reuse benefit is low |
| Can the resource be safely reset and reused? | Do not pool; create fresh or use a long-lived owner |
| Is there enough reuse in the real workload? | Consider lazy creation/shared instance |
| Is there a useful concurrency limit? | A factory/cache may be enough |
| Can lease lifecycle be measured and managed? | Do not pool until ownership is defined |
| Can broken/stale resources be evicted? | Pool risks handing out faulty resources |
| Does the library already provide an internal pool/reuse? | Prefer the built-in mechanism |
| Has the benefit been benchmarked? | Do not conclude pooling improves performance |

A "yes" to all questions does not automatically prove pooling is required; it indicates the pool is worth prototyping and measuring.

## 8. Designing the acquire/release contract

A pool needs an API that makes clear who owns the resource at any given time. Instead of returning a raw object and relying on callers to remember to call `release`, return an `AutoCloseable` lease.

~~~java
interface Lease<T> extends AutoCloseable {
    T value();

    @Override
    void close();
}

interface ResourcePool<T> extends AutoCloseable {
    Lease<T> acquire(Duration timeout) throws InterruptedException;

    @Override
    void close();
}
~~~

These are illustrative interfaces, not standard Java APIs. `Lease` represents the right to use a resource for a bounded period. When the caller closes the lease, the pool can reset and return the resource to idle, or evict it if broken.

Usage example:

~~~java
try (Lease<NativeSession> lease =
         sessionPool.acquire(Duration.ofMillis(200))) {
    NativeSession session = lease.value();
    session.execute(command);
}
~~~

Benefits:
- `try-with-resources` guarantees release on exceptions.
- Lease ownership is explicit.
- The pool can track borrow duration.
- `close` can be idempotent to prevent double release.
- The resource cannot be returned while the caller is still inside the usage scope.

### 8.1. Do not let references escape the lease

Callers must not store the resource in a field or pass it to another thread after the lease closes. If the reference is still used after release, a new caller may receive the same instance while the old caller is still mutating it.

If the resource must be handed to another task, transfer ownership of the lease so there is only one owner at a time. Never transfer the raw resource while dropping the lease.

### 8.2. Release on every exit path

Including:
- Success.
- Exception.
- Timeout.
- Cancellation.
- Validation failure.
- Caller disconnect.
- Shutdown.

If a resource is still being used by a native call or I/O after cancellation, the lease must not be released yet. Confirm the operation has stopped before returning the resource.

## 9. Resetting, validating, and evicting resources

A resource returned to the pool is not necessarily clean or healthy. The pool needs a lifecycle policy.

### 9.1. Reset before reuse

Resetting may include:
- Clearing buffer position/limit and wiping sensitive content.
- Clearing session/transaction state.
- Restoring default timeouts/socket options.
- Removing previous caller's listeners and callbacks.
- Resetting compressor/decompressor per contract.
- Closing open streams or request bodies.
- Freeing temporary native allocations.
- Clearing tenant/user context.

Do not hand-roll a reset by reassigning a few fields if the library requires a dedicated reset API. If unsure whether a reset is complete, destroy the resource and create a new one.

### 9.2. Validate resources

Validation may check:
- Socket is still connected and not protocol-stale.
- Native handle is still valid.
- Context has not been closed.
- Buffer capacity and ownership are intact.
- Device is still operational.
- Resource has not exceeded maximum lifetime.

Validation has a cost and may incur a network round trip. Do not run an expensive health check on every acquire if it negates the benefit of pooling. Trigger validation based on idle duration, failure history, or upon return to the pool.

### 9.3. Destroy when the resource is broken

If an operation encounters an unrecoverable error or reset fails, mark the resource broken and remove it from the pool. Do not return a broken resource to idle merely because the caller closed the lease.

The pool needs to separate:
- Business errors of a request.
- Transient dependency errors.
- Resource state errors.
- Reset/validation failures.
- Destroy failures.

Only resources in a valid state may be reused.

## 10. Pool capacity, queues, and timeouts

A pool bounds total resources. When all are borrowed, callers must wait, be rejected, or receive a new resource if capacity remains.

Common settings:

| Setting | Meaning |
| --- | --- |
| `maxTotal` | Maximum total active + idle resources |
| `minIdle` | Idle level maintained to reduce cold-starts |
| `maxIdle` | Maximum number of idle resources retained |
| `maxWait` / `acquireTimeout` | Duration a caller waits for a resource |
| `maxLifetime` | Maximum age before a resource is replaced |
| `idleTimeout` | Duration a resource stays idle before eviction |
| `validationInterval` | Validation frequency/condition |
| `maxBorrowedDuration` | Threshold for alerting on long-held leases |
| `maxPending` | Maximum number of callers allowed to wait |

Option names depend on the pool library. Not every pool exposes every setting.

### 10.1. Bound waiters

A pool bounds resources, yet thousands of callers can still pile up waiting. Waiters hold request contexts, stacks, payloads, thread states, and deadlines. Cap the pending queue or reject early.

Virtual threads lower per-thread cost, but do not make waiter memory zero. Never use unbounded pool waits to mask overload.

### 10.2. Acquisition timeout

Set a bounded wait time. On timeout:
- Return an overload or resource-unavailable error.
- Record wait duration and timeout metrics.
- Do not retry immediately without bounds.
- Keep the application deadline consistent.
- Avoid letting callers hold other resources while waiting on the pool whenever possible.

### 10.3. Backpressure and rejection

If the pool is frequently at max capacity and waiters grow, reduce admission at the producer, increase consumer capacity if the dependency allows, or shorten lease hold times. Do not merely raise `maxTotal`, as the underlying resource may not tolerate more concurrent instances.

## 11. Sizing the pool to actual capacity

Pool size should not be mechanically set to CPU count or thread count. It depends on the resource, downstream quota, hold duration, memory per instance, and replica count.

Key questions:
- How many connections/sessions does the dependency allow?
- How much heap/native memory does each resource consume?
- How many requests truly need the resource concurrently?
- Does the resource have thread affinity?
- Is headroom reserved for health checks/admin operations?
- How many replicas run concurrently during autoscaling or rolling deployments?

### 11.1. Estimate concurrency with Little's Law

~~~text
average resources in use
    ≈ arrival rate × average lease duration
~~~

At 100 operations/second with an average hold time of 50 ms, average concurrency is roughly 5 resources. Peaks and tails can be higher; measure percentiles and leave headroom.

If lease duration rises to 500 ms due to a slow downstream, average concurrency can rise to around 50 even with unchanged arrival rate. A pool can exhaust because resources are held longer, not because creation is slow.

### 11.2. Calculate fleet-wide budget

If each instance has a pool max of 20 resources and the service runs 12 replicas, the total can reach 240 resources. Add deployment overlap, background workers, and other services sharing the same dependency.

If the dependency has a global quota, divide the budget by maximum replica count or use a coordinator/limiter with a local safety cap. An in-memory pool only bounds a single process.

### 11.3. Do not keep a huge pool to avoid every creation

A high `minIdle` reduces cold starts, but retains many inactive resources. For sockets, native contexts, or large direct buffers, idle resources still consume capacity and can go stale.

Set `minIdle` according to the burst you need to absorb, not the maximum size. For infrequently used workloads, lazy creation and idle eviction can be more economical.

## 12. Pooling and security

Reusing resources can allow a previous caller's state to affect a subsequent caller. This is a security concern, not just a performance bug.

Before returning a resource:
- Clear temporary credentials/tokens if the API allows.
- Clear tenant/user identity.
- Reset transaction/session state.
- Wipe buffers containing sensitive data if necessary.
- Cancel callbacks/listeners holding references to the caller.
- Ensure old requests/responses are no longer retained.
- Validate the resource before re-issuing.

For resources bound to an identity or authorization, it may be unsafe to reuse across different tenants or security principals. Consider partitioning pools by identity or creating fresh resources per security boundary.

## 13. Pool lifecycle on application shutdown

The pool owns idle resources and typically owns borrowed resources under the lease contract. On shutdown:
1. Stop accepting new acquire requests.
2. Reject or cancel waiters per policy.
3. Wait for active leases to be returned within a bounded period.
4. Handle overdue leases per policy; do not close in-use resources unless a safe mechanism exists.
5. Close idle resources.
6. Ensure late-returned resources are never added back to a closed pool.
7. Release pool-owned schedulers/maintenance executors.

If callers still hold resources after pool shutdown, define the contract: whether the pool waits, forcibly closes, or marks resources for destruction upon release. Prevent close races from returning resources into an already closed pool.

### 13.1. Do not close pools owned by another component

If a pool is injected by the application or framework, consuming components only borrow from it. Only the higher-level owner should shut it down. Like executors, ownership of a resource lease is separate from ownership of the pool.

## 14. Examples: decisions for specific resources

### 14.1. HTTP client objects

If the client is thread-safe and designed for sharing, creating one application-scoped client is usually appropriate. Reuse the client to share configuration, dispatchers, and connection management.

Do not create a pool of clients just because HTTP calls are frequent. If concurrency must be capped, use dispatcher limits or a semaphore. To reuse TCP/TLS connections, use the connection pool inside the client.

### 14.2. Socket connections

If the protocol allows long-lived connections and sequential requests can reuse them, a connection pool reduces handshakes and authentication. Manage idle timeouts, maximum lifetime, stale connections, protocol resets, and response body completion.

Do not pool connections for protocols that require an isolated per-session connection or lack a safe way to reset state.

### 14.3. Direct buffers

If the workload continuously allocates large native buffers and can return them after I/O, a buffer pool can cut allocation churn. The pool must have a byte cap and clear ownership; never recycle while a channel/async operation still uses the buffer.

### 14.4. Compressors/decompressors

If the library supports an official reset and state does not leak across requests, pooling can reduce setup overhead. If reset is incomplete or the object is not thread-safe, creating fresh instances or keeping one per worker may be safer.

### 14.5. File handles

Opening files can be expensive, but arbitrarily pooling `FileChannel` instances is complex: files can be rotated, renamed, have permissions changed, share offsets, and keep file descriptors open. Typically, prefer scoped open/close, metadata caching, or a dedicated owner for log/segment files with a clear lifecycle.

### 14.6. Threads

Platform thread pools are suitable for blocking tasks or CPU executors with bounded worker counts. Virtual threads are designed around one virtual thread per task; do not pool virtual threads like platform workers. Even so, still bound the resources that tasks consume.

## 15. Benchmark before deciding

Compare at least two options:
- Create fresh and destroy after each use.
- Pool with realistic capacity, reset, and validation.

Benchmark load should be representative:
- Normal and peak request rates.
- Realistic resource hold times.
- Error and cancellation rates.
- Long idle periods.
- Bursts while the pool is cold.
- Slow dependencies.
- Realistic replica count.

Measure:
- Creation/destruction counts and durations.
- Acquire latency and timeouts.
- Active/idle/pending counts.
- Reset/validation duration.
- p95/p99 end-to-end latency.
- CPU, allocation rate, heap, direct memory, and RSS.
- Connection/session counts on the dependency side.
- Stale resources and reset failures.
- Throughput under pool exhaustion.

Keep a pool only if the benefit is consistent under representative workloads and its operational/lifecycle cost is acceptable.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Pooling every object to reduce allocations | Increases synchronization and live heap | Pool only genuinely expensive, safely reusable resources |
| Pooling non-resettable resources | State or data leaks between callers | Reset/validate or destroy |
| Layering a pool over a library's own pool | Two queues, two timeouts, hard to debug | Use the internal reuse mechanism when suitable |
| Setting `maxTotal` without bounding waiters | Backlog and memory still grow | Bounded pending queue/acquire timeout |
| Oversized pool | Retains excessive FDs/native memory/sessions | Size by quota and lease duration |
| Not evicting broken resources | Next caller receives faulty resource | Mark broken and destroy |
| Releasing before I/O finishes | Resource used concurrently | Keep lease until operation finishes |
| Using a pool instead of a semaphore | Unnecessary resource creation | Use a semaphore if only concurrency control is needed |
| Setting `minIdle` too high | Wastes resources under low load | Lazy creation and idle eviction |
| Not tracking lease duration | Pool exhausts with unclear owner | Leak detection and hold-time metrics |
| Ignoring total replica count | Exceeds dependency-wide quota | Fleet-wide budget |
| Closing the pool while borrowers still use it | Close races and request failures | Drain, wait, and shutdown contract |

## 17. Pooling decision checklist

- [ ] Measured resource creation and destruction costs.
- [ ] Confirmed the resource can be safely reset and reused.
- [ ] Workload has sufficient reuse frequency.
- [ ] The pool addresses a real concurrency limit or cuts significant setup cost.
- [ ] The library does not already provide an adequate internal pool/reuse mechanism.
- [ ] There is a single owner for the pool and resource lifecycle.
- [ ] A lease API guarantees release on all exit paths.
- [ ] Validation/reset and destruction of broken resources are implemented.
- [ ] Max capacity, acquire timeout, and waiter limits are set.
- [ ] Idle timeout/max lifetime are configured if resources can go stale.
- [ ] Heap/native memory/FDs and fleet-wide quotas are accounted for.
- [ ] Metrics cover active, idle, pending, wait, lease duration, and create/destroy.
- [ ] Benchmarked against fresh creation under a representative workload.
- [ ] Shutdown/drain policy exists and cancellation has been tested.

Pooling is a conditional optimization, not a universal rule for every resource. Use it only when creation cost is substantial, the resource can be safely reset and reused, the workload provides enough reuse, and the pool bounds a genuinely finite resource. If you only need to share a thread-safe client, use a singleton; if you only need to cap concurrency, use a semaphore; if an object is cheap and short-lived, let the JVM allocate and collect it. Measure end-to-end cost, lease duration, and resource footprint before deciding to keep a pool in the system.
