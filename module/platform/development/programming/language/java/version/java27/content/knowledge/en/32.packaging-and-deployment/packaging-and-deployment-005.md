# Setting CPU, Memory, and Connection Limits in Deployment Environments

A Java service may run smoothly on a developer laptop yet repeatedly suffer **CPU throttling**, get terminated by the OS for running out of memory, or exhaust connections when deployed to a container. The root cause is rarely a single “wrong” JVM flag, but rather **mismatched limits across multiple layers**: the infrastructure grants 1 CPU and 1 GiB RAM, the JVM computes heap and worker threads under different assumptions, and the application accepts an unbounded number of connections or requests.

This lesson belongs to the **Packaging and Deployment** chapter of the **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge** module. It uses mechanisms currently supported in Java SE 27, Docker, Kubernetes, and Java networking; it does not rely on deprecated JVM flags or preview features. The goal is to turn resources into a **verifiable budget** rather than merely “adding more RAM or threads when things get slow”.

After this lesson, you will be able to:

- Distinguish **CPU request**, **CPU limit**, **memory request**, **memory limit**, and OS/cgroup-enforced ceilings.
- Understand `-Xmx`, `-XX:MaxRAMPercentage`, native memory, and why **heap does not equal total process RAM**.
- Understand how CPU quotas affect JVM ergonomics, GC, executors, and latency.
- Separate **open TCP connections**, **in-flight requests**, **outbound connections to external systems**, and **connection pools**.
- Use `Semaphore` and rejection/backpressure policies to cap load at the application layer, including with virtual threads.
- Read Docker/Kubernetes examples and design shutdown, probes, metrics, and alerts for approaching limits.

## 1. Three Limit Layers Must Work Together

```mermaid
flowchart TD
    A["Host OS / container runtime / cgroups"] --> B["CPU quota, memory limit, PID/FD limits"]
    B --> C["Java 27 JVM"]
    C --> D["Heap, GC, native memory, processor count"]
    D --> E["Application / server / client / pools"]
    E --> F["Connections, in-flight requests, queues, downstream concurrency"]
    F --> G["Throughput, p95/p99, errors, admission/backpressure"]
```

| Layer | Example Configuration | What It Does **Not** Automatically Limit |
|---|---|---|
| Host/container | Docker `--cpus`, `--memory`, cgroups; Kubernetes resources | Number of requests accepted under business contracts |
| JVM | `-Xmx`, `-XX:MaxRAMPercentage`, `-XX:ActiveProcessorCount` | Total RSS, TCP connection count, downstream call duration |
| Application | Semaphore, bounded queue, HTTP limits, database pool | Actual CPU allocated by the kernel, total process memory |
| Downstream/network | Connection pool, API rate limit, timeouts | JVM object allocation or native buffer allocation |

**Principle:** you can enforce a *hard limit* at the infrastructure layer, yet you still need proactive application-level limits to **reject or slow down work before the system loses availability**.

A safe configuration typically satisfies a set of constraints:

```text
Active served connections  ≤ application limit
In-flight requests         ≤ application/downstream limit
Wait queues                ≤ controlled bound
Java heap                  < container memory budget
Total RSS + cgroup charges < memory limit (per workload and overhead)
Sustained CPU demand       ≤ actual allocated CPU capacity
```

These inequalities are **operational targets**, not closed-form guarantees for every workload. Measure them in your actual deployment environment.

## 2. How Does CPU Request Differ from CPU Limit?

In Kubernetes:

- **`requests.cpu`** is primarily used for **node scheduling** and CPU allocation weights under contention. It is not “a fixed number of pinned JVM cores”.
- **`limits.cpu`** is the CPU-time ceiling enforced by the kernel via quota/throttling mechanisms (in corresponding Linux cgroups).
- A unit of `500m` means **0.5 CPU**, while `1000m` or `1` means **1 CPU**.

Example:

```yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "1"
```

The container requests 0.5 CPU for scheduler placement on a suitable node, and may burst up to roughly 1 CPU under load depending on quota and host conditions. If code continuously demands 2 CPUs while capped at 1 CPU, the kernel may **throttle** CPU time; there is no rule granting the JVM 2 CPUs simply because the physical node has idle cores.

**CPU throttling** typically manifests as elevated latency—especially p95/p99—even though per-request business logic has not changed. A JVM with many runnable workers will **not gain extra CPU** merely by spawning more threads.

### 2.1. CPU Quota Differs from CPU Pinning

`--cpus=1` or `limits.cpu: "1"` usually specifies total **CPU time** allowed, without pinning execution exclusively to one specific CPU core. `cpuset` is a separate mechanism for restricting **which cores** may run the workload.

Do not confuse:

- **Quota:** maximum CPU time per period.
- **CPU set / affinity:** which specific CPUs threads may execute on.
- **CPU shares/weight:** relative priority when workloads contend for CPU.

Thus, “the container has 1 CPU” is shorthand for a **CPU budget**, not proof that threads always stay on a single core.

## 3. How Does Java 27 Detect Container Limits?

HotSpot on Linux provides **container awareness**, reading cgroup limits to size resource parameters. In Java 27, `UseContainerSupport` is enabled by default on supported environments.

Useful diagnostic commands:

```bash
java -version
java -Xlog:os+container=debug -version
java -XX:+PrintFlagsFinal -version
```

`-Xlog:os+container=debug` reveals how the JVM perceives container constraints. Output depends on OS, cgroup version, permissions, and JVM build; **do not assume every Java distribution prints the exact same log format**.

In Java code:

```java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("JVM processors: " + processors);
```

This value reflects the **processor count available to the JVM** at query time, **not the number of requests to run concurrently** and not an instantaneous CPU usage reading.

### 3.1. When to Use `-XX:ActiveProcessorCount`?

```bash
java -XX:ActiveProcessorCount=2 -jar app.jar
```

This flag **overrides the CPU count the JVM uses to size certain thread pools and ergonomics** such as GC and `ForkJoinPool`. It does not alter the OS-enforced CPU quota and does not create a hard cap saying “only 2 threads may run”.

Prefer letting the JVM auto-detect container limits first. Only use `-XX:ActiveProcessorCount` for a concrete reason—such as JVM processor detection mismatching how resources are partitioned, or measured tuning experiments. **Never blindly set it higher than your CPU quota**, as doing so can increase CPU contention.

## 4. CPU Budgets Must Account for Hidden Work

Business logic is not the only CPU consumer:

- Request parsing, authentication, serialization, and compression.
- Garbage collection and JVM housekeeping threads.
- JIT compilation, class loading, background housekeeping.
- TLS encryption and decryption.
- Concurrent tasks, background schedulers, retries, and health checks.
- JVM/agent instrumentation and observability tooling.

For example, suppose a service has **1 CPU**, and each request takes an average of 5 ms of **CPU time** for core business logic alone. Idealistic division `1 second / 5 ms = 200 requests/sec` **ignores** GC, TLS, logging, protocol overhead, variance, contention, and downstream calls. Never commit to 200 requests/sec capacity from that number alone.

Signals to measure together:

| Metric | Hint |
|---|---|
| CPU usage / quota | Is demand approaching the ceiling? |
| CPU throttled periods/time | Is the quota forcing threads to wait? |
| p50, p95, p99 latency | Is user/tail latency degrading? |
| Throughput | Requests or jobs completed per second |
| GC CPU/pauses | Share of time spent managing memory |
| Runnable tasks / queue depth | Is queued work exceeding processing capacity? |

When throttled, **raising the CPU limit**, reducing per-request work, bounding in-flight requests, or adding replicas often helps more than adding worker threads. Always measure before and after under comparable load.

## 5. JVM Heap Does Not Equal Total Container Memory

A JVM allocates memory across multiple regions:

```text
Container memory usage / process RSS (not strictly identical)
 ├── Java heap: objects, data, virtual-thread stack chunks
 ├── Metaspace: class metadata
 ├── Code cache / JIT / GC native structures
 ├── Platform-thread stacks and JVM internal memory
 ├── NIO direct buffers, FFM/JNI native allocations
 ├── Memory-mapped data, native libraries
 └── Certain page cache / tmpfs charges counted by OS cgroups
```

**`-Xmx` bounds only the Java heap.** It sets no overall cap on RSS, native memory, or OS cgroup charges. Moreover, **container memory usage** can include charges outside process RSS; do not add numbers from different tools without knowing what each measures.

For instance, in a container with `memory limit = 1Gi`, setting `-Xmx1g` is dangerous: the heap can consume nearly the entire budget while the JVM still needs metaspace, stacks, code cache, buffers, and other regions.

### 5.1. Illustrative Budget Breakdown

Suppose a container is limited to **1 GiB = 1,024 MiB**. A starting point for **benchmarking, not a universal default**:

| Component | Assumed Budget |
|---|---:|
| Max Java heap | ~600 MiB |
| Metaspace, code cache, runtime/GC | Workload-dependent; must measure |
| Direct/native buffers and native libraries | Workload-dependent; must measure |
| Platform-thread stacks, mappings, other overhead | Workload-dependent; must measure |
| Headroom for spikes and variance | Remaining margin to protect |

With `-XX:MaxRAMPercentage=60.0`, 60% of 1 GiB is roughly **614 MiB** before other ergonomics apply. Do not claim the JVM will use *exactly* 614 MiB of heap in every setup; inspect effective values using JVM diagnostics.

## 6. Choosing Between `-Xmx` and `-XX:MaxRAMPercentage`

Two common approaches:

```bash
# Fixed heap ceiling:
java -Xmx600m -jar app.jar

# Max heap computed as a percentage of JVM-visible memory:
java -XX:MaxRAMPercentage=60.0 -jar app.jar
```

Across varied container environments, **percentage-based** sizing lets the heap scale with the container memory limit detected by the JVM. **Fixed** sizing is useful when you want a strict heap cap for a known workload and RAM allocation.

**Do not set both and assume they stack or that the JVM picks the lower bound.** Multiple JVM options follow specific precedence and interaction rules. Pick one primary heap sizing policy, inspect the effective flags, and test it.

| Option | Meaning | Notes |
|---|---|---|
| `-Xmx600m` | Sets maximum heap size | Does not cap all native memory |
| `-Xms256m` | Sets initial heap size | Not a Kubernetes “RAM request” |
| `-XX:MaxRAMPercentage=60.0` | Percentage of JVM-visible memory used to size max heap | Does not guarantee process RSS stays below 60% |
| `-XX:InitialRAMPercentage=...` | Sets initial heap proportionally | Measure startup/GC/footprint |
| `-XX:MaxDirectMemorySize=128m` | Ceiling on JVM-managed NIO direct buffers | Does not cap all native allocations |
| `-XX:MaxMetaspaceSize=...` | Ceiling on class metadata | Too low can trigger `OutOfMemoryError: Metaspace` |
| `-Xss...` | Stack size for platform threads per JVM/OS | Not a cap on virtual thread count |

**Avoid setting too many arbitrary caps:** any cap set too low can turn slowness into an allocation failure. Set limits based on goals and measurements, not simply because a flag exists.

## 7. Direct Memory, Metaspace, and Thread Stacks

### 7.1. Direct Buffers

`ByteBuffer.allocateDirect(...)` allocates Java-managed off-heap memory to avoid extra copies during I/O. For apps with heavy networking buffers or pooled-buffer libraries, this footprint can be substantial.

```bash
java -XX:MaxDirectMemorySize=128m -jar app.jar
```

This caps JDK-managed NIO direct buffer allocations, **not** all memory allocated by JNI/FFM or native library `malloc`. Setting it below actual demand causes direct buffer OOM errors; raising `-Xmx` will not fix that.

### 7.2. Metaspace and Code Cache

Metaspace stores metadata for loaded classes outside the Java heap. Heavy classloader usage or dynamic class generation increases its footprint. `-XX:MaxMetaspaceSize` caps this area, though setting it too low causes `OutOfMemoryError: Metaspace`.

Code cache stores JIT-compiled native machine code and represents another footprint component. Inspect runtime metrics before tuning it.

### 7.3. Platform Threads vs Virtual Threads

Platform threads map to OS threads with native stacks. Virtual threads in Java 27 maintain flexible stacks as **stack chunks inside the Java heap** when parked, multiplexing over a smaller set of carrier platform threads.

This does **not** mean **one million virtual threads cost zero RAM**. Each task retains an object graph, context, buffers, and possibly open sockets. Spawning huge numbers of virtual threads without business caps can still cause heap pressure, exhaust file descriptors, or overwhelm downstreams.

## 8. Distinguishing `OutOfMemoryError` from Container `OOMKilled`

Two distinct situations are often conflated:

| Symptom | Error Source | Investigation Path |
|---|---|---|
| `java.lang.OutOfMemoryError: Java heap space` | JVM cannot allocate in heap within configured limit | Heap usage, object retention, allocation rate |
| `OutOfMemoryError: Direct buffer memory` | Direct buffer allocation failure | Buffer pools, `MaxDirectMemorySize`, leaks |
| `OutOfMemoryError: Metaspace` | Insufficient Metaspace | Classloaders/classes, `MaxMetaspaceSize` |
| Pod/container reports `OOMKilled` | Kernel/cgroup killed process due to memory pressure/limit | Container memory usage, events, RSS, native memory |

`OOMKilled` **does not necessarily produce a Java stack trace**: the kernel can terminate the process before the JVM prints an `OutOfMemoryError` or writes a heap dump.

**Exceeding CPU limits triggers throttling**, not kernel OOM kills. **Memory limits** trigger memory pressure handling and can lead to OOM kills; a container is not always killed instantaneously the moment it touches the number.

When investigating, never look at `-Xmx` alone. Collect data from **both the JVM and the container**.

## 9. Measuring Memory and CPU as Actually Seen by the JVM

A self-contained Java program requiring no external libraries:

```java
// RuntimeBudgetSnapshot.java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.Locale;

public class RuntimeBudgetSnapshot {
    static long toMiB(long bytes) {
        return bytes < 0 ? -1 : bytes / (1024L * 1024L);
    }

    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        MemoryUsage heap = ManagementFactory
                .getMemoryMXBean().getHeapMemoryUsage();
        MemoryUsage nonHeap = ManagementFactory
                .getMemoryMXBean().getNonHeapMemoryUsage();

        System.out.println("Java: " + Runtime.version());
        System.out.println("PID: " + ProcessHandle.current().pid());
        System.out.println("Processors: " + runtime.availableProcessors());
        System.out.println("Max heap (MiB): "
                + toMiB(runtime.maxMemory()));
        System.out.println("Heap used/committed (MiB): "
                + toMiB(heap.getUsed()) + "/"
                + toMiB(heap.getCommitted()));
        System.out.println("Non-heap used (MiB): "
                + toMiB(nonHeap.getUsed()));

        for (BufferPoolMXBean pool : ManagementFactory
                .getPlatformMXBeans(BufferPoolMXBean.class)) {
            System.out.printf(Locale.ROOT,
                    "BufferPool %s: count=%d, memoryUsed=%d MiB%n",
                    pool.getName(),
                    pool.getCount(),
                    toMiB(pool.getMemoryUsed()));
        }
    }
}
```

Run in a Java 27 environment:

```bash
java -XX:MaxRAMPercentage=60.0 RuntimeBudgetSnapshot.java
```

Numbers will **vary by machine, container limits, and JVM flags**. `Runtime.maxMemory()` reports the configured max heap, not the container's memory limit. `BufferPoolMXBean` reports pools known to the JVM and **does not cover all JNI/FFM allocations**.

In a **named module** application, the `java.lang.management` API requires the module descriptor to include:

```java
module com.example.runtimeprobe {
    requires java.management;
}
```

The purpose of this snapshot is to **verify configuration against reality**. Never treat a single snapshot as proof of no memory leaks; collect metrics over time under representative load.

## 10. Native Memory Tracking and JVM Tools

In Java 27, Native Memory Tracking (NMT) can be enabled at **JVM startup**:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

After identifying the right PID:

```bash
jcmd 12345 VM.native_memory summary
jcmd 12345 VM.native_memory baseline
# Run workload for a period:
jcmd 12345 VM.native_memory summary.diff
```

NMT categorizes **HotSpot-managed native memory**, yet **is not guaranteed to track all memory allocated by third-party native libraries**. Beyond NMT, also monitor:

- Container cgroup memory (such as `memory.current` in cgroup v2).
- Process RSS and relevant file/page cache usage.
- After-GC heap, metaspace, direct buffers, and platform thread counts.
- Live traffic, backlogs, and open connection counts.

`jcmd` is a JDK tool subject to permissions, attach environment, and PID namespaces. **Do not** assume you can always attach directly from a laptop to a JVM running inside a container or Pod.

## 11. “Connection Count” Must Be Clearly Defined

A web service involves several different concurrency quantities:

| Quantity | Unit | Why They Differ |
|---|---|---|
| **Accepted TCP connections** | Open sockets | A connection can sit idle, serve sequential requests, or multiplex HTTP/2 |
| **In-flight HTTP requests** | Unfinished requests | HTTP/2 can carry many requests over one TCP connection |
| **Active business tasks** | Tasks/jobs | One request can fan out into multiple tasks |
| **Outbound connections** | TCP links to DB/HTTP/Redis... | Depends on pooling, keep-alive, timeouts, and protocols |
| **Database pool size** | Open/permitted DB connections | DB enforces its own hard cap, separate from HTTP request caps |
| **Listener backlog** | Connections waiting to be accepted | Not the count of actively served connections |
| **File descriptors** | OS-allocated handles | Encompasses sockets, files, pipes, and other resources |

For example, 200 TCP connections may correspond to 0 active requests if all clients are idle, or well over 200 in-flight requests if the protocol supports multiplexing.

**Never pick a number like “maxConnections=500” without defining precisely what it counts.** Metric names, increment/decrement rules, and saturation behavior must be documented in operational docs.

## 12. Listener Backlog Does Not Cap Active Connections

With `ServerSocket`:

```java
import java.net.InetAddress;
import java.net.ServerSocket;

try (ServerSocket server = new ServerSocket(
        8080, 128, InetAddress.getLoopbackAddress())) {
    // server.accept() returns a distinct Socket per connection.
}
```

`128` is the **requested backlog** for connections awaiting `accept()`; the effective value is adjusted by the implementation and OS. It is **not** a promise that the process will serve at most 128 connections.

After every `accept()`, the accepted `Socket` is its own resource. If a server loops over `accept()` and spawns a virtual thread unconditionally, open sockets **can still grow unboundedly**.

To cap **actively served connections**, the server needs an admission/connection limit at the **application layer** or in the web server/framework, paired with:

- Bounded listener backlog.
- OS file descriptor and PID limits.
- Read/idle timeouts and policy-based max connection lifetimes.
- Per-connection buffer/queue caps.
- Limits on in-flight requests and downstream calls.

When using an HTTP framework, prefer **officially supported framework settings** for connection and request limits instead of hacking the underlying socket layer.

## 13. Limiting Connections with `Semaphore`

`Semaphore` in `java.util.concurrent` lets a handler **acquire a permit before serving**, and **release it in `finally`** when the connection closes.

Diagram:

```mermaid
flowchart TD
    A["ServerSocket.accept()"] --> B{"Semaphore.tryAcquire()?"}
    B -->|Permit acquired| C["Spawn virtual-thread handler"]
    C --> D["Handle protocol + read timeout"]
    D --> E["Close socket, release permit in finally"]
    B -->|No permit| F["Reject/close connection immediately"]
    F --> A
    E --> A
```

Key considerations:

1. `tryAcquire()` **does not block**. When permits are exhausted, the server must define how to reject. HTTP can return 503/429 per protocol; custom TCP can return a specified error code or close the connection.
2. Each accepted connection **holds exactly one permit** for its entire active service duration.
3. Always use `try/finally` to avoid leaking permits on error paths.
4. **This caps actively served connections**, not total kernel-handshake-completed TCP sockets; rejected sockets briefly exist between `accept` and `close`.
5. Holding permits while clients sit idle wastes slots. Set **idle/read timeouts** and protocol lifetime bounds.
6. `Semaphore` does not close sockets, cancel background tasks, or guarantee application shutdown; manage those resources separately.

Services using `Executors.newVirtualThreadPerTaskExecutor()` have **no built-in cap on submitted tasks**. Apply admission control **before submitting** or use a well-defined bounded concurrency mechanism.

## 14. Self-Contained Java 27 Example: Allowing Only One Served Connection

This example runs **on loopback**, requiring no external server. It deterministically holds the first connection active until the second client is rejected, without depending on arbitrary `Thread.sleep(...)` timing.

Create `ConnectionLimitDemo.java`:

```java
import java.io.IOException;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class ConnectionLimitDemo {
    private static final int MAX_ACTIVE = 1;
    private static final int TIMEOUT_MS = 3_000;

    public static void main(String[] args) throws Exception {
        Semaphore slots = new Semaphore(MAX_ACTIVE);
        CountDownLatch firstReady = new CountDownLatch(1);
        CountDownLatch handlerFinished = new CountDownLatch(1);
        AtomicReference<IOException> serverFailure = new AtomicReference<>();
        InetAddress loopback = InetAddress.getLoopbackAddress();

        try (ServerSocket listener = new ServerSocket(0, 8, loopback)) {
            Thread acceptor = Thread.ofVirtual().start(() -> {
                try {
                    // Demo accepts exactly two connections so it exits cleanly.
                    for (int i = 0; i < 2; i++) {
                        Socket peer = listener.accept();
                        if (!slots.tryAcquire()) {
                            try (peer) {
                                peer.getOutputStream().write(2); // BUSY
                            }
                            continue;
                        }

                        Thread.ofVirtual().start(() -> {
                            try (peer) {
                                peer.setSoTimeout(TIMEOUT_MS);
                                firstReady.countDown();
                                int command = peer.getInputStream().read();
                                if (command != 1) {
                                    throw new IOException("Invalid command");
                                }
                                peer.getOutputStream().write(17); // OK
                            } catch (IOException ex) {
                                serverFailure.compareAndSet(null, ex);
                            } finally {
                                slots.release();
                                handlerFinished.countDown();
                            }
                        });
                    }
                } catch (IOException ex) {
                    serverFailure.compareAndSet(null, ex);
                }
            });

            try (Socket first = new Socket(
                    loopback, listener.getLocalPort())) {
                first.setSoTimeout(TIMEOUT_MS);
                if (!firstReady.await(3, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("First worker not ready");
                }

                try (Socket second = new Socket(
                        loopback, listener.getLocalPort())) {
                    second.setSoTimeout(TIMEOUT_MS);
                    int response = second.getInputStream().read();
                    System.out.println("Second rejected: " + (response == 2));
                }

                first.getOutputStream().write(1);
                int response = first.getInputStream().read();
                System.out.println("First served: " + (response == 17));
            } finally {
                listener.close(); // Unblock accept on client error.
            }

            acceptor.join();
            if (!handlerFinished.await(3, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Worker did not finish");
            }
            if (serverFailure.get() != null) {
                throw serverFailure.get();
            }
        }
    }
}
```

Run with JDK 27:

```bash
java --version
java ConnectionLimitDemo.java
```

Expected output on systems permitting TCP loopback:

```text
Second rejected: true
First served: true
```

Explanation:

- The server binds an OS-assigned ephemeral local port (`0`) with a single permit.
- The first client is served on a virtual thread; `CountDownLatch` ensures the worker holds the slot before the second client connects.
- The second client **is accepted yet not served** because no permits remain; the server writes byte `2` (**demo protocol only**) and closes.
- The first client sends command byte `1` and receives `17`; the handler closes the socket and **releases the permit** in `finally`.
- Both sides apply read timeouts and clean worker reclamation. The demo handles **two connections**, not an infinite production server.

**Do not copy this one-byte protocol into HTTP/TLS.** For HTTP, rejections must obey HTTP semantics (status codes, headers, connection handling). Real TCP servers require framing, authentication, slow-client protection, observability, graceful shutdown, and load testing.

## 15. Capping Outbound Requests Does Not Equal Capping TCP Connections

Suppose a service handles HTTP requests and calls three downstream services. A semaphore can **wrap each outbound call**:

```java
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

final class OutboundLimiter {
    private final Semaphore permits = new Semaphore(16);

    <T> T call(Supplier<T> action) {
        if (!permits.tryAcquire()) {
            throw new IllegalStateException("Outbound overloaded");
        }
        try {
            return action.get();
        } finally {
            permits.release();
        }
    }
}
```

This bounds **concurrent application-level calls**, not necessarily exact physical TCP connections at `16`. HTTP/2 can multiplex many requests over one connection; conversely, retries, proxies, or client pools can open extra sockets.

To bound **real connection pools**, use settings officially supported by your **HTTP/database driver or framework**. Standard Java `HttpClient` does not provide a single portable setter meaning “at most 16 physical connections” across all protocols and implementations. Do not rely on undocumented internal system properties as stable APIs.

### 15.1. Cluster-Wide Database Connection Budgeting

Suppose a database allows **at most 100 connections** for an application. If 5 replicas deploy with a max pool size of 30 each, then **150 > 100** before even counting admin or maintenance connections.

Suggested budget:

```text
Max replicas × max pool per replica
  + admin/other connections
  ≤ database limit (with headroom)
```

Do not treat this formula as sufficient on its own: rolling updates temporarily add Pods (`maxSurge`), autoscaling increases replicas, and other apps may share the DB. Account for **max surge**, scale-out, backup/monitoring tools, and retry behavior.

## 16. Backpressure and Bounded Queues: Handling Overload Before Crashing

When requests arrive faster than they are processed, queues grow. Unbounded queues cause the app to:

- Retain large graphs of objects and closures in the heap.
- Wait long enough that requests exceed client deadlines before even starting.
- Trigger client retries that amplify overload.
- Flood downstreams whose connection pools are already saturated.

Strategies:

| Situation | Appropriate Action |
|---|---|
| Slot available and deadline healthy | Accept and process |
| Slots full, short queue and wait acceptable | Enqueue in a **time-bounded queue** |
| Slots and queue full | **Fail fast** per protocol |
| Slow-sending client | Enforce read/idle timeouts and frame limits |
| Busy downstream | Bounded concurrency, circuit breaker/bounded backoff |
| Server preparing shutdown | Stop admitting new requests; drain active ones with a deadline |

In HTTP, `503 Service Unavailable` usually expresses temporary server overload, whereas `429 Too Many Requests` fits per-client rate limiting. Include `Retry-After` when appropriate. Choose HTTP codes by true protocol semantics rather than test convenience.

**Little's Law** (in steady state): average in-system items `L ≈ λ × W`, where `λ` is throughput and `W` is average time in system. At 100 req/s averaging 0.2 s each, roughly 20 requests are active at any instant. This is an **estimation tool**, not a substitute for measuring p99, burstiness, and downstream caps.

## 17. Docker: Setting CPU, RAM, and OS Limits

Docker Engine example on a Linux host with cgroup support:

```bash
docker run --rm \
  --cpus=1 \
  --memory=1g \
  --pids-limit=256 \
  --ulimit nofile=2048:2048 \
  -e JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=60.0" \
  -e APP_MAX_ACTIVE_CONNECTIONS=200 \
  example.invalid/java-service:27
```

**`example.invalid/java-service:27` is a placeholder image name**; substitute your project's built, trusted image—the command cannot run as-is if the image does not exist.

Explanation:

- `--cpus=1`: caps container CPU time via runtime/cgroups.
- `--memory=1g`: memory ceiling enforced by Docker.
- `--pids-limit=256`: caps OS-level processes/tasks (including platform threads), **not** a cap on Java virtual threads.
- `--ulimit nofile=2048:2048`: OS file descriptor limit; not all 2048 FDs are available solely for sockets.
- `JAVA_TOOL_OPTIONS`: supplies JVM options at launch; verify the image/entrypoint invokes a JVM and passes environment variables properly.
- `APP_MAX_ACTIVE_CONNECTIONS=200` is a **hypothetical env var that the app itself must read and enforce**; Docker does not magically cap accepted connections from this variable.

Multi-line commands use Unix shell `\` continuations. In Windows PowerShell, write a single line or use PowerShell continuations rather than copying `\` verbatim.

### 17.1. Inspecting Live Containers

```bash
docker stats
docker inspect <container-id>
docker logs <container-id>
```

Under Linux cgroup v2, files like `cpu.max`, `cpu.stat`, `memory.max`, and `memory.current` may appear in the process's cgroup directory. **Exact paths vary by runtime and namespace**; never assume every container uses the same mount path.

Never blindly disable the OOM killer to “save Java” when a container runs out of RAM. Instead inspect heap/native usage, shrink buffers/concurrency, fix leaks, or increase the memory budget if truly warranted.

## 18. Kubernetes: Requests, Limits, and JVM Configuration

A **condensed, structurally valid** Deployment example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app: java-service
  template:
    metadata:
      labels:
        app: java-service
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: java-service
          image: example.invalid/java-service:27
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=60.0"
            - name: APP_MAX_ACTIVE_CONNECTIONS
              value: "200"
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
```

In this sample config:

- The scheduler uses **requests** to place Pods.
- **Limits** are enforced by runtime/kernel CPU and memory controls.
- Java 27 HotSpot auto-detects container limits on supported environments.
- `-XX:MaxRAMPercentage=60.0` reserves roughly **60% of JVM-visible memory** for max heap before related ergonomics apply.
- The connection cap takes effect only if **Java code or the framework** is configured to read that environment variable.

The image and port are **examples**, not a prebuilt app. Production manifests need real images, Services/Ingresses/NetworkPolicies, probes, and a server actually listening on port 8080.

### 18.1. CPU Limits vs Memory Limits in Production

| Resource | When Overused | Typical Signals |
|---|---|---|
| CPU | Kernel throttles per quota; requests slow down | CPU throttling metrics, rising p99 |
| Memory | Kernel may trigger OOM kill/eviction under pressure/limits | `OOMKilled`, container restarts, rising `memory.current` |
| FD limit | Opening new sockets/files fails | `Too many open files` or `IOException` |
| Connection pool | Calls wait or fail on timeout | Queue wait, pool exhaustion, timeouts |

Infrastructure limits **do not replace** application-level rejection policies.

## 19. Graceful Shutdown During Replica Replacement

A Pod serving 200 connections cannot simply drop its listener and hope no requests are lost. During rollouts or autoscaling scale-downs:

1. Mark the instance **unready for new requests** (readiness false).
2. Stop accepting new connections or switch to protocol-appropriate rejection.
3. Wait for active requests to complete **within a deadline**.
4. Cancel/close remaining connections per policy, releasing permits and pools.
5. Close listening sockets/executors, emit final metrics, and exit.

Kubernetes provides `terminationGracePeriodSeconds` (typically 30 seconds by default). If the process is still running when the grace period expires, the runtime forces termination. **The grace period does not implement drain logic for you.**

### 19.1. Readiness Is Not Liveness

- **Readiness:** should this instance receive new traffic?
- **Liveness:** should this process be restarted because it is unhealthy?
- **Startup probe:** gives slow-starting apps time before liveness checks kick in.

An application with few free connection slots may still be “live” while temporarily not “ready” under load policies; avoid flapping readiness rapidly on minor fluctuations, which destabilizes traffic routing. Design thresholds/hysteresis and test under realistic load balancing.

HTTP probes must hit **endpoints actually implemented by the app**. Do not set `httpGet: /health/ready` in a Deployment if your server does not serve that path.

## 20. Autoscaling Must Consider Cluster-Wide Budgets

Adding replicas scales capacity when instances hit CPU or concurrency limits, yet multiplies total downstream resources consumed.

Example:

```text
2 replicas × 16 DB connections/replica = 32 connections
5 replicas × 16 DB connections/replica = 80 connections
8 replicas × 16 DB connections/replica = 128 connections
```

If the DB permits only 100 connections, scaling to 8 replicas will exhaust the pool. During rollout surges, actual Pods temporarily exceed desired replicas.

Evaluate:

- Per-replica CPU/memory requests and limits.
- Total ceiling for **DB/Redis/outbound HTTP concurrency**.
- HPA behavior and scale-down safety.
- Health/readiness/shutdown and active requests during Pod replacement.
- Load balancing, JIT warm-up, caches, and cold-start effects.

Never use **CPU utilization** as the sole autoscaling metric if the bottleneck is **I/O or a connection pool**; new replicas may only pile more load onto the saturated dependency.

## 21. Metrics to Watch Before Hitting Limits

| Category | Key Metrics | Operational Question |
|---|---|---|
| CPU | Usage/quota, throttled periods/time | Is CPU time being throttled? |
| Container memory | Current/working set, OOM events, restarts | Are we approaching hard limits or getting killed? |
| JVM heap | Used after GC, committed, max, allocation rate | Is the heap stressed or leaking? |
| Off-heap | NIO direct buffers, metaspace, NMT, RSS | How much native memory is used? |
| Inbound | Active connections, accepted/rejected, idle duration | Is admission control working? |
| Requests | In-flight, queue depth, p95/p99, timeouts | Does workload exceed capacity? |
| Outbound | Pool active/idle/waiters, acquisition timeout | Is a downstream bottlenecking? |
| Availability | Readiness, liveness, restarts, terminations | Are replicas draining cleanly? |

Diagnostic commands depending on environment:

```bash
# Docker:
docker stats

# Kubernetes:
kubectl top pod
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o wide

# JVM, after confirming the right PID:
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
jcmd 12345 VM.native_memory summary
```

`kubectl top` requires a metrics source; `VM.native_memory` works only if NMT was enabled at startup. These examples have not been run on a live cluster and should be executed only in environments where you have proper authorization.

**Alerts should track trends and consequences**, not isolated single thresholds: e.g., memory climbing steadily near limits alongside restarts, CPU throttling rising alongside degraded p99, or pool waiters rising alongside 5xx/timeouts.

## 22. Budgeting Process Before Going to Production

1. **Characterize workload:** average/peak RPS, request/response sizes, connection lifetimes, blocking I/O ratio, CPU time/request, temporary memory/request.
2. **Set initial infrastructure limits:** CPU and memory requests/limits grounded in load tests.
3. **Choose heap budget:** balance Java heap against native memory, direct buffers, thread stacks, GC, and headroom; pick `-Xmx` or `MaxRAMPercentage` deliberately.
4. **Define application limits:** accepted connections, in-flight requests, queue lengths, outbound calls, DB pools, payload sizes, timeouts.
5. **Cross-check relationships:** connection cap × buffer/request, replica count × DB pool, CPU quota × thread/workload demand.
6. **Load test incrementally:** normal, near-ceiling, overload, bursts, slow clients, slow downstreams.
7. **Measure and tune:** throughput, p95/p99, CPU throttling, OOMs, GC, RSS, pool waits, error rates, and rejection latency.
8. **Test shutdown/rollout:** Pod termination, readiness transitions, and socket/permit release.
9. **Write operational docs:** chosen defaults, rationale, owners, dashboards, and rollback steps.
10. **Monitor post-release:** traffic shifts or JVM upgrades can invalidate prior tuning.

There is no universal `MaxRAMPercentage` or `MAX_ACTIVE_CONNECTIONS` for all Java services. Numbers in this lesson are **practical starting hypotheses to measure**, not prescriptive production values.

## 23. Common Mistakes and Fixes

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Setting `-Xmx` equal to the container memory limit | Leaves no room for native memory/overhead | Reserve headroom and measure total cgroup usage |
| Treating `MaxRAMPercentage` as total container RSS % | Flag sizes only the Java heap | Check max heap + RSS/native footprint |
| Setting `ActiveProcessorCount` above CPU quota to “speed up” | JVM increases parallelism while OS still throttles | Base on quota and actual benchmarks |
| Raising worker threads while CPU-throttled | Increases contention and scheduling overhead | Reduce per-request work, tune limits, or scale appropriately |
| Treating `ServerSocket backlog=100` as max 100 connections | Backlog counts connections awaiting `accept` | Add admission control over accepted connections |
| Assuming virtual threads self-limit resources | Sockets, buffers, and task state remain finite | Enforce semaphores, bounded queues, and deadlines |
| Assuming `APP_MAX_ACTIVE_CONNECTIONS` applies automatically | Runtime ignores custom env vars | Read and enforce it in application code |
| Capping outbound requests and calling it TCP socket count | HTTP/2 multiplexing and connection reuse differ | Separate request concurrency from pool sizing |
| Sizing DB pool for only one Pod | Autoscaling/rollouts exceed max DB connections | Budget across the full cluster including surges |
| Using unbounded queues “to never drop requests” | Memory and latency grow without bound | Use bounded queues, fast rejection, and backpressure |
| Checking only JVM heap for `OOMKilled` | Kernel counts all non-heap regions too | Collect cgroup memory, RSS, NMT, and buffer stats |
| Watching CPU utilization while ignoring throttling | CPU limits can inflate p99 even below 100% node CPU | Monitor throttling alongside latency and throughput |
| Sending all traffic into an already saturated downstream | Triggers cascading failures and retry storms | Enforce timeouts, concurrency caps, bounded retries/idempotency |
| Using liveness to check “connection slots full” | Pods restart repeatedly despite healthy processes | Separate readiness, admission control, and liveness |
| Shutting down immediately without draining | Drops requests and leaks connections | Flip readiness off, stop accepting, bounded wait, close |
| Bumping heap/CPU/pools after every incident without testing | Shifts bottlenecks elsewhere and wastes resources | Form hypotheses and benchmark before/after |

## 24. Exercises and Test Matrix

### Exercise 1 — Memory Budgeting

A Pod has `limits.memory = 768Mi`. Propose an initial heap size for load testing, explaining headroom for native buffers, metaspace, stacks, and safety margin. Why can `-Xmx` alone never guarantee the Pod will never be `OOMKilled`?

### Exercise 2 — CPU Throttling

An app averages 0.8 CPU yet bursts to 2 CPUs briefly, while the Pod has `limits.cpu: "1"`. Explain the difference between average usage and burst/p99 latency, and propose metrics proving CPU quota is impacting performance.

### Exercise 3 — Backlog vs Active Connections?

A server creates `new ServerSocket(8080, 128)`. Does that guarantee at most 128 accepted sockets simultaneously? If you want at most 50 actively served connections, choose a rejection policy and where permits are released.

### Exercise 4 — Virtual Threads and Outbound Limits

A service runs 10,000 virtual threads, each potentially calling a DB. The database allows only 40 connections for the app. Propose concurrency/pool limits, wait timeouts, and how to prevent unbounded queues.

### Exercise 5 — Cluster-Wide Calculation

There are 4 replicas, each with a max DB pool of 24; during rollouts `maxSurge` adds 2 more replicas. Calculate the **maximum configured DB connections** during a surge and compare it to a 120-connection DB cap before reserving room for admin tasks.

### Exercise 6 — Memory Observability

After-GC Java heap usage stays steady at 350 MiB, while container `memory.current` climbs toward the 1 GiB limit. List additional metrics to inspect and explain NMT's limitations.

### Exercise 7 — Timely Rejection

Modify `ConnectionLimitDemo` for 2 permits and 4 clients. Show how to use latches to reach full capacity **deterministically** instead of using `Thread.sleep`, and count rejected connections.

### Pre-Release Test Matrix

| Scenario | Must Be Verified |
|---|---|
| Normal load | Latency/throughput/CPU/memory stay within budget |
| CPU hitting quota | Throttling is observed and app behaves gracefully |
| Memory near limit | Alerts fire with headroom remaining, no unexpected `OOMKilled` |
| Inbound connection cap exceeded | New connections rejected/closed per protocol, slots returned |
| Long-idle clients | Connections reaped per idle/lifetime timeouts |
| Outbound pool full | Bounded wait or fast reject; no unbounded queuing |
| Slow downstream | Timeouts and cancellation/backpressure prevent retry storms |
| Scale from 2 to 6 Pods | Total DB/concurrency budgets stay within downstream limits |
| Rolling update/shutdown | Readiness/drain/close finish within grace period |
| Native/FD exhaustion | Metrics, alerts, and runbook recovery verified |

## 25. Java 27 Service Deployment Checklist

1. Are CPU and memory **requests** and **limits** sized to cluster resources?
2. Have CPU quota/throttling and processor affinity been clearly distinguished?
3. Does the JVM detect cgroup/container limits accurately? Checked `availableProcessors()` and effective flags?
4. Are `-Xmx` or `MaxRAMPercentage` chosen deliberately without confusing heap with RSS?
5. Is native memory accounted for: metaspace, code cache, platform-thread stacks, direct buffers, JNI/FFM?
6. Are `MaxDirectMemorySize` or `MaxMetaspaceSize` (if set) backed by measurements rather than guesses?
7. Are inbound connections, in-flight requests, outbound calls, and DB pools **explicitly defined and measured**?
8. Have you avoided mistaking listener backlog for an active connection cap?
9. Is a semaphore/connection limit enforced in code or the framework rather than only an env var?
10. Are bounded queues, payload caps, read/idle/deadline timeouts, and rejection policies in place?
11. Are virtual threads bounded by business caps and downstream limits?
12. Do cluster budgets account for max replicas plus rolling update surge for DB/connections?
13. Are readiness, liveness, shutdown, and draining bounded by realistic deadlines?
14. Are CPU throttling, GC/heap/native memory, RSS/`OOMKilled`, active connections, pool waiters, and p99 monitored?
15. Have normal, burst, overload, slow-client, and shutdown tests run in a production-like environment?

**Conclusion:** Resource limits for Java 27 must be coordinated across **multiple layers**: cgroups/containers bound CPU and memory, the JVM sizes heap and parallelism, and the application actively governs connections, requests, and queues. `-XX:MaxRAMPercentage` does not replace a container RAM limit; `--cpus` does not replace admission control; virtual threads do not eliminate file descriptors or downstream constraints. Only when **CPU quota, memory footprint, concurrency, and rejection behavior** are measured do limit values become a trustworthy deployment policy.

## 26. Official References

- [Java SE 27 — `java` Command and HotSpot VM Flags](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xmx`, `MaxRAMPercentage`, `ActiveProcessorCount`, `UseContainerSupport`, `MaxDirectMemorySize`, `MaxMetaspaceSize`, and container logging.
- [Java SE 27 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/27/vm/native-memory-tracking.html): tracking a portion of JVM native allocations and coverage limits.
- [Java SE 27 — `ServerSocket`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/ServerSocket.html): backlog, `accept`, and closing listening sockets.
- [Java SE 27 — `Semaphore`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Semaphore.html): `tryAcquire`/`release` and permit coordination.
- [Java SE 27 — `Thread`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): platform threads and virtual threads.
- [Java SE 27 — `Executors`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): `newVirtualThreadPerTaskExecutor` and concurrency management.
- [Java SE 27 — `Runtime`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runtime.html): `availableProcessors` and JVM heap limits.
- [Java SE 27 — `BufferPoolMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/BufferPoolMXBean.html): observing JVM-supported buffer pools.
- [Docker Docs — Resource Constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU, memory, swap, and container runtime limits.
- [Docker Docs — Running Containers](https://docs.docker.com/engine/containers/run/): `--pids-limit`, `--ulimit`, CPU/memory flags.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits, CPU throttling, memory OOM.
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/): grace period, termination, and shutdown.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): distinguishing probe types and operational meaning.
