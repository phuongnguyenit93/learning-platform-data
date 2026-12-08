# Hung Requests Due to Thread Exhaustion, Locks, or Database Waits

A Java web service running on Apache Tomcat can sit at low CPU, keep its JVM process alive, and keep its HTTP port open, while users watch browser spinners, hit request timeouts, or receive HTTP 504 from a reverse proxy. Usually the fault is not a “dead” Connector, but **work inside requests unable to make progress**: exhausted worker threads, Java lock contention, scarce JDBC connections, SQL queries blocked by other transactions, or a downstream system lacking timeouts.

This lesson walks **from symptoms to evidence**, tracing requests across Tomcat and dependencies, separating thread exhaustion from lock contention and database waits, and choosing safe recovery actions. Never treat hung requests by blindly raising `maxThreads`, triggering restart loops, or killing database sessions at random: those actions obscure root causes, pile up more stuck work, and widen the outage.

This lesson belongs to the **Troubleshooting** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, supporting the goal of mastering Apache Tomcat architecture and operations as a Servlet container for Java web applications: HTTP Connectors, Servlet lifecycle, ThreadPools/Executors, classloaders and WARs, sessions/JNDI, TLS, logging, monitoring, performance, and production troubleshooting. Examples focus on Tomcat 10.1.x on Java 17/21 and the `jakarta.servlet.*` Servlet API; endpoints, PIDs, hostnames, and metrics are illustrative training data rather than any live system.

## 1. Learning Objectives

After this lesson, readers will be able to:

- Trace an HTTP request through proxies, Connectors/Executors, Servlets/Filters, JDBC pools, and the database.
- Distinguish **connection counts**, **busy threads**, **queued requests**, **JDBC pool waiters**, **lock contenders**, and **query/transaction waits**.
- Capture pre-restart evidence: timestamps, request IDs, HTTP metrics, JMX, JVM thread dumps, JDBC pool metrics, PostgreSQL wait events, and blockers.
- Read thread states `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING` without misinterpreting `RUNNABLE` as CPU usage.
- Separate Java monitor deadlocks from database lock waits and pool-exhaustion queueing.
- Configure timeouts at the right layers, bound concurrency, ensure resource cleanup, and apply backpressure.
- Safely reproduce scenarios in staging, formulate hypotheses, and verify fixes with load/fault tests.
- Follow an incident runbook to reduce user impact, preserve data correctness, and avoid hazardous production actions.

**The target outcome is not merely “requests stop hanging”:** you must pinpoint where requests stopped, why resources stayed held, wait durations, other impacted requests, and evidence proving the fix prevents recurrence.

## 2. Which Layers Does a Request Traverse?

~~~mermaid
flowchart LR
    C[HTTP client] --> P[Proxy / Ingress / LB]
    P --> CN[Tomcat HTTP Connector]
    CN --> EX[Executor / request worker]
    EX --> SF[Filters / Servlet / Spring]
    SF --> AC[Application locks / queues]
    SF --> CP[JDBC DataSource pool]
    CP --> DB[DB session / SQL / locks]
    SF --> DN[HTTP / RPC downstream]
    DB --> CP
    CP --> SF
    SF --> EX
    EX --> CN
    CN --> P
    P --> C
~~~

A synchronous request occupies a worker thread from the moment Tomcat dispatches it until the Servlet/Filter completes. If code executes a JDBC call and waits 30 seconds, that worker normally **cannot serve other requests while waiting**, even though JVM CPU barely moves. With asynchronous Servlets or virtual-thread executors, resource retention behaves differently; never assume every connection holds a platform thread.

### 2.1. States That Must Stay Separate

| Concept | Example | Do not infer |
|---|---|---|
| TCP connections | 8,000 keep-alive sockets | 8,000 active Servlet invocations |
| Busy HTTP workers | 200 threads processing tasks | 200 threads burning CPU |
| Pending executor work | 500 queued tasks | All reached a Servlet |
| Hikari active connections | 20 connections borrowed by app | All 20 actively executing SQL |
| Hikari pending threads | 100 callers waiting on pool | Database has 100 active queries |
| PostgreSQL active backend | SQL executing or waiting on an event | Database CPU is definitely high |
| PostgreSQL `idle in transaction` | Open transaction awaiting client | Session is harmless and holds no locks |
| HTTP 504 | Proxy timed out waiting on upstream | Tomcat itself returned 504 |

**Thread starvation** means zero capacity remains to process new work; **lock contention** means multiple tasks contend for ownership of one lock; **database waits** can mean waiting on the pool, connection/network, SQL execution, row locks, I/O, or blocking transactions. These phenomena often cascade sequentially.

### 2.2. Cascading Impact Diagram

~~~mermaid
flowchart TB
    A[Transaction holds row lock too long] --> B[DB queries wait on lock]
    B --> C[JDBC connections held long]
    C --> D[JDBC pool active=max, idle=0]
    D --> E[Servlet workers wait on getConnection]
    E --> F[Tomcat busy threads=max]
    F --> G[Request queue / HTTP timeouts]
    G --> H[Client retries amplify load]
    H --> D
~~~

The root trigger is **a database transaction/lock**, yet the visible symptom looks like “Tomcat is out of threads.” Raising `maxThreads` alone simply lets more callers pile up on the JDBC pool, lengthening queues and worsening memory and latency.

## 3. Signature Clues for Each Hang Type

| Observation | Common hypothesis | Further verification |
|---|---|---|
| Tomcat `currentThreadsBusy` near max | Worker saturation | Inspect thread dumps for stack locations; check active executor |
| Low JVM CPU, high busy threads | I/O, pool, or lock wait | Thread stacks, socket/DB waits |
| High JVM CPU, many `RUNNABLE` stacks | Hot loop, serialization, GC, compute | `top -H`, JFR CPU, GC logs |
| Thread dumps show many `BLOCKED` on one monitor | Java `synchronized` contention | Monitor holder thread, lock owner |
| Many `WAITING` in AQS/`ReentrantLock` | Java lock, condition, or pool | Owner, lock graph, call stacks |
| Many stacks at `HikariPool.getConnection` | JDBC pool starvation | Active/idle/pending; connection holders |
| JDBC pool active=max, low DB query count | Leaked, idle-in-tx, or slow holders | DB sessions, transaction boundaries |
| `pg_stat_activity` `wait_event_type=Lock` | PostgreSQL lock wait | `pg_blocking_pids`, blocker transaction |
| Long active DB queries, `wait=IO` | Slow I/O or query plan | Query plans, DB disk/IO metrics |
| Proxy 504 while Tomcat requests still run | Upstream deadline shorter than processing | Request ID traces and timeout ladder |
| Thread states normal yet clients hang | Network, proxy, client, or readiness | Hop-by-hop timings, authorized packet captures |

Never pick a root cause from a single stack line or a single point-in-time chart. **Capture multiple snapshots across a timeline**, because bottlenecks cascade from DB lock → JDBC queue → Tomcat worker saturation in seconds.

## 4. Investigation Workflow in the First Minutes

During an incident, the priority is **reducing impact without erasing evidence**.

### 4.1. Define Scope

Ask and record in the incident log:

- When did it start (timestamp + timezone), and did any deploy, restart, config edit, or DB migration precede it?
- Is it one endpoint, one tenant, one node, one availability zone, or service-wide?
- Are users seeing client timeouts, proxy 499/502/503/504, or app-returned 5xx?
- Did RPS, retries, HTTP connections, JDBC pools, slow queries, or database locks spike?
- Do new and old release nodes show identical symptoms?

Record explicit timestamps to synchronize Tomcat, proxy, DB, and trace logs. Clock skew or mixed timezones can match a request to the wrong SQL session.

### 4.2. Avoid Actions That Destroy Evidence

Before restarting or killing processes, quickly capture:

- Dashboards: RPS, p95/p99, 5xx/timeouts, busy threads, queues, pool saturation.
- 2–3 closely spaced JVM thread dumps with proper data protection.
- Waiting queries/transactions and blocker relationships in the DB.
- Tomcat/JVM/DB versions, `MainPID`, and deploy/config revisions.
- 1–3 representative request IDs or traces showing the critical path.

In severe outages, restoring availability comes first; if immediate rollback or draining is required, grab whatever lightweight evidence poses no extra load, then mitigate per runbook. Never wait for multi-GB heap dumps while production collapses.

### 4.3. Protecting Sensitive Investigation Data

Thread dumps, SQL text, HTTP headers, heap dumps, and JFR files can expose usernames, tokens, JWTs, cookies, or transaction data. Capture only on authorized hosts with tight reader ACLs and retention limits. Never put raw `JSESSIONID`, JDBC passwords, `Authorization` headers, or user data into public tickets.

### 4.4. Pick a Representative Request

Example:

~~~text
Request ID:          r-incident-0042
Endpoint:            POST /inventory/api/reservations
Proxy receive:       14:05:00.000
Tomcat received:     14:05:00.012
Entered DB call:     14:05:00.040
Proxy timeout:       14:05:30.000
Tomcat still active: 14:05:30.100
DB wait:             transaction lock
~~~

This is illustrative data. Every milestone must come from trace/log/metric evidence or be explicitly marked as inferred. Without distributed tracing, proxy/app request IDs and DB `application_name` help correlate hops; never put secrets into `application_name`.

## 5. Where Timeouts Live and What They Mean

End-to-end requests face multiple deadlines, **with no single global timeout**:

~~~text
Client total deadline
  -> proxy connect/read/write timeout
     -> Tomcat socket/connect/read/async timeout
        -> application deadline
           -> pool acquisition timeout
              -> JDBC connection/socket/query timeout
                 -> DB statement_timeout / lock_timeout
~~~

Suppose client timeout is 20s, proxy is 30s, and SQL waits 90s: the client gives up, yet the Tomcat thread can hold the connection and DB work far longer if cancellation is missing. This spawns “zombie work” that exhausts threads and pools under retries.

### 5.1. Never Equate Distinct Timeouts

| Timeout | Typical effect | Does not automatically handle |
|---|---|---|
| TCP connect timeout | Caps connection establishment | Slow queries after connection succeeds |
| Tomcat `connectionTimeout` | Connector network request-data wait per version/config | Total Servlet execution duration |
| Tomcat `asyncTimeout` | Default timeout for async Servlets | Synchronous requests |
| Proxy upstream read timeout | Waiting for backend response bytes | Underlying DB query still running inside |
| Hikari `connectionTimeout` | Waiting to borrow a connection from pool | Queries running once borrowed |
| JDBC driver `socketTimeout` | Driver-level network read/write | App locks or internal DB locks unless canceled |
| Statement / query timeout | Caps SQL execution/cancellation per driver/DB | Remaining HTTP request work |
| PostgreSQL `lock_timeout` | Caps time waiting to acquire a DB lock | Slow CPU/I/O queries not waiting on locks |
| PostgreSQL `statement_timeout` | Caps single statement duration | Entire multi-statement transaction duration |

Exact attribute names, units, and interruption semantics vary across Tomcat, JDBC driver, and DB versions. Check documentation for your **exact version** and test failure paths. An outer timeout **does not automatically abort** work at inner layers.

### 5.2. Separating Expired Deadlines from Load Rejection

- Proxy 504 typically means the upstream did not respond within the configured deadline.
- HTTP 503 can come from a load balancer with zero ready backends, app overload, or filters/circuit breakers.
- Nginx status 499 (non-standard) usually means the client closed the connection early.
- Java `SocketTimeoutException` can arise from HTTP or JDBC drivers—read the stack trace.
- PostgreSQL `SQLSTATE 57014` normally reflects query cancellation, such as `statement_timeout` or explicit cancel; inspect the specific message/cause.

Never blame Tomcat solely because dashboards show 504; follow request IDs from proxy through Servlet and DB.

## 6. Exhausting Tomcat Worker Threads: Locate the Right Executor

### 6.1. NIO Connectors Still Occupy Threads During Synchronous Servlets

Tomcat NIO/NIO2 handles network socket readiness and keep-alive waits non-blockingly. Nevertheless, **an executing synchronous Servlet request holds a worker thread** throughout most of its processing. If the Servlet performs blocking JDBC or HTTP calls, the worker remains tied up waiting.

Concepts to separate:

- **`maxThreads`:** cap on request-processing platform threads managed by the Connector **when using its internal pool**.
- **`maxConnections`:** cap on simultaneous accepted/managed connections per implementation, not concurrent executing Servlets.
- **`acceptCount`:** OS socket accept backlog when connection limits are hit; the kernel may enforce a different effective cap.
- **`connectionTimeout`:** Connector network I/O timeout, not a total Servlet execution deadline.
- **`keepAliveTimeout`:** idle wait for the next HTTP request on a persistent socket, not SQL execution time.

Per Tomcat 10.1 HTTP Connector docs, internal pool `maxThreads` typically defaults to 200. **If the Connector references a shared Executor, `maxThreads` on the Connector is ignored**, and JMX may report `-1` to signal it has no effect. Never raise `maxThreads` on the Connector when the active thread pool lives in a separate `<Executor>`.

### 6.2. Connector with an Internal Thread Pool

~~~xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           address="127.0.0.1"
           maxThreads="200"
           maxConnections="8192"
           acceptCount="100"
           connectionTimeout="20000" />
~~~

Placed inside `<Service>` in `server.xml` with illustrative numbers. A 200-thread cap allows 200 synchronous requests in flight concurrently; it **never** guarantees 200 requests/s or 200 active CPU cores.

### 6.3. Connector Using a Shared Executor

~~~xml
<Service name="Catalina">
    <Executor name="inventoryExecutor"
              namePrefix="inventory-http-"
              maxThreads="240"
              minSpareThreads="24"
              maxQueueSize="500" />

    <Connector port="8080"
               protocol="HTTP/1.1"
               executor="inventoryExecutor"
               maxConnections="8192"
               acceptCount="100" />
    <!-- Actual Engine/Host/Context elements also sit inside Service. -->
</Service>
~~~

This is a **component structure illustration**, not a complete production `server.xml`. With a named Executor, inspect the exact `className`, queue, `maxThreads`, and which Connectors reference it. In `StandardThreadExecutor`, `maxQueueSize` caps **runnable tasks queued in the executor**, distinct from kernel `acceptCount` or JDBC pending queues. Overly large queues let latency explode before overload surfaces; overly small queues trigger rejections on bursts. Benchmark against SLOs and implementation rather than copying `500`.

### 6.4. Shared Executors Change Blast Radius

If multiple Connectors or web apps share one Executor, one app holding workers indefinitely starves sibling Contexts. Even on a single Connector, worker threads serve all webapps under that Host/Engine without per-WAR worker quotas by default.

When `/health` times out alongside a stuck business endpoint, health checks may rely on the same saturated worker pool. **Even a lightweight readiness endpoint fails to execute when every worker thread is busy**; thus liveness checks relying solely on HTTP endpoints can trigger restart storms under starvation.

### 6.5. HTTP/2 and Async Servlets

HTTP/2 multiplexing packs more streams onto fewer TCP connections without removing CPU, worker, or downstream pool caps. Servlet 3+ async releases the request worker via `startAsync()`, yet async work often runs on another Executor or makes blocking calls—timeouts and cleanup remain mandatory.

With Tomcat 10.1 on Java 21+, `StandardVirtualThreadExecutor` runs tasks on virtual threads. It carries its own constraints and bottlenecks and never makes JDBC/DB pools infinite. Always record **which Executor type is active** when sizing capacity rather than applying platform-thread assumptions universally.

## 7. Observing Tomcat via JMX and HTTP Metrics

### 7.1. Key MBeans

Tomcat exposes MBeans for `ThreadPool`, `GlobalRequestProcessor`, and other components, though **exact ObjectNames and attributes vary by Connector protocol, domain, version, and exporter**. Common examples:

~~~text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
~~~

On instances using a shared Executor, inspect metrics on both the Executor and Connector rather than misreading an ignored `-1` or `0` on Connector `maxThreads`. Access MBeans through secured JConsole or JMX exporters; never expose unauthenticated/unencrypted remote JMX to the Internet.

### 7.2. Signal Groups

| Group | What to measure | Analysis |
|---|---|---|
| Busy workers | `currentThreadsBusy` or executor active threads | How many request tasks hold workers |
| Worker capacity | `currentThreadCount`/`maxThreads` or max active | How close to saturation |
| Task queue | Queue depth / rejected tasks (if exported) | Whether backpressure or rejection occurs |
| Connector connections | Open connections / limit per protocol | Socket pressure vs. worker pressure |
| Request processor | `requestCount`, `errorCount`, `processingTime` | Throughput, errors, cumulative processing |
| Application | In-flight requests per endpoint, duration histograms | Which endpoint is bottlenecked |
| JDBC | Active, idle, pending, acquisition duration | Pool starvation and latency |
| JVM | CPU, GC pauses, post-GC heap, native threads | CPU-bound vs. waiting / resources |

**Every metric requires clear semantics.** Rising `requestCount` does not mean requests succeeded; cumulative `processingTime` cannot substitute for p99 histograms; open sockets do not equal active Servlet invocations. If an exporter omits queue depth, never infer queue = 0 from an empty graph.

### 7.3. Build a Timeline Instead of One Snapshot

~~~text
14:00 request latency p99 jumps from 300ms to 5s
14:01 JDBC active hits 20/20, idle drops to 0
14:02 JDBC pending climbs 0 -> 150
14:03 Tomcat busy workers climb 80 -> 200
14:04 proxy 504s appear; client retries push RPS up
~~~

These numbers are illustrative. The sequence suggests pool/DB contention driving Tomcat saturation, yet you must inspect thread dumps and DB sessions to learn **why those 20 connections stayed held**. If the DB sits idle while apps hold connections waiting on outbound HTTP calls, the root cause lies outside the database.

### 7.4. Healthy Baselines to Record Ahead of Time

Document before incidents: which Executor each Connector uses; `maxThreads` and queue policy; route p50/p95/p99; JDBC `maximumPoolSize`; median/peak borrow duration; SQL latency; DB `max_connections` and lock waits; CPU and thread counts. Without baselines, “busy=70” might be mistaken for a fault during normal peak traffic.

## 8. Taking Thread Dumps Safely During Hangs

### 8.1. Pick the Right JVM PID

On systemd Linux:

~~~bash
systemctl status tomcat-inventory.service --no-pager
systemctl show tomcat-inventory.service -p MainPID -p SubState
ps -eo pid,ppid,user,comm,args | grep '[j]ava'
~~~

Confirm the PID genuinely belongs to the affected Tomcat instance; hosts often run multiple JVMs. Inside containers, host PIDs differ from container-namespace PIDs; run tools inside the proper namespace/container. Never signal arbitrary `java` processes.

### 8.2. `jcmd Thread.print`

With a compatible JDK and matching user/group permissions:

~~~bash
# Replace 12345 with the verified JVM PID; never use example PIDs on live hosts.
sudo -u tomcat jcmd 12345 Thread.print -l > /secure/incident/thread-01.txt
~~~

`/secure/incident` represents an operator-managed restricted directory; thread dumps can hold sensitive data. Ensure shell redirection permissions match: if `sudo` elevates only `jcmd` while your current shell cannot write the output file, redirection fails. Design file ownership beforehand, or run inside a secured subshell / approved collector.

Check options before running:

~~~bash
jcmd 12345 help Thread.print
~~~

Diagnostic command flags vary across JDK versions. Dynamic attach may be disabled or blocked by container isolation, JVM flags, security policies, or user mismatches. **Never** treat an attach failure as proof the process is dead.

### 8.3. Capture Multiple Snapshots

Lightweight pattern:

~~~text
Thread dump A at T0
Thread dump B at T0 + 5s
Thread dump C at T0 + 10s
~~~

Intervals are illustrative. Adjust frequency to SLA/impact; never dump hundreds of nodes every few milliseconds. Compare identical thread names/IDs and stack signatures: a thread parked at the exact same JDBC read across all three dumps is far more likely stuck than a stack appearing once.

### 8.4. Signal Fallback

On many HotSpot JVMs, sending `SIGQUIT` (`kill -3 <PID>` on Unix) prints a thread dump to standard error/logs. This is a **diagnostic action**, unlike `SIGTERM` or `SIGKILL`, though you must verify launcher/logging redirection to know where output goes (journald for systemd foreground, `catalina.out` for `catalina.sh start`).

Never send signals blindly to unverified PIDs or across production clusters without authorization. Where policies forbid signals, rely on JMX, JFR, or approved diagnostic tooling.

### 8.5. JFR and Complementary Tools

Java Flight Recorder captures Java monitor blocked events, thread parking, socket reads, CPU execution samples, allocations, and supported JDBC/app events. Start short recordings with bounded settings and protect `.jfr` files. Never assume **JFR automatically records SQL text, DB blockers, or all virtual threads**; available events depend on JDK version, config, and instrumentation.

Thread dumps give snapshots while JFR and traces capture behavior over time. Combining both prevents misreading a single transient snapshot.

### 8.6. Using `top -H` and `ps -L` When Suspecting CPU

~~~bash
top -H -p 12345
ps -L -p 12345 -o pid,tid,stat,pcpu,comm
~~~

This identifies CPU-burning Linux threads. Convert decimal TIDs to hex `nid` to match thread dump entries using your JDK's OS thread mapping rather than guessing from thread names. With virtual threads, 1:1 OS-thread mappings **do not exist**, so OS tools reveal only carrier/platform threads.

## 9. Reading Thread States Without Misinterpreting Them

### 9.1. Core States

| Java `Thread.State` | General meaning | Example stacks |
|---|---|---|
| `RUNNABLE` | Considered runnable/executing by the JVM; may be in native I/O | `socketRead0`, DB driver read, CPU code |
| `BLOCKED` | Waiting to enter a `synchronized` monitor | `waiting to lock <object>` |
| `WAITING` | Waiting indefinitely at the Java level | `Object.wait`, `LockSupport.park`, `Future.get` |
| `TIMED_WAITING` | Waiting with a timeout | `sleep`, `parkNanos`, timed waits |
| `NEW` / `TERMINATED` | Not yet started or finished | Not an active HTTP worker |

**`RUNNABLE` does not mean CPU-bound.** A platform thread blocked in native socket `read0` shows `RUNNABLE` while consuming near-zero CPU. Conversely, an executor worker `WAITING` in a task queue is healthy and idle—not a hung request.

### 9.2. Stack Signature: JDBC Acquisition Wait

~~~text
"http-nio-8080-exec-87" WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.park(...)
    at com.zaxxer.hikari.pool.HikariPool.getConnection(...)
    at com.zaxxer.hikari.HikariDataSource.getConnection(...)
    at com.example.inventory.OrderRepository.save(...)
    at com.example.inventory.OrderServlet.doPost(...)
~~~

This is an **abbreviated conceptual stack**, not verbatim JDK output. Multiple request threads parked at `getConnection` indicate pool queueing. The underlying cause may still be DB transaction locks, slow SQL, connection leaks, or downstream calls holding connections; check pool metrics and DB evidence.

### 9.3. Stack Signature: Java `synchronized` Monitor

~~~text
"http-nio-8080-exec-12" BLOCKED (on object monitor)
    at com.example.inventory.InventoryCache.get(...)
    - waiting to lock <0x...> (a java.lang.Object)

"http-nio-8080-exec-03" RUNNABLE
    at com.example.inventory.InventoryCache.refresh(...)
    - locked <0x...> (a java.lang.Object)
    at com.example.inventory.InventoryServlet.doGet(...)
~~~

Hex `0x...` IDs are illustrative. Match monitor IDs to find the **owner**: the thread showing `- locked <0x...>` holds the monitor others wait on. Note that stack dumps do not always identify lock owners in every case—especially for `java.util.concurrent` locks or virtual threads—so supplement with JFR/traces or explicit lock info.

### 9.4. Stack Signature: Downstream Socket Read

~~~text
"http-nio-8080-exec-35" RUNNABLE
    at sun.nio.ch.SocketDispatcher.read0(Native Method)
    at java.net.SocketInputStream.read(...)
    at org.postgresql.core.VisibleBufferedInputStream.readMore(...)
    at org.postgresql.core.PGStream.receiveChar(...)
    at com.example.inventory.InventoryRepository.find(...)
~~~

Exact class/method names vary by JDK and JDBC driver. A thread inside PostgreSQL driver reads may be awaiting query results, network packets, or DB locks; cross-check `pg_stat_activity`, backend PID, `wait_event`, and network metrics.

### 9.5. Do Not Call `BLOCKED` a Deadlock

Threads waiting on a `synchronized` monitor **may simply reflect heavy contention** or one thread holding the lock too long; a deadlock requires a cyclic wait where zero threads can progress. `ThreadMXBean` deadlock detection catches monitor and ownable-synchronizer cycles, yet misses distributed, database, or external I/O cycles.

### 9.6. Pool Threads `WAITING` in `getTask` Are Normal

~~~text
"http-nio-8080-exec-19" WAITING (parking)
    at java.util.concurrent.ThreadPoolExecutor.getTask(...)
~~~

This is an idle worker awaiting work, **not a hung request**. A dump showing 200 threads `WAITING` in `getTask` while client latency climbs points to requests stalling upstream of workers—in the proxy, accept queue, or a different Executor.

## 10. Java Lock Contention: Who Holds the Lock?

### 10.1. Waiting on a `synchronized` Monitor

A Servlet or singleton service may guard a cache or shared object with `synchronized`:

~~~java
public final class InventoryCache {
    private final Object refreshMonitor = new Object();

    public InventorySnapshot refresh() {
        synchronized (refreshMonitor) {
            // Read / compute data and update cache.
            return recomputeSnapshot();
        }
    }

    private InventorySnapshot recomputeSnapshot() {
        throw new UnsupportedOperationException("Illustrative example");
    }
}
~~~

This snippet is illustrative, not runnable production code. If `recomputeSnapshot` calls a DB, HTTP API, or slow computation inside `synchronized`, every concurrent caller wanting a refresh queues behind it. Coarse locks can stall an **entire Executor behind a single monitor**.

### 10.2. Identifying Owners and Contenders Properly

In thread dumps:

1. Group threads blocked at the same stack site and monitor ID.
2. Identify the thread **holding** the monitor (`- locked <ID>`) via JVM tooling.
3. Read the holder's stack: CPU loop, JDBC read, outbound HTTP, or nested lock?
4. Compare consecutive snapshots to check whether the holder moves.
5. Correlate endpoints and request IDs to measure blast radius.

Never label `synchronized` a bug merely because `BLOCKED` threads appear. Short locks with healthy throughput are fine; what matters is hold duration, contender count, and whether the holder progresses.

### 10.3. `ReentrantLock`, `Semaphore`, and `Condition`

`java.util.concurrent.locks` primitives build on `AbstractQueuedSynchronizer` and `LockSupport`. Waiting threads show `WAITING` or `TIMED_WAITING` at `park`, **not `BLOCKED`**, when awaiting `ReentrantLock.lock()` or `Semaphore.acquire()`. `tryLock(timeout)` adds a deadline and shows `TIMED_WAITING`.

Read the call stack above `LockSupport.park` rather than stopping at `WAITING`. The exact same `park` call can represent an idle executor worker, a JDBC pool waiter, or real lock contention.

### 10.4. Never Hold Locks Across External I/O

Hang-prone design:

~~~text
lock(cache)
  -> SELECT database
  -> call payment API
  -> serialize large object graph
unlock(cache)
~~~

The fix typically separates slow blocking I/O from short critical sections, uses immutable snapshots or optimistic versioning, and shrinks lock scope. Still, **never remove synchronization blindly** if it guards correctness invariants; redesign concurrency guarantees and write concurrent tests.

### 10.5. `synchronized` on `HttpSession`

Some apps synchronize on the session object to serialize concurrent tabs for one user. A single slow request then blocks every subsequent request carrying that session cookie. Furthermore, `synchronized(session)` never acts as a cluster-wide lock across multiple Tomcat nodes, since each JVM holds a separate object instance.

For business-critical state, use DB transactions/versions, unique constraints, idempotency keys, or optimistic locking instead of per-node Java monitors.

## 11. Java Deadlocks: Cycles vs. Contention

### 11.1. Classic Two-Lock Cycle

~~~text
Thread A: holds inventory -> waits for order
Thread B: holds order     -> waits for inventory
                         ↓
                   Cycle A ↔ B
~~~

Without timeouts, interrupts, or intervention, neither thread ever progresses. Subsequent threads needing either lock pile up until Tomcat busy threads hit max—even though the cycle itself involves only two threads.

### 11.2. Signature in Thread Dumps

HotSpot thread dumps can print:

~~~text
Found one Java-level deadlock:
...
~~~

Not every deadlock appears in that section: e.g., a thread waiting on a network response whose remote handler depends back on the caller is invisible to JVM lock graphs. JVM deadlock detection covers tracked object monitors and ownable synchronizers.

### 11.3. `ThreadMXBean`

Java's `ThreadMXBean.findDeadlockedThreads()` (where supported by the JVM) returns IDs of threads caught in monitor or ownable-synchronizer cycles. Use it only in authorized diagnostics, not as a continuous polling substitute for tracing.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads = ManagementFactory.getThreadMXBean();
long[] deadlocked = threads.findDeadlockedThreads();
boolean detected = deadlocked != null && deadlocked.length > 0;
~~~

This illustrates the API call; **it does not fix deadlocks**. Receiving `null` does not rule out PostgreSQL deadlocks, distributed cycles, or unbounded custom waits.

### 11.4. Invariant-Driven Fixes

- Enforce a **strict global lock order**: always acquire `inventory` before `order` (or vice versa).
- Minimize nested locks and lock hold times.
- Use `tryLock` with timeouts and rollback where domain logic permits.
- Never invoke external callbacks while holding locks that invert ordering.
- Use DB transactions and optimistic locking for cross-request/cross-node business state.
- Add repeated concurrency tests and measure contention in staging.

Moving from Java locks to DB locks requires checking DB lock ordering and isolation too; deadlocks do not vanish if moved down a layer.

### 11.5. PostgreSQL Deadlocks Differ from Java Deadlocks

PostgreSQL's lock manager detects lock cycles and aborts one transaction with `SQLSTATE 40P01`. Java monitor deadlocks are not automatically broken by Tomcat. Upon `SQLSTATE 40P01`, conditionally retry the **entire transaction** with backoff and idempotency—never retry one statement mid-aborted transaction.

## 12. JDBC Connection Pool Starvation

### 12.1. Pools Are Finite Resources

Suppose:

~~~text
Hikari maximumPoolSize = 20
activeConnections     = 20
idleConnections       = 0
threadsAwaitingConnection = 140
Tomcat busyWorkers     = 180 / 200
~~~

Numbers are illustrative. When HikariCP has zero idle connections at `maximumPoolSize`, `getConnection()` blocks up to `connectionTimeout` before throwing `SQLException`. **Waiting for a connection differs from waiting for a SQL query**: pool waiters have not even obtained a JDBC Connection yet, so their queries have not hit the DB.

### 12.2. Three Common Reasons Pool `active=max`

1. **Slow holders:** long queries/transactions or DB locks prevent connections from returning.
2. **Connection leaks:** application code forgets to close `Connection`/`Statement`/`ResultSet` or leaks across async boundaries.
3. **Pool sizing mismatch:** concurrency and hold times exceed pool/DB capacity even with normal queries.

Also watch for **downstream calls inside transactions**: a connection stays checked out while the thread waits 15s on an external HTTP API; the DB session sits `idle in transaction` rather than running SQL. Hence `active=20` never guarantees 20 queries are burning DB CPU.

### 12.3. Hikari Metrics

Exact names vary by Micrometer/exporter, yet watch these logical signals:

| Logical metric | Meaning |
|---|---|
| `active` | Connections currently borrowed |
| `idle` | Free connections |
| `total` | Total open pool connections |
| `pending` | Callers waiting to borrow |
| `acquisition duration` | Time spent obtaining a `Connection` |
| `usage/borrow duration` | Time a `Connection` stays checked out |
| `timeout count` | Failures exceeding `connectionTimeout` |

Compare borrow duration p95/p99 against DB query latency: high hold times paired with tiny SQL durations point straight to work happening inside the transaction outside SQL.

### 12.4. Connection Leaks and `try-with-resources`

Leak-prone code:

~~~java
Connection connection = dataSource.getConnection();
PreparedStatement ps = connection.prepareStatement(sql);
ResultSet rs = ps.executeQuery();
// An exception here skips close() without try-with-resources/finally.
~~~

Safer pattern:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(sql);
     ResultSet rows = statement.executeQuery()) {

    while (rows.next()) {
        consumeRow(rows);
    }
}
~~~

This snippet assumes `sql`, `dataSource`, and `consumeRow` exist in the app; it demonstrates cleanup rather than a standalone program. With Spring/JPA/Hibernate or JTA, the framework/transaction manager often owns connections; **never manually close a connection managed by an active transaction manager** if forbidden by contract. Clear ownership and timely release are what prevent leaks.

### 12.5. Leak Detection Thresholds Are Only Signals

HikariCP's `leakDetectionThreshold` logs a warning whenever a connection stays checked out past the threshold. **A warning does not prove a leak:** legitimate slow report queries trigger it too. Enable it at sensible thresholds in staging or authorized incident windows while watching overhead; overly tight thresholds flood logs.

### 12.6. Is Raising `maximumPoolSize` Dangerous?

Yes. On an overloaded DB, raising pool size from 20 to 100 increases lock contention, concurrent I/O, and context switching, degrading overall latency. Where DB `max_connections` is shared across services, inflating one pool starves sibling services.

Proper process: measure **DB CPU, I/O, lock waits, connection limits**, pool acquisition times, query hold times, and request rates. Raise pool size only when DB headroom exists and load tests prove gains. **Shortening connection hold times** almost always helps more than enlarging pools.

### 12.7. Pool `connectionTimeout` Is Not a Query Timeout

~~~text
maximumPoolSize=20
connectionTimeout=2000 ms
~~~

This only caps waiting to borrow a connection from Hikari around 2 seconds. Once acquired, queries can run indefinitely unless bounded by JDBC/statement/database timeouts. Never set `connectionTimeout=2s` assuming every HTTP call will finish in 2 seconds.

## 13. Transaction Boundaries and Overly Long Connection Holds

### 13.1. Anti-Pattern: Calling Downstream HTTP Inside a DB Transaction

~~~text
POST /checkout
  -> BEGIN transaction
  -> SELECT ... FOR UPDATE
  -> call payment provider (20 seconds)
  -> UPDATE inventory
  -> COMMIT
~~~

During those 20 seconds waiting on the payment provider, the transaction holds row locks and a JDBC connection, blocking sibling checkouts. Under timeouts and retries, duplicate sessions/connections pile up and risk duplicate payments unless idempotency exists.

### 13.2. Safer Design Principles

- Define the smallest transaction boundary protecting data invariants.
- Keep slow network I/O outside DB transactions whenever architecture permits.
- Use idempotency keys, state machines, and outbox/inbox patterns for multi-system workflows.
- Set independent deadlines for outbound HTTP calls and DB queries.
- Never hold connections across CPU-heavy serialization, file uploads, or long polling.
- Ensure rollbacks/cancellations close resources and restore clean transaction state.

Never blindly “commit early” before charging payments without designing state invariants: splitting transactions improperly risks overselling or duplicate business actions. Model consistency carefully and validate with concurrent tests.

### 13.3. Spring `@Transactional` and Self-Invocation

With Spring proxies, `@Transactional` normally applies through proxy boundaries; self-invocation inside the same bean bypasses the proxy and alters expected transaction scopes. Moreover, `REQUIRES_NEW` propagation borrows a second connection while keeping the outer connection open, demanding pool headroom and risking pool deadlock under high concurrency.

Verify active transaction managers, propagation, isolation, timeouts, flush timing, and connection release modes. Never assume a method returning immediately frees its connection if an enclosing transaction remains open.

### 13.4. Open Session in View and Lazy Loading

In ORM/JPA stacks, Open Session in View keeps persistence contexts alive until view rendering, letting lazy loading fire SQL during JSON serialization or template rendering—unexpectedly triggering DB work late in the request. An open persistence session does not always hold a physical JDBC connection the entire time (depending on framework/release mode), so trace actual borrow/return events.

Fetch intentionally, set clear query plans, and keep transaction scopes explicit instead of triggering surprise queries during response serialization.

## 14. PostgreSQL: Separating Slow Queries from Blocked Queries

### 14.1. Reading `pg_stat_activity` with Authorized Privileges

On PostgreSQL using an authorized monitoring role, run a **read-only** query:

~~~sql
SELECT pid,
       usename,
       application_name,
       state,
       wait_event_type,
       wait_event,
       now() - query_start AS query_age,
       now() - xact_start AS transaction_age,
       pg_blocking_pids(pid) AS blocking_pids,
       left(query, 160) AS query_excerpt
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY query_age DESC NULLS LAST;
~~~

This is a staging/incident diagnostic query, not something to poll every second on production. **`query_excerpt` can expose PII or SQL literals**, so restrict access, never post in public reports, and omit the `query` column when security policy forbids it. PostgreSQL restricts visibility by role; insufficient privileges hide peer session details.

### 14.2. What Each Column Tells You

| Column | Meaning | Easy to misread |
|---|---|---|
| `pid` | PostgreSQL backend process ID | Not the JVM PID |
| `state` | `active`, `idle`, `idle in transaction`, etc. | `active` is not always burning CPU |
| `wait_event_type` | Wait class: `Lock`, `IO`, `Client`, etc. | `NULL` does not prove a query is fast |
| `wait_event` | Specific event (varies by version) | One snapshot does not show the full timeline |
| `query_start` | Start of current or last query | On `idle` sessions, shows the prior query |
| `xact_start` | Start of current transaction | `NULL` if outside an explicit transaction |
| `pg_blocking_pids(pid)` | Backend PIDs blocking lock acquisition | Not a list of every related query |
| `application_name` | Client-supplied app label | Only useful if explicitly set and verified |

With `state='idle in transaction'`, the backend sits waiting on the app **while holding open transaction snapshots and locks**. This is one of the deadliest blocker patterns—for example, a request or background job opened a transaction and then stalled on an HTTP downstream call.

### 14.3. Never Filter Only `state = 'active'`

Looking solely at long-running `active` queries misses **`idle in transaction`** sessions holding locks and blocking everyone else. Always inspect `query_age`, `xact_start`, `wait_event_type`, and blockers together. A transaction open for 30 minutes may have run its last quick SQL 29 minutes ago and sat idle since.

### 14.4. `pg_blocking_pids` Beats Error-Prone Manual `pg_locks` Joins

PostgreSQL provides `pg_blocking_pids()` to list backend PIDs blocking a waiting session. Hand-rolled `pg_locks` joins by `locktype`/`relation`/`mode` often miss `transactionid` locks, fast-path locks, or wait-queue ordering. Use `pg_blocking_pids()` first for fast triage; dive into `pg_locks` only when deeper lock mechanics require it.

### 14.5. Distinguishing Causes Inside the Database

| DB observation | Hypothesis | Next step |
|---|---|---|
| `active` + `Lock` wait | Blocked by another transaction | `pg_blocking_pids`, blocker `xact_age` |
| `active` + `IO` wait | Waiting on disk/storage read/write | Storage latency, query execution plan |
| `active`, `wait_event` NULL, high CPU | CPU-bound query | `EXPLAIN` / `pg_stat_statements` in right environment |
| Long `idle in transaction` | App holding transaction open | Trace connection holder and transaction code |
| Many `idle` sessions | Normal pool keep-alive or over-provisioned pools | Pool metrics, DB connection budget |
| Session count near `max_connections` | Too many pools/callers | Per-service max pool caps, DB limits |
| JDBC network timeout while DB query vanishes | Network partition, timeout, or cancel | Socket metrics, query IDs, retry policy |

Wait event names and semantics evolve across PostgreSQL releases; verify against docs for your exact version.

## 15. Finding Blockers and Handling Database Lock Waits

### 15.1. Querying Waiter → Blocker Relationships

~~~sql
SELECT waiting.pid AS waiter_pid,
       waiting.application_name AS waiter_app,
       waiting.state AS waiter_state,
       waiting.wait_event_type AS waiter_wait_type,
       blockers.blocker_pid,
       blocking.state AS blocker_state,
       blocking.application_name AS blocker_app,
       now() - blocking.xact_start AS blocker_transaction_age
FROM pg_stat_activity AS waiting
CROSS JOIN LATERAL unnest(
    pg_blocking_pids(waiting.pid)
) AS blockers(blocker_pid)
LEFT JOIN pg_stat_activity AS blocking
    ON blocking.pid = blockers.blocker_pid
WHERE waiting.datname = current_database()
ORDER BY blocker_transaction_age DESC NULLS LAST;
~~~

This read-only query identifies **who is waiting** and **which blocker holds a long transaction**. A session can have multiple blockers, and a blocker may itself wait on another session, forming a blocker chain. Prepared transactions or parallel workers add nuances covered in PostgreSQL docs—never assume every lock wait involves just one thread.

### 15.2. Linking a Java Request to Its Exact DB Session

Instrument applications to record:

- Compact request/trace ID (never session tokens).
- DataSource pool name and `application_name`.
- PostgreSQL backend PID if exposed by the driver, or via `SELECT pg_backend_pid()` on the **exact active connection** during debug.
- Transaction start/end timestamps and logical SQL operation identifiers.
- JDBC acquire, borrow, and execution durations.

Never run `SELECT pg_backend_pid()` on an arbitrary connection and map it to another HTTP request. Pooled connections get reused across requests, so a backend PID maps only to the **current checkout**.

### 15.3. Never Run `pg_terminate_backend` Impulsively

A lock-holding transaction might belong to a critical payment, inventory update, or migration; killing it triggers a massive rollback, breaks in-flight business work, and sparks retry/lock storms. If intervention is unavoidable:

1. Identify the owner/app, blocker PID, and transactional side effects.
2. Check whether timeouts/cancellations exist or the owner can safely commit/roll back.
3. Obtain DBA and application owner approval per incident protocol.
4. Pick the least disruptive action per DB runbook.
5. Watch whether queues drain, pool connections recover, and HTTP p99 drops.

PostgreSQL distinguishes `pg_cancel_backend` (cancels active query) from `pg_terminate_backend` (kills session); they are **not equivalent** and neither is a first-resort reflex. Never run mass session-kill scripts based solely on `state` or `query_age`.

### 15.4. `lock_timeout` and `statement_timeout`

Test transaction-scoped policy example in PostgreSQL:

~~~sql
BEGIN;
SET LOCAL lock_timeout = '1s';
SET LOCAL statement_timeout = '5s';
-- Actual parameterized SELECT/UPDATE/INSERT statements.
COMMIT;
~~~

`SET LOCAL` scopes to the current transaction; statement cancellation does not instantly force the Java HTTP request to return unless JDBC/framework catches the exception, rolls back, and produces a valid error response. Never set `lock_timeout` greater than or equal to `statement_timeout` expecting clear lock-wait diagnostics—`statement_timeout` will fire first and mask the lock wait.

### 15.5. `idle_in_transaction_session_timeout`

PostgreSQL provides a timeout that terminates sessions sitting idle inside open transactions. Treat it as a **safety guardrail against forgotten transactions**, not a substitute for proper application cleanup. Test impacts on frameworks, batch jobs, and connection pools: server-closed sockets cause exceptions that pools must evict cleanly.

### 15.6. Database Deadlocks

When two transactions lock rows in opposite order, PostgreSQL detects the deadlock and aborts one transaction. This differs from an acyclic **long lock wait**: the DB cannot guess how long your app wants to wait unless `lock_timeout` is set.

Retry transient concurrency errors only when the transaction is idempotent, retry-safe, and bounded by deadlines. Never endlessly retry timed-out client requests and spawn duplicate transactions.

## 16. Slow SQL: Not Every Database Wait Is a Lock

### 16.1. Common Non-Lock Causes

- Full table scans, missing indexes, or stale planner statistics.
- ORM N+1 query cascades from lazy loading.
- Disk latency, WAL/checkpoint pressure, or storage saturation.
- Slow connection setup, TLS handshakes, DNS, or network hops.
- Undersized sort/hash memory spilling temporary files to disk.
- Saturated DB CPU or internal DB contention.
- Vacuum/autovacuum interference, maintenance tasks, and long-running transactions inflating bloat.

**A Java thread in JDBC socket read never tells you whether the DB is blocked on a lock or slow on plan/I/O.** Check PostgreSQL `state`, wait events, and metrics.

### 16.2. `EXPLAIN` vs. Execution Risks of `EXPLAIN ANALYZE`

`EXPLAIN` shows the planner's estimated plan; `EXPLAIN ANALYZE` **actually executes the statement**, potentially triggering writes, locks, CPU, and I/O spikes. Even a heavy `SELECT` can degrade production. Run `EXPLAIN ANALYZE` strictly in staging or DBA-approved windows/transactions after assessing side effects—never run raw production `UPDATE`/`DELETE` statements inside `EXPLAIN ANALYZE` carelessly.

### 16.3. `pg_stat_statements` and Sampling

When enabled by DBAs, `pg_stat_statements` surfaces aggregated query fingerprints, call counts, and mean/max durations (subject to aggregation and stats-reset windows). Combine with query plans, lock waits, and app traces; never export SQL literals containing PII to dashboards.

### 16.4. N+1 Queries Inside Servlet Requests

`GET /orders` looks like a single query yet loops over 100 orders fetching items individually, issuing 101 queries. Under light load at 3 ms each, total latency looks acceptable; once DB latency creeps up, total duration multiplies and pins Tomcat workers.

Instrument SQL counts/request and durations, switch to batch fetching or proper joins instead of raising `maxThreads`, and preserve data-access boundaries without over-fetching into memory.

### 16.5. Never Fix Slow SQL with Larger Connection Pools

When missing indexes make a query take 10s, expanding the pool lets even more concurrent slow queries slam the DB, worsening I/O contention and tail latency. Fix the query, indexes, or batch size, enforce admission control, and adjust pools only after load tests confirm DB headroom.

## 17. Waiting on Downstream Systems Instead of the Database

Not every hang involves SQL. A Servlet may call a payment API, Redis, message broker, or NFS mount:

~~~text
http-nio-exec-41 -> HttpClient.send()
                   -> Socket read / SSL read
                   -> Waiting for remote response
~~~

Without connect, read, and total timeouts, workers can block indefinitely in several failure modes. Keeping an open JDBC transaction while awaiting slow downstream HTTP turns an external blip into full DB pool starvation.

### 17.1. Metrics to Track

- Outbound HTTP connection acquire, connect, TLS handshake, and response durations.
- Timeouts, cancellations, and error rates per dependency.
- Circuit breaker state, bulkhead concurrency, retry counts, and retry budgets.
- HTTP client pool active/pending counts (separate from JDBC pools).
- Downstream duration histograms and trace spans per endpoint.

### 17.2. Retries Can Turn Minor Glitches into Outages

Suppose client timeout is 5s with 3 immediate retries, none canceling the prior attempt. Under high load, retries multiply traffic and DB work against an already strained backend. Enforce deadline propagation, bounded retries, exponential backoff with jitter, and idempotency—never retry mutating `POST`s lacking deduplication.

### 17.3. Circuit Breakers vs. Bulkheads

Circuit breakers stop calling a failing dependency based on failure/latency thresholds; bulkheads cap concurrent calls, threads, or permits allocated to one workload to isolate blast radius. Often both belong together, tested for fail-fast responses and never backed by unbounded queues.

### 17.4. Thread Dumps Can Reveal File or Other I/O Waits Too

Threads stuck on file locks, DNS resolution, SSL handshakes, NFS reads, or slow disks produce low-CPU hangs just like DB waits. Once DB pools and Java locks are ruled out, check OS socket/file metrics, driver/library stacks, and network paths—never force every hang into the first three buckets.

## 18. Designing End-to-End Timeout Budgets

### 18.1. One Shared Deadline and Nested Local Timeouts

Suppose the reservation API adopts an 8-second application budget in an illustrative design:

~~~text
Client timeout:             12s
Proxy upstream timeout:     10s
Application total deadline:  8s
JDBC acquire timeout:        0.8s
SQL statement timeout:       3s
Outbound API timeout:        3s
Response/other budget:       remainder
~~~

These thresholds **illustrate budget hierarchy**, not universal defaults. SQL and HTTP calls may run sequentially or concurrently, overhead varies, and later calls start with part of the budget already spent. Track **remaining time** so downstream calls never receive a full timeout when the overall deadline is almost gone.

### 18.2. Guarantees Every Timeout Must Uphold

- Never hold workers, threads, or connections endlessly on unresponsive dependencies.
- Never report “success” when a transaction rolled back or outcome is unknown.
- Cancel or abandon background work once callers time out.
- Clean up resources in `finally` and roll back transactions per ownership.
- Return consistent status/error codes so clients know whether retrying is safe.
- Prevent retry storms and duplicate side effects.

**A timeout never automatically rolls back remote workflows.** A payment API may finish charging after the local client timed out. Use idempotency keys and reconciliation before retrying.

### 18.3. JDBC and Database Layers

`Statement.setQueryTimeout(...)` typically bounds query execution in seconds where the driver supports it. Pool acquisition timeouts belong to the pool; `socketTimeout`/`connectTimeout` belong to the driver; `statement_timeout`/`lock_timeout` live in PostgreSQL. Verify cancellation, reconnect, and transaction-state semantics for your exact driver version.

Never assume `Statement.cancel()` guarantees SQL immediately halted or the DB rolled back. If cancellation fails over the network, handle uncertain outcomes safely and evict broken connections instead of returning them to the pool.

### 18.4. Tomcat Servlet Async Timeouts

~~~java
AsyncContext async = request.startAsync();
async.setTimeout(5000); // milliseconds
~~~

This snippet sits inside a Servlet with `asyncSupported=true`, not a complete implementation. Register an `AsyncListener` to enforce `complete()`/dispatch/error responses per contract; timing out does not automatically cancel background tasks. On synchronous `doGet`/`doPost`, Connector `asyncTimeout` **does not** cap total request execution.

### 18.5. When Proxy Timeout Is Shorter Than App Execution

If the proxy returns 504 at 30s while the app lets queries run 120s, orphaned requests keep tying up DB connections long after users left. Keep inner deadlines shorter than outer deadlines with room for error propagation, and cancel work actively where feasible. Never solve hangs by bumping proxy timeouts to 120s first: that holds client sockets longer and worsens saturation.

### 18.6. Timeouts and Transaction Retries

When a transaction rolls back due to `lock_timeout` or serialization errors, retrying **the entire transaction** makes sense for idempotent operations within a retry budget—ensuring a fresh snapshot and lock state rather than re-running one statement mid-aborted transaction. When the overall HTTP deadline is nearly spent, failing fast or returning a pending state beats further retries.

## 19. Mitigations During Live Incidents

### 19.1. Protect Serving Capacity First

Depending on root cause and authorization:

1. Halt or throttle background jobs or traffic sources driving queueing.
2. Tighten ingress rate limiting or admission control to shed excess load.
3. Isolate critical endpoints using bulkheads and bounded queues.
4. Roll back WAR/query/config changes suspected of triggering lock contention or query regressions.
5. Drain an unhealthy node from the LB if surviving nodes have headroom and sessions are handled.
6. Resolve DB lock blockers per DBA runbooks after assessing transactional impact.

Never simultaneously restart the entire Tomcat cluster and mass-kill DB connections. That corrupts in-flight work, drops sessions, and hits the DB with a thundering-herd reconnect storm.

### 19.2. Why Adding Worker Threads Can Make Things Worse

If 200 workers already wait on 20 JDBC connections, raising `maxThreads` to 400 admits 200 more requests to pile onto the same pool. Queues, memory footprint, timeouts, and retries all climb while the DB still runs on 20 connections. Add threads only when workers themselves are the bottleneck, downstream headroom exists, and load tests prove gains.

### 19.3. Why Expanding the JDBC Pool Can Make Things Worse

If 20 connections sit blocked behind an uncommitted transaction, jumping to 100 connections stacks up more DB backends and lock pressure. Clear the blocker and shorten transaction lifetimes first; size pools afterward against real DB headroom.

### 19.4. When Is Restarting Tomcat Useful?

Restarting clears local locks, leaked resources, and wedged JVM state, yet **destroys thread dumps/stack evidence**, severs in-flight requests, drops local `HttpSession`s, and triggers reconnect storms. If a DB blocker persists or clients keep retrying, the cluster immediately saturates again.

When restarting is required:

- Obtain incident approval and authorization for that node.
- Capture minimal thread dumps, pool stats, and DB evidence beforehand where safe.
- Drain traffic and account for session affinity/HA.
- Restart **one node**, verify readiness and SLOs before touching peers.
- Watch DB workload and connection counts afterward.

Never enable `Restart=always` hoping it fixes application deadlocks: wedged processes often remain alive, and systemd cannot detect “requests stopped making progress” without proper health/watchdog logic.

### 19.5. Prefer Circuit Breakers and Fail-Fast Over Unbounded Queues

An unbounded queue while dependencies are down drives p99 into minutes before triggering `OutOfMemoryError`. Capping in-flight concurrency, bounding queues, and returning contracted 429/503 responses protects the cluster better than holding 10,000 doomed requests—while prioritizing critical endpoints and never dropping already-accepted durable work.

### 19.6. Preserve Business Correctness When Shedding Load

Never abort a payment or order request once the application committed to processing it without a status-lookup mechanism for users. For critical workflows, return 202 with a durable job ID for async execution, or reject early before accepting side effects. That boundary belongs to workflow semantics, not a single Tomcat knob.

## 20. Async Servlets, Virtual Threads, and New Boundaries

### 20.1. Async Does Not Make SQL Faster

Servlet async lets request threads return after `startAsync()` and complete responses later. Yet running blocking JDBC on a tiny background Executor simply bottlenecks that Executor instead. If async tasks fail to call `complete()`, requests leak resources until timeout.

Typical flow:

~~~text
Tomcat request worker
  -> startAsync()
  -> submit task to background executor
  -> worker returns

Background task
  -> JDBC getConnection()
  -> execute SQL
  -> async.complete()
~~~

Control background executor sizes, queues, cancellations, and DB pools. Never offload blocking JDBC blindly onto `CompletableFuture.supplyAsync`'s default `ForkJoinPool.commonPool()` without measuring contention against other common-pool users.

### 20.2. Async Timeouts and Cancellation

When a client disconnects or an async request times out:

- The Servlet container notifies `AsyncListener`.
- Background tasks keep running unless explicitly canceled/interrupted.
- JDBC statements may require separate timeouts/cancellations.
- Connections and transactions must release as soon as the workflow truly finishes.

Never mistake `AsyncContext.complete()` for canceling a lock-holding DB query; they operate at completely separate layers.

### 20.3. Which Bottlenecks Do Virtual Threads Actually Solve?

On Java 21+, Tomcat 10.1 supports `StandardVirtualThreadExecutor`. Virtual threads cut the cost of **holding one OS platform thread per blocking call** when the JVM unmounts virtual threads during blocking. However:

- JDBC pools remain finite.
- DB connections, CPU, and locks remain finite.
- One bad lock or long transaction can still stall thousands of virtual threads.
- Heap allocations, per-request state, and queueing still consume memory.
- Native operations, `synchronized` pinning, and heavy `ThreadLocal` usage can reduce gains (exact behavior varies across JDK versions).

Tracking only OS thread counts after adopting virtual threads hides thousands of parked virtual tasks. Use structured telemetry, JFR, and virtual-thread-aware diagnostics matching your JDK.

### 20.4. Pinning and JDK Versions

Early virtual-thread JDK releases could pin carrier threads during blocking inside `synchronized` or native frames, while newer JDK releases evolve this behavior. Avoid blanket claims that pinning hits every JDK identically, and avoid applying Java 21 measurements verbatim to Java 25+; check release notes and tools for your exact JVM.

### 20.5. Running a Fair Comparison Test for Virtual Threads

Compare platform-thread vs. virtual-thread Executors in staging holding constant:

- Identical Tomcat patch, JDK, and WAR behavior—varying only Executor mode.
- Identical Hikari `maximumPoolSize` and DB latency/locks.
- Identical RPS distributions and timeout policies.
- Measure CPU, RSS, heap, active virtual tasks, carrier thread usage, and p99.

If DB pool pending still climbs and p99 stays flat, that confirms the bottleneck lives in DB/locks rather than platform-thread overhead.

### 20.6. Virtual Threads Do Not Remove the Need for Concurrency Caps

Cheap virtual threads never justify unbounded concurrency. Enforce semaphores/bulkheads, connection pools, and rate limits to protect downstream dependencies—remembering that `Semaphore.acquire()` can still build massive virtual-task queues without upfront admission control.

## 21. Distinguishing CPU-Bound, GC Pauses, and Wait-Bound Work

### 21.1. Low CPU Does Not Prove the JVM Is Healthy

A Tomcat process at 10% CPU with all 200 HTTP workers waiting on the DB accepts zero useful new work. Conversely, 95% CPU with high throughput may reflect healthy real load, though p99 still merits checking. Always read CPU alongside:

- Busy workers and executor queues.
- DB pool pending/active counts.
- Thread dumps and JFR wait/CPU samples.
- JVM GC pauses and post-GC heap.
- Downstream latencies and DB wait events.
- Host CPU throttling/steal and OS scheduler pressure.

**Never respond to all high CPU by raising `maxThreads`.** Under CPU saturation, extra threads add context-switching overhead and worsen latency.

### 21.2. Stop-the-World GC Can Look Like a Full JVM Freeze

Long stop-the-world GC pauses halt application threads simultaneously, spiking latency across endpoints:

- GC logs/JFR show long pauses aligned with p99 spikes.
- CPU, heap, and allocation rates move accordingly.
- Thread dumps taken outside pauses may reveal zero lock or DB waits.
- JDBC pending does not necessarily climb before the pause.

Capture GC logs with aligned timestamps/traces. Separate heap pressure, session retention, excessive temporary allocations, oversized responses, and native memory; never set `-Xmx` equal to the container limit without reserving headroom for Metaspace, direct buffers, and thread stacks.

### 21.3. Container / Cgroup CPU Throttling

Inside Kubernetes/containers with tight CPU limits, Tomcat can get throttled, stretching wall-clock latency while code keeps advancing slowly. Look for CPU pinned near quota, rising throttling metrics, and high p99 without DB waits. Never mistake numerous `Thread.State.RUNNABLE` stacks under throttling for a deadlock.

### 21.4. OS Swapping and Native Memory

Swap thrashing, disk I/O stalls, page faults, native thread exhaustion, and file descriptor exhaustion also trigger hangs. Check them alongside Tomcat/JVM metrics while avoiding full-memory scans when production sits near OOM. Heap dumps can be huge and carry PII; capture only with authorization, disk headroom, and clear diagnostic value.

### 21.5. Choosing CPU Profiling vs. Thread Dumps

- **Thread dumps:** show call stacks, waits, and lock contenders at capture instants.
- **JFR:** captures time-series events/samples for CPU, allocations, monitors, and sockets.
- **CPU profilers:** pinpoint CPU-burning methods, with overhead and access considerations.
- **DB query plans:** measure SQL execution cost, not Java `BLOCKED` monitors.

Each tool answers **a distinct question**. Never start with a heap dump when metrics clearly show JDBC pool pending waits.

## 22. Capacity Sizing with Little's Law and Resource Hold Times

### 22.1. Average-State Formula

In a stable system:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of concurrent work items inside the system.
- `λ`: average completion throughput in work items per second.
- `W`: average time each item spends in the system, in seconds.

Little's Law does not predict p99 directly and applies strictly to steady state across matching boundaries. With retries and queues, define request counts and throughput clearly.

### 22.2. Worker Budget Example

Suppose Tomcat has 200 synchronous worker threads, and each request **holds a worker for an average** of 200 ms: ideal worker-limited throughput ceiling is roughly `200 / 0.2 = 1,000` req/s before factoring CPU, DB, or network limits. If a slow dependency pushes worker hold time to 5 seconds, that ceiling plunges to `200 / 5 = 40` req/s.

| Avg worker hold time | 200 workers — ideal req/s |
|---:|---:|
| 0.2 s | 1,000 |
| 1 s | 200 |
| 5 s | 40 |
| 10 s | 20 |

This is a **simplified upper-bound estimate**, not measured capacity: mixed endpoints, CPU/GC, async, keep-alive, queueing, context switching, and DB pools all tighten real limits. As load approaches saturation, queueing latency/p99 spikes well before ideal throughput.

### 22.3. 20-Connection JDBC Pool Example

If each request holds a connection for 0.4 seconds on average, 20 slots sustain up to roughly 50 checkouts/s. If lock waits stretch hold duration to 2 seconds, capacity drops to ~10 checkouts/s.

~~~text
JDBC max pool 20
Before: checkout hold 0.4s -> theoretical 50/s
After:  checkout hold 2.0s -> theoretical 10/s
Incoming demand: 60/s
Result: growing pending queue / timeouts unless admission control
~~~

Never jump to “bump the pool to 120”: the DB may still handle only 10/s due to lock contention. Find why hold time grew and protect the queue first.

### 22.4. Queue Depth and Tail Latency

Whenever `λ` exceeds service capacity temporarily, queues build. Waiting in queue can burn through deadlines **before a request even enters the Servlet**, while CPU stays low. “Unlimited” queues simply trade fast rejections for timeouts and OOMEs. Size bounded queues around max tolerable latency, burst absorption, and retry budgets—not how many tasks fit in RAM.

### 22.5. Sizing Across Heterogeneous Endpoints

Never average together:

- `GET /health` at 2 ms.
- `GET /items` at 100 ms.
- `POST /checkout` at 1–3 s.
- Long-polling at 30 s.
- Multi-second file uploads/downloads.

Segment by endpoint class, sync vs. async, downstream resource class, and p95/p99 hold times. A rare endpoint holding connections for 60 seconds can starve the pool even while overall average latency looks healthy.

### 22.6. Measuring Before and After Fixes

Before fixing: record `λ`, `W`, busy workers, pending DB pool, SQL wait durations, DB blockers, and p99. After fixing: test under identical workload, runtime version, and data distribution, adding fault injection to prove timeouts and backpressure. Never declare victory just because post-fix traffic happened to be lighter.

## 23. Dashboards and Alerts Built for Troubleshooting

### 23.1. One Dashboard Must Span the Whole Chain

~~~text
USER / EDGE
  RPS • 499/502/503/504 • p50/p95/p99 • in-flight • retries
TOMCAT
  Busy workers / max • queue • connection count • errors
APPLICATION
  Endpoint duration • Java lock waits • downstream spans
JDBC POOL
  Active / idle / pending • borrow duration • acquisition timeout
DATABASE
  Active/idle in transaction • blockers • locks • IO/CPU
JVM / HOST
  CPU • GC pauses • after-GC heap • RSS • native threads
~~~

Include labels for version, node, Context/app, `poolName`, and DB service. Never aggregate distinct JDBC pools into one number: Pool A may be completely exhausted while Pool B sits idle.

### 23.2. Application Metrics Beyond Default Tomcat JMX

Tomcat JMX tracks connectors and threads yet **never breaks down transaction/SQL durations or Java lock waits per business operation**. Instrument:

- Request duration and in-flight counts per route template (never raw user IDs in labels).
- JDBC pool acquire/usage durations, active/idle/pending.
- Logical SQL operation durations, timeouts, and retries (never raw query literals in labels).
- Wait times on application locks and semaphores.
- Outbound HTTP dependency names, statuses, and timeouts.
- Transaction durations, rollbacks, and deadlock/lock-timeout counters.

High-cardinality labels (request IDs, user IDs, full URLs) can crash metrics backends and create a second outage. Keep request IDs in sampled traces and logs.

### 23.3. Sample PromQL Using Custom App Metrics

These metric names are **custom application examples**, not default Tomcat/Hikari names:

~~~promql
# Route p99 latency; requires an instrumented histogram
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(inventory_http_request_duration_seconds_bucket[5m])
  )
)
~~~

~~~promql
# In-flight requests per pod
sum by (instance) (
  inventory_http_inflight_requests
)
~~~

~~~promql
# JDBC acquisition timeouts per second
sum by (pool) (
  rate(inventory_jdbc_acquire_timeout_total[5m])
)
~~~

If your exporter lacks these names, PromQL returns `No data`. **`No data` does not mean zero timeouts.** Verify exact metric names, units, and labels at runtime; Hikari Micrometer names vary by registry and version.

### 23.4. Impact-Based Alerts

| Alert class | Suggested trigger logic | Action |
|---|---|---|
| Page — user impact | Sustained p99/timeout/5xx SLO breach | Incident response, mitigate traffic |
| Warning — worker saturation | Busy workers near max + queue rising | Thread dumps, check downstream waits |
| Warning — JDBC starvation | Active=max, idle=0, pending climbing | Identify holders and DB blockers |
| Warning — DB lock waits | Rising `wait_event_type=Lock`, long transactions | DBA/app investigation |
| Warning — deadlocks | `SQLSTATE 40P01` or JVM deadlock found | Check retry correctness and lock ordering |
| Warning — resources | GC pauses, RSS, cgroup, or FDs near limit | JVM/OS capacity investigation |
| Warning — telemetry | Missing exporter/JMX data | Restore observability; prevent false green |

Base thresholds on baselines and SLOs, combining multiple signals. Never page solely because `active=max` for one second during a harmless burst with zero pending or latency impact. Every alert needs an owner, runbook, suppression policy, and no-data check.

### 23.5. Traces Reveal the Critical Path

~~~text
POST /reservations        12.5s
  authentication          0.02s
  deserialize body        0.01s
  borrow JDBC             0.50s
  SELECT FOR UPDATE       10.8s (DB wait Lock)
  write response          0.01s
  remaining overhead      ...
~~~

Never sum parallel span durations as if they ran sequentially. Because tracing often samples requests, pair traces with full-population histograms/metrics. Sanitize SQL operation names and keep payment cards, tokens, and PII out of traces.

## 24. Staging Practice: Reproducing Controlled Hangs

These drills belong strictly on **isolated staging Tomcat, DB, and dummy data**. Never hold locks on production DBs, block shared networks, or overload shared hosts. Cap requests/threads, set hard deadlines, and enforce cleanup.

### 24.1. Lab Topology

~~~mermaid
flowchart LR
    L[Bounded HTTP load client] --> T[Tomcat staging: inventory.war]
    T --> H[HikariCP max=4]
    H --> PG[PostgreSQL test DB]
    T --> OBS[JMX + thread dumps + app logs]
    PG --> DBS[pg_stat_activity + pg_blocking_pids]
~~~

**The lab sets `max=4` intentionally**—never copy `max=4` to production. Staging Tomcat can also use a dedicated `maxThreads=20` Executor to surface saturation cleanly from small test loads under controlled config.

### 24.2. Controlled Test Endpoints

A test-only controller/Servlet may expose:

- `GET /lab/fast`: returns immediately without DB access.
- `GET /lab/db-read`: simple `SELECT` on the test DB.
- `GET /lab/db-hold?duration=...`: holds a connection up to a tiny capped maximum.
- `GET /lab/lock-wait`: updates a row locked by a separate test transaction.

**Never ship lock/hold endpoints in production WARs** or expose them outside private staging. Enforce strict server-side upper bounds on `duration`; never let callers pass unbounded sleep values.

### 24.3. Lab A — Healthy Baseline

1. Start staging Tomcat and test DB; verify readiness.
2. Send 1 req/s to `/lab/fast` and `/lab/db-read`.
3. Record p95, busy workers, JDBC active/idle/pending, and PostgreSQL state.
4. Take a thread dump showing idle workers parked in `getTask`.

Expected: near-zero pending, low latency, ample spare workers, and zero long JDBC or Java lock stacks.

### 24.4. Lab B — Pool Starvation Without Slow DB Queries

In an isolated test fixture, hold all 4 JDBC connections for a **short bounded period** without running SQL. Send concurrent requests to `/lab/db-read`. Observe:

- Hikari `active=4`, `idle=0`, `pending` climbing.
- Caller thread dumps stacked at `HikariPool.getConnection`.
- PostgreSQL showing `idle` or `idle in transaction` sessions depending on code.
- HTTP latency climbing despite low JVM CPU and near-zero DB query CPU.

Once holders release connections, pending and latency drop. Takeaway: **pool starvation can be driven purely by the app holding connections** even with zero slow SQL.

### 24.5. Lab C — PostgreSQL Lock Wait

On a dummy test table/row, have transaction A update the row and pause uncommitted for a bounded duration while transaction B tries updating the same row. Capture `pg_stat_activity`/`pg_blocking_pids` and thread dumps.

~~~sql
-- Session A on test DB:
BEGIN;
UPDATE inventory_test
SET reserved = reserved + 1
WHERE id = 100;
-- Hold briefly under strict timeout control, then ROLLBACK.
ROLLBACK;
~~~

~~~sql
-- Session B on test DB, while A has not rolled back:
BEGIN;
SET LOCAL lock_timeout = '2s';
UPDATE inventory_test
SET reserved = reserved + 1
WHERE id = 100;
ROLLBACK;
~~~

This SQL assumes the test table/row exists; run Sessions A and B in two separate sessions to create real contention. Once `lock_timeout` trips, Session B aborts and `ROLLBACK` cleans up. **Never leave open transactions unbounded**: wrap test harnesses in `finally` with forced deadlines guaranteeing rollback.

### 24.6. Lab D — Java Monitor Contention

Create a test-only singleton holding a `synchronized` block up to 2 seconds and send 5 concurrent requests. Take thread dumps, identify holder and contenders, and compare wall-clock latency against low CPU. Refactor to keep slow work outside the lock while preserving invariants; re-measure p99.

Never place unbounded `synchronized` sleeps or unrecoverable Java deadlocks inside shared Tomcat services. To practice deadlock detection safely, use an **isolated test JVM process with automated timeout/kill cleanup**, never a traffic-serving node.

### 24.7. Lab E — Request Cancellation and Cleanup

Set a client timeout shorter than intentional work, drop the client connection mid-request, and verify:

- Do JDBC statements/connections release promptly after the deadline?
- Does the app keep running unbounded “zombie work”?
- Do client retries trigger duplicate side effects?
- Does `AsyncContext` complete/cancel per policy?
- Do pool pending and busy workers return to baseline?

If server work keeps running after client timeouts, fix cancellation, idempotency, and transaction lifecycles instead of merely bumping client timeouts.

### 24.8. Lab F — Verifying a Targeted Fix

Apply one fix at a time: add JDBC acquire timeout, shrink lock hold duration, bound queues, or fix transaction boundaries. Replay the identical load and compare:

| Metric | Before fix | Expected after fix |
|---|---|---|
| Request p95/p99 | Spikes during lock/pool saturation | Drops or fails fast cleanly |
| Busy workers | Pinned near max | Headroom restored |
| JDBC pending | Climbs continuously | Bounded / zero at steady state |
| DB blockers | Long-lived blockers | Resolved or tightly bounded |
| Errors | Ambiguous 504s/timeouts | Contracted error responses |
| Cleanup | Connections/threads stay pinned | Released cleanly on timeout |
| Business state | Risk of duplicates / lost updates | Invariants and idempotency intact |

**Never mark PASS solely because latencies dropped after deleting validation or transaction safety.** Correctness within time and resource limits is the real goal.

## 25. Test Matrix and Acceptance Criteria

Verification cannot stop at happy-path 200s. Cover these cases to confirm recovery and correctness after fixing thread, pool, or DB bottlenecks:

| Scenario | Input signal | Expected behavior and evidence |
|---|---|---|
| Normal baseline | Low request rate | Worker headroom, pool pending=0, p99 within SLO |
| Short burst | Bounded load spike | Bounded queues, p99/rejections per policy |
| JDBC slow query | Delayed SQL in staging | Statement timeout/cleanup, clear error contract |
| JDBC pool exhausted | `active=max`, `idle=0` | Acquire timeout fires without pinning workers forever |
| Leaked connection fixture | Unclosed resource in isolated test | Borrow duration alerts, clean teardown |
| Java lock contention | Concurrent requests on same monitor | Holder and contenders visible in dumps |
| Java deadlock | Dedicated test JVM process | Detected by tooling within support scope, cleaned up |
| PostgreSQL row lock wait | Session A holds row, B waits | `pg_blocking_pids`, `lock_timeout`/rollback |
| PostgreSQL deadlock | Two txns lock in reverse order | `SQLSTATE 40P01`, bounded full-txn retries |
| DB `idle in transaction` | App opens txn then waits on downstream | Transaction age and owner identified |
| Downstream HTTP timeout | Slow/unresponsive stub | Timeout, cancel, bulkhead, idempotency |
| Proxy timeout | Proxy cuts off before app | Zero prolonged orphaned JDBC work |
| Client disconnect | Mid-response socket abort | Resource cleanup, zero thread leaks |
| Servlet async timeout | Async task misses deadline | Listener/error/complete fires cleanly |
| Memory / GC pressure | Bounded load with payload mix | GC pauses distinguished from DB locks |
| Executor saturation | `busy=max`, pending queue climbs | Transparent backpressure/rejections, core routes shielded |
| Rolling deploy | Node stops with in-flight work | Draining, cancellation, clean session handling |

### 25.1. SLOs and Business Correctness Go Hand in Hand

Suppose a checkout API targets p99 < 2s while guaranteeing no duplicate orders per idempotency key. Lowering `lock_timeout` alone returns errors faster yet fails acceptance if client retries create double orders. Gates must assert both latency **and business invariants**.

### 25.2. Reproducing Under Controlled Load

When testing pool or thread starvation, document workload mix, concurrency, request rate, DB data volume, versions, timeout configs, and server limits. Keep concurrency bounded inside staging quotas; never open thousands of sockets against shared production services.

### 25.3. Separating Harness Failures from App Bugs

CI failures often stem from stopped test DB containers, tiny Docker RAM caps, port collisions, or leftover fixture leaks. Never declare an app deadlocked until you separate “Tomcat never booted” from “requests entered Servlets and hung.” Fix harness bugs before reporting test passes.

## 26. Production Incident Runbook: From Detection to Recovery

### 26.1. Phase 1 — Confirm Customer Impact and Timeline

1. Declare incident per severity/SLO definitions.
2. Record start time/timezone and affected clusters, nodes, tenants, and endpoints.
3. Compare proxy/client timeouts, Tomcat busy/queue metrics, DB pool active/pending, and DB wait events.
4. Check for coinciding deploys, config edits, DB migrations, or traffic spikes.
5. Pick one correlated trace/request ID to follow end-to-end from client to DB.

Never assume 504 means DB trouble if JDBC pools look healthy and thread dumps show outbound HTTP calls.

### 26.2. Phase 2 — Capture Minimum Viable Evidence

~~~text
T0:
  Capture RPS, p95/p99, 5xx/504, busy/max workers
  Capture JDBC active/idle/pending/acquisition time
  Capture DB active/idle-in-tx/wait_event and blockers
  Capture current Tomcat/JDK/WAR/config identifiers

T0 + few seconds:
  Thread dump 1
  Thread dump 2
  Thread dump 3 when safe/needed
~~~

If load is critical, trim dump collection and prioritize mitigation. Enforce strict ACLs on captured dumps and SQL excerpts. Never fire diagnostic commands simultaneously across hundreds of nodes.

### 26.3. Phase 3 — Follow the Causal Branch

~~~mermaid
flowchart TD
    A[Request latency / timeouts climb] --> B{Workers busy near max?}
    B -->|Yes| C[Thread dumps: where are most workers?]
    C --> D{getConnection?}
    D -->|Yes| E[Investigate JDBC pool + DB holders]
    D -->|No| F{BLOCKED / LockSupport lock?}
    F -->|Yes| G[Find Java lock holder / deadlock]
    F -->|No| H[Socket read / CPU / GC / downstream]
    B -->|No| I[Proxy/connection/async/other executor queues]
    E --> J{DB Lock wait?}
    J -->|Yes| K[pg_blocking_pids and transaction owner]
    J -->|No| L[Slow SQL / leaked connections / HTTP calls]
~~~

Branches are not mutually exclusive: DB locks trigger pool exhaustion which saturates workers; even after fixing an upstream cause, verify downstream effects cleared completely.

### 26.4. Phase 4 — Authorized Mitigation

Pick the lowest-risk option:

- Shed load, pause noisy background jobs, or apply controlled rate limits.
- Roll back recent WAR, query, or config changes suspected of regression.
- Trip existing bulkheads or circuit breakers per policy.
- For DB lock blockers, coordinate with DBA/app owners to evaluate safe cancel/rollback per runbook.
- If a single Tomcat node is wedged while peers have capacity, drain and restart it after capturing dumps.
- For systemic DB outages, avoid mass cluster restarts that trigger thundering-herd reconnects.

**Never change `maxThreads`, Hikari `maximumPoolSize`, `statement_timeout`, and proxy timeouts simultaneously**: you lose track of what helped and risk overloading the struggling dependency.

### 26.5. Phase 5 — Verify Recovery

Do not close an incident merely because 200s returned post-restart. Verify:

- Route p95/p99, timeouts, and 5xx meet SLOs.
- Executor busy/queue counts show healthy headroom.
- Hikari active, pending, and borrow durations normalized.
- PostgreSQL blocker chains and long transactions cleared.
- Throughput and client retries stabilized without DB CPU/I/O spikes.
- Zero duplicate payments/orders, broken sessions, or uncontrolled side effects.
- Replaced/restarted nodes report Ready without restart loops.

### 26.6. Phase 6 — Postmortem and Prevention

Record primary root cause, contributing factors, impact window, timeline, detection gaps, verified vs. disproved hypotheses, and remediation owners. Concrete follow-ups include:

- Instrumenting thread, pool, and SQL wait metrics plus tracing.
- Eliminating network/slow I/O inside broad locks or DB transactions.
- Adding deadlines/limits and testing cancellation paths.
- Optimizing queries, indexes, or lock acquisition ordering.
- Bounding queues/retries and adding SLO-aligned alerts.
- Adding integration and concurrency tests reproducing the bug.

Never stop at “Tomcat ran out of threads” if thread exhaustion was merely a downstream victim of a 30-second DB lock.

## 27. Practical Illustrative Scenarios

These cases build technical reasoning; **they are not logs from any specific live production incident**.

### 27.1. Case A — Low CPU Yet All HTTP Requests Hang

Tomcat has 200 workers, 12% CPU, and `currentThreadsBusy ~ 200`. Multiple thread dumps show stacks in `HikariPool.getConnection`. Pool sits at `active=20/20`, `pending=180`; PostgreSQL shows a backend `idle in transaction` for 4 minutes holding locks.

**Causal chain:** unclosed transaction → DB locks → held connections → pool exhausted → Servlet workers wait → proxy 504. **Fix:** DBA/app owner inspects blocker transaction for safe rollback/cancel; patch code to avoid holding transactions across remote calls, add timeouts and integration tests. **Do not** “fix” by bumping `maxThreads` to 400.

### 27.2. Case B — One Java Lock Stalls Every Route

`InventoryCache.refresh()` holds a `synchronized` monitor during an 8-second HTTP fetch. All other callers, even simple GETs, enter `refresh()` and pile up `BLOCKED` on the identical monitor ID.

**Evidence:** holder stack calls `HttpClient.send()` inside `synchronized`; contenders stack on the same object monitor at low CPU. **Fix:** move I/O outside the critical section, use immutable snapshots/double-checking or optimistic updates with concurrency tests—not merely enlarging the HTTP client pool.

### 27.3. Case C — Java Deadlock Between `order` and `inventory` Locks

Thread A acquires `inventoryLock` and waits for `orderLock`; Thread B acquires `orderLock` and waits for `inventoryLock`. JVM deadlock detection or `ThreadMXBean` flags the cycle. Remaining Tomcat threads slowly fill up as requests queue behind both locks.

**Fix:** enforce consistent global lock ordering, shrink nested locks, and add concurrent integration tests. Restarting a node clears the deadlock temporarily, yet it recurs under matching load unless code changes.

### 27.4. Case D — Expanding the JDBC Pool Makes the DB Worse

Hikari `maximumPoolSize` grows from 20 to 80 to shrink pending queues. The DB already sat near connection/I/O saturation, so 80 simultaneous full-table scans worsen disk waits and lock contention—pushing p99 even higher.

**Fix:** restore a headroom-safe limit, optimize SQL/indexes, offload reads to replicas or batch queries where appropriate, load-test DB capacity, and enforce queue admission. Larger pools help only when the DB has spare capacity.

### 27.5. Case E — Fast Queries Yet Slow Connection Checkouts

DB query p95 is only 30 ms, yet Hikari usage duration p95 hits 15 seconds. Thread dumps show the app calling an outbound fraud service for 14 seconds inside an open transaction while the DB session sits mostly `idle in transaction`.

**Fix:** move network calls outside DB transactions or adopt outbox/idempotency workflows; set timeouts on the fraud client and keep JDBC connections free while waiting. Do not waste time tuning indexes when SQL itself is fast.

### 27.6. Case F — Retry Storm Following Proxy 504

Proxy timeout is 20s, app query timeout is 90s, and clients retry 3 times. Every timed-out request keeps holding a SQL connection after the proxy emitted 504; within minutes, pending queues explode and the service cannot self-recover.

**Fix:** align a deadline ladder, enforce bounded retry budgets, implement cancellation/bulkheads, define contracts for ambiguous outcomes, and enforce idempotency. Never raise the proxy timeout to 180s just to hide slow queries.

### 27.7. Case G — False-Positive Hikari Leak Detection Warnings

A legitimate report query holds a connection for 4 seconds while `leakDetectionThreshold` is 2 seconds, emitting warnings. Developers suspect a connection leak even though `active` drops immediately once the query ends.

**Fix:** verify checkout/release events, SQL duration, usage histograms, and traces before concluding a leak; either optimize the report query or adjust thresholds. Leak-detection logs report **suspected leaks**, not confirmed unclosed resources.

### 27.8. Case H — GC Pauses Cause Timeouts Without Any Locks

A newly deployed WAR allocates huge temporary objects during JSON serialization; GC pauses hit 6 seconds and bursts of requests time out. JDBC pending barely moves and Java monitor contention is low.

**Fix:** analyze allocations via JFR/GC logs and heap budgets, cut allocations, and test GC/JDK tuning in staging. Do not hunt PostgreSQL locks when zero DB blocker evidence exists.

### 27.9. Case I — Starved Health Endpoint

Business workers block on an external REST call. Because `/health` shares the same Tomcat Executor without dedicated isolation, readiness times out; the orchestrator restarts all Pods and triggers reconnect storms.

**Fix:** set dependency timeouts/bulkheads, separate liveness from readiness, and avoid relying solely on an easily starved HTTP handler for liveness restarts. Canary-test probe policies so they do not amplify outages.

### 27.10. Case J — PostgreSQL Row Lock from a Migration

A schema/data migration holds an open transaction on `inventory` too long. Prior GETs were fast; post-migration, UPDATEs pile up at `wait_event_type=Lock`, exhausting Hikari and saturating Tomcat workers.

**Fix:** DBA/app owner evaluates the migration transaction for safe rollback/cancel, splits migrations into bounded batches, sets `lock_timeout` policies, and runs in maintenance windows. Never restart Tomcat when the blocker sits outside the JVM.

### 27.11. Case K — Virtual Threads Do Not Rescue the DB Pool

Tomcat switches `StandardThreadExecutor` to `StandardVirtualThreadExecutor` on Java 21; OS thread counts drop, yet 5,000 virtual tasks still bottleneck behind `Hikari maximumPoolSize=20` and a long DB lock chain.

**Fix:** bound in-flight DB work, tune transactions/queries, curb retries, and enforce admission control. Never treat virtual threads as a substitute for DB concurrency management.

### 27.12. Case L — Many `WAITING` Threads Without Worker Exhaustion

An operator spots 100 `WAITING` threads and assumes deadlock; in reality all are idle Executor workers parked in `ThreadPoolExecutor.getTask`, and `currentThreadsBusy` is low. Hangs occur at proxy DNS routing or another upstream.

**Fix:** distinguish idle pool waits from active contender stacks; check actual backend connections, proxy hop timings, and Tomcat request counts. Never restart the JVM solely for idle `WAITING` workers.

## 28. Common Misconceptions and Counterproductive Reactions

**“Low CPU means Tomcat is not overloaded.”** False. Threads can wait on locks, sockets, or JDBC pools while consuming minimal CPU.

**“maxThreads=200 means the server always handles 200 req/s.”** False. `maxThreads` caps threads; throughput depends on worker hold times, CPU, DB, I/O, and queues.

**“Every open connection ties up a Tomcat request worker.”** False. Idle NIO keep-alive sockets do not pin Servlet threads.

**“Connector `maxThreads` still applies when using a shared Executor.”** False per Tomcat HTTP Connector docs: referencing a named Executor ignores Connector-level thread attributes.

**“`acceptCount` is the application queue size.”** False. It relates to OS socket accept backlogs when connection limits are hit—distinct from Executor queues and JDBC pool wait queues.

**“`maxConnections` caps concurrent SQL queries.”** False. That caps Connector HTTP sockets; JDBC pools and databases enforce separate limits.

**“Raising `maxThreads` fixes every hung request.”** False. If workers wait on the DB pool, extra threads simply create more pool waiters.

**“Raising JDBC `maximumPoolSize` always speeds things up.”** False. Added concurrency can overwhelm DB I/O or lock contention.

**“Hikari `active=max` means max queries are burning DB CPU.”** False. Apps can hold connections during HTTP waits or `idle in transaction`.

**“High pool pending proves PostgreSQL is slow.”** Insufficient proof. The app may leak connections or have mismatched pool sizing.

**“A `leakDetectionThreshold` log proves a connection leak.”** False. Valid long-running queries also trip threshold warnings.

**“`Connection.close()` immediately closes the physical TCP socket.”** With pools, `close()` usually returns the logical handle to the pool while the DB backend stays idle/reused.

**“Pool `connectionTimeout=2s` caps API latency at 2 seconds.”** False. That covers only borrowing from the pool—not query runtime, downstream calls, queueing, or responses.

**“`SocketTimeoutException` always has one cause.”** False. Inspect stacks and drivers; HTTP client read timeouts differ from JDBC network timeouts.

**“Tomcat `connectionTimeout` caps total Servlet runtime.”** False. It governs Connector socket/I/O waits, not application execution deadlines.

**“Proxy 504 means Tomcat explicitly returned 504.”** Not necessarily. Proxies emit 504 on slow upstreams while Tomcat keeps running.

**“Client disconnect automatically cancels Java tasks and SQL.”** Not guaranteed. Explicit cancellation and per-layer timeouts are required.

**“`RUNNABLE` means the thread is using CPU.”** False. Threads blocked in native socket I/O often show `RUNNABLE`.

**“`WAITING` means deadlock.”** False. Idle pool workers parked in `getTask` normally show `WAITING`.

**“`BLOCKED` equals deadlock.”** False. `BLOCKED` normally means waiting on a `synchronized` monitor; deadlocks require a cycle.

**“Java's deadlock detector catches PostgreSQL deadlocks.”** False. JVM detection covers JVM-managed locks only; DB deadlocks trigger DB detection and SQL errors.

**“100 `BLOCKED` threads means you should kill the owner thread.”** Never kill Java threads blindly. Fix root lock design, cancellation, rollbacks, or perform controlled restarts.

**“A single thread dump proves requests are frozen.”** Uncertain. Compare multi-snapshot timelines and traces to confirm progress vs. identical stuck stacks.

**“Thread dumps are harmless data.”** False. They can expose app strings, SQL, secrets, and internals—protect them carefully.

**“`pg_stat_activity` `active` means the query burns CPU.”** False. An active backend may be waiting on `Lock`, `IO`, or `Client` events.

**“`idle in transaction` is harmless and ignorable.”** It can hold row locks and block writers—inspect transaction age and owner.

**“A PostgreSQL blocker PID is a JVM process PID.”** False. Backend PIDs belong to PostgreSQL; Tomcat JVMs have separate PIDs.

**“SQL timeout guarantees the transaction rolled back completely.”** Not automatic across all stacks. Catch exceptions explicitly and ensure clean commit/rollback.

**“`pg_cancel_backend` and `pg_terminate_backend` do the same thing.”** False. One cancels the current query while the other kills the session; both demand authorization and impact checks.

**“`EXPLAIN ANALYZE` never touches the database.”** False. `EXPLAIN ANALYZE` executes the query and can trigger real side effects.

**“Just roll back one failed statement and continue the rest of the transaction.”** Unsafe once a transaction enters aborted state; retry the entire transaction cleanly with idempotency.

**“`synchronized(session)` acts as a cluster-wide lock.”** False. Each JVM holds separate session objects; replication never synchronizes Java monitors.

## 29. Production Checklist for Request Hangs

### 29.1. Observability and Correlation

- [ ] Request IDs/traces correlate proxy, Tomcat, app, JDBC, and DB where appropriate.
- [ ] Clocks/timezones are synchronized across nodes for accurate incident timelines.
- [ ] HTTP RPS, p50/p95/p99, 4xx/5xx/504, in-flight, and retry metrics exist.
- [ ] `currentThreadsBusy`/`maxThreads` or active/max metrics target the **effective** Executor.
- [ ] Executor queue depth and rejections are captured where runtime/exporter supports them.
- [ ] Connector connections and FDs are tracked separately from busy workers.
- [ ] Hikari active, idle, pending, acquisition, usage, and timeout metrics are exported.
- [ ] PostgreSQL sessions, long transactions, `wait_event_type`, and blockers are observable under proper permissions.
- [ ] JVM CPU, GC, post-GC heap, RSS, native threads, and container throttling are monitored.
- [ ] Protected incident channels/storage exist for thread dumps, logs, and SQL excerpts.

### 29.2. Tomcat and Java Concurrency

- [ ] Confirmed whether Connectors use internal pools or named shared Executors.
- [ ] `maxThreads` is read from the **effective pool**, not an ignored Connector field.
- [ ] Executor queues are bounded and rejection policies load-tested.
- [ ] Servlets/Filters avoid holding `synchronized` locks across slow JDBC/HTTP calls wherever possible.
- [ ] Monitors, `ReentrantLock`s, and `Semaphore`s enforce clear ownership and lock ordering.
- [ ] No unbounded waits on `Future.get`, `CountDownLatch.await`, or `LockSupport.park`.
- [ ] Application executors and async contexts shut down/complete cleanly in lifecycles.
- [ ] Virtual-thread strategy (if Java 21+ enabled) enforces downstream DB concurrency caps.
- [ ] Tomcat restart policies are never treated as deadlock handling.

### 29.3. JDBC and Transactions

- [ ] JDBC `maximumPoolSize` is sized across all nodes against total DB capacity.
- [ ] Connection acquisition timeouts are finite and instrumented on breach.
- [ ] Connection borrow duration p95/p99 is monitored.
- [ ] `Connection`, `Statement`, and `ResultSet` are closed cleanly by their owners.
- [ ] Transactions avoid slow external network calls wherever workflows can separate them.
- [ ] `@Transactional` propagation, isolation, and timeouts are verified under concurrency.
- [ ] Traces/metrics separate pool acquisition waits from SQL execution waits.
- [ ] SQL query, lock, and network timeouts have clear error contracts and handlers.
- [ ] Long DB transactions and `idle in transaction` alerts are tuned to workloads.
- [ ] Database concurrency-error retries enforce idempotency and deadlines.

### 29.4. Database and Downstream Dependencies

- [ ] DBAs and app owners have runbooks to locate blockers via `pg_stat_activity`/`pg_blocking_pids`.
- [ ] No blind backend kills or destructive diagnostics run on production.
- [ ] Query plans, planner stats, and slow-query monitoring follow DB policies.
- [ ] Query, index, and schema edits undergo load and concurrency testing.
- [ ] Outbound HTTP clients enforce connect, read, and total deadlines plus cancellation.
- [ ] Circuit breakers, bulkheads, and rate limits use reviewed thresholds.
- [ ] Requests with side effects carry idempotency keys or reconciliation flows.
- [ ] Proxy timeouts and app deadlines align to prevent orphaned backend work.
- [ ] Unhealthy dependencies cannot trigger infinite retries or restart storms.

### 29.5. Incidents and Testing

- [ ] Triage cheat sheet covers proxy → Connector → worker → Java lock → JDBC → DB.
- [ ] Operators hold authorization and instructions to capture thread dumps/JFR safely without leaking secrets.
- [ ] Runbooks require 2–3 snapshots to separate stuck stacks from transient work.
- [ ] Playbooks exist for load shedding, draining/canarying, and approved rollbacks.
- [ ] Simultaneous cluster restarts are avoided where they threaten availability or sessions.
- [ ] Staging labs exercise pool starvation, Java monitor contention, and DB lock waits.
- [ ] Timeout, cancellation, and client retry tests run against dummy data.
- [ ] Integration tests assert both latency SLOs and business correctness.
- [ ] Post-mitigation verification checks DB blockers, pool queues, and worker headroom before closure.
- [ ] Postmortems document root causes, detection gaps, owners, and due dates.

### 29.6. Complete Incident Record Template

~~~text
incident_id:              INC-STAGING-EXAMPLE
start_time_utc:           <timestamp UTC>
affected_endpoints:       <route templates>
affected_nodes:           <node IDs>
tomcat_version:           <exact patch>
jdk_version:              <exact build>
war_revision:             <artifact hash>
executor_type:            <StandardThreadExecutor / other>
busy_threads_at_peak:     <measured>
jdbc_pool_active_peak:    <measured>
jdbc_pool_pending_peak:   <measured>
db_wait_event:            <measured>
db_blocking_pids:         <protected evidence>
thread_dump_references:   <restricted file IDs>
mitigation:               <what changed, when>
customer_impact:          <timing, SLO, affected functions>
business_correctness:     <verified outcome>
root_cause:               <evidence or explicitly unknown>
prevention_actions:       <owners and deadlines>
~~~

Document evidence accurately; where root cause remains unproven, write **unknown** alongside open hypotheses rather than inventing a plausible-sounding cause without evidence.

## 30. Official References and Further Reading

### 30.1. Tomcat / Servlet

- [Apache Tomcat 10.1 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): `maxThreads`, `maxConnections`, `acceptCount`, `connectionTimeout`, `asyncTimeout`, and named Executor behavior.
- [Apache Tomcat 10.1 — Executor Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): `StandardThreadExecutor`, `maxQueueSize`, and `StandardVirtualThreadExecutor`.
- [Apache Tomcat 10.1 — Monitoring and Management](https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html): JMX MBeans, request/connector monitoring, and safe administration.
- [Apache Tomcat 10.1 — Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): application states and management interface; never expose Manager publicly.
- [Apache Tomcat 10.1 — Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI handlers, Catalina logs, stdout/stderr, and log paths.
- [Apache Tomcat 10.1 — Realm Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/realm.html): authentication and shared Connector/Context runtime considerations.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): synchronous/async request lifecycle, `AsyncContext`, Filter dispatch, `HttpSession`, and request handling.

### 30.2. Java / JVM Concurrency

- [Java SE 21 — Thread.State](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.State.html): definitions of `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING`.
- [Java SE 21 — jcmd command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): `Thread.print`, JFR commands, and diagnostic command syntax.
- [Java SE 21 — ThreadMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html): monitors, thread info, and deadlock detection APIs.
- [Java SE 21 — LockSupport](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): `park`/`unpark` and AQS-based waiting.
- [Java SE 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): virtual-thread scheduling, blocking, scalability limits, and JDK diagnostics.
- [Java SE 21 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/): profiling/event recording API; exact activation varies by JDK/config.

### 30.3. JDBC and Databases

- [HikariCP — Official Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): `maximumPoolSize`, `connectionTimeout`, `leakDetectionThreshold`, and connection lifecycle.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity`, `wait_event_type`/`wait_event`, and stats views.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row/table/advisory locks and deadlock behavior.
- [PostgreSQL — Lock Management Functions](https://www.postgresql.org/docs/current/functions-info.html): `pg_blocking_pids`, `pg_cancel_backend`, `pg_terminate_backend`, and session utilities.
- [PostgreSQL — Client Connection Defaults](https://www.postgresql.org/docs/current/runtime-config-client.html): `statement_timeout`, `lock_timeout`, and `idle_in_transaction_session_timeout`.
- [PostgreSQL — EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html): execution plans and side effects of `ANALYZE`.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): `REQUIRED`/`REQUIRES_NEW` and connection pool exhaustion risks.

### 30.4. Monitoring and Resilience

- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): `histogram_quantile`, latency distributions, and cardinality considerations.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): instrumenting latencies, percentiles, and histograms per registry.
- [OpenTelemetry — Java Instrumentation](https://opentelemetry.io/docs/languages/java/): HTTP/JDBC tracing and context propagation across versions.
- [OWASP — Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): resource exhaustion and resilience concepts; not a replacement for capacity tests.

**Version note:** Tomcat 10.1 docs reflect that release branch and can evolve across patches; PostgreSQL `docs/current` shifts with the latest major version. During incidents, record **exact Tomcat patch, JVM build, JDBC driver/Hikari version, and PostgreSQL major version**, then verify docs before applying attributes or commands. Java/XML/SQL/PromQL snippets here are instructional examples **not executed against a specific live service** during authoring; certain endpoints, metric names, permissions, and test tables are illustrative and must be validated in your real environment.

**Conclusion:** Hung requests in Tomcat are a **cross-layer symptom**, rarely a standalone HTTP Connector bug. One PostgreSQL transaction holding a row lock can stall SQL calls, drain the JDBC pool, saturate Servlet workers, and trigger proxy 504s while JVM CPU stays low. Accurate diagnosis correlates proxy/request IDs with Tomcat Executor metrics, multi-snapshot thread dumps/JFR, Hikari borrow/pending stats, PostgreSQL `pg_stat_activity`, and `pg_blocking_pids` to locate **the first resource failing to release or progress**. Lasting fixes shorten lock and transaction scopes, tune SQL, close connections cleanly, enforce per-layer deadlines and cancellation, cap queues/retries, and build backpressure and idempotency. Blindly raising `maxThreads`, expanding pools, or restarting fleets only masks symptoms while worsening outages. With controlled staging drills, clear dashboards/runbooks, and authorized rollbacks, operations teams recover faster while safeguarding data correctness and availability.
