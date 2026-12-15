# Designing Locked I/O Measurements to Compare Behavior

## 1. Objective: accurately measuring the impact of `synchronized` on virtual threads

**Virtual threads** are lightweight JVM-managed threads, useful when an application has many I/O-waiting tasks. When a virtual thread waits on a socket, it is typically **unmounted** from its *carrier* (the platform thread executing it), freeing the carrier for another virtual thread. Virtual threads **do not make an individual I/O request faster**; the primary benefit is the ability to handle many concurrent requests without needing one platform thread per request.

**JEP 491 — Synchronize Virtual Threads without Pinning** is an official improvement in **JDK 24**. On **JDK 21–23**, when a virtual thread waited on I/O inside `synchronized`, it could be **pinned** to its carrier; the carrier was not released during the wait. Starting in **JDK 24**, holding an ordinary Java monitor while waiting on I/O **is no longer a cause of pinning**; the virtual thread can unmount. Waiting to enter a monitor and `Object.wait()` were also improved. This is a JVM implementation change requiring neither new Java syntax nor `--enable-preview`.

The problem statement for the **Virtual threads and synchronized** chapter is to design a reproducible measurement across three cases:

1. **Unlocked I/O**: a baseline to understand socket, server, and scheduler limits.
2. **I/O inside `synchronized`**: observing the extent of monitor impact on carriers on JDK 21 and JDK 24.
3. **I/O inside `ReentrantLock`**: a control locking mechanism not based on Java monitors, still guaranteeing mutual exclusion.

The measurement must separate **carrier pinning** from **lock contention** (many tasks competing for the same lock), because JEP 491 only resolves monitor-related pinning mechanics; it **does not** eliminate the serialization limit imposed by the lock itself.

> **Version scope, updated 11/2026:** Virtual threads have been a standard feature since Java 21 (JEP 444); JEP 491's monitor improvement has been standard since Java 24 and continues in newer JDKs such as Java 25 LTS. JDK 24 has passed Oracle's regular update cycle and is a non-LTS release: use it to compare historical behavior, then prioritize deploying on a supported JDK (such as 25 LTS) and re-measure with real workloads. Do not apply the old advice “must replace all `synchronized` with `ReentrantLock` to avoid pinning” to JDK 24+.

## 2. Two kinds of waiting that can make a measurement misleading

Suppose 20 requests concurrently reach the following code:

```java
synchronized (sharedLock) {
    fetchFromRemoteService(); // Blocking I/O
}
```

Even though JDK 24 can free the carrier while waiting, **only one request holds `sharedLock` at a time**. If the I/O takes 50 ms, total completion time for 20 requests can approach 20 × 50 ms simply because the lock is held across the entire wait. Do not use a **single global lock** example to judge JEP 491's performance.

To separate the two effects, use **multiple independent locks** (e.g., by customer ID or *stripes*) and keep the locking policy identical across runs:

```text
                       96 virtual thread tasks
                                |
                       partitioned by key
                                |
                +---------------+---------------+
                |               |               |
             lock #0         lock #1        lock #23
                |               |               |
           Socket.read()   Socket.read()   Socket.read()
                |               |               |
               I/O             I/O             I/O
                +---------------+---------------+
                         loopback server
```

Each lock still sequentially protects tasks belonging to the **same key**, while different keys can process I/O in parallel. On JDK 21, many virtual threads waiting on I/O inside independent `synchronized` blocks can simultaneously **occupy carriers**. On JDK 24, waiting tasks can **yield carriers**, allowing other tasks to start.

| Concept | Symptom | Does JDK 24 fix it automatically? |
| --- | --- | --- |
| **Pinning due to `synchronized`** | Carrier is held even though the virtual thread is waiting on an unmount-capable I/O operation | **Yes**, thanks to JEP 491 |
| **Lock contention** | Many tasks must wait on the same lock; only one task enters the critical section at a time | **No**; still the mutual exclusion rule |
| **Server/DB overload** | Incoming work exceeds server capacity, connection pools, rate limits, or DB capacity | **No**; requires load limiting, backpressure |
| **Pinning in native/FFM code** | JVM cannot unmount inside certain native/foreign calls | **Not completely eliminated**; must verify with JFR |
| **CPU-bound** | Threads are genuinely computing with little waiting | Virtual threads do not accelerate CPU |

## 3. Controlled experiment design

For results to be meaningful, **keep workload, code, lock configuration, and server identical**, varying only the **client-side JDK**. Initial parameters:

| Parameter | Sample value | Role |
| --- | ---: | --- |
| Total requests per measurement round | 480 | Enough for scheduler pressure to appear |
| Max concurrent requests | 96 | Bounds sockets, memory, and server load |
| Number of lock groups (*stripes*) | 24 | Provides multiple mutual-exclusion zones instead of one global lock |
| Simulated server latency | 40 ms | Creates I/O wait long enough to observe |
| Client-side scheduler parallelism | 4 carriers | Makes carrier differences easier to see in the experiment |
| Warm-up | 64 requests / mode | Reduces skew from initial startup |
| Measurement runs per mode | 3 | Reports the **median**, avoiding single-run conclusions |

**Three main measurement modes** run on the exact same Java source:

| Mode | Description | Invariant condition |
| --- | --- | --- |
| `NO_LOCK` | Direct socket request | No critical section |
| `SYNC_STRIPED` | `synchronized(monitors[key]) { socketRequest(); }` | 24 object monitors; same key remains sequential |
| `REENTRANT_STRIPED` | `lock[key].lock(); try { socketRequest(); } finally { unlock(); }` | Same key and lock scope as `SYNC_STRIPED` |

**Server and client run in two separate JVMs** so that client pinning on Java 21 **does not also starve the server's response-serving threads**. The server simply reads one byte, waits 40 ms (simulating a remote service), and writes back one byte. The client **actually blocks on `Socket.getInputStream().read()`**. Do not call `Thread.sleep()` in the client as a substitute for “I/O”: sleep is a timed wait, only useful as a supplemental test to isolate scheduling mechanics rather than measuring socket I/O.

**Note:** `Thread.sleep(40)` on the server is a way to **simulate remote processing time**, while the client performs **real blocking network I/O over TCP loopback**. This experiment helps observe JVM mechanics, though it does not replace real HTTP/JDBC load tests with actual networks, databases, and connection pools.

## 4. Shared Java program for JDK 21 and JDK 24

Create **`LockedIoBenchmark.java`**. The code uses only standard APIs available since **Java 21**, so it can be compiled once with `--release 21` and run with the same bytecode on both JVMs. It does not depend on any preview JEP.

```java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.locks.ReentrantLock;

public class LockedIoBenchmark {
    private static final int REQUESTS = 480;
    private static final int CONCURRENCY = 96;
    private static final int STRIPES = configuredStripes();
    private static final int DELAY_MS = 40;
    private static final int WARMUP_REQUESTS = 64;
    private static final int RUNS = 3;

    private static final Object[] MONITORS = new Object[STRIPES];
    private static final ReentrantLock[] LOCKS =
            new ReentrantLock[STRIPES];

    private static int configuredStripes() {
        int value = Integer.getInteger("bench.stripes", 24);
        if (value < 1) {
            throw new IllegalArgumentException("bench.stripes must be >= 1");
        }
        return value;
    }

    static {
        for (int i = 0; i < STRIPES; i++) {
            MONITORS[i] = new Object();
            LOCKS[i] = new ReentrantLock();
        }
    }

    private enum Mode {
        NO_LOCK, SYNC_STRIPED, REENTRANT_STRIPED
    }

    private record Result(
            Mode mode,
            double wallSeconds,
            double requestsPerSecond,
            double p50Millis,
            double p95Millis) {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java LockedIoBenchmark server|client <port>");
        }
        int port = Integer.parseInt(args[1]);
        if ("server".equals(args[0])) {
            runServer(port);
        } else if ("client".equals(args[0])) {
            runClient(port);
        } else {
            throw new IllegalArgumentException("Choose server or client");
        }
    }

    // Runs in a SEPARATE JVM with the server's own virtual-thread scheduler.
    private static void runServer(int port) throws IOException {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");
        try (ServerSocket listener = new ServerSocket(port, 256, loopback);
             ExecutorService workers =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            System.out.println("Server ready on 127.0.0.1:" + port);
            while (true) {
                Socket accepted = listener.accept();
                workers.submit(() -> serveOne(accepted));
            }
        }
    }

    private static void serveOne(Socket accepted) {
        try (Socket socket = accepted) {
            if (socket.getInputStream().read() < 0) {
                return;
            }
            Thread.sleep(DELAY_MS); // Simulate server-side processing latency
            socket.getOutputStream().write(7);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (IOException e) {
            System.err.println("Server I/O: " + e.getMessage());
        }
    }

    private static void request(InetSocketAddress address)
            throws IOException {
        try (Socket socket = new Socket()) {
            socket.connect(address, 3000);
            socket.setSoTimeout(15000);
            socket.getOutputStream().write(1);
            int response = socket.getInputStream().read(); // BLOCKING I/O
            if (response != 7) {
                throw new IOException("Invalid response: " + response);
            }
        }
    }

    private static void perform(
            Mode mode, int key, InetSocketAddress address)
            throws IOException {
        switch (mode) {
            case NO_LOCK -> request(address);
            case SYNC_STRIPED -> {
                synchronized (MONITORS[key]) {
                    request(address); // I/O inside Java monitor
                }
            }
            case REENTRANT_STRIPED -> {
                ReentrantLock lock = LOCKS[key];
                lock.lock();
                try {
                    request(address); // I/O inside equivalent lock
                } finally {
                    lock.unlock();
                }
            }
        }
    }

    private static Result measure(
            Mode mode, int count, InetSocketAddress address)
            throws Exception {
        Semaphore permits = new Semaphore(CONCURRENCY);
        long[] durations = new long[count];
        long wallStart = System.nanoTime();

        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<?>> futures = new ArrayList<>(count);
            for (int i = 0; i < count; i++) {
                final int requestId = i;
                futures.add(executor.submit(() -> {
                    permits.acquire();
                    try {
                        long start = System.nanoTime();
                        perform(mode, requestId % STRIPES, address);
                        durations[requestId] = System.nanoTime() - start;
                    } finally {
                        permits.release();
                    }
                    return null;
                }));
            }
            // Future.get() throws if any request failed;
            // do not print throughput as if all requests succeeded.
            for (Future<?> future : futures) {
                future.get();
            }
        }

        double elapsed =
                (System.nanoTime() - wallStart) / 1_000_000_000.0;
        Arrays.sort(durations);
        double p50 = durations[(int) Math.ceil(count * 0.50) - 1] / 1e6;
        double p95 = durations[(int) Math.ceil(count * 0.95) - 1] / 1e6;
        return new Result(mode, elapsed, count / elapsed, p50, p95);
    }

    private static void runClient(int port) throws Exception {
        InetSocketAddress address =
                new InetSocketAddress("127.0.0.1", port);

        System.out.println("JDK = " + Runtime.version());
        System.out.println("Scheduler parallelism = "
                + System.getProperty(
                        "jdk.virtualThreadScheduler.parallelism",
                        "(default)"));
        System.out.println("STRIPES = " + STRIPES
                + ", CONCURRENCY = " + CONCURRENCY
                + ", REQUESTS = " + REQUESTS);

        for (Mode mode : Mode.values()) {
            measure(mode, WARMUP_REQUESTS, address);

            List<Result> samples = new ArrayList<>();
            for (int i = 0; i < RUNS; i++) {
                samples.add(measure(mode, REQUESTS, address));
            }
            samples.sort(Comparator.comparingDouble(Result::wallSeconds));
            Result median = samples.get(RUNS / 2);
            System.out.printf(Locale.ROOT,
                    "%-20s wall=%.3fs  rps=%.1f  "
                            + "p50=%.1fms  p95=%.1fms%n",
                    median.mode(), median.wallSeconds(),
                    median.requestsPerSecond(),
                    median.p50Millis(), median.p95Millis());
        }
    }
}
```

### Why does this code produce a reasonably fair measurement?

- The exact same **`LockedIoBenchmark.class`** runs on every client JDK, without changing algorithms per version.
- Every request uses the same TCP protocol: loopback connect, send 1 byte, wait for 1-byte reply; the server uses independent virtual threads and waits 40 ms **outside any lock**.
- For both locked modes, the **same `requestId % STRIPES` mapping** and lock hold scope are used; the primary difference is monitor vs. `ReentrantLock`.
- `Semaphore(CONCURRENCY)` bounds the number of in-flight requests; `ExecutorService` still creates one virtual thread per task rather than building a reusable pool of virtual threads.
- `Future.get()` enforces that all requests finish successfully. If a socket times out, connection is refused, or a task fails, **the measurement fails** instead of printing misleadingly good numbers.
- Uses `System.nanoTime()` for elapsed intervals rather than `currentTimeMillis()` for duration measurements.
- `p50` and `p95` measure **time from after acquiring a permit until I/O finishes**, so they include **lock wait and socket wait time**, but **exclude** queuing time waiting for `Semaphore`. `wall` and `rps` cover the entire measurement round. For *end-to-end response latency* in a real system, timing must start before the admission queue.

## 5. How to run and compare Java 21 with Java 24/25

### Step 1 – Compile once for Java 21

Choose a JDK 21+ compiler; use `--release 21` to generate classes compatible with both JDK 21 and JDK 24:

```bash
javac --release 21 LockedIoBenchmark.java
```

Java 21 already supports `Executors.newVirtualThreadPerTaskExecutor()`, `Thread.ofVirtual()`, and try-with-resources on `ExecutorService`. **No `--enable-preview` is needed** for the benchmark program. You can run `javap -verbose LockedIoBenchmark` to see bytecode major version **65** (Java 21); running the exact same class file avoids compiler differences.

### Step 2 – Start the server in a separate terminal

Use **JDK 24 or 25** for the server, so the server's scheduler is not in the same process as a pinning JDK 21 client:

```bash
java LockedIoBenchmark server 9090
```

Wait for the message:

```text
Server ready on 127.0.0.1:9090
```

Keep the server terminal running across all measurement rounds. The server binds only to `127.0.0.1`, **not exposing a port to external networks**. If port 9090 is busy, choose a free loopback port and pass the **same port** to the client command.

### Step 3 – Run the client on JDK 21 (legacy pinning control)

In another terminal, select `java` from **JDK 21**; verify with `java -version` before running:

```bash
java -Djdk.virtualThreadScheduler.parallelism=4 \
     -Dbench.stripes=24 \
     LockedIoBenchmark client 9090
```

On **Windows PowerShell**, put it on **one line**, without using `\` for line continuation:

```powershell
java -Djdk.virtualThreadScheduler.parallelism=4 -Dbench.stripes=24 LockedIoBenchmark client 9090
```

### Step 4 – Run the same client on JDK 24, then JDK 25

Switch **`java` to point to JDK 24**, confirm `java -version`, then run the **exact same** client command (keeping task count, scheduler parallelism, stripes, and server unchanged):

```bash
java -Djdk.virtualThreadScheduler.parallelism=4 -Dbench.stripes=24 LockedIoBenchmark client 9090
```

You can repeat with JDK 25 LTS or the supported JDK in your deployment environment. Do not assume JDK 24 beats every version or that newer JDKs are always faster: JIT, GC, OS, drivers, and resources can vary.

### Step 5 – Test the global-lock scenario

Change **only the stripe count** from 24 down to **1**, keeping all other settings identical:

```bash
java -Djdk.virtualThreadScheduler.parallelism=4 -Dbench.stripes=1 LockedIoBenchmark client 9090
```

With one stripe, every request in `SYNC_STRIPED` or `REENTRANT_STRIPED` must **pass through the same critical section**. If each request's I/O takes about 40 ms, serialization alone can sharply increase total wall-time **on both JDKs**. This is an important control case proving that **eliminating pinning does not mean eliminating lock bottlenecks**.

**Running note:** The shell command uses whichever `java` is on `PATH`. If multiple JDKs are installed, specify the full path to each version's `bin/java` to avoid running the wrong one; always record `java -version` output and the `JDK = ...` line printed by the program.

## 6. Tabulating results and interpreting data

The program prints numbers **measured on a real machine**, with no fixed guaranteed timings/throughput. Use the following table to fill in results from each run:

| Client JDK | Stripes | Mode | Wall (s) | Requests/s | p50 (ms) | p95 (ms) |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| JDK 21 | 24 | `NO_LOCK` | (measured) | (measured) | (measured) | (measured) |
| JDK 21 | 24 | `SYNC_STRIPED` | (measured) | (measured) | (measured) | (measured) |
| JDK 21 | 24 | `REENTRANT_STRIPED` | (measured) | (measured) | (measured) | (measured) |
| JDK 24 | 24 | `NO_LOCK` | (measured) | (measured) | (measured) | (measured) |
| JDK 24 | 24 | `SYNC_STRIPED` | (measured) | (measured) | (measured) | (measured) |
| JDK 24 | 24 | `REENTRANT_STRIPED` | (measured) | (measured) | (measured) | (measured) |
| JDK 24 | 1 | `SYNC_STRIPED` | (measured) | (measured) | (measured) | (measured) |

**Commonly expected interpretation**, not measured numbers:

- `NO_LOCK`: shows the throughput the workload and server can reach without critical sections. This is the **baseline** for both JDKs.
- `SYNC_STRIPED` on JDK 21: many waiting I/Os **hold carriers**; when scheduler parallelism is small, wall-time and latency can rise noticeably.
- `REENTRANT_STRIPED` on JDK 21: locking still serializes per key, yet **does not pin carriers under the old monitor mechanism**; typically performs better than `SYNC_STRIPED` when I/O wait times are long.
- `SYNC_STRIPED` on JDK 24+: the difference caused by **monitor pinning** essentially disappears; throughput generally approaches the `REENTRANT_STRIPED` control, though lock overhead and contention differences may remain.
- `SYNC_STRIPED` when `stripes=1`: slow due to **one global lock**; differences cannot be attributed to pinning.

**Do not conclude from a single rps number.** Check p95, request success rate, timeout errors, CPU of both processes, GC times, open connection counts, and server load. Repeat with mode execution order **shuffled/alternated** to reduce bias from JIT, CPU turbo, caches, or thermal throttling. The experiment above uses 3 rounds in the same order for clarity; when reporting professional results, increase round counts/alternate orders and use proper benchmarking/load-testing tools.

### Useful theoretical upper bound for self-checking

With `stripes = 24` and each request holding a lock for roughly 40 ms, the **ideal lock-imposed ceiling** in the two locked modes is approximately `24 / 0.040 = 600 requests/s`; in practice it is lower due to connection setup, scheduling, per-key skew, and server overhead. `NO_LOCK` can be higher because it is not bounded by 24 locks. When `stripes = 1`, the critical-section ceiling is around `1 / 0.040 = 25 requests/s`. These numbers **only illustrate theoretical bounds, not benchmark results or performance guarantees**.

## 7. Using Java Flight Recorder (JFR) to verify pinning

Looking at rps alone does not prove pinning. **JFR** emits `jdk.VirtualThreadPinned` events when a virtual thread is held on a carrier past the threshold. Java 24/25 docs note a default **20 ms** threshold; the event remains present to detect **remaining** pinning cases, especially related to native/foreign code.

On the **JDK 21 client**, record a run:

```bash
java -Djdk.virtualThreadScheduler.parallelism=4 \
     -Dbench.stripes=24 \
     -XX:StartFlightRecording=filename=client21.jfr,settings=profile,dumponexit=true \
     LockedIoBenchmark client 9090

jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed client21.jfr
```

On the **JDK 24 client** with the same parameters:

```bash
java -Djdk.virtualThreadScheduler.parallelism=4 \
     -Dbench.stripes=24 \
     -XX:StartFlightRecording=filename=client24.jfr,settings=profile,dumponexit=true \
     LockedIoBenchmark client 9090

jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed client24.jfr
```

When using Windows PowerShell, put each `java ...` command on **a single line**. To reduce noise, record separate JFR files per mode by isolating modes in the program before deep measurement; the JFR file here contains **all three modes**.

**Proper interpretation:**

- JDK 21 may record many `jdk.VirtualThreadPinned` events during `SYNC_STRIPED` if the wait is long enough; stack traces indicate the pinning location. JDK 24 no longer pins solely because of Java monitors in the same situation.
- **Having no events** does not prove with certainty “zero pinning” due to duration thresholds, JFR configuration, and event detection scope. Combine stack traces, throughput, latency, and thread dumps.
- `jdk.VirtualThreadSubmitFailed` indicates scheduler/submit issues, not another name for pinning.
- The historical flag `-Djdk.tracePinnedThreads=full` was useful on **JDK 21–23** yet **was removed in JDK 24**. **Do not apply it as current diagnostic guidance**; use JFR or JDK Mission Control on newer JDKs.

To check how many virtual threads are waiting on sockets and scheduler state, take a thread dump:

```bash
jcmd <PID> Thread.dump_to_file -format=text threads.txt
```

Replace `<PID>` with the PID of the **running client**. Thread dumps are point-in-time snapshots, not replacements for multi-run benchmark statistics.

## 8. Benchmark design mistakes and how to fix them

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using one `static synchronized` around the whole request | All requests serialize; hides pinning differences | Test multiple independent monitors to observe carriers, then add a single-monitor experiment to measure contention |
| Using only `Thread.sleep` and calling it an I/O benchmark | Sleep performs no network/disk I/O | Use real `Socket.read`, HTTP, or JDBC; sleep can supplement to isolate the scheduler |
| Running server and client in the same JVM on Java 21 | Pinned carriers on the client can starve server response threads, yielding hard-to-interpret results | Run the server on a separate JVM; separate server host as well if possible |
| Comparing against a 4-thread platform pool and concluding “virtual is always faster” | Simultaneously changed both thread type and concurrency limit | Keep thread type constant in pinning benchmarks; build a separate benchmark if comparing platform vs. virtual |
| Leaving concurrency unbounded | Exhausts file descriptors/sockets, overloads server, causes many timeouts | Use `Semaphore`, track error rates, and raise concurrency in controlled steps |
| Not awaiting `Future.get()` | May finish printing while requests are still running or silently drop exceptions | Await all Futures; treat any request failure as an invalid run |
| Measuring with `currentTimeMillis` or omitting queued time without noting it | System clock issues and unclear latency semantics | Use `nanoTime`; state explicitly whether latency includes/excludes admission wait time |
| Using different JDKs and compiling source with each JDK at different release levels | Different classfiles/APIs/syntax can alter the control | Compile once with `--release 21`; run identical classes on JDK 21 and 24 |
| Reporting a single measurement and ignoring JIT/GC | Noise easily exceeds the difference under observation | Warm up, run multiple times, use median/p95, and monitor GC/CPU |
| Seeing JDK 24 no longer pins monitors and holding locks across I/O everywhere | Lock contention and resource holding can still bottleneck | Only lock state updates that truly need it; consider moving I/O outside critical sections when preserving consistency |
| Applying `-Djdk.tracePinnedThreads` to JDK 24+ | Diagnostic flag was removed from JDK 24 | Use JFR `jdk.VirtualThreadPinned` and thread dumps on current JDKs |

## 9. Translating results into system design decisions

### 9.1. After Java 24, do you need to replace `synchronized` with `ReentrantLock`?

**Not mandatory.** Choose based on **lock semantics**:

- `synchronized` is concise and clear, automatically releasing the monitor on block exit, fitting many in-memory state-protection regions.
- `ReentrantLock` is useful when needing `tryLock`, timed lock acquisition, `lockInterruptibly`, multiple `Condition`s, or fairness policies. Must `unlock` in `finally`.
- If either type holds the lock across slow I/O, **both still serialize requests for the same key**. More effective improvements may be shrinking critical section scope, sharding locks by real keys, or changing the coordination model while preserving invariants.
- Even though JEP 491 solves **Java monitor** pinning, JNI, native code, foreign functions, and certain specialized JVM paths can still pin virtual threads to carriers. Verify with JFR instead of claiming every call path can unmount.

### 9.2. Good performance does not mean infinite load capacity

Virtual threads make I/O waiting cheaper on the JVM side, yet **downstream connection pools, max connections, rate limits, file descriptor counts, bandwidth, and service response times** still impose real limits. Use `Semaphore` or admission/backpressure mechanisms at **scarce resource boundaries**; do not attempt to “pool virtual threads” since virtual threads are designed to be created per task and terminate after the task.

### 9.3. Extending benchmarks when moving to real applications

In HTTP/JDBC applications, build scenarios:

1. **One global lock** protecting a cache/connection pool; measure lock contention and tail latency.
2. **Per-key locking** for independent data; measure throughput scaling as key/stripe counts increase.
3. **No locks held during I/O**, holding locks only while reading/modifying shared state if design permits; re-measure error rates and invariant correctness.
4. **Real JDBC/HTTP** with bounded connection pools and timeouts; record p50/p95/p99, error rates, GC, CPU, and JFR.

A throughput improvement is only meaningful when **business logic is correct**, completed request counts match without drops, and resource usage stays within bounds. Do not extrapolate production behavior from a simulated 40 ms loopback server.

## 10. Checklist and self-check questions

- [ ] Distinguish **carrier pinning**, **monitor contention**, **network I/O latency**, and **downstream saturation**.
- [ ] Run identical Java 21 bytecode on JDK 21, 24, or current LTS clients; confirm `java -version`.
- [ ] Place the server in a separate JVM; keep server, request count, concurrency, stripes, and delay constant across runs.
- [ ] Test `NO_LOCK`, `SYNC_STRIPED`, and `REENTRANT_STRIPED` with multiple independent locks.
- [ ] Measure wall-time, requests/s, p50/p95; collect errors/timeouts and record JFR when verifying causes.
- [ ] Change stripe count to **1** to prove single-lock bottlenecks still exist on JDK 24.
- [ ] Do not rely on `-Djdk.tracePinnedThreads` on JDK 24+; use JFR's `jdk.VirtualThreadPinned`.
- [ ] Before refactoring `synchronized`, consider preserving data correctness and shrinking critical sections before switching lock types.

**Question:** If JDK 24 allows virtual threads to unmount right inside `synchronized`, why are 100 requests using the same lock still slow? **Because the lock only allows one request inside the critical section at a time**, regardless of whether carriers are pinned.

**Question:** If on JDK 21, `REENTRANT_STRIPED` outperforms `SYNC_STRIPED` yet on JDK 24 they are nearly equivalent, what does that suggest? **It is consistent with the hypothesis that Java monitor pinning was resolved**, though you should confirm with JFR and rule out resource/server differences.

**Question:** Does using `Thread.sleep(40)` in the client measure JDK 24 socket read performance? **No.** It only measures scheduler waiting; the main experiment must perform real blocking I/O such as `Socket.read`.

## Official and updated references

- [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): official changes from Java 24 for monitors, waiting on monitors, and `Object.wait()`.
- [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): virtual threads becoming an official feature in Java 21.
- [Oracle Java 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): describes `synchronized` pinning limitations in Java 21; use as a **legacy version reference**, not instructions to re-apply old workarounds on JDK 24.
- [Oracle Java 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): virtual threads, carriers, residual pinning, JFR, thread dumps, and operational principles on Java 24.
- [Oracle Java 25 — Virtual Threads](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html): cross-reference documentation for the newer LTS JDK.
- [Oracle Java SE 24 — `Executors.newVirtualThreadPerTaskExecutor()`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/Executors.html#newVirtualThreadPerTaskExecutor()): executor creating a new virtual thread for each task.
- [Oracle Java SE 24 — `Semaphore`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/Semaphore.html) and [`ReentrantLock`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): concurrency limits, lock properties, and `unlock` handling.
