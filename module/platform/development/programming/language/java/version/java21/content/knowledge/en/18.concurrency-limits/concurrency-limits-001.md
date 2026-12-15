# Decoupling Task Count from Active Resource Limits

## Objective

Java 21 virtual threads allow creating a lightweight thread per task, even when many tasks are waiting on I/O. The ability to create many tasks does not mean an application should allow all of them to access a database, HTTP service, or a finite resource simultaneously. Every dependency still has its own connection limits, concurrent request limits, and processing capacity.

Therefore, two questions must be separated:

- How many tasks is the application accepting or holding pending?
- How many tasks are allowed to use a specific resource concurrently?

This lesson shows how to limit the number of operations inside a resource-usage region using `Semaphore`, combined with connection pools, timeouts, admission control, and backpressure. The APIs used are stable in Java 21; no preview features need to be enabled.

## 1. Task count is not the number of resources in use

One request can spawn multiple independent tasks. With `Executors.newVirtualThreadPerTaskExecutor()`, each submitted task can run on its own virtual thread. This executor is convenient for the one-task-per-virtual-thread model, but it is not a pool with a bounded number of workers.

For example, a service receives 1,000 requests at the same time. Each request calls a partner API. The application can create 1,000 virtual threads, but the partner only allows up to 30 in-flight requests. If all 1,000 tasks send outbound requests together, the application may receive overload errors, timeouts, or get rate-limited by the partner.

Distinguish these concepts:

| Concept | Meaning | Example |
|---|---|---|
| Task concurrency | Number of tasks executing or waiting to complete | 1,000 requests being processed |
| Resource concurrency | Number of tasks holding or using a specific resource | At most 30 in-flight partner API calls |
| Admission limit | Amount of work allowed to enter the system or a processing region | At most 200 accepted requests |
| Rate limit | Number of calls allowed within a time interval | At most 100 requests per second |

These limits solve different problems. A resource concurrency limit does not automatically bound the total number of waiting tasks; a rate limit does not necessarily bound the number of concurrently running requests; and the number of virtual threads is not a database connection budget.

## 2. Why do virtual threads still need resource limits?

Virtual threads reduce the cost of maintaining threads while waiting. When a virtual thread performs a JVM-supported blocking operation, it can yield its carrier thread so the carrier can serve another virtual thread. That improves concurrency, but does not increase a dependency's capacity.

For example, if a database only has 40 connections in its pool, 500 virtual threads cannot simultaneously use 500 connections from that pool. The remaining tasks must wait to acquire a connection. If wait time is uncontrolled, the number of waiting tasks can grow, retaining memory and increasing request latency.

Resources that commonly need separate limits:

- Connections to a database or message broker.
- Concurrent requests sent to a partner API.
- Tasks accessing a service with a fixed quota or processing capacity.
- Read/write operations against a file system or device with limits.
- Tasks using an in-process resource that cannot be safely shared.

Do not solve everything by reducing the number of virtual threads. Identify which resource is the bottleneck and place a limit directly at the boundary where that resource is used.

## 3. Using `Semaphore` to limit concurrent operations

`Semaphore` manages a number of permits. A task must acquire a permit before entering the resource-usage region; when finished, the task releases the permit so another task can proceed.

Example limiting up to 20 calls to a service:

```java
import java.util.concurrent.Semaphore;

class PartnerService {
    private static final Semaphore CALL_LIMIT = new Semaphore(20);

    static String call(String request) throws InterruptedException {
        CALL_LIMIT.acquire();
        try {
            return invokePartner(request);
        } finally {
            CALL_LIMIT.release();
        }
    }

    private static String invokePartner(String request) {
        // Replace with actual service call.
        return "Processed: " + request;
    }
}
```

With 20 permits, at most 20 tasks can be inside `invokePartner()` at the same time. The 21st task onward must wait on `acquire()` until a permit is returned.

The `try/finally` block is critical. A permit must be released whether the operation succeeds or throws an exception. If `release()` is only called at the end of the success path, an error can permanently leak a permit and gradually reduce the service's processing capacity.

Only call `release()` after acquiring a permit. If `acquire()` is interrupted before obtaining a permit, you must not release a permit that the task does not own.

## 4. Using `tryAcquire()` to bound wait time

`acquire()` can wait indefinitely. In online request handling, you usually also need to bound the time spent waiting for a permit. `tryAcquire(timeout, unit)` waits at most the specified duration and returns `false` if no permit is obtained.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

class TimedPartnerService {
    private static final Semaphore CALL_LIMIT = new Semaphore(20);

    static String call(String request)
            throws InterruptedException, TimeoutException {
        boolean acquired = CALL_LIMIT.tryAcquire(250, TimeUnit.MILLISECONDS);
        if (!acquired) {
            throw new TimeoutException("Service is overloaded");
        }

        try {
            return invokePartner(request);
        } finally {
            CALL_LIMIT.release();
        }
    }

    private static String invokePartner(String request) {
        return "Processed: " + request;
    }
}
```

If a permit is not acquired within 250 ms, the task exits the dependency-calling flow and can be mapped to an appropriate response, such as HTTP `503 Service Unavailable` or an overload error per the API contract. Do not let a request wait indefinitely just for permission to start an operation that is already overloaded.

`tryAcquire()` does not replace timeouts on the network or database call once the permit has been granted. Configure timeouts for the I/O operation itself and always release the permit in `finally` when the operation ends.

## 5. Scoping the exact resource-usage region

Permits should be held for the exact duration that the resource is actually in use. Do not acquire a permit too early and then perform unrelated preparation steps, as that reduces the dependency's serving capacity.

```java
import java.util.concurrent.Semaphore;

class ResourceBoundaryExample {
    private static final Semaphore DATABASE_WORK = new Semaphore(12);

    static Report createReport(String userId) throws InterruptedException {
        ReportRequest request = validateAndPrepare(userId);

        DATABASE_WORK.acquire();
        try {
            return queryDatabaseAndBuildReport(request);
        } finally {
            DATABASE_WORK.release();
        }
    }

    record ReportRequest(String userId) {
    }

    record Report(String content) {
    }

    private static ReportRequest validateAndPrepare(String userId) {
        return new ReportRequest(userId);
    }

    private static Report queryDatabaseAndBuildReport(ReportRequest request) {
        return new Report("Report for " + request.userId());
    }
}
```

In the example, request validation and preparation happen before acquiring the permit. The permit is only held during the section that needs protection. If post-query processing no longer uses the database, release the permit right after fetching the data instead of holding it throughout the entire response-building process.

With a connection pool, acquiring a connection is itself a mechanism that limits the number of physical connections. Do not mechanically add a semaphore of the same size if it does not enforce an additional real constraint; double limiting can reduce throughput and make wait-time analysis confusing.

## 6. Combining virtual threads with resource limits

A common pattern is to create a virtual thread per request or task, while using a semaphore to limit the number of operations allowed into a dependency:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

class VirtualThreadsWithBulkhead {
    private static final Semaphore PARTNER_LIMIT = new Semaphore(25);

    public static void main(String[] args) {
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 1; i <= 100; i++) {
                int requestId = i;
                executor.submit(() -> process(requestId));
            }
        }
    }

    private static void process(int requestId) {
        boolean acquired = false;
        try {
            acquired = PARTNER_LIMIT.tryAcquire(500, TimeUnit.MILLISECONDS);
            if (!acquired) {
                System.out.println("Rejected request " + requestId + " due to overload");
                return;
            }

            callPartner(requestId);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            if (acquired) {
                PARTNER_LIMIT.release();
            }
        }
    }

    private static void callPartner(int requestId) throws InterruptedException {
        // Simulate partner service usage duration.
        Thread.sleep(200);
        System.out.println("Completed request " + requestId);
    }
}
```

In this example, many virtual threads can exist, but at most 25 tasks are inside `callPartner()` simultaneously. A virtual thread waiting for a permit does not need to hold a dedicated platform thread for the entire wait when using JVM-supported synchronization operations.

This is a form of *bulkhead*: containing a dependency's failure or overload to its own scope, allowing other parts of the application to keep working. You can create separate semaphores for each service so one slow partner does not exhaust the capacity for calling other dependencies.

This example only illustrates the limiting mechanism at the dependency. In a real server, you should not submit unbounded tasks from a loop or accept unbounded requests; you need admission control and a limit on the amount of work held in the system.

## 7. Distinguishing in-flight limits from rate limits

A semaphore limits the number of operations occurring at the same point in time. It does not directly limit the number of calls per second.

For example, if an API responds in 10 ms and a semaphore has 10 permits, the system can complete many batches of 10 requests in one second. The total requests per second can be much higher than 10.

| Mechanism | Limit | Example |
|---|---|---|
| `Semaphore` | Number of in-flight operations | At most 20 concurrent calls |
| Rate limiter | Number of calls within a unit of time | At most 100 calls per second |
| Connection pool | Number of concurrently leased connections | At most 30 database connections |
| Admission control | Number of requests/tasks accepted into the system | At most 200 active or waiting requests |

If a partner enforces both "no more than 20 concurrent requests" and "no more than 100 requests per second," two separate mechanisms are needed: a semaphore for concurrency and a rate limiter for rate. A semaphore cannot replace a time-based quota.

## 8. Limiting accepted tasks and backpressure

A semaphore placed around a dependency call only limits the tasks actively using the dependency. Remaining tasks can still exist and wait for a permit. If incoming request volume rises continuously, the number of waiting virtual threads can also grow and consume memory.

Therefore, the system also needs limits at the work-admission boundary:

- Limit the number of active requests at the server or gateway.
- Use a bounded-capacity queue when tasks must be queued.
- Reject early or return an overload status when the system reaches its limit.
- Apply timeouts for queue wait and permit wait times.
- Throttle request acceptance rate if upstream can send faster than processing capacity.

Do not use an unbounded queue to hide an overloaded dependency. A queue only increases wait time and memory usage; it does not increase the processing capacity of the backend system.

### Example of admission limiting with a semaphore

A semaphore at the ingress boundary can limit how many requests the application holds at once. `tryAcquire()` does not wait and lets you reject immediately when capacity is full:

```java
import java.util.concurrent.Semaphore;

class RequestAdmission {
    private static final Semaphore REQUEST_SLOTS = new Semaphore(200);

    static boolean tryHandle(Runnable requestWork) {
        if (!REQUEST_SLOTS.tryAcquire()) {
            return false; // Caller can return HTTP 503 or 429 per contract.
        }

        try {
            requestWork.run();
            return true;
        } finally {
            REQUEST_SLOTS.release();
        }
    }
}
```

In this example, at most 200 requests are admitted into the processing region. The permit is held until request handling finishes. With an asynchronous server, tie the permit release to the actual completion callback of the request, not right when a method merely registers background work.

Admission limits and dependency limits typically have different values. For instance, an application might accept up to 200 requests while allowing only 25 requests to call a partner API simultaneously.

## 9. Connection pools as specialized resource limits

For databases, the connection pool is normally where concurrent connections are controlled. Maximum pool size configuration must be based on database capacity and the total number of applications sharing that database.

If each application instance has a pool of up to 30 connections and the system runs 5 instances, the total number of connections can reach 150, excluding other services, batch jobs, and administrative connections. Calculate the system-wide connection total before choosing pool size.

A local semaphore around queries can be helpful if you need to cap heavy queries below the pool's connection count, but it does not replace the connection pool. The connection pool still manages allocating, reusing, and closing connections; the semaphore only controls how many tasks enter the protected business region.

Avoid holding a connection while doing work that does not need the database, such as calling a partner API or waiting on a user. Acquire the connection right before the query, finish the transaction, and return the connection as soon as possible.

## 10. Local limits vs. cluster-wide limits

The `Semaphore` in the examples is an object within a single JVM. If a service has multiple instances, each instance has its own semaphore. For example, 4 instances each allowing 25 concurrent calls can generate 100 total calls to the dependency.

Therefore:

- If the dependency's limit is per client instance, a local semaphore may be appropriate.
- If the dependency has a total quota across the entire service or tenant, budget permits across all instances.
- You can divide the total quota into a fixed budget per instance, or use centralized coordination/quota management if you need to enforce cluster-wide limits under dynamic scaling.
- When increasing the replica count, recalculate the total connections and in-flight requests that may be generated.

Do not claim a local semaphore protects a system-wide quota. The scope of enforcement must match the scope of the quota enforced by the dependency.

## 11. How to choose the permit count?

There is no single number that fits every application. Initial values should be based on:

1. Concurrency or connection limits published by the dependency.
2. Total number of instances and other clients sharing the same dependency.
3. Actual response time and latency variance.
4. Target throughput and peak load.
5. Headroom for handling bursts, retries, or operational tasks.

Little's Law is commonly used to estimate the average number of in-flight items:

\[
L = \lambda \times W
\]

Where:

- `L` is the average number of work items in the system.
- `λ` is the average throughput, in work items per second.
- `W` is the average time a work item spends in the system, in seconds.

For example, if a dependency handles an average of 40 requests per second and average processing time is 0.5 seconds, the average number of in-flight requests under steady state is around 20. This is only a reference point; measure p95/p99 latency, bursts, actual dependency limits, and load from other clients before setting permits.

Monitor active permits, waiting tasks, permit wait times, rejection counts, timeouts, dependency errors, and latency. Adjust limits based on real load data, not solely on CPU core count or virtual thread count.

## 12. Fairness and weighted permits

By default, `Semaphore` does not guarantee FIFO ordering among tasks waiting for a permit. If a fairer policy is required, you can create a semaphore in fair mode:

```java
import java.util.concurrent.Semaphore;

class FairSemaphoreExample {
    private static final Semaphore FAIR_LIMIT = new Semaphore(10, true);
}
```

A fair semaphore prioritizes longer-waiting threads when granting permits in queue order. This can reduce the risk of some tasks being repeatedly bypassed, though it may reduce throughput under certain workloads. Enable fairness only when business requirements demand strict wait ordering and you have measured its impact.

A semaphore can also grant multiple permits to one operation using `acquire(n)` and `release(n)`. This is useful when tasks consume varying amounts of a resource, provided you ensure the exact number of permits released matches the number acquired and is always released in `finally`. For typical connection limiting, one operation usually needs only one permit.

## 13. Common pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming virtual-thread-per-task executor limits concurrency | Can trigger too many simultaneous calls to a dependency | Set an explicit limit with a semaphore or resource pool |
| Acquiring a permit but forgetting `release()` on exception | Permits are leaked permanently, capacity shrinks over time | Wrap the operation in `try/finally` |
| Calling `release()` without having acquired a permit | Permit count grows beyond the intended limit | Only release when acquisition succeeded |
| Waiting indefinitely with `acquire()` in requests | Requests may hold waiting tasks for too long | Use `tryAcquire(timeout, unit)` and deadlines |
| Holding a permit while doing unrelated work | Reduces dependency throughput | Narrow the protected region |
| Using a semaphore instead of a connection pool | Fails to manage connection lifecycle | Use a connection pool for connections; semaphores only for extra application-level limits |
| Confusing concurrency limits with rate limits | Can still exceed requests-per-second quotas | Combine with a rate limiter when the dependency has time-based quotas |
| Using a local semaphore for a cluster-wide quota | Aggregate load across instances exceeds the limit | Partition quota across instances or use centralized coordination |
| Limiting only the dependency without limiting admission | Many tasks still queue up and consume memory | Add request limits, bounded queues, and backpressure |

## 14. Concurrency limit design checklist

Before deploying limits to production, verify:

1. Have you identified the exact resource to protect and the scope of its quota?
2. Is the limit controlling in-flight tasks, accepted requests, or request rate?
3. Does the semaphore or connection pool permit/connection count account for the total number of instances?
4. Do all exit paths from the resource-usage region release the permit exactly once?
5. Are there timeouts both for waiting on a permit and for the I/O operation itself?
6. Is there a limit on waiting tasks or an early-rejection mechanism?
7. Are there metrics for permits in use, wait time, rejections, and dependency latency?
8. When scaling instances, does the total concurrency budget still stay within quota?
9. Have limits been validated under realistic load with sufficient headroom for bursts?

## Conclusion

The number of virtual threads or created tasks should not directly dictate how many operations are allowed to use a dependency. Use `Semaphore` to bound in-flight regions, connection pools to manage connections, rate limiters to control call rates over time, and admission control to bound accepted work. Combine timeouts, backpressure, and metrics so tasks do not wait indefinitely. Finally, determine whether a limit applies within a single JVM or cluster-wide; a local semaphore alone cannot enforce a system-wide quota.
