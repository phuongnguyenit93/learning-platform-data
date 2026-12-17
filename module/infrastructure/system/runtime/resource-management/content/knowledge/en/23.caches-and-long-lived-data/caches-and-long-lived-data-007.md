# Ownership and Cleanup of Cache Values Containing Closeable Resources

Caches are commonly used to retain data or expensive-to-create objects. However, a cache can also store values that own operating system or native resources such as `FileChannel`s, client SDKs, HTTP clients, protocol sessions, memory segments, or wrappers implementing `close()`. When an entry is replaced, expires, is invalidated, or the cache shuts down, that value must be cleaned up properly.

Difficulty arises when the cache holds a resource while callers are actively using it. If eviction calls `close()` immediately, callers can fail mid-operation. If `close()` is never called when an entry is removed, sockets, file descriptors, threads, direct memory, or sessions can be held indefinitely. In the **RUNTIME_RESOURCE_MANAGEMENT** module, caches holding closeable resources must have an explicit ownership contract, a lease mechanism for borrowers, and a clear retire/close workflow.

## 1. Data Caches and Resource Caches Have Different Lifecycles

Standard data caches typically store immutable objects or values that can be discarded without special cleanup. When an entry is evicted, GC reclaims the object once no references remain.

Resource caches carry additional obligations:

- `FileChannel` retains file descriptors and native state.
- HTTP clients or SDK clients may hold connection pools, threads, TLS sessions, and sockets.
- Protocol sessions may hold sockets, authentication state, and server-side sessions.
- `MemorySegment` or native wrappers may hold memory regions requiring explicit closing.
- Resource wrappers may own multiple child resources that must be closed in order.

Therefore, evicting from a resource cache is not merely deleting a key from a map. It transitions the resource from borrowable to retired, then closes it once zero borrowers remain.

## 2. Determine Whether the Cache Truly Owns the Value

Before designing cleanup, establish ownership:

| Scenario | Does cache hold ownership? | On eviction |
|---|---|---|
| Cache creates `FileChannel` itself and retains it for reuse | Yes | Retire and close channel |
| Cache receives resource from factory and manages its full lifecycle | Yes | Retire and close per contract |
| Cache only stores a reference to a singleton owned by the application container | No | Remove entry only; container closes resource |
| Cache stores a pooled `Connection` borrowed from a JDBC pool | Typically no | Return lease to pool via `close` per JDBC contract; do not close the pool |
| Cache stores a request's `InputStream` | Usually a design flaw | Do not extend stream lifetime across cache lifetime |

An object having a `close()` method does not automatically mean the cache is allowed to call `close()`. Only the owner has authority to end its lifecycle. Document explicitly whether the cache owns the resource, borrows it, or merely holds a non-owning reference.

## 3. Choosing the Right Kind of Value to Cache

Some resources are suitable for long-term retention:

- Thread-safe HTTP clients with internal connection pools.
- SDK clients shared per configuration or endpoint.
- `FileChannel`s for shared files under a thread-safety contract.
- Connection factories, `DataSource`s, or client channels managing their own connections.
- Parsers, compiled schemas, or native-backed objects designed for sharing.

Some resources should generally not be cached directly:

- `InputStream`s or response bodies tied to a specific request.
- JDBC `Connection`s borrowed from a pool.
- Open `Statement`s, `ResultSet`s, or active transactions.
- Sockets/channels tied to a short-lived conversation that multiple callers cannot share.
- Buffers or leases already returned to a pool.

For short-lived cases, cache the factory/client or the already-read data rather than caching a stateful, single-operation resource.

## 4. Caches Do Not Make Values Thread-Safe

A concurrent cache protects its internal map structure and entry updates per its contract. It does not automatically make resource values safe for concurrent calls from multiple threads.

For example, a `FileChannel` supports certain concurrent operations, yet a shared channel position can race if callers mutate position. An HTTP client may be thread-safe while an inner request builder or mutable session is not.

Verify the resource's contract:

- Can it be shared concurrently?
- Does it require an exclusive borrower?
- Does it hold request-scoped mutable state?
- Can it be reset before reuse?
- Does closing affect all active callers?

If a value is not thread-safe, the cache can store a factory or a pool of resources instead of sharing a single instance.

## 5. Three Lifecycles to Distinguish

A resource cache has at least three lifecycles:

1. **Cache entry lifetime:** from publication into the cache until replacement, invalidation, expiration, or eviction.
2. **Resource lifetime:** from resource creation until `close` finishes.
3. **Borrower lifetime:** from when a caller acquires usage rights until it releases its lease.

These three lifecycles do not necessarily end together. An entry may already be removed from the cache while the resource stays alive because a borrower is still using it. A resource is closed only when the cache has retired it and active borrowers reach 0.

This is why removal must be separated from closing.

## 6. State Model for a Cache-Owned Resource

A simple state model:

| State | Meaning | Can acquire new lease? |
|---|---|---|
| `CREATED` | Resource just created, not yet published | Creator only |
| `ACTIVE` | Entry currently held by the cache | Yes |
| `RETIRED` | Removed/replaced/expired, waiting for borrowers to finish | No |
| `CLOSING` | Close has started | No |
| `CLOSED` | Cleanup completed or terminated per policy | No |

Primary state transitions:

~~~text
CREATED -> ACTIVE -> RETIRED -> CLOSING -> CLOSED
                    ^
                    |
          invalidate / replace / expire
~~~

If an entry currently has borrowers, `RETIRED` waits for the last borrower to release its lease before transitioning to `CLOSING`. Never transition a `RETIRED` entry back into the cache.

## 7. Why Eviction Must Not Close Immediately

Suppose request A acquires an HTTP client or `FileChannel` from the cache. While A is using it, the cache expires the entry and immediately calls `close()`. Request A can suffer:

- `IOException` mid-read/write.
- Connection resets or failed requests.
- `IllegalStateException` because the client has shut down.
- Native memory or channel state freed while still being accessed.

Eviction only indicates the cache no longer wants to hand that resource to new borrowers. It does not prove existing borrowers have finished.

The solution is to retire the resource to block new acquisitions, while deferring `close` until all active leases are returned.

## 8. Leases as a Resource Usage Contract

Rather than handing raw resources to callers, the cache can return an `AutoCloseable` lease:

~~~java
try (ResourceLease<FileChannel> lease = cache.acquire(key)) {
    FileChannel channel = lease.value();
    readFrom(channel);
}
~~~

A lease represents temporary permission to use the resource. When the caller closes the lease, the borrower count decrements. If the entry is retired and this was the last borrower, the resource is closed.

The contract must specify:

- Callers must close leases along every success and failure path.
- Callers must not use the resource after closing the lease.
- Callers must not call `close` on the underlying resource when the cache is the owner.
- If the resource is used in an asynchronous task, the lease must stay open until the task completes.
- Never store raw resources beyond the lease lifetime.

## 9. `ResourceEntry` Example Deferring Close Until the Last Borrower

The following code illustrates an entry owning an `AutoCloseable` resource. Methods synchronize state transitions; `close` runs outside synchronized blocks to avoid holding the monitor during potentially blocking close operations.

~~~java
final class ResourceEntry<T extends AutoCloseable> {
    private final T resource;
    private int borrowers;
    private boolean retired;
    private boolean closeStarted;

    ResourceEntry(T resource) {
        this.resource = Objects.requireNonNull(resource);
    }

    synchronized ResourceLease<T> acquire() {
        if (retired || closeStarted) {
            throw new IllegalStateException("Resource is retired");
        }
        borrowers++;
        return new ResourceLease<>(this, resource);
    }

    void releaseBorrower() throws Exception {
        T closeTarget = null;

        synchronized (this) {
            if (borrowers <= 0) {
                throw new IllegalStateException("Unbalanced lease release");
            }

            borrowers--;
            if (retired && borrowers == 0 && !closeStarted) {
                closeStarted = true;
                closeTarget = resource;
            }
        }

        if (closeTarget != null) {
            closeTarget.close();
        }
    }

    void retire() throws Exception {
        T closeTarget = null;

        synchronized (this) {
            retired = true;
            if (borrowers == 0 && !closeStarted) {
                closeStarted = true;
                closeTarget = resource;
            }
        }

        if (closeTarget != null) {
            closeTarget.close();
        }
    }
}
~~~

The lease protects each acquisition against double-release:

~~~java
final class ResourceLease<T extends AutoCloseable>
        implements AutoCloseable {

    private final ResourceEntry<T> entry;
    private final T value;
    private final AtomicBoolean closed = new AtomicBoolean();

    ResourceLease(ResourceEntry<T> entry, T value) {
        this.entry = entry;
        this.value = value;
    }

    T value() {
        if (closed.get()) {
            throw new IllegalStateException("Lease is closed");
        }
        return value;
    }

    @Override
    public void close() throws Exception {
        if (closed.compareAndSet(false, true)) {
            entry.releaseBorrower();
        }
    }
}
~~~

This is an illustrative ownership pattern; production code needs logging/metrics and a close-failure policy. Callers must not invoke `close()` directly on `value`; only close the lease. Do not call `lease.close()` concurrently with operations actively using `value`. The cache must invoke `retire()` once when the entry is removed; the method is state-idempotent, though that does not replace cleanup error management.

## 10. Races Between Acquire and Eviction

A common race:

1. Thread A finds an `ACTIVE` entry.
2. Thread B evicts the entry and retires the resource.
3. Thread A increments the borrower count after the resource was retired.
4. Thread A receives a closed or about-to-close resource.

Checking state and incrementing borrower count must be synchronized as a single atomic operation. In the `ResourceEntry` example, both checking `retired` and `borrowers++` execute inside the same synchronized block.

Do not read an active flag and increment a counter in two separate steps. That creates a race window between check and retire.

If a cache API returns a raw value before calling `acquire()`, the lease protocol is already too late. Integrate acquisition with entry lookup so the reference is pinned before the entry can be retired.

## 11. Eviction, Expiration, and Invalidation Must Share One Cleanup Path

A cache can remove entries due to:

- TTL expiration.
- Idle time exceeding threshold.
- Maximum size/weight reached.
- Explicit `invalidate(key)`.
- Clearing the entire cache.
- Refresh replacing the old value.
- Resource marked unhealthy.
- Application shutdown.

All removal paths must invoke the same retire routine. Avoid cleaning up only in `invalidate()` while forgetting eviction listeners or refresh paths.

TTL and expire-after-access only govern when an entry becomes eligible for removal. They do not automatically close resources unless the cache implementation has an integrated removal callback or cleanup hook.

## 12. Replace and Refresh: The Old Resource Must Be Retired

When updating a key with a new resource:

1. Create the new resource.
2. Verify the new resource is ready.
3. Atomically publish the new entry.
4. Retire the old entry.
5. Close the old resource when the last borrower returns its lease.

Do not retire the old resource before the new one is ready if the system must always keep an active entry available. Conversely, do not drop references to the old resource without calling retire; the cache no longer holds the entry, yet native resources can stay alive.

If refresh fails, keep the old resource per policy if it remains healthy; do not close the old value merely because creating a new one failed.

## 13. Resources Created but Never Published Must Also Be Closed

A cache loader may create a resource while another thread wins the race to publish under the same key. The losing candidate resource never enters the cache, yet has already opened sockets/files or allocated native memory.

Example:

~~~java
ResourceEntry<Client> candidate =
        new ResourceEntry<>(clientFactory.create(key));

ResourceEntry<Client> existing =
        entries.putIfAbsent(key, candidate);

if (existing != null) {
    candidate.retire();
    return existing.acquire();
}

return candidate.acquire();
~~~

This example omits exception handling and cache synchronization. When `putIfAbsent` does not publish `candidate`, the creator still owns `candidate` and must retire/close it. Never simply drop the reference and hope for GC when a resource has deterministic `close()`.

For cache loaders with atomic load mechanisms, read the contract to see whether the loader can run multiple times and who is responsible for closing losing results.

## 14. Close Failures Must Be Observable

`close()` can throw `IOException` or other exceptions. Since eviction callbacks cannot propagate exceptions back to callers, cleanup failures must be recorded.

A clear policy should:

- Mark the resource as transitioned to `CLOSING`/`CLOSED` per the state model.
- Execute `close` at most once.
- Log resource key/type and eviction cause while avoiding secrets.
- Increment a cleanup failure counter.
- Record close duration and exception.
- Maintain a separate retry policy if the resource contract permits retrying `close`.

Do not automatically return a failed-to-close resource back to `ACTIVE`. It may be in an indeterminate state. Retrying `close` should only happen when the resource API explicitly guarantees safe retries.

## 15. Synchronous or Asynchronous Cleanup?

Closing resources can block: closing sockets, flushing files, stopping event loops, or awaiting workers. If an eviction listener runs on request-processing threads or cache maintenance threads, synchronous closing can spike latency or delay cleanup of other entries.

Two options:

- **Synchronous close:** simple, easy to guarantee completion before the callback returns, but callbacks can block.
- **Asynchronous close:** offloads cleanup to an executor, reducing blocking on eviction paths, yet requires managing queues, rejections, shutdown, and observability.

With asynchronous cleanup, the executor must have a bounded queue. When the executor rejects, never drop the cleanup task. Fall back to inline closing or record it in a bounded cleanup coordinator with a clear retry policy.

Do not use an unbounded queue holding thousands of resources awaiting `close`; the cleanup queue itself can become a resource leak.

## 16. Cache Shutdown Must Retire All Entries

During application shutdown:

1. Stop accepting new acquisitions.
2. Mark the cache as closing.
3. Remove/retire all entries.
4. Wait for active borrowers within a grace period if contract allows.
5. Close resources with zero borrowers.
6. Handle borrowers exceeding the grace period per policy.
7. Shut down the cleanup executor after cleanup tasks finish or are recorded.

Do not merely call `map.clear()` and assume resources are closed. Clearing a map only drops mappings; resources may still hold sockets, file descriptors, threads, and native memory.

If the cache contains shared resources owned by a container, cache shutdown only drops references; the container lifecycle is responsible for closing those resources. Avoid having two owners close the same instance.

## 17. Do Not Close Resources Actively Used by Borrowers on Shutdown Timeout

Graceful shutdown has a time limit. If borrowers are still running past the grace period, policies include:

- Wait longer if the resource operation must finish safely.
- Cancel borrowers and wait for confirmation that tasks stopped accessing the resource.
- Force close if the resource contract supports it and failing operations is acceptable.
- Log hung borrowers and let orchestration-level process termination reclaim resources.

Do not release/close a resource out from under a borrower and assume all tasks stopped. For native memory or `ByteBuf`, closing/freeing while another thread accesses it can cause crashes or corruption.

## 18. A Resource Cache Is Not a Connection Pool

Connection pools and resource caches serve different purposes:

| Trait | Resource cache | Connection pool |
|---|---|---|
| Value | Keyed/configured resource or object | Physical connection or lease |
| Goal | Reuse resources by key/configuration | Bound and reuse connections |
| Borrowing | May require cache-defined leases | Borrow/release is the core function |
| Eviction | Retire value and close when safe | Drop idle/stale connections per pool policy |
| Capacity | Entry count/weight and native resource budget | Max connections and waiter budget |
| Examples | Per-endpoint HTTP client, per-file `FileChannel` | JDBC, HTTP/1.1 connection pool |

A cache can hold a `DataSource` or HTTP client containing an internal pool. Do not cache individual JDBC `Connection`s borrowed from a `DataSource`; cache the `DataSource`/pool and let the pool manage connection leases.

## 19. Do Not Cache Streams and Response Bodies as Long-Lived Values

`InputStream`, `Reader`, HTTP response bodies, and `ResultSet` typically represent single-use data consumption. They carry positions, EOF state, timeouts, and their own ownership.

Caching such objects can lead to:

- The first caller consumes the body, leaving later callers with an empty stream.
- One caller closes the stream, breaking another caller.
- The stream holds a socket/connection open longer than the request.
- The entry expires while the stream remains held.
- Retries reuse a partially consumed stream.

If responses need caching, typically cache already-read/parsed immutable values or file artifacts with separately managed lifecycles—not open streams.

## 20. Cache Keys Must Reflect Resource Configuration

Resource caches are often keyed by endpoint, tenant, credential identity, TLS configuration, or file path. If keys fail to distinguish configurations affecting the resource, callers can receive a resource with the wrong security or configuration.

Consider:

- Endpoint/region/protocol.
- TLS trust/key configuration version.
- Identity/tenant and credential scope.
- Proxy/network configuration.
- Resource mode or feature flags.
- Required version/schema compatibility.

Never put raw secrets in keys or logs. Use stable non-secret identifiers/versions. When credentials or TLS configs rotate, publish a new resource and retire the old one per lease lifecycle.

## 21. Cache Weight Must Account for Off-Heap Resources

Maximum entry count does not reflect true cost. One entry may occupy only a few KB of heap while holding dozens of sockets, threads, native buffers, or file descriptors.

Weights can account for:

- Number of connections a client/pool can open.
- Native memory capacity.
- Thread/event-loop counts.
- File descriptor/handle counts.
- Server-side session cost.
- Close duration and cost.

Set `maximumSize`/`maximumWeight` according to total process/container and dependency budgets. Caching 100 client objects can spawn thousands of connections if each client maintains its own pool.

## 22. TTL Does Not Replace a Cleanup Policy

TTL determines when an entry becomes eligible to expire, but may not close the resource at the exact instant the clock hits TTL. Many caches run expiration on access or during maintenance passes.

Distinguish:

- **Expire time:** when an entry is no longer considered valid.
- **Removal notification:** when the cache actually removes the entry and invokes callbacks.
- **Retire time:** when new borrowers are blocked.
- **Close time:** when `resource.close()` actually executes.
- **Close completion:** when cleanup finishes.

If closing must happen before a strict deadline, do not rely solely on lazy expiration. Use scheduled lifecycles or cache APIs with suitable maintenance guarantees, and monitor delay from expire to close.

## 23. Resource Health and Eviction

A resource may still sit in the cache yet be broken: a disconnected socket client, shut-down channel, replaced file, or expired session.

Health checks should not generate excessive load. You can:

- Perform lightweight checks on acquisition if supported by the contract.
- Evict the resource upon fatal errors.
- Use circuit breakers to avoid continuously probing failing dependencies.
- Refresh new resources in the background.
- Keep the old resource until the last borrower finishes.

Do not close a resource merely because one request hit a retryable error. Distinguish request errors, transient dependency errors, and unusable resource states.

## 24. Cache Loaders and Refreshes Must Not Expose Half-Initialized Resources

A resource may need multi-step setup: opening sockets, TLS handshake, authentication, loading metadata, and warm-up. Never publish an object before it is ready per its contract.

If the cache returns a resource before initialization finishes, borrowers can observe half-initialized state. Use loader futures/atomic initialization to publish only after setup succeeds.

If initialization fails midway, the factory must clean up every child resource already opened before throwing. Cleanup must cover partial construction, not only resources already placed in the cache.

## 25. Example Keyed Resource Cache with Old-Entry Retirement

A resource-managing cache should centralize publishing and retirement in a single abstraction:

~~~java
final class ResourceRegistry<K, T extends AutoCloseable> {
    private final ConcurrentMap<K, ResourceEntry<T>> entries =
            new ConcurrentHashMap<>();

    ResourceLease<T> acquire(K key) throws Exception {
        ResourceEntry<T> entry = entries.get(key);
        if (entry == null) {
            entry = loadAndPublish(key);
        }

        try {
            return entry.acquire();
        } catch (IllegalStateException retired) {
            // Entry was retired between get() and acquire(); try acquiring the new entry.
            ResourceEntry<T> current = entries.get(key);
            if (current == null || current == entry) {
                throw retired;
            }
            return current.acquire();
        }
    }

    void invalidate(K key) throws Exception {
        ResourceEntry<T> removed = entries.remove(key);
        if (removed != null) {
            removed.retire();
        }
    }

    private ResourceEntry<T> loadAndPublish(K key) throws Exception {
        T created = createResource(key);
        ResourceEntry<T> candidate = new ResourceEntry<>(created);
        ResourceEntry<T> existing = entries.putIfAbsent(key, candidate);

        if (existing != null) {
            candidate.retire();
            return existing;
        }
        return candidate;
    }

    private T createResource(K key) throws Exception {
        throw new UnsupportedOperationException("Implement factory");
    }
}
~~~

This is an illustrative skeleton, not a complete production implementation. A real implementation must handle races across load, invalidate, and replace via per-key synchronization or an atomic compute protocol; retry acquisition if an entry is retired mid-race; and manage exceptions when closing a losing candidate. Do not use this snippet as a full cache library.

## 26. Preventing Double Close When Multiple Eviction Paths Run Together

An entry can be invalidated, expired, and shut down almost simultaneously. Multiple callbacks may try to retire the same resource at once.

State transitions must guarantee `close` starts only once. A `closeStarted` flag or atomic state lets one callback win the right to close; other callbacks observe the resource is already retired/closing and do not call `close` again.

Idempotent `retire` does not mean `close` implementations are always idempotent. Some resources are safe to close multiple times, while others are not. Design the wrapper to guarantee strictly single `close` invocation at the ownership level.

## 27. Handling Borrowers Holding Leases Too Long

A borrower that forgets to close its lease keeps the resource alive even after entry retirement. This can prevent sockets, file descriptors, or native memory from dropping after eviction.

Track:

- Active lease count.
- Lease age or hold duration.
- Borrower owner/service operation.
- Retired entries still having borrowers.
- Elapsed time from retire to close completion.

You can log stack traces at acquisition in debug mode or use lease timeouts to detect leaks. However, automatically closing a resource solely because a lease timed out can break in-flight operations. Lease timeouts should detect/alert or request coordinated cancellation.

## 28. Cleanup Callbacks Must Avoid Holding Cache Locks

Never invoke `resource.close()` while holding a global cache lock. `close` can block or call back into the cache, leading to contention or deadlocks.

Better pattern:

1. Under the lock, remove the entry and mark it retired.
2. Release the lock.
3. When the last borrower returns its lease, transfer close ownership once.
4. Execute `close` outside the lock or hand off to a bounded cleanup executor.
5. Record completion/failure.

Locks should only guard brief state transitions. I/O or event-loop shutdown must run outside critical sections.

## 29. Metrics and Alerting for Resource Caches

A useful dashboard can track:

| Metric | Meaning |
|---|---|
| `resource_cache_entries` | Currently active entries |
| `resource_cache_evictions_total` | Total evicted entries |
| `resource_cache_retired` | Retired entries |
| `resource_cache_active_leases` | Borrowers currently holding leases |
| `resource_cache_oldest_lease_seconds` | Age of oldest active lease |
| `resource_cache_close_started_total` | Close invocations started |
| `resource_cache_close_completed_total` | Completed closes |
| `resource_cache_close_failures_total` | Cleanup failures |
| `resource_cache_retire_to_close_seconds` | Cleanup latency after retirement |
| `resource_cache_load_failures_total` | Resource creation failures |
| `resource_cache_discarded_candidates_total` | Resources created but losing publish race |
| `resource_cache_native_bytes` | Estimated native memory held by cache |

Exact metrics depend on the cache and resource. Use low-cardinality labels such as cache name, resource type, and eviction cause; never use keys containing tenants/users or secrets as labels.

Alert when retired entries linger, lease ages exceed thresholds, close failures rise, resource counts fail to drop after shutdown, or native memory keeps growing after eviction.

## 30. Testing Cache Lifecycle

Tests should cover:

1. Acquiring an `ACTIVE` entry and releasing its lease: resource remains active in the cache.
2. Evicting with zero borrowers: `close` starts exactly once.
3. Evicting with active borrowers: `close` is deferred until the last lease closes.
4. Acquire racing with retire: caller either gets a valid lease before retire, or is rejected and retries.
5. Replace: new value is published, old value is retired.
6. Loader race: unpublished candidate must be closed.
7. Factory fails mid-initialization: child resources are cleaned up.
8. `close` throws an exception: failure is recorded, `close` is not called infinitely.
9. Multiple eviction callbacks: no double close.
10. Shutdown: stops new acquisitions and retires all entries.
11. Cleanup executor rejects: cleanup is not lost.
12. Borrower forgets to close: metrics/diagnostics detect lingering leases.

Use latches/barriers to control races. Avoid using sleeps as proof that `close` occurred or borrowers finished.

## 31. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Cache eviction only removes key | Files/sockets/native resources stay open | Removal path invokes `retire` |
| Closing immediately on eviction | Breaks active borrowers | Leases and deferred close |
| Cache closes values it does not own | Shuts down application-container resources | Determine owner first |
| Returning raw resources to callers | Unknown when callers finish using them | Return `AutoCloseable` leases |
| Not closing candidates losing publish race | Created resources leak | Retire unpublished candidates |
| Replacing while ignoring old value | Old resources live outside cache | Retire old entries |
| Relying on TTL as cleanup guarantee | Closing can lag or miss timing | Removal callbacks and lifecycle schedulers |
| Caching streams/`ResultSet`/borrowed connections | Wrong lifetime or consumed state | Cache clients/factories or immutable data |
| Using weak/soft references for cleanup | Non-deterministic GC timing | Explicit removal/retire/close |
| Closing under global lock | Deadlocks and cache contention | State transitions under lock, close outside lock |
| Unbounded cleanup queue | Native resources awaiting close pile up | Bounded executor and rejection policy |
| Multiple callbacks closing together | Double close and invalid state | Atomic/synchronized close-once |

## 32. Design Workflow for Closeable-Resource Caches

1. **Identify resources:** which objects hold sockets, file descriptors, threads, native memory, or sessions?
2. **Identify ownership:** does the cache have authority to create and close the resource, or only hold a reference?
3. **Check shareability:** is the resource thread-safe and safe for concurrent use?
4. **Choose values:** cache long-lived resources, factories/clients, or immutable data?
5. **Define leases:** how do borrowers acquire, use, and release leases?
6. **Define retire paths:** eviction, expiration, invalidation, replacement, refresh, and shutdown.
7. **Synchronize races:** acquire/retire, publish/replace, and close-once.
8. **Define cleanup policy:** synchronous/asynchronous, retries, and close failures.
9. **Budget capacity:** entry count, connections, threads, native bytes, and replica counts.
10. **Instrument and test:** lease age, retire-to-close, cleanup failures, and all races.

## 33. Review Checklist

- [ ] Determined whether the cache owns the resource or holds a non-owning reference.
- [ ] Selected values suited for sharing and long retention.
- [ ] Never caching streams, `ResultSet`s, or per-request connection leases.
- [ ] Resources are thread-safe or paired with appropriate exclusive-borrower mechanisms.
- [ ] Callers borrow resources via leases and close leases on every path.
- [ ] Eviction/expiration/invalidation/replacement/refresh all invoke retire.
- [ ] Resources close only after the last borrower finishes.
- [ ] Acquire and retire are synchronized to prevent races.
- [ ] Unpublished resource candidates are still cleaned up.
- [ ] `close` is called exactly once and cleanup errors are observable.
- [ ] `close` never executes under a global cache lock.
- [ ] Cleanup executors have bounded queues and rejection policies.
- [ ] Shutdown halts new acquisitions, retires entries, and waits within a grace period.
- [ ] Cache weights account for sockets, threads, FDs, and native memory, not just heap.
- [ ] Metrics cover lease age, retired entries, close failures, and cleanup latency.

A cache holding closeable resources must manage both entries and borrowers. Eviction only retires the value and blocks new acquisitions; actual closing occurs after all active leases are returned. Explicitly define whether the cache holds ownership, use leases instead of raw references, route all eviction paths through a single cleanup pipeline, and observe retire-to-close latency. This ensures caches neither leak resources indefinitely nor close sockets, channels, or native memory while callers are still using them.
