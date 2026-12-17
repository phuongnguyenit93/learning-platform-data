# Analyzing Thread Dumps, JVM Pauses, and Processes Not Reading Sockets

A Java service answers HTTP normally for minutes, then suddenly stops returning data for 8–15 seconds. The load balancer logs `upstream timeout`; the client TCP connection is already **ESTABLISHED**; packet captures show the server ACKed some bytes and then advertised a **very small or zero TCP receive window**. The on-call engineer suspects "flaky network" and raises timeouts. An entirely different cause may be happening: **the JVM paused all Java threads at a safepoint**, an event loop was occupied by a synchronous callback, a processing pool saturated, or an application thread was locked/waiting downstream and stopped reading the socket.

Conversely, seeing a Java thread at `SocketInputStream.read` is also **insufficient** to conclude "the app is not reading the socket": it may be **actively executing a read and waiting for the peer to send more data**. A TCP ACK arriving only proves the kernel handled the packet at some level; it does not prove the HTTP handler consumed, processed, or wrote a response. Therefore, pinning down the bug requires correlating **evidence from multiple layers on the same timeline**.

This lesson belongs to the **Java Applications** chapter in the **NETWORK_TROUBLESHOOTING** module. Its goal is practicing system- and Java-layer diagnostics for DNS, IP, routing, TCP, TLS, and HTTP/gRPC: measuring, analyzing packets and logs to find provable causes, **without changing configuration by guesswork**.

> **Scope and Safety:** All IPs, hostnames, process names, and timestamps below are simulated examples; `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are documentation address blocks, not live servers. Even diagnostic commands like `jcmd`, `jstack`, JFR, `kill -3`, `perf`, or `strace` can introduce overhead, require attach privileges, generate huge logs, or expose sensitive data. Run them only per production/incident response policy, against the exact PID, within tight scope and proper authorization. JVM options and tools vary by **JDK version, OS, container, and runtime flags**.

## 1. Objectives and Investigation Model

After studying this lesson, you will be able to:

1. Read `Thread.State`, stack frames, monitor ownership/waiting, and distinguish **BLOCKED, WAITING, TIMED_WAITING, RUNNABLE**, without treating state names alone as root cause.
2. Understand **JVM stop-the-world (STW), GC pauses, safepoints, and time-to-safepoint**, correlating them with response gaps.
3. Separate **kernel socket buffers**, data already read into Java/NIO userspace, event-loop queues, thread pools, and downstream dependencies.
4. Use `ss`/`tcpdump`, thread dumps, `jcmd`, GC logs/JFR, and application metrics to answer: **did packets arrive, is the JVM scheduled to run, is any thread reading the socket, and what is the handler doing?**
5. Distinguish **blocking IO, NIO selector, Netty/event loop, Servlet pool, and virtual threads**; never use OS thread count to count all virtual tasks.
6. Diagnose rising TCP **Recv-Q, zero receive window, retransmissions, ACK, RST**, without conflating TCP flow control with packet loss.
7. Write a timeline and conclusion citing **evidence, limitations, and falsifiers**, and propose controlled changes with post-change verification.

**Four places to inspect** during a hang:

| Layer | Data to Collect | Key Question |
| --- | --- | --- |
| **Client / proxy / LB** | Request ID, DNS/IP, TCP/TLS timestamps, HTTP/gRPC timeout | Did the client stall at connect, handshake, request write, or response read? |
| **Kernel TCP on Java host** | Socket tuple, `Recv-Q`/`Send-Q`, TCP state, window, drops, packet capture | Did bytes/packets reach the kernel and get ACKed? Is the socket buffer filling up? |
| **JVM runtime** | Multi-point thread dumps, GC/safepoint logs, JFR, CPU/GC/threads | Was the JVM paused, CPU-busy, lock-contended, out of workers, or blocking an event loop? |
| **Application / dependency** | Handler spans, queue depth, active threads, DB/HTTP pools, logs | Was data read out of the kernel, what resource is the request waiting on, and who answers? |

~~~mermaid
flowchart LR
    C["Client / LB\nTCP + HTTP timers"] --> K["Server kernel\nTCP Recv-Q / ACK / window"]
    K --> J["Java socket read\nblocking / NIO / virtual thread"]
    J --> Q["Executor / event loop\nqueue / lock / scheduling"]
    Q --> H["HTTP/gRPC handler\nCPU / DB / downstream"]
    H --> O["Socket write / TLS\nresponse to client"]
    GC["JVM pause / safepoint"] -. "Pauses Java execution" .-> J
    GC -.-> Q
    GC -.-> H
~~~

This diagram shows general logic and does **not** mean every framework always passes data across a separate queue. Netty, Tomcat, Jetty, Loom/virtual threads, and native transports dispatch differently; what matters is locating the **first stage that stops making progress**.

## 2. One Network Request and Three Clocks to Align

Suppose a client calls `https://api.example.test/orders` on Java app `192.0.2.20:8443` through a proxy. There are at least three time domains:

- **Network clock:** SYN/SYN-ACK, TLS handshake, when payload bytes arrive at the kernel, ACK, receive-window updates, retransmissions.
- **JVM clock:** garbage collection, safepoints, VM operations, thread scheduling, CPU starvation/throttling.
- **Application clock:** request queueing, handler start/end, DB/remote calls, response write and flush.

Total HTTP latency can be modeled conceptually as:

\[
T_{\mathrm{client}} \approx T_{\mathrm{DNS}} + T_{\mathrm{connect}} +
T_{\mathrm{TLS}} + T_{\mathrm{request}} + T_{\mathrm{queue}} +
T_{\mathrm{handler}} + T_{\mathrm{response}}
\]

This is a conceptual breakdown, **not** an exact accounting formula under HTTP/2 multiplexing, keepalive, prior handshakes, overlapped read/write, retries, or proxies. A 10-second client timeout may span multiple attempts or start after the connection was already established.

### 2.1. Hypothetical Incident Timeline

~~~text
14:02:10.000  Client finishes TCP/TLS connect
14:02:10.040  Server kernel receives HTTP request bytes; sends ACK
14:02:10.050  JVM reaches safepoint; starts GC pause
14:02:10.500  Proxy receives no response yet, still waiting
14:02:12.000  Kernel Recv-Q on some sockets grows if client keeps sending
14:02:15.500  GC pause ends, Java threads resume
14:02:15.515  Application handler starts/resumes running
14:02:15.700  Server sends HTTP response
~~~

If actual **GC/safepoint logs** show a pause coinciding with **zero Java handler progress**, that supports pause-induced latency. However, a thread dump captured **after** 14:02:15.500 may show every thread normal; **seeing no BLOCKED threads** in a snapshot never disproves an earlier STW pause. Conversely, proxy timeout alone without JVM logs cannot blame GC.

### 2.2. Comparing Timestamps Scientifically

1. Record timezone/time formats for JVM, OS, proxy, and log collectors; distinguish **wall clock** from **monotonic uptime**.
2. Verify NTP/clock sync or known skew. Across different hosts, never subtract raw timestamps to compute one-way latency.
3. Correlate using **request ID, TCP 5-tuple, timestamp, HTTP/2 stream ID** where available, and packet anchors; behind LB/NAT, tuples before and after the proxy differ.
4. GC logs may print **uptime** (e.g., `[115.234s]`); convert to wall time using JVM start time or configure logging to include both.
5. Flow logs/metrics have **sampling, scrape intervals, and aggregation windows**. A 1-second spike can vanish inside 60-second metrics; "not seen" must be tied to measurement resolution.

## 3. TCP ACKed Yet Java Is Not Reading: What Happens?

TCP is a byte-stream protocol. A peer sending packets and the server ACKing them is handled by the kernel TCP stack; the application **has not necessarily** called `read()`/`recv()`/`SocketChannel.read()` to copy bytes out of the kernel receive buffer.

### 3.1. Illustrating Kernel Receive Buffer and Receiver Window

~~~mermaid
sequenceDiagram
    participant C as Client TCP
    participant K as Server kernel TCP
    participant J as Java reader/event loop
    participant H as Application handler
    C->>K: DATA segment 8 KiB
    K-->>C: ACK received bytes
    Note over K,J: Recv-Q grows if Java does not read yet
    C->>K: More DATA
    K-->>C: ACK + shrinking advertised window
    Note over K,C: Window can reach 0 when receive buffer fills
    K-->>C: Zero Window advertisement (if conditions trigger)
    J->>K: read() once scheduled
    K-->>J: Bytes from receive buffer
    J->>H: Dispatch/parse request
    K-->>C: Window Update (once sufficient space opens)
    H-->>C: Response over socket/proxy
~~~

**Model Caveat:** TCP window does not drop to 0 on every slow app read. Receive buffers use auto-tuning, kernel thresholds/window scaling, or the app may already copy bytes out of the kernel and then stall **in a user-space queue**. Thus `Recv-Q=0` **cannot** prove the application handler processed the request; conversely `Recv-Q>0` can just be a brief micro-backlog between normal reads.

### 3.2. What Does `ss -tn` Show on ESTABLISHED Sockets?

On Linux, for **ESTABLISHED** sockets, `Recv-Q` typically shows bytes in the kernel receive queue **not yet read by the application**, while `Send-Q` shows bytes sent/awaiting acknowledgment per tool/kernel semantics. **Never apply the same interpretation to LISTEN sockets** (queue columns on LISTEN relate to listen backlog). Metrics fluctuate millisecond-to-millisecond and reflect offload/stack behavior.

~~~text
State   Recv-Q Send-Q Local Address:Port       Peer Address:Port
ESTAB   65536  0      192.0.2.20:8443          198.51.100.40:52510
ESTAB   0      0      192.0.2.20:8443          198.51.100.41:52511
LISTEN  0      512    0.0.0.0:8443             0.0.0.0:*
~~~

In the first ESTAB line, **65,536 bytes** unread by the application receive path at snapshot time is noteworthy. Yet it does not prove Java stopped: threads might be reading slowly, applying intentional backpressure, waiting for receive-side CPU scheduling, buffering TLS, or under handler load. On the LISTEN line, `Send-Q=512` is **not** 512 bytes awaiting ACK; for listening sockets, columns represent queue/backlog semantics.

### 3.3. `TCP Zero Window` Differs from `TCP Retransmission` and `HTTP/2 Flow-Control Window`

| Observation | Approximate Meaning | Falsification Needed |
| --- | --- | --- |
| **Server advertised TCP window = 0** | Receiver TCP has no window capacity left for more data at that moment | Window scaling, kernel receive buffer, event-loop/reader progress |
| **Client zero-window probes** | Sender probing whether the receiver reopened its window | Does not mean packets are dropped by a router |
| **Client retransmission** | Segment unACKed in time from sender's view | Congestion/loss, ACK path, PMTU, receiver behavior |
| **Server Recv-Q rising** | Kernel holds bytes not yet user-read at snapshot | Could be transient backlog or app buffer staging |
| **HTTP/2 stream/connection flow-control window = 0** | HTTP/2 layer throttling stream/connection DATA; **distinct from TCP receive window** | Framework/app consumption and `WINDOW_UPDATE` frames |
| **gRPC streaming paused** | Can be HTTP/2 backpressure, app reader, cancellation/deadline | Do not jump immediately to TCP Zero Window |

TCP windows must be decoded with **window scaling** from SYN/SYN-ACK; raw packet field values differ from effective window sizes. Wireshark provides derived indicators, yet conclusions still depend on full handshake and time-series context. When capturing across NAT/LB, separate the **client->LB TCP connection** from **LB->Java backend**: zero window on the frontend does not prove the Java backend stopped reading.

## 4. Four Ways a Java Application Reads Sockets

| Model | Typical Thread/Stack | When "Not Reading Socket" Must Check |
| --- | --- | --- |
| **Blocking IO / Servlet worker** | `SocketInputStream`, `NioEndpoint`/`SocketChannelImpl`, server pool workers | Is the worker truly blocked in read or occupied by handler/DB/lock? |
| **NIO selector** | `Selector.select`, `EPoll.wait`/`epollWait`, reactor/event-loop | Is the selector thread scheduled, loop delayed, callback blocking, channel read? |
| **Netty/Reactor async** | `NioEventLoop.run`, `AbstractChannelHandlerContext`, reactive operators | Blocked event loop, `AutoRead`/backpressure, offloading, buffer queues, downstream demand |
| **Virtual threads (supporting JDKs)** | Java virtual thread stacks, carrier platform threads, park/pin behavior | Are virtual tasks parked on IO, monitor contention/pinning, scheduler starvation? |

These are **framework-style examples**, not mandatory stack layouts. Tomcat/Jetty/Undertow/Netty/Reactor/Vert.x and JDK releases have different stacks/native transports. An NIO server can still run blocking handlers; a blocking-IO server still uses acceptor/selector threads.

### 4.1. A Thread Waiting on Socket Read Is Not Automatically an Incident

Hypothetical snippet in a thread dump:

~~~text
"http-worker-17" #92 daemon prio=5 tid=... nid=0x... runnable
   java.lang.Thread.State: RUNNABLE
    at sun.nio.ch.SocketDispatcher.read0(Native Method)
    at sun.nio.ch.SocketDispatcher.read(...)
    at sun.nio.ch.NioSocketImpl.implRead(...)
    at java.net.Socket$SocketInputStream.read(...)
~~~

A `RUNNABLE` thread in a Java dump **may be blocked in native socket read** waiting for the peer to send bytes; it **is trying to read**, not "refusing to consume data." If the client has not yet sent the full request body/headers, this is expected. Check **kernel `Recv-Q`, TCP captures, request size, read timeouts, and stack changes across multiple snapshots**.

### 4.2. An Event Loop Stuck in a Callback Prevents Reading Other Sockets

~~~text
"reactor-http-epoll-2" #57 RUNNABLE
    at com.example.service.PriceService.calculateSlowly(PriceService.java:214)
    at com.example.http.PriceHandler.handle(PriceHandler.java:75)
    at io.netty.channel.AbstractChannelHandlerContext.invokeChannelRead(...)
    at io.netty.channel.epoll.EpollEventLoop.run(...)
~~~

This example **suggests** a synchronous handler running on the event-loop thread, potentially stalling processing for other channels on that loop; confirm with **CPU time, event-loop pending tasks/delay, multiple thread snapshots, profiling, or tracing**. If `calculateSlowly` is lightweight math and a single snapshot happened to catch it normally, one dump cannot prove sustained event-loop blocking.

### 4.3. Virtual Threads and Traditional Thread Dump Limits

On JDKs supporting **virtual threads**, virtual tasks can far outnumber platform threads. `jcmd <pid> Thread.print` and `jstack` depending on version may not list all virtual threads/stacks the way you expect. Some JDKs support `Thread.dump_to_file` (text/JSON depending on version), but **verify `jcmd <pid> help Thread.dump_to_file`** and write permissions before running.

Never read "only 200 threads shown" as the system only handling 200 concurrent requests when virtual threads are used. Add **request concurrency, executor/virtual-thread metrics, JFR scheduling/pinning/park events** per JDK release, and inspect stacks at the actual framework layer.

## 5. Reading Java Thread Dumps: State Is Only the Starting Point

A thread dump snapshots **stacks and states at one point in time** (optionally with locks, thread IDs, CPU stats depending on JDK/tool). To prove a thread is **stuck long-term**, compare **multiple snapshots** matching the same thread identity, overlay GC/JFR/network evidence, and check whether that thread lies on the **critical path** of slow requests.

### 5.1. Four Common Java States and How to Read Them

| `Thread.State` | Approximate Definition | Common Signals | What NOT to Infer Automatically |
| --- | --- | --- | --- |
| **RUNNABLE** | Thread is executable or inside native execution per JVM | CPU loop, selector, native socket read/write, JNI | "Burning 100% CPU" or "not blocked" |
| **BLOCKED** | Waiting for a `synchronized` monitor to enter/reenter | `waiting to lock <...>`, monitor owner thread | "Deadlock" from a single snapshot |
| **WAITING** | Waiting indefinitely via a Java mechanism | `Object.wait`, `LockSupport.park`, `Thread.join`, `queue.take` | "Thread hung abnormally" when it is an idle pool worker |
| **TIMED_WAITING** | Waiting with a timeout | `Thread.sleep`, `parkNanos`, `Object.wait(timeout)` | "Just raise timeout" or every wait is network |
| **NEW / TERMINATED** | Not yet started or already finished | Lifecycle | Not an active I/O state |

**Important:** Linux thread state `R/S/D` from `ps` or `/proc` **does not map 1:1** to Java `Thread.State`. A Java `RUNNABLE` thread can correspond to an OS task sleeping in native I/O; to verify CPU usage, correlate `top -H`, per-thread CPU, and native thread IDs.

### 5.2. Which Frames Carry Meaning?

Example of a worker waiting on a lock:

~~~text
"http-nio-8443-exec-37" #137 ... waiting for monitor entry
  java.lang.Thread.State: BLOCKED (on object monitor)
    at com.example.OrderCache.lookup(OrderCache.java:81)
    - waiting to lock <0x0000000735abcdf0> (a java.lang.Object)
    at com.example.OrderHandler.handle(OrderHandler.java:143)
~~~

Another thread holding that monitor:

~~~text
"cache-refresh-1" #67 ... runnable
  java.lang.Thread.State: RUNNABLE
    at com.example.OrderCache.refreshRemote(OrderCache.java:62)
    - locked <0x0000000735abcdf0> (a java.lang.Object)
~~~

Matching monitor IDs **suggest lock contention**. To prove cache refresh held the lock too long, compare consecutive dumps, CPU/remote-call durations, lock ownership, and logs. **Never treat object IDs across two JVMs/restarts as stable identifiers.** A thread holding a monitor may sit in `WAITING` on another condition or native I/O; `RUNNABLE` does not guarantee CPU execution.

### 5.3. Do Not Confuse Idle Thread Pools with Starvation

~~~text
"http-nio-8443-exec-18" ... WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.park(...)
    at java.util.concurrent.LinkedBlockingQueue.take(...)
    at java.util.concurrent.ThreadPoolExecutor.getTask(...)
~~~

This is normally an **idle pool worker waiting for tasks**, not a blocked request. Some frameworks have different stacks; inspect **active threads, queue depth, submitted/completed task counts, rejection counts, and request latency** to identify pool saturation. Never read "95% WAITING" as the app failing to read sockets when those are mostly idle workers.

### 5.4. When Is It Actually a Deadlock?

A Java monitor/ownable-synchronizer deadlock is a **wait cycle**:

~~~text
Thread-A holds Lock-X and waits for Lock-Y
Thread-B holds Lock-Y and waits for Lock-X
~~~

`jcmd Thread.print -l` or `jstack -l` on supporting JDKs can report **Found one Java-level deadlock**; `ThreadMXBean.findDeadlockedThreads()` detects lock types recognized by that API. **Not every deadlock is caught by the detector**: waiting on I/O, external DB locks, distributed dependency cycles, `CompletableFuture` compositions, or native/JNI resources can form functional deadlocks without creating a monitor cycle known to Java tools.

### 5.5. Matching Native IDs to OS Threads

In HotSpot-style Java dumps, `nid=0x...` is the native OS thread ID usually printed in **hexadecimal** on Linux. Convert to decimal to correlate with `top -H -p <PID>` or `ps -L -p <PID>`.

~~~bash
# Example converting 0x2b1c to decimal in shell:
printf '%d\n' 0x2b1c

# Observe per-thread CPU on Linux (read-only):
ps -L -p <PID> -o pid,tid,stat,pcpu,etime,comm
top -H -p <PID>
~~~

Do not equate **Java thread ID `#137`**, VM metadata `tid=0x...`, and **OS `nid`**. Thread names can collide, change across releases, or be recycled by frameworks; across dumps correlate **native thread ID + lifecycle + stack**, tracking whether the process restarted. With virtual threads, a virtual task's mapping to a carrier OS thread is not fixed over its lifetime.

## 6. Recognizing Common "Not Reading Socket" Patterns in Java

### 6.1. Executor Pool Saturated While Accept Continues Working

An HTTP frontend keeps acceptor/selector threads active so TCP connections establish, yet **the request-processing worker pool has zero free threads**. Sockets may hold data in kernel/Netty buffers while handlers never get scheduled.

~~~text
ThreadPool:
  corePoolSize=32, maximumPoolSize=32
  activeCount=32, poolSize=32
  queueSize=10000, queuedTasks=9874
  completedTaskCount almost flat for 10 s

Example request worker:
  at com.example.OrderHandler.handle(OrderHandler.java:170)
  at com.example.CustomerClient.callDownstream(CustomerClient.java:55)
  at java.util.concurrent.CompletableFuture.join(...)
~~~

These numbers are **simulated**. If `activeCount=32` and queues climb, the app lacks processing throughput or is stalled on downstream calls/locks; never blindly raise `maxPoolSize` when databases/remote APIs are already saturated. In some servers, network read events and request dispatch run on separate threads, so **`Recv-Q` may stay low** even while the app queue saturates: kernel readers still copy bytes into userspace.

### 6.2. Netty Event Loop Running a Blocking Call

Reactive/Netty frameworks expect event-loop callbacks **not to block for long**. A callback waiting on synchronous JDBC, large file I/O, heavy JSON parsing, or `Thread.sleep` on the event loop stalls reads/writes across **all channels sharing that loop**.

~~~text
"reactor-http-nio-3" RUNNABLE
    at com.example.ReportService.renderReport(ReportService.java:98)
    at com.example.ApiHandler.handle(ApiHandler.java:41)
    at reactor.core.publisher.Mono...(...)
    at io.netty.channel.nio.NioEventLoop.run(...)
~~~

**Verify** via event-loop processing delay, pending tasks, JFR/CPU profiles, 3–5 thread dumps, and socket `Recv-Q` for channels on that loop. A single snapshot inside normal parsing does not prove blocking. With Netty `autoRead=false` or reactive backpressure, the app may **intentionally pause reading** because the consumer lacks demand; that is not necessarily a bug, though it can trigger timeouts if upstream/downstream contracts disagree.

### 6.3. Waiting on a Database or HTTP Client Connection Pool

Example HikariCP pool exhaustion:

~~~text
"http-worker-23" TIMED_WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.parkNanos(...)
    at com.zaxxer.hikari.pool.HikariPool.getConnection(...)
    at com.example.OrderRepository.find(...)
~~~

This shows **a worker waiting to borrow a DB connection**, not proof of TCP packet loss between client and Java. Other threads may hold DB connections due to slow SQL or transaction leaks. Inspect **pool active/idle/pending/timeout metrics**, query durations, DB server responses, request traces, and correlation with socket queues. Blindly raising pool size can overwhelm the database.

### 6.4. Application Lock Convoy vs. Deadlock

A shared lock on a hot path can queue hundreds of handlers, causing **head-of-line blocking**. If one thread holds a synchronized lock during a network call, other threads go `BLOCKED` while kernel TCP continues ACKing packets.

~~~text
"worker-A" BLOCKED waiting to lock <0xABCD>
"worker-B" BLOCKED waiting to lock <0xABCD>
"worker-C" BLOCKED waiting to lock <0xABCD>
"slow-refresh" RUNNABLE locked <0xABCD> while executing remoteRefresh(...)
~~~

Confirm lock ownership across multiple dumps, call timings, and `slow-refresh` network/DB behavior. Never claim a Java monitor deadlock unless a wait cycle exists; this is a **long critical section** rather than a deadlock.

### 6.5. GC Pauses and Thread Scheduling Starvation Look Similar

Both an **STW pause** and **severe container CPU throttling** freeze handler progress and cause simultaneous timeouts. Yet GC logs may show no long pauses while `cpu.stat` or scheduler metrics expose throttling; conversely, a 10s GC pause can occur even with idle host CPU.

One event-loop thread shown `RUNNABLE` in a single dump cannot distinguish **CPU-bound loops**, **OS descheduling**, and **native socket waits**. Check per-thread CPU/OS scheduler metrics, JVM execution samples, GC/safepoint logs, and packet progress before concluding.

### 6.6. Stating Conclusions Proportionate to Evidence

| Finding | Appropriate Conclusion | Cannot Yet Conclude |
| --- | --- | --- |
| Many workers `BLOCKED` on same monitor, owner holds lock across 3 dumps | Lock contention likely stalling requests | Whether owner is slow due to CPU or remote call without traces |
| Event loop stuck in slow callback alongside queue growth | Event-loop delay linked to backlog | That underlay network is 100% healthy |
| `Recv-Q` climbs, reader stops coinciding with GC pause | JVM pause is a strong candidate for slow reading | That it is the sole failure for every request |
| `SocketInputStream.read` waiting and `Recv-Q=0` | Thread is waiting for peer to send data | That JVM stopped reading socket |
| HTTP worker pool queue grows while kernel `Recv-Q=0` | App likely read bytes into userspace yet dispatches slowly | Network packet loss or kernel non-receipt |

## 7. GC and Safepoints: What Does "JVM Paused" Actually Mean?

**Stop-the-world (STW)** is an interval during which the JVM pauses Java application threads to run specific VM/GC operations. Not all GC activity is STW: modern collectors have **concurrent** phases alongside **pause** phases; gaps where Java requests stall can also come from OS scheduling, I/O, or **non-GC safepoint VM operations**.

### 7.1. Signals from Unified JVM Logging (Supporting JDKs)

Hypothetical example:

~~~text
[2026-12-08T14:02:10.050+0700][115.050s][info][gc,start] GC(204) Pause Young (Normal) ...
[2026-12-08T14:02:15.500+0700][120.500s][info][gc] GC(204) Pause Young ... 5450.000ms
~~~

If nearly all requests stall across 14:02:10–14:02:15.5 and captures show TCP window pressure, that gives **strong correlation** between GC pause and latency. Still verify the log belongs to the **exact JVM instance/PID**, clocks match, pause duration matches, and network flows match. `GC(204)` is merely a **JVM event counter in this log**, not a universal cause code.

### 7.2. Time-to-Safepoint and Actual Pause

A safepoint operation involves:

- **Time to bring all Java threads to a safepoint** (synchronization/time-to-safepoint).
- **Duration of the VM operation at the safepoint**.
- **Time for threads to resume afterward**, subject to scheduler contention/cgroup throttling.

If the stall lasts long while the GC phase prints short, inspect **safepoint logs**, native threads/JNI, or no-safepoint regions depending on runtime. Never label `GC pause=20ms` as the cause of a 10-second gap without safepoint/scheduler evidence.

### 7.3. Collector Differences and General Caveats

| Collector / Mechanism | Diagnostic Significance | Pitfall |
| --- | --- | --- |
| **G1** | Young/mixed pauses plus concurrent phases; measure actual pause durations | Never assume "every GC is a Full GC" |
| **Parallel GC / Serial GC** | Can produce STW pauses depending on workload/heap | Never infer long pauses merely from GC count rising |
| **ZGC / Shenandoah** (when JDK supports) | Mostly concurrent work, still has safepoints/short pauses and overhead | Never claim "absolute zero pause" or rule out scheduler/GC effects |
| **Explicit GC / heap inspection** | Triggers pauses or heavy overhead per VM/config | Never invoke `System.gc()` or heap dumps as production tests |
| **Non-GC safepoint** | Deoptimization/cleanup/other VM operations | GC-only metrics miss these |

**Verify active collector and JDK version** via `java -version` or authorized JVM flags. Analyze logs against the **exact collector and JDK**; JDK 8 vs. JDK 9+ flags differ substantially.

### 7.4. Asking the Right Questions

When an 8-second latency spike hits, confirm: Did the JVM have an overlapping STW pause? Did the pause begin **before or after** the request arrived? Was there concurrent CPU throttling/host stalling? Were threads independently stalled on locks/DB? **A real pause can be a contributing factor rather than the sole root cause.**

## 8. Taking Thread Dumps Safely with `jcmd`/`jstack` and Knowing Limits

**First step:** confirm the actual PID of the Java app and available JDK/JRE tooling. A container may run Java as PID 1, or PID 1 may be a shell/launcher; Pods also host sidecars. Inspect process trees, start times, and command lines within allowed bounds rather than guessing PIDs.

### 8.1. Inspection Sequence Before Attaching

~~~bash
# On an authorized Linux host/container namespace:
date -Is
ps -eo pid,ppid,lstart,etime,stat,pcpu,pmem,args

# If JDK tools exist in the same security context:
jcmd -l

# Verify version/runtime:
java -version
~~~

`jcmd -l` can omit a Java process due to **different user, container PID namespace, disabled attach, JRE-only image, or runtime restrictions**. Never conclude the JVM died just because `jcmd` omits it. `ps` can likewise be scoped by PID namespaces; `jcmd` works best matching the target JVM's UID/environment/permissions. Reading startup commands can expose secrets in CLI args; **redact** before attaching to tickets.

### 8.2. Capturing Dumps with `jcmd` and `jstack` (Accounting for Overhead)

~~~bash
# Placeholder PID; replace with verified PID:
jcmd <PID> Thread.print -l

# Where jstack fits the JDK/OS:
jstack -l <PID>
~~~

Neither command is **zero-cost**: large thread dumps add overhead, and attach/runtime synchronization can perturb systems, especially JVMs with thousands of threads or already unresponsive processes. Syntax varies slightly across JDKs; check `jcmd <PID> help Thread.print` if unsure. Never loop endlessly when attach hangs.

**Take multiple snapshots** when approved (e.g., 3 captures spaced 3–5 seconds apart when an incident requires it), recording timestamps **immediately before and after each capture**. If taking the dump takes 2 seconds, treat it as a **measurement window**, not an instantaneous nanosecond snapshot. Under heavy stalls, attach may only finish after the pause ends; a "clean" dump afterward never disproves an earlier pause.

### 8.3. Read-Only in Config Does Not Mean "Zero Impact"

| Tool | Output | Impact/Risk |
| --- | --- | --- |
| `jcmd <PID> Thread.print -l` | Java/platform thread stacks/monitors per JDK | Attach/VM handshake overhead; exposes class names/metadata |
| `jstack -l <PID>` | Stack traces and lock info | CPU overhead; depends on attach/JDK compatibility |
| `kill -3 <PID>` on Linux/HotSpot | Signals JVM to write thread dump to stderr/stdout | Floods logs, output sink may surprise you, signal handling varies |
| `jcmd <PID> GC.heap_info` | Summary heap metadata | Lower impact than heap dump yet still a diagnostic command |
| `jcmd <PID> GC.class_histogram` | Instance/class distribution | Can trigger heap traversal/STW; **not safe by default** |
| Heap dump / forced GC | Full heap dump or forced collection | Very heavy CPU/disk/pause; never run merely to check network |

**Never use `SIGQUIT`/`kill -3` automatically as a substitute** where log volume/observability limits matter. Signals can trigger different outputs depending on JVM flags, and Linux signals do not translate directly to Windows. In labs or approved incidents, verify the output sink (container stdout, systemd journal, logging sidecar), log rotation, and impact beforehand.

### 8.4. Analyzing 3 Snapshots

Build a table for **threads on the request path**, rather than summing `RUNNABLE` counts blindly:

| Thread/Identity | T0 Stack/State | T+5 s | T+10 s | Interpretation |
| --- | --- | --- | --- | --- |
| `reactor-http-nio-3` | `PriceService.calculateSlowly` RUNNABLE | Same stack | Same stack | Sign of long-running callback; check CPU/JFR |
| `http-worker-21` | `HikariPool.getConnection` TIMED_WAITING | Same stack | Timeout, different stack | DB pool wait may block handler |
| `http-worker-22` | `LinkedBlockingQueue.take` WAITING | Same | Same | Likely idle worker, not bottleneck proof |
| `cache-refresh-1` | `locked <0x...>` | Still holding | Released | Long lock holder; inspect downstream |

**Thread names get reused**, and IDs change when threads exit/spawn; track PID/start time and native identity. Virtual thread tasks can migrate across carrier threads, so follow **virtual-thread identity/task/request traces** where supported. T0 and T+5 are examples, not mandatory intervals everywhere.

### 8.5. Interpreting Thread-State Counts Carefully

High **WAITING** counts in worker pools are often normal. Spikes in **BLOCKED** threads on the same monitor along the critical path deserve scrutiny. High **RUNNABLE** alongside near-limit process CPU hints busy workers; yet low CPU with OS threads sleeping inside native socket reads indicates I/O wait. Never interpret a thread-state histogram in isolation from **OS CPU, queues, GC logs, and packet evidence**.

## 9. Java Flight Recorder and GC/Safepoint Logs: Measuring Pauses, Scheduling, and I/O

Java Flight Recorder (**JFR**) delivers **timed events and stack traces** that reduce guesswork from snapshots alone. `default`/`profile` configurations, event availability, and behavior vary by JDK build; recordings can capture hostnames, SQL/URLs, method names, and request metadata, requiring approval and secure storage.

### 9.1. Inspect Existing JFR Status First

~~~bash
# Inspect JFR recording status without starting one:
jcmd <PID> JFR.check

# Check exact flags for your JDK version:
jcmd <PID> help JFR.check
jcmd <PID> help JFR.start
~~~

If JFR is not already running, **do not start a production recording on your own** during read-only practice. When authorized by operations, bound duration and settings, disk/CPU budget, and secure retention; never write files to nearly full node disks. Certain events (`SocketRead`/`Write`, monitor contention, thread park, execution samples, GC phases) depend on thresholds and runtime support; **not seeing an event** does not automatically prove the activity never occurred.

### 9.2. High-Value JFR Event Groups

| Group | Example Facts | Question Answered |
| --- | --- | --- |
| **GarbageCollection / GCPhasePause** | Start time, duration, collector/phase | Did a pause match the latency gap? |
| **Safepoint / VM operations** | Safepoint/VM operation timings when enabled/logged | Did stall come from GC or another VM op? |
| **ExecutionSample / CPU load** | Sampled stack traces, method hot spots | Is the event loop/handler CPU-busy or scheduler-delayed? |
| **JavaMonitorEnter / JavaMonitorWait** | Monitor contention/wait duration (when enabled) | Is a lock holder stalling many handlers? |
| **ThreadPark** | Park durations/stacks (when enabled) | How long do workers/virtual tasks wait on pools/locks/futures? |
| **SocketRead / SocketWrite** | Duration/bytes/remote address on instrumented I/O | Is thread waiting on peer, how much read, is write blocked? |
| **Virtual-thread events** | Pinning/start/end/scheduling per JDK and settings | Carrier pinning or virtual-task starvation? |

Exact event names, availability, and overhead **vary across JDK versions**; inspect JFR metadata on the running JDK rather than assuming every Netty native transport emits `jdk.SocketRead`.

### 9.3. Unified Logging in JDK 9+ vs. JDK 8

Example **startup option** for a lab/compatible JDK:

~~~bash
# Startup config example in a LAB JVM, not applied live to existing processes:
java '-Xlog:gc*,safepoint:time,uptime,level,tags' -jar app.jar
~~~

When logging to files, configure retention/rotation and disk checks; `-Xlog` syntax/tags differ by JDK/collector (verify `java -Xlog:help` on the target runtime). On JDK 8, logging uses flags like `-XX:+PrintGCDetails` and timestamp flags **completely different** from JDK 9+ unified logging. **Never add JVM startup flags to production without change approval**; use existing logs first.

Example GC log line:

~~~text
[2026-12-08T14:02:15.500+0700][120.500s][info][gc] GC(204) Pause Young (...) 5450.000ms
~~~

From this you can state the JVM **reported** a ~5.45s GC pause around that timestamp; you cannot yet conclude *why* the pause was long (heap pressure, allocation rate, host scheduling, swapping, cgroup memory pressure, collector tuning) without further metrics. Check pre/post heap usage, GC causes, allocation rates, CPU/container stats, and system logs.

### 9.4. Separating JVM Pauses from Linux CPU Throttling

For container cgroup v2 (when permissions and mounts allow), read-only:

~~~bash
# Example from exact container cgroup; paths vary:
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

`cpu.stat` exposes `nr_throttled`, `throttled_usec`, or related counters; read **two samples across an interval** to take a delta rather than looking at cumulative totals alone. Some containers run cgroup v1 or different mounts; path errors do not disprove throttling. Even low **average** CPU usage can hide severe event-loop scheduling delays causing tail latency. GC pauses and CPU throttling **can occur together**.

### 9.5. Timestamp Differentiation Example

~~~text
14:02:10.0  Java handler progress stops
14:02:10.1  GC log: pause begins
14:02:15.5  GC log: pause ends (5.4 s)
14:02:15.6  Handler resumes and sends response

=> Strong time correlation with pause; verify PID and network.

14:08:10.0  Handler progress stops
14:08:10.0–14:08:16.0  GC logs: no long pause
14:08:10.0–14:08:16.0  cpu.stat throttled delta jumps sharply
14:08:16.1  Handler resumes

=> Suspect CPU quota/scheduling pressure; do not label as GC STW.
~~~

Some JVM safepoints omit GC-only logs; whenever large gaps appear without GC, check **safepoint logs** before ruling out all JVM pauses. Avoid turning correlation into causation if DB/lock/network anomalies occurred simultaneously.

## 10. Linux Socket Diagnostics: Reading `Recv-Q`, `Send-Q`, and Kernel Limits Correctly

On the Java host (or the **exact container network namespace**), start with read-only tools:

~~~bash
date -Is
ss -lnt
ss -tnp
ss -tin
ss -s

# Filter strictly to the verified service port:
ss -tin '( sport = :8443 )'
~~~

`ss -p` requires appropriate privileges to show process/fd info; missing process names due to permissions **never proves sockets do not belong to Java**. `ss -tin` internals vary by kernel/iproute2 version. `ss -s` gives a namespace summary, insufficient alone for one process.

### 10.1. Analyzing `Recv-Q` Over Time

Three hypothetical snapshots of the same TCP 5-tuple:

~~~text
T0    ESTAB Recv-Q=0      Send-Q=0   192.0.2.20:8443 198.51.100.40:52510
T+2s  ESTAB Recv-Q=65536  Send-Q=0   192.0.2.20:8443 198.51.100.40:52510
T+4s  ESTAB Recv-Q=131072 Send-Q=0   192.0.2.20:8443 198.51.100.40:52510
~~~

**If** the app is continuously receiving data on the investigated server/backend socket, climbing `Recv-Q` across snapshots proves **the kernel still holds bytes unread by userspace** at those timestamps. It does not identify *which* Java thread failed to read or whether the framework applied intentional backpressure. Check JFR/stacks/active handlers/selectors/event loops and verify socket FD ownership.

### 10.2. Limitations When `Recv-Q` Is 0

`Recv-Q=0` **does not rule out application stalls**: the NIO reader may have copied bytes into pooled direct buffers/`ByteBuf`, TLS engine buffers, or HTTP parsers, and then handlers stalled in a queue. Here the TCP receive window stays open while **HTTP response latency spikes**. Check app queue depth, event-loop processing, parser/H2 stream flow control, and request spans.

### 10.3. Rising `Send-Q` and Slow Response Writes

If Java already wrote the response and the kernel shows **large `Send-Q`** or TCP retransmissions, the bottleneck may be a **slow remote receiver, network congestion/packet loss/PMTU, proxy/LB flow control, or bandwidth**. Never default to "server not reading request." Check socket source/destination and which side is TCP sender; `ss -tin` reports `unacked`, `retrans`, `rto`, `cwnd` depending on kernel.

### 10.4. Socket Buffers and TCP Zero Window

`SO_RCVBUF`, auto-tuning, and TCP window scaling shape how receivers advertise windows. Never raise `net.core.rmem_max` or Java `Socket.setReceiveBufferSize` to "cure" a blocked event loop: it merely buffers **more unread bytes before zero window**, raising memory footprint without fixing reader scheduling. Likewise, `SO_SNDBUF`/MSS/`rmem` will not cure workers stuck waiting for DB connections.

### 10.5. Kernel Packet Backlogs and CPU Starvation

If rising `Recv-Q` coincides with **socket drops or backlog drops**, check kernel counters and NIC queues (as authorized), without equating socket `Recv-Q` to `netdev backlog`. A CPU-throttled host can starve both the JVM and softirq/network processing, dropping packets **before they even reach the TCP socket**. `ss` only lists existing sockets, not packets filtered/dropped by LB/firewall/CNI.

## 11. Correlating `tcpdump`/Wireshark with Thread Dumps and the Java App

A well-placed PCAP distinguishes **client sent too few bytes**, **server kernel received yet JVM did not read**, **server sent no response**, and **server sent yet peer/network failed to ACK**. With reverse proxies, TLS offload, or Kubernetes Services/NAT, identify the **TCP 5-tuple on the exact leg**.

### 11.1. Pinpointing Capture Point and Exact Socket

~~~text
Client public:  198.51.100.40:52510
Proxy frontend: 203.0.113.20:443
Proxy backend:  10.0.1.15:46100 -> 192.0.2.20:8443
Java process:   192.0.2.20:8443

Client -> Proxy: TCP connection A, client-facing TLS.
Proxy -> Java:   TCP connection B, backend TLS/HTTP per config.

On the Java machine inspect connection B:
  10.0.1.15:46100 <-> 192.0.2.20:8443

Do not search for source IP 198.51.100.40 in backend PCAPs
if the proxy opened a new TCP connection sourced from 10.0.1.15.
~~~

`ss -tnp`, proxy access logs, and backend request IDs anchor the flow. Under HTTP/2, **multiple requests/streams multiplex on one TCP connection**; a single socket queue does not map 1:1 to one request ID. In gRPC streaming, a TCP connection may stay open for hours with occasional keepalive PINGs.

### 11.2. Bounded Capture by Host and Port

~~~bash
# Inside the Java backend network namespace, when authorized:
sudo tcpdump -ni eth0 -s 200 -c 200 \
  'tcp and host 10.0.1.15 and port 8443'

# If ICMP/ICMPv6 must be seen alongside TCP on that interface:
sudo tcpdump -ni eth0 -s 200 -c 250 \
  'tcp port 8443 or icmp or icmp6'
~~~

`-c` caps packet count and `-s 200` captures mainly headers and initial payload bytes; PCAPs still hold sensitive metadata or partial payloads. Never run **`-s 0`, unfiltered host-wide, unbounded captures** in production without approval. Linux **XDP/eBPF/offload** can alter packet visibility at capture hooks; monitor capture drop counters and exact capture point.

### 11.3. Hypothetical Trace of TCP Zero Window

~~~text
14:02:11.100 C->S  TCP 52510 > 8443, seq=1001:5097, len=4096
14:02:11.101 S->C  TCP 8443 > 52510, ack=5097, win=2048
14:02:11.150 C->S  TCP 52510 > 8443, seq=5097:7145, len=2048
14:02:11.151 S->C  TCP 8443 > 52510, ack=7145, win=0
14:02:12.000 C->S  TCP ZeroWindowProbe (per Wireshark analysis)
14:02:15.650 S->C  TCP Window Update, win>0
~~~

This is a **direct single-hop TCP simulation**, not raw `tcpdump`/Wireshark output. `win` in IP/TCP headers is the **raw window**; effective window requires **window scaling** and stream state. A receiver-advertised **TCP Zero Window** means **the receiver cannot accept more bytes into its TCP receive window** at that instant; it does not name the cause (JVM pause, slow reader, downstream backpressure, kernel resource pressure).

If the zero-window interval **overlaps** a GC pause, rising `Recv-Q`, zero JFR reader progress, and other sockets pausing concurrently, correlation is strong. If zero window hits **one** gRPC streaming connection while other JVM threads stay healthy, check that stream's application consumer and HTTP/2 flow control.

### 11.4. Wireshark/TShark: Filtering and Interpretation

Illustrative Wireshark display filters:

~~~text
tcp.stream == 12
tcp.analysis.zero_window
tcp.analysis.window_update
tcp.analysis.retransmission
tcp.analysis.zero_window_probe
tcp.flags.reset == 1
tcp.port == 8443
~~~

`tcp.stream` indices only apply within the **currently open PCAP**; never use stream 12 from PCAP A to match "the same connection" in PCAP B. Analysis fields like `tcp.analysis.retransmission` are **dissector inferences from sequence numbers/timing** and can false-positive on asymmetric captures, offloads, or reordering. Encrypted TLS hides HTTP bodies in PCAPs; rely on **request tracing/server metrics** rather than decrypting production traffic by default.

### 11.5. Diagnostic Combinations That Discriminate Causes

| Network Capture | `ss` | JVM / Thread Dumps | Priority Hypothesis |
| --- | --- | --- | --- |
| DATA arrives + ACK, then `win->0` | `Recv-Q` rises | GC pause coincides with all threads stopped | JVM pause likely stalled readers |
| DATA arrives + ACK, window stays open | `Recv-Q` stays near 0 | Handler pool queue grows | Bytes entered userspace yet dispatch stalled |
| DATA never reaches server | No matching `Recv-Q` | JVM healthy | Client/proxy/path before server; stop blaming JVM |
| Server sends DATA, client fails to ACK | Server `Send-Q`/retransmits rise | Java writer completed write-to-kernel | Remote receiver/path/PMTU/loss or client |
| SYN arrives, server sends immediate RST | Check LISTEN | App not listening on port or active reject | Port/listener/firewall; never blame GC from RST alone |
| TCP/TLS fine, HTTP/2 stream stalls | TCP queues may look normal | Consumer/backpressure or handler waits | HTTP/2 flow control / request processing |

### 11.6. Why ACK Never Proves the Java Handler Read It

The kernel TCP stack sends ACK upon accepting data per TCP state; Java may not have called `read()`. In many frameworks, NIO transports may even read into direct buffers without reaching handlers yet. Conversely, **missing ACKs** can reflect return-path drops, buffer policy, or capture blind spots; inspect **both directions**.

To prove Java **read and processed** data, combine **bytes-read metrics/transport instrumentation, app decode/dispatch events, request ID + handler spans** rather than substituting ACKs for application logs.

## 12. Blocking I/O, NIO Selectors, TLS, and gRPC: Distinct Blocking Modes

### 12.1. Blocking Socket Read: Thread Waiting on Peer

~~~text
"http-worker-17" RUNNABLE
  at sun.nio.ch.SocketDispatcher.read0(Native Method)
  at java.net.Socket$SocketInputStream.read(...)
~~~

If `Recv-Q` is near 0 and client captures show **no further bytes sent**, this thread is adhering properly to **blocking read semantics**. It is not Java "refusing to read," it is Java **waiting for data**. Inspect whether the client finished the request body, HTTP `Content-Length`/chunking, half-close, proxy buffering, read timeouts, and TCP FIN/RST.

### 12.2. Selector Waiting in `epollWait` Can Be Completely Healthy

~~~text
"nio-selector-1" RUNNABLE
  at sun.nio.ch.EPoll.wait(Native Method)
  at sun.nio.ch.EPollSelectorImpl.doSelect(...)
  at java.nio.channels.Selector.select(...)
~~~

A selector **waiting for readiness events** is typically idle, not stuck. If kernel sockets hold unread data yet the selector fails to wake/read continuously, inspect **channel registration, `interestOps`, `autoRead`, selector wakeups, event-loop task starvation, and framework bugs** across multiple snapshots/counters before claiming kernel `epoll` is broken. Readiness firing does not mean the handler finished; the selector may merely copy bytes into a userspace queue.

### 12.3. Reading from Socket While Building a Userspace Backlog

In a hypothetical Netty HTTP server:

~~~text
TCP receive buffer -> Netty ByteBuf -> HTTP decoder
   -> queued reactive task -> request handler -> JDBC pool
~~~

`Recv-Q=0` and healthy TCP windows coexist with a growing reactive task queue or pending pool. When slow DB pools stall work, HTTP times out even though the **network reader remains healthy**. Instrument **dispatch queue latency**, active vs. pending handlers, and downstream calls instead of resizing TCP receive buffers.

### 12.4. TLS Is More Than a Single Read/Write

A TLS record can span multiple TCP segments; TLS handshakes involve round trips; `SSLEngine.unwrap()`/`wrap()` may require more socket bytes or have pending outbound records. Seeing a stack in `SSLEngine.unwrap` does not prove the socket stopped reading, as it may be processing buffered userspace records. **Certificate verification, SNI/ALPN, mTLS, and TLS renegotiation or post-handshake behavior (per protocol/version)** introduce failures distinct from TCP loss. On TLS handshake timeouts, combine TLS logs, packet sizes, and JVM CPU/GC rather than assuming packet loss.

### 12.5. HTTP/2/gRPC Multiplexing and Flow Control

HTTP/2 maintains **stream- and connection-level flow-control windows** independent of TCP receive windows. If a gRPC app stops consuming an inbound stream or requesting demand, the transport stops emitting `WINDOW_UPDATE` for that stream while **the TCP socket continues reading other frames**.

~~~text
Client TCP connection -> Java gRPC server
  Stream 7: response writes blocked by HTTP/2 window/demand
  Stream 9: request processes normally
  Stream 11: handler waits on database pool
~~~

A single TCP `Recv-Q` covers the whole connection, **not individual HTTP/2 streams**. For gRPC, check **per-method queue/active, flow-control, and deadline metrics**, server spans, and channel/executor stats; never equate "TCP zero window" with "gRPC stream unconsumed." Similarly, gRPC deadlines can expire on a healthy TCP connection.

### 12.6. Diagnosing Netty `autoRead=false`

Netty/frameworks use read backpressure intentionally: pausing socket reads to bound memory when downstream slows down. Under `autoRead=false`, growing `Recv-Q` and shrinking TCP windows **can be normal backpressure protection**, though a broken consumer demand signal can prevent resuming. Inspect:

- Who/what toggles `autoRead` off and on; pending request/byte metrics.
- Once downstream drains, do `read()`/demand calls resume?
- Are client/proxy/server timeout contracts violated by slow consumption?
- Did event-loop blocking or a JVM pause delay re-enabling reads?

Never force `autoRead=true` everywhere to mask the symptom: it can flood heap/direct memory and risk OOM.

## 13. Containers and Kubernetes: Finding the Exact PID, Namespace, and JVM

Containers complicate diagnostics due to **PID namespaces, network namespaces, cgroup quotas**, sidecars, ephemeral Pods, and LB/Ingress adding multiple TCP hops.

### 13.1. Selecting the Right Pod and Container

~~~bash
# Read-only Kubernetes inspection in your assigned namespace:
kubectl config current-context
kubectl -n shop get pods -o wide
kubectl -n shop get pod java-api-abc -o yaml

# Check container images/restarts and status:
kubectl -n shop describe pod java-api-abc
~~~

`shop/java-api-abc` is illustrative. An app container and sidecar proxy inside one Pod share a network namespace yet may have **isolated PID namespaces** depending on configuration. Running `jcmd` in the sidecar misses the Java PID; running `ss` in the app container sees Pod sockets yet may hide owning PIDs across restricted namespaces/permissions.

### 13.2. Observing Inside the Exact Container

~~~bash
# Run only when container includes tools and policy permits:
kubectl -n shop exec pod/java-api-abc -c app -- ps -ef
kubectl -n shop exec pod/java-api-abc -c app -- ss -tn

# If app image has JDK tools and user permissions allow:
kubectl -n shop exec pod/java-api-abc -c app -- jcmd -l
~~~

**Never assume PID 1 is the JVM** if an init/shell launcher wraps it. `kubectl exec` spawns **a new process** inside the container and creates slight overhead, even when commands do not mutate Kubernetes objects. If images are distroless without `sh`/`ps`/`jcmd`/`ss`, never modify images, deploy privileged debug Pods, or enter host network namespaces without authorization.

### 13.3. CPU/Memory Cgroups and OOM

A Java Pod with low CPU limits relative to event loops/GC threads gets throttled; one under memory pressure runs frequent GC or hits OOMKilled. Inspect:

~~~bash
kubectl -n shop get pod java-api-abc -o jsonpath='{.status.containerStatuses}{"\n"}'
kubectl -n shop describe pod java-api-abc

# If metrics-server exists and RBAC permits:
kubectl -n shop top pod java-api-abc --containers
~~~

`kubectl top` shows sampled/lagged snapshots; it cannot reveal time-to-safepoint or per-Java-thread CPU. Pod restarts reset **JVM uptime, GC IDs, and thread IDs**, so always record Pod UID, container ID, and start time to avoid mixing pre-restart logs with post-restart PCAPs.

### 13.4. Sidecar and Proxy Networking Differs from the Java Socket

~~~text
External client -> Ingress:443
Ingress -> Sidecar proxy:15006 / configured port
Sidecar -> Java application:8080
Java application -> DB:5432
~~~

Port numbers are mesh-specific examples; never assume `15006` universally. The Java process may **not directly own the client's TCP/443 socket**. On external timeouts, measure each hop: LB/Ingress, sidecar-to-app, and app-to-DB. Proxy `Recv-Q` does not equal Java backend `Recv-Q`. TLS/mTLS termination may sit in the sidecar rather than the JVM; check request/trace IDs and mesh metrics.

## 14. Repeatable 14-Step Investigation Procedure

Before taking thread dumps, locate **which layer slowed down**; before blaming the network, confirm **whether data reached the kernel and Java readers were scheduled**. An effective procedure perturbs the observed state as little as possible.

1. **Capture business symptoms:** start/end timestamps, HTTP/gRPC route, client, HTTP status/gRPC code, timeout config, and request IDs; service-wide spike or isolated connections?
2. **Pinpoint exact JVM process:** host/container/namespace, PID, JDK vendor/version, JVM start time, app version/instance, backend IP:port, restart count.
3. **Separate TCP hops:** client->LB/proxy and proxy->Java; DNS/IPv4/IPv6, TLS termination, post-NAT source IP:port, backend socket, and exact 5-tuple to track.
4. **Collect system baseline:** CPU/memory/disk/GC/thread counts, process CPU/per-thread CPU, container cgroup throttling, OS network errors/drops, event-loop lag, active/pending requests.
5. **Check existing GC/safepoint logs/JFR:** look for pauses/VM ops matching the timeline. If disabled, log that limitation rather than hastily turning on production profiling.
6. **Capture thread dumps conditionally:** verify PID; when approved, capture timestamped multi-point snapshots retaining native thread IDs, monitors, and pool/executor queues.
7. **Inspect socket states/queues:** `ss -tnp` and `ss -tin` in the exact netns, watching ESTABLISHED `Recv-Q`, `Send-Q`, retransmits, and socket counts across repeated samples on the same tuple.
8. **Inspect packets on the exact hop:** did TCP DATA reach the server, how did server ACK/window react, did client finish headers/body, did server send response/RST/FIN?
9. **Map socket to Java reader path:** fd/PID if available, selector/event loop/worker/virtual thread, JFR `SocketRead`/`Write` if enabled, Netty/Servlet metrics, userspace queues.
10. **Locate where the request stops:** before socket read, between read and parser, dispatch queue, monitor lock, JDBC/HTTP client pool, remote dependency, or response write.
11. **Eliminate competing causes:** network loss/PMTU, slow client sends, TLS/SNI, HTTP/2 flow control, slow DB, CPU quota/throttling, GC, Linux scheduling/backpressure.
12. **Run minimal falsification checks:** same client/URL with small vs. large payloads, direct backend vs. LB, fresh vs. keepalive connection; hold max variables fixed and test only when authorized.
13. **Propose targeted fixes for proven causes:** fix listener/reader scheduling, offload blocking calls, narrow locks, tune pools/dependencies/backpressure or JVM GC/cgroups under change control.
14. **Verify post-change:** network queues and windows, event-loop delay, GC pause p95/p99/max, active/queued tasks, handler latency, error/timeout rates, CPU/memory, security/availability, with rollback ready.

### 14.1. Quick Symptom Triage Table

| Entry Symptom | First Measurement Direction |
| --- | --- |
| DNS/TCP connect fails before reaching server | DNS/IP/route/firewall/LB; no JVM thread dump yet |
| TCP reaches backend, server sends immediate RST | Listener/port/host firewall, backlog/reject, service restarts |
| TCP established yet zero response bytes | `ss` queues + GC/safepoint + handler traces + PCAP |
| TCP window shrinks to zero on **server receive side** | Java reader progress, `Recv-Q`, event-loop stall/GC/intentional backpressure |
| Server sends DATA, client fails to ACK | Remote window/network loss/return path, `Send-Q`/retransmits |
| TCP/HTTPS passes, one gRPC method times out | Handler/dependency/HTTP2 flow control/deadlines |
| Spikes only right after JVM restart/rolling deploy | PID/cold-start/JIT/classloading/GC/pool warmup and backend selection |
| Spikes only when CPU quota hits ceiling | Cgroup throttling, scheduling, CPU-heavy handlers |

## 15. Combined JVM + TCP Decision Tree

~~~mermaid
flowchart TD
    A["Client HTTP/gRPC timeout"] --> B["Exact backend JVM/PID,\nrequest ID, and TCP connection?"]
    B --> C{"Did SYN/TLS reach Java backend?"}
    C -- "No" --> D["Client/LB/DNS/route/firewall\ndo not jump to GC"]
    C -- "Yes" --> E{"TCP established and DATA at kernel?"}
    E -- "No" --> F["Connection state, TLS,\nrequest body/proxy path"]
    E -- "Yes" --> G["Inspect Recv-Q, receive window,\nand request trace"]
    G --> H{"Recv-Q rising / zero window?"}
    H -- "Yes" --> I["JVM GC/safepoint?\nevent-loop blocked? reader paused?"]
    H -- "No" --> J["Userspace queue / worker pool /\nHTTP2 flow-control / DB"]
    I --> K{"JVM pause matching timeframe?"}
    K -- "Yes" --> L["GC/safepoint evidence,\nCPU/memory/cgroup and pause cause"]
    K -- "No" --> M["Multi-point thread dumps,\nlock owner / event-loop lag"]
    J --> N{"Did server attempt response write?"}
    N -- "No" --> O["Handler/DB/auth/downstream\nqueue/deadlock"]
    N -- "Yes" --> P["Send-Q / remote window /\npacket loss / proxy"]
    L --> Q["Falsify + approved fix,\nre-measure same flow"]
    M --> Q
    O --> Q
    P --> Q
    D --> Q
    F --> Q
~~~

**The decision tree guides the next measurement** rather than assuming one sole cause. A JVM can hit a GC pause concurrently with a slow DB; Netty backpressure can raise `Recv-Q` as a *downstream symptom* of queue saturation rather than the primary fault. Always seek the **first point on the timeline where progress stops**.

### 15.1. Record PASS/FAIL/UNKNOWN Instead of Guessing from Absent Logs

~~~text
H1: Client resolved the expected backend/frontend IP.
H2: TCP handshake completed on client->proxy connection.
H3: Proxy/backend TCP handshake completed.
H4: Request DATA reached Java kernel.
H5: Java reader consumed bytes out of kernel.
H6: Framework dispatched request to handler.
H7: Handler had worker/CPU and was unblocked by locks/DB pool.
H8: JVM had no overlapping pause/scheduling gap.
H9: Java wrote response to socket.
H10: Proxy/client received response.
~~~

**UNKNOWN is a valid state**, e.g., when JFR `SocketRead` is off or containers lack `jcmd`; never silently convert `UNKNOWN` to `FAIL`. For HTTP/2/gRPC, evaluate H5/H6 per stream across shared sockets rather than assuming 1 TCP = 1 request.

## 16. Twelve Real-World Diagnostic Cases

### Case A — GC Pause Leaves Kernel Receiving Bytes While Java Stalls

**Symptom:** For 6 seconds, multiple clients time out simultaneously; backend TCP connections remain ESTABLISHED, host `Recv-Q` climbs across sockets with several TCP Zero Windows, followed by a burst of responses.

**Evidence:**

~~~text
14:02:10.050  JVM GC(204) pause starts
14:02:10.300  Multiple ESTAB sockets Recv-Q starts rising
14:02:12.000  TCP server advertised window approaches 0
14:02:15.500  JVM GC(204) pause ends, duration ~5.45 s
14:02:15.650  Recv-Q drains, TCP window update
14:02:15.700  HTTP handler resumes and responses continue
~~~

**Isolation:** Whole-JVM pause correlates strongly with socket read stall; confirm exact PID/JVM start, GC/safepoint logs, kernel packet progression, and CPU/cgroup memory pressure. Never use a 14:02:16 thread dump showing `RUNNABLE` threads to deny an earlier pause.

**Next steps:** investigate why GC paused long via heap/GC causes/allocation rate, host scheduling, memory pressure, and collector flags; re-measure pause histograms and request p99 after approved fixes. Never resize TCP receive buffers just to delay zero-window onset.

### Case B — Reactor Event Loop Blocked by a Synchronous JDBC Call

**Symptom:** Connections on one Netty event loop time out while other event loops stay healthy. `ss` shows rising `Recv-Q` on several sockets; GC logs show no long pauses.

**Thread dumps:** `reactor-http-nio-3` shows across snapshots `PriceHandler.handle -> JdbcTemplate.queryForObject -> socket read/DB wait`, and event-loop delay spikes. Other workers sit idle.

**Isolation:** Blocking JDBC on the event loop stalls transport callbacks for all channels on that loop. Check framework offloading (whether JDBC was offloaded), per-event-loop lag, JDBC latency, and thread CPU. If JDBC actually ran on a separate `boundedElastic` pool, stacks would not prove event-loop capture.

**Remediation:** offload blocking work per framework model, bound concurrency/queues, and fix the slow dependency; never force Netty `autoRead` or carelessly raise event-loop threads into an overloaded DB.

### Case C — JDBC Connection Pool Exhausted and HTTP Worker Pool Queued

**Symptom:** Lightweight non-DB endpoints succeed; DB-backed routes time out. TCP ACKs are normal and `Recv-Q` stays near 0, yet p95/p99 handler latency surges.

**Evidence:**

~~~text
Hikari pool: active=20, idle=0, pending=163
Java workers: many threads TIMED_WAITING in HikariPool.getConnection
Request queue latency grows while kernel TCP receive queue stays low
DB logs: long transactions / slow queries
~~~

**Isolation:** Network readers pull bytes out of the kernel into userspace, yet handlers block waiting for connections. Never look at `Recv-Q=0` and claim "no app issue," nor blame TCP packet loss.

**Next checks:** slow SQL/transaction duration, connection leaks, max pool vs. DB capacity, pending requests, and timeout budgets. Raising pool size without DB capacity degrades everything further.

### Case D — Thread Dump Shows `SocketInputStream.read` While Client Sends Incomplete Body

**Symptom:** A worker stays `RUNNABLE` in `SocketInputStream.read0` over 10 seconds; the client sent HTTP headers with large `Content-Length` yet trickled the body or disconnected mid-upload.

**Evidence:** PCAP confirms the Java backend ACKed every received byte; kernel `Recv-Q` is near 0 with no new DATA; the thread waits in `read` for remaining body bytes. No GC pauses exist.

**Isolation:** The JVM **is reading/waiting for more data**, not refusing to read. Investigate client upload speed, proxy buffering, mobile/network paths, body/read timeouts, and slowloris protections per policy. Raising Java worker pools helps nothing when clients send no bytes.

### Case E — JVM Threads `BLOCKED` Because a Monitor Is Held Across a Downstream Call

**Symptom:** Hundreds of requests hang, some `Recv-Q` values climb, and thread dumps show `BLOCKED` workers. A service-wide singleton cache exposes a `synchronized` method.

**Evidence:** Three dumps taken seconds apart show many workers `waiting to lock <0x...>`; one owner thread persistently holds `locked <0x...>` inside `RemoteCacheRefresh.callPartner()` awaiting network reply. No GC pause matches the window.

**Isolation:** This is a **long critical section/lock convoy**. The remote endpoint may be slow, yet **holding a monitor across the remote call** stalls the entire request path. Never call it a deadlock without a wait cycle; verify real lock ownership and traces.

**Next checks:** narrow synchronization scope, move remote I/O outside critical sections, enforce read/deadline timeouts and bounded queues. Do not strip synchronization recklessly or blindly inflate worker pools.

### Case F — True Java-Level Deadlock

**Symptom:** Two request threads stop permanently and the worker pool gradually drains. Dumps/JMX detect a cycle:

~~~text
Thread-A owns monitor Lock-X; waits for Lock-Y.
Thread-B owns monitor Lock-Y; waits for Lock-X.
Tool: Found one Java-level deadlock (hypothetical detection).
~~~

**Isolation:** This is a Java monitor lock cycle, not network packet loss; client timeouts are the **consequence** of workers making zero progress. Capture exact stacks and lock IDs from the same dump, code paths, and deadlock detector output, without calling a dump with one `WAITING` thread a deadlock.

**Next checks:** fix lock ordering/invariants, shrink critical sections, run concurrency tests. External DB/distributed deadlocks **escape Java deadlock detectors** and require external traces.

### Case G — CPU Quota Throttling Resembles a JVM Pause

**Symptom:** Java p99 latency shows 5-second "blank gaps," dumps near failure mostly show `RUNNABLE`, and GC logs report only ~10ms pauses. Cgroup CPU quota sits below burst demand.

**Evidence:** `cpu.stat` `nr_throttled`/`throttled_usec` jumps sharply across the incident window; JVM CPU samples thin out, event-loop scheduling delay climbs, kernel receives TCP bytes, and `Recv-Q` rises.

**Isolation:** Suspect **CPU throttling/scheduler contention**, rather than labeling it GC STW just because Java stopped advancing. Correlate CPU limits/host load, throttling deltas, container CPU usage, runnable OS tasks, and GC/safepoint logs. Adjusting CPU limits requires infra approval and post-change benchmarking.

### Case H — Proxy/Backend Fails to Read Response While Java `Send-Q` Climbs

**Symptom:** Java wrote its response, server-side TCP `Send-Q` grows, and PCAPs show the proxy/peer advertising tiny receive windows or failing to ACK segments. Meanwhile Java backend `Recv-Q` stays near 0.

**Isolation:** The bottleneck is **Java outbound send / peer receive** or return ACK path, not Java failing to read client requests. Check proxy event-loop/worker queues, packet loss/PMTU, TLS backpressure, LB/backend TCP state, and HTTP/2 flow control on the exact connection.

**Next checks:** correlate `ss -tin` on both Java and proxy, TCP receive-window advertisements, retransmissions, JFR `SocketWrite` if supported, and proxy logs. Never raise Java `SO_RCVBUF` when outbound writes are blocked.

### Case I — gRPC Stream Lacks Demand: Healthy TCP Yet Stalled Stream

**Symptom:** One gRPC streaming RPC stops delivering messages while a unary healthcheck on **the same HTTP/2 connection** succeeds. Kernel `Recv-Q` is near 0, TCP shows no Zero Window, and GC/safepoints show no long pauses.

**Evidence:** Per-stream metrics/logs show the downstream consumer stopped requesting messages or emitting HTTP/2 `WINDOW_UPDATE` frames for that stream, while another stream on the same TCP connection flows normally.

**Isolation:** This is **HTTP/2/application-level backpressure/flow control**, not a full kernel TCP receive window. Check demand/response observers, cancellations/deadlines, stream vs. connection windows, downstream consumption, and per-stream request IDs. Never interpret `Recv-Q=0` as every gRPC stream being drained.

### Case J — Virtual Threads: Thousands Waiting Yet Few Carriers

**Symptom:** 20,000 concurrent requests run under virtual threads; `top -H` lists only a few hundred OS threads, legacy `jstack` omits virtual task stacks, and HTTP latency climbs as the DB pool saturates.

**Evidence:** App virtual-task concurrency, JFR/scheduler/park events (if supported), pending backend pool metrics, and request traces show thousands of virtual tasks parked awaiting connections.

**Isolation:** Never conclude threads "vanished" just because platform dumps omit individual virtual tasks. Use **JDK-appropriate virtual-thread dumps/profiling**, check `Thread.dump_to_file` support and event metadata, and compare executor/DB pools. **Pinning behavior varies by JDK release**; never assume every `synchronized` pins carriers identically across versions.

### Case K — Backend Java Fails Behind Sidecar While Client TLS Succeeds

**Symptom:** External client TLS to Ingress succeeds and HTTP requests appear in sidecar logs, yet the JVM app emits no request trace; the sidecar-to-Java socket is ESTABLISHED with rising `Recv-Q` at the Java end.

**Evidence:** Sidecar outbound bytes to Java `:8080` are ACKed, Java dumps show event-loop handlers waiting on a lock, and the app never dispatches routes; CPU and GC stay normal. Proxy timeouts fire before Java replies.

**Isolation:** Fault lies in **app reader/dispatch behind TCP ingress**, not external TLS certificates. Inspect the sidecar-to-Java socket tuple, sidecar/iptables routing, event-loop queues/monitors, and request correlation. **Never alter public Ingress ports** to cure a stuck Java callback.

### Case L — Large Requests Hang: PMTU or JVM Not Reading?

**Symptom:** TCP handshake and 1 KiB requests succeed, while 1 MiB responses hang. On the server, some workers sit `RUNNABLE`; no long GC pauses occur.

**Two competing evidence patterns:**

~~~text
Scenario 1 — network/PMTU:
  Java wrote DATA to kernel; Send-Q/retransmits rise.
  Client fails to ACK large TCP segments; ICMP Fragmentation Needed/PTB clues.
  -> Check path MTU, ICMP firewalls, TCP MSS, VPN/LB overhead.

Scenario 2 — app/reader:
  Client DATA was ACKed by server; Recv-Q rises and server advertises win=0.
  Java event loop concurrently sits in a blocking callback.
  -> Check event loop, GC, backpressure, or workers/pools.
~~~

**Isolation:** Never deduce network vs. JVM solely from "large payload -> timeout." Verify **which peer is TCP sender vs. receiver on the failing leg**, whose window hit 0, real retransmissions/ACKs, GC/safepoints, and app spans. Over TLS/HTTP/2, records/frames span multiple TCP segments; HTTP response size does not equal IP packet size.

### Comparison Table of All 12 Cases

| Case | Decisive Evidence | Priority Investigation Path |
| --- | --- | --- |
| A | GC pause aligns with multi-socket `Recv-Q`/window stalls | STW/GC/heap/cgroup |
| B | One Netty event loop stuck on JDBC, multiple channels impacted | Event-loop blocking/offloading |
| C | High Hikari pending, low `Recv-Q` | DB pool/handler queues |
| D | Java inside `read()` while client hasn't sent body | Client upload/proxy/request contract |
| E | Many workers waiting on one monitor holder | Lock convoy/long critical section |
| F | Lock ownership/wait cycle | Java deadlock |
| G | CPU throttling spikes, short GC pauses | CPU quota/OS scheduler |
| H | Java `Send-Q` climbs, peer slow to ACK/window | Remote receiver/network/write path |
| I | HTTP/2 stream lacks demand while TCP stays healthy | gRPC/H2 flow control |
| J | High virtual tasks, few platform threads | Loom scheduler/DB pool/pin events |
| K | Sidecar->Java DATA ACKed, app fails to dispatch | JVM reader/queue/lock |
| L | DATA-size dependent; `Recv-Q` vs. `Send-Q` | Network PMTU vs. Java reader |

## 17. Read-Only Lab: Collecting Correlated Evidence in One Time Window

**Problem:** A Java API at `192.0.2.20:8443` serves traffic from proxy `10.0.1.15`. Clients report 8-second request timeouts. You have read-only access on the server/container and permission to send rate-limited test HTTP GETs. The goal is **not** forcing a single-shot root-cause guess; the goal is cleanly separating three hypotheses: **GC pause**, **Java not reading TCP**, and **proxy/client not sending data**.

### Step A — Lock Down Identity and Measurement Window

~~~text
Time window (UTC + local timezone):
App hostname, JDK build/version:
PID, process start/uptime, container ID/Pod UID:
Local IP:port, peer IP:port (backend leg):
Client request ID, URL/method, timeout budget:
Proxy/LB/frontend IP:port and backend target:
Restrictions: allowed/disallowed to attach JVM, pcap, JFR:
~~~

Never capture thread dumps from a **restarted JVM instance** and merge them with pre-restart packets. Across multi-replica deployments, correlating requests on Replica A with GC logs on Replica B produces false correlations; instance identity and target tracking are mandatory.

### Step B — Capture Network and Process Baselines

~~~bash
# From verified host/netns:
date -Is
ps -eo pid,ppid,etime,stat,pcpu,pmem,args
ss -lnt
ss -tnp
ss -tin '( sport = :8443 )'
ss -s
~~~

Take **three samples of the exact TCP tuple** if symptoms persist, rather than aggregating `Recv-Q` across unrelated sockets into one time series. `ss -tnp` may hide process owners without privileges. Across sidecars/NAT, re-verify backend source/destination tuples.

### Step C — Inspect JVM Logs Before Touching the Process

~~~bash
# Where JDK tools and permissions exist:
jcmd -l
jcmd <PID> VM.uptime
jcmd <PID> JFR.check

# Check CPU per platform thread:
ps -L -p <PID> -o pid,tid,stat,pcpu,etime,comm
~~~

**Do not** run `jcmd GC.class_histogram`, heap dumps, forced GC, or start JFR without authorization. Pull existing **GC/safepoint logs** from the logging pipeline matching the exact time window and verify time format. If logs are absent, mark the pause hypothesis **UNKNOWN** rather than claiming zero pauses occurred.

### Step D — Capture Conditional, Timestamped Thread Dumps

If production policy permits attaching:

~~~bash
date -Is
jcmd <PID> Thread.print -l
date -Is

# Repeat only at approved intervals to track progress.
# Never run unbounded dump loops.
~~~

Preserve exact **name + native ID + state + stack + lock IDs/owners** of relevant threads. In reports, quote only the few essential frames rather than dumping full thread dumps publicly. Huge dumps can delay collectors/logs; account for capture duration on the timeline.

### Step E — Tightly Bounded Packet Capture If Permitted

~~~bash
# On the Java backend interface targeting exact proxy source:
sudo tcpdump -ni eth0 -s 160 -c 150 \
  'tcp and host 10.0.1.15 and port 8443'
~~~

Inspect proxy->Java and Java->proxy traffic, TCP Seq/Ack, FIN/RST, Window Update/Zero Window. Never claim packets were absent if captures had drop counters, wrong BPF filters, traffic stayed on loopback/sidecar, or captures sat behind a different proxy.

### Step F — Write One Falsifiable Conclusion Line

| Measured Pattern | Cautious Conclusion |
| --- | --- |
| Rising `Recv-Q`, PCAP DATA/ACK + Zero Window, overlapping GC pause | STW pause **may** have paused Java reads; verify exact PID JFR/GC and event-loop metrics |
| Rising `Recv-Q`, no GC, event loop stuck in blocking call across dumps | Suspect **reader scheduling/blocked event loop**; inspect CPU/queue/owner |
| `Recv-Q` ~ 0, proxy sent full request, high pending workers | Suspect userspace read succeeded yet **dispatch/handler stuck** |
| `Recv-Q` ~ 0, worker in `SocketInputStream.read`, proxy sent no body | Java awaits peer, not refusing reads |
| Large `Send-Q`, Java wrote response, tiny peer window | Suspect remote receiver/proxy or return-path/write-side issue |
| JFR/GC disabled and no capture permission | Record **UNKNOWN** and specify missing evidence; never guess GC or network |

### Step G — Measure Impact Across Healthy vs. Incident Windows

Without mutating config, contrast a **healthy** interval against an **incident** interval:

~~~text
Metric                         Healthy       Incident
HTTP p99 latency               120ms         8.2s
GC pause max                   30ms          5.45s
JVM process CPU                30%           20% (can dip during STW)
Socket ESTAB Recv-Q p99        0 B           128 KiB
TCP zero-window events         0             87 (per PCAP/counters)
Handler completed requests/s   500           near 0
DB connection pool pending     0             0
~~~

These are **simulated training numbers**, not universal thresholds. `GC pause max` and p99 require identical windows and sources. Event counts reflect sampling/capture coverage; **without full packet capture, never assert 0 defensively**.

## 18. Self-Check Questions and Quick Answers

| Observation / Question | Accurate Reading |
| --- | --- |
| TCP ESTABLISHED | TCP handshake completed; does not prove Java handler read the request |
| Client sees TCP ACK for request body | Kernel/peer TCP processed bytes to ACK; does not prove app parsed it |
| Server ESTAB `Recv-Q` 65 KiB | Bytes unread from kernel by userspace at snapshot; does not name a Java thread |
| `Recv-Q` 0 B | Does not prove app finished processing; data may sit in userspace buffers/queues |
| Rising `Send-Q` on Java server | Check server outbound send, peer receive window, ACK/loss/PMTU |
| Server advertises TCP Zero Window | Server receive window had zero available space then; investigate why |
| HTTP/2 stream window is 0 | **Not** a TCP zero receive window |
| Java thread `RUNNABLE` | Does not equal burning CPU; may be in native blocking read |
| `SocketInputStream.read` | Thread is executing/waiting on read; does not prove app "stopped reading" |
| `EPoll.wait`/`Selector.select` | Can be normal idle state; check readiness events/loop lag |
| `WAITING` in `LinkedBlockingQueue.take` | Usually idle pool worker; never call deadlock from this alone |
| `TIMED_WAITING` in `HikariPool.getConnection` | Likely waiting on DB pool; check active/idle/pending |
| 100 threads `BLOCKED` on same monitor | Suggests lock convoy; find holder and follow-up snapshots |
| One `BLOCKED` thread | Insufficient to conclude deadlock |
| Java deadlock tool reports lock cycle | Strong proof of Java-level lock deadlock; still check scope |
| Post-incident dump has no `BLOCKED` | Does not disprove earlier GC pause or lock contention |
| Single dump shows app callback on event loop | Cannot prove long block without duration across time |
| GC count increased | Does not prove a long STW pause occurred |
| 5.45s GC pause overlaps 5.5s HTTP gap | Strong correlation; verify exact JVM/time/flow |
| 20ms GC pause, 10s app gap | Check non-GC safepoints, scheduling, locks, DB, and network |
| CPU quota throttling climbs | Can starve Java scheduling without being GC STW |
| `jcmd -l` misses Java process | Could be UID/PID ns/JRE/attach disabled; never proves JVM died |
| Container PID 1 | Not automatically the Java process |
| Virtual threads exceed platform threads | Expected; never count requests via `top -H` |
| JFR lacks `SocketRead` | Event may be disabled/above threshold/uninstrumented native path |
| JFR/Thread dumps create overhead | Yes; require authorization/cadence/log safeguards |
| `kill -3` | Prints dumps to JVM logs; verify output sink/size/runtime first |
| Full `ip xfrm state` or unrelated dumps | Irrelevant; never collect sensitive state habitually |
| TLS handshake OK, HTTP 503 | HTTP component returned error; inspect proxy/backend/app |
| HTTP/2 multiplexing | One TCP socket carries multiple requests/streams |
| Netty `autoRead=false` | Intentional backpressure or bug failing to re-enable |
| No pauses in GC log while app stalls | Does not rule out other safepoints/scheduling if logs are incomplete |
| Host TSO/GSO PCAP frame exceeds MTU | Does not automatically prove oversized packets on wire |
| Wireshark `TCP retransmission` label | Inference needing check of capture completeness and sequence timeline |
| Container OOMKilled | JVM restarts; never correlate thread IDs across restarts |
| Proxy-to-Java socket | Source IP/port differs from client public IP; separate the two hops |
| Small HTTP response OK, large fails | Distinguish server `Send-Q`/loss/PMTU from handler/L7 timeouts |
| Increasing `SO_RCVBUF` | Does not fix blocked event loops; merely delays Zero Window |

## 19. Scenario Analysis Exercises with Solutions

### Exercise A — Distinguishing TCP Zero Window and JVM GC Pause

**Prompt:** A client streams chunks to a Java server. `ss` on the same socket reports:

~~~text
14:02:10   Recv-Q 0
14:02:12   Recv-Q 32768
14:02:14   Recv-Q 131072
14:02:16   Recv-Q 0
~~~

PCAP shows server advertised window dropping to 0 at 14:02:14 and sending Window Update at 14:02:15.8. GC logs for the same PID report a pause from 14:02:10.1 to 14:02:15.5. A dump at 14:02:16 shows `RUNNABLE` threads. Can you conclude the JVM stopped reading sockets due to the GC pause?

**Solution:** There is **very strong correlational evidence**: during the GC STW pause, kernel `Recv-Q` grew and receive window shrank, draining once the pause ended. A clean dump at 14:02:16 **does not disprove** the earlier pause. A complete root-cause verdict still checks clock/PID alignment, event-loop scheduling, app bytes-read, and real client/request behavior, ensuring no PCAP BPF/capture gaps. Then investigate why GC paused long rather than simply raising `SO_RCVBUF`.

### Exercise B — Is `RUNNABLE` on Socket Read Reading or Stalled?

**Prompt:** A Java worker shows:

~~~text
Thread.State: RUNNABLE
  at sun.nio.ch.SocketDispatcher.read0(Native Method)
  at java.net.Socket$SocketInputStream.read(...)
~~~

`ss` shows `Recv-Q=0` for that socket. Client PCAP proves HTTP headers sent `Content-Length: 1000000`, yet only 1,024 body bytes were transmitted. Should you tune the JVM reader thread to "read faster"?

**Solution:** **No basis.** The thread is waiting to read bytes that the client/proxy **has not sent yet**. Inspect client upload rate/connection state, proxy buffering, app body/read timeouts, and the HTTP request contract. `RUNNABLE` does not mean burning CPU or refusing to read; `Recv-Q=0` matches an empty kernel queue.

### Exercise C — Blocked Event Loop vs. Network Drop?

**Prompt:** Three thread dumps 4 seconds apart all catch `reactor-http-nio-2` inside `BlockingPriceClient.fetch()`; event-loop delay hits 4200ms. `Recv-Q` climbs on eight backend sockets; PCAP shows inbound DATA ACKed and shrinking windows, with negligible retransmissions. GC logs show no long pauses.

**Solution:** Strongly suggests an **event loop blocked by a synchronous call**, preventing reads across multiple channels. Confirm one event loop serves those channels, the callback is not offloaded, dependency latency, event-loop pending tasks, and CPU usage. Never raise TCP receive buffers or alter DNS; offload blocking work/bound concurrency/set dependency timeouts per approved framework patterns.

### Exercise D — `Recv-Q=0` While the App Times Out

**Prompt:** 500 req/s hit a Java service. Kernel `Recv-Q` stays ~0 with no zero-window; the proxy delivered the entire HTTP request. Handler queue holds 2,000 tasks; Hikari pool shows `active=16/16, pending=150`; most worker dumps sit in `HikariPool.getConnection`. Why does `Recv-Q=0` not prove Java is healthy?

**Solution:** Network readers likely **copied bytes into userspace**, parsed HTTP, and enqueued tasks; DB pool exhaustion prevented **handlers from progressing**. Because the kernel did not keep unread bytes, `Recv-Q` stayed low. Inspect JDBC pool pending/active/timeouts, slow queries, transaction leaks, and request spans; changing `SO_RCVBUF` never expands DB pool capacity.

### Exercise E — Lock Convoy vs. Deadlock

**Prompt:** 80 threads show `BLOCKED waiting to lock <0xA>`. One `owner` thread holds `<0xA>` in `refreshPrices()` waiting 9 seconds on a network API, then releases it and all threads proceed. Is this a Java deadlock?

**Solution:** **Not necessarily.** There is no wait cycle; this describes a **long critical section/lock convoy**. Compare multi-point dumps, owner stack, and external API latency. A true deadlock requires a proven cycle on locks/resources; remediation avoids holding monitors across network I/O, shrinks critical sections, and fixes cache synchronization.

### Exercise F — CPU Throttling vs. Long GC?

**Prompt:** An API suffers 7-second latency gaps. GC logs record max 18ms pauses in that window, while container `cpu.stat throttled_usec` jumps by seconds (delta across two samples), event-loop delay climbs, and process CPU hits ceiling. Thread dumps show `RUNNABLE` workers.

**Solution:** **CPU throttling/scheduling pressure** is the priority hypothesis rather than proven long GC. Inspect safepoint logs (GC-only metrics omit non-GC VM pauses), cgroup quotas, host CPU scheduling, per-thread CPU, and backpressure. `RUNNABLE` never proves threads are scheduled on CPU. Any CPU limit/request change requires cost/capacity review and load re-testing.

### Exercise G — TCP Receive Window vs. HTTP/2 Stream Window?

**Prompt:** A gRPC streaming RPC hangs while unary healthchecks on the same TCP connection pass. Server `ss` shows `Recv-Q=0` and low `Send-Q`; TCP PCAP shows zero Zero-Window events. gRPC tracing reveals stream 7's consumer stopped requesting messages and sent no `WINDOW_UPDATE`.

**Solution:** This is **HTTP/2 per-stream backpressure/flow control**, not a full TCP receive window. One TCP socket multiplexes multiple streams. Inspect stream demand, app readers, HTTP/2 `WINDOW_UPDATE` frames, cancellations, and deadlines; never resize TCP buffers or reset VPNs when the bottleneck is an **L7 protocol window**.

### Exercise H — Reverse Direction: Analyzing `Send-Q`

**Prompt:** Java sent a large response. Server `ss` shows `Send-Q=262144` and rising TCP retransmissions on Java's socket, while `Recv-Q=0`. The proxy peer advertises receive window 0. Java's writer thread has already exited the write method, with no GC pauses.

**Solution:** First suspect **outbound server write / slow peer read**, not Java failing to read requests. Check proxy socket `Recv-Q`, proxy event-loop/consumer progress, two-sided TCP ACK/window timelines, packet loss/PMTU, and proxy buffering. Java's write call returning may only mean **bytes were queued into the kernel**, not ACKed or read by the peer.

### Exercise I — JDK Virtual Threads and Platform Dump Limits

**Prompt:** Java 21 (assuming virtual-thread runtime) runs 10,000 concurrent tasks. `ps -L` shows 200 OS threads; legacy `jstack` shows only partial work, while Hikari pending spikes. Can you conclude 9,800 tasks vanished?

**Solution:** **No.** Virtual threads/tasks do not map 1:1 permanently onto OS platform threads; many can be parked. Use **JDK-matching virtual-thread dumps/events/metrics**, check JFR, and inspect request/DB pool queues. Before using `Thread.dump_to_file`, confirm `jcmd <PID> help Thread.dump_to_file` and storage permissions. Do not assume uniform carrier pinning across every `synchronized` regardless of JDK version.

### Exercise K/J — Aligning GC Uptime and Wall Clock

**Prompt:** JVM start time in logs is **14:00:15.000 +07:00**. GC logs record a pause starting at JVM uptime **115.050 s** and ending at **120.500 s**. Synchronized client logs show timeouts from **14:02:10.100** to **14:02:16.000**. Compute the wall-clock interval and duration of the pause.

**Solution:**

~~~text
JVM start:       14:00:15.000
Pause begins:    +115.050s -> 14:02:10.050
Pause ends:      +120.500s -> 14:02:15.500
Pause duration:  120.500 - 115.050 = 5.450s
Client timeout:  14:02:10.100 -> 14:02:16.000
~~~

The pause **largely overlaps** the client stall window and forms solid correlational evidence, though **it does not alone prove GC was the sole cause** if responses also crossed handlers/proxies/DB. If the JVM restarted, the uptime epoch resets; if clocks are unsynchronized, document clock-skew uncertainty.

### Exercise K — Socket `Recv-Q` Rises Without Any `BLOCKED` Java Threads

**Prompt:** Server kernel `Recv-Q` climbs and window drops to 0; a thread dump taken during the stall finds zero `BLOCKED` threads. Instead, the event loop sits `RUNNABLE` executing heavy CPU math. Can you rule out Java failing to read?

**Solution:** **No.** A thread spinning on CPU or monopolizing the event loop prevents socket readers from running even without waiting on a monitor. `BLOCKED` reflects only monitor contention; event-loop starvation occurs with `RUNNABLE`. Inspect per-thread CPU, JFR `ExecutionSample`/event-loop lag, multi-point snapshots, and TCP read/`Recv-Q` progression.

### Exercise L — Proposing Changes and Evaluating Success

**Prompt:** Investigation proves TCP routing to Java is clean and GC/safepoints show no long pauses, yet a blocking DB call on the Netty event loop triggers widespread rising `Recv-Q`. The team proposes moving DB work to a bounded worker scheduler with explicit queues/backpressure. What metrics must be re-verified?

**Solution:** After the approved change, verify **event-loop lag**, time per callback, **pending/active worker tasks**, DB pool pending/timeouts/latency, **`Recv-Q`/max TCP Zero Window duration**, request throughput/error rate, HTTP/gRPC p95/p99/timeout rates, CPU/direct memory, circuit breaker/retry behavior, and GC pause impact. Test under sustained load and bursts with rollback ready. Never declare victory solely from "lower `Recv-Q`" if the app starts rejecting requests or leaking memory.

### Extra Practice: Minimal In-Application Telemetry Model

There is no single universal `read()` hook across all Java servers; instrumentation must fit the real framework and transport hop. You can design a minimal event set **logging zero sensitive payloads**:

~~~text
connection_id, request_id, backend_instance_id
tcp_or_transport_bytes_read_total
http_request_decode_completed_timestamp
handler_queued_timestamp
handler_started_timestamp
downstream_call_started/finished_timestamp
handler_completed_timestamp
response_write_requested_timestamp
response_write_completed_timestamp (framework layer, not remote ACK)
~~~

From these estimate:

\[
T_{\mathrm{dispatch\ queue}} =
T_{\mathrm{handler\ started}} - T_{\mathrm{handler\ queued}}
\]

\[
T_{\mathrm{handler}} =
T_{\mathrm{handler\ completed}} - T_{\mathrm{handler\ started}}
\]

**Warning:** Timestamps are not strictly sequential under streaming, async callbacks, retries, or HTTP/2 multiplexing; framework `response_write_completed` may only mean **written into socket/buffer**, not read by the peer. For durations within one process, prefer a **monotonic clock**; use normalized wall clocks for cross-process correlation. Never log query strings/bodies, auth tokens, or DB credentials.

## 20. Investigation Report Template and Key Takeaways

### 20.1. Auditable Report Template

~~~text
Incident ID, owner, start/end timestamps, and timezone:
Exact symptom: DNS/connect/TLS/HTTP/gRPC timeout and error message:
Business impact, p95/p99/max, request rate, concurrent connections:
Client source/region/network, FQDN, requested IP:port, proxy/LB:
Client request ID, method/path, payload size, HTTP/2 stream ID if any:
Backend host/pod/namespace, instance/PID, JVM uptime/start time:
JDK vendor/version, GC collector, app version/restarts:
Frontend/proxy->backend TCP 5-tuple, TLS termination point:
Socket state, TCP Recv-Q/Send-Q samples and timestamps:
TCP window scaling, Zero Window/Update, ACK/RST/FIN/retransmissions:
Packet capture interfaces, BPF filter, snaplen, dropped packets:
GC and safepoint events start/duration, log provenance, time basis:
JFR enabled? Relevant events/settings/thresholds, sampling limits:
Thread dump snapshots at T0/T1/T2, collection overhead/time window:
Thread names/native IDs/states/stacks/lock owners/monitor IDs:
Framework: blocking IO/NIO/Netty/Servlet/virtual threads, reader path:
Event-loop lag, active/max workers, queue depth, rejections:
DB/HTTP pool active/idle/pending, downstream timings, retry budgets:
Per-thread CPU / cgroup quota and throttling, OOM/restarts:
App byte-read/dispatch/handler/write-progress metrics:
TLS/HTTP2/gRPC flow-control, stream demand, requests/responses:
Correlation: request ID, socket tuple, clock alignment/uncertainty:
Proven at which hop by which evidence (PASS):
Supported hypotheses lacking complete facts:
Falsification tests and ruled-out possibilities:
Missing permissions/tools/logs, disabled attach, capture gaps:
Proposed change, owner, blast radius, and rollback:
Post-change: TCP queues/windows, JVM pauses, pool queues, request latency:
Safety: log redaction, customer data, auth/TLS/security preserved:
Conclusion and remaining risks:
~~~

### 20.2. Sample Timeline Separating Three Competing Causes

| Hypothetical Time | Network | JVM / Application | Valid Conclusion |
| --- | --- | --- | --- |
| **14:00:00** | TCP/TLS established, low `Recv-Q` | Worker pool has headroom, normal GC | Baseline established |
| **14:02:10** | Client DATA arrives and is ACKed | GC pause begins | App risks delaying read/dispatch |
| **14:02:13** | `Recv-Q` climbs, server advertises `win=0` | Java handlers stalled per logs | Receiver-side backpressure active |
| **14:02:15.5** | TCP Window Update, data resumes | GC pause ends | Strong correlation with GC pause |
| **14:08:00** | Normal TCP ACK, `Recv-Q` ~ 0 | Hikari pending climbs, handler queue long | **Different** issue: userspace/DB pool slow |
| **14:12:00** | Java `Send-Q`/retransmits rise | Java already invoked response write | **Different** issue: remote receiver/path/write side |

**Never collapse all three spikes into "unstable network."** One surface symptom like response timeout can arise from three unrelated mechanisms. Always anchor conclusions to **timestamps, source/target, PID, and request ID**; a 14:02 GC pause does not explain Hikari queueing at 14:08 without linking evidence.

### 20.3. Three-Part Incident Conclusion Example

**Observed (fact):** "On the verified backend JVM PID, four ESTABLISHED TCP sockets showed rising `Recv-Q`. Backend PCAP confirmed the proxy sent DATA and received ACKs while server receive windows shrank. In the same window, GC logs for that exact PID recorded a 5.45s pause; afterward TCP Window Updates and handler progress resumed."

**Evidence-backed hypothesis:** "The JVM STW pause delayed socket read/dispatch, contributing to HTTP timeouts and TCP receiver backpressure. GC is not concluded as the sole cause if concurrent pool/dependency stalls also existed."

**Falsification / post-fix verification:** "Measure GC phases/heap/cgroup resources, event-loop lag, and network queues under the same test; after the approved fix, request timeouts, max/p99 pauses, `Recv-Q`, and zero-window durations must all drop together without regressing DB pools, CPU/memory, or error handling."

### 20.4. Standards Before Marking Investigation Complete

1. **Failure stage pinpointed:** before TCP connect, in TLS, at socket reader, worker dispatch, handler/downstream, or response write/remote read.
2. **Java states read accurately:** `RUNNABLE` is not automatically CPU-bound; `WAITING` can be idle; `BLOCKED` needs holder/monitor; one snapshot never proves stuck duration.
3. **Consistent context across datasets:** exact JVM PID/start, Pod/container, native thread ID, backend 5-tuple, timezone, and clock sync.
4. **JVM pauses backed by logs:** GC/safepoint/JFR duration logs, never merely GC count or a post-incident thread dump.
5. **Network flow direction respected:** Java receiver `Recv-Q`/window differs from Java sender `Send-Q`/peer window; HTTP/2 flow control differs from TCP.
6. **Meaningful live testing:** identical client/URL/port/backend tracking request and response progress, comparing healthy vs. incident with limits on extrapolation stated.
7. **Operational safety:** never inflate memory/threads/buffers, turn on heavy profiling, or tweak GC flags purely to turn one chart green without assessing CPU, heap, throughput, latency, and downstreams.
8. **Security hygiene:** capture dumps/PCAPs/logs only within scope, redact PII/tokens, avoid huge heap dumps or unauthorized privileged debug Pods, and maintain rollback for any real change.

### 20.5. Key Takeaways

**Thread dumps, GC logs, and socket metrics never replace one another.** Thread dumps show **where Java threads were at snapshot moments**; GC/safepoint logs/JFR show **JVM stall intervals and scheduling/I/O events**; `ss` and PCAPs show **TCP receipt, ACKs, buffers, windows, and retransmissions**. Only by aligning exact 5-tuple, PID, request ID, and timestamps can you tell whether the app **failed to read**, read into userspace yet **failed to process**, or wrote a response that the **peer/network failed to accept**.

**Never jump to conclusions from a single indicator:** `SocketInputStream.read` may be a reader **awaiting the peer**; `EPoll.wait` can be an idle event loop; `Recv-Q=0` can accompany huge handler queues; TCP ACK never confirms app consumption; `RUNNABLE` never guarantees CPU execution; a brief GC pause does not explain every multi-second timeout; and HTTP/2 flow-control windows are not TCP windows.

A reliable workflow is: **lock client/proxy/backend/PID -> confirm failing TCP/TLS/HTTP stage -> monitor `Recv-Q`/`Send-Q` and TCP ACK/window -> read multi-point thread dumps with JFR/GC/safepoint/cgroup metrics -> locate socket reader/event loop/worker/lock/downstream -> test falsifiers with PCAP and request traces -> apply approved fix -> re-measure p95/p99, GC, queues, CPU/memory, and business health**. Without evidence on the exact flow and timestamp, **never bump timeouts, force GC, expand socket buffers, add threads, or change network settings by guesswork**.
