# Observing the Thread Pool with Fast and Blocking Tasks

Apache Tomcat's thread pool determines how many synchronous requests can be processed simultaneously on a Connector or a shared Executor. When requests finish quickly, worker threads return to the pool to serve subsequent requests. When requests wait on a database, call another HTTP service, hold a lock, or perform a long blocking operation, worker threads remain occupied throughout the wait. If many requests block at once, the pool can exhaust its workers even while CPU stays idle; fast requests then have to wait as well.

This lab creates two endpoints with distinct behaviors, observes the thread pool through JMX, generates controlled load, and correlates metrics with thread dumps. The goal is to distinguish fast-processing load, I/O-blocking load, and worker-thread saturation so you can pick the right direction for investigation and tuning.

## 1. Request Processing Model in Tomcat

With the HTTP NIO Connector, Tomcat tracks many socket connections using a poller. When request data is ready to process, the request is handed to a worker thread. For synchronous Servlets, the worker thread executes the filter chain and servlet, calls business components, writes the response, and only then returns to the pool. If the servlet issues a synchronous JDBC call or waits on a synchronous HTTP client, the worker thread stays held for the duration of that wait.

An idle HTTP keep-alive connection sitting between two requests does not imply an occupied worker thread. NIO can maintain many more connections than worker threads. Therefore, never equate TCP connection counts with requests currently occupying workers.

| Concept | Meaning When Observing |
|---|---|
| `maxThreads` | Maximum worker threads for the Connector or Executor handling requests |
| `currentThreadCount` | Number of worker threads currently present in the pool |
| `currentThreadsBusy` | Number of worker threads actively executing work at sample time |
| `maxConnections` | Maximum concurrent connections the Connector can manage; not the worker thread limit |
| `acceptCount` | Backlog length of connections waiting to be accepted when processing capacity hits limits; exact behavior also depends on OS and Connector |
| `requestCount` | Cumulative requests processed since counter initialization |
| `processingTime` | Cumulative request processing time in milliseconds |
| `maxTime` | Maximum single-request processing time recorded since counter initialization |

`currentThreadsBusy` is an instantaneous gauge. It does not indicate which request holds a thread or how long it has been waiting. Combine it with throughput, client-side latency, application logs, and thread dumps.

## 2. Creating a Fast Endpoint and a Blocking Endpoint

Create a lab-only Servlet. Endpoint `/lab/fast` responds immediately; endpoint `/lab/block?ms=5000` calls `Thread.sleep()` to simulate a synchronous request holding a worker thread for a specified duration. Blocking time is capped at 10 seconds to prevent uncontrolled load.

The example below uses the Jakarta Servlet API, suitable for Tomcat 10.1 and Tomcat 11:

```java
package example.lab;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

@WebServlet(name = "ThreadPoolLabServlet", urlPatterns = "/lab/*")
public class ThreadPoolLabServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {

        String path = request.getPathInfo();
        long delayMs;

        if ("/fast".equals(path)) {
            delayMs = 0;
        } else if ("/block".equals(path)) {
            String rawDelay = request.getParameter("ms");
            try {
                delayMs = rawDelay == null ? 5000L : Long.parseLong(rawDelay);
            } catch (NumberFormatException ex) {
                response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                        "ms must be an integer");
                return;
            }
            if (delayMs < 0 || delayMs > 10000) {
                response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                        "ms must be between 0 and 10000");
                return;
            }
        } else {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return;
        }

        long started = System.nanoTime();
        if (delayMs > 0) {
            try {
                Thread.sleep(delayMs);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                response.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                        "request interrupted");
                return;
            }
        }

        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);
        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().printf(
                "path=%s delayMs=%d elapsedMs=%d thread=%s%n",
                path, delayMs, elapsedMs, Thread.currentThread().getName());
    }
}
```

For Tomcat 9, replace `jakarta.servlet.*` imports with `javax.servlet.*` and use the matching Servlet API version. Deploy the application to a dedicated context, such as `/thread-lab`, and test manually:

```bash
curl -i http://127.0.0.1:8080/thread-lab/lab/fast
curl -i "http://127.0.0.1:8080/thread-lab/lab/block?ms=3000"
```

The blocking endpoint response should take roughly the requested delay plus processing overhead. Including the thread name in the response helps correlate requests with thread names in thread dumps. This endpoint only simulates holding a worker thread; it does not fully reproduce JDBC behavior, network timeouts, or real dependency contention.

**Lab safety boundary:** never deploy this Servlet to production or the public Internet. Run it only on test machines, bound the load, and remove the endpoint when finished. Never allow infinite loops or unbounded client-requested sleep durations.

## 3. Configuring the Thread Pool for Measurement

To make effects easy to observe, the lab configures a small pool of 20 workers. When 20 blocking requests arrive concurrently, `currentThreadsBusy` approaches the limit. This number is solely for testing; never adopt 20 blindly as a production setting.

### Using a Shared Executor

In `conf/server.xml`, declare the Executor before any Connector referencing it:

```xml
<Service name="Catalina">
    <Executor
        name="labExecutor"
        namePrefix="lab-exec-"
        maxThreads="20"
        minSpareThreads="5" />

    <Connector
        executor="labExecutor"
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000"
        maxConnections="1000"
        acceptCount="50" />

    <!-- Your existing Engine and Host configuration goes here. -->
</Service>
```

Keep the existing `Engine` and `Host` structure in the real file; the snippet above only illustrates placement and attributes to inspect. When a Connector uses an Executor, worker limits are configured on the Executor. Do not rely on `maxThreads` on the Connector to control a shared pool.

### Using the Connector's Dedicated Pool

If sharing workers across multiple Connectors is unnecessary, configure directly on the Connector:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="20"
    minSpareThreads="5"
    maxConnections="1000"
    acceptCount="50"
    connectionTimeout="20000" />
```

Pick one approach for the lab. Do not create an Executor while expecting `maxThreads` on the Connector to govern the same pool. After editing `server.xml`, restart Tomcat using your environment's procedure and check logs to confirm the Connector initialized cleanly.

`maxThreads`, `maxConnections`, and `acceptCount` govern different limits. Raising `maxConnections` does not add worker threads. Raising `acceptCount` only permits more waiting connections in certain situations and does not speed up request execution. Overly large queues convert early rejections into prolonged tail latency.

## 4. Observing via JMX

Tomcat exposes MBeans to monitor thread pools and request counters. In a single-machine lab, you can launch `jconsole` or VisualVM under the same OS account running Tomcat and attach to the local JVM process. Local attach is typically more convenient than opening a remote JMX port.

In the MBeans tree, expand the `Catalina` domain and check the following groups. Exact `name` values depend on the protocol handler, port, and Connector naming; the examples below assume an HTTP NIO Connector on port 8080.

| Common MBean | Attributes to Inspect | Usage |
|---|---|---|
| `Catalina:type=ThreadPool,name="http-nio-8080"` | `maxThreads`, `currentThreadCount`, `currentThreadsBusy` | Assess available workers, busy workers, and pool cap |
| `Catalina:type=GlobalRequestProcessor,name="http-nio-8080"` | `requestCount`, `processingTime`, `maxTime`, `errorCount`, `bytesReceived`, `bytesSent` | Track traffic volume, cumulative processing time, and errors |
| `Catalina:type=Executor,name="labExecutor"` | Exposed pool attributes such as `activeCount`, `poolSize`, `maxThreads`, `completedTaskCount` | Observe a shared Executor; exact attribute names depend on version |

If the Connector uses an Executor, observe that Executor's MBean. Certain attributes or ObjectNames may vary by Tomcat version and Connector type. Inspect the MBean descriptor on the live process to verify exposed attributes rather than assuming identical names across versions.

Never expose unauthenticated remote JMX over a network. For remote monitoring, configure authentication, TLS, firewall rules, and access controls per JDK documentation; allow connections only from trusted monitoring systems. Never commit JMX passwords into configuration files.

### Useful Calculations

Sample gauges every 1–5 seconds and record timestamps. For `maxThreads` > 0:

\[
\text{busyRatio} = \frac{\text{currentThreadsBusy}}{\text{maxThreads}} \times 100\%
\]

To calculate throughput over a window, take the delta of two `requestCount` samples:

\[
\text{requestsPerSecond} =
\frac{\Delta \text{requestCount}}{\Delta t_{seconds}}
\]

`processingTime` is a cumulative counter in milliseconds. You can estimate average processing time for requests completed in the window:

\[
\text{meanProcessingMs} =
\frac{\Delta \text{processingTime}}{\Delta \text{requestCount}}
\]

Compute this only when `ΔrequestCount` is positive and both counters come from the same Connector within the same window. This is a windowed mean, not p95 or p99. `maxTime` is typically the maximum since counter reset, so do not treat it as current latency. To observe latency percentiles, collect histogram metrics from the application, reverse proxy, or APM system.

A sustained high `busyRatio` signals shrinking pool headroom, though a single brief spike does not prove an incident. Correlate duration, request rate, latency, and worker stack traces.

## 5. Running Controlled Load Tests

Install a load-testing tool such as `hey` on your lab machine. Run the following commands from a terminal able to reach the application, adjusting URLs for your actual context path.

### Run A — Fast Tasks Only

```bash
hey -n 1000 -c 10 http://127.0.0.1:8080/thread-lab/lab/fast
```

During execution, watch `currentThreadsBusy`, `currentThreadCount`, `requestCount`, and client-side latency. With no slow dependencies, workers return to the pool rapidly; busy worker count rises and falls with load. Do not expect zero busy workers because HTTP parsing and measurement still take time.

### Run B — Blocking Tasks Only

```bash
hey -n 100 -c 20 "http://127.0.0.1:8080/thread-lab/lab/block?ms=5000"
```

With `maxThreads=20`, the first 20 requests can tie up nearly every worker for roughly five seconds. `currentThreadsBusy` approaches 20 and `currentThreadCount` can grow to the cap. Remaining requests must wait to be served or encounter connection and queue limits. Throughput is bounded by worker hold duration rather than CPU speed.

### Run C — Fast Tasks Alongside Blocking Tasks

Start the blocking workload in one terminal:

```bash
hey -n 100 -c 20 "http://127.0.0.1:8080/thread-lab/lab/block?ms=5000"
```

Immediately afterward, run the fast workload in a second terminal:

```bash
hey -n 200 -c 5 http://127.0.0.1:8080/thread-lab/lab/fast
```

Compare the fast endpoint's latency against Run A. When workers are already occupied by blocking requests, fast requests wait even though the fast endpoint needs negligible CPU. This is classic head-of-line waiting at the worker pool layer: quick work is delayed behind requests holding workers.

### Run D — Repeat After Blocking Load Ends

Re-run command A. `currentThreadsBusy` should drop once blocking requests finish, and fast endpoint latency should return near baseline. If busy workers fail to drop, check for unfinished requests, background tasks sharing the Executor, or threads stuck in another dependency.

Record results in the table below instead of relying on a single JConsole screenshot:

| Run | Workload | Peak Busy Threads | Throughput | Fast Endpoint Latency | Notes |
|---|---|---:|---:|---:|---|
| A | `/fast` only | Record value | Record value | Record p50/p95 if available | Baseline |
| B | `/block` only | Record value | Record value | Not applicable | Workers held |
| C | `/block` and `/fast` together | Record value | Record value | Record value | Observe cross-impact |
| D | `/fast` after stopping blocking load | Record value | Record value | Record value | Verify recovery |

Do not treat example configuration numbers as performance targets. Measurements depend on CPU, JDK, Connector configuration, OS, and load tool. Generate only enough load in an isolated environment, cap total request counts, and stop immediately if the lab host affects other systems.

## 6. Correlating Metrics with Thread Dumps

Metrics show that the pool is busy; thread dumps show what workers are doing. Find the Tomcat process PID and run `jcmd` from the matching JDK:

```bash
jcmd <PID> Thread.print -l
```

On Windows, run `jcmd.exe` in PowerShell. If `jcmd` is unavailable, use `jstack -l <PID>`. Take several dumps a few seconds apart while load is active to see whether threads advance or stay on the same stack frame. A single dump is only an instantaneous snapshot.

Look for threads whose names carry your pool prefix, such as `lab-exec-` or `http-nio-8080-exec-`. Match the thread name printed by `/lab/block` to its stack trace.

| Common State or Stack | Interpretation to Verify |
|---|---|
| `TIMED_WAITING` at `Thread.sleep` | Lab endpoint is intentionally holding the worker to simulate blocking |
| `RUNNABLE` in application code or math library | May be consuming CPU; verify with CPU profiling and multiple thread dumps |
| `BLOCKED` entering `synchronized` | Thread is waiting for a monitor; find the monitor holder and contended code |
| `WAITING` or `TIMED_WAITING` at `Future.get`, semaphore, or queue | Worker may be waiting on another task or resource limit |
| Stack inside JDBC driver or socket read | May be waiting on database/network; inspect timeouts, connection pool, and dependency |
| Many threads waiting on a connection pool | Inspect available connections, connection hold time, and transactions |

`RUNNABLE` in a Java thread dump does not always mean continuous CPU usage; certain native or socket calls report `RUNNABLE` depending on JVM and driver. Use CPU profiles, OS metrics, and multiple dumps before concluding. If multiple workers repeat the same stack waiting on the database, raising `maxThreads` may simply pile more concurrent requests onto the database.

## 7. Distinguishing Thread Pool Saturation from Other Bottlenecks

| Observation | Likely Cause | Next Investigation Step |
|---|---|---|
| `currentThreadsBusy` stays near `maxThreads`, latency rises, throughput plateaus | Worker pool saturation | Thread dumps, dependency timings, queues, and which requests hold workers |
| High busy workers, low CPU | Many workers waiting on I/O, locks, or another pool | JDBC, HTTP clients, DNS, file I/O, monitors, and timeouts |
| High busy workers, high CPU | CPU-bound work or GC impact | CPU profile, GC logs, allocations, and hot methods |
| Low busy workers but high client latency | Bottleneck outside worker pool or affecting only a subset of requests | Reverse proxy, network, TLS, client, async completion, and per-route metrics |
| High `currentThreadCount` with low `currentThreadsBusy` | Pool retains idle workers for reuse | Usually normal; check busy ratio and latency |
| `requestCount` rises alongside 5xx errors | Requests arrive but fail during handling | Classify application errors, dependencies, timeouts, and overload rejections |
| Busy drops after load stops but latency fails to recover | Backlog in another layer or unrecovered dependency | Inspect queues, connection pools, circuit breakers, and proxies |

Do not diagnose saturation solely because `currentThreadCount` equals `maxThreads`. A pool may allocate up to the cap and keep threads idle. The stronger signal is `currentThreadsBusy` remaining near the cap alongside rising latency or queuing.

## 8. Testing with Realistic Blocking Dependencies

`Thread.sleep()` reproduces worker holding cleanly, yet production blocks usually happen in dependencies. You can replace the lab endpoint in staging with one of these scenarios:

- **JDBC:** run a query with controlled execution time; record connection borrow time, query duration, and connection return time. Configure query timeouts, transaction timeouts, and connection pool timeouts.
- **HTTP client:** call a mock service configured to respond slowly; set connect timeout, response/read timeout, and an overall deadline. Use a bounded connection pool.
- **Locks:** create contention on a shared lock in an isolated test; capture thread dumps to identify the monitor owner and lock hold duration.
- **File or object storage:** use fixed-size test payloads; measure I/O duration and test timeout/cancellation.

Record resource wait time separately from operation execution time. For JDBC, request duration may include waiting for a connection, database query execution, and response serialization. Looking only at total Servlet duration hides which stage needs optimization.

Set timeouts according to a consistent budget: dependency wait times must be shorter than the request deadline; reverse proxy timeouts must be long enough to deliver controlled error responses without holding connections indefinitely. When a timeout triggers, cancel underlying work if supported by the library and always return connections to the pool in `finally` or equivalent resource management blocks.

## 9. Impact of Servlet Asynchronous Processing

Servlet async lets the container finish the initial servlet invocation without holding the worker thread throughout the entire wait. The application calls `request.startAsync()`, registers a listener, and finishes via `AsyncContext.complete()` or dispatch once results arrive. This helps when requests must wait on asynchronous events.

Async does not automatically turn blocking calls into non-blocking I/O. If the application hands synchronous JDBC or HTTP client calls to another thread and blocks there, that executor's thread is still occupied. With an unbounded executor, thread exhaustion simply moves from Tomcat to another pool. Bound queues, worker counts, wait times, and rejection behavior across every pool.

When using async, measure end-to-end duration from request arrival to response completion. Tomcat's `currentThreadsBusy` may stay low while async requests wait, yet those requests still consume connections, memory, state, and dependency resources. Therefore, monitor thread pool metrics alongside active async requests, timeouts, completions, queues, and connections.

## 10. Evidence-Based Thread Pool Tuning

Do not raise `maxThreads` reflexively when busy ratio rises. First establish whether workers are burning CPU or waiting on dependencies. Adding workers helps when the host has spare CPU and downstream capacity to process more concurrent work; it makes things worse when the database, HTTP service, or connection pool is already saturated.

A systematic approach:

1. Measure baseline under representative load: throughput, p50/p95/p99 latency, busy threads, CPU, heap/GC, and active connections.
2. Use thread dumps or profilers to break down time spent in CPU execution, lock waits, and I/O waits.
3. Inspect downstream limits: JDBC pool size, database connection cap, HTTP client pool, rate limits, and timeouts.
4. Change one parameter at a time in staging. Adjust worker counts in small steps and re-run the same workload.
5. Pick settings yielding stable throughput and latency meeting SLOs, with headroom for spikes and internal tasks.
6. Roll out via canary, watch metrics, and keep configuration rollback ready.

Little's Law helps estimate average concurrent requests: \(L = \lambda W\), where \(L\) is the average number of items in the system, \(\lambda\) is throughput, and \(W\) is average time in the system. This is a steady-state relationship, not a direct formula for `maxThreads`. If dependency wait times rise, concurrent requests needing resources increase even at constant throughput.

Avoid setting arbitrarily large `maxThreads` to mask a slow dependency. Oversized pools raise context-switching overhead, stack memory consumption, concurrent connection counts, and database pressure. Bounded timeouts and backpressure at the right layer are usually far more effective than expanding worker counts without limit.

## 11. Common Measurement Mistakes

- **Generating load and reading metrics on different Connectors:** requests arrive on another port or proxy while you watch the wrong Connector MBean. Verify port, protocol, and ObjectName.
- **Using a shared Executor while watching only the Connector's ThreadPool MBean:** actual workers live in the Executor. Inspect the Executor MBean and verify thread name prefixes in thread dumps.
- **Concluding from a single sample:** `currentThreadsBusy` fluctuates rapidly. Record time series and correlate with latency.
- **Watching only CPU:** workers blocked on sockets or databases still occupy threads despite low CPU.
- **Watching only `maxTime`:** it is a cumulative peak, not current latency or percentiles.
- **Treating `acceptCount` as application thread queue size:** it configures OS/Connector connection backlog, not queued requests inside the app.
- **Overdriving the load generator:** the load tool can exhaust its own CPU, sockets, or ephemeral ports. Monitor the generator host and ramp gradually.
- **Leaving the blocking endpoint deployed after the lab:** simulated delay endpoints can be abused to tie up workers. Remove the code or restrict access afterward.

## 12. Lab Exercise and Completion Criteria

Perform these steps on a dedicated Tomcat instance:

1. Deploy the lab Servlet and verify `/lab/fast` returns immediately while `/lab/block?ms=3000` waits about three seconds.
2. Configure a 20-worker pool and observe the matching Connector or Executor MBean.
3. Run Test A to establish a baseline for the fast endpoint.
4. Run Test B and record when `currentThreadsBusy` approaches `maxThreads`.
5. While Test B runs, execute Test C to compare fast-endpoint latency.
6. Capture at least two thread dumps while workers are busy; locate threads in `Thread.sleep` and match thread names against responses.
7. Wait for load to stop, run Test D, and verify the pool recovers.
8. Experiment with a small pool adjustment in staging, repeat the workload, and evaluate throughput, latency, CPU, and downstream resources together.
9. Remove the lab Servlet or lock down the endpoint when finished.

The lab is complete when you can explain why the fast endpoint slows down when workers are occupied by blocking tasks; distinguish `currentThreadCount`, `currentThreadsBusy`, `maxThreads`, `maxConnections`, and `acceptCount`; read the right MBeans; correlate metrics with stack traces; and propose fixes targeting root causes rather than merely increasing thread counts.

## 13. Operations Checklist

- [ ] Identified the exact Connector, protocol handler, and Executor serving requests.
- [ ] Recorded `maxThreads`, `currentThreadCount`, `currentThreadsBusy`, `maxConnections`, and `acceptCount` in context.
- [ ] Sampled JMX continuously with timestamps and distinguished gauges from cumulative counters.
- [ ] Measured client throughput and latency concurrently with busy thread samples.
- [ ] Captured multiple thread dumps and classified CPU, lock, JDBC, socket, or queue waits.
- [ ] Checked dependency timeouts and limits before increasing worker counts.
- [ ] Evaluated shared Executor impact on any other Connectors.
- [ ] Tested changes in staging with canary/rollback plans.
- [ ] Removed the simulated endpoint or restricted access after the lab.

## References

- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html) — `maxThreads`, `maxConnections`, `acceptCount`, and HTTP Connector configuration.
- [Apache Tomcat 10.1 — Executor](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html) — configuring thread pools shared across Connectors.
- [Apache Tomcat 10.1 — JMX Proxy Servlet](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html#JMX_Proxy_Servlet) — accessing MBeans and Tomcat administrative attributes.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/) — request lifecycle, Servlet asynchronous processing, and Servlet API.
- [Java `Thread` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Thread.html) — thread states, `sleep()`, and interrupt handling.
- [Java `jcmd` documentation](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html) — collecting diagnostics from JVM processes.
