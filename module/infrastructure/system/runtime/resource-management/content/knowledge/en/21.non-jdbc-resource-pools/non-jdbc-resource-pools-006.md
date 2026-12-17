# Evicting Broken Resources and Bounded Replenishment

A non-JDBC resource pool may manage HTTP connections, sockets, channels, client sessions, buffers, workers, or other expensive handles. Pools enable resource reuse and cap allocations. However, resources can become invalid after creation: the peer closes the socket, the server resets the connection, a TLS session expires, a channel faults, a buffer is corrupted, or the backend stops responding.

When a borrower detects an error, the pool must stop issuing that resource on subsequent borrows, evict or quarantine it, and replenish a replacement resource if capacity permits. Without eviction, failures repeat across many requests. Without bounded recreation, a backend outage can cause every instance to retry at once, triggering connection storms, thread storms, and heavy CPU/memory/network pressure.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: learners manage application runtime resources including CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Learners control allocation and reclamation lifecycles, set timeouts, limit load, monitor JVM/container metrics, and address bottlenecks or leaks. The focus here is keeping the pool consistent when resources break and restoring capacity within bounded budgets.

## 1. What is a non-JDBC resource pool?

A resource pool manages a set of reusable resources. A borrower receives a lease/handle to use a resource for a period, then returns the lease so the pool can decide whether to reuse or discard the resource.

Examples:

| Pool | Physical resource | Common failure signals |
|---|---|---|
| HTTP connection pool | TCP/TLS connection and protocol state | Peer reset, stale keep-alive, TLS/socket error |
| Socket/channel pool | Connected socket or channel | Unexpected EOF, broken pipe, I/O exception |
| Messaging client pool | Session/channel/producer | Broker disconnect, channel closed, protocol error |
| Buffer pool | Heap/direct buffer | Corruption, invalid state, wrong reference count |
| Worker pool | Worker/process or execution slot | Dead worker, stuck worker, missing heartbeat |
| SDK client pool | Client/session with internal state | Expired credentials/session, transport error |

Not every resource can be reused after the same kind of check. A buffer can be reset and returned to the pool; a socket may need a protocol probe; a hung worker may have to be terminated and respawned. The pool must define a tailored contract for each resource type.

## 2. Distinguishing lease, resource, and pool

Three lifecycles must be kept separate:

- **Pool:** the component owning capacity, creating resources, issuing leases, evicting, and shutting down.
- **Resource:** the physical socket/channel/buffer/worker managed by the pool.
- **Lease/borrow handle:** the right to use a resource for a single borrow turn.

When a borrower calls `close()` on a lease, that usually means returning the resource to the pool. The pool may reset it and move it back to idle, or evict it if already marked broken. Never let borrowers directly close shared physical resources while the pool still manages them.

A resource must never be issued to a new borrower once marked broken. If a borrower encounters an error during use, it must notify the pool via the corresponding invalidate/discard API and close the lease exactly once.

### 2.1. Resource state machine

~~~text
             create success
  CREATING --------------------> IDLE
                                  |
                                  | acquire
                                  v
                               IN_USE
                                  |
                   +--------------+--------------+
                   |                             |
                release                       mark broken
                   |                             |
                   v                             v
              VALIDATING                     EVICTING
                /     \                          |
             valid   invalid                     | close/dispose
               |        |                        v
               v        +--------------------> DISPOSED
              IDLE
~~~

The state machine needs extra states such as `CLOSING` or `CREATE_FAILED` depending on implementation. The core requirement is that each resource has a single transition owner at any instant; it cannot be simultaneously issued to a new borrower and undergoing eviction.

## 3. Identifying broken resources

Not every exception means the physical resource is broken. An HTTP 404, validation error, or business exception does not necessarily break the underlying socket. Conversely, EOF, connection reset, or a protocol decoder error can make the resource unsafe to reuse.

Classify errors according to the library's contract:

| Error category | Examples | Typically appropriate action |
|---|---|---|
| Business/request error | HTTP 400/404, invalid input | Keep resource if transport remains valid |
| Transient operation error | Request timeout, retryable server response | Decide per protocol; may keep or evict |
| Transport error | Connection reset, broken pipe, unexpected EOF | Mark connection broken and evict |
| Protocol/state error | Corrupt frame, unexpected protocol state | Evict because state may be desynchronized |
| Local resource error | Closed channel, invalid buffer state | Check ownership; evict or quarantine |
| Authentication/configuration error | Invalid credentials, bad endpoint | Do not repeatedly recreate resources with the same bad config |

Do not classify solely by exception message strings. Inspect exception types, cause chains, protocol statuses, and API health signals. A timeout might simply reflect a slow server while the connection stays healthy; some client libraries require closing the connection after a timeout because the response stream is no longer synchronized. Follow the exact contract.

### 3.1. Health checks are not always free

Probing before every borrow adds network round trips and increases latency. Some sockets only reveal failures during real I/O; a TCP connect probe does not prove the peer application is ready to handle protocol requests.

Choose appropriate validation:

- Validate when a resource has been idle too long or before reuse per policy.
- Use protocol-level ping/health requests if the backend supports them.
- Rely on passive errors from the most recent usage when the contract is trustworthy.
- Set short, bounded validation timeouts.
- Avoid validating the entire idle pool simultaneously after a network blip.

## 4. Stop issuing broken resources before disposing

When a broken resource is detected:

1. Mark the resource `BROKEN`/`EVICTING` in the state machine.
2. Prevent new acquires from receiving this resource.
3. If a borrower still holds it, wait for the lease to end or abort via supported APIs.
4. Dispose of the physical resource exactly once.
5. Free bookkeeping, buffers, and file descriptors.
6. Record the lost capacity and schedule replacement if the pool still has budget.

Never call `dispose` directly on a resource while another borrower is still using it. If the pool allows sharing a single physical connection across multiple logical requests, use protocol/reference counting to know when zero borrowers remain. For exclusive lease resources, the holding borrower is responsible for reporting brokenness and returning the lease; the pool disposes of it once usage rights end.

### 4.1. Invalidation differs from normal release

The API should make intent explicit:

- `release(lease)`: return the resource to the pool; the pool may validate/reset it.
- `invalidate(lease, cause)`: the resource must not be reused; the pool evicts it.
- `abort(lease)`: request emergency termination per the resource's semantics.

Do not assume `close()` on a lease implies invalidation. Many pools treat `close` as a normal release. If the resource is broken, the borrower must call invalidate/discard or set a broken flag so the pool does not return it to idle.

## 5. Disposing properly and exactly once

Disposal may include:

- Closing the socket/channel/HTTP connection.
- Cancelling subscriptions or callbacks.
- Releasing direct buffers/reference-counted buffers.
- Stopping workers/processes and awaiting exit within a deadline.
- Removing registrations/listeners.
- Cancelling scheduled tasks and timeout handles.

Cleanup must be idempotent or guarded by state transitions so it never runs twice. Log disposal failures; never put a resource whose disposal failed back into idle.

Do not hold the pool management lock while calling `close()`/dispose if that operation can block or call back into the pool. Transition the resource to `EVICTING` under lock, detach it from allocation structures, and then dispose outside the lock. Afterward, update metrics and finalize the transition.

## 6. Bounded replacement of resources

When a resource is evicted, the pool may need to create a replacement to preserve capacity. However, replenishment must obey:

- `maxTotal`: total physical resources being created, idle, or in-use must not exceed the limit.
- `maxCreating`: bounded concurrent creation operations.
- `minIdle`: target idle resources to handle bursts; never an instruction to create infinitely when the backend is failing.
- `maxWaiters`: bounded waiting borrowers or admission control.
- `createTimeout`: maximum time allowed for one creation attempt.
- `retryBudget`: limit on retry attempts/time window.

A pool must not treat an `EVICTING` resource as usable. Yet when computing `maxTotal`, include `CREATING` and `IN_USE` resources; counting only `idle` lets multiple threads create resources beyond capacity simultaneously.

### 6.1. Reserve capacity before creating

Before scheduling creation, the pool must reserve a slot using an atomic counter or lock:

~~~text
if total + creating < maxTotal:
    reserve creating slot
    schedule create task
else:
    do not create
~~~

When creation succeeds:

1. Convert the `creating` slot into an `idle` resource.
2. If the pool shut down during creation, dispose of the new resource instead of adding it to the pool.
3. If capacity is no longer valid due to a race, dispose or retain according to the state machine.

When creation fails:

1. Release the `creating` slot.
2. Record the cause and metrics.
3. Apply the retry policy.
4. Never retry immediately in a tight loop.

## 7. Retrying with exponential backoff and jitter

If a backend is down, all instances may simultaneously attempt to recreate resources. Immediate retries spike connection attempts precisely when the backend is least able to cope.

Exponential backoff progressively widens the wait interval:

\[
d_n = \min(d_{max}, d_{base} \times 2^n)
\]

Add jitter so instances do not retry in lockstep:

\[
d_{actual} \sim U(0, d_n)
\]

Where `d_base` is the initial wait, `d_max` is the ceiling, and `n` is the retry attempt. Full jitter or equal jitter can be used depending on the library. The goal is spreading retries over time to avoid synchronized retry waves.

For example, base 200 ms, max 10 s: the first retry waits randomly between 0 and 200 ms; the next between 0 and 400 ms; subsequent retries double up to 10 s. Add a time-bounded retry budget so a prolonged backend outage does not keep retry schedules running forever.

### 7.1. Bounding creation concurrency and rate

Per-task backoff is insufficient if a pool has hundreds of resources needing replacement. Also add:

- A semaphore bounding concurrent creation tasks.
- A rate limiter capping new connections/sessions per second.
- A global budget shared across pools targeting the same backend.
- A circuit breaker pausing new attempts during persistent failures.
- Per-instance jitter.

Do not let every waiting borrower launch its own independent creation attempt. The pool should have a replenishment coordinator or single-flight mechanism so waiting borrowers coalesce onto a single capacity-restoration effort instead of duplicating creation work.

## 8. Circuit breakers and unhealthy backend states

When consecutive resource creations fail, the pool can temporarily trip a circuit breaker:

~~~text
CLOSED -- failure threshold --> OPEN
  ^                              |
  |                              | cooldown elapsed
  |                              v
  +------ success ----------- HALF_OPEN
                                 |
                                 +-- failure --> OPEN
~~~

- **CLOSED:** allows resource creation within rate/budget limits.
- **OPEN:** pauses new creations; borrowers fail fast or wait per policy.
- **HALF_OPEN:** permits a small number of probes to test whether the backend has recovered.

A circuit breaker needs a cooldown, low probe concurrency, and an explicit reset policy. Do not use a circuit breaker to mask permanent configuration bugs like bad credentials or invalid endpoints; those require alerts and config fixes rather than endless retries.

When the circuit is `OPEN`, the pool should still serve healthy idle/in-use resources. Never tear down all healthy resources just because one creation attempt failed, unless there is evidence that all existing sessions have become invalid.

## 9. Example: bounded replenishment coordinator

The snippet below illustrates bounding concurrent creations and applying backoff with jitter. It is not a complete pool; production implementations need a full state machine, shutdown handling, cancellation, global rate limits, and a shared scheduler.

~~~java
import java.time.Duration;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadLocalRandom;

final class Replenisher {
    private final Semaphore creationSlots;
    private final long baseDelayMillis;
    private final long maxDelayMillis;
    private final int maxAttempts;

    Replenisher(int maxConcurrentCreates,
                Duration baseDelay,
                Duration maxDelay,
                int maxAttempts) {
        if (maxConcurrentCreates <= 0 || maxAttempts <= 0 ||
                baseDelay.isNegative() || baseDelay.isZero() ||
                maxDelay.compareTo(baseDelay) < 0) {
            throw new IllegalArgumentException("Invalid replenishment limits");
        }
        long baseMillis = baseDelay.toMillis();
        long maxMillis = maxDelay.toMillis();
        if (baseMillis <= 0 || maxMillis <= 0) {
            throw new IllegalArgumentException("Delays must be at least one millisecond");
        }
        this.creationSlots = new Semaphore(maxConcurrentCreates);
        this.baseDelayMillis = baseMillis;
        this.maxDelayMillis = maxMillis;
        this.maxAttempts = maxAttempts;
    }

    boolean tryAcquireCreationSlot() {
        return creationSlots.tryAcquire();
    }

    void releaseCreationSlot() {
        creationSlots.release();
    }

    long delayMillis(int failedAttempt) {
        int exponent = Math.min(Math.max(failedAttempt, 0), 30);
        long ceiling;
        try {
            ceiling = Math.multiplyExact(baseDelayMillis, 1L << exponent);
        } catch (ArithmeticException overflow) {
            ceiling = maxDelayMillis;
        }
        ceiling = Math.min(ceiling, maxDelayMillis);
        if (ceiling == Long.MAX_VALUE) {
            return ThreadLocalRandom.current().nextLong() & Long.MAX_VALUE;
        }
        return ThreadLocalRandom.current().nextLong(ceiling + 1);
    }

    int maxAttempts() {
        return maxAttempts;
    }
}
~~~

The coordinator only grants creation slots; callers are responsible for releasing the slot in `finally` after creation succeeds or fails. `maxAttempts` must be enforced by the retry scheduler; never spin in an unbounded `while` loop. In production, guard against overflow on `ceiling + 1` for very large max delays, use appropriate monotonic clocks/durations, and never sleep directly on an event-loop thread.

Example invocation:

~~~java
if (!replenisher.tryAcquireCreationSlot()) {
    recordCreationDeferred();
    return;
}

Runnable creationTask = () -> {
    long retryDelayMillis = -1;
    try {
        createAndRegisterResource();
    } catch (Exception failure) {
        recordCreateFailure(failure);
        retryDelayMillis = replenisher.delayMillis(attempt);
    } finally {
        replenisher.releaseCreationSlot();
    }
    if (retryDelayMillis >= 0) {
        scheduleRetry(retryDelayMillis, attempt + 1);
    }
};

try {
    creationExecutor.execute(creationTask);
} catch (RejectedExecutionException rejected) {
    // Because the task never ran, finally inside creationTask will not execute.
    replenisher.releaseCreationSlot();
    recordCreationDeferred();
}
~~~

If `createAndRegisterResource()` creates a resource but the pool shuts down before registration, the newly created resource must be disposed. These cleanup paths are crucial so creation permits and physical resources never leak.

## 10. Do not let replacements exceed `maxTotal`

Suppose `maxTotal = 50`, with 40 resources `in-use`, 5 `idle`, and 5 `creating`. If the 5 idle resources are found broken and the pool starts creating 5 more without counting `creating` resources, total can exceed 50.

Capacity accounting must remain consistent:

\[
\text{totalTracked}
=
\text{creating}+\text{idle}+\text{inUse}+\text{evicting}
\]

Some pools subtract `evicting` from capacity after detaching the resource from the pool but before physical disposal completes. Whichever convention you adopt, apply it consistently during slot reservation and ensure actual sockets/processes never breach limits due to races.

When a backend is down, do not try to fill `minIdle` via infinite retries. `minIdle` is a target when the backend is healthy; replenishment must respect circuit state, retry budgets, and global capacity.

## 11. Validating when returning resources to the pool

A resource that was healthy on borrow can break before the borrower releases it. For example, the borrower hit a socket timeout, aborted a protocol frame midway, or left client state desynchronized.

On release:

1. Verify the borrower completed operations and is no longer using the resource.
2. Reset required state.
3. Validate per policy if the resource was idle long or shows error signals.
4. If reset/validation fails, evict.
5. If valid, return to idle and wake up a waiter.

Never run heavy validation under the pool lock. Set a validation timeout; if validation blocks, it can also shrink pool capacity. For resources with per-borrower state, reset must fully restore baseline state or create a fresh resource.

## 12. Borrower and pool coordination on errors

The borrower usually sees the failure first. The pool governs the physical lifecycle. The API should pass failure signals between them without letting borrowers directly mutate internal pool structures.

A sound contract:

- The borrower calls `invalidate(lease, cause)` when it knows the resource is no longer safe.
- The pool marks the lease/resource evicting and prevents re-issuance.
- The borrower stops using the resource after invalidation.
- The pool disposes of the resource and releases capacity accounting.
- The replenishment coordinator schedules a bounded replacement.

If the error belongs strictly to the operation rather than the transport/resource, the borrower should not invalidate. For instance, HTTP 400 does not break a TCP connection; a payload validation exception does not necessarily require evicting a client.

## 13. Shutdown during active replenishment

A pool can shut down while creation tasks are running or retries are scheduled. Define `CLOSING`/`CLOSED` states and rules:

1. Stop accepting new borrows.
2. Stop scheduling replacements/retries.
3. Cancel unstarted retry tasks.
4. Wait for running creation tasks within a deadline.
5. If creation finishes after the pool closed, dispose of the newly created resource instead of registering it.
6. Dispose idle resources and handle in-use leases according to shutdown policy.
7. Never allow scheduled tasks to keep opening sockets after shutdown.

Do not wait indefinitely on creation tasks stuck in DNS, TCP connect, or TLS handshakes. Set connect/handshake timeouts and a shutdown deadline. If a resource fails to dispose within the deadline, record pending cleanup and emit metrics.

## 14. Metrics to monitor

| Category | Metrics |
|---|---|
| Capacity | Total, idle, in-use, creating, evicting |
| Borrowing | Waiters, acquire latency, acquire timeouts |
| Health | Validation successes/failures, broken resource count |
| Eviction | Eviction count by cause, dispose failures, dispose duration |
| Replenishment | Create attempts, successes/failures, concurrent creates, deferred attempts |
| Retry | Attempt number, backoff delay, remaining retry budget |
| Backend | Connect latency, handshake latency, health/circuit state |
| Resource | Open sockets/FDs, direct memory/buffer bytes, worker count |
| Shutdown | Pending creates, active leases, resources left to dispose |

Metric labels should include pool name and stable error classes; avoid labels with dynamic endpoints, exception messages, resource IDs, or user IDs. Logs may carry masked/sampled resource identifiers for targeted investigation.

## 15. Procedure for handling a pool with high broken-resource rates

1. Identify which resource type and pool show elevated errors.
2. Classify whether errors are business, operational, transport, protocol, or configuration issues.
3. Check backend health, DNS, TLS, network, and server-side limits.
4. Verify broken resources are invalidated and never returned to idle.
5. Verify borrowers stop using resources before disposal.
6. Count total/creating/in-use/idle/evicting to verify capacity invariants.
7. Inspect creation concurrency, rate limits, and retry budgets.
8. Enable backoff+jitter and circuit breakers if failures repeat.
9. Retain healthy idle/in-use resources if they remain valid.
10. Check executor rejection and shutdown races so creation permits do not leak.
11. Monitor gradual pool recovery as the backend stabilizes.
12. Confirm acquisition latency, error rates, and resource counts return to baseline.

Do not wipe the entire pool simply because one resource broke. Never automatically raise `maxTotal` or retry rates while the backend is overloaded.

## 16. Common mistakes

1. **Returning broken resources to idle:** subsequent requests hit the exact same failure.
2. **Invalidating on every exception:** business errors cause needless pool churn.
3. **Disposing while another borrower still uses it:** causes use-after-close and races.
4. **Recreating replacements immediately:** multiple instances unleash a connection storm.
5. **Unbounded retries:** a backend outage triggers a CPU/thread/network storm.
6. **Backoff without jitter:** instances retry in synchronized waves.
7. **Unbounded concurrent creations:** multiple waiters create duplicate resources.
8. **Excluding `creating` resources from `maxTotal`:** pool breaches capacity bounds.
9. **Ignoring executor rejections:** creation permits leak.
10. **Failing to dispose resources created after shutdown:** sockets/handles leak.
11. **Heavy probes on every borrow:** adds latency and load to the backend.
12. **Holding locks during disposal:** slow closes stall the entire pool.
13. **Treating `minIdle` as a mandatory target during backend outages:** causes infinite retries.
14. **Ignoring dispose failures:** physical resources keep holding FDs/sockets.
15. **No circuit breaker:** keeps hammering a failing backend.

## 17. Safe eviction and replenishment checklist

- State machine separates idle, in-use, broken, evicting, and disposed.
- Borrowers have an explicit invalidate/discard API.
- Broken resources are never re-issued.
- Resources are disposed only after leases/borrowers stop using them, unless API supports abort.
- Disposal runs once and disposal failures are recorded.
- `maxTotal` accounts for creating resources and all pool-managed states.
- `maxCreating` and creation rates are bounded.
- Replacements have a retry budget, exponential backoff, and jitter.
- Circuit breakers have cooldowns and bounded half-open probes.
- Concurrent waiting borrowers coalesce via a replenishment coordinator/single-flight mechanism.
- Executor rejections and shutdown races release creation permits properly.
- Connect/validation timeouts and shutdown deadlines are configured.
- Pool metrics cover capacity, waiters, eviction, create failures, and retries.
- Load tests cover backend outages, network resets, stale resources, and recovery bursts.
- Verified that the pool recovers without exceeding `maxTotal` or causing storms.

Evicting broken resources and replenishing within bounds is a lifecycle and capacity-control problem. When broken resources are flagged before re-issuance, borrowers end leases cleanly, the pool disposes once, creation slots are reserved inside `maxTotal`, and retries are throttled with backoff, jitter, rate limits, and circuit breakers, the application can heal its pool without turning a backend outage into self-inflicted exhaustion of CPU, threads, sockets, or memory.
