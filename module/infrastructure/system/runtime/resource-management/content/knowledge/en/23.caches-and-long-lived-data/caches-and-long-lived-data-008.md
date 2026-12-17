# Eviction Listener Lifecycle and Asynchronous Cleanup Handling

Caches often retain data longer than a single call to reduce latency and avoid recomputation or reloading. When a cache removes an entry, the application may need to clean up resources attached to the value, such as temporary files, native contexts, buffers, subscriptions, or handles. An eviction listener is the notification hook for removal, yet the callback does not automatically solve ownership, when resources can safely close, or retries when cleanup fails.

It is necessary to distinguish removal from eviction, understand why an entry was removed, and determine who owns the value after it leaves the cache. For immutable data, removal usually only drops references or updates metrics. For closeable/releasable resources, you must ensure they are never closed while another reader still uses them. If cleanup is time-consuming, offload it to a bounded asynchronous worker with full handling for full queues, errors, retries, and shutdown.

## 1. Removal and Eviction Are Not Identical

Removal is any event where an entry leaves the cache for any reason. Eviction typically refers specifically to the cache automatically removing entries to enforce policies like maximum size, maximum weight, or expiration.

Common removal causes:

| Cause | Situation | Cleanup implication |
| --- | --- | --- |
| Explicit invalidation | Application calls invalidate/remove/clear | Entry deleted on demand |
| Replacement | Same key written with a new value | Old value leaves cache; new value might share the resource |
| Size/weight eviction | Cache exceeds capacity | Cache removes entries per policy |
| Expiration | Entry exceeds TTL or idle duration | Entry is no longer considered valid |
| Collection | Weak key/value reclaimed by GC | Reference to value may already be gone for cleanup |
| Refresh/reload | New value replaces old value | Must distinguish versions and active readers of old value |

Exact cause names and semantics depend on the library. Caffeine defines `RemovalCause` such as `EXPLICIT`, `REPLACED`, `COLLECTED`, `EXPIRED`, and `SIZE`. Other caches may use different names or notification timing.

In Caffeine, `RemovalCause.wasEvicted()` distinguishes policy eviction from explicit removal or replacement. It can be used for eviction metrics while preserving detailed causes to track whether entries left due to size, expiration, or collection.

### 1.1. Removal listeners are broader than eviction listeners

A removal listener is typically invoked for multiple removal types, including explicit invalidation and replacement. An eviction listener, if provided by the library, may report only entries removed by eviction policies.

If the goal is cleaning up every value leaving the cache, listening only to eviction events can miss replacements or explicit removals. If the goal is measuring capacity/expiration evictions, filter causes accordingly.

### 1.2. Cause explains why an entry left the cache, not a command to close a resource

An entry removed with `EXPLICIT` does not prove no other component still uses the resource. Nor does `REPLACED` guarantee the old and new values own two separate resources.

Listeners only provide cache event notifications. Decisions to close, release, or retire must follow the application's ownership contract.

## 2. Lifecycle of an Entry and Cleanup

A typical lifecycle:

~~~text
Create/load value
      |
      v
Put into cache
      |
      v
Entry resident and available to readers
      |
      +---- read / borrow / lease
      |
      v
Removal event
      |
      v
Listener receives key, old value, cause
      |
      v
Transfer cleanup ownership
      |
      v
Bounded cleanup queue
      |
      v
Worker closes/releases resource
      |
      +---- success ----> record completion
      |
      +---- transient failure ---> retry with backoff
      |
      +---- permanent failure ---> dead-letter / alert
~~~

Steps can run across multiple threads and do not necessarily finish together. An entry may already have left the cache while readers retain references to the value. Listeners may run synchronously or asynchronously depending on the library. Cleanup workers may run after a new value has already been placed under the same key.

Therefore, separate three milestones:
- Entry is no longer returned by cache lookups.
- Existing borrowers are no longer using the value.
- Physical resource has been successfully closed/released.

Only the final milestone confirms cleanup completion.

## 3. Determine Whether the Cache Truly Owns the Value

Before cleaning up values on removal, verify ownership.

### 3.1. Caches storing plain data

If values are immutable DTOs, metadata, computed results, or data copies, removal usually needs no `close`. GC reclaims objects when no other references remain.

Examples:
- Immutable user profile caches.
- Parsed result caches.
- Configuration snapshot caches.
- Response metadata caches.
- Computed value caches.

For these values, listeners might update metrics, audits, or downstream invalidations. Do not spin up cleanup workers merely to do GC's job.

### 3.2. Caches holding resources with separate lifecycles

If values hold off-heap resources or explicit close/release handles, cleanup may be required:
- File handles or temporary files.
- Native library contexts.
- Direct buffers with dedicated ownership.
- Subscriptions or listeners registered with external systems.
- Clients/sessions holding background resources.
- Resources allocated from another pool.
- GPU/device handles.

When putting a value into the cache, ownership must transfer to the cache or a lifecycle-managing registry. On removal, ownership transfers to the cleanup subsystem.

### 3.3. Do not close resources while callers still hold active references

Cache removal only drops an entry from the map; it has no automatic knowledge of callers that retrieved the value earlier. If a reader is actively using the resource, a listener calling `close` immediately will break the reader.

Three design directions:
1. Cache immutable data only; never cache closeable resources.
2. Readers acquire a lease/reference-counted handle; eviction marks the resource retired and closes only when the last lease is released.
3. Resources are managed by an independent owner; the cache stores only IDs or non-owning handles.

The first approach is simplest whenever business logic allows.

## 4. Leases and Retirement for Borrowed Resources

If a cache holds resources that can be used concurrently, separate eviction from destruction. When an entry is removed, the resource stops accepting new borrowers while existing borrowers finish cleanly.

Model:

~~~text
ACTIVE
  | acquire lease
  v
ACTIVE + borrower count
  |
  | eviction / invalidate
  v
RETIRED (no new lease)
  |
  | last borrower releases
  v
CLOSE RESOURCE
~~~

A wrapper can track:
- Retired flag.
- Active lease count.
- Whether `close` has started.
- Whether the resource closed successfully.

On eviction, call `retire`. When a borrower releases its lease, decrement active count. If retired and count reaches 0, transfer ownership to the cleanup worker to close.

### 4.1. Do not use Java reachability instead of leases

An object remaining reachable does not indicate whether a caller is still actively using it. GC reachability and logical borrower counts are two distinct concepts.

Use explicit leases rather than guessing via variable scope or `WeakReference`. Every lease must have a single release point and should close idempotently to avoid double decrementing.

### 4.2. Close outside locks

Never perform slow I/O or closing inside a synchronized block managing lease counts. Under the lock, only update state and decide whether to schedule cleanup; execute `close` after releasing the lock.

If `close` runs inside the lock, one slow resource can block other acquires/releases and turn cleanup into cache-wide contention.

### 4.3. Replacement with identical object identity

A dangerous edge case is putting the exact same resource object under the same key again. The listener can receive a `REPLACED` notification for the old value, yet the new value points to the same object. If the listener closes the old value immediately, the new entry breaks too.

Options:
- Never replace an entry with the same resource identity.
- Compare generation/version and close only when ownership genuinely transfers.
- Wrap each ownership generation in a distinct entry wrapper.
- Use a reference-counted resource registry managing multiple cache keys/owners.

Do not inspect only the key; identify which resource instance and owner generation is being retired.

## 5. Event Payloads and Potentially Null Values

Removal listeners usually receive key, old value, and cause. In caches supporting weak keys/weak values, the garbage collector can reclaim a key or value before the listener executes. Some libraries therefore pass `null` for the collected portion.

If a resource requires deterministic closing, never use weak values as the primary lifecycle mechanism. Once GC collects the value, the listener no longer has an object to close. Weak references suit regenerable data caches, not native/file resources requiring mandatory cleanup.

Always check for `null` per the library contract and never assume listeners always receive non-null keys/values.

## 6. Listener Invocation Timing Depends on the Library

No single rule governs every cache library.

### 6.1. Caffeine

Caffeine provides `RemovalListener` to notify when entries are removed. `RemovalCause` distinguishes explicit, replacement, collected, expired, and size evictions. Caffeine supports configuring an executor for async operations and removal notifications; check the default executor and execution details for the exact version in use.

Caffeine also offers an eviction listener API when caring strictly about evictions. Read the contract for your version to see which callbacks are synchronous, which are asynchronous, and which threads can invoke listeners.

Example configuring a removal listener:

~~~java
Cache<String, CachedResource> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .executor(notificationExecutor)
        .removalListener((String key,
                          CachedResource value,
                          RemovalCause cause) -> {
            if (value == null) {
                recordCollectedRemoval(key, cause);
                return;
            }
            cleanupDispatcher.enqueue(key, value, cause);
        })
        .build();
~~~

This example illustrates forwarding events to a cleanup dispatcher. `notificationExecutor` must have a clear lifecycle and must not be shut down while the cache can still emit notifications. `cleanupDispatcher` must have a full-queue policy and must never silently drop tasks.

### 6.2. Guava Cache

Guava provides `RemovalListener` and `RemovalNotification`. Notifications can run during cache maintenance paths, so heavy listeners can slow down cache operations triggering maintenance.

Guava includes `RemovalListeners.asynchronous(listener, executor)` to offload callbacks onto an executor. That executor and queue still require proper capacity, rejection policies, and shutdown lifecycles.

Example:

~~~java
RemovalListener<String, CachedValue> listener = notification ->
        cleanupDispatcher.enqueue(
                notification.getKey(),
                notification.getValue(),
                notification.getCause());

RemovalListener<String, CachedValue> asynchronous =
        RemovalListeners.asynchronous(listener, notificationExecutor);
~~~

This wrapper executes callbacks on an executor; it does not provide durable delivery, retries, or resource ownership leases by itself.

Do not assume Guava listener timing matches Caffeine. Verify your exact version and test callbacks under realistic workloads.

### 6.3. Custom caches or framework wrappers

A wrapper might:
- Invoke listeners inline on put/remove threads.
- Batch notifications and dispatch during maintenance.
- Submit events via an executor.
- Dispatch events in batches.
- Emit only eviction causes, omitting explicit removals.
- Offer no callback ordering guarantees.

Write a thin adapter around the API to normalize internal semantics, while preserving cause and event ID/version for debugging. Do not hide important differences between synchronous and asynchronous notifications.

## 7. Listeners Must Be Short and Concurrency-Safe

Listeners may execute on threads performing cache operations, maintenance threads, or library-managed executors. If a callback closes sockets, deletes files, calls remote APIs, or awaits Futures, it can stall critical threads.

Listeners should:
1. Validate the event and ownership.
2. Create a small cleanup task.
3. Hand off the task to a dispatcher/queue.
4. Record minimal metrics.
5. Return quickly.

Listeners must be thread-safe if the library can invoke them concurrently. Do not use unsynchronized mutable maps/lists inside callbacks. Never assume events arrive in per-key order under asynchronous callbacks.

Notifications are not durable transactions bound to put/remove operations. If the process stops before callbacks finish, in-memory listeners do not guarantee external cleanup runs. Nor do listener exceptions roll back entry removal; library handling of listener exceptions varies by implementation.

If cleanup is an obligation that cannot be lost, persist cleanup intent durably or run independent reconciliation.

### 7.1. Do not call back into the cache in ways causing recursion

A listener calling `cache.invalidate` or putting back the same key can trigger nested removal event chains or hard-to-control recursion. Avoid mutating the same cache from inside its listener unless API semantics explicitly support it.

If metadata needs updating, use a separate registry or event processor with idempotency that does not mutate the cache during callbacks.

### 7.2. Do not block event loops

If a cache is accessed from Netty event loops or request threads, a synchronous listener calling `resource.close` can block the event loop. A single `close` can wait on network, filesystem, or native calls.

Offload cleanup to dedicated workers with bounded queues. Never use `CallerRunsPolicy` unconditionally, because when the worker pool fills up, cleanup executes directly on the cache/event-loop thread.

## 8. Designing an Asynchronous Cleanup Dispatcher

A cleanup dispatcher can include:
- The cache library's notification executor.
- A bounded queue holding `CleanupTask` items.
- A dedicated cleanup worker pool.
- A retry scheduler.
- A durable pending store or dead-letter store.
- Metrics and alerts.

~~~text
Cache removal
     |
     v
Removal listener
     |
     v
CleanupTask (resource ID, key, cause, generation)
     |
     v
Bounded queue
     |
     +---- accepted ----> cleanup worker
     |
     +---- full/rejected ---> durable pending / overflow path
                                   |
                                   v
                             retry worker
~~~

Tasks should carry enough information for independent cleanup while avoiding capturing large unnecessary object graphs. If the resource object itself is needed for closing, hold the reference intentionally and count it toward the pending memory budget.

### 8.1. Bounded queues

Unbounded queues merely move leaks from the cache into the cleanup subsystem. If eviction rate exceeds cleanup rate, pending tasks and old resources accumulate.

Bound:
- Pending cleanup task count.
- Total bytes or estimated footprint of pending resources.
- Concurrent worker count.
- Maximum duration of a single cleanup operation.
- Retry counts and task retention windows.

If the queue approaches capacity, throttle admission/resource creation, scale cleanup capacity within downstream limits, or persist tasks to a durable store.

### 8.2. Handling full queues and executor rejections

Do not use `DiscardPolicy` or `DiscardOldestPolicy` for cleanup tasks, as that drops resource-release obligations.

Options:
- Write cleanup intent to a durable outbox/journal.
- Route to a bounded overflow queue and alert.
- Retry enqueuing via a bounded scheduler.
- Perform synchronous cleanup only when the operation is proven fast, safe, and not running on critical event loops/locks.
- Reject creating new resources when cleanup backlog exceeds thresholds.

`CallerRunsPolicy` can cause listeners to execute cleanup on cache operation threads; use only when that latency and thread context are explicitly accepted.

### 8.3. Durable cleanup records

If resources live outside the process or cleanup obligations cannot be lost on restart, an in-memory queue is insufficient. Persist cleanup intent with:
- Stable resource ID.
- Resource generation/version.
- Resource type and endpoint/namespace.
- Removal cause.
- Timestamp and attempt count.
- Status (`pending`/`running`/`completed`/`dead-letter`).

Workers read records, execute idempotent cleanup, and mark them completed. Never store raw secrets or credentials in records; use references to a secret manager.

A durable record cannot preserve a Java object or native pointer across a process restart. It can recover cleanup only if it contains a locator/generation sufficient for a worker to look up the resource in the target system or reopen a handle. For local resources existing solely in the process address space, durable records cannot invoke `close` on lost objects; process exit typically lets the OS reclaim memory, whereas external cleanup requires dedicated locators and protocols.

### 8.4. Backpressure when cleanup falls behind

Compare removal rate against cleanup completion rate. If pending items grow continuously:
- Slow down resource creation/cache admission.
- Lower producer concurrency limits.
- Add cleanup workers only if downstream systems tolerate the concurrency.
- Switch cleanup to batch APIs if supported.
- Alert when resources are retained too long.
- Enforce a hard cap on newly created resources.

Do not scale workers indefinitely: cleanup can overload filesystems, databases, remote services, or native runtimes.

## 9. Cleanup Must Be Idempotent

Cleanup may be retried after timeouts or process restarts. A close/delete command may succeed at the target system while its acknowledgement is lost. Retrying then encounters an already-missing resource.

Design cleanup idempotently:
- Delete files using delete-if-exists if semantics match.
- Close handles multiple times only when the API allows it or the wrapper guards it.
- Use resource ID + generation to avoid deleting a newer resource with the same name.
- Record completion status by idempotency key.
- Distinguish already-closed from genuine errors.
- Never retry permanent errors indefinitely.

An in-process `AtomicBoolean` only prevents double cleanup inside that same wrapper; it does not replace idempotency when tasks are persisted durably and re-run after restart.

### 9.1. Resource names can be reused

Suppose cache key A once pointed to file path `/tmp/A`, and later a new file is created at the same path. A delayed cleanup task could mistakenly delete the new file.

Use unique resource IDs or generation tokens, not reusable keys/paths alone. Verify generation before deleting during cleanup.

### 9.2. Dependency-ordered cleanup

One resource may depend on another:
- Subscriptions must cancel before closing the connection.
- Buffers must no longer be used by I/O before recycling.
- Temp files delete only after channels close.
- Child native objects must close before parent contexts.

Cleanup tasks must respect dependency order. If multiple cleanup tasks touch one graph, use an aggregate owner or coordinator to prevent closing parents prematurely.

## 10. Exception Handling and Retries

Cleanup exceptions must not mask original business errors or silently kill listeners without observability.

Classify errors:
- Transient: temporary timeouts, remote unavailable, file busy—retryable.
- Already completed: resource already closed/deleted—treat as success if contract allows.
- Permanent: invalid resource ID, unrecoverable permission denied, incompatible state.
- Unknown: retain task and alert rather than dropping.

Retries need backoff and jitter, attempt limits, total time bounds, and queue size limits. Once retries are exhausted:
- Move to dead-letter.
- Record resource ID and cause.
- Alert owners.
- Keep state for operator intervention.
- Never falsely mark as completed.

### 10.1. Do not blindly retry `close` on every exception

A `close` API may be non-idempotent; a second call might throw or trigger unintended side effects. Cleanup wrappers must understand resource state and exception types. For local resources, mark `close-started` so only one worker runs; for remote resources, use idempotency tokens.

### 10.2. Timeouts for cleanup

Cleanup workers also need timeouts. A native `close` or remote delete can block indefinitely and tie up a worker. Set deadlines per operation and across total retries. If an API lacks real cancellation, isolate operations in a bounded executor and flag stuck state; do not assume thread interruption always stops native calls.

## 11. Replacement, Refresh, and Versioning

Caches often replace values for the same key:
- Config reloads.
- Post-TTL refreshes.
- Recomputing when sources change.
- New puts overwriting old values.

The listener for an old value may run after the new value is already in use. If cleanup keys solely on the cache key, it can mistakenly delete or close the new resource.

Every entry/resource should carry a generation:
~~~text
key = customer:42
generation = 17 -> old resource
generation = 18 -> new resource
~~~

A cleanup task for generation 17 must only close the generation 17 resource. Never look up the current resource by key alone and close it.

### 11.1. Refresh is not immediate eviction

Some caches support asynchronous refresh and may continue returning the old value while loading the new one. Only when refresh finishes is the old value replaced. Cleanup listeners must wait for the actual removal event and honor active reader leases on the old value.

Do not close the old value right when refresh begins if callers can still receive it.

### 11.2. TTL does not guarantee exact-timestamp callbacks

Many caches execute expiration during operations or scheduled maintenance. Entries past TTL may not be physically removed immediately. If a resource requires cleanup by a strict deadline, do not rely solely on lazy expiration; use a dedicated scheduler or lifecycle registry while still maintaining idempotency.

## 12. Weak/Soft References and Resource Cleanup

Weak/soft values are useful when the cache is purely an optimization and values can be regenerated. However, if values require closing, releasing, or deleting external resources, weak/soft references can lose the object before listeners can invoke cleanup.

For resources with native handles, files, subscriptions, or remote allocations:
- Use strong references until cleanup is scheduled.
- Use explicit invalidation/expiration and an ownership registry.
- Never use GC as the sole trigger for `close`.
- If `Cleaner`/`PhantomReference` is mandatory, treat it as a safety net, not the primary lifecycle.

GC timing is non-deterministic; a process can exit before cleanup hooks execute. Critical resources require deterministic cleanup and durable recovery.

## 13. Cache Values Shared Across Multiple Keys

The same object may be stored under multiple keys or referenced by multiple caches. If each removal listener closes the value, the first removal breaks remaining entries.

Approaches:
- Never store the same closeable object in multiple entries.
- Use a resource registry with reference counts/owner tokens.
- Cache IDs, each pointing to a registry-owned resource.
- Use immutable shared data needing no `close`.
- Decouple ownership from cache entries.

With a registry, each entry acquires an owner token and removal releases that token. The resource closes only when the registry holds zero owners and zero active leases.

## 14. Caffeine Example: Forwarding Notifications to a Cleanup Dispatcher

The following example illustrates a short listener that checks for null and hands off tasks to a dispatcher:

~~~java
Cache<String, ManagedResource> cache = Caffeine.newBuilder()
        .maximumSize(5_000)
        .executor(notificationExecutor)
        .removalListener((String key,
                          ManagedResource value,
                          RemovalCause cause) -> {
            if (value == null) {
                metrics.recordCollectedRemoval(cause);
                return;
            }

            CleanupTask task = new CleanupTask(
                    value.resourceId(),
                    value.generation(),
                    key,
                    cause);

            cleanupDispatcher.enqueue(task, value);
        })
        .build();
~~~

This example assumes:
- `notificationExecutor` is configured and kept alive as long as the cache operates.
- `cleanupDispatcher` has its own bounded queue, overflow policy, and worker lifecycle.
- `ManagedResource` is owned by the cache or has an ownership-defining registry.
- `CleanupTask` carries `generation` to avoid deleting newer resources.
- The listener never calls `close` directly.

In some APIs/versions, callbacks can receive null keys or values when weak references are collected. If resources require mandatory cleanup, never configure weak values for those entries.

### 14.1. Listeners must not swallow enqueue failures

`enqueue` must return a status or throw an explicit exception. If the queue is full, the dispatcher must write to durable pending storage or route to a designed overflow path. Never catch and ignore `RejectedExecutionException`.

Conceptual policy example:

~~~java
void enqueue(CleanupTask task, ManagedResource resource) {
    if (queue.offer(new PendingCleanup(task, resource))) {
        metrics.queued();
        return;
    }

    durableCleanupStore.append(task);
    metrics.overflowed();
}
~~~

`durableCleanupStore.append` must have durable semantics and its failures must be observable. If both the queue and durable store fail, the system must report a critical operational error; it cannot claim cleanup was guaranteed.

## 15. Shutting Down Caches and Cleanup Workers

Shutdown must drain in order so removal notifications and cleanup tasks are not lost.

A general sequence:
1. Stop accepting new requests and stop putting/updating cache entries.
2. Stop producers creating new resources.
3. Invalidate entries requiring cleanup per policy.
4. Invoke maintenance/`cleanUp` if required by the library to process pending expirations/removals.
5. Wait for the notification executor to process all submitted callbacks.
6. Wait for the cleanup queue to drain within a deadline.
7. Shut down cleanup workers after notification sources have stopped.
8. Persist remaining pending tasks to the durable store.
9. Close the resource registry and dependencies in order.
10. Record metrics and log any remaining cleanup failures.

Do not shut down `notificationExecutor` before the cache finishes emitting callbacks. If cleanup workers stop before `notificationExecutor`, late callbacks may try to enqueue into closed workers.

### 15.1. `invalidateAll` does not mean cleanup is finished

`invalidateAll` removes entries from the cache per API, yet notifications may run synchronously, deferred, or asynchronously depending on the library. `cleanUp` may run maintenance without necessarily awaiting all listener-dispatched cleanup tasks.

Track executor and pending task counts separately. Signal shutdown completion only when:
- The cache holds no remaining entries needing processing.
- Notification callbacks have finished.
- The cleanup queue has drained or remaining tasks are persisted.
- Resource owners have closed per contract.

### 15.2. Shutdown deadlines

Never wait indefinitely for cleanup. Set an overall deadline:
- Wait for graceful drain for a bounded interval.
- On timeout, persist remaining pending tasks.
- Never delete incomplete durable records.
- Let a janitor/worker on next startup continue.
- Alert if local resources exist that cannot survive process exit.

For local resources like direct buffers or native handles, process exit lets the OS reclaim the address space, while external resources such as subscriptions, remote leases, or temporary files can outlive the process. Have separate recovery strategies for each category.

## 16. Metrics and Alerting

| Metric | Meaning | Alert when |
| --- | --- | --- |
| `cache_removal_total{cause}` | Removals by cause | Sudden spikes |
| `cache_eviction_total` | Policy evictions | Rising capacity/TTL pressure |
| `cleanup_enqueued_total` | Enqueued cleanup tasks | Lagging vs. completion rate |
| `cleanup_pending` | Tasks currently waiting | Sustained growth |
| `cleanup_pending_bytes` | Estimated footprint of waiting resources | Exceeding memory budget |
| `cleanup_duration` | Cleanup execution time | Rising p95/p99 |
| `cleanup_failure_total` | Failed cleanups | Rising or permanent failures |
| `cleanup_retry_total` | Retry attempts | Retry storms |
| `cleanup_dead_letter` | Unrecoverable tasks | Any critical task |
| `cleanup_queue_rejected` | Full queue/rejections | Sustained non-zero |
| `retired_resource_count` | Resources waiting on borrowers | Not decreasing |
| `active_lease_count` | Borrowers actively using resources | Leases held too long |
| `oldest_pending_cleanup_age` | Age of oldest pending task | Exceeding SLA |
| `resource_close_duration` | Actual close duration | Stuck closes |
| `cache_entry_weight` | Total weight in cache | Near maximum weight |

Include removal cause, cache name, resource type, and generation in metrics/logs. Avoid high-cardinality or sensitive keys as metric labels; put details in controlled structured logs.

### 16.1. Comparing removal rate vs. cleanup rate

If removal rate exceeds cleanup completion rate over a sustained window, the pending backlog grows. You can estimate:

~~~text
backlog_growth = removal_rate - cleanup_completion_rate
~~~

If backlog grows, inspect queue depth, worker saturation, cleanup duration, and dependency latency. Add workers only if target resources tolerate higher concurrency.

### 16.2. Tracking resources still alive after eviction

An entry may already be evicted while the resource still exists because:
- Reader leases are not yet released.
- Cleanup tasks are pending.
- Cleanup is retrying.
- Listener notifications are delayed.
- Durable records await a janitor.

Track age from removal to cleanup completion to observe actual resource retention.

## 17. Testing Eviction Listeners and Cleanup

Tests must cover multiple causes and races:

| Test case | What to verify |
| --- | --- |
| Explicit invalidate | Listener receives right cause and schedules cleanup |
| Replacement | Old value cleaned up, new value still usable |
| Size/weight eviction | Cleanup does not block cache operations |
| Expiration | Expired entries handled per maintenance semantics |
| Weak value collected | Null handled properly; do not expect closing already-lost resources |
| Concurrent listeners | Dispatcher and metrics are thread-safe |
| Cleanup exception | Retries or dead-letters per policy |
| Queue full | Tasks are not dropped |
| Same resource identity | Does not close resource still used by new entry |
| Active borrower | Eviction retires; closes after last lease |
| Shutdown | Notifications and cleanup queue drain/persist |
| Duplicate task | Idempotency prevents wrong close/delete |
| Resource generation reuse | Old cleanup does not touch new resource |

With Caffeine or Guava, use a controllable test executor to verify callback timing without relying on long sleeps. Run maintenance/`cleanUp` via API and await executor/task completion with latches or timed futures.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing removal with eviction | Misses replacements/explicit removals | Choose right listener and filter causes |
| Closing resources inline in listener | Blocks cache threads or event loops | Dispatch cleanup asynchronously |
| Assuming leaving cache means zero readers | Use-after-close | Leases/retirement or cache immutable data |
| Ignoring `REPLACED` with same object identity | Closes new resource still in use | Generation/registry ownership |
| Using weak values for native resources | Listener loses value before closing | Strong ownership and explicit lifecycles |
| Unbounded cleanup queue | Backlog retains resources and memory | Bounded queues and byte budgets |
| Using `DiscardPolicy` | Drops cleanup tasks | Durable overflow/retries |
| Uncontrolled `CallerRuns` | Cleanup runs on cache/event-loop threads | Dedicated workers and overflow paths |
| Non-thread-safe listener | Races in registries/counters | Synchronization or safe state machines |
| Infinite close retries | Retry storms and backlogs | Backoff, attempt caps, dead-letter |
| Shutting down workers too early | Late callbacks lost | Drain notifications before cleanup workers |
| Assuming `invalidateAll` means cleanup done | Resources still pending | Track callbacks and tasks separately |
| Using key alone to delete reusable resources | Old cleanup deletes new resource | Resource ID + generation |
| Relying on GC to close resources | Non-deterministic cleanup timing | Explicit ownership and durable cleanup |

## 19. Implementation Checklist

- [ ] Determined whether the listener needs all removals or only evictions.
- [ ] Classified removal causes: explicit, replaced, size, expired, collected.
- [ ] Verified whether the cache owns the resource or merely holds a reference.
- [ ] Never calls `close` while borrowers still hold leases.
- [ ] Uses retirement/reference counting for multi-borrower resources.
- [ ] Never stores the same closeable resource in multiple entries without a registry.
- [ ] Never uses weak/soft values for resources needing deterministic cleanup.
- [ ] Listener is thread-safe, short, and non-blocking on event loops/cache maintenance.
- [ ] Bounded queue limits tasks and pending bytes.
- [ ] Full-queue/rejection path has durable overflow or zero-loss policy.
- [ ] Cleanup is idempotent by resource ID/generation.
- [ ] Retries have backoff, deadlines, and dead-letter handling.
- [ ] Closing occurs outside locks and only after the last borrower finishes.
- [ ] Removal rate, cleanup rate, queue age, and close duration are monitored.
- [ ] Shutdown follows order: cache notifications -> cleanup workers -> dependencies.
- [ ] Remaining pending tasks are persisted before process exit.
- [ ] Tested replacements, expirations, full queues, concurrent readers, and shutdown.

An eviction listener is a signal that a cache entry has left the cache; it does not by itself prove the resource has zero users or has been freed. A safe design establishes ownership on put, classifies removal causes, retires resources when borrowers exist, offloads cleanup to bounded workers, and ensures tasks are never lost when queues fill or processes shut down. When cleanup is idempotent, backed by retries/dead-lettering, and instrumented from removal to completion, caches can retain long-lived data without turning eviction into leaks, use-after-close bugs, or unbounded backlogs.
