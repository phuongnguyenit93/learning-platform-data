# Semaphore to Limit Concurrent Tasks per Resource

## 1. What problem does Semaphore solve?

`Semaphore` in `java.util.concurrent` manages a finite number of **permits**. A task must obtain a permit before entering the bounded region; when finished, the task releases the permit so another task can proceed.

This is a way to limit how many operations use the same resource at one point in time. For example:

- Allowing at most 20 concurrent queries to a database.
- Limiting the number of requests currently calling an external service.
- Restricting how many tasks concurrently read a device or finite-capacity resource.
- Limiting concurrent jobs using an API with an active-request quota.

For example, if a `Semaphore` is created with 5 permits, at most 5 tasks can hold a permit at once. The sixth task must wait, retry later, or be rejected depending on which API the program chooses.

```java
Semaphore permits = new Semaphore(5);

permits.acquire();
try {
    callLimitedService();
} finally {
    permits.release();
}
```

`Semaphore` does not create threads, call services, or own resources itself. It only coordinates permission to enter the protected region. The application must place permit acquisition and release properly around the work to be bounded.

## 2. Creating a Semaphore and the meaning of permits

The common constructor takes the initial permit count:

```java
Semaphore databaseSlots = new Semaphore(20);
```

The number `20` represents the initial number of available permits. Each successful `acquire()` decreases the available permits by one; each `release()` increases the available permits by one.

If no permits remain, `acquire()` waits until a permit becomes available or the thread is interrupted. When a task calls `release()`, one or more waiting threads may be woken up to compete for the permit.

Multiple permits can be requested at once:

```java
Semaphore capacity = new Semaphore(10);

capacity.acquire(3); // Acquire 3 permits simultaneously
try {
    processBatch();
} finally {
    capacity.release(3);
}
```

The overloads accepting a permit count are useful when a job consumes multiple capacity units. Be sure to release the exact number of permits acquired once finished.

## 3. Always release permits in `finally`

A common mistake is calling `release()` only at the end of the processing body. If the work throws an exception or returns early, the permit will not be returned and available capacity will shrink over time.

Wrap the work after `acquire()` in a `try` block and release the permit in `finally`:

```java
static Customer loadCustomer(String id, Semaphore databaseSlots)
        throws InterruptedException {

    databaseSlots.acquire();
    try {
        return repository.findById(id);
    } finally {
        databaseSlots.release();
    }
}
```

If `acquire()` is interrupted before obtaining a permit, the program does not enter the `try` block and thus does not call `release()`. Once a permit has been acquired, `finally` guarantees the permit is returned even if `repository.findById` throws an exception.

Do not call `release()` when no permit was acquired. `Semaphore` does not bind a permit to the thread that acquired it; another thread can still call `release()`. Therefore, permit ownership discipline must be enforced in application code.

## 4. Waiting, trying immediately, or waiting with a timeout

`Semaphore` provides several ways to acquire permits to match the application's load and wait-time policies.

| Method | Behavior | When appropriate |
|---|---|---|
| `acquire()` | Waits until one permit is obtained; interruptible | Tasks that can wait and must execute |
| `acquire(int permits)` | Waits until the requested number of permits is obtained | Tasks needing multiple capacity units at once |
| `tryAcquire()` | Returns `true` immediately if acquired, otherwise `false` | Fast rejection when the resource is busy |
| `tryAcquire(timeout, unit)` | Waits up to the specified time; returns `false` on timeout | Allowing waiting within a time budget |
| `tryAcquire(int permits, timeout, unit)` | Waits up to the timeout to obtain the requested number of permits | Work requiring multiple permits that cannot wait indefinitely |

Example of fast rejection:

```java
static Response callService(Semaphore slots) {
    if (!slots.tryAcquire()) {
        throw new ServiceBusyException("Service is at capacity");
    }

    try {
        return remoteService.call();
    } finally {
        slots.release();
    }
}
```

If no permit is available, the method immediately returns an error or appropriate status. This is a *fail-fast* policy; the caller can retry later, return HTTP 429/503, or enqueue the work per the system's contract.

Example of waiting up to 300 milliseconds:

```java
import java.util.concurrent.TimeUnit;

static Response callService(Semaphore slots) throws InterruptedException {
    boolean acquired = slots.tryAcquire(300, TimeUnit.MILLISECONDS);
    if (!acquired) {
        throw new ServiceBusyException("Timed out waiting for a slot");
    }

    try {
        return remoteService.call();
    } finally {
        slots.release();
    }
}
```

Timed `tryAcquire` throws `InterruptedException`. Callers should preserve the application's interruption policy; do not swallow the exception and proceed as if a permit had been granted.

## 5. Limiting concurrent database queries

Suppose an application can receive more requests than the database allows for concurrent usage. A shared semaphore can be used to bound the number of tasks entering the query section.

```java
import java.util.concurrent.Semaphore;

final class CustomerService {
    private final Semaphore databaseSlots = new Semaphore(12, true);
    private final CustomerRepository repository;

    CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    Customer findCustomer(String id) throws InterruptedException {
        databaseSlots.acquire();
        try {
            return repository.findById(id);
        } finally {
            databaseSlots.release();
        }
    }
}
```

In this example, all requests use the same `CustomerService` instance, so they share the 12 permits. At most 12 `findById` calls execute concurrently through this service. The permit is returned right after the query finishes.

The key point is that the semaphore must have a sharing scope matching the resource being protected. If a new semaphore is created for each request, every request gets its own set of permits and total queries are not bounded as intended.

A service-layer semaphore also does not replace a connection pool. The connection pool manages lifecycle and physical connection allocation; a semaphore is an extra admission control mechanism if the application needs to bound operations within a specific scope. Configure both limits intentionally to avoid holding permits while waiting for a connection without benefit.

## 6. Integrating with virtual threads in Java 21

Virtual threads make waiting on a permit cheaper than holding a platform thread while waiting. Thus, you can combine `Semaphore` with a virtual-thread-creating executor to limit tasks actively using a resource while many other tasks wait for a permit.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

Semaphore remoteSlots = new Semaphore(8);

try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (int i = 0; i < 100; i++) {
        int requestId = i;
        executor.execute(() -> {
            boolean acquired = false;
            try {
                remoteSlots.acquire();
                acquired = true;
                callRemoteService(requestId);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new RuntimeException("Interrupted while waiting for a remote slot", e);
            } finally {
                if (acquired) {
                    remoteSlots.release();
                }
            }
        });
    }
}
```

The executor creates one virtual thread per submitted task, while the semaphore limits at most 8 tasks to holding permits while calling the service. The remaining virtual threads can wait for permits. When the try-with-resources block closes the executor, `close()` waits for submitted tasks to finish.

The semaphore must be shared across tasks as shown. Do not create `new Semaphore(8)` inside the lambda, because then each task gets 8 separate permits and there is no global limit.

Virtual threads do not give downstream resources unlimited capacity. Databases, HTTP services, file descriptors, and connection limits still need control. Semaphore is one of the tools to keep active operations within appropriate bounds.

## 7. Fairness: permit-granting order

By default, a semaphore does not guarantee FIFO order among waiting threads. A newly arriving thread may acquire a permit ahead of a thread that has been waiting longer, depending on scheduling timing and contention.

A fair semaphore can be created:

```java
Semaphore fairSlots = new Semaphore(10, true);
```

The `true` argument requests fairness. Waiting threads are granted permits in FIFO order at the semaphore's internal queuing points. This reduces the risk of thread starvation under heavy contention.

Fairness can reduce throughput in some situations because wait ordering must be maintained. Do not enable fairness out of habit; weigh your system's requirements for fairness, latency, and throughput.

Note: `tryAcquire()` does not honor the fairness policy. Even when a semaphore is created with fairness `true`, an untimed `tryAcquire()` can still barge in and take an available permit ahead of other waiting threads. If you need a non-blocking check that still respects fairness, the timed `tryAcquire(0, TimeUnit.SECONDS)` API follows fairness rules; this method can throw `InterruptedException`.

Fairness coordinates permit acquisition order; it does not guarantee work completion order or processing order in external services.

## 8. Acquiring and releasing multiple permits

When tasks consume varying numbers of resource units, multiple permits can be acquired with `acquire(int)` and returned with `release(int)`.

```java
Semaphore workerUnits = new Semaphore(12);

static void processBatch(int size, Semaphore workerUnits)
        throws InterruptedException {
    if (size < 1 || size > 4) {
        throw new IllegalArgumentException("size must be between 1 and 4");
    }
    int permitsNeeded = size;
    workerUnits.acquire(permitsNeeded);
    try {
        processWithCapacity(size);
    } finally {
        workerUnits.release(permitsNeeded);
    }
}
```

In this example, each batch has between 1 and 4 units and acquires the matching number of permits. Define permit units clearly in your design—for instance, one permit per connection, worker slot, or agreed load unit.

Avoid having a task hold some permits while waiting for additional permits while other tasks do the same; incremental permit acquisition can cause deadlock or reduce progress. If work needs multiple permits, usually acquire them all in a single `acquire(n)` call.

## 9. `release()` does not check ownership

Unlike `Lock`, `Semaphore` does not track which thread acquired a permit. A thread can call `release()` to increase the permit count even if that thread never called `acquire()`.

This is useful in some producer/consumer patterns, but also makes bugs easy to introduce. If `release()` is called more times than permits were acquired, available permits can exceed the initial limit. `Semaphore` has no automatic ceiling tied to the initial permit count.

Therefore:

- Only release after a successful acquire.
- With `acquire(n)`, release exactly `n` permits.
- Put `release()` in `finally` to prevent permit leaks on exceptions.
- Do not let multiple code branches share responsibility for releasing a single acquire.
- If you need to verify ownership of a specific resource, use an appropriate resource-management abstraction rather than relying solely on a semaphore.

## 10. How Semaphore differs from rate limiters, queues, and connection pools

These mechanisms often appear together, but they solve different problems.

| Mechanism | What does it limit? | Example |
|---|---|---|
| `Semaphore` | Number of operations holding permits simultaneously | At most 8 requests calling a service |
| Rate limiter | Frequency or number of requests over a time window | At most 100 requests per second |
| Bounded queue | Number of work items waiting to be processed | At most 500 tasks waiting in a queue |
| Connection pool | Actual connections and connection lifecycle | At most 12 leased database connections |

Semaphore does not limit requests per second. If each request only takes a few milliseconds, the same number of permits can serve very many requests in one second. To limit frequency, you need a rate limiter.

Semaphore also does not limit how many virtual threads are created or how many tasks are submitted. For example, a virtual-thread executor could create 100,000 virtual threads, of which only 8 hold permits while the rest wait. If you also need to bound waiting work or accepted requests, add a bounded queue, backpressure, or an admission-rejection policy.

A connection pool is what manages real connections. If a pool already bounds connections, a semaphore of the same size may be unnecessary; if the semaphore is smaller than the pool, it can proactively cap load at a lower level. Understand clearly where permits are acquired and released to avoid needlessly holding a permit while waiting on another resource.

## 11. Observing state without introducing race conditions

`availablePermits()` returns the number of permits available at the moment of reading. This value is useful for metrics and observability, but can change right after the method returns due to other threads acquiring or releasing.

Do not write synchronization logic like:

```java
if (semaphore.availablePermits() > 0) {
    semaphore.acquire();
}
```

Between the two calls, another thread can take the last permit. Use `tryAcquire()` to perform the check and acquisition atomically:

```java
if (semaphore.tryAcquire()) {
    try {
        performWork();
    } finally {
        semaphore.release();
    }
} else {
    rejectOrRetry();
}
```

Similarly, `hasQueuedThreads()` and waiting-thread counts should only be used for monitoring, not to decide with certainty that a permit will be available.

## 12. Memory consistency

`Semaphore` also defines memory consistency effects. Actions in one thread prior to calling `release()` happen before actions following a subsequent successful `acquire()` in another thread, according to the *happens-before* relationship specified in the API.

This allows using a semaphore as part of coordination and state publication between threads. However, permits do not automatically protect all shared data from concurrent access. If multiple threads modify a data structure concurrently, proper synchronization—such as locks, concurrent collections, or atomic variables—is still required.

## 13. Safe Semaphore usage checklist

Before using a semaphore to limit a resource, determine:

1. Which resource unit does a permit represent?
2. Which real limit of the database, service, or device determines the permit count?
3. Is the semaphore shared at the exact scope that needs limiting?
4. Is the permit acquired before the resource region and released in `finally`?
5. When permits run out, should tasks wait, retry, time out, or be rejected?
6. Is fairness required, or is throughput the primary priority?
7. Are you trying to limit concurrent operations, or do you actually need a rate limit / bounded queue?
8. Can the virtual-thread executor create more waiting tasks than the system can accept?
9. Have other limits like connection pools, timeouts, and downstream quotas been accounted for?

## 14. Official references

- [Java SE 21 API — `Semaphore`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html): permits, fairness, acquire/release, timed tryAcquire, and memory consistency.
- [Java SE 21 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): executor lifecycle management.
- [Java SE 21 API — `Executors`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html): virtual-thread-per-task executor.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): official virtual threads model in Java 21.

`Semaphore` is well suited for limiting the number of tasks concurrently using a resource at a given moment. Share exactly one semaphore for the scope of the resource being protected, acquire a permit before the work region, and release it in `finally`. Combine `tryAcquire` or timed acquire with a clear wait/rejection policy; use a rate limiter, bounded queue, or connection pool when the actual requirement is limiting frequency, pending work, or connections.
