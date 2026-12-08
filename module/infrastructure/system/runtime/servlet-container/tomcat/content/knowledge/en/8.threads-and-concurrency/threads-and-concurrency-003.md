# maxThreads, minSpareThreads, and Choosing Where to Configure

Tomcat processes HTTP requests using worker threads. `maxThreads` sets the upper bound on the number of threads processing requests concurrently; `minSpareThreads` specifies the minimum number of idle threads the pool maintains so they are ready to accept work. These two attributes affect load capacity, latency when traffic rises, and the amount of JVM resources consumed.

Where to configure them depends on how the Connector obtains threads. If the Connector manages its own internal pool, set the attributes on `<Connector>`. If the Connector references a shared `<Executor>`, configure the pool on `<Executor>`; thread attributes on the Connector do not control the pool in use in that case. Choosing the right location is the first step before tuning.

## 1. How Does Tomcat Use Threads to Process Requests?

With a traditional HTTP Connector, Tomcat accepts connections and assigns request-processing work to worker threads. In the synchronous Servlet model, a request typically occupies a worker thread for the duration that the servlet/filter processes that request. The thread may spend time running CPU code, waiting on a database, calling another HTTP service, or waiting on I/O.

A high-level processing flow:

```mermaid
flowchart TD
    A[Client sends request] --> B[HTTP Connector accepts connection]
    B --> C[Request enters processing]
    C --> D{Free worker thread available?}
    D -->|Yes| E[Worker thread processes request]
    D -->|No| F[Wait according to queue and limit mechanism]
    F --> E
    E --> G[Filter and Servlet]
    G --> H[Return response]
    H --> I[Worker thread returns to pool]
```

Thread pools enable reusing threads rather than creating a new thread for each request. Creating threads incurs costs in stack memory, native resources, and scheduling; reusing threads helps Tomcat control thread count and reduce continuous creation/destruction overhead.

The diagram above describes synchronous requests. With Servlet asynchronous processing, an application can call `startAsync()` to return the initial thread to the pool while the request still remains open. When a result is ready, a thread can continue via `dispatch()` or finish via `complete()`. Therefore, the number of open requests does not necessarily equal the number of busy worker threads.

## 2. What Is `maxThreads`?

`maxThreads` is the maximum number of worker threads the pool can use to process requests. When the pool reaches its limit, new work must wait according to the Connector/Executor acceptance and queuing mechanism; if the system remains overloaded, latency increases and connections may be rejected.

Example of a Connector using an internal pool:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxThreads="200" />
```

The value `200` only illustrates syntax, not a recommendation for every system. A request-processing thread consumes stack memory and CPU time; increasing `maxThreads` too high can increase context switching, native memory usage, and the number of concurrent requests contending for databases or downstream services.

`maxThreads` is neither the maximum number of TCP connections nor the maximum requests per second. Throughput depends on processing time, CPU, I/O, dependencies, connection count, request size, and many other limits.

## 3. What Is `minSpareThreads`?

`minSpareThreads` is the minimum number of idle worker threads that the thread pool tries to maintain. These idle threads are already created and ready to accept new requests, helping reduce thread creation latency during sudden traffic spikes.

Example:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxThreads="200"
           minSpareThreads="20" />
```

In the example, the pool may maintain at least 20 idle threads according to the implementation's mechanism. As load rises, the pool can grow active threads up to the maximum limit. When load drops, excess threads above the minimum can be reclaimed according to the pool's idle timeout policy.

`minSpareThreads` is not the minimum number of threads processing requests, not threads reserved exclusively for a single application, and not a guarantee that requests will never wait. If all threads are busy, the idle thread count can be 0 even when `minSpareThreads` is greater than 0; the pool takes time to expand and is still bounded by `maxThreads`.

Setting `minSpareThreads` too high increases permanent threads, stack memory, and scheduling overhead even during low traffic. Setting it too low can force the pool to create more threads as load increases, adding overhead during bursts. Choose a value based on baseline traffic, load variability, and resource allocation capacity.

## 4. Two Places to Configure the Thread Pool

Tomcat supports two common models:

1. **Connector's internal pool:** The Connector creates and manages its own thread pool. Configure `maxThreads`, `minSpareThreads`, and related attributes directly on `<Connector>`.
2. **Shared Executor:** Declare `<Executor>` inside `<Service>`, then have the Connector reference it via the `executor` attribute. Configure the thread pool on `<Executor>`.

Do not configure the same pool in both places expecting the values to add together or override each other. When a Connector references an Executor, `maxThreads` and `minSpareThreads` on the Connector are not used to control that Executor.

## 5. Configuring the Internal Pool on the Connector

If a Connector needs its own pool and does not need to share threads with another Connector, you can place the attributes directly on the Connector:

```xml
<Service name="Catalina">
    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               connectionTimeout="20000"
               maxThreads="200"
               minSpareThreads="20"
               maxConnections="8192"
               acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

In this model:

- `maxThreads` limits the Connector's worker threads.
- `minSpareThreads` specifies the minimum idle thread level.
- `maxConnections` limits the concurrent connections managed by the Connector per the protocol handler.
- `acceptCount` controls the connection backlog waiting when connection handling capacity reaches its limit.

The values in the example are illustrative only. Attribute names, default values, and exact behavior should be verified against the Tomcat version and protocol handler being run.

An internal pool works well when configuration is simple, each Connector has its own thread budget, and there is no need to coordinate a shared pool across multiple endpoints.

## 6. Configuring a Shared Executor in Service

When multiple Connectors need to share one pool, declare `<Executor>` inside `<Service>` and reference it from the Connectors:

```xml
<Service name="Catalina">

    <Executor name="tomcatThreadPool"
              namePrefix="catalina-exec-"
              maxThreads="200"
              minSpareThreads="20"
              maxIdleTime="60000"
              maxQueueSize="500" />

    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="tomcatThreadPool"
               connectionTimeout="20000"
               maxConnections="8192"
               acceptCount="100" />

    <Connector port="8081"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="tomcatThreadPool"
               connectionTimeout="20000"
               maxConnections="4096"
               acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

The Executor is declared before the Connectors that reference it. In the example, both Connectors use the pool named `tomcatThreadPool`; the pool is shared instead of each Connector creating an independent pool.

Important attributes:

| Executor Attribute | Meaning |
|---|---|
| `name` | Name for Connectors to reference via `executor` |
| `namePrefix` | Thread name prefix, useful when reading thread dumps |
| `maxThreads` | Maximum worker threads in the pool |
| `minSpareThreads` | Minimum idle worker threads maintained |
| `maxIdleTime` | Idle time related to reclaiming threads above the minimum, per version unit and semantics |
| `maxQueueSize` | Task queue limit of the Executor |

When a Connector has the `executor` attribute, thread pool attributes such as `maxThreads` and `minSpareThreads` on the Connector do not control the shared pool. Put them on the Executor. Other attributes such as `maxConnections`, timeouts, or TLS still belong to the Connector's scope and retain their own meaning.

A shared Executor helps cap the total number of worker threads across multiple Connectors, but also creates a shared contention domain. If one Connector receives a large burst or long-running requests, it can consume most of the pool's workers and affect traffic on another Connector. Monitor per endpoint and consider separate pools if traffic groups have different isolation requirements.

## 7. Distinguishing Threads, Connections, and Backlog

`maxThreads`, `maxConnections`, and `acceptCount` are often mistaken as three ways to set the same limit. In reality, they manage different resources:

| Parameter | Manages | When the limit is reached |
|---|---|---|
| `maxThreads` | Request-processing worker threads | New work must wait for the pool or be rejected per overload handling |
| `maxConnections` | Concurrent connections managed by the Connector | New connections are limited; wait/rejection behavior also depends on OS and protocol handler |
| `acceptCount` | Backlog of connections waiting to be accepted by the OS on the socket listener | When the backlog is full, new connections may be rejected or time out |
| Executor's `maxQueueSize` | Tasks waiting in the Executor's queue | When the queue is full, task submission may be rejected per Executor policy |

A keep-alive connection may be open without occupying a worker thread while waiting for the next request. Conversely, a synchronously processed request typically holds a worker thread throughout processing. Therefore, connection count can be much larger than thread count.

`acceptCount` is not a servlet request queue. Executor's `maxQueueSize` is also not a TCP backlog. When investigating overload, you must determine whether requests are waiting at the socket layer, Connector, Executor, or application dependencies.

## 8. Choosing `maxThreads` by Workload

There is no single `maxThreads` value suitable for every Tomcat instance. You must look at how much time requests spend running on CPU versus waiting on I/O.

### 8.1. CPU-bound Workload

If requests mainly perform computation, data compression, or image processing, having more threads than CPU cores does not necessarily increase throughput. When there are too many runnable threads, the JVM and OS must share CPU across many tasks, increasing context switching and worsening latency.

For CPU-bound workloads, start with a moderate pool and measure CPU utilization, throughput, and p95/p99 latency. Do not treat core count as a rigid formula; account for JVM, GC, framework threads, and other processes on the machine.

### 8.2. I/O-bound Workload

If requests frequently wait on databases, HTTP services, or file I/O, worker threads may be held while waiting. A pool larger than the core count can increase concurrency within reasonable limits because many threads waiting on I/O do not continuously use CPU.

However, increasing threads only helps if dependencies can handle the corresponding concurrency. If the database connection pool only has 30 connections while Tomcat allows 300 concurrent requests to query the database, many threads will wait to acquire a connection. This increases queue time and memory without increasing database throughput.

### 8.3. Initial Estimation with Little's Law

Little's Law can be used to estimate the average number of requests in the system:

\[
L = \lambda W
\]

Where:

- (L): average number of requests being processed or waiting in the system.
- λ: request arrival rate, in requests/second.
- (W): average time a request spends in the system, in seconds.

For example, an application receives an average of 100 requests/second and each request takes an average of 0.2 seconds. The average number of concurrent requests is approximately:

\[
L = 100 \times 0.2 = 20
\]

For synchronous requests holding a worker for nearly all of that time, an estimate of 20 average busy threads is an initial reference point. In practice, add headroom for bursts, latency variance, and slow requests; also check p95/p99 and dependency pools. Do not take the result 20 as a fixed `maxThreads`.

## 9. Choosing `minSpareThreads` by Baseline Traffic

`minSpareThreads` primarily affects the number of idle threads kept ready. The value should be enough to absorb baseline traffic and short bursts without constantly creating threads, yet not so large as to keep hundreds of idle threads per instance.

Some principles:

- With low and steady traffic, keep a moderate spare level to save resources.
- With traffic having short, frequent bursts, increase just enough so the pool has workers ready when load rises.
- With multiple instances on the same host, calculate the total idle threads across all pools.
- With a shared Executor, configure spare threads on the Executor; do not set them individually on each Connector.
- Observe current thread count and busy thread count before increasing.

Do not confuse `minSpareThreads` with application warm-up. Having threads ready does not mean classes, connection pools, JIT compilation, or application caches are ready. Readiness and warm-up must be designed at the application layer.

## 10. Factors Limiting Safe Thread Count

Before increasing `maxThreads`, check the following limits:

1. **CPU:** Too many runnable threads can increase context switching and CPU contention.
2. **Heap and native memory:** Each Java thread has its own off-heap stack; large thread counts increase native memory usage.
3. **Database pool:** Concurrent requests accessing the database should not far exceed database connection and throughput capacity.
4. **HTTP client pool:** Requests calling other services may queue up if client connection pools are small.
5. **Dependency rate limits:** External services may limit concurrent requests or requests/second.
6. **File descriptors and sockets:** Many connections together with threads put pressure on OS limits.
7. **Timeouts:** Requests waiting too long on dependencies hold workers longer and exhaust the pool.
8. **Instance count:** Total threads across all Tomcat instances must be accounted for on the same machine or node.

For example: if Tomcat has 200 worker threads while the datasource only allows 20 connections, that does not mean 200 requests can effectively query the database simultaneously. You may need semaphores, bulkheads, queues, or business-layer concurrency limits to protect dependencies.

## 11. Monitoring Thread Pools with JMX and Metrics

Useful metrics include:

| Metric | Meaning | Warning signs |
|---|---|---|
| `currentThreadCount` | Number of threads currently in the pool | Growing continuously may reflect pool expanding under load |
| `currentThreadsBusy` | Number of threads actively processing | Staying near `maxThreads` indicates the pool is frequently saturated |
| `maxThreads` | Maximum thread limit | Used to compare busy threads against configuration |
| `connectionCount` | Number of connections being managed | High while busy threads are low may be due to keep-alive or async |
| Request count/processing time | Request volume and processing time | Helps distinguish thread shortage from slow requests/dependencies |
| Queue size/rejected tasks | Tasks waiting and rejected in the Executor | Prolonged queue growth or rejections indicate overload |

Tomcat publishes pool information via JMX MBeans. Specific MBean names depend on the Connector name, Executor, and Tomcat version. If using a shared Executor, observe the Executor's MBean rather than looking only at the Connector's thread pool as in the internal model.

Combine JMX with thread dumps. When `currentThreadsBusy` stays near the limit for a long time, take thread dumps to identify whether threads are running CPU, waiting on the database, waiting on locks, or calling HTTP services. Only increase `maxThreads` once you know where threads are waiting and that dependencies can handle higher concurrency.

## 12. Controlled Tuning Process

A practical process:

1. Determine whether the Connector uses an internal pool or an Executor.
2. Record `maxThreads`, `minSpareThreads`, `maxConnections`, `acceptCount`, and dependency limits.
3. Measure a baseline at normal load and high load: throughput, p95/p99 latency, CPU, heap, threads, queue, database pool, and error rate.
4. Classify workload as CPU-bound, I/O-bound, synchronous, or asynchronous.
5. Change one group of parameters in the right configuration location.
6. Re-run the same workload and compare results.
7. Test behavior when dependencies are slow or unavailable.
8. Document the configuration, rationale for changes, and rollback thresholds.

Do not optimize solely for throughput. If throughput increases while p99 latency, timeout errors, or queue waits spike sharply, the configuration may be pushing too many requests into the system and degrading user experience.

## 13. Examples of Choosing Configuration Location for Two Scenarios

### Scenario A: One Connector, One Dedicated Pool

An instance has only one HTTP Connector and does not need to share a thread pool. You can set `maxThreads` and `minSpareThreads` directly on the Connector:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxThreads="120"
           minSpareThreads="15" />
```

### Scenario B: HTTP and HTTPS Sharing a Pool

A Service has an internal HTTP Connector and a direct HTTPS Connector. If both can share a worker budget, create an Executor and have both Connectors reference it:

```xml
<Service name="Catalina">
    <Executor name="sharedPool"
              namePrefix="shared-exec-"
              maxThreads="240"
              minSpareThreads="25" />

    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="sharedPool" />

    <Connector port="8443"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="sharedPool"
               SSLEnabled="true">
        <SSLHostConfig>
            <Certificate certificateKeystoreFile="/etc/tomcat/tls/server.p12"
                         certificateKeystoreType="PKCS12" />
        </SSLHostConfig>
    </Connector>
</Service>
```

The example illustrates how to reference the pool; TLS configuration and other network attributes must be completed according to the environment. If HTTPS traffic has markedly different characteristics or requires guaranteed dedicated resources, using separate pools can be easier to control.

## 14. Common Issues and Investigation Steps

| Symptom | Possible Cause | What to check |
|---|---|---|
| Increasing `maxThreads` does not increase throughput | Database or downstream is saturated; CPU-bound workload | Check thread dumps, CPU, datasource pool, and dependency latency |
| Busy threads always near the limit | Slow requests, long timeouts, or pool too small for load | Analyze stack traces, processing time, and concurrent requests |
| Thread count high despite low traffic | High `minSpareThreads` or many pools/instances | Check each Connector/Executor and total JVM threads |
| Setting `maxThreads` on Connector has no effect | Connector is referencing an Executor | Move configuration to `<Executor>` and inspect runtime MBeans |
| Two Connectors affect each other | Sharing the same Executor | Monitor traffic per Connector, split pools, or limit concurrency |
| Requests wait even though connections remain | Worker pool saturated or Executor queue full | Check busy threads, queue size, and rejected tasks |
| Thread creation errors or native memory shortage | Too many threads, large stack size, or OS limits | Check thread count, native memory, process/thread limits |
| Latency rises when queue is large | Queue holds requests longer than processing capacity | Reduce admission/concurrency, protect dependencies, adjust queue policy |

When deep investigation is needed, collect multiple thread dumps spaced a few seconds apart. If threads repeatedly show the same stack in a waiting state, you can identify the bottlenecked dependency or lock. If threads continuously execute CPU work, inspect profiling and algorithms before expanding the pool.

## 15. Production Checklist

- Determine whether the Connector uses an internal pool or references an Executor.
- Set `maxThreads` and `minSpareThreads` in the correct configuration location.
- Do not confuse worker thread count with TCP connections or backlog.
- Choose `maxThreads` based on workload and CPU/dependency limits.
- Choose `minSpareThreads` based on baseline traffic and the cost of keeping idle threads.
- Calculate total threads and native memory when there are multiple Connectors or instances.
- If using a shared Executor, assess the risk of one traffic type consuming the entire pool.
- Monitor busy threads, current thread count, queue, rejected tasks, and latency.
- Set timeouts on database/HTTP clients so workers are not held indefinitely.
- Benchmark with representative load and check p95/p99, error rate, CPU, GC, and dependency pools.
- Document the baseline, rationale for changes, and rollback plan.

## 16. Knowledge Self-Check

1. What does `maxThreads` limit, and why is it not synonymous with `maxConnections`?
2. Is `minSpareThreads` the minimum number of workers actively processing requests? Explain.
3. When a Connector references an Executor, where should `maxThreads` and `minSpareThreads` be configured?
4. What are the benefits and risks of two Connectors sharing one Executor?
5. Why can increasing `maxThreads` make the database slower?
6. Use Little's Law to estimate concurrent requests when an application receives 80 requests/second with an average processing time of 0.25 seconds.
7. If `currentThreadsBusy` frequently equals `maxThreads`, what data should be gathered before raising the limit?
8. Why can an overly high `minSpareThreads` waste resources on a machine running multiple Tomcat instances?

## 17. Conclusion

`maxThreads` controls the maximum number of worker threads; `minSpareThreads` keeps a baseline of idle workers ready to accept requests. If a Connector uses an internal pool, configure both attributes on the Connector. If a Connector references an Executor, configure them on the Executor and evaluate sharing impacts across Connectors. Choose values based on processing time, I/O wait ratio, CPU, database pools, native memory, and instance count. Monitor busy threads, queues, and latency, then benchmark each change to ensure the system increases serving capacity without pushing overload onto dependencies.
