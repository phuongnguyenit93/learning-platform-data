# Mounting and Unmounting Virtual Threads on Supported Blocking Operations

## 1. What problem do mount and unmount solve?

Virtual threads allow applications to keep a one-thread-per-task model without needing a dedicated platform thread for every task. To achieve this, the JVM must be able to suspend a waiting virtual thread and use its carrier platform thread for other work.

The two key operations are:

- **Mount:** attaching a virtual thread's continuation to a carrier platform thread to continue executing Java code.
- **Unmount:** detaching the continuation from the carrier when the virtual thread enters a wait/blocking point supported by the runtime; the carrier is freed to run another virtual thread.

The virtual thread remains the same logical thread throughout the process. It retains its own state, stack, and thread identity. Once the wait condition completes, the scheduler can mount it onto a different carrier. A virtual thread is not permanently bound to one carrier.

Mount/unmount are not operations that applications call directly. They are internal JDK/JVM mechanisms triggered by blocking or parking APIs that support virtual threads.

## 2. Participating components

| Component | Responsibility |
|---|---|
| Virtual thread | Represents a task; holds its own execution state and logical stack |
| Continuation | Represents the suspendable and resumable execution of a virtual thread |
| Virtual-thread scheduler | Selects runnable virtual threads to place onto carriers |
| Carrier thread | Platform thread that executes a mounted continuation |
| Blocking operation | A wait operation, such as a socket read or park, that can cause a virtual thread to yield its carrier if supported by the runtime |
| I/O subsystem or synchronization primitive | Signals when the wait condition completes so the virtual thread can be rescheduled |

In modern HotSpot/JDK, the default scheduler is based on a dedicated `ForkJoinPool`. This is a JDK implementation detail; regular applications only need to use virtual thread APIs and do not manage continuations or carriers directly.

## 3. Mounting flow: placing a virtual thread onto a carrier

When a virtual thread is created and `start()` is called, it becomes runnable and is handed to the scheduler. When a carrier is ready, the scheduler mounts the virtual thread onto the carrier for execution.

At a high level:

1. The application creates a virtual thread or submits a task to `newVirtualThreadPerTaskExecutor()`.
2. The virtual thread is placed into a runnable state.
3. The scheduler selects the virtual thread and a carrier platform thread.
4. The runtime mounts the continuation onto the carrier.
5. The carrier executes the virtual thread's Java code.
6. The virtual thread continues until it completes, yields the CPU, or enters an unmountable wait operation.

Mounting does not create a new platform thread for every virtual thread. Carriers already exist in the execution group and are reused to run many virtual threads over time.

## 4. Unmounting flow upon hitting a supported blocking operation

Suppose a virtual thread reads data from a socket and data is not yet ready. With networking APIs integrated with virtual-thread support in the JDK, the call may block from Java's perspective without holding the carrier for the entire wait.

High-level flow:

1. The virtual thread is mounted on a carrier and calls a supported blocking API.
2. The JDK registers or waits on the completion condition in the appropriate I/O subsystem.
3. The runtime saves continuation state and unmounts the virtual thread from the carrier.
4. The virtual thread transitions to a waiting state; the carrier returns to the scheduler pool to run another virtual thread.
5. When data or the wait condition becomes ready, the runtime marks the virtual thread as runnable again.
6. The scheduler picks an available carrier and mounts the continuation back.
7. The blocking call resumes per Java semantics, returning a result or throwing the corresponding exception.

```mermaid
sequenceDiagram
    participant V as Virtual thread
    participant C as Carrier platform thread
    participant S as Scheduler
    participant IO as I/O subsystem
    S->>C: Select carrier
    C->>V: Mount and execute
    V->>IO: Call socket read, data not ready
    IO-->>V: Register wait state
    V->>S: Unmount and park
    Note over C,S: Carrier used for another virtual thread
    IO-->>S: I/O ready
    S->>C: Reschedule virtual thread
    C->>V: Mount continuation and resume
    V->>IO: Receive read result
```

This diagram is a logical model. How I/O registration, wakeup, and state transitions work depends on the API, operating system, and JDK version.

## 5. Stack and state preserved during unmount

Unmounting does not discard the virtual thread's stack, nor does it terminate the task. The JVM preserves the state needed to resume at the exact wait location.

Virtual threads use continuation stacks managed by the runtime mechanism. Stacks can be split into stack chunks and stored on the heap while unmounted. When the virtual thread resumes, the runtime restores execution state onto a carrier.

Logical properties remain tied to the virtual thread:

- `Thread` identity and thread name.
- Stack trace and Java execution state.
- Interrupt status.
- `ThreadLocal`/`InheritableThreadLocal` values bound to the virtual thread.
- The virtual thread's context class loader.

Applications must not rely on a virtual thread always running on the same carrier. For instance, do not store business state in carrier `ThreadLocal`s or assume carrier native thread-local storage is the virtual thread's thread-local.

## 6. Wait points that generally allow unmounting

The JDK integrates virtual thread support for many APIs that can block or park. Common examples include:

- `Thread.sleep(...)`.
- `LockSupport.park(...)` and park-based APIs.
- Waiting to acquire a lock via `ReentrantLock.lock()`.
- Waiting for an item from blocking structures such as `BlockingQueue.take()`.
- Many socket/networking operations in `java.net` and `java.nio.channels` supported by the JDK.
- Various wait operations in JDK synchronization libraries.

Example:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class QueueWaitDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(10);

        Thread consumer = Thread.ofVirtual().start(() -> {
            try {
                // If the queue is empty, the virtual thread can park and yield its carrier.
                String value = queue.take();
                System.out.println("received=" + value);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread.sleep(100);
        queue.put("ready");
        consumer.join();
    }
}
```

When `take()` has to wait, the blocking queue implementation uses a park/unpark mechanism supported by virtual threads. The carrier can be used for other tasks while the consumer waits. When the producer puts an item into the queue, the consumer is woken up and scheduled back onto a carrier.

Do not assume every method named `read`, `wait`, or `block` automatically unmounts. Check the specific API and JDK version; a native call or third-party library may block the carrier.

## 7. Blocking I/O and limits by API type

### 7.1. JDK networking APIs

JDK networking APIs are designed to cooperate with virtual threads. For example, a socket read operation can wait for data without holding a carrier for the entire wait. This allows request-handling code written in a sequential blocking style to serve many concurrent connections.

Conceptual example:

```java
try (var socket = new java.net.Socket("example.com", 443)) {
    socket.setSoTimeout(2_000);
    // Read/write via streams; the JDK manages wait operations cleanly with the runtime.
}
```

This example only illustrates the API. Production TLS connections require `SSLSocket` or an appropriate HTTP client, along with timeout management, resource closing, and network error handling.

### 7.2. File I/O and native libraries

Not all I/O operations share the same mechanism as sockets. Certain filesystem operations or native libraries may invoke blocking OS calls that the JDK cannot turn into a park/unmount the same way as networking. In such cases, the carrier may be held until the call completes.

Similarly, JDBC drivers or native libraries may implement blocking in their own ways. A synchronous-looking Java API does not guarantee the carrier is yielded. Check JDK/driver documentation and observe pinning or carrier utilization under realistic workloads.

If a native operation may block for a long time and hold a carrier, you can offload it to a bounded platform-thread executor. This isolates occupied carriers and puts an explicit limit on native resources.

## 8. Pinning: why can a virtual thread sometimes not unmount?

**Pinning** occurs when a virtual thread cannot detach from its carrier at a wait point. If that operation blocks, the carrier is held as well. When many carriers are pinned concurrently, the scheduler can run short of carriers to run other virtual threads.

Important cases:

- The virtual thread is executing a native method or foreign function.
- On JDK 21–23, the virtual thread blocks while holding an intrinsic monitor, such as inside `synchronized`.
- Specific runtime/library call paths with their own unmount limitations.

Pinning does not mean the program is wrong. It is a limitation on freeing the carrier at that execution point. What matters is whether prolonged or repeated pinning degrades throughput or latency.

### 8.1. `synchronized` on JDK 21–23

In JDK 21, 22, and 23, a virtual thread can be pinned if it performs a blocking operation while holding an intrinsic monitor. Example:

```java
class ReportService {
    synchronized void sendReport() throws IOException {
        // If this call blocks, the virtual thread may be pinned
        // while holding the monitor on JDK 21–23.
        sendOverNetwork();
    }

    private void sendOverNetwork() throws IOException {
        // Send data over socket.
    }
}
```

If `sendOverNetwork()` may wait for a long time, consider narrowing the `synchronized` block so the monitor is not held during I/O. Only replace a monitor with `ReentrantLock` if the locking semantics fit; do not drop synchronization without preserving correctness.

### 8.2. Changes starting in JDK 24

JEP 491 in JDK 24 improves virtual thread support when using intrinsic monitors. Virtual threads can unmount when blocking inside `synchronized` without being pinned merely for holding the monitor as in JDK 21–23.

Thus, on JDK 24 and later, you do not need to replace every `synchronized` with `ReentrantLock` just to avoid monitor pinning. However, holding a lock while waiting on I/O can still cause other threads to wait for the monitor and reduce application-level concurrency.

### 8.3. Native methods and foreign functions

A virtual thread cannot arbitrarily unmount while executing a native method or foreign function where the runtime cannot safely save and restore the continuation. If the native call blocks, the carrier may be held until the call returns.

When integrating JNI or the Foreign Function & Memory API, determine:

- How long the native call may block.
- Whether locks or native resources are held while waiting.
- How many carriers could be occupied concurrently.
- Whether the blocking portion can be isolated to a separate platform-thread executor.

## 9. ReentrantLock and monitors: distinguishing unmounting from logical locks

A virtual thread waiting on a `ReentrantLock` can park and unmount because the lock library uses synchronization mechanisms that support virtual threads. However, if a virtual thread has already acquired the lock and holds it during an I/O call, other threads still must wait for that lock.

```java
import java.util.concurrent.locks.ReentrantLock;

class Inventory {
    private final ReentrantLock lock = new ReentrantLock();
    private int quantity;

    int reserve(int amount) throws InterruptedException {
        lock.lockInterruptibly();
        try {
            // The wait operation may unmount the virtual thread,
            // but the lock remains held during the wait.
            checkRemoteReservation();
            quantity -= amount;
            return quantity;
        } finally {
            lock.unlock();
        }
    }

    private void checkRemoteReservation() throws InterruptedException {
        Thread.sleep(50); // Illustrates a wait operation.
    }
}
```

This example highlights two distinct issues:

- Whether the carrier is freed is a matter of mount/unmount and pinning.
- Whether other threads are blocked by the logical lock is a matter of critical section design.

Unmounting does not automatically release monitors or locks owned by the virtual thread. Therefore, keep locked regions short and avoid holding locks while waiting on external services when unnecessary.

## 10. Interrupts, timeouts, and cancellation while unmounted

When a virtual thread is waiting on a supported API, it can be woken up due to:

- I/O completion.
- Timeout expiration.
- Another thread calling `interrupt()`.
- A synchronization condition being met, e.g., an item enters a queue or a lock is released.
- The runtime needing to handle another termination/wait event.

Once woken up, the virtual thread becomes runnable so the scheduler can remount it. The waiting call resumes per its API contract: returning a result, returning a timeout status, or throwing `InterruptedException`/an appropriate I/O exception.

Example:

```java
Thread worker = Thread.ofVirtual().start(() -> {
    try {
        String response = waitForResponse();
        handle(response);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        cancelRequest();
    } finally {
        releaseResources();
    }
});

// Coordinating thread requests cancellation:
worker.interrupt();
```

Interruption does not forcibly halt a virtual thread running CPU-bound code. Code needs interrupt check points or blocking operations capable of responding to interrupts. Do not catch `InterruptedException` and ignore the cancellation signal.

## 11. Carriers are not the place to store virtual-thread business state

Because a virtual thread can unmount from a carrier and later mount onto a different carrier, applications must not assume carrier-scoped state moves with the virtual thread.

Practical rules:

- Use `ThreadLocal` to store state bound to a virtual thread when truly needed; values follow the virtual thread, not the carrier.
- Do not store request context in a carrier's native thread-local and expect it to migrate automatically with the virtual thread.
- Do not assume `Thread.currentThread()` returns the carrier; inside virtual thread code, it returns the current virtual thread.
- Do not hold a resource that can only be used on a specific carrier across an unmount point if the API/resource requires thread affinity.
- If a native library requires thread affinity, use platform threads or a dedicated mechanism supported by the library.

## 12. What happens with CPU-bound code?

A virtual thread only yields its carrier when it finishes, parks, or enters a supported blocking operation. A block of CPU-bound computation does not periodically unmount on its own to yield the carrier.

Example:

```java
static long checksum(byte[] data) {
    long result = 0;
    for (byte value : data) {
        result = result * 31 + (value & 0xff);
    }
    return result;
}
```

If a virtual thread runs this loop continuously, it keeps occupying the carrier during execution. The scheduler is not a preemptive time-slicing scheduler that forces every virtual thread off after a fixed quantum. Thus, many CPU-bound virtual threads still contend for the available carriers and CPUs.

For CPU-bound workloads, limit parallelism with an executor matched to CPU count or offload heavy computation to a dedicated pool. Creating more virtual threads does not increase physical compute capacity.

## 13. Observing mount, unmount, and pinning

### 13.1. Java Flight Recorder

JFR is a useful tool for observing virtual thread lifecycles and related events. Depending on the JDK version and recording configuration, you can inspect events such as:

- `jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd`.
- `jdk.VirtualThreadPinned` when a virtual thread is pinned long enough to be recorded.
- Other scheduler or thread events that explain wait times and CPU load.

Start a recording on a running process:

```bash
jcmd 24680 JFR.start name=virtual-thread-mount settings=profile duration=120s filename=virtual-thread-mount.jfr
```

Replace `24680` with the actual PID. Open the file in Java Mission Control, filter for `jdk.VirtualThreadPinned`, and examine stack traces to locate code that might hold carriers. Specific events and recording thresholds depend on the JDK/recording template.

JFR does not necessarily emit a separate event for every mount/unmount in every configuration. If detailed observation is required, check event metadata for the exact JDK and choose an appropriate recording profile.

### 13.2. Tracing pinning on JDK 21–23

On certain HotSpot JDK 21–23 builds, you can use:

```bash
java -Djdk.tracePinnedThreads=full -jar app.jar
```

This option can print stack traces when the runtime detects pinning in supported situations. It is a version-dependent diagnostic tool; do not assume identical behavior on all newer JDKs.

### 13.3. Virtual-thread dumps

Traditional platform-thread dumps do not always fully capture large numbers of virtual threads. On supported JDKs, you can use:

```bash
jcmd 24680 Thread.dump_to_file -format=json /tmp/virtual-threads.json
```

Check the syntax of your exact version:

```bash
jcmd 24680 help Thread.dump_to_file
```

Dumps help pinpoint where virtual threads are waiting and show task stack traces. With large thread counts, files can become very large; collect them over targeted intervals.

### 13.4. Reading metrics alongside application metrics

To understand whether mount/unmount benefits the workload, monitor simultaneously:

- Runnable, waiting, and terminated virtual thread counts.
- Carrier count and CPU utilization.
- Wait times on sockets, databases, locks, queues, and semaphores.
- Pinning events and their corresponding stack traces.
- Request latency p50/p95/p99, throughput, and timeouts.
- Connection pools, file descriptors, and external resource limits.

A high virtual thread count is not inherently a symptom of trouble. You need to know where they are waiting and whether carriers are held by unmountable operations.

## 14. Combined example: many I/O-waiting tasks

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MountUnmountDemo {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            for (int i = 0; i < 10_000; i++) {
                int requestId = i;
                executor.submit(() -> handle(requestId));
            }
        }
    }

    static void handle(int requestId) throws InterruptedException {
        // An unmountable wait operation in an illustrative example.
        Thread.sleep(100);
        process(requestId);
    }

    static void process(int requestId) {
        // Process result after the task is remounted.
    }
}
```

During `sleep`, the virtual thread can unmount from its carrier. The scheduler uses that carrier to run other tasks. When the duration elapses, the virtual thread becomes runnable and continues `process()` after being remounted.

This example does not imply applications should submit unbounded requests. In real systems, you need admission control, timeouts, queues, connection pools, and load control for dependent services.

## 15. Investigation workflow when carriers are held for long periods

1. **Identify the JDK:** note the version and vendor, as pinning, monitor behavior, and diagnostic events vary across releases.
2. **Locate slow periods:** correlate latency spikes with JFR and application metrics.
3. **Inspect pinning events:** look for `jdk.VirtualThreadPinned` and stack traces if the recording contains this event.
4. **Classify blocking points:** networking API, file I/O, monitor, park, native method, or foreign call.
5. **Check lock ownership:** if a virtual thread holds a monitor/lock while waiting, determine whether other threads are logically blocked.
6. **Check carrier utilization:** determine whether many carriers are occupied, forcing runnable virtual threads to wait.
7. **Check APIs/drivers:** verify whether libraries genuinely support virtual threads or block inside native code.
8. **Adjust design:** shorten critical sections, offload blocking native calls to a bounded platform-thread executor, or switch to supported APIs.
9. **Re-measure:** compare pinning, carrier utilization, throughput, and tail latency under the same workload.

Do not replace all `synchronized` blocks with `ReentrantLock` before identifying the JDK version and root cause. On JDK 24+, monitor pinning is improved; native blocking still needs separate review.

## 16. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Unmounting terminates a virtual thread | Unmounting only detaches the continuation from the carrier; the task still exists and can resume |
| A virtual thread always returns to the same carrier | The scheduler may mount it onto a different carrier |
| Every blocking call releases the carrier | Only wait points supported by the runtime/API can unmount; native calls and some I/O can pin |
| A carrier thread is the virtual thread | The carrier is the platform thread executing the mounted continuation |
| `ThreadLocal` follows the carrier | `ThreadLocal` is bound to the logical virtual thread |
| Pinning and lock contention are the same phenomenon | Pinning holds the carrier; lock contention makes other threads wait for a lock even if the carrier is freed |
| JDK 24 still pins merely for being inside `synchronized` | JEP 491 enables virtual threads to unmount when blocking inside an intrinsic monitor |
| `ReentrantLock` eliminates all concurrency problems | It may allow unmounting while waiting for the lock, but the lock can still cause contention if held too long |
| JFR always records every mount/unmount | Available events and granularity depend on JDK version and recording configuration |
| CPU-bound virtual threads yield carriers periodically | The scheduler does not enforce preemptive time-slicing; CPU-bound tasks can keep occupying carriers |

## 17. Self-check questions

1. How do mount and unmount differ?
2. At which points in a virtual thread's lifecycle does the scheduler participate?
3. How do continuations and stack chunks help a virtual thread resume after unmounting?
4. Why can a virtual thread resume on a different carrier?
5. Name common blocking/parking APIs that can support unmounting.
6. Why can't you assume every file I/O or native call yields the carrier?
7. What is pinning and how does it impact the scheduler?
8. What is the difference in monitor pinning between JDK 21–23 and JDK 24?
9. Why can holding a `ReentrantLock` during I/O still make other threads wait even when the carrier is freed?
10. How can interrupts and timeouts cause a waiting virtual thread to resume?
11. How do JFR and virtual-thread dumps help locate blocking points?
12. Why do CPU-bound tasks not automatically benefit from mount/unmount?

## 18. Takeaways

Mounting attaches a virtual thread's continuation onto a carrier for execution; unmounting detaches the continuation when the task enters a supported blocking/parking point so the carrier can run another virtual thread. When the wait condition completes, the scheduler transitions the virtual thread back to runnable and mounts it onto an available carrier. Unmounting capability depends on the API and JDK version; native/foreign calls and certain I/O paths can hold carriers. JDK 24 improves monitor pinning via JEP 491, though lock contention and native blocking still require separate design and measurement. Use JFR and virtual-thread dumps to identify exact wait points rather than assuming every blocking call yields its carrier.
