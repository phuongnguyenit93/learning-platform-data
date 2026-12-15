# Keeping synchronized for Appropriate Critical Sections Instead of Blanket Replacement

`synchronized` remains a valid and useful synchronization mechanism in Java 21. It protects critical sections using an object's monitor, ensuring only one thread at a time executes code protected by the same monitor, while establishing a memory visibility relationship between an unlock operation and a subsequent lock on the same monitor.

When introducing virtual threads into an application, note a version-specific limitation: on JDK 21–23, a virtual thread can be pinned to its carrier platform thread when blocked while executing inside a `synchronized` region. This can reduce scalability if blocking happens frequently and lasts a long time. However, starting in JDK 24, JEP 491 changed how the runtime handles monitors so virtual threads can yield their carrier when blocking in `synchronized`; thus, monitor pinning warnings are no longer a reason for blanket replacement of `synchronized` on newer JDKs.

The right approach is to keep `synchronized` for short critical sections that properly protect shared state, and only consider `ReentrantLock` when specific synchronization features are required or when measurements on the target runtime show an actual problem.

## 1. What Does synchronized Protect?

The `synchronized` keyword uses a monitor associated with an object. A thread must acquire ownership of the monitor before executing the body of a `synchronized` block or `synchronized` method. If another thread holds that monitor, the current thread must wait until the monitor is released.

Example:

```java
class Counter {
    private int value;

    public synchronized int incrementAndGet() {
        return ++value;
    }

    public synchronized int currentValue() {
        return value;
    }
}
```

Both methods synchronize on the monitor of the same `Counter` instance. While one thread runs `incrementAndGet()`, another thread cannot concurrently execute another `synchronized` method on that same instance.

A dedicated lock object can be used to express the synchronization scope clearly:

```java
class Inventory {
    private final Object lock = new Object();
    private int available;

    Inventory(int initialStock) {
        available = initialStock;
    }

    boolean reserve(int quantity) {
        synchronized (lock) {
            if (quantity <= 0 || available < quantity) {
                return false;
            }

            available -= quantity;
            return true;
        }
    }

    int available() {
        synchronized (lock) {
            return available;
        }
    }
}
```

In this example, checking the quantity and deducting inventory sit inside the same critical section. If these two operations were separated outside the monitor, two threads could read the same inventory count and both decide there is enough stock, leading to overselling.

## 2. The Guarantees of synchronized Remain Valid

`synchronized` does more than prevent two threads from running concurrently inside the same critical section. It also provides memory guarantees under the Java Memory Model.

When a thread releases a monitor, writes before the release have a *happens-before* relationship with another thread's subsequent acquisition of the same monitor. As a result, the thread acquiring the lock can observe changes made before the lock was released.

In addition:

- Monitors are reentrant: a thread holding a monitor can re-enter a `synchronized` block/method using the same monitor.
- Monitors are automatically released when exiting a `synchronized` block, even when exiting due to an exception.
- A `synchronized` instance method locks the current object's monitor (`this`); a `synchronized` static method locks the corresponding `Class` object's monitor.
- Threads coordinate with one another only if they lock the same monitor.

These characteristics make `synchronized` well-suited for short in-memory state updates with clear invariants.

Do not replace `synchronized` with a `volatile` variable just to drop the monitor. `volatile` provides visibility and ordering guarantees for single variable reads/writes, but does not turn a sequence such as "check-then-update" into an atomic operation. For invariants involving multiple fields or multiple steps, a lock or an appropriate concurrent structure is still required.

## 3. Pinning in Java 21–23

A virtual thread can normally unmount from its carrier platform thread when performing a runtime-supported blocking operation. The carrier can then run another virtual thread. This mechanism enables a large number of virtual threads to share a small pool of platform threads.

In JDK 21–23, a virtual thread is pinned while executing code inside a `synchronized` method or `synchronized` block. When a blocking operation occurs during pinning, the virtual thread cannot yield its carrier as usual. The carrier remains held until the virtual thread resumes and exits the pinning condition.

Example to watch out for when running on JDK 21–23:

```java
class RemoteConfig {
    private final Object lock = new Object();

    String load() throws Exception {
        synchronized (lock) {
            // May wait on network while holding the monitor.
            return callRemoteService();
        }
    }

    private String callRemoteService() throws Exception {
        // Represents a potentially blocking I/O operation.
        Thread.sleep(500);
        return "configuration";
    }
}
```

If many virtual threads frequently enter this method and wait inside the `synchronized` region, carrier platform threads can be held during the wait. When this occurs frequently, the number of carriers available for other virtual threads decreases and throughput can suffer.

Two cases must be distinguished:

- **Holding a monitor in a short code region that only manipulates in-memory data:** typically does not cause significant pinning issues because there is no prolonged blocking operation requiring unmounting.
- **Performing blocking operations while inside a `synchronized` region:** on JDK 21–23 this can hold the carrier for the entire blocking duration and impact scalability.

Therefore, seeing the `synchronized` keyword in a Java 21 application does not mean you must replace it. Inspect what the critical section does, whether it blocks, how often it runs, and how long the monitor is held.

## 4. Change Starting in JDK 24: synchronized No Longer Causes Monitor-Related Pinning

JEP 491 — *Synchronize Virtual Threads without Pinning* was integrated in JDK 24. This change allows a virtual thread blocked inside a `synchronized` method or `synchronized` block to yield its carrier platform thread so the runtime can run another virtual thread.

Thus, the version differences can be summarized as follows:

| Behavior | JDK 21–23 | JDK 24 and Later |
|---|---|---|
| Virtual thread blocks inside a `synchronized` method/block | Can pin carrier | Can unmount and yield carrier |
| Replacing `synchronized` solely to avoid monitor pinning | May need consideration if pinning is frequent and prolonged | No longer needed for monitor pinning reasons |
| `synchronized` protects mutual exclusion and visibility | Yes | Yes |
| Monitor contention and long lock hold times | Still causes other threads to wait | Still causes other threads to wait |
| Pinning due to native methods or foreign functions | Can occur | Can still occur |

JEP 491 removes nearly all monitor-induced pinning cases; it does not mean every pinning scenario disappears. Native methods and foreign functions can still keep a virtual thread attached to its carrier. Moreover, yielding the carrier does not release the monitor: other threads must still wait if they need the same monitor currently held.

This is an important point when maintaining applications: if the application is deployed on JDK 24 or later, do not mechanically apply the older advice "replace `synchronized` with `ReentrantLock` to avoid pinning." Identify the running runtime version and the real reason a change is needed.

## 5. Keeping synchronized for Short Critical Sections

For shared in-memory data, `synchronized` is often the simplest and clearest choice. The critical section should cover operations that must execute as one consistent unit, for example:

- Checking a condition and updating a balance.
- Adding or removing elements in a non-thread-safe data structure.
- Updating multiple fields that must maintain a joint invariant.
- Taking a consistent snapshot of internal state.

Example:

```java
class Account {
    private final Object lock = new Object();
    private long balance;

    boolean withdraw(long amount) {
        synchronized (lock) {
            if (amount <= 0 || balance < amount) {
                return false;
            }

            balance -= amount;
            return true;
        }
    }

    long balance() {
        synchronized (lock) {
            return balance;
        }
    }
}
```

Both checking and deducting funds lie inside the same critical section. This is short work operating on in-memory state without waiting on external services. Using `synchronized` expresses the invariant directly.

Do not pull unrelated operations into the critical section. For instance, synchronous file logging, HTTP calls, database queries, or waiting for user responses typically do not belong inside a monitor protecting internal state.

## 6. Separating I/O from synchronized Regions When Possible

A good design is locking only to take a snapshot or update state, while performing I/O outside the critical section.

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

class ConfigService {
    private final Object lock = new Object();
    private final HttpClient client = HttpClient.newHttpClient();

    private HttpRequest currentRequest;
    private long version;
    private String lastResponse;

    void updateRequest(HttpRequest request) {
        synchronized (lock) {
            currentRequest = request;
            version++;
        }
    }

    String refresh() throws Exception {
        HttpRequest requestSnapshot;
        long versionSnapshot;

        synchronized (lock) {
            requestSnapshot = currentRequest;
            versionSnapshot = version;
        }

        if (requestSnapshot == null) {
            return null;
        }

        HttpResponse<String> response = client.send(
                requestSnapshot,
                HttpResponse.BodyHandlers.ofString()
        );

        synchronized (lock) {
            if (versionSnapshot == version) {
                lastResponse = response.body();
            }
            return lastResponse;
        }
    }
}
```

Reading the request and version is protected by the monitor. The HTTP request runs outside the monitor so the lock is not held while waiting on the network. Once the response arrives, the code reacquires the lock to update state; the version check prevents overwriting with results from a stale request if the configuration changed while I/O was in flight.

This pattern can alter semantics if business logic genuinely requires holding the lock across the entire I/O operation. When splitting critical sections, re-verify invariants, update ordering, and stale-result handling; do not simply move code outside the lock without verifying concurrent correctness.

## 7. When Should You Consider ReentrantLock?

`ReentrantLock` belongs to `java.util.concurrent.locks` and also provides a reentrant lock. It offers additional control capabilities that `synchronized` does not provide directly:

- `lockInterruptibly()`: wait to acquire the lock while remaining responsive to interruption.
- `tryLock()`: attempt to acquire the lock without waiting indefinitely.
- `tryLock(timeout, unit)`: wait for a bounded time.
- Ability to select fairness mode at construction time.
- Ability to create multiple `Condition`s for different wait-condition groups.

Example:

```java
import java.util.concurrent.locks.ReentrantLock;

class SharedState {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    int updateAndRead() {
        lock.lock();
        try {
            value++;
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

The `finally` block is critical: if code inside the locked region throws an exception, the lock must still be released. With `synchronized`, releasing the monitor happens automatically upon exiting the block; with `ReentrantLock`, the programmer must call `unlock()` the exact number of times it was locked.

Choose `ReentrantLock` when the application truly needs timed/interruptible acquisition, fairness, multiple `Condition`s, or a synchronization requirement that intrinsic monitors do not conveniently satisfy. In applications running on JDK 21–23, it can also be an option for a long, frequent blocking region confirmed to cause pinning, if redesigning to move I/O outside the critical section is not feasible.

Do not replace all `synchronized` with `ReentrantLock` simply because this API has more features. Every extra feature also increases lock-management responsibility and the risk of forgetting `unlock` or creating inconsistent lock ordering.

## 8. Do Not Confuse Pinning with Lock Contention

Pinning and lock contention are two distinct issues:

- **Pinning:** a virtual thread cannot unmount from its carrier while in a pinning condition; the carrier platform thread is held.
- **Lock contention:** multiple threads want the same lock, but only one thread can own the monitor/lock at a time; the remaining threads must wait.

JDK 24 resolves monitor-related pinning for virtual threads, but does not eliminate lock contention. If a thread holds a monitor for several seconds, other threads needing that monitor must still wait for several seconds. Even though carriers can be freed in newer JDKs, lock wait times and throughput for the protected data can still be impacted.

Therefore, the following principles remain valid on every version:

1. Keep critical sections short and clearly scoped.
2. Avoid calling uncontrolled external code while holding a lock whenever possible.
3. Avoid acquiring multiple objects' locks in inconsistent orders.
4. Do not hold locks while waiting on users, networks, or services with uncontrolled latency.
5. Measure contention and latency before changing the synchronization mechanism.

## 9. Diagnosing Pinning by JDK Version

On JDK 21, JDK Flight Recorder (JFR) provides the `jdk.VirtualThreadPinned` event. This event is enabled by default with a 20 ms threshold in the default configuration. You can record JFR and inspect events with the command:

```bash
jfr print --events jdk.VirtualThreadPinned recording.jfr
```

In JDK 21–23, the system option `-Djdk.tracePinnedThreads=full` or `-Djdk.tracePinnedThreads=short` can print a stack trace when a virtual thread blocks in a pinned state. This is a version-specific diagnostic tool; this option is no longer supported starting in JDK 24.

On JDK 24 and later, JFR remains useful for observing remaining pinning cases, such as when a virtual thread executes a native method or foreign function. When reading results, inspect stack traces, durations, frequencies, and associated carriers; an isolated event does not automatically prove the locking mechanism must be changed.

Check the actual runtime running the application. Code compiled with JDK 21 can be deployed on a newer JDK, and pinning behavior depends on the runtime JDK, not merely the source level or bytecode target.

## 10. Decision Process for Whether to Replace synchronized

| Situation | Recommended Action |
|---|---|
| Short critical section, only reads/writes in-memory state | Keep `synchronized` if it accurately expresses the invariant |
| I/O or blocking operations inside `synchronized` and application runs on JDK 21–23 | Prefer separating I/O from the lock; if impossible, measure pinning and consider `ReentrantLock` for that exact region |
| Application runs on JDK 24+ and the only reason to change is monitor pinning | Keep `synchronized`; JEP 491 has addressed this case |
| Need timed lock, interruptible lock, or multiple `Condition`s | Consider `ReentrantLock` |
| High contention even without pinning | Shorten critical sections, reduce state sharing, or redesign data structures |
| Pinning originates from native/foreign functions | Investigate the native/foreign code and call pattern; swapping `synchronized` will not solve that pinning |

A practical workflow:

1. Identify the production environment's JDK runtime.
2. Identify what data and invariants the monitor protects.
3. Check whether the critical section contains I/O, native calls, or blocking operations.
4. On JDK 21–23, use JFR or appropriate diagnostic tools to determine whether pinning is frequent and prolonged.
5. If possible, move blocking operations outside the monitor and lock only while reading/writing state.
6. If separation is not possible, evaluate `ReentrantLock` in the exact required region and keep `unlock()` in `finally`.
7. On JDK 24 and later, do not refactor solely to dodge monitor pinning; continue optimizing contention and any remaining pinning causes.

## 11. Common Mistakes

| Misconception or Bad Practice | Why It Is Unsuitable | How to Handle |
|---|---|---|
| Replacing every `synchronized` with `ReentrantLock` | Increases lock-management complexity without necessary benefit | Keep `synchronized` for appropriate critical sections |
| Assuming `synchronized` always pins virtual threads on all JDKs | Monitor-related pinning has been addressed since JDK 24 | Check the runtime and distinguish JDK 21–23 from JDK 24+ |
| Holding a monitor during network or database calls | Prolongs the locked region; JDK 21–23 can also pin carriers | Separate I/O from the critical section if invariants permit |
| Thinking `ReentrantLock` removes all pinning | Native/foreign calls can still pin virtual threads | Inspect JFR and stack traces to identify pinning sources |
| Replacing locks with `volatile` for multi-step operations | `volatile` does not protect a check-and-update sequence as an atomic unit | Use an appropriate monitor, lock, or atomic operation |
| Forgetting `unlock` when using `ReentrantLock` | Other threads can wait indefinitely | Always place `unlock` in `finally` |
| Thinking JEP 491 eliminates lock contention | Threads must still wait for a monitor held by another thread | Shorten lock hold times and reduce contention |

## 12. Principles for Java 21 and Current Runtimes

When developing or maintaining Java 21 applications, keep `synchronized` where it protects shared state using short, understandable critical sections compliant with the Java Memory Model. On Java 21–23 runtimes, avoid prolonged blocking operations inside `synchronized` when possible; only switch to `ReentrantLock` when supported by evidence or appropriate synchronization requirements.

At the same time, when running on JDK 24 or later, update your understanding of pinning: JEP 491 has eliminated monitor-related pinning, so blanket-replacing `synchronized` per Java 21–23 guidance is unnecessary. You still need to optimize critical sections to reduce contention and investigate native/foreign pinning if JFR shows issues.

The decision point is not picking a newer locking mechanism for the entire codebase. Choose the mechanism that satisfies the exact invariants, cancellation/waiting capabilities, fairness requirements, and runtime behavior of the application; keep `synchronized` where it remains the simplest and most accurate choice.

## References

- [Oracle Java SE 21 — Virtual Threads: Scheduling and Pinned Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Oracle Java SE 21 API — ReentrantLock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [Oracle JDK 24 — Significant Changes: JEP 491](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html)
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
- [Oracle Java SE 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html)
