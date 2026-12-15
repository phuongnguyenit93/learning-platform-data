# Pinning When Blocking Inside synchronized on JDK 21

Virtual threads are designed to pause when waiting on I/O or a blocking operation, yielding their carrier thread so another virtual thread can run. However, on JDK 21, a virtual thread cannot unmount from its carrier if it blocks while executing inside a `synchronized` block or method. This state is called *pinning*.

Pinning does not make a program incorrect in terms of synchronization, but a carrier held by a blocking operation cannot run other virtual threads. If this happens frequently and lasts a long time, throughput can drop and other virtual threads must wait for a free carrier. This is specific to the JDK 21 runtime behavior; starting in JDK 24, JEP 491 eliminated monitor-related pinning when blocking inside `synchronized`. Therefore, read this article with the exact deployed JVM version in mind.

## 1. Virtual Threads and Carrier Threads

A virtual thread is a `Thread` object scheduled by the JVM onto a pool of platform threads. A platform thread currently executing a virtual thread is called a *carrier thread*.

When a virtual thread runs, the JVM mounts it onto a carrier. If the virtual thread performs a blocking operation that can unmount, the JVM pauses the virtual thread and returns the carrier to the scheduler. That carrier can then continue executing another virtual thread while the first task waits on I/O.

```text
Virtual thread A runs on Carrier 1
             |
             v
       Hits blocking operation
             |
             v
     Unmounts from Carrier 1
             |
             v
Carrier 1 is used by scheduler for Virtual thread B
             |
             v
Virtual thread A is remounted when ready to resume
```

The key point is that the number of virtual threads can be much larger than the number of carriers. The ability to unmount when blocking allows a finite number of carriers to serve many waiting virtual threads.

## 2. What Is Pinning in synchronized on JDK 21?

On JDK 21, a virtual thread is pinned to its carrier while executing code inside a `synchronized` block or method. If it performs a blocking operation while still holding the monitor, the virtual thread cannot unmount. The carrier thread is also held during that wait time.

Example illustrated with `Thread.sleep`:

```java
final class ReportService {
    private final Object lock = new Object();

    void generate() throws InterruptedException {
        synchronized (lock) {
            // Virtual thread is holding the monitor.
            // On JDK 21, sleep keeps the carrier held while waiting.
            Thread.sleep(2_000);
        }
    }
}

Thread.ofVirtual().start(() -> {
    try {
        new ReportService().generate();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});
```

`Thread.sleep` is only used to illustrate a blocking point. In real-world applications, the scenarios of concern are usually calling I/O, waiting for a remote service, waiting on a queue, or waiting for a condition while still holding a monitor.

Example of a structure prone to pinning on JDK 21:

```java
synchronized (cacheLock) {
    // Holding the monitor for the entire duration of the network call.
    Response response = httpClient.send(request, bodyHandler);
    cache.put(request.uri(), response);
}
```

If the network call blocks, the virtual thread continues holding `cacheLock` and the carrier cannot be released to run other virtual threads. If hundreds or thousands of tasks pass through this section concurrently and wait for a long time, many carriers can become occupied.

Not every use of `synchronized` causes a problem. A short critical section that only reads/writes in-memory data and does not wait on I/O usually has no noticeable impact. What matters is a blocking operation occurring while the virtual thread is still inside the `synchronized` region.

## 3. Why Does Pinning Affect Scalability?

Virtual threads help scale concurrency by allowing one carrier to alternate running many virtual threads. Pinning negates this benefit for as long as the carrier is held.

Suppose the scheduler has a finite number of carriers. If multiple virtual threads block concurrently while holding monitors:

1. Each pinned virtual thread holds its current carrier.
2. Those carriers cannot switch to running other virtual threads.
3. New virtual threads or virtual threads ready to resume may have to wait for a free carrier.
4. Throughput drops even though much of the actual work is just waiting on I/O.

JDK 21 does not automatically increase the scheduler's parallelism to compensate for pinned carriers. Therefore, frequent and prolonged pinning can reduce concurrent serving capacity. This is a performance and scalability issue, not a syntax error or a `synchronized` memory model bug.

Pinning is also not synonymous with deadlock. If the blocking operation eventually completes, the virtual thread can continue, exit the `synchronized` block, and release the carrier. However, if all carriers are held by long or unbounded waits, other virtual threads may have almost no chance to run.

## 4. Distinguishing Pinning from Monitor Contention

Monitor contention occurs when a thread wants to enter a `synchronized` block while the monitor is held by another thread. Pinning is the state where a virtual thread cannot unmount from its carrier in certain runtime scenarios.

The two concepts are related but not identical:

| Scenario | Meaning |
|---|---|
| Multiple threads enter a short `synchronized` block in turn | There is contention, but not necessarily a prolonged pinning issue |
| Virtual thread performs blocking I/O while holding a monitor on JDK 21 | The virtual thread is pinned; the carrier is held during blocking |
| Virtual thread waits on I/O outside a `synchronized` block | Normally can unmount and return the carrier to the scheduler |
| Virtual thread runs a native method or foreign function | Can be pinned by its own mechanism, even outside `synchronized` |

Do not replace all `synchronized` just because the application uses virtual threads. Find the exact execution paths that block inside a monitor and measure the frequency, pinning duration, and impact on throughput.

## 5. Diagnosing Pinning on JDK 21

JDK 21 provides two main mechanisms to observe pinning: the `jdk.tracePinnedThreads` system property and JDK Flight Recorder (JFR).

### Using jdk.tracePinnedThreads

Launch the application with:

```bash
java -Djdk.tracePinnedThreads=full -jar application.jar
```

Or limit the stack trace to relevant frames:

```bash
java -Djdk.tracePinnedThreads=short -jar application.jar
```

When a virtual thread blocks while pinned, the JDK can print a stack trace indicating the relevant frames, including the frame holding the monitor. From the stack trace, trace back to the application code calling I/O or a blocking operation inside `synchronized`.

`jdk.tracePinnedThreads` is a JDK 21 diagnostic tool. It should not be treated as an application API or relied upon as a long-term monitoring mechanism for newer JDKs.

### Using JDK Flight Recorder

JFR includes the `jdk.VirtualThreadPinned` event. On JDK 21, this event is enabled by default with a 20 ms threshold; the event records cases where a virtual thread is pinned longer than the threshold and the carrier is not released.

You can start a recording along with the application:

```bash
java -XX:StartFlightRecording:filename=virtual-threads.jfr,dumponexit=true \
     -jar application.jar
```

After the recording is created, filter for pinning events:

```bash
jfr print --events jdk.VirtualThreadPinned virtual-threads.jfr
```

The event helps identify the timestamp, duration, and stack trace of pinning cases exceeding the threshold. A very short pinning operation might not appear if it does not exceed the threshold; therefore, the absence of events does not prove the application has never pinned.

### Investigation Workflow

1. Confirm the process is actually running JDK 21, not just checking the compiler version.
2. Enable `jdk.tracePinnedThreads=full` in a reproduction environment or capture JFR under realistic load.
3. Look for stack traces with `synchronized` frames wrapping a blocking operation.
4. Determine frequency and duration; prioritize code paths that are both frequent and slow-waiting.
5. Test changing lock scope or synchronization mechanism in a test environment and compare throughput, latency, and held carriers.

## 6. How to Reduce Pinning in JDK 21 Applications

The goal is to avoid holding a monitor while waiting on an operation that may take a long time. There are several implementation approaches depending on the invariants the application needs to protect.

### Shortening the synchronized Block

If possible, take a snapshot of the needed data inside the `synchronized` block, perform I/O outside the monitor, and synchronize again to update state:

```java
final class ProfileService {
    private final Object lock = new Object();
    private Profile cachedProfile;

    Profile refresh() throws IOException {
        String userId;
        synchronized (lock) {
            userId = cachedProfile.userId();
        }

        // I/O performed outside the monitor.
        Profile fresh = loadFromRemoteService(userId);

        synchronized (lock) {
            cachedProfile = fresh;
            return cachedProfile;
        }
    }

    private Profile loadFromRemoteService(String userId) throws IOException {
        // Call remote service.
        return fetchProfile(userId);
    }
}
```

This avoids holding `lock` while calling the service. However, data may change between the two `synchronized` regions. The application needs to recheck version, state, or update conditions before writing the result if multiple concurrent requests occur.

Do not mechanically move I/O outside the lock if the business operation requires atomicity across the entire read-call-update sequence. Identify the invariants before changing the synchronization scope.

### Using ReentrantLock When the Lock Must Be Held Across Blocking Operations

If the logic truly needs to hold a lock while performing a blocking operation, `ReentrantLock` can be considered on JDK 21. When a virtual thread parks while holding a `ReentrantLock`, the locking mechanism in `java.util.concurrent` allows the virtual thread to unmount from its carrier; this avoids the monitor-related pinning of `synchronized`.

```java
import java.util.concurrent.locks.ReentrantLock;

final class RemoteUpdater {
    private final ReentrantLock lock = new ReentrantLock();

    void update() throws IOException {
        lock.lock();
        try {
            callBlockingService();
            updateLocalState();
        } finally {
            lock.unlock();
        }
    }

    private void callBlockingService() throws IOException {
        // Potentially blocking I/O.
    }

    private void updateLocalState() {
        // Update data protected by the lock.
    }
}
```

Always release the lock in `finally`. If appropriate for the business logic, use `lockInterruptibly()` to allow the thread to be interrupted while waiting to acquire the lock. `ReentrantLock` does not automatically make the I/O operation cancellable; it only changes the locking mechanism so the virtual thread can unmount when parked.

Only replace `synchronized` in locations identified as causing significant pinning on JDK 21. `synchronized` remains a simple, safe synchronization mechanism well-suited for short critical sections.

### Using Semaphore to Limit Resource Access

If the purpose of the `synchronized` block is to limit the number of concurrent calls to a service or resource, `Semaphore` typically expresses the intent more clearly than holding a monitor across the entire I/O duration:

```java
import java.util.concurrent.Semaphore;

final class RemoteClient {
    private final Semaphore permits = new Semaphore(20);

    Response call(Request request) throws IOException, InterruptedException {
        permits.acquire();
        try {
            return sendRequest(request);
        } finally {
            permits.release();
        }
    }

    private Response sendRequest(Request request) throws IOException {
        // Potentially blocking I/O.
        return performRemoteCall(request);
    }
}
```

`Semaphore` limits concurrent operations without requiring an object monitor to be held across I/O. Choose the permit count based on the actual capacity of the service or connection pool. If only a small in-memory update needs protection, `synchronized` or a simple lock remains more appropriate.

## 7. Cases Not Solved by ReentrantLock Alone

JDK 21 also experiences pinning when a virtual thread executes a native method or foreign function. This is a separate cause, independent of whether the code is inside a `synchronized` block.

If a stack trace shows a virtual thread pinned inside JNI or the Foreign Function and Memory API, replacing `synchronized` with `ReentrantLock` will not resolve the native frame holding the carrier. Consider the duration of the native call, splitting it up, or offloading calls to a controlled pool of platform threads if the native library can block for a long time.

Additionally, pinning is not the only reason virtual threads might not achieve expected throughput. CPU-bound workloads, lock contention, connection pool limits, remote service limits, or unmountable I/O can also create bottlenecks. Always correlate stack traces and metrics before changing the synchronization design.

## 8. Difference from JDK 24: synchronized No Longer Causes Monitor-Related Pinning

JEP 491 (*Synchronize Virtual Threads without Pinning*) was integrated in JDK 24. This change allows virtual threads to unmount from their carrier when blocking inside a `synchronized` block or method while preserving Java's synchronization semantics. As a result, the recommendation to replace `synchronized` with `ReentrantLock` solely to avoid monitor-related pinning is no longer necessary on JDK 24 and later.

| Runtime | Blocking in `synchronized` | Pinning Causes Still Cited by Oracle |
|---|---|---|
| JDK 21 | Can pin the virtual thread to its carrier | `synchronized`, native methods, and foreign functions |
| JDK 22–23 | Still has monitor-related pinning | `synchronized`, native methods, and foreign functions |
| JDK 24 and later | No longer pins solely for holding a monitor in `synchronized` | Native methods and foreign functions |

JEP 491 changes how the runtime implements monitors so virtual threads can unmount; it does not remove mutual exclusion, reentrancy, or the happens-before relationship of `synchronized`. Therefore, there is no need to rewrite valid `synchronized` regions simply because of a JDK upgrade.

This also means code compiled with `--release 21` but executed on JDK 24+ receives the new runtime behavior. `--release 21` sets the API/language/bytecode level at compile time; it does not restore the JDK 21 runtime pinning behavior. When investigating production, verify which JDK is actually running the process.

## 9. Checklist for Evaluating Pinning on JDK 21

- [ ] Confirmed the application actually runs on JDK 21.
- [ ] Determined whether virtual threads perform blocking operations while inside a `synchronized` block/method.
- [ ] Distinguished monitor-related pinning from pinning in native methods/foreign functions.
- [ ] Used `jdk.tracePinnedThreads` or JFR to gather evidence.
- [ ] Evaluated frequency and duration, rather than relying on a single stack trace.
- [ ] Considered moving I/O outside `synchronized` blocks when invariants allow.
- [ ] Considered `ReentrantLock` only when a lock must be held across blocking and pinning is confirmed on JDK 21.
- [ ] Considered `Semaphore` if the real goal is limiting concurrency to a resource.
- [ ] Re-measured throughput and latency after making changes.
- [ ] Checked the deployment JDK runtime; did not mechanically apply JDK 21 recommendations to JDK 24+.

## References

- [Virtual Threads — Java SE 21 Guide](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): mount/unmount, pinning scenarios on JDK 21, diagnosing with JFR and `jdk.tracePinnedThreads`.
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444): virtual thread design, carrier threads, monitor pinning, and scheduler limits in JDK 21.
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): monitor implementation change starting in JDK 24 allowing virtual threads to unmount when blocking in `synchronized`.
- [Virtual Threads — Java SE 24 Guide](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): pinning description after JEP 491; native methods and foreign functions can still pin virtual threads.
- [Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html): confirms JEP 491 as a JDK 24 change.
