# Idle Eviction, Max Lifetime, and Pool Maintenance Cycles

Non-JDBC resource pools hold expensive or scarce resources so multiple tasks can borrow, use, and return them. Examples include network connections, clients/sessions to external services, channels, SSH/SFTP sessions, native objects, allocated buffers, or worker threads. Pools reduce creation costs and cap concurrent resources, but must also evict resources that are old, no longer used, or no longer healthy.

Three mechanisms commonly appear in pools:

- **Idle eviction:** removing resources that have sat idle in the pool too long or exceed the allowed idle count.
- **Max lifetime:** capping a resource's total age since creation, even if it has been borrowed and returned many times.
- **Maintenance cycle:** periodic background work to inspect, evict, refresh, and replenish resources according to configuration.

These mechanisms solve different problems. Idle eviction controls idle resources and standby footprint; max lifetime prevents infinite reuse of a resource that servers, proxies, or the OS might reclaim; the maintenance cycle enforces policies without forcing callers to scan the entire pool on borrow. Designs must coordinate them with ownership, active leases, validation, capacity, and shutdown.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this lesson focuses on non-JDBC resource pools—managing idle resources, maximum lifetimes, maintenance cycles, avoiding closing borrowed resources, and tracking resource creation/closure costs in a JVM/container.

## Learning Objectives

After this lesson, learners can:

- Explain the resource lifecycle from creation, idle, borrow, and return to eviction.
- Distinguish idle timeout, max lifetime, validation interval, and keepalive.
- Choose hard idle eviction or soft eviction that preserves `minIdle`.
- Mark aged-out resources for safe closure upon return.
- Avoid races between borrowers and maintenance threads.
- Design maintenance cycles with bounded work, jitter, and error handling.
- Replenish resources to maintain `minIdle` without exceeding `maxTotal`.
- Handle close failures, validation failures, and replacement creation.
- Apply appropriate policies for network connections, clients, buffers, and workers.
- Manage scheduler and pool shutdown.
- Monitor idle count, active leases, evictions, lifetimes, and maintenance lag.

## 1. Resource lifecycle in a pool

A pool-managed resource typically moves through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Creating
    Creating --> Idle: creation succeeds
    Creating --> Closing: created but pool shut down
    Idle --> Borrowed: borrower receives lease
    Borrowed --> Idle: returned and still valid
    Borrowed --> RetireOnReturn: max lifetime expired / pool shutdown
    RetireOnReturn --> Closing: borrower returns lease
    Idle --> Evicting: idle timeout / max lifetime / unhealthy
    Evicting --> Closed: close completes
    Closing --> Closed
    Closed --> [*]
~~~

Pools must distinguish the physical resource from the lease held by a borrower. An entry may store:

- The actual resource.
- Creation timestamp.
- Most recent return-to-pool timestamp.
- Most recent validation timestamp.
- Current state.
- Retire-on-return flag.
- Owner/lease diagnostic info.

These timestamps are not interchangeable. A successful validation does not mean a borrower just used the resource; do not update the idle timestamp merely because maintenance pinged the resource.

### 1.1. Created once, used across multiple leases

A pool can pre-create `minIdle` resources at startup or create them on demand. When a borrower returns a lease, the resource returns to the idle queue if it is still healthy, within its age limit, and the pool has not exceeded `maxIdle`.

If the resource is no longer fit, the pool closes it and may create a replacement. Never reuse an object merely because `close` was not called; entry state must explicitly distinguish idle, borrowed, validating, evicting, and closed.

### 1.2. Not every resource belongs in a pool

Pooling is appropriate when creation cost is substantial, the lifecycle is clear, and the resource can be safely reused after reset. Do not pool an object merely because instantiation looks expensive.

Examples:

- Network connections or sessions can be pooled if the protocol and client library support reuse.
- Client objects should usually follow the service lifecycle; do not pool clients if the client already manages an internal connection pool.
- Buffers can be reused via dedicated allocators/pools with explicit ownership and capacity limits.
- Worker threads are usually managed by `ExecutorService`; idle thread timeouts and core thread policies have their own semantics.
- Native handles need explicit close/release APIs; never apply a generic policy if the resource has specialized rules.

Do not nest pools without calculating total capacity and acquisition ordering. A connection pool inside another session pool can cause cross-held resources and starvation.

## 2. Distinguishing time intervals

| Mechanism | Measured from | Purpose |
|---|---|---|
| Idle timeout | Most recent return of the resource to the pool | Avoid keeping idle resources too long |
| Max lifetime | Resource creation time | Cap total resource age |
| Validation interval | Most recent check | Reduce health-check frequency |
| Keepalive interval | Most recent keepalive | Keep resources alive across network devices with idle timeouts |
| Lease timeout | When borrower received resource | Detect borrowers holding resources too long |
| Acquire timeout | When borrower began waiting | Cap resource wait duration |
| Maintenance interval | Between maintenance runs | Control pool scan frequency |

Do not use one timeout for every purpose. Idle timeout does not bound how long a borrower holds a resource. Max lifetime is not the maximum duration of a single lease. Validation interval does not replace keepalive when middleboxes actively drop idle connections.

### 2.1. Use a monotonic clock to measure elapsed time

Idle duration and lifetime are elapsed durations, not calendar timestamps. Use `System.nanoTime()` or an equivalent monotonic clock to compare elapsed time.

~~~java
long now = System.nanoTime();
long idleFor = now - entry.returnedAtNanos;
long age = now - entry.createdAtNanos;

boolean idleExpired = idleFor >= idleTimeoutNanos;
boolean lifetimeExpired = age >= maxLifetimeNanos;
~~~

Do not use `LocalDateTime` or `currentTimeMillis()` to measure idle duration because system clocks can jump. Use wall-clock time only for logs or calendar timestamps meant for display.

### 2.2. Timestamps must be recorded at exact lifecycle boundaries

- `createdAt`: when the resource is actually created successfully.
- `borrowedAt`: when the lease is granted to a borrower.
- `returnedAt`: when the borrower returns the resource and the pool resumes ownership.
- `validatedAt`: when the health check completes.
- `retiredAt`: when the pool decides the resource must not receive new leases.

If creating a resource takes several seconds, do not record `createdAt` before the factory finishes. If validation takes time, do not record `validatedAt` before the probe ends.

## 3. Idle eviction

Idle eviction removes resources that have sat in the idle queue beyond a configured duration or when the idle count exceeds a limit. The goal is shrinking standby footprint during low load and avoiding retaining connections the server may already have expired.

### 3.1. Hard idle timeout

Hard idle timeout removes resources once idle duration crosses the threshold, even if the idle count drops below `minIdle`. Afterward, the pool can create fresh resources to restore `minIdle`.

This policy fits when long-idle resources may already have been closed by the server/proxy or are no longer trustworthy.

### 3.2. Soft idle eviction

Soft eviction only removes over-idle resources if the remaining idle count stays above `minIdle`. The goal is trimming excess while keeping warm resources ready for bursts.

Example:

- `minIdle = 3`.
- Current idle = 8.
- The 5 oldest resources qualify for soft eviction.
- After evicting 5 resources, the pool retains 3 idle resources.

If max lifetime or validation marks a resource unhealthy, `minIdle` must not keep that faulty resource alive. The pool must evict the broken resource and attempt to create a replacement.

### 3.3. Max idle

`maxIdle` caps how many resources are kept in the idle queue. When a borrower returns a resource and the idle queue already holds `maxIdle`, the pool can close the returned resource or the least useful one per policy.

`maxIdle` differs from `minIdle`:

- `minIdle` is the target floor the pool tries to maintain.
- `maxIdle` is the upper limit on idle resources.
- `maxTotal` is the limit on total resources, including idle, borrowed, and creating/closing per the pool's capacity accounting.

Maintain sensible relationships: `minIdle` must not exceed `maxIdle`, and `maxIdle` must not exceed `maxTotal`.

### 3.4. Idle eviction must never close borrowed resources

Maintenance threads may only pick entries still in `IDLE` state. Borrowers and evictors must race for the state transition via an atomic mechanism or lock.

If the borrower transitions `IDLE` to `BORROWED` first, the evictor must not close that resource. If the evictor transitions `IDLE` to `EVICTING` first, the borrower must skip that entry and pick another resource or wait for a new creation.

Never iterate the idle queue and close resources after releasing the lock unless the entries were already marked `EVICTING`; a borrower could claim an entry in the gap.

## 4. Max lifetime

Max lifetime bounds a resource's age since creation. A resource can be borrowed and returned many times while still aging in real time.

Purposes:

- Replace connections before a server, proxy, or load balancer closes them due to maximum age.
- Refresh credentials, certificates, DNS routes, or session state.
- Avoid retaining resources that may have degraded or accumulated long-lived state.
- Spread out recreations to soften the impact of aging resources.

### 4.1. Max lifetime vs. idle timeout

A continuously used resource may never trigger idle timeout, yet can still hit max lifetime. Conversely, a newly created resource left idle can exceed idle timeout before reaching max lifetime.

Example:

- Resource created at 09:00.
- Max lifetime = 60 minutes.
- Borrower uses and returns at 09:50.
- Idle timeout = 10 minutes.
- Resource qualifies for idle eviction at 10:00.
- Even if a borrower re-borrows at 09:55, the resource still hits max lifetime at 10:00 if policy measures from `createdAt`.

### 4.2. Soft expiration while borrowed

Do not forcibly close a resource currently used by a borrower merely because max lifetime arrived, unless the resource type has a safe cancellation API and policy allows it.

A common policy:

1. Maintenance detects a borrowed entry past max lifetime.
2. Mark `retireOnReturn`.
3. Do not issue new leases for that entry.
4. The current borrower continues using it per contract.
5. When the borrower returns it, the pool closes the resource instead of returning it to idle.
6. The pool creates a new resource if needed to maintain `minIdle` or capacity.

This is soft lifetime eviction. For resources at risk of disconnection or expired credentials, explicit lease deadlines or cancellation may be required; never silently close a resource while the borrower believes it is still valid.

### 4.3. Max lifetime jitter

If all resources are created together with the exact same max lifetime, they can expire simultaneously. The pool will open many new connections at once, causing spikes in CPU, TLS handshakes, authentication, and server load.

Add jitter to stagger retirement times:

~~~java
long jitter = random.nextLong(maxLifetimeJitterNanos);
long effectiveLifetime = configuredMaxLifetimeNanos - jitter;
~~~

Ensure the effective lifetime remains positive and stays below the server/proxy's maximum age limit with a safety margin. Never use jitter to stretch a resource past an upstream hard limit.

### 4.4. Max lifetime does not replace validation

Newly created resources can still fail immediately afterward due to network partitions, server restarts, or revoked credentials. Resources within max lifetime can still become unhealthy. Apply appropriate validation policies and handle runtime errors on use.

## 5. Validation and keepalive

Validation and keepalive have related yet distinct goals.

### 5.1. Validation checks usability

Validation determines whether a resource still works per contract. Examples:

- Protocol ping or health request over a network connection.
- Checking the socket/channel is unclosed and protocol state is valid.
- Calling a client/session health method.
- Checking native handle validity if supported by the API.

Validation does not prove a resource will remain healthy after the check. It is strictly a point-in-time check.

### 5.2. Keepalive preserves resources across idle network timeouts

Some firewalls, NATs, load balancers, or servers drop connections if no traffic flows within an interval. Keepalive sends periodic probes to keep the path open or detect dead connections early.

Keepalive consumes network traffic, CPU, and may trigger server work. Do not set it overly aggressively for every resource. Choose an interval shorter than upstream idle timeouts with a sensible margin and stagger probe timing.

### 5.3. Validate on borrow, on return, or while idle

| Timing | Advantage | Cost/risk |
|---|---|---|
| On borrow | Detects broken resources before handing to borrower | Increases acquire latency |
| On return | Detects breakage after use | Borrower may already have seen the error |
| While idle | Detects early when no borrower is waiting | Adds background load and must avoid races with borrow |
| On operation error | Evidence from real failure | Discovered only after handing out the resource |

You do not have to enable all modes together. Choose based on protocol, probe cost, and risk tolerance. Idle validation must move the entry into `VALIDATING` or an equivalent state so no borrower claims the resource during the probe.

### 5.4. Validation failures

If a probe fails:

1. Mark the entry ineligible for new leases.
2. Remove from the idle queue or keep in `VALIDATING`/`EVICTING` state.
3. Close the resource.
4. Decrement capacity after the close attempt completes.
5. Create a replacement resource according to `minIdle`/`maxTotal` and rate limits.
6. Emit metrics and log the reason.

Never return an unhealthy resource to idle merely because a transient validation exception was caught.

## 6. Pool maintenance cycles

A maintenance cycle is periodic background work inspecting the idle queue, expiration, validation, and capacity. It is not a borrower-serving thread.

A cycle may perform:

1. Identify idle-expired entries.
2. Identify max-lifetime-expired entries.
3. Select a subset of idle entries for validation.
4. Mark and detach entries slated for eviction from the queue.
5. Close resources outside the main lock.
6. Replenish resources to restore `minIdle`.
7. Update metrics, failure counters, and maintenance lag.

### 6.1. Maintenance frequency

An overly long interval lets expired resources linger in the pool before discovery. An overly short interval causes excessive scans, probes, lock contention, and unnecessary wakeups.

Pick the interval based on:

- Idle timeout and max lifetime.
- Number of resources in the pool.
- Cost of validation/close/create.
- Acceptable lag for expiring resources.
- Scheduler and upstream capacity.

You do not need to scan every few milliseconds for millisecond-exact idle timeouts. The maintenance interval is a policy enforcement cadence, not a borrower deadline.

### 6.2. Cycle jitter and avoiding thundering herds

Multiple replicas starting together can run maintenance in lockstep. If every replica validates or retires resources at the same moment, databases, caches, or external services can experience sudden load spikes.

Add initial delays or jitter to maintenance schedules, stagger max lifetimes, and cap how many entries are processed per cycle.

### 6.3. Bound work per cycle

Never close or validate an entire large pool in one sweep if operations take time. Use:

- Maximum entries per scan.
- Maximum duration per cycle.
- Timeouts on health checks and closes if API-supported.
- A single maintenance worker or a small bounded worker count.
- Backoff on repeated resource creation failures.

Maintenance threads must never hold the global pool lock while performing network I/O, validation, or slow closes.

### 6.4. Never let one exception stop the scheduler permanently

Wrap every cycle with error handling at the scheduler boundary. Log/record metrics, restore entry state, and continue on the next cycle. Do not swallow errors silently without observability; equally, do not let a single failed resource close kill the periodic task forever.

## 7. Synchronizing borrowers and evictors

Maintenance and borrowers access pool state concurrently. Without atomic state transitions, races can close in-use resources or hand one resource to two borrowers.

### 7.1. State transitions

A minimal state machine:

| State | Meaning | Valid transitions |
|---|---|---|
| `CREATING` | Factory is creating resource | `IDLE` or `CLOSING` |
| `IDLE` | Available to borrow | `BORROWED`, `VALIDATING`, `EVICTING` |
| `BORROWED` | Currently leased | `IDLE`, `RETIRE_ON_RETURN`, `CLOSING` |
| `VALIDATING` | Maintenance is checking | `IDLE` or `EVICTING` |
| `RETIRE_ON_RETURN` | No new leases; awaiting borrower return | `CLOSING` |
| `EVICTING` | Detached from pool, closing | `CLOSED` |
| `CLOSING` | Closing resource | `CLOSED` |
| `CLOSED` | Cannot be reused | No transitions |

Never allow `CLOSED` to return to `IDLE`. Never allow `BORROWED` to transition straight to `IDLE` if the pool is shutting down or the entry is marked for retirement.

### 7.2. Mark first, close later

A safe eviction sequence:

1. Acquire lock or CAS to confirm entry is still `IDLE`.
2. Transition state from `IDLE` to `EVICTING`.
3. Remove entry from the idle queue.
4. Release lock.
5. Call `close()` outside the lock.
6. Transition state to `CLOSED`, decrement total count, and emit metrics.

If `close()` fails, the entry must still remain removed from the pool; never return it to idle. Log cleanup failures so operators can inspect any leaked OS resources.

### 7.3. Borrowers must re-verify entries after dequeuing

Even after pulling an entry from the idle queue, the borrower must verify its state/validity before using it. If the entry expired or the pool is shutting down, discard that entry and try another.

Never issue a logical lease before the `IDLE` to `BORROWED` transition succeeds.

## 8. Example periodic eviction logic

The snippet below illustrates the idea for a lock-protected pool state. Factory methods, metrics, and close wrappers are simplified; a production pool must also handle interruption, close timeouts, creation reservations, and shutdown races.

~~~java
enum EntryState {
    IDLE,
    BORROWED,
    RETIRE_ON_RETURN,
    EVICTING,
    CLOSED
}

final class Entry<T extends AutoCloseable> {
    final T resource;
    final long createdAtNanos;
    long returnedAtNanos;
    EntryState state;

    Entry(T resource, long now) {
        this.resource = resource;
        this.createdAtNanos = now;
        this.returnedAtNanos = now;
        this.state = EntryState.IDLE;
    }
}
~~~

A pass selecting expired resources:

~~~java
List<Entry<Resource>> selected = new ArrayList<>();
long now = System.nanoTime();

poolLock.lock();
try {
    Iterator<Entry<Resource>> iterator = idleEntries.iterator();
    while (iterator.hasNext()) {
        Entry<Resource> entry = iterator.next();

        long age = now - entry.createdAtNanos;
        long idleFor = now - entry.returnedAtNanos;

        boolean lifetimeExpired = age >= maxLifetimeNanos;
        boolean hardIdleExpired = idleFor >= hardIdleTimeoutNanos;
        boolean excessIdle = idleEntries.size() > maxIdle;

        if (lifetimeExpired || hardIdleExpired || excessIdle) {
            iterator.remove();
            entry.state = EntryState.EVICTING;
            selected.add(entry);
        }
    }
} finally {
    poolLock.unlock();
}

for (Entry<Resource> entry : selected) {
    closeOutsidePoolLock(entry);
}
~~~

This is pseudocode, not a complete pool. A production implementation must:

- Apply soft idle eviction and `minIdle` if policy demands.
- Let max lifetime and validation failures override `minIdle`.
- Never iterate a stale snapshot without verifying state.
- Maintain accurate capacity reservations while closes are in progress.
- Close resources outside locks.
- Handle close exceptions and decrement total count exactly once.
- Create bounded replacement resources to restore `minIdle`.
- Prevent overlapping maintenance passes if the pool does not support concurrency.

## 9. Maintaining `minIdle` and creating replacement resources

After eviction, the pool may sit below `minIdle`. Maintenance can create more resources, but must include in-progress creations so `maxTotal` is never exceeded.

### 9.1. Reserve capacity before creating

If two maintenance workers both observe a deficit, both can over-create unless slots are reserved.

One approach:

1. Compute needed slots from idle count and `minIdle`.
2. Under lock, reserve slots by incrementing the creating count.
3. Release lock and invoke the factory.
4. On success, move entries into idle if the pool is still running.
5. If the pool shut down meanwhile, close newly created resources.
6. On factory failure, decrement creating count and record failure.

`maxTotal` must count `idle + borrowed + creating + closing` resources per the accounting policy. Under-counting allows pools to exceed limits during concurrent creation and closure.

### 9.2. Creation failures and backoff

If upstream is down, maintenance can fail creation repeatedly, causing log storms and burning CPU. Use bounded backoff, circuit breakers, or cooldowns. Borrowers must still receive clear errors/timeouts when no resources exist.

### 9.3. Never create infinitely to compensate for idle eviction

If resources are repeatedly idle-evicted and immediately recreated due to conflicting `minIdle`/`idleTimeout` settings, the pool will churn. Tune `minIdle`, idle timeout, maintenance interval, and upstream limits from real metrics.

## 10. Resource-specific policies

Policies must match the pooled resource. Never apply a single lifecycle blindly across all types.

### 10.1. Network connections and protocol sessions

Idle eviction shrinks idle connections and avoids keeping sockets already closed by servers/proxies. Max lifetime can be set below load balancer or server age caps.

Validation/keepalive must consider:

- Whether protocol pings produce side effects.
- Whether the connection multiplexes multiple streams.
- Whether heartbeats reset the server's idle timeout.
- Whether closing the connection is safe while a borrower is reading/writing.
- Whether TLS credential/certificate rotation requires reconnecting.

If a client library manages its own connection pool, configure lifecycle on the client library itself; avoid wrapping an extra connection pool outside without a clear reason.

### 10.2. HTTP clients and internal connection pools

`HttpClient` is typically reused over the service lifecycle and manages connections internally. A pool wrapper around `HttpClient` objects does not manage the lifetimes of individual connections inside.

Set idle timeout/max lifetime at the layer that actually owns the connections. Closing an `HttpClient` can affect multiple exchanges; never use idle eviction to close a client serving other requests.

### 10.3. Buffers and native memory

For buffer pools, idle eviction usually returns buffers to the allocator or drops them from caches to cut retained memory. Max lifetime may be inappropriate when buffers are indefinitely reusable memory regions and the allocator already handles fragmentation.

Direct `ByteBuffer` lacks a portable close API like `SocketChannel`. Never invoke internal cleaners/reflection as a generic policy. Use an allocator with an explicit lifecycle such as Netty `ByteBuf` or a specialized pool, and release per ownership contract.

### 10.4. Worker threads

`ExecutorService` manages worker threads and queues under its own policies. Core thread timeout lets idle workers above or within core size terminate; max pool size and keep-alive time control excess threads.

Never use a generic max lifetime to forcibly kill a thread running a task. To retire workers, let the executor handle it after tasks complete. Threads holding `ThreadLocal` or classloader references also need cleanup at task boundaries.

### 10.5. SSH/SFTP and session clients

Sessions can retain sockets, authentication state, channels, and buffers. Idle eviction should close child channels before the session if the API requires it. Max lifetime can refresh credentials or sessions. Never close a session while an operation is still running; mark `retire-on-return` or use supported cancellation.

## 11. Maintenance and other timeouts

Maintenance cycles do not replace operational timeouts:

- Acquire timeout: borrowers do not wait on the pool forever.
- Connect/create timeout: factories do not spend forever setting up resources.
- Validation timeout: health checks do not hang maintenance threads forever.
- Operation timeout: borrowers do not hold leases forever when I/O hangs.
- Lease warning/timeout: detect overly long borrows; never close arbitrarily if unsafe.
- Close timeout: bound cleanup time if API supports it.
- Shutdown timeout: pool waits for active leases and schedulers within a finite window.

Propagate remaining deadlines across multi-step operations. Do not assign independent long timeouts to every step such that total latency breaches SLOs.

## 12. Schedulers and shutdown

Maintenance schedulers belong to the pool's lifecycle. If every pool spawns its own scheduler, background threads grow with pool count; a shared scheduler can be used given proper ownership and isolation.

### 12.1. Running maintenance with fixed delay

~~~java
ScheduledExecutorService maintenance =
        Executors.newSingleThreadScheduledExecutor(
                runnable -> {
                    Thread thread = new Thread(
                            runnable, "resource-pool-maintenance");
                    thread.setDaemon(true);
                    return thread;
                });

maintenance.scheduleWithFixedDelay(
        this::runMaintenanceSafely,
        initialDelayMillis,
        maintenanceIntervalMillis,
        TimeUnit.MILLISECONDS);
~~~

Fixed delay starts the next run after the previous run finishes plus the delay. Fixed rate sticks to wall-clock cadence and can pile up executions if tasks run long. Choose based on required semantics and ensure no unintended overlapping cycles occur.

### 12.2. Shutdown order

A typical sequence:

1. Mark the pool as rejecting new borrows.
2. Wake waiting borrowers so they receive the shutdown error.
3. Cancel unstarted maintenance futures and wait for the active cycle to finish within a deadline.
4. Close idle resources.
5. Mark borrowed resources `retire-on-return`; wait for active leases within a grace period.
6. Per policy, request cancellation for remaining operations if supported by the API.
7. Close resources returned after pool shutdown.
8. Shut down pool-owned schedulers and creation/validation workers.
9. Report any remaining active resources or close failures.

Do not close borrowed resources merely because the scheduler stopped. If the pool must force-shutdown, the contract must specify that borrowers can receive errors and resources may be forcibly closed.

### 12.3. Pools sharing a scheduler

When multiple pools share one scheduler, one pool shutting down must not shut down the shared scheduler. A higher-level scheduler owner is responsible for stopping it after all pools detach their tasks.

## 13. Observability and alerting

Track both counts and durations to separate capacity shortages, long-idle resources, and lagging maintenance.

| Metric | Meaning |
|---|---|
| Total resources | Total entries managed by the pool |
| Active/borrowed | Resources currently leased |
| Idle | Resources available to borrow |
| Creating | Resources currently being created by factory |
| Evicting/closing | Resources currently being evicted |
| Acquire waiters | Waiting borrowers |
| Acquire latency | Wait time to receive a resource |
| Lease duration | Time borrowers hold resources |
| Idle age distribution | Distribution of idle residence time |
| Resource age distribution | Distribution of age since creation |
| Idle evictions | Resources evicted by idle policy |
| Lifetime evictions | Resources retired by max lifetime |
| Validation failures | Resources failing health checks |
| Close failures | Failed cleanup attempts |
| Creation failures | Failed factory creations |
| Maintenance duration/lag | Cycle execution time and scheduling lag |
| Replacement rate | Rate of creating replacements for evicted resources |

### 13.1. Signs idle timeout is too low

- Rising eviction and creation rates.
- Rising TLS/authentication or handshake latency.
- Pool frequently below `minIdle`.
- Elevated CPU and upstream load from constant recreation.
- Resources closed right before the next traffic burst needs them.

### 13.2. Signs max lifetime is too high

- Upstream closes connections before the pool retires them.
- Borrowers hit stale connections or errors at the start of operations.
- Credential/certificate rotations fail to take effect promptly.
- Aged resources cluster in specific workers/replicas.

### 13.3. Signs maintenance is bottlenecked

- Expired idle resources linger for long periods.
- Rising maintenance lag.
- Cycle duration exceeds the interval.
- Slow validation or closes prevent workers from keeping up.
- Exceptions silently terminate scheduled tasks.

## 14. Common mistakes

- **Confusing idle timeout with max lifetime:** one measures idle time, the other age since creation.
- **Closing borrowed resources:** causes random failures for borrowers.
- **Maintaining `minIdle` by keeping unhealthy resources:** minimum capacity never outweighs validity.
- **Evicting before marking state:** borrowers can grab entries while the evictor is closing them.
- **Closing resources under the global lock:** all borrows/returns stall behind slow network closes.
- **Not reserving capacity on creation:** concurrent maintenance workers breach `maxTotal`.
- **Validation updating idle timestamp:** resources always look recently used just from pings.
- **Setting keepalive too aggressively:** raises network/CPU load and hides misconfigured idle timeouts.
- **All resources expiring together:** causes a thundering herd on reconnect.
- **Unbounded maintenance cycles:** scanning/validating huge pools stalls the scheduler.
- **Swallowing exceptions:** scheduled tasks die silently or resource leaks are hidden.
- **Failing to clean up newly created resources when shutdown occurs:** created and left orphaned.
- **Using max lifetime to kill running threads:** tasks are aborted mid-flight.
- **Nested pools without budgets:** cross-held resources and deadlocks/starvation.
- **Stopping the scheduler while forgetting idle resources:** sockets/native handles remain open.

## 15. Eviction policy design workflow

**1. Identify the resource.** Know who creates it, who owns it, what `close`/`release` means, and whether it can be reused after reset.

**2. Identify upstream limits.** Find idle timeouts, max ages, credential rotations, server maintenance windows, and connection limits.

**3. Set capacity.** Define `minIdle`, `maxIdle`, `maxTotal`, concurrency, and creation rates.

**4. Set idle policy.** Pick hard or soft idle eviction; define return rules and warm capacity preservation.

**5. Set max lifetime.** Below upstream hard limits with margin and jitter; define `retire-on-return` for borrowed resources.

**6. Set validation/keepalive.** Choose on-borrow, on-return, or while-idle based on cost and protocol.

**7. Design maintenance.** Configure interval, jitter, max entries/cycle, worker count, and timeouts.

**8. Synchronize state.** Borrowers and evictors must atomically claim entries; close outside locks.

**9. Handle replenishment.** Reserve capacity, limit factory concurrency, and back off when upstream fails.

**10. Design shutdown.** Stop admission, stop scheduler, close idle, wait for borrowed, and close on return.

**11. Measure.** Track age/idle distributions, evictions, creations, validation, close failures, and maintenance lag.

## 16. Operations checklist

- [ ] Every resource has an explicit owner and close/release contract.
- [ ] Idle timeout, max lifetime, validation, and keepalive are configured independently.
- [ ] `minIdle`, `maxIdle`, and `maxTotal` satisfy valid relationships.
- [ ] Hard/soft idle eviction matches the workload.
- [ ] Max lifetime applies from `createdAt`, not reset upon return.
- [ ] Borrowed resources exceeding lifetime use `retire-on-return` or a safe contract.
- [ ] Maintenance only evicts entries atomically transitioned out of `IDLE`.
- [ ] Validation never runs concurrently with a borrower on the same entry.
- [ ] Resources are closed outside global pool locks.
- [ ] Close failures never return entries to the pool.
- [ ] Creation reservations never exceed `maxTotal`.
- [ ] Factory failures have backoff and metrics.
- [ ] Maintenance cycles bound execution time and entry counts.
- [ ] Scheduler exceptions are observed and never halt maintenance permanently.
- [ ] Jitter mitigates synchronized reconnects/validations.
- [ ] Timeouts for acquire, create, validate, operation, and shutdown are separated.
- [ ] Shutdown leaves no running schedulers or open idle resources.
- [ ] Active, idle, age, eviction, creation, close failures, and maintenance lag are monitored.
- [ ] Tested borrow/evict races, lifetime expiry, validation failures, and shutdown.

Idle eviction controls idle resources, max lifetime caps age since creation, and maintenance cycles enforce those policies in the background. A safe pool coordinates atomic state transitions between borrowers and evictors, never closes in-use resources, reserves capacity during replacements, and cleans up every resource on shutdown. Monitoring age, idle duration, eviction rates, and maintenance lag lets you tune policies to real traffic without causing churn or resource leaks.
