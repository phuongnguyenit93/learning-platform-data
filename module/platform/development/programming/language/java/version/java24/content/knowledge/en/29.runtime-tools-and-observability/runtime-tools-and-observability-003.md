# Diagnosing with jcmd Thread.vthread_scheduler and Thread.vthread_pollers

## 1. The Practical Problem: Many Virtual Threads, Where Is the Bottleneck?

Virtual threads have been a final feature since **JDK 21 (JEP 444)**. They help Java applications adopt a *thread-per-task* model at high concurrency without creating a platform thread per connection. However, a service with thousands of virtual threads is not guaranteed to process quickly: tasks may be **waiting for the scheduler to assign a carrier thread**, **waiting on socket I/O**, stuck in application code, or bottlenecked by CPU, database, or downstream services.

Two symptoms can look identical from the user's perspective:

- **Requests queued to resume execution:** many virtual threads are ready to run, but the scheduler does not have enough capacity to execute them.
- **Requests awaiting network data:** virtual threads are waiting on socket reads/writes; typically, the JDK can **unmount** them to free the carrier rather than consuming an OS thread per socket.

Looking only at `Thread.activeCount()`, carrier thread counts, or HTTP logs makes it difficult to distinguish these two states.

**JDK 24 adds two diagnostic commands to `jcmd`** under **JDK-8337199**, and they remain documented in **JDK 25, 26, and 27**:

```bash
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
```

- **`Thread.vthread_scheduler`:** prints information about the **virtual-thread scheduler**, including target parallelism, worker status/scheduler counters, and *delayed task schedulers* supporting timed operations.
- **`Thread.vthread_pollers`:** prints the **I/O pollers** serving virtual threads waiting on **socket/network I/O** operations, such as pollers for **read** and **write**.

Both are classified by Oracle as **Impact: Low** for HotSpot, making them suitable for diagnostic observation at a reasonable frequency. **Low impact is not zero impact**, and the output is an internal snapshot **rather than a standardized Java SE SLA metric set**.

This lesson belongs to the **Runtime Tools and Observability** chapter of the `JAVA_VERSION_JAVA24` module. It focuses on **how to run, read, understand limits, and combine both commands for incident investigation**, while adhering to the requirement of using only knowledge **still applicable through JDK 27 (29/11/2026)** and avoiding outdated virtual-thread pinning workarounds or obsolete internal flags.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the relationship **virtual thread → scheduler → carrier platform thread** and **I/O poller**.
2. Correctly run `jcmd <PID> Thread.vthread_scheduler` and `jcmd <PID> Thread.vthread_pollers` on a live JVM.
3. Distinguish **parallelism**, **pool size**, **mounted virtual threads**, and **queued runnable tasks** from **I/O registrations**.
4. Recognize what **cannot be inferred** from each command, avoiding false conclusions about deadlocks, pinning, or network leaks.
5. Build a Java workload using **virtual threads + loopback sockets** to observe pollers without needing an external server.
6. Additionally use **`VirtualThreadSchedulerMXBean`, `Thread.dump_to_file`, and JFR** when locating tasks/stack traces or latency root causes.
7. Troubleshoot container attach failures, user permissions, PID namespaces, and runtime images missing tools.
8. Establish an evidence-gathering process before/after tuning the scheduler or I/O dependencies.

## 2. Status of the Tools Across JDK Versions

| Version | Status | What to remember |
| --- | --- | --- |
| **JDK 21** | Virtual threads **final** (JEP 444); `Thread.vthread_scheduler`/`Thread.vthread_pollers` **not yet added**. | Virtual threads exist; use monitoring mechanisms appropriate for JDK 21. |
| **JDK 22–23** | These new diagnostic commands **do not yet appear** in upstream `jcmd`. | Do not confuse "has virtual threads" with "has both jcmd commands." |
| **JDK 24** | **JDK-8337199** adds both commands; **`jdk.management.VirtualThreadSchedulerMXBean`** (JDK-8338890) is also added. | This is the baseline milestone of the lesson. |
| **JDK 25 LTS** | Continues to include both commands and the MXBean in supported JDKs. | No preview/incubator flags needed for the diagnostic commands. |
| **JDK 26–27** | Both commands remain described in `jcmd` and current Virtual Threads documentation. | Use current syntax; **do not hardcode output structure** across JDK builds. |

**Distinguishing standard APIs from implementation:**

- **`Thread.ofVirtual()`** and `Executors.newVirtualThreadPerTaskExecutor()` are **official Java SE APIs**.
- **`jcmd`** and `Thread.vthread_*` are **JDK/HotSpot tools/diagnostic commands**, not methods callable on `java.lang.Thread`.
- **`jdk.management.VirtualThreadSchedulerMXBean`** is a **JDK-specific API**, not guaranteed by every Java SE JVM implementation to include the `jdk.management` module.
- JFR and `Thread.dump_to_file` are complementary observability tools; their information scope and overhead differ from the two commands above.

Verification sources: [Oracle JDK 24 Release Notes — JDK-8337199, JDK-8338890](https://www.oracle.com/java/technologies/javase/24all-relnotes.html), [Oracle JDK 24 `jcmd`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html), [Oracle JDK 27 Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html).

## 3. Mental Model: Scheduler Differs from Poller

```mermaid
flowchart LR
    A["App creates virtual thread"] --> B["Virtual thread ready to RUN"]
    B --> C["Virtual-thread scheduler"]
    C --> D["Carrier platform thread"]
    D --> E{"What does the task do?"}
    E -->|"CPU / Java code"| F["Runs on carrier"]
    E -->|"Socket read with no data"| G["Unmount / wait on I/O"]
    G --> H["Read I/O poller"]
    H -->|"Socket ready"| I["Re-scheduled"]
    I --> C
    E -->|"Socket write not ready"| J["Write I/O poller"]
    J -->|"Writable again"| I
    E -->|"Sleep / timed park"| K["Delayed task scheduler"]
    K -->|"Deadline expired"| I
```

The diagram above is a conceptual model; **not every syscall/socket on every OS follows the exact same branch**. The JDK may change I/O poller and scheduler implementations depending on the JDK build or platform.

### 3.1. A Virtual Thread Is Not Equivalent to a Carrier

- **Virtual thread:** a lightweight `Thread` object coordinated by the JDK; many tasks can coexist.
- **Carrier:** a platform thread currently *mounting* and executing one virtual thread at a time.
- **Scheduler:** schedules work to start or resume virtual threads, defaulting to `ForkJoinPool` in HotSpot.
- **Unmount:** a virtual thread yields its carrier when waiting on a supported operation; the carrier can serve another virtual thread.
- **Remount:** once I/O/timer/condition becomes ready, the virtual thread is placed back onto the run schedule.

**There is no rule "10,000 virtual threads = 10,000 carrier threads."** The main benefit of virtual threads is scalability for tasks that **frequently wait on I/O**, not making CPU-bound algorithms run faster.

### 3.2. Scheduler Queue Differs from Network I/O Wait

A virtual thread may be:

1. **Running** Java code on a carrier.
2. **Ready to resume** but waiting its turn in the scheduler queue.
3. **Waiting on socket I/O** that is not ready yet, monitored by a poller.
4. **Sleeping or awaiting a timeout** via the timer/delayed scheduler.
5. **Waiting on a lock/monitor/condition**, not necessarily in a network poller.
6. **Executing in a native/VM frame**, which may incur special restrictions.

Therefore, **poller registrations do not represent all blocked virtual threads**, and **the scheduler queue does not equal tasks waiting on sockets**. To know where a specific request is, you must correlate **thread dumps, JFR, traces, and application metrics**.

## 4. Preflight: Finding the Right JVM, Right PID, Right Tool

Both diagnostic commands operate on a **live JVM**, so you need a **JDK containing `jcmd`**, the target process, and appropriate permissions. These are not startup flags like `java -XX:...`.

### 4.1. Identifying the JDK and PID

```bash
java -version
jcmd -l
```

`jcmd -l` lists Java processes visible to the tool, along with PID and class/JAR description when available. Then run:

```bash
jcmd <PID> VM.version
jcmd <PID> VM.command_line
jcmd <PID> help
```

Replace **`<PID>`** with an **actual PID number** (for example `12345`) rather than typing literal `<`/`>` into the shell. `VM.version`/`VM.command_line` help ensure you are inspecting the right **server/container JVM** instead of another Java process.

**Permissions and environment notes:**

- `jcmd` must run **on the same machine** as the target JVM and usually requires the **same effective user and group identifiers**; it operates through the attach/diagnostic mechanism provided by the JVM.
- In containers, **`jcmd -l` from the host may not see processes** running in a separate PID namespace; run the tool inside the container or from the appropriate namespace/attach point.
- If a minimal runtime image lacks `jcmd`/the `jdk.jcmd` module, use a compatible **diagnostics image/JDK toolchain** rather than assuming every minimal JRE includes all tools.
- A JVM started with **`-XX:+DisableAttachMechanism`** or in a restricted security environment may refuse attaches. Do not arbitrarily disable production hardening just to run a demo.
- Prefer tools **matching the vendor/JDK build** of the target process, especially with custom runtimes or JDK patch updates.

### 4.2. Verifying Both Commands Exist in the Live JVM

```bash
jcmd <PID> help Thread.vthread_scheduler
jcmd <PID> help Thread.vthread_pollers
```

If supported by the JVM, `help` prints a description and impact level. If it reports "Unknown diagnostic command," check the **JDK version** and **JVM implementation** before looking for application bugs.

Neither command in HotSpot/JDK 24–27 **requires `--enable-preview`, `--add-modules jdk.incubator.vector`, or `--enable-native-access`**. These are not preview/incubator features, nor are they APIs loading native code.

### 4.3. Running the Two Main Commands

```bash
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
```

Run against a process that is **alive and carrying a workload**. An exited application has no scheduler/poller left to inspect; an application that has not created virtual threads or performed network I/O may show **no significant data yet**.

## 5. What Does `Thread.vthread_scheduler` Print?

The command:

```bash
jcmd <PID> Thread.vthread_scheduler
```

prints the **default virtual-thread scheduler** and the JVM's schedulers for **delayed/timed operations** (such as sleeping or timed parking).

In HotSpot versions, the scheduler section usually resembles a `ForkJoinPool` object with internal state info. To read it, avoid tying yourself to an exact output string; look at **the information groups**:

| Field / group | Meaning | What must not be inferred |
| --- | --- | --- |
| **Parallelism / target parallelism** | Target number of concurrent platform threads to execute virtual threads per the scheduler. | Not the maximum number of virtual threads. |
| **Pool size / worker threads** | Number of carrier/platform worker threads created by the scheduler and not yet terminated. | Not the total number of tasks; can exceed target parallelism. |
| **Active / running workers** | Activity counters at snapshot time (names and counts can vary by JDK). | Not process CPU utilization %. |
| **Queued tasks/submissions** | Tasks waiting for the scheduler to start or **resume**. | Not total waiting network sockets. |
| **Work steals / internal counters** | Indicators of `ForkJoinPool` work-stealing activity when displayed by the implementation. | Does not directly prove deadlock or low throughput. |
| **Delayed task schedulers** | Components supporting waking virtual threads by deadline/timer. | Not all socket I/O pollers; do not sum all queues into a single "thread count." |

Illustrative **conceptual layout, not verbatim output**:

```text
Virtual thread scheduler (ForkJoinPool)
    target parallelism  -> target concurrency limit
    workers/pool size   -> current platform worker threads
    queued work         -> tasks waiting to run or resume
Delayed task schedulers
    timer queues        -> tasks awaiting deadlines
```

When inspecting actual output, you may see a `ForkJoinPool[...]` line containing labels like `parallelism`, `size`, `active`, `running`, `tasks`, `submissions`, `steals`, plus lines for auxiliary schedulers. **Do not write a production parser relying verbatim on these labels across JDK 24–27.** If you need data with a stronger API contract, see **`VirtualThreadSchedulerMXBean`** in Section 8.

### 5.1. "Queued" Is Not "Sleeping Virtual Threads"

When a virtual thread waits on I/O with **no data yet**, it may be managed by a **poller**. Once the socket becomes ready, the task **is submitted to the scheduler** to resume. Therefore:

- **Persistently high** queued tasks can indicate carrier/CPU contention or that the scheduler cannot keep up with ready tasks.
- **High** pending socket reads can be a normal state for a server holding many idle connections.
- A single measurement of **`queued=0`** does not prove no virtual threads are waiting on I/O, timers, or locks.
- A single measurement of **`queued>0`** is insufficient to prove a scheduler bug or a need for more carriers.

You need **a series of snapshots, throughput/latency, CPU, and workload context** to draw conclusions.

### 5.2. Why Can Pool Size Differ from Parallelism?

According to the `VirtualThreadSchedulerMXBean` Javadoc, pool size is the number of created and unterminated workers, which **can exceed target parallelism**. Target parallelism is a **scheduling target**, not always a hard cap on existing workers in the process.

If you see pool size rising:

- Check **blocking** conditions, scheduler behavior, and load context.
- Do not immediately conclude "thread leak" solely from pool size > parallelism.
- Cross-check CPU, native memory, OS thread count, mounted virtual threads, and GC pressure.
- Do not use `poolSize` as a measure of total application virtual threads.

## 6. What Does `Thread.vthread_pollers` Print?

The command:

```bash
jcmd <PID> Thread.vthread_pollers
```

shows **the pollers supporting blocking socket/network I/O for virtual threads**. Output may include sections like:

```text
Read I/O pollers:
    [0] <poller type> [registered = <count>, owner = <thread>]
    ...

Write I/O pollers:
    [0] <poller type> [registered = <count>, owner = <thread>]
    ...
```

This is an **illustrative output skeleton based on common OpenJDK structure**, not a captured snapshot or guarantee of specific poller class names. Some configurations/JDKs may include a **Master I/O poller** or different formatting. Run `jcmd` on a real JVM to see available fields.

### 6.1. Meaning of "Read" and "Write" Here

| Field | Correct interpretation |
| --- | --- |
| **Read I/O pollers** | Components waiting for read events from descriptors/channels needed by virtual threads. |
| **Write I/O pollers** | Components waiting for writable events, typically when socket output can no longer write immediately. |
| **registered = N** | Number of I/O registrations currently managed by the poller at snapshot time (implementation-specific). |
| **owner = ...** | Thread/object managing the poller per runtime configuration, not the "owner" of an HTTP request. |
| **[0], [1], ...** | Poller index in the printed list, not a virtual thread ID. |
| **Master poller** (if present) | Higher-level poller component in certain modes/platforms. |

**Three things not to infer:**

1. **`registered=N` does not necessarily equal N virtual threads.** A registration relates to a descriptor/event; it is not the total number of futures, HTTP requests, or all `Socket` objects.
2. **Pollers do not represent all application I/O:** filesystem I/O, native blocking in JDBC drivers, locks, DNS, and many other operations use separate mechanisms.
3. **Having read registrations does not mean scheduler starvation.** A server with many idle keep-alive connections can have many sockets waiting to read while CPU is idle and the scheduler queue is very low.

### 6.2. When Do Read and Write Differ?

- Many virtual threads calling `Socket.getInputStream().read()` before the peer sends data: you may see many **read registrations**.
- When the application writes to a socket whose send buffer is full: you may see **write registrations**.
- For network operations that complete immediately, registrations can be 0 in a snapshot even though the app uses network I/O.
- Poller implementations/providers can differ across Linux, macOS, and Windows. Do not hardcode `sun.nio.ch.*`/`epoll`/`kqueue` class names in portable reports.

**Do not look at poller numbers to measure HTTP throughput directly.** Use request metrics and connection/byte counters from the application/network stack to know real load.

## 7. Java Demo: Creating Virtual Threads Waiting on Loopback Sockets

We can create a workload with no dependency on a database, HTTP server, or external system. The program opens a `ServerSocket` on the **loopback interface**, creates many **virtual threads** that connect to the server, and waits to **read one byte** that the server intentionally does not send during the observation window. Meanwhile, another terminal runs the two `jcmd` commands.

**Purpose:** produce real socket reads likely to use pollers; not a tuning benchmark or direct simulation of production load.

### 7.1. File `VirtualThreadPollerDemo.java`

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class VirtualThreadPollerDemo {
    public static void main(String[] args) throws Exception {
        int clients = args.length >= 1
                ? Integer.parseInt(args[0]) : 48;
        int holdSeconds = args.length >= 2
                ? Integer.parseInt(args[1]) : 90;

        if (clients < 1 || clients > 256
                || holdSeconds < 10 || holdSeconds > 300) {
            throw new IllegalArgumentException(
                    "clients=1..256, holdSeconds=10..300");
        }

        InetAddress loopback = InetAddress.getLoopbackAddress();
        CountDownLatch connected = new CountDownLatch(clients);
        List<Socket> peers = new ArrayList<>();
        List<Future<Integer>> results = new ArrayList<>();

        try (ServerSocket server =
                     new ServerSocket(0, clients, loopback);
             ExecutorService tasks =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            // Acceptor is also a virtual thread, running in this JVM.
            Thread acceptor = Thread.ofVirtual()
                    .name("demo-acceptor")
                    .start(() -> {
                        try {
                            for (int i = 0; i < clients; i++) {
                                peers.add(server.accept());
                            }
                        } catch (IOException e) {
                            throw new UncheckedIOException(e);
                        }
                    });

            for (int i = 0; i < clients; i++) {
                results.add(tasks.submit(() -> {
                    try (Socket client = new Socket(loopback,
                            server.getLocalPort())) {
                        connected.countDown();

                        // Server keeps socket open but sends NO bytes.
                        // On HotSpot, the virtual thread is typically
                        // unmounted to wait on a network I/O poller.
                        return client.getInputStream().read();
                    }
                }));
            }

            // Only read peers list after acceptor.join().
            acceptor.join();
            connected.await();

            // A sleeping virtual thread creates a timed operation.
            Thread timer = Thread.ofVirtual()
                    .name("demo-timer")
                    .start(() -> {
                        try {
                            Thread.sleep(Duration.ofSeconds(holdSeconds));
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                        }
                    });

            System.out.println("PID = "
                    + ProcessHandle.current().pid());
            System.out.println("Connected clients = " + clients);
            System.out.println("Observation window = "
                    + holdSeconds + " seconds");
            System.out.flush();

            Thread.sleep(Duration.ofSeconds(holdSeconds));

            // Close server-side sockets: client reads receive EOF.
            for (Socket peer : peers) {
                peer.close();
            }
            for (Future<Integer> task : results) {
                int received = task.get();
                if (received != -1) {
                    throw new AssertionError("Unexpected input byte");
                }
            }
            timer.join();
            System.out.println("Done");
        }
    }
}
```

**Notes on demo behavior:**

- `newVirtualThreadPerTaskExecutor()` creates **a new virtual thread per task**, rather than limiting a pool to 48 OS threads.
- `getInputStream().read()` waits for a byte from the peer during the observation window; server-side sockets stay open and send nothing. On HotSpot this typically creates **read I/O registrations**.
- `Thread.sleep(Duration)` in another virtual thread illustrates a **timed operation** for the scheduler, not a socket poller.
- `peers` is only read/closed by main after `acceptor.join()`, so the example avoids concurrent access to a modifying `ArrayList`.
- `Connected clients` means the sockets have connected and tasks have reached the point right before `read()`; for a very brief moment some clients might not yet be fully parked, so capture snapshots **after the program prints PID**.
- The test program uses **loopback connections, writes no sensitive data**, and caps clients at 256 to avoid creating thousands of arbitrary file descriptors.
- After the observation window, closing server-side sockets causes client reads to receive **EOF (`-1`)**; the program waits for tasks to complete and exits normally.
- If the OS/container has a low file descriptor limit or loopback is unavailable, the demo may fail before the observation phase; lower clients and check the OS.

### 7.2. Compiling and Running on JDK 24–27

In **terminal A**, using a JDK with virtual threads:

```bash
javac --release 24 VirtualThreadPollerDemo.java
java VirtualThreadPollerDemo 48 90
```

Program output will look like:

```text
PID = 12345
Connected clients = 48
Observation window = 90 seconds
... program continues running during observation ...
Done
```

**`12345` is only an illustrative number.** Use the **actual PID** from the output; do not copy the sample number.

In **terminal B** (same machine/container, same permissions):

```bash
jcmd 12345 help Thread.vthread_scheduler
jcmd 12345 Thread.vthread_scheduler
jcmd 12345 Thread.vthread_pollers
```

Replace `12345` with the real PID. You can run it a second time after a few seconds to compare snapshots:

```bash
jcmd 12345 Thread.vthread_scheduler
jcmd 12345 Thread.vthread_pollers
```

**Qualitative expectations, not fixed numbers:**

- The scheduler may report a **small or zero queue** because most clients are **unmounted waiting on I/O**, not CPU-ready.
- Read pollers typically show **nonzero registrations** while socket reads are waiting.
- Write pollers may show no registrations if the program **never attempts to write into a full socket buffer**.
- The delayed/timed scheduler section may show activity supporting the demo virtual thread's `Thread.sleep`.
- Once the program closes sockets and exits, there is no process left to attach to; **`jcmd` will fail** if you keep using the old PID.

**Do not make "48 clients → exactly 48 read registrations" an automated assertion.** Numbers depend on OS, JDK, socket implementation, and capture timing; inspect the actual output.

### 7.3. Windows PowerShell

The `java`/`javac` commands here are single-line, so they work on Windows PowerShell if using the right JDK and compiler. For example:

```powershell
javac --release 24 VirtualThreadPollerDemo.java
java VirtualThreadPollerDemo 24 90
```

In another PowerShell window:

```powershell
jcmd 12345 Thread.vthread_scheduler
jcmd 12345 Thread.vthread_pollers
```

Windows may have a different poller implementation from Linux, so **do not assert specific class names or a fixed number of pollers**.

## 8. Cross-Checking the Scheduler with `VirtualThreadSchedulerMXBean` (JDK 24+)

JDK 24 also added the **`jdk.management.VirtualThreadSchedulerMXBean`** interface in the **`jdk.management`** module. This is the choice when JMX/metrics tooling needs to monitor the scheduler **periodically** rather than relying on manual `jcmd` snapshots.

**Official Javadoc:** [VirtualThreadSchedulerMXBean, Since 24](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html).

| MXBean Method | Meaning |
| --- | --- |
| `getParallelism()` | Scheduler's target parallelism. |
| `getPoolSize()` | Number of initialized and unterminated platform worker threads; may exceed parallelism; `-1` if unknown. |
| `getMountedVirtualThreadCount()` | Estimated number of virtual threads mounted on carriers; `-1` if unknown; **may overestimate**. |
| `getQueuedVirtualThreadCount()` | Estimated number of virtual threads queued to start/resume; `-1` if unknown; **may overestimate**. |
| `setParallelism(int)` | **Changes target** in supported runtimes; should not be called automatically by monitoring. |

The MBean name is **`jdk.management:type=VirtualThreadScheduler`**. In a Java program, obtain it with **`ManagementFactory.getPlatformMXBean(...)`**.

### 8.1. Example Reading Metrics Without Changing Configuration

Create **`VirtualSchedulerMXBeanDemo.java`**:

```java
import java.lang.management.ManagementFactory;
import jdk.management.VirtualThreadSchedulerMXBean;

public final class VirtualSchedulerMXBeanDemo {
    public static void main(String[] args) throws Exception {
        // Initialize scheduler with a short-lived virtual thread.
        Thread starter = Thread.startVirtualThread(() -> {});
        starter.join();

        VirtualThreadSchedulerMXBean bean =
                ManagementFactory.getPlatformMXBean(
                        VirtualThreadSchedulerMXBean.class);

        if (bean == null) {
            throw new IllegalStateException(
                    "VirtualThreadSchedulerMXBean unavailable");
        }

        System.out.println("parallelism = " + bean.getParallelism());
        System.out.println("poolSize = " + bean.getPoolSize());
        System.out.println("mounted = "
                + bean.getMountedVirtualThreadCount());
        System.out.println("queued = "
                + bean.getQueuedVirtualThreadCount());
    }
}
```

Compile and run on **JDK 24–27 with the `jdk.management` module**:

```bash
javac --add-modules jdk.management VirtualSchedulerMXBeanDemo.java
java --add-modules jdk.management VirtualSchedulerMXBeanDemo
```

**No fixed output values:** CPU count/container limits and workload make parallelism/poolSize vary; mount/queue counts can already be 0 right after the demo thread completes.

This is a **JDK-specific management API**, not a required dependency for a pure Java SE library. If deploying with a custom `jlink` image, ensure `jdk.management` is in the runtime if code requires it. For long-term JMX monitoring, consider security controls and sampling frequency.

### 8.2. How Do `jcmd` and MXBean Differ?

- `jcmd Thread.vthread_scheduler`: **diagnostic snapshot** from a live process; useful during incidents when the app lacks built-in metrics.
- `VirtualThreadSchedulerMXBean`: **management interface** with more stable names/methods for collecting metrics or adjusting target parallelism.
- **Neither replaces application tracing**: they describe the JVM scheduler, not which endpoint, SQL query, or external API causes request latency.
- `Thread.vthread_pollers` has no **1:1 equivalent** in `VirtualThreadSchedulerMXBean`; tracking specific sockets still requires other I/O metrics/tracing.

**Do not automatically call `setParallelism` on a single spike in queued.** Adjusting the scheduler can worsen contention, CPU throttling, and distort baselines. It is a tuning action requiring testing, CPU/latency measurement, and rollback capability.

## 9. Reading Both Commands Together to Guide Diagnostics

The scenario table below lists **hypotheses to verify**, not a definitive algorithm for concluding root cause from two snapshots alone.

| Scheduler | Pollers | Reasonable hypothesis | Next step |
| --- | --- | --- | --- |
| **Sustained high queue** | Low read/write | Many runnable tasks competing for CPU/carriers; CPU-bound work or contention. | CPU/JFR profile, stack dumps, track queue over multiple samples and p99. |
| Low queue | **High read registrations** | Many connections waiting on data; may be normal with keep-alive or slow downstream. | Socket/network metrics, request traces, timeouts, actual connection count. |
| Low queue | **High write registrations** | Backpressure in network send path, slow reader peer/full buffers. | Output buffer metrics, network throughput, client behavior, timeouts. |
| High queue | High poller registrations | High concurrent connection load, many ready events, or CPU falling behind. | Compare CPU quota, arrival rate, p95/p99, poller/scheduler time series. |
| Low queue | Low pollers | No evidence of scheduler or network poller bottleneck at that moment. | Investigate locks, DB, OS, downstream, memory/GC; re-capture when issue recurs. |
| Pool size larger than parallelism | Any | May result from worker management/compensation; **not automatically a leak**. | Observe pool trend, carrier stacks, native memory, CPU. |
| Normal scheduler | Normal pollers but high p99 | Bottleneck outside scope of both commands: DB, disk, TLS, locks, GC, app queues. | Distributed tracing, thread dump, JFR, dependency metrics. |

### 9.1. Controlled Snapshot Pattern

During investigation, capture snapshots at:

1. **Light-load baseline**, recording JDK vendor/build, `java -version`, CPU/cgroup configuration.
2. **When load rises or p99 degrades**, run both commands **back-to-back in the same interval**.
3. **After 5–10 seconds**, run again; compare trends instead of trusting one instantaneous value.
4. Correlate with **requests/s, error rate, CPU throttling, active connections, and GC metrics**.
5. If sustained high queue or abnormal poller registrations appear, escalate to deeper dumps/JFR/tracing.

Internal counters may accumulate from startup or use different units; **do not directly sum them** into "system-wide virtual thread count."

### 9.2. Recognizing Starvation and Backpressure

**Scheduler starvation** can occur when runnable work waits long because CPU/carriers are occupied. Indirect signs are **persistent queuing and rising real latency**, though stack/CPU profiles are needed to see why.

**I/O backpressure** appears when peers/network/producers/consumers cannot keep up. Signs may include write registrations or prolonged read waits, yet **pollers do not report per-request latency**. Measure bytes, read/write durations, socket timeouts, and downstream queue depth.

**Do not fix a network queue by blindly raising scheduler parallelism**, and do not raise socket counts simply because the queue is high without understanding the CPU budget.

## 10. When Stack Traces Are Needed: `Thread.dump_to_file` Instead of Just `Thread.print`

The two specialized commands only summarize scheduler/pollers; they **do not list which Java method each virtual thread is in**.

When suspecting a deadlock, hung request, or looping virtual thread, a thread dump may be needed.

### 10.1. Dumps Including Virtual Threads

```bash
jcmd <PID> Thread.dump_to_file -format=plain /tmp/vthreads.txt
jcmd <PID> Thread.dump_to_file -format=json /tmp/vthreads.json
```

**Note:** `-format=plain` or `json` syntax is listed in the `jcmd` manpage; some Virtual Threads guides say `text` for plain text. **Check `jcmd <PID> help Thread.dump_to_file` on the target runtime**, preferring the values actually supported. With `-format=json`, output is suited for structured analysis.

These files are written **on the filesystem visible to the JVM process**, not necessarily the same host path if the JVM runs inside a container. Choose a location with proper permissions and disk space; dumps can contain thread names, stack frames, and sensitive operational data.

A `Thread.dump_to_file` dump:

- Includes **platform and virtual threads**.
- Contains state, stack, and relevant lock information.
- **Is not necessarily an instantaneously consistent snapshot**; the JVM does not pause the entire process to write this dump format.
- **Does not automatically perform deadlock detection** just because lock fields exist.
- Can become quite large with hundreds of thousands of virtual threads; higher cost than the two `vthread_*` commands.

### 10.2. `Thread.print` Is Not a Full Virtual-Thread Dump

```bash
jcmd <PID> Thread.print
```

Per current JDK guides, `Thread.print` describes **platform threads and mounted virtual threads** in a VM dump. It can be helpful to see **what carriers are running**, but **is not a complete way to list every unmounted virtual thread waiting on a socket**.

If the goal is **every virtual thread with a Java stack**, prefer `Thread.dump_to_file` on supporting JDKs. If the goal is quick worker-level inspection, start with `Thread.vthread_scheduler` and `Thread.vthread_pollers` to avoid generating oversized dumps.

### 10.3. Why Not Immediately Take a Heap Dump?

`jcmd <PID> GC.heap_dump` can export an HPROF file containing virtual threads/objects, but incurs **much higher memory, disk, pause, and data exposure costs** than the two commands at the start of this lesson. Only run it when investigating **retention/leaks**, with proper authorization and operational budget.

## 11. Using JFR to Find Causes Beyond Scheduler/Pollers

**Java Flight Recorder (JFR)** provides events for virtual threads, socket I/O, locks, GC, CPU, and more. When scheduler queue or poller output suggests anomalies, record JFR and correlate with request spans.

### 11.1. Minimal Recording in Test Environments

```bash
java -XX:StartFlightRecording=filename=virtual-threads.jfr,dumponexit=true \
     -jar app.jar
```

If the application is already running, use an appropriate JFR command:

```bash
jcmd <PID> JFR.start name=vt-check settings=profile duration=60s \
     filename=virtual-threads.jfr
```

The line above illustrates Linux/macOS shells; `profile`, `duration`, and enabled events depend on the JDK/JFR configuration. **Do not assume every event/stack trace is enabled** if a minimal recording configuration is used.

Inspect selected event types:

```bash
jfr print --events \
  jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed,jdk.SocketRead,jdk.SocketWrite \
  virtual-threads.jfr
```

### 11.2. Useful Events

| JFR event | What to read? | Limitations |
| --- | --- | --- |
| **`jdk.VirtualThreadPinned`** | Virtual thread was pinned, preventing carrier release during a blocking operation, when enabled. | Not every waiting scenario; thresholds/settings affect event counts. |
| **`jdk.VirtualThreadSubmitFailed`** | Failure when submitting/resuming a virtual thread, potentially linked to resource exhaustion. | Not the total count of queued tasks. |
| **`jdk.VirtualThreadStart` / `End`** | Virtual thread lifecycle when explicitly enabled. | Usually **disabled by default** because it can produce massive event volume. |
| **`jdk.SocketRead` / `SocketWrite`** | Duration of socket operations and stack/correlation if configured. | Does not automatically classify every network wait across all APIs/providers. |
| GC, CPU, lock/monitor events | Check causes outside network pollers. | Must be analyzed alongside application traces and workload. |

### 11.3. Important Change Since JDK 24: `synchronized` No Longer Pins the Old Way

**JEP 491 — Synchronize Virtual Threads without Pinning** was delivered in **JDK 24**. Since then, ordinary `synchronized` **no longer causes carrier pinning as before JDK 24** when a virtual thread blocks on a monitor. Therefore, avoid outdated guidance like "whenever you see `synchronized`, convert it to `ReentrantLock` to cure all pinning."

However, **pinning can still occur** in other situations such as inside **native/foreign/VM frames**, certain special VM states, or waiting under constrained conditions. JFR `jdk.VirtualThreadPinned` on current JDKs remains useful when investigating cases with evidence.

**Distinction:** pinned carriers can affect scheduler availability, but pinning cannot be confirmed solely by `Thread.vthread_scheduler`. You need **JFR stack traces and blocking conditions**.

## 12. Scheduler Configuration: Observe First, Do Not Tune Blindly

In HotSpot, target scheduler parallelism typically starts near **`Runtime.getRuntime().availableProcessors()`** and is affected by container CPU/cgroup configuration. The `Thread` Javadoc describes these **implementation-specific system properties**:

```text
-Djdk.virtualThreadScheduler.parallelism=<N>
-Djdk.virtualThreadScheduler.maxPoolSize=<N>
```

These properties are provided for certain runtime configuration scenarios and are **not Java SE APIs guaranteed uniformly across every JVM**.

### 12.1. When Should You Not Change Parallelism?

- Queue rises in a **single isolated snapshot**.
- Container CPU quota is already saturated; adding carriers can increase context switching/throttling.
- Many socket reads await I/O while the scheduler queue remains low.
- High p99 is due to slow downstream DB/network.
- Latency budget, throughput, and actual allocated CPUs are unknown.
- No baseline/rollback exists, or the app has not been tested under scheduler changes.

**Do not think increasing parallelism raises the virtual thread limit.** A scheduler with few carriers can still manage thousands of unmounted virtual threads waiting on I/O. Changing parallelism affects how many tasks **run concurrently on CPU**, not directly I/O latency.

### 12.2. When Benchmarking a Change

Assuming the JDK vendor/build supports the property above:

```bash
# Default control.
java -jar app.jar

# Experiment: set custom target parallelism.
java -Djdk.virtualThreadScheduler.parallelism=4 \
     -jar app.jar
```

The command above **only illustrates an A/B test**, not a recommendation of `4` for all servers. Hold workload, `-Xmx`, CPU quota, JDK, and GC constant while measuring CPU/throughput/p95/p99. If using JMX, observe the target via `VirtualThreadSchedulerMXBean.getParallelism()`.

Increasing `maxPoolSize` should not be treated as a universal fix for native blocking or resource exhaustion; you must understand the exact mechanism, OS limits, and risks of increasing platform thread counts.

## 13. Production Runbook: Three Tiers of Observation

### 13.1. Tier 1 — Lightweight Snapshots, Without Touching Heap Dumps

```bash
jcmd <PID> VM.version
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
```

Record:

- Measurement timestamp and timezone.
- PID, JDK vendor/build, VM version, and container/pod ID as applicable.
- Scheduler target parallelism, pool/queue/counters if present in output.
- Read/write poller registrations and poller counts if present in output.
- CPU/quota, requests/s, p95/p99, socket counts, and errors/timeouts for the same window.

**Do less, repeat meaningfully**—do not invoke diagnostic commands at unbounded high frequency in production.

### 13.2. Tier 2 — When Stack Traces or Metric Series Are Needed

When two snapshots show persistent bottlenecks, choose:

- **`Thread.dump_to_file -format=json`** to inspect virtual threads/stacks/locks.
- **`VirtualThreadSchedulerMXBean`** to sample parallelism, pool, and mounted/queued counts periodically.
- **JFR** with virtual thread, socket I/O, native frame, CPU, and GC events.
- **Application tracing** to correlate virtual threads/requests with network, SQL, and dependencies.

Security note: thread dumps can contain **usernames, SQL, URLs, paths, package names, and business values** depending on stacks/metadata. Control storage and access permissions.

### 13.3. Tier 3 — Deep Root Cause and Remediation Actions

Once you have evidence:

1. If **runnable queue** is high while CPU is saturated: review CPU-bound work, algorithmic hotspots, thread contention, CPU quota, and GC/JIT.
2. If **socket read waits** rise alongside downstream p99: inspect timeouts, pool/connection lifetimes, remote service latency, and network health.
3. If **socket write waits** rise: check peer backpressure, kernel send buffers, bandwidth, and protocol framing.
4. If **native/VM pinning** occurs: investigate JFR call stacks, JNI/FFM, library implementations, and ways to reduce blocking.
5. If **virtual threads are held alive unnecessarily**: check locks, unbounded queues, resource lifecycles, and cancellation.
6. If scheduler/poller metrics remain normal: pivot to DB traces, locks, GC, OS scheduling, disk I/O, heap retention, or service dependencies.

**Every change** must have before/after testing and a rollback plan. The ultimate goal is **throughput, latency, and business stability**, not merely driving a `jcmd` counter to 0.

## 14. Troubleshooting Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Unknown diagnostic command 'Thread.vthread_scheduler'` | JDK too old (pre-24), unsupported VM, different runtime vendor. | Check `VM.version`, `jcmd <PID> help`; use a suitable JDK 24+. |
| `jcmd -l` does not list JVM in Docker/Kubernetes | Different PID namespace, tool running outside the same environment. | Run inside the appropriate namespace/container, obtain real process PID. |
| Attach reports insufficient permissions | Different user/group, attach disabled, or OS permission restrictions. | Use proper policy-compliant privileges; do not arbitrarily disable hardening. |
| Container has `java` but no `jcmd` | JRE/custom `jlink` image stripped diagnostic tooling. | Use a compatible JDK/diagnostics image via approved processes. |
| `jcmd` reports process does not exist | Wrong PID or program already exited. | Check lifecycle/new PID, lengthen demo window within reason. |
| `scheduler` output shows no active pool yet | JVM has not created virtual threads or workload is very light. | Start a virtual thread first; measure during an active load window. |
| Scheduler queue is 0 in socket demo | Clients **unmounted waiting on I/O**, needing no CPU immediately. | Check `Thread.vthread_pollers`/thread dump; this may be the expected result. |
| Poller registrations 0 despite app having virtual threads | No sockets waiting at measurement instant, or tasks waiting on other conditions. | Trigger real read waits, verify I/O path, capture multiple snapshots. |
| Many read registrations with low CPU | Idle/keep-alive sockets or waiting on peer, not necessarily starvation. | Compare remote latency, socket lifetimes, timeouts, and tracing. |
| No write registrations visible | App is not experiencing send-buffer backpressure. | Do not assume poller failure; inspect write workload. |
| `registered = N` differs from HTTP request count | Registration corresponds to descriptor/event, not a request counter. | Use connection metrics and application request metrics. |
| Pool size larger than parallelism | Scheduler may create/keep workers beyond target. | Observe trend and stacks/CPU; do not infer a leak from one sample. |
| `Thread.print` omits waiting virtual threads | VM dump does not replace `Thread.dump_to_file` including virtual threads. | Use JSON/plain dump-to-file or JFR for fuller detail. |
| JFR records no `VirtualThreadPinned` | No event exceeded threshold, event disabled, or cause is not pinning. | Check settings and JFR stacks/tracing; do not deduce from absent events. |
| Seeing `synchronized` and concluding JDK 21-style pinning | Outdated guidance ignoring JEP 491 (JDK 24). | Evaluate new runtime behavior; inspect JFR native/VM frames. |
| Changing parallelism worsens p99 | CPU contention/throttling or root bottleneck is in I/O. | Roll back; measure under identical workload and CPU budget. |
| Old parser fails to read output | Text format/internals changed across JDK updates. | Prefer MXBean for metrics; test parsers per version if unavoidable. |

## 15. Hands-on Exercises and Checklist

### 15.1. Exercises

1. Find item **JDK-8337199** in the [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html); confirm the exact names `Thread.vthread_scheduler` and `Thread.vthread_pollers`.
2. Explain the differences between **virtual thread**, **carrier**, **scheduler**, **I/O poller**, and **timed scheduler**.
3. Run `jcmd <PID> help` on a JDK 24+ JVM, record the **Impact** of both commands, and explain why they are not equivalent to `GC.heap_dump`.
4. Run `VirtualThreadPollerDemo` with 24 and 48 clients. Compare read poller registrations **at corresponding moments**, and explain why they do not always equal the exact client count.
5. In the demo, identify the state where the scheduler queue is low yet read registrations are large; explain why the application can still operate normally.
6. Modify the demo so the server **sends one byte** to each client after a delay; observe read registrations drop and client tasks complete. Keep resource lifecycles clean.
7. Build two small tables: one for **scheduler parallelism/pool/queued**, one for **poller read/write/registered**. Why shouldn't you add the two tables together as "total virtual threads"?
8. Run `VirtualSchedulerMXBeanDemo` and compare parallelism/pool size against `Thread.vthread_scheduler`. Explain the meaning of `-1` in estimated metrics.
9. Take a `Thread.dump_to_file -format=json` dump and locate virtual threads waiting in `SocketInputStream.read`; verify that the dump is not a consistent STW snapshot.
10. Record JFR for a test workload; explain why a `jdk.VirtualThreadPinned` event does not mean every `synchronized` in JDK 27 pins the carrier.
11. Design an incident workflow: p99 rises, scheduler queue is high, read poller registrations are near 0. What will you inspect before changing parallelism?
12. Test `java -Djdk.virtualThreadScheduler.parallelism=2` **on a test machine**, measure CPU/latency, and roll back; why is 2 not a general production recommendation?
13. Describe how to get the PID from a container/Kubernetes, user/group permissions for attach, and retention policies for `.jfr`/dump files.
14. Read the JDK 27 `jcmd` manpage, distinguishing `Thread.print` from `Thread.dump_to_file` and the two diagnostic commands in this lesson.
15. Build a matrix across **JDK 21, 24, 25 LTS, 27** for the presence of virtual threads, both `jcmd` commands, and the MXBean.

### 15.2. Observability Verification Checklist Before Concluding

- [ ] Verified **JDK build and vendor** in the target runtime, not just on a laptop.
- [ ] Confirmed both commands appear in `jcmd <PID> help` for that JVM.
- [ ] Distinguished **scheduler queue** from **network poller registrations**.
- [ ] Captured snapshots across **multiple timestamps** when p95/p99 or throughput fluctuates.
- [ ] Checked CPU/cgroup quota, request counts, and downstream health before tuning.
- [ ] Did not treat `queued=0` as no virtual threads waiting on I/O.
- [ ] Did not treat `registered=N` as strictly N virtual threads, N requests, or N connections.
- [ ] Did not treat `poolSize > parallelism` alone as a platform-thread leak.
- [ ] Used `Thread.dump_to_file`/JFR when stack traces or pinning investigations were needed.
- [ ] Accounted for JDK 24+ behavior with JEP 491 rather than recommending JDK 21 pinning workarounds.
- [ ] Did not hardcode diagnostic command text formats into production parsers.
- [ ] Secured access permissions for diagnostic outputs, JFR, and thread dumps.
- [ ] Prepared a benchmark/rollback plan before changing scheduler properties or I/O timeouts.
- [ ] Checked attach capability and presence of `jdk.jcmd` in the runtime image.

## 16. Official Documentation and Conclusion

### 16.1. Authoritative References

- [Oracle — Consolidated JDK 24 Release Notes, JDK-8337199](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): **two new `jcmd` commands**; scheduler, delayed tasks, and I/O pollers.
- [Oracle — Consolidated JDK 24 Release Notes, JDK-8338890](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): **VirtualThreadSchedulerMXBean** added in JDK 24.
- [Oracle JDK 24 — `jcmd` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html): syntax, permissions, PID, help, **Low** impact level for both commands.
- [Oracle JDK 25 — `jcmd` command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): confirms continued support for both commands.
- [Oracle JDK 27 — `jcmd` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): current syntax of `Thread.vthread_scheduler`, `Thread.vthread_pollers`, `Thread.dump_to_file`.
- [Oracle JDK 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): scheduler model, pollers, thread dumps, JFR, and JMX.
- [Oracle JDK 24 — `VirtualThreadSchedulerMXBean`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html): API **Since 24**, target parallelism/worker/queued metrics.
- [Oracle JDK 27 — `VirtualThreadSchedulerMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html): current methods/semantics, estimated counts, and `-1` sentinels.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): Virtual Threads finalized in JDK 21, carrier/thread-per-task semantics.
- [OpenJDK JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): monitor pinning changes in JDK 24, avoiding outdated advice.
- [Oracle JDK 27 — `Thread`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): JDK implementation scheduler system properties and `Thread.ofVirtual`.
- [Oracle JDK 27 — `jfr` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html): extracting virtual thread events from recordings.
- [Oracle JDK 27 — JSON Thread Dump Format](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/com/sun/management/doc-files/threadDump.html): JSON dump schema/format when building observability tooling.

### 16.2. Conclusion

**Remember:** Since **JDK 24 (JDK-8337199)**, `jcmd <PID> Thread.vthread_scheduler` and `jcmd <PID> Thread.vthread_pollers` enable **diagnosing virtual threads without immediately taking heavy heap/thread dumps**. The former reveals the **scheduler, carrier workers, parallelism/queued tasks, and delayed scheduling**, while the latter reveals **read/write network I/O pollers and managed registrations**. **The scheduler queue is not the number of virtual threads waiting on sockets, and poller registrations are not the total number of virtual threads.** Both commands remain useful on **JDK 25–27**; capture **multiple snapshots**, combine **`VirtualThreadSchedulerMXBean`, thread dumps, JFR, CPU, and application tracing**, distinguish normal I/O waiting from real starvation/backpressure, and only then decide whether to adjust the scheduler or code. On JDK 24+, also update your understanding with **JEP 491** and avoid mechanically applying old pinning advice from JDK 21.
