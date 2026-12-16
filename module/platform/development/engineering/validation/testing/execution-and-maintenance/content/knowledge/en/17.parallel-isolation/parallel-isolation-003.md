# Synchronizing Shared Fixtures and Identifying Shared Mutable State

When tests run in parallel, multiple tests can simultaneously read or modify a fixture, in-memory object, global configuration, or external resource. If one test updates data while another is reading it, outcomes can depend on thread scheduling, test execution order, or environment speed. These failures are hard to reproduce because sequential runs pass while parallel execution fails.

Shared fixtures are not automatically a problem. An immutable or read-only fixture can be safely shared across many tests. Risk arises when mutable state is shared without clear synchronization rules, ownership, and lifecycles. Teams must identify shared mutable state first, then choose how to isolate it, synchronize it, or replace it with immutable data.

Within **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, synchronizing shared fixtures keeps parallel test suites stable, prevents data races, reduces order dependencies, and preserves reproducible results. This lesson distinguishes memory safety from data isolation, guides synchronization primitive selection, and covers fixture management from initialization to teardown.

## 1. What Are Shared Fixtures and Shared Mutable State?

A fixture is data or a resource prepared for tests to use—for example, a configuration object, API client, database, container, account, directory, or seed dataset.

A shared fixture is a fixture used by multiple tests or workers. It may live in a single JVM's memory, be shared across processes, or reside in an external system such as a database or message broker.

Mutable state is state that can change after creation. For example:

- A `List` to which multiple tests concurrently add or remove elements.
- A `Map` storing temporary results that is updated while another test reads it.
- A singleton holding the current tenant or current token.
- A static counter incremented by multiple tests.
- A shared database schema where each test writes to the same table.
- A shared directory where tests concurrently create, rename, or delete files.
- A shared cache or message queue whose contents change continuously.

Shared mutable state occurs whenever multiple executions can observe or modify the same changeable state. The problem is not limited to two threads writing at the same time. One test writing while another reads concurrently can also produce inconsistent results.

## 2. Classifying Fixtures Before Choosing a Synchronization Approach

Not every fixture needs a lock. Classify fixtures by mutability and sharing scope.

| Fixture type | Example | Appropriate management approach |
| --- | --- | --- |
| Immutable | Finalized configuration DTO, constant list | Share directly after safe publication |
| Read-only after setup | Loaded seed dataset that is never updated | Share if no mutable reference is exposed |
| Per-test mutable | Request builder, test data object | Create fresh per test |
| In-JVM shared mutable | Cache, counter, registry | Use synchronization primitives or replace with immutable snapshots |
| Out-of-process resource | Database, file, queue, account | Separate namespace or lock in the target system |
| Exclusive resource | Port, tenant sandbox, hardware device | Lease/lock with timeout or dedicate per worker |

The priority rule is to minimize sharing mutable state. Creating per-test objects is usually simpler than maintaining complex locking. Sharing immutable fixtures saves overhead without creating write contention.

## 3. Identifying Shared State

An audit should inspect both where state is declared and where it is used.

Signals to check:

- Static fields or singletons with setters, collections, or caches.
- Mutable fields created at the test-class level while test methods run in parallel.
- Broadly scoped fixtures—such as suite, session, or run scope—that return mutable objects.
- Default headers, current tenant, or current user stored on a shared client.
- System properties, locale, timezone, or environment variables mutated during tests.
- A file, schema, queue, bucket, or account used concurrently by multiple workers.
- Setup and teardown mutating a global registry or resource list.
- Tests relying on an earlier test having run first to populate data.

Searching for keywords such as `static`, `singleton`, `shared`, `cache`, `registry`, `currentUser`, `reset`, `clear`, `setProperty`, and broad-scoped fixtures helps build a review list. However, variable names alone do not prove a race condition; trace reads, writes, and object lifecycles.

## 4. Distinguishing Visibility, Atomicity, and Isolation

These three concepts are often confused:

- **Visibility:** whether one thread sees changes made by another thread.
- **Atomicity:** whether an operation completes as an indivisible unit without intermediate states being observable.
- **Isolation:** whether one test is affected by changes made by another test.

For example, a boolean variable may be written atomically at the hardware level, yet another thread will not necessarily see the new value without proper visibility guarantees. A `ConcurrentHashMap` protects map operations, but does not automatically make mutable objects stored as values thread-safe. A lock can serialize access inside a JVM, but does not isolate database data between two processes.

Therefore, before choosing a primitive, determine whether the bug lies in visibility, atomicity, a multi-step invariant, or data isolation.

## 5. Data Races and Race Conditions

A data race occurs when multiple threads access the same memory location, at least one access is a write, and there is no proper synchronization relationship. A race condition is broader: the outcome depends on the order or timing of operations.

Example of an unsafe counter:

~~~java
final class UnsafeCounter {
    private int value;

    int next() {
        return ++value;
    }
}
~~~

Incrementing involves reading, adding, and writing. Two threads can read the same value and write back the same result, causing a lost update.

Use `AtomicInteger` if only an atomic increment is needed:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

final class SafeCounter {
    private final AtomicInteger value = new AtomicInteger();

    int next() {
        return value.incrementAndGet();
    }
}
~~~

`AtomicInteger` solves atomicity for the counter. It does not guarantee which test receives which number when multiple threads call it concurrently; ordering depends on scheduling. If a test needs deterministic IDs per test case, derive IDs from a logical key rather than counter order.

## 6. Safe Publication: Sharing Objects After Complete Initialization

An object should be published to other threads only after initialization completes and its initial structure no longer changes. If an object is placed into a global registry before its fields are initialized, other threads can observe an incomplete state.

Common ways to achieve safe publication in Java include:

- Initialize `final` fields in the constructor without letting `this` escape before the constructor finishes.
- Store the reference in a `volatile` field.
- Use `synchronized` or a lock for both publishing and reading.
- Place the object into a concurrent collection.
- Initialize via a static initializer or the holder idiom.

Holder idiom example:

~~~java
final class SharedCatalog {
    private SharedCatalog() {
        // Load immutable catalog completely before publication.
    }

    private static class Holder {
        private static final SharedCatalog INSTANCE = new SharedCatalog();
    }

    static SharedCatalog instance() {
        return Holder.INSTANCE;
    }
}
~~~

The holder idiom safely initializes the instance upon first access. It does not automatically make internal collections thread-safe. If `SharedCatalog` exposes methods that update mutable data, that portion still requires separate synchronization design.

## 7. Prefer Immutable Fixtures

If a fixture can be built once and then only read, make it immutable. Use `final` fields, immutable collections, and never return references to internal mutable collections.

Example:

~~~java
import java.util.List;
import java.util.Map;

public final class TestCatalog {
    private final List<String> roles;
    private final Map<String, String> endpoints;

    public TestCatalog(
            List<String> roles,
            Map<String, String> endpoints) {
        this.roles = List.copyOf(roles);
        this.endpoints = Map.copyOf(endpoints);
    }

    public List<String> roles() {
        return roles;
    }

    public String endpoint(String name) {
        return endpoints.get(name);
    }
}
~~~

`List.copyOf` and `Map.copyOf` create collections that cannot be modified through the returned reference. They are shallow copies; if the elements inside are mutable objects, those objects can still be mutated. For nested structures, copy or convert each element to an immutable type.

Do not wrap a mutable collection with an unmodifiable view while another thread is still updating it and assume the data is immutable. Immutability must apply across the entire observable object graph, or explicit synchronization rules must govern access.

## 8. Create Per-Test Fixtures Instead of Sharing

If tests need to modify data, creating fixtures per test or per worker eliminates contention. For instance, each test gets a fresh request builder, its own customer, and its own database namespace.

One way to structure this:

~~~java
@Test
void createsOrder() {
    OrderFixture fixture = orderFixtureFactory.createForCurrentTest();

    Order order = orderService.create(fixture.customerId());

    assertEquals(fixture.expectedStatus(), order.status());
}
~~~

The factory can rely on shared immutable configuration while returning fresh mutable data for each test. Register cleanup immediately when a resource is created so that a test failing mid-setup still releases allocated resources.

Do not share a single mutable fixture solely because setup is slow. You can share the read-only seed portion and then create a copy or isolated namespace for the part each test modifies.

## 9. When Mutable State Must Be Shared, Synchronize the Entire Invariant

A lock only helps if every relevant read and write path follows the same rule. Locking a setter while letting a getter read a mutable field directly can still create a race.

Example of a registry protected with `synchronized`:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class SharedRegistry {
    private final Map<String, String> values = new HashMap<>();

    synchronized void put(String key, String value) {
        values.put(key, value);
    }

    synchronized Optional<String> get(String key) {
        return Optional.ofNullable(values.get(key));
    }

    synchronized Map<String, String> snapshot() {
        return Map.copyOf(values);
    }
}
~~~

Every access to the map goes through a `synchronized` method. `snapshot` returns an immutable copy so callers cannot hold a reference to the internal map.

If an invariant spans multiple operations, hold the lock across the entire logical sequence. For example, checking that a key does not exist and then inserting it must be atomic at the business level; locking `contains` and `put` separately is insufficient if another thread can insert the same key in between.

## 10. Choosing `synchronized`, `Lock`, or Atomic Primitives

Each primitive fits a different kind of state:

| Mechanism | Suitable when | Limitation |
| --- | --- | --- |
| `synchronized` | Small critical sections, simple structure | Does not provide timeout or fairness options |
| `ReentrantLock` | Need `tryLock`, timeouts, fairness, or multiple conditions | Must unlock in `finally` |
| `ReadWriteLock` | Many readers, few writers, and sufficiently long read sections | Lock overhead may outweigh benefits |
| `AtomicInteger`/`AtomicReference` | Single value or atomic update | Does not protect multi-field invariants |
| `ConcurrentHashMap` | Concurrent per-key map access | Mutable values still require separate protection |
| Immutable snapshot | Readers need consistent data; writers swap whole versions | Creating snapshots can cost memory/copying |

Do not reach for complex primitives merely because tests run in parallel. Choose the easiest approach to verify and measure overhead if lock contention affects suite duration.

## 11. Using `ReentrantLock` with Timeouts and `finally`

When bounded lock waiting is needed, `ReentrantLock` supports `tryLock` with a timeout. Always release the lock in `finally`, even if assertions or inner operations throw an exception.

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

final class ExclusiveFixture {
    private final ReentrantLock lock = new ReentrantLock();
    private String activeTenant;

    void useTenant(String tenant, Runnable action) throws InterruptedException {
        boolean acquired = lock.tryLock(5, TimeUnit.SECONDS);
        if (!acquired) {
            throw new IllegalStateException("Timed out waiting for fixture lock");
        }

        try {
            String previousTenant = activeTenant;
            activeTenant = tenant;
            try {
                // Keep this callback short and in-memory; do not perform network I/O here.
                action.run();
            } finally {
                activeTenant = previousTenant;
            }
        } finally {
            lock.unlock();
        }
    }
}
~~~

This example illustrates a critical section managing `activeTenant` and restoring the previous value even if `action` throws. The callback should perform only brief in-memory operations. If you need to make API calls or wait for events, prepare data outside the lock and lock only the step that updates shared state.

Avoid holding locks during external API calls or event waits whenever possible. Long network calls block other tests and can trigger cascading timeouts or deadlocks. It is better to provision dedicated resources or lock only metadata allocation/recording.

## 12. Concurrent Collections Do Not Make Values Thread-Safe

`ConcurrentHashMap` lets multiple threads safely operate on the map itself. However, if the map stores an `ArrayList`, `HashSet`, or another mutable object, mutating that value can still race.

Example where the map is thread-safe but the value is not:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, List<String>> events = new ConcurrentHashMap<>();

events.computeIfAbsent(runId, key -> new ArrayList<>()).add(eventId);
~~~

Two threads can concurrently append to the `ArrayList` for the same `runId`. Use an appropriate concurrent collection:

~~~java
import java.util.Queue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;

ConcurrentHashMap<String, Queue<String>> events = new ConcurrentHashMap<>();

events.computeIfAbsent(
    runId,
    key -> new ConcurrentLinkedQueue<>()
).add(eventId);
~~~

Alternatively, keep values immutable and swap the whole value via `compute`. Pick data structures based on the operations required; do not mechanically replace every collection with a concurrent collection.

Also evaluate compound operations. Reading a value, checking a condition, and updating it must execute atomically via `compute`/`merge` or an appropriate lock if the invariant spans the whole sequence.

## 13. Avoid Returning Mutable References Outside a Lock

Even if a getter acquires a lock, returning an internal mutable object strips away protection once the method exits.

Unsafe example:

~~~java
synchronized List<String> items() {
    return internalItems;
}
~~~

The caller receives a reference and can mutate the list without holding the lock. Safer approach: return a copy:

~~~java
synchronized List<String> itemsSnapshot() {
    return List.copyOf(internalItems);
}
~~~

If callers need to mutate state, expose domain methods such as `addItem` or `removeItem` so the class preserves invariants. Never let callers freely mutate internal state.

## 14. Shared Fixtures in JUnit 5

In JUnit Jupiter, test methods can run concurrently when parallel execution is enabled. A field or resource initialized at the class level may be shared by multiple test methods depending on test instance lifecycle and fixture structure.

You can use `@ResourceLock` to instruct JUnit to serialize tests accessing the same named resource:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class SharedTenantTest {

    @Test
    @ResourceLock(
        value = "shared-test-tenant",
        mode = ResourceAccessMode.READ_WRITE
    )
    void changesSharedTenant() {
        // Read or update the shared tenant resource.
    }
}
~~~

Other tests accessing the same resource must declare the same lock name and appropriate mode. `READ` allows multiple read-only tests to run concurrently under the resource lock model; `READ_WRITE` requires exclusive access.

`ResourceLock` only coordinates tests participating in the same lock mechanism within the same JUnit execution context. It does not lock across other processes, other CI jobs, or external applications. For databases, files, or brokers used across multiple processes, use namespaces or locking in the system that owns the resource.

`@Isolated` can be used on a test class that must run separately from other tests within the same engine, though it is coarser and reduces parallelism. Apply it only when resources truly cannot be isolated or locked at a narrower scope.

## 15. Managing Fixture Scope and Lifecycle

The broader a fixture's scope, the more tests can observe its state. Choose scope according to data characteristics:

- Function/test scope: mutable data dedicated to a single test.
- Class scope: resources shareable within a class if methods do not conflict or are synchronized.
- Worker scope: resources dedicated to a single worker process.
- Session/run scope: immutable configuration or expensive services shared within a run.
- Environment scope: resources shared across runs, requiring a dedicated owner and operational process.

Do not widen scope solely to save setup time without evaluating state mutation and teardown. A run-scoped fixture can remain live while another worker's tests are using it. If teardown runs while consumers are still active, the resource can be closed mid-use.

For shared resources, define who is allowed to close them. Test consumers only release their own references or subscriptions; only the fixture owner shuts down the shared service after all consumers finish.

## 16. Initializing a Fixture Once Without Races

Lazy initialization can create two instances if multiple tests check that the fixture does not exist yet and both proceed to initialize it. This is a check-then-act race.

Simple Java solutions include the holder idiom for immutable singletons or `synchronized` initialization. If using `Future`/`CompletableFuture` to share asynchronous setup results, every caller must observe the same completion—and the same failure if initialization fails.

Example of `synchronized` initialization:

~~~java
final class FixtureProvider {
    private SharedCatalog catalog;

    synchronized SharedCatalog get() {
        if (catalog == null) {
            catalog = loadCatalog();
        }
        return catalog;
    }

    private SharedCatalog loadCatalog() {
        return new SharedCatalog();
    }
}
~~~

The `synchronized` method protects both the check and initialization. However, if `loadCatalog` makes a slow network call, other callers will block waiting for the lock. You can pre-initialize before tests run or use an initialization future with an explicit timeout.

If setup fails, decide whether to allow retries or retain the failure so all tests receive a consistent setup error. Never let one caller receive a partially initialized object while another initializes a second instance.

## 17. Synchronizing Shared Database Data

In-JVM locks do not protect a database from workers in other processes. For shared test databases, prefer separating data by tenant, schema, database, or run/worker/test namespace.

If multiple tests must update the same record, select an appropriate mechanism:

- Transactions with an isolation level that satisfies the invariant.
- Optimistic locking using a version column.
- Pessimistic row locks within short transactions.
- Unique keys scoped by run namespace to prevent collisions.
- Advisory locks if supported by the database and followed by all clients.

Do not hold transactions or row locks open across a long test that calls APIs or waits for async events. Doing so holds locks too long and can cause deadlocks or timeouts in other workers.

Cleanup must also be namespace-scoped. Never reset the entire schema or truncate shared tables while other tests are running.

## 18. Synchronizing Shared Files, Directories, and Ports

Operating system resources can be accessed concurrently by multiple test processes:

- Shared output files are overwritten or read mid-write.
- Temp directories are deleted by another test.
- Fixed ports are already bound by another worker.
- System properties or the current working directory are mutated.
- Auxiliary processes are terminated by another test.

Prefer separate directories per run/worker/test and dynamically allocated ports. When writing to a shared file is unavoidable, write to a private temp file and perform an atomic move to the final path if supported by the filesystem. Use file locks only when all processes follow the same protocol and filesystem semantics have been verified.

System properties, locale, and timezone are JVM-wide state. Tests that modify them must restore them in `finally` and coordinate via JUnit resource locks if tests in the same JVM might access them. Restoration alone is not enough if another test reads the value while it is temporarily altered.

## 19. Shared API Clients and Mutable Request State

An HTTP client or connection pool may be thread-safe, while request builders, cookie stores, default headers, or authentication contexts are mutable.

Safe design practices:

- Share a client only when the library documents thread safety.
- Create a fresh request builder for each request.
- Set correlation ID, tenant, locale, and idempotency key per request.
- Do not modify default headers or base URIs on a shared client while other tests are running.
- Do not share session cookies across tests with different identities.
- Separate token providers by identity/role if refresh state can interfere across tests.

A thread-safe client does not imply all associated objects are thread-safe. Consult the library documentation and keep mutable context narrowly scoped.

## 20. Locking Across Multiple Processes or Workers

Java `synchronized`, `ReentrantLock`, and JUnit `ResourceLock` coordinate only within their respective process/JVM or engine. If tests run across multiple JVMs, containers, or CI jobs, those locks do not stop other processes from mutating resources.

Order of preference:

1. Provision dedicated resources per worker/run.
2. Use separate database/schema/queue namespaces.
3. Lock inside the resource-owning system if partitioning is impossible.
4. Use time-bounded leases with an owner ID and timeout.
5. Use fencing tokens or versions if stale owners might keep writing after lease expiration.

Distributed locks require careful design. A client might still believe it holds a lock in memory after losing its server-side lease while another client acquires a new lease. If the old client continues writing, data races still occur. Fencing tokens allow the resource server to reject operations from holders with stale tokens, if supported.

Do not default to ad-hoc Redis locks or homegrown file locks when separate namespaces are feasible. Distributed locking must handle lease expiry, clock skew, network partitions, and accurate ownership release.

## 21. Avoiding Deadlocks and Lock Contention

Deadlocks occur when two tests acquire locks in opposite orders. For example, Test A holds the database lock and waits for the file lock, while Test B holds the file lock and waits for the database lock.

Rules to reduce risk:

- Define a global lock acquisition order and follow it consistently.
- Keep critical sections short.
- Do not make network calls or wait for events while holding a lock.
- Use timeouts when acquiring locks.
- Do not invoke external callbacks while holding a lock if those callbacks might acquire other locks.
- Log lock names, owners, and wait durations for investigation.
- Release locks in `finally` or try-with-resources wrappers.

High lock contention can slow down a suite even without deadlocks. If many tests wait on the same lock, consider partitioning the resource or switching to per-worker data.

## 22. Safe Teardown When Multiple Tests Share a Fixture

A shared fixture may be in use by multiple running tests. A test finishing early must not close a resource while other tests still use it.

Define clearly:

- A single owner responsible for creating and closing the resource.
- Consumers registering usage and releasing their own subscriptions/references.
- The condition determining that no consumers remain.
- A maximum timeout waiting for consumers to finish.
- How to handle a hung consumer or killed worker.
- A TTL/janitor for out-of-process resources.

Reference counting can work within a single process if every acquire/release is properly managed. Across multiple processes, an external registry or lease is needed. Do not rely on current thread count to infer that a resource is safe to delete.

If teardown fails, log the resource ID and remaining state. Never swallow cleanup exceptions and never let one test's cleanup delete fixtures still used by another test.

## 23. Diagnosing Shared Mutable State

When tests fail only in parallel mode, investigate in this order:

1. Identify the failing test, worker, thread, and timestamp.
2. Identify the fixtures or resources used by that test.
3. Find other tests with read/write access to the same state.
4. Record owners, namespaces, and setup/teardown timestamps.
5. Inspect static fields, singletons, mutable collections, and global configuration.
6. Inspect check-then-act operations and multi-step invariants.
7. Verify locks are used on every read and write path.
8. Verify lock scope matches the process scope of the workers.
9. Re-run with different orders or lower concurrency to narrow the race.
10. Apply isolation or synchronization and repeat verification.

A single passing sequential run does not prove parallel safety. Conversely, making a test pass by reducing concurrency only confirms timing contention; it does not prove the root cause is a specific variable.

## 24. Logging to See Who Mutates State

Logs for shared resources should capture enough context to tie operations to executions:

- Run ID, test ID, worker ID, and thread name.
- Resource name or resource ID.
- Operation: acquire, read, update, release, reset, or delete.
- Prior and new owner where applicable.
- Start/end timestamps and lock wait duration.
- Lock timeouts, lease expirations, or version conflicts.
- Fixture lifecycle: setup started, ready, teardown started, closed.

Never log tokens, personal data, or sensitive payloads. For databases, log the namespace and record ID rather than dumping full contents. For locks, log sanitized owner tokens or non-sensitive aliases.

## 25. Testing Strategy for Shared Fixtures

A shared fixture should have its own tests verifying critical properties:

- Concurrent readers receive consistent snapshots.
- Concurrent writers do not lose updates when required by contract.
- Compound operations preserve invariants.
- Concurrent initialization creates only a single resource.
- Setup failures do not publish partially initialized objects.
- Teardown runs only when no consumers remain.
- Cleanup timeouts do not hang the suite indefinitely.
- Parallel tests do not corrupt each other's state.
- Other workers/processes are not affected by local-only locks.

You can run the same test suite sequentially and in parallel, repeating with randomized orders and varying worker counts. Collect seeds, worker assignments, and resource namespaces so failures can be replayed.

Do not write tests that merely verify a `synchronized` method was called. Test the behaviors and invariants that fixture consumers actually rely on.

## 26. Common Mistakes

**Sharing mutable fixtures because setup is slow:** tests corrupt each other's state. Share immutable parts and create separate mutable data.

**Using `ConcurrentHashMap` and assuming all values are thread-safe:** mutable objects inside can still race. Protect values or use immutable values.

**Locking setters without locking getters:** readers can observe intermediate state or stale visibility. All access paths must follow the same rules.

**Using `AtomicInteger` to guarantee test order:** atomics protect the increment, not which test gets which number. Use logical-key IDs when determinism is needed.

**Lazy initialization via check-then-act:** multiple threads create multiple fixtures. Synchronize both check and initialization.

**Returning internal collections outside a lock:** callers mutate state unprotected. Return immutable snapshots.

**Using JUnit `ResourceLock` to lock other CI processes:** the lock only scopes to that JUnit execution. Use namespaces or locking in external systems.

**Holding locks during API calls:** other workers block and may time out. Keep critical sections short.

**Tearing down shared resources in individual tests:** one test closes resources while others still use them. Let a properly scoped owner manage teardown.

**Globally resetting databases/caches:** destroys other workers' data. Separate namespaces and clean up by owner.

**Using distributed locks without leases/fencing:** stale owners can keep writing after expiration. Use mechanisms with clear ownership and timeouts.

**Testing only sequentially:** races appear only under parallel runs. Test both parallel execution and varied execution orders.

## 27. Shared Fixture Synchronization Checklist

**Before execution**

- [ ] Listed fixtures and resources shared across tests/workers.
- [ ] Classified immutable, read-only, per-test mutable, and shared mutable state.
- [ ] Defined owner, scope, and setup/teardown lifecycles.
- [ ] Created isolated namespaces for mutable data where possible.
- [ ] Selected synchronization primitives matching the invariants to protect.
- [ ] Identified whether locks are in-JVM only or must coordinate across processes.
- [ ] Configured timeouts for locks, leases, and teardown.
- [ ] Verified thread-safety contracts of clients, collections, and fixtures.

**During execution**

- [ ] Published fixtures only after complete initialization.
- [ ] All read/write paths to shared state follow the same synchronization rules.
- [ ] No internal mutable references returned to callers.
- [ ] Critical sections kept short with no network waits inside locks.
- [ ] Run/test/worker IDs attached to logs and resource namespaces.
- [ ] Global properties or default headers not mutated without synchronization.
- [ ] Shared resources never reset while consumers are still active.

**After execution**

- [ ] Only the owner closes shared resources after all consumers finish.
- [ ] Verified no threads, subscriptions, or processes still use the fixture.
- [ ] Logged lock timeouts, cleanup failures, and leaked resources.
- [ ] Verified tests remain independent under parallel runs and reordered execution.
- [ ] Saved seeds, worker assignments, and namespaces for replay.
- [ ] Monitored lock contention and setup/teardown durations.

## 28. Operating Principles

Synchronizing shared fixtures and identifying shared mutable state requires maintaining these principles:

1. **Identify before synchronizing:** trace every read, write, and reset path.
2. **Prefer immutability:** share configuration and read-only datasets after safe publication.
3. **Isolate mutable data:** create per-test or per-worker fixtures whenever possible.
4. **Protect invariants:** lock entire logical operations, not individual getters/setters.
5. **Pick the right primitive:** atomics for single values, concurrent collections for suitable structures, locks for multi-step invariants.
6. **Respect lock scope:** in-JVM locks do not protect other processes or CI jobs.
7. **Keep lifecycles clear:** owners create and close resources after consumers finish.
8. **Minimize contention:** short critical sections, bounded timeouts, and consistent lock ordering.
9. **Record evidence:** log owners, workers, resources, operations, and wait times.
10. **Verify in parallel mode:** vary execution order and concurrency to catch reproducible races.

When fixtures are classified accurately, mutable state is isolated or synchronized around invariants, and teardown respects ownership, a test suite can leverage parallel execution without making results depend on scheduling. Failures that occur only when multiple tests run concurrently also become easier to investigate because every operation ties back to a specific owner, resource, and execution.
