# Connector Thread Pool and Shared Executor

Tomcat handles concurrent requests using worker threads. When an HTTP request enters a Connector, the I/O components accept the socket and hand the processing work off to a thread in a pool. That thread reads and parses the request, invokes Catalina, runs Filters/Servlets or controllers, and produces the response. If the application processes synchronously, the worker is typically held until the request completes.

Each Connector can use its own internal thread pool or reference an **Executor** declared in the Service. An Executor can be shared by multiple Connectors. This choice affects concurrency limits, load isolation between ports, and how thread saturation is investigated.

In Tomcat operations, distinguish:

- **maxThreads:** limits the number of worker threads processing work concurrently in the respective pool.
- **maxConnections:** limits the number of connections managed by the Endpoint; this is not the number of concurrent requests.
- **acceptCount:** socket-level connection backlog waiting when the Endpoint reaches its connection limit; this is not the Executor's task queue.
- **maxQueueSize:** limits the number of tasks waiting in the queue of `StandardThreadExecutor` when using that Executor.

These limits belong to different layers. Increasing one limit does not automatically increase the capacity of the other layers.

## 1. Where Does the Thread Pool Sit in the Request Flow?

With the NIO Connector, the Acceptor accepts new TCP connections, the Poller monitors I/O events, and then `SocketProcessor` is executed by a worker thread. The worker calls the Protocol Processor to parse HTTP and passes the request through the Coyote Adapter into Catalina.

~~~text
Client
  |
  v
Connector / Endpoint
  |
  +-- Acceptor: accept TCP connection
  |
  +-- Poller: monitor socket readiness
          |
          v
      SocketProcessor
          |
          v
      Executor / Thread pool
          |
          v
      Protocol Processor
          |
          v
      Coyote Adapter
          |
          v
      Catalina: Engine -> Host -> Context -> Wrapper
          |
          v
      Filter -> Servlet / Controller -> Application
~~~

A thread pool enables thread reuse instead of creating a new thread for each request. Reusing threads reduces thread creation/destruction overhead while allowing you to limit concurrent work to protect CPU, heap, and dependencies.

For synchronously processed requests, the worker typically remains tied to the request while the servlet runs. If the servlet calls a database or external API in a blocking manner, the worker remains held during that wait. When the request finishes, the worker returns to the pool to accept another task.

Not every TCP connection permanently holds a worker thread. With NIO, idle keep-alive sockets are usually monitored by the Poller and do not continuously occupy a worker. Therefore, the number of connections can exceed the number of worker threads. This differs from older blocking models where a thread could stay attached to a connection much longer.

## 2. The Connector's Default Pool

If a Connector does not reference an external Executor, Tomcat uses the Endpoint's internal execution mechanism. A Connector can configure attributes such as:

- **maxThreads:** maximum number of request-processing threads in the internal pool.
- **minSpareThreads:** minimum number of idle threads the pool tries to maintain according to the implementation's mechanism.
- **maxQueueSize:** task queue limit if supported by the corresponding Endpoint/implementation.

Attribute names, defaults, and levels of support can vary across Tomcat versions and Connector types. Check the documentation for your exact version rather than copying a default from another environment.

Example of an HTTP/1.1 NIO Connector with an internal pool:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="25"
    maxConnections="8192"
    acceptCount="100"
    connectionTimeout="20000"
    keepAliveTimeout="15000" />
~~~

The example above only illustrates configuration syntax. Having 200 workers does not mean Tomcat can only accept 200 TCP connections. The NIO Endpoint can manage many more connections, while up to 200 workers process tasks concurrently according to the configured pool. Actual outcomes also depend on other limits, workload, version, and OS configuration.

### When to Use an Internal Pool?

An internal pool is appropriate when:

- There is only one Connector or Connectors need separate thread isolation.
- Load differs significantly across ports and requires separate tuning.
- You want a simple configuration without a shared pool.
- You need to prevent one Connector from consuming all worker capacity of another Connector.

The downside is that each Connector may maintain its own pool, leading to a high total thread count if there are many Connectors. When multiple Connectors serve a similar workload, a shared Executor can reduce the number of pools to manage.

## 3. What Is an Executor?

Tomcat provides the **Executor** component to manage a thread pool that can be referenced by Connectors. The commonly used implementation is `StandardThreadExecutor`, which implements Tomcat's `Executor` interface and Java's task execution mechanism.

An Executor has a lifecycle managed by Tomcat and can be declared inside a Service. A Connector sets its `executor` attribute to the name of the Executor it wants to use. One Executor can be referenced by multiple Connectors in the same configuration, so total worker capacity is shared.

Example:

~~~xml
<Service name="Catalina">
    <Executor
        name="tomcatWorkerPool"
        namePrefix="tomcat-worker-"
        maxThreads="200"
        minSpareThreads="25"
        maxQueueSize="1000" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="tomcatWorkerPool"
        maxConnections="8192"
        acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Hosts -->
    </Engine>
</Service>
~~~

The Executor must be declared before the Connectors that reference it in the Service configuration. The name in the `executor` attribute must match the Executor's name exactly.

When a Connector uses an external Executor:

- The Connector's worker tasks are submitted to the referenced pool.
- `maxThreads` and `minSpareThreads` of the pool are controlled at the Executor.
- Internal thread pool attributes on the Connector are no longer what control the shared pool.
- Connector-specific connection attributes such as `port`, `maxConnections`, `acceptCount`, and timeouts still belong to that Connector.

This creates a clear boundary: the Executor manages worker capacity; each Connector still manages its own listener, connections, and protocol policies.

## 4. Sharing One Executor Across Multiple Connectors

A Service can have both an HTTP Connector and an HTTPS Connector referencing the same Executor:

~~~xml
<Service name="Catalina">
    <Executor
        name="sharedWorkerPool"
        namePrefix="shared-http-"
        maxThreads="250"
        minSpareThreads="30"
        maxQueueSize="1500" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="sharedWorkerPool"
        maxConnections="6000" />

    <Connector
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true"
        executor="sharedWorkerPool"
        maxConnections="6000" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Hosts -->
    </Engine>
</Service>
~~~

In this example, the two Connectors can both submit tasks to a pool with a maximum of 250 worker threads. This is the total limit of the Executor, not 250 threads per Connector. If HTTP and HTTPS are busy at the same time, they compete for those workers.

### Benefits of a Shared Executor

- Reduces the number of independent pools and simplifies thread management.
- Allows sharing worker capacity across multiple Connectors with fluctuating load.
- Avoids situations where one Connector holds many idle threads while another Connector runs short on workers.
- Centralizes pool observability and sets an overall processing limit.

### Risks of Sharing

- A Connector with high request volume or slow requests can consume most of the workers.
- An incident or traffic spike on one port can affect the remaining Connectors.
- Hard to guarantee a dedicated service level for critical traffic without prioritization or isolation mechanisms.
- A shared queue can force requests from a lightly loaded Connector to wait behind tasks from an overloaded Connector.

If public traffic and administrative traffic have different availability requirements, using a single shared pool can create contention. When isolation is needed, you can create separate Executors per Connector group or separate Tomcat instances. The choice depends on operational requirements and load levels.

## 5. Key Attributes of StandardThreadExecutor

Common attributes used to configure an Executor:

| Attribute | Meaning |
|---|---|
| `name` | Executor name for Connectors to reference |
| `namePrefix` | Prefix for worker thread names, useful when reading thread dumps |
| `maxThreads` | Maximum number of worker threads in the pool |
| `minSpareThreads` | Minimum number of idle worker threads the pool tries to maintain |
| `maxQueueSize` | Maximum number of tasks that can wait in the queue |
| `maxIdleTime` | Time an excess thread above the minimum can stay idle before being reclaimed |
| `prestartminSpareThreads` | Whether to pre-create minimum threads when the Executor starts |
| `threadPriority` | Thread priority per JVM mechanism |
| `daemon` | Whether to create worker threads as daemon threads |

Defaults and valid values depend on the Tomcat version. Example configurations should be verified against the documentation for the Tomcat version in use.

### maxThreads

`maxThreads` limits how many tasks can run concurrently in the pool. If set too low, requests have to wait even though CPU and dependencies still have capacity. If set too high, many requests can simultaneously contend for CPU, heap, locks, or database connections, increasing latency and overloading downstream services.

### minSpareThreads

`minSpareThreads` keeps a baseline of idle workers ready to respond quickly when requests arrive. Setting it too high increases permanent threads and stack memory; setting it too low may force the pool to create additional threads when load rises.

### maxQueueSize

`maxQueueSize` limits the number of tasks accepted to wait when workers cannot handle them immediately. A large queue absorbs short bursts, but can also make requests wait a long time, increasing latency and tying up associated resources.

An unbounded queue can mask insufficient processing capacity. When the task arrival rate persistently exceeds the completion rate, the backlog grows until memory or timeouts become an issue.

### maxIdleTime

`maxIdleTime` controls how long threads above the minimum can remain alive while idle before being reclaimed. An appropriate value balances burst responsiveness against the cost of maintaining threads.

## 6. Distinguishing maxThreads, maxConnections, acceptCount, and maxQueueSize

These are the four parameters most frequently confused when tuning Tomcat:

| Parameter | Layer | What does it limit? | When the limit is reached |
|---|---|---|---|
| `maxConnections` | Connector / Endpoint | Concurrent connections managed | New connections may wait in backlog or be rejected depending on OS and config |
| `acceptCount` | Socket listen backlog | Connections waiting to be queued by the OS when unable to accept more | Clients may wait, time out, or be rejected when backlog is full |
| `maxThreads` | Executor or internal pool | Concurrent tasks processed by worker threads | New tasks may have to wait in the queue |
| `maxQueueSize` | Executor queue | Tasks waiting for execution | Tasks may be rejected when the queue is full |

An example:

- Tomcat manages 5,000 TCP connections thanks to NIO.
- Only 200 worker threads are configured to process tasks.
- Hundreds of requests may be waiting or being processed across various stages.
- If all 200 workers are busy and the queue has reached `maxQueueSize`, new tasks cannot be accepted into the queue.
- If `maxConnections` is reached, new connections may have to wait in the backlog or be rejected.

These limits do not add up to a single number. They control different types of resources and must be monitored separately.

## 7. What Happens When the Pool or Queue Saturates?

Suppose a pool has 100 workers. If 100 requests are running concurrently and each takes 2 seconds, subsequent requests may have to wait for a free worker. If the wait time exceeds the client or proxy timeout, users will see slow requests or timeout errors even though the Tomcat process is still alive.

When the queue is full, the Executor may reject tasks. Client-side symptoms depend on timing and how the Connector handles errors: the connection may be closed, the request may receive an incomplete response, or the proxy may record an upstream error. Correlate Tomcat logs, queue metrics, rejected tasks, and proxy logs to identify where requests terminate.

Common causes:

- Slow requests due to database queries, locks, or external APIs.
- An endpoint consuming high CPU or holding workers for a long time.
- Database connection pool smaller than the number of requests needing concurrent access.
- Retries increasing the request rate while a dependency is failing.
- `maxThreads` too low for the required concurrency.
- `maxQueueSize` too large, causing requests to pile up and time out late.
- One Connector sharing an Executor consuming most of the pool's capacity.

Do not handle saturation by increasing both `maxThreads` and `maxQueueSize` at the same time. If the root cause lies in the database or an external API, doing so can push even more work downstream and widen the outage.

## 8. Sizing the Thread Pool by Workload

There is no single right `maxThreads` number for every application. Concurrency must be estimated from traffic rate, processing time, and wait ratio.

A useful relationship is Little's Law:

\[
L = \lambda \times W
\]

Where:

- **L** is the average number of requests currently in the system.
- **λ** is the request arrival rate, in requests/second.
- **W** is the average time a request spends in the system, in seconds.

For example, a system receives 80 requests/second and average processing time is 0.5 seconds:

\[
L = 80 \times 0.5 = 40
\]

On average, about 40 requests are in the system. This is the steady-state average concurrency; it does not directly dictate `maxThreads`. You must factor in bursts, tail latency, blocking request ratio, CPU, instance count, queues, and dependency capacity.

### Steps to Choose Configuration

1. Measure request rate by endpoint and by Connector.
2. Measure p50, p95, p99 latency and application processing time.
3. Determine the ratio of CPU-bound time versus I/O wait time.
4. Measure connection pools, database throughput, and allowable downstream concurrency.
5. Choose an initial `maxThreads` based on CPU and dependency capacity, then load test.
6. Set a finite `maxQueueSize` matching acceptable user wait time.
7. Observe busy threads, queue length, rejected tasks, latency, and error rate.
8. Adjust one parameter at a time and re-measure under the same workload.

For CPU-bound tasks, having many times more workers than usable cores usually does not increase throughput and can increase context switching. For I/O-bound tasks, more workers than cores may be needed because many threads wait on I/O; however, the count is still bounded by database pools, API quotas, memory, and timeouts.

### Do Not Let the Thread Pool Exceed Database Capacity

Suppose Tomcat has 300 workers while the DataSource only has 40 connections. If most requests need the database, many workers will wait for a connection. Increasing workers to 600 may simply increase the number of waiting threads and memory consumption.

Consider:

- Number of concurrent requests actually accessing the database.
- Connection pool size and connection hold time.
- Query latency, locks, and transaction duration.
- Total connections from all Tomcat instances to the database.
- Connection limits of the database and other applications.

The thread pool and connection pool are independent mechanisms with coupled capacity. Set application concurrency limits so downstream services are not pushed beyond their serving capacity.

## 9. Examples of Configuring Multiple Connectors with Dedicated vs. Shared Pools

### A Dedicated Pool per Connector

If the `executor` attribute is not set, each Connector can use its internal pool:

~~~xml
<Service name="Catalina">
    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        maxThreads="150"
        maxConnections="5000" />

    <Connector
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true"
        maxThreads="100"
        maxConnections="3000" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Hosts -->
    </Engine>
</Service>
~~~

HTTP and HTTPS have separate internal pools, allowing different worker limits. In exchange, potential total workers equal the sum of the pools, not a single shared limit.

### A Shared Pool

~~~xml
<Service name="Catalina">
    <Executor
        name="commonPool"
        namePrefix="catalina-common-"
        maxThreads="220"
        minSpareThreads="30"
        maxQueueSize="1200" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="commonPool"
        maxConnections="5000" />

    <Connector
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true"
        executor="commonPool"
        maxConnections="3000" />

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Hosts -->
    </Engine>
</Service>
~~~

Both Connectors share up to 220 workers. This configuration simplifies overall pool management but does not provide separate quotas per Connector. If HTTPS receives heavy load, it can consume workers and force HTTP to wait, and vice versa.

## 10. Asynchronous Servlets and Thread Pools

Servlet asynchronous processing allows the application to release the initial worker while waiting for work to complete. A Servlet can call `startAsync`, after which an application executor performs the background task and finally calls `dispatch` or `complete`.

This does not mean background work is free or needs no limits:

- An application executor is a separate pool from the Connector's Executor, unless explicitly configured to integrate.
- Creating a new thread per task can exhaust memory and the scheduler.
- Background task queues must have bounds and a rejection policy.
- `AsyncContext` must be properly completed or timed out.
- If the background task calls a database, you still must account for connection pools and downstream capacity.

Conceptual example:

~~~java
@WebServlet(urlPatterns = "/report", asyncSupported = true)
public class ReportServlet extends HttpServlet {
    private ExecutorService reportExecutor;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext async = request.startAsync();
        reportExecutor.execute(() -> {
            try {
                String result = buildReport();
                HttpServletResponse asyncResponse =
                    (HttpServletResponse) async.getResponse();
                asyncResponse.setContentType("text/plain;charset=UTF-8");
                asyncResponse.getWriter().write(result);
            } catch (Exception ex) {
                async.getRequest().getServletContext()
                    .log("Unable to build report", ex);
                HttpServletResponse asyncResponse =
                    (HttpServletResponse) async.getResponse();
                if (!asyncResponse.isCommitted()) {
                    asyncResponse.setStatus(
                        HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
                }
            } finally {
                async.complete();
            }
        });
    }
}
~~~

This is only a conceptual example illustrating `AsyncContext`; production code must handle exceptions, response state, timeouts, thread safety, encoding, and complete Executor lifecycle management. Do not create or leave an Executor un-shut down when the application stops. Also avoid writing to the response after an async request has timed out or completed.

## 11. Monitoring and Diagnosing Thread Pools

When inspecting a thread pool, combine pool metrics with latency and dependencies. A pool with 100 busy threads is not necessarily an error if `maxThreads` is 500 and latency is stable; a pool with 50 busy threads may already be saturated if `maxThreads` is 50 and the queue is growing continuously.

Metrics to monitor:

| Metric | Question to answer |
|---|---|
| `currentThreadCount` / `poolSize` | How many worker threads currently exist? |
| `currentThreadsBusy` / `activeCount` | How many workers are actively processing tasks? |
| `maxThreads` | What is the pool limit? |
| `queueSize` | How many tasks are waiting? |
| `maxQueueSize` | Is the queue approaching its limit? |
| `completedTaskCount` | How many tasks did the pool complete in the interval? |
| `rejected tasks` | Are tasks being rejected because the pool/queue cannot accept more? |
| `request latency` | How slow are requests and which percentiles are rising? |
| `downstream wait` | How long are workers waiting on databases/APIs/locks? |

Tomcat can expose information via JMX. Specific MBean names and attributes depend on the version and pool type; there are usually MBeans for the Executor or ThreadPool. You can use JConsole, VisualVM, or JMX-integrated monitoring systems to observe them.

Thread dumps help understand what workers are doing:

~~~bash
jcmd <pid> Thread.print
~~~

Replace `<pid>` with the Tomcat JVM PID. When investigating prolonged incidents, capture several thread dumps spaced shortly apart and compare:

- Many threads waiting on the same JDBC pool: suspect connection shortage or slow queries.
- Many threads waiting on a monitor: possible lock contention.
- Many threads in `RUNNABLE` state with high CPU: inspect CPU-bound code, loops, or serialization.
- Many threads waiting on sockets/APIs: check timeouts, network, and dependencies.
- Many busy workers but low queue: tasks may be running slowly or task arrival has not exceeded capacity yet.

Do not draw conclusions from thread names alone. A thread dump is a point-in-time snapshot; correlate stack traces, metrics, logs, and timestamps.

## 12. Scenario: One Connector Bottlenecks a Shared Pool

Suppose a Service has two Connectors:

- Internal HTTP serving health checks and administrative APIs.
- Public HTTPS serving end users.

Both reference an Executor with `maxThreads` set to 200. During peak hours, HTTPS traffic surges. Several endpoints run slow report queries, holding many workers while waiting on the database. Health checks and admin APIs share the same pool and therefore also have to wait, even though they themselves are very lightweight.

Investigation:

1. JMX shows busy threads near 200 and a growing queue.
2. Access logs show high latency concentrated on several HTTPS reporting endpoints.
3. Thread dumps show many workers waiting to acquire connections or waiting on queries.
4. Database metrics show the pool/DB is saturated.
5. Health check requests are slow because they share the Executor, not because the health endpoint itself does heavy work.

Remediation options include optimizing queries and transactions, limiting concurrency of reporting endpoints, sizing the DataSource to database capacity, and separating an Executor for admin traffic if health checks must be protected. Simply increasing `maxThreads` may increase the number of concurrent requests waiting on the database.

## 13. Common Mistakes

**Confusing maxConnections with maxThreads.** NIO can hold many idle connections without needing one worker per connection. Monitor connections and busy threads separately.

**Confusing acceptCount with the Executor queue.** `acceptCount` is a socket-level backlog; `maxQueueSize` is the task queue in the thread pool. The two parameters protect different layers.

**Setting maxThreads very high to increase throughput.** If CPU or the database is already saturated, more workers can increase contention, context switching, and requests waiting downstream.

**Using a shared Executor without considering load isolation.** A high-traffic Connector can consume shared capacity and impact another Connector.

**Setting the queue too large to avoid rejected tasks.** A large queue can turn transient overload into prolonged wait times, causing request timeouts and consuming memory.

**Looking only at thread counts without inspecting stacks.** Busy threads could be executing CPU work, waiting on the database, waiting on locks, or waiting on the network. Each cause requires a different fix.

**Forgetting application-owned Executors.** Thread pools created by the application for `AsyncContext` or background tasks are not automatically bounded by the Connector's pool. Manage their lifecycle and limits separately.

## 14. Design and Operations Checklist

1. Determine whether each Connector uses an internal pool or references an Executor.
2. If using a shared Executor, identify all Connectors sharing that pool.
3. Verify `maxThreads`, `minSpareThreads`, `maxQueueSize`, and `maxIdleTime` of the actual pool in use.
4. Verify `maxConnections` and `acceptCount` individually on each Connector.
5. Measure request rate, latency, and proportion of blocking requests.
6. Cross-check worker concurrency against DataSource, database, and external API limits.
7. Monitor busy threads, queue, completed tasks, rejected tasks, and thread dumps.
8. Consider separate pools if traffic isolation or protection of critical endpoints is needed.
9. Adjust one parameter at a time based on workload testing, not a default guess.
10. Re-verify latency, throughput, error rate, CPU, heap, and dependencies after every tuning change.

## Conclusion

A Connector can use an internal thread pool or reference an Executor managed by the Service. A shared Executor lets multiple Connectors share an overall worker limit, improving resource utilization while also introducing contention and cross-port impact. In operations, distinguish `maxThreads`, `maxConnections`, `acceptCount`, and `maxQueueSize`; measure busy workers, queues, request latency, and dependency wait times. Good thread pool configuration balances Tomcat's processing capacity with CPU, memory, databases, and backend services while ensuring proper isolation across traffic types.
