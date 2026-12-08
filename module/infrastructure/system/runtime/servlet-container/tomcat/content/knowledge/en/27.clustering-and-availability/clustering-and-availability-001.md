# Scale Up, Scale Out, and Single-Instance Limits

Apache Tomcat can run a Java web application as **a single JVM on one host**, multiple JVMs on the same machine, or multiple instances across different machines/containers. As traffic grows, two common scaling approaches are **scale up (vertical scaling)**: allocating more resources to the existing instance; and **scale out (horizontal scaling)**: adding instances to distribute load. Both can improve throughput, but neither automatically guarantees high availability.

No matter how much CPU/RAM a Tomcat instance is given, it can still be constrained by **the JVM, Connector, Executor, GC, file descriptors, database pool, network**, or a shared dependency. Conversely, a cluster of 10 Tomcat nodes cannot safely handle 10 times the transaction volume if all of them share a database hitting its I/O or lock contention limit. If the application stores `HttpSession` in node memory, adding a load balancer can even cause login loss when requests move between nodes.

In the **Clustering and Availability** chapter of the Tomcat architecture/operations learning module, this lesson focuses on **scale up, scale out, and single-instance limits**. The goal is not to label one model as "best", but to identify **the actual bottleneck**, design fault tolerance, and choose a configuration that can be measured, load-tested, deployed, and rolled back safely.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between vertical scaling, horizontal scaling, availability, and fault tolerance.
2. Identify the practical limits of a single Tomcat JVM: CPU, heap, native memory, threads, connections, buffers, FDs, and downstream dependencies.
3. Understand why `maxThreads` and `maxConnections` do not equate to the number of requests currently being processed.
4. Estimate a node's serving capacity using throughput, latency, resource utilization, and Little's Law.
5. Calculate cluster capacity in **N-1** scenarios, rollouts, zone outages, and shared resource bottlenecks.
6. Design load balancers, health/readiness checks, routing, retries, and graceful draining.
7. Choose a session management strategy when scaling out: stateless, sticky sessions, replication, or an external session store.
8. Recognize the specific limits of WebSocket, HTTP/2, long-polling, and background jobs.
9. Evaluate autoscaling without overloading the database or downstream services.
10. Plan load tests, failure tests, canary rollouts, monitoring, and production runbooks.

## 2. Scale Up, Scale Out, and High Availability Are Not Synonymous

| Concept | Action | Primary Effect | Does Not Automatically Solve |
|---|---|---|---|
| **Scale up** | Add CPU/RAM/IOPS or upgrade the VM for an instance | Increases capacity on a single process/machine | Single point of failure, release bugs |
| **Scale out** | Add Tomcat instances/nodes | Distributes load; can increase throughput and redundancy | DB bottlenecks, shared state, retry storms |
| **High availability (HA)** | Eliminate/reduce single points of failure; shift load on failure | Reduces downtime | Does not guarantee unlimited throughput |
| **Fault tolerance** | The system continues serving when a component fails according to the designed scenario | Survives faults within a defined failure domain | Does not eliminate simultaneous/correlated failures |
| **Disaster recovery (DR)** | Recover after a major region/site outage | Reduces disaster RTO/RPO | Does not replace day-to-day HA |

A 64-vCPU Tomcat machine can be faster than an 8-vCPU machine for suitable workloads, yet it remains **a single point of failure**. Two JVMs placed on the same host may allow one JVM to restart while the other keeps running, but **cannot survive a host or node power failure**. Two nodes on separate hosts but in the same zone, sharing the same database, storage, or ingress, may still share common points of failure.

HA must be defined by a **specific failure model and SLO**, not merely by the number of JVMs.

## 3. Single-Instance and Multi-Instance Cluster Diagrams

```mermaid
flowchart TB
  subgraph Single["Scale up: a single Tomcat JVM"]
    U1[Clients] --> T1[Large Tomcat instance]
    T1 --> DB1[(Database)]
  end
  subgraph Cluster["Scale out: multiple Tomcat JVMs"]
    U2[Clients] --> LB[Reverse proxy / Load balancer]
    LB --> A[Tomcat A]
    LB --> B[Tomcat B]
    LB --> C[Tomcat C]
    A --> DB2[(Shared database)]
    B --> DB2
    C --> DB2
  end
```

The cluster on the right introduces additional requirements:

- The load balancer must know which instance is **ready to receive requests**.
- The application must handle state/session when requests move to another instance.
- Multiple instances simultaneously open JDBC connections, increasing load on the database.
- Logging, metrics, secrets, configuration, certificates, and releases must remain consistent.
- When one node fails, the remaining two nodes need enough capacity to absorb the remaining traffic.
- A standalone database or reverse proxy can still be a single point of failure.

Scale out is only truly effective when **each node can process a relatively independent slice of work** and dependencies are not saturated.

## 4. What Is a Tomcat Instance Really?

In operations, "a Tomcat instance" is usually **a Tomcat JVM with a `CATALINA_BASE` configuration**, its Service/Connector/Engine/Host/Context hierarchy, and its set of applications. It can be deployed as:

- One Tomcat JVM for one WAR.
- One Tomcat JVM running multiple WARs/Contexts.
- Multiple Tomcat JVMs on the same physical host/VM with separate ports and `CATALINA_BASE` directories.
- One Tomcat JVM per container/pod.
- Embedded Tomcat inside a Java application, typically with its lifecycle managed by a framework.

Each JVM has its own resources: heap, GC, classloaders, TCP listeners, worker pools, and DataSources configured per process/Context.

**Two WARs inside the same JVM are not two independent Tomcat instances.** If the process suffers a severe `OutOfMemoryError` or JVM crash, both WARs can lose availability.

## 5. Scale Up: Increasing the Power of a Single Instance

Vertical scaling approaches can include:

1. Allocating more CPU/vCPU or raising CPU quotas/container requests and limits.
2. Allocating more RAM and adjusting `-Xmx`/heap ergonomics after budgeting native memory.
3. Increasing network throughput or improving storage latency if the workload is I/O-dependent.
4. Optimizing JVM GC/JDK, Servlet logic, SQL, serialization, and caching.
5. Tuning the Tomcat Connector/Executor and JDBC connection count **based on metrics**.
6. Offloading heavy background workloads to a worker process if they compete with HTTP requests for resources.

Advantages: fewer distributed components; no immediate need to handle cross-node sessions and load balancing. It can fit small systems with a strong database and modest availability requirements.

Limitations: hardware/VM ceilings, cost step-ups, large GC/native memory footprints, restart/heap warm-up time, difficulty shifting load when a machine fails, and **a single point of failure for all traffic**.

**Increasing `-Xmx` does not mean increasing throughput** if the real bottleneck is waiting on the database. Adding vCPUs also does not help if a lock or synchronized bottleneck restricts the code to running effectively on a single core.

## 6. Scale Out: Adding Independent Instances Behind a Load Balancer

In horizontal scaling, each node receives a share of requests. The prerequisite is that the application **can run in parallel**:

- Does not rely on local files or static mutable state existing only on one JVM.
- Has an appropriate `HttpSession` and authentication strategy.
- Database write operations have proper transaction/idempotency semantics.
- Scheduled tasks have mechanisms to prevent unintended duplicate execution.
- Uploaded files are placed into shared object storage or a consistently designed storage system.
- Cache invalidation, routing, and version rollouts are accounted for.
- Readiness/health checks accurately reflect the node's ability to serve.

For example, an order creation request goes to Tomcat A, and an order read request goes to B. If the data has been committed to a shared DB and B reads consistently from the DB, both requests can work normally. However, if A keeps the newly created order in an **in-memory map** without writing to a shared store, B cannot see it.

The ability to scale out starts with **state architecture**, not merely increasing the pod count.

## 7. Resource Limits of a Single Tomcat Instance

| Resource | How the Bottleneck Manifests | Observation Source |
|---|---|---|
| CPU | Saturation, throttling, rising p99 | OS/cgroup CPU, profiling/JFR |
| Java heap | GC pressure, heap OOM, retained objects | JMX Memory, GC logs/JFR |
| Metaspace | Growing class metadata, `Metaspace` errors | MemoryPool, classloading, NMT |
| Direct/native memory | RSS grows even when heap is stable, direct OOM | BufferPoolMXBean, NMT, RSS |
| Platform threads | Many threads waiting/runnable, stack cost | ThreadPool/Executor JMX, thread dump |
| TCP connections | Connector reaches threshold, socket/FD pressure | Connector/JMX, OS, proxy |
| Listen backlog | TCP connect latency/refused when accept is slow | OS listen queue, proxy logs |
| File descriptors | `Too many open files` | Process FD metrics, OS |
| Network | Low throughput, retransmits/timeouts | Interface/host/proxy metrics |
| JDBC pool | Borrow wait, active=max | Pool metrics, DB telemetry |
| Database/downstream | SQL locks, quotas, remote service latency | Tracing, database/API metrics |
| Application state | Unbounded session/cache/queue | Heap, application metrics |

An instance can hit **any** limit first. "The machine still has 70% free RAM" does not prove Tomcat has remaining capacity if the database pool has run out of connections.

## 8. `maxThreads` Is Not the Number of Concurrent Users

A Tomcat NIO HTTP Connector can be configured as:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxThreads="160"
           minSpareThreads="20"
           maxConnections="3000"
           acceptCount="100" />
```

These attributes have different scopes:

- `maxThreads`: the worker thread limit serving work when using the corresponding internal thread pool.
- `minSpareThreads`: the number of spare workers per the pool management policy.
- `maxConnections`: the number of connections the Connector manages/allows according to the implementation's semantics.
- `acceptCount`: the backlog parameter passed to the operating system for connections waiting to be accepted, not an HTTP request queue.

**160 threads ≠ 160 users ≠ 160 sockets.** A single user may open multiple tabs/connections, a keep-alive connection can sit idle, HTTP/2 multiplexes multiple streams, WebSocket holds long-lived connections, and Servlet async can release a worker while the request is not yet finished.

Do not treat these four parameters as a linear scaling formula. You must measure busy threads, in-flight requests, connection count, queue wait, and the actual protocol mix.

## 9. Shared Executor Changes Where Worker Limits Are Set

Tomcat can use a shared `Executor` across multiple Connectors:

```xml
<Service name="Catalina">
    <Executor name="httpWorkers"
              namePrefix="http-worker-"
              maxThreads="160"
              minSpareThreads="20"
              maxQueueSize="100" />

    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="httpWorkers"
               maxConnections="3000"
               acceptCount="100" />

    <!-- Engine, Host, and the actual Service components must be preserved. -->
</Service>
```

When a Connector specifies `executor`, the effective worker limit is usually determined by the Executor, not by a separate `maxThreads` placed on the Connector. If two Connectors both reference `httpWorkers`, they share the workers and queue; there are not "160 workers per Connector."

Note that `maxQueueSize` only applies if the Executor implementation/Tomcat version supports that attribute. When the queue is full, the actual response may be task/connection rejection, timeout, or an implementation-specific error — never assume every overload returns HTTP 503.

With virtual thread Executors supported on certain Tomcat/JDK combinations, the concurrency model differs from a platform thread pool; the workload must be evaluated separately, and you should not assume all attributes behave identically.

## 10. File Descriptor and Socket Buffer Limits

Tomcat typically uses one or more file descriptors for sockets, files, and OS resources. On Linux, `ulimit -n` and per-process/per-container limits can cap the actual number of usable sockets.

Example check for a managed process:

```bash
# Run only on an authorized host/container.
ulimit -n
cat /proc/12345/limits
ls /proc/12345/fd | wc -l
```

`12345` is only an illustrative PID, not Tomcat's guaranteed PID. If the process runs inside a container, the host PID and PID namespace may differ.

A network connection also consumes kernel socket buffers, JVM request objects, and sometimes TLS/direct buffers. Raising `maxConnections` to 50,000 without budgeting FDs, heap/native memory, keep-alive timeouts, and load balancer behavior can trigger failures before reaching that level.

**Connection count is not request throughput.** A long-lived open WebSocket may use little CPU while still occupying a connection slot and memory.

## 11. CPU Quota, GC, and Heap: Scaling Up Is Not Infinite

In containers/Kubernetes, Tomcat sees CPU/RAM limits according to cgroup/JDK support. An instance given only 2 vCPUs will not achieve the performance of a 16-core machine merely by configuring 400 worker threads.

When increasing CPU/heap:

- Check CPU throttling, runnable threads, GC CPU, and context-switch cost.
- Measure heap after GC, allocation rate, and p95/p99 GC pauses rather than just heap used.
- Leave headroom for Metaspace, direct memory, thread stacks, and native allocators; `-Xmx` does not cap total RSS.
- Increasing heap can reduce GC frequency, but can also alter pause behavior and restart/warm-up time.
- For CPU-bound workloads, useful parallel requests are limited by cores, contention, and code efficiency.
- For I/O-bound workloads, higher concurrency can help until the database/downstream saturates.

There is no optimal "max heap" or "max thread" setting for every WAR. The target to find is **sustainable throughput under the SLO**, not the threshold where the JVM barely avoids crashing during a short test.

## 12. The Connection Pool Is an Easily Overlooked Cluster-Wide Limit

Suppose each Tomcat node uses a JNDI `javax.sql.DataSource` with a pool maximum of 20 physical connections, and the application has 6 nodes:

```text
Total potential JDBC connections = 6 nodes × 20 = 120.
```

If the database only allows 100 connections and still needs slots for migrations, monitoring, admin tasks, or other services, the cluster can **hit the DB limit before Tomcat runs out of CPU**.

Additionally, rolling/parallel deployments can temporarily create **two pools for two WAR versions on each node**, pushing the total potential connections even higher.

Limits that must be tracked:

- Pool size **per Context/per JVM**.
- Number of nodes actually running, including canary and old/new instances.
- Database `max_connections` and reserved sessions.
- How long transactions hold connections.
- Pending waiters and acquisition latency.
- SQL locks/contention/IOPS/CPU on the database.

Scale out should go hand in hand with **downstream capacity planning**, not just adjusting HPA max replicas.

## 13. Estimating Concurrency with Little's Law

A useful relationship in a relatively stable system:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of requests inside the measured system boundary.
- \(\lambda\): completed throughput (requests/second).
- \(W\): average time a request spends inside that boundary (seconds).

For example, if an instance completes 300 requests/s and each request holds a worker for an average of 0.12 seconds:

\[
L \approx 300 \times 0{,}12 = 36
\]

That is roughly **36 busy workers on average** in this hypothetical workload. However:

1. If `W` is end-to-end latency including proxy queueing or Servlet async wait, the calculation does not directly yield busy threads.
2. Tail latency, bursts, and lock waits push peak concurrency higher than the average.
3. Offered rate can exceed completed throughput when the system is overloaded.
4. Each endpoint has a different CPU/DB cost; an average value must be paired with the traffic mix.
5. Do not use the result of 36 to conclude with certainty that `maxThreads=36` is optimal.

This is a way to sanity-check initial assumptions; only a load test reveals the stable load level under the SLO.

## 14. Defining Capacity by SLO, Not Just RPS

A report stating "Tomcat handles 2,000 RPS" is insufficient without knowing:

- The request mix of cache-hit GETs, transactional POSTs, slow reports, and payload sizes.
- Whether p50/p95/p99 latency was measured at the client, proxy, or Servlet.
- Error budget and error types: expected 4xx, 5xx, timeouts, connection resets.
- CPU, heap/GC, JDBC wait, database locks, and downstream usage.
- The warm-up/caches/JIT state of the JVM.
- Test duration long enough for queues/GC to reach steady state.
- Behavior when a node is removed from the cluster or fails over.

Example of a verifiable definition:

```text
Traffic mix: 70% reads, 25% writes, 5% reports
Target completed throughput per node: 300 req/s
SLO: p95 <= 250 ms, p99 <= 800 ms
5xx + timeout errors: below the agreed threshold
Sustained: 30 minutes, after warm-up
Database and proxy have not exceeded resource budgets
```

This is only an **illustrative scenario**. A test that only calls `/health` or returns static JSON does not prove the capacity of an endpoint executing SQL transactions.

## 15. Bottlenecks and Throughput Knee Points

During a load test, increase offered load in steps and observe:

```mermaid
flowchart TD
  A[Increase offered RPS] --> B[Measure completed RPS, p95/p99, and errors]
  B --> C{Throughput increases and SLO met?}
  C -->|Yes| D[Hold load step, then try next level]
  C -->|No| E[Knee point / Bottleneck]
  E --> F[CPU/GC, Threads, JDBC, DB, Proxy, Network]
  F --> G[Optimize or set safe limits]
```

The "knee point" is the region where increasing input load only drives up latency/queueing/errors while completed throughput stops rising proportionally. Beyond this region, the system can accumulate requests that are no longer useful and suffer a retry storm.

An instance may run sustainably at 300 RPS but **not** at 600 RPS even if plenty of heap remains. That is why single-instance limits must be measured against **real bottlenecks**, not just `maxThreads` or `-Xmx`.

## 16. Scale Up or Scale Out: Selection Criteria

| Criterion | Scale Up | Scale Out |
|---|---|---|
| Adding capacity quickly when code is stateful | Fewer application changes | Requires session/shared state strategy |
| Surviving a single JVM/node crash | No, if single instance | Possible, if health/routing/failure domains are right |
| Adding CPU for CPU-bound workloads | Good up to real parallelism limits | Good for independent requests, if DB has capacity |
| Shared database bottleneck | Does not fix it by itself | Does not fix it; sometimes worsens it |
| Operational overhead | Fewer instances | Adds deployment, LB, logging, metrics, autoscaler |
| Hardware/VM limits | Has a ceiling | Can expand based on node availability |
| GC and heap behavior | One larger heap | Multiple smaller heaps; baseline overhead multiplies per JVM |
| Rolling deployment | Can cause downtime if single node | Easier with spare capacity and draining |
| Failure domain | Concentrated | Can be spread across hosts/zones |
| Local filesystem / in-memory state | Easy on one instance | Must solve consistency or externalize |

A common choice is to **scale up to an efficient/economical point** per node and then **scale out** for HA and additional throughput, though that is not an absolute rule. Actual load tests and costs should decide.

## 17. Scale-Out Efficiency Is Not Always Linear

Ideal model:

```text
Ideal capacity = nodes × capacity per node.
```

In reality:

- Load balancers do not distribute load completely evenly.
- Sticky sessions can pin "hot users" onto a single node.
- Each node opens additional JDBC connections, causing DB contention.
- A shared cache/messaging/session store can become a bottleneck.
- TLS/HTTP2/WebSocket connection distribution differs from per-request distribution.
- JVM warm-up, deployment mix, and underlying infrastructure resources vary.
- Metrics/logging agents and GC incur per-node overhead.

Load-test at 1, 2, 3, and 4 nodes with **the same traffic mix** and compare completed throughput plus p95/p99. If 2 nodes only improve throughput by 20%, do not add 10 nodes before identifying where the bottleneck lies.

## 18. Cluster Capacity When One Node Is Lost: N-1

Suppose each Tomcat node has been measured at **300 sustainable RPS** within SLO, and the cluster has 5 nodes. Ideal nominal capacity is:

```text
5 nodes × 300 RPS = 1,500 RPS.
```

If one node is lost or drained during a deploy, leaving 4 nodes:

```text
N-1 capacity = (5 - 1) × 300 = 1,200 RPS.
```

With a target peak demand of 900 RPS, remaining capacity in the simple model is:

```text
Headroom in N-1 capacity = 1,200 - 900 = 300 RPS,
equivalent to 25% of N-1 capacity.
```

**These calculations only hold if 300 RPS/node remains achievable after failover**, the backend DB/proxy still has processing headroom, load is reasonably balanced, and session/connection routing does not change the profile.

For a workload that genuinely needs to survive the loss of an entire **availability zone**, calculate based on losing the nodes and capacity in the **largest zone**, not just subtracting a single node.

## 19. Accounting for Shared Dependencies in N-1

Cluster capacity is not just the sum of Tomcat capacities:

```text
Effective sustainable throughput <= minimum of:
  (available Tomcat application capacity),
  (load balancer / network capacity),
  (database transaction capacity),
  (cache/session-store capacity),
  (downstream services capacity),
  (other shared bottlenecks).
```

For example, 5 Tomcat nodes may achieve 1,500 nominal RPS, but the database can only sustain 800 transactions/s and every request requires one DB transaction. In that case, **you cannot commit to 900 RPS** based solely on Tomcat nodes. You must optimize SQL/caching, scale DB capacity, or reduce transactions per request.

If 20% of requests call a third-party service with a 100 RPS quota, that quota alone can also cap throughput depending on the traffic mix. The solution requires measuring **every shared dependency**.

## 20. High Availability Is About Distributing Failure Domains

Two Tomcat JVMs on the same VM can reduce the impact of a single JVM restart, but do not protect against:

- VM/host power loss or kernel panic.
- The shared disk/log volume filling up.
- A node network outage.
- An entire availability zone failure.
- An outage in the shared database, storage, secret manager, or LB.
- A misconfiguration rolled out across the entire cluster.
- A schema migration incompatible with multiple WAR versions.

Principles:

1. Run replicas across **multiple hosts** and, when required, multiple zones.
2. Use anti-affinity/topology spread to avoid packing pods onto a single node.
3. Design HA for the load balancer/ingress and database without relying on a single instance.
4. Maintain capacity to lose a node or a zone within SLO.
5. Avoid deploying or restarting all nodes simultaneously.
6. Limit blast radius with canaries and version compatibility.

"Having 3 replicas" is a starting point, not an availability certification.

## 21. The Reverse Proxy/Load Balancer as the Traffic Coordinator

A typical diagram:

```mermaid
flowchart LR
    U[Client HTTPS] --> LB[Load balancer / reverse proxy]
    LB --> T1[Tomcat A private HTTP]
    LB --> T2[Tomcat B private HTTP]
    LB --> T3[Tomcat C private HTTP]
    T1 --> D[(Database)]
    T2 --> D
    T3 --> D
    T1 --> S[(Session/cache store if any)]
    T2 --> S
    T3 --> S
```

The load balancer is responsible for:

- Selecting a backend according to the algorithm/routing rules.
- Detecting unavailable backends and stopping new requests to them.
- Shifting load to remaining healthy nodes.
- Managing upstream connections, timeouts, retries, and TLS forwarding.
- Supporting maintenance/draining according to its specific capabilities.
- Collecting per-backend metrics and state-transition events.

When TLS terminates at the proxy, backend Tomcat instances may see HTTP. Tomcat must be configured to understand the true **public scheme/host/port** via trusted proxy metadata (e.g., `RemoteIpValve` if appropriately configured), rather than trusting client-supplied headers.

## 22. Illustrative Nginx Upstream for Three Tomcat Nodes

A **staging sample** configuration with private backends:

```nginx
upstream tomcat_app {
    least_conn;

    server 10.10.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.10.1.12:8080 max_fails=3 fail_timeout=10s;
    server 10.10.1.13:8080 max_fails=3 fail_timeout=10s;

    keepalive 32;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location / {
        proxy_pass http://tomcat_app;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host app.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_connect_timeout 2s;
        proxy_read_timeout 30s;
    }
}
```

Explanation:

- `least_conn` considers the number of active upstream connections; it does not automatically know the CPU/DB workload of each request.
- `max_fails`/`fail_timeout` in open-source Nginx is a **passive failure handling** mechanism based on error types/config, **not an active readiness probe** that can inspect arbitrary business conditions.
- `keepalive` maintains idle upstream connections per Nginx's pooling mechanism; it does not set a total quota on business requests.
- Proxy headers are set according to a verified public vhost; multi-layer proxy/CDN setups require designing a trusted header chain rather than trusting `X-Forwarded-For` from clients.
- `proxy_read_timeout` does not guarantee an entire request finishes within 30 seconds under all conditions; you must understand proxy timeout semantics.

Do not deploy this lab configuration to production without health/readiness checks, certificate rotation, network ACLs, overload handling, and runbooks. This Nginx/vhost snippet does not automatically configure WebSocket upgrades, sticky sessions, or active health checks.

## 23. When the Load Balancer Does Not Distribute Load Evenly

In a cluster with sticky sessions, long-lived WebSockets, or HTTP/2 connections:

- An older node may hold many existing connections while a new node has few.
- Least-connections does not necessarily balance CPU when workloads vary.
- Round-robin does not treat one heavy report request as equivalent to 100 lightweight requests.
- Sticky cookies/IP hashing can leave one node holding many "heavy users."
- An autoscaler creates a new node, yet existing traffic does not shift to it.
- A proxy upstream pool may hold long-lived connections to an old node even when you want to drain it.

Measure **per-node** completed RPS, in-flight requests, busy threads, GC, JDBC active/wait, and p99. Do not assume a cluster is "balanced" just because the replica count looks right.

If workloads are highly uneven, isolating heavy endpoints or using appropriate load-aware routing/queueing can be more effective than blindly adding replicas.

## 24. Health, Liveness, and Readiness Are Different

| Signal | Question | Typical System Action Attached |
|---|---|---|
| **Liveness** | Is the JVM/app still functioning or stuck in an unrecoverable state? | Restart process/container when truly necessary |
| **Readiness** | Should the node receive new requests **right now**? | Add/remove from the traffic-receiving pool |
| **Startup probe** | Is the application still performing valid startup/warm-up? | Delay liveness/readiness checks appropriately |
| **Business dependency health** | Are DB/cache/downstream services available? | Alert/degrade; consider impact on readiness |

An endpoint that always returns 200 only proves the container can send a response; it may be unaware that migrations are unfinished, caches are cold, or the pool is shutting down.

Conversely, using **liveness** to synchronously perform deep database checks can trigger a **restart storm**: if the shared DB fails, every Tomcat pod is marked "dead" and restarts repeatedly. Readiness may depend on critical resources, but must be designed to avoid amplifying an outage when a shared dependency goes down.

Protect health endpoints from leaking data or exposing sensitive actions; health checks should be lightweight and have clear timeouts.

## 25. Example Lightweight Readiness Servlet with Lifecycle State

A Jakarta Servlet application can store readiness state in `ServletContext`; the endpoint does not need to run a SQL query on every probe:

```java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

@WebListener
public class LifecycleReadiness implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        // The application must ensure init/config are valid before setting ready.
        event.getServletContext().setAttribute("app.ready", Boolean.TRUE);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().setAttribute("app.ready", Boolean.FALSE);
    }
}
```

Endpoint:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/ready")
public class ReadinessServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp) throws IOException {
        boolean ready = Boolean.TRUE.equals(
                getServletContext().getAttribute("app.ready"));

        resp.setStatus(ready ? HttpServletResponse.SC_OK
                             : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        resp.setContentType("text/plain;charset=UTF-8");
        resp.getWriter().write(ready ? "ready" : "not ready");
    }
}
```

This is only an **illustrative skeleton**: `contextInitialized` does not guarantee JIT/cache/DB warm-up has finished. In a real application, readiness must be flipped to true **after** critical startup conditions complete; during draining, it must be flipped to false **before** shutdown. If the application manages readiness state asynchronously, use a thread-safe state holder rather than just a Boolean set during listener callbacks.

For Tomcat 9/Java EE, the Servlet namespace is typically `javax.servlet.*`; do not use `jakarta.servlet.*` if the deployment/runtime is incompatible.

## 26. Why Graceful Drain Is Needed Before Stopping Tomcat

Suppose a node currently has:

```text
120 HTTP requests in-flight
300 HTTP keep-alive connections
50 open WebSocket connections
Several unfinished database transactions
```

If you kill the JVM immediately, running requests may be reset, transactions may fail to return responses, and WebSockets close abnormally. Clients may retry; for non-idempotent POSTs, retries can sometimes cause **double writes** or ambiguous outcomes.

A typical **graceful draining** sequence:

1. Place the node in a **not ready/maintenance** state at the source the load balancer trusts.
2. Stop sending **new requests** to the node after an appropriate propagation delay.
3. Let in-flight HTTP requests finish within a **bounded deadline**.
4. Limit/close keep-alive and WebSocket connections with a reconnect policy.
5. Stop background jobs and stop accepting new work while preserving transaction semantics.
6. Close JDBC pools, timers, executors, and Webapp resources by their proper owners.
7. Stop the Tomcat process using a verified graceful stop mechanism.
8. Monitor in-flight work, errors, and node removal; if the deadline is exceeded, perform forced termination according to the runbook.

No single `SIGTERM` or `shutdown` setting guarantees every connection will always finish. Actual behavior depends on the service manager, Tomcat version, embedded framework, timeouts, WebSocket/app lifecycle, and LB.

## 27. Readiness False Does Not Mean Old Connections Have Disappeared

A load balancer may **stop routing new requests** once a node becomes not ready, yet:

- Clients or proxies may still hold established keep-alive sockets.
- HTTP/2 connections may still have active streams.
- WebSockets do not automatically migrate to another node.
- Requests already dispatched to the backend may continue running.
- A service mesh/Ingress needs time to propagate endpoint routing updates.
- In Kubernetes, termination grace period and `preStop` hooks have their own sequencing.

Measure **active requests**, **open connections**, **WebSocket sessions**, **JDBC active transactions**, and actual drain duration before choosing a termination grace period.

For long-lived WebSockets, waiting for hours is rarely practical. You typically need an application-level protocol to notify clients of an impending shutdown, close connections cleanly, and have clients reconnect with backoff.

## 28. Stateless Applications Are the Simplest Path to Scale Out

The less critical local state an application retains, the easier it is to distribute requests. **Stateless at the web tier** generally means:

- Requests can be processed on any healthy Tomcat node.
- Business data is stored in a database/shared store, not solely in a static map.
- Authentication/session state can be verified/read on other nodes.
- File uploads/downloads do not rely on a single node's local temporary path.
- Background jobs are coordinated separately from HTTP request handling.
- Local caches are treated as **expendable/evictable caches**, not the source of truth.

This does not mean "the application cannot use caches" or "cannot hold any JVM state." Caches can be used with TTL/invalidations and appropriate eventual consistency. What matters is that **losing a node does not mean losing unique data**.

## 29. Sticky Sessions: Benefits and Limitations

Sticky sessions / session affinity make the load balancer tend to route requests belonging to the same session back to the same Tomcat node.

Advantages:

- Reduces the chance of requests hitting a node without local `HttpSession` state.
- Can reduce session replication or remote session fetch overhead.
- Useful when gradually migrating a stateful application to a cluster.

Limitations:

- A node crash loses local sessions unless failover/persistence/replication exists.
- Uneven load distribution when heavy sessions exist.
- Harder scale-in/draining with long-lived sessions.
- Sticky cookies/IP hashing can be disrupted by proxies, NAT, or session routing.
- Local auth/session state remains a risk during node restarts/upgrades.
- Sticky affinity does not guarantee the same node for every WebSocket reconnection.

**Sticky sessions are not session replication** and should not be treated as an HA guarantee for state. They are a routing policy, not a durable storage mechanism.

## 30. Tomcat Session Replication and Cluster Managers

Tomcat provides cluster/session replication mechanisms in suitable configurations. Components such as `SimpleTcpCluster`, `DeltaManager`, or `BackupManager` are commonly referenced when designing `HttpSession` replication across nodes.

Concepts:

- **`DeltaManager`** can propagate session changes to cluster members according to its implementation; replication cost grows with the number of members/session changes.
- **`BackupManager`** models storing one backup copy on a backup node per its implementation design, reducing certain types of overhead while introducing failover/membership trade-offs.
- The application may need `<distributable/>` declared and ensure session attributes are serializable/replicable as required.
- Cluster membership, transport, internal networking, trust boundaries, and Tomcat version compatibility must be carefully designed and tested.

This is **not** a feature enabled automatically just by running two Tomcat nodes behind an LB. Never copy a fragmented `<Cluster>` XML snippet into production without understanding version-specific configuration, network/multicast/unicast behavior, session mutation semantics, and security.

## 31. Session Replication vs. Session Persistence

| Mechanism | Effect | Limitations |
|---|---|---|
| Sticky affinity | Routes the same session to one node | Node death can lose local sessions |
| Session replication | Copies session state across nodes | Network/CPU/memory cost, consistency and failover rules |
| Local session persistence | Saves/restores sessions per specific Manager and lifecycle | Does not automatically create a shared session store across nodes |
| External session store | Sessions in Redis/DB/distributed system via framework/adapter | Adds dependency, latency, expiry/consistency concerns |
| Stateless token/auth | Reduces need for server-side sessions for some flows | Revocation, token lifecycle, and security trade-offs |

**Do not assume Tomcat core natively includes a Redis session manager.** If using Redis or another store, check the specific framework/session adapter, serialization format, TTL, security, cluster topology, and failover behavior.

Sessions containing non-serializable objects, references to files/sockets/JDBC Connections, or large object graphs pose risks to replication and heap. Small, well-defined, easily invalidated sessions generally operate much better.

## 32. What Should Be Stored in `HttpSession` in a Cluster?

Principles:

1. Store only necessary, small, and serializable data when required by the replication mechanism.
2. Never store `Connection`, `ResultSet`, file handles, threads, sockets, or executors.
3. Do not store entire large ORM object graphs when only a user ID/authorization state is needed.
4. When mutating a field inside a mutable object, verify whether the replication manager detects the change; do not assume all deep mutations are detected.
5. Enforce TTL/idle timeouts and a logout invalidation flow.
6. Check class compatibility when rolling-deploying two WAR versions.
7. Avoid storing unnecessary secrets in session dumps/replication.
8. Monitor bytes/session, active sessions, replication latency, and deserialization errors.
9. Test killing the node holding a session mid-way through a critical login flow on staging.

A stateless strategy can reduce coupling, but does not eliminate CSRF state, OAuth callback state, or genuine session needs. Design according to your threat model and business logic.

## 33. Parallel Deployment and State Compatibility

Tomcat supports deploying multiple versions under the same context path using the appropriate naming convention, e.g., `orders##v1.war` and `orders##v2.war`. Two versions can temporarily coexist.

Considerations:

- Each version may have its own Webapp ClassLoader, Manager, DataSource/pool, and background tasks.
- Total heap, Metaspace, JDBC connections, and request capacity can rise during the rollout.
- Sessions may remain pinned to a version; older clients do not necessarily switch automatically to the new version.
- A session serialized by v1 might not be compatible with v2's class schema.
- Database migrations must stay compatible while **old + new** run concurrently.
- Know when the old version is undeployed and its Context/resources are cleaned up.

Do not measure memory/connection pools only after the rollout completes; inspect **peak resource usage during the version transition**.

## 34. WebSocket and Long-Lived Connections When Scaling Out

A WebSocket connection is bound to **a single TCP connection to a specific Tomcat node**. When a node is drained or fails:

- Existing connections cannot "live-migrate" to another node.
- Clients must reconnect and reauthenticate via application-level mechanisms.
- Application-level subscriptions, cursors/offsets, or state must be restored.
- Broadcasting across multiple nodes requires a shared pub/sub or broker if messages must reach all clients.
- Backpressure and outbound queues must be bounded per node/session.
- The load balancer must support WebSocket upgrades, proxy timeouts, and connection draining for the topology.

`HttpSession` replication **does not copy an open WebSocket connection**. For SSE or long-polling, you also need to handle reconnect/`Last-Event-ID`/offsets and the associated business state.

If a node holds many long-lived connections, RPS capacity may look fine while memory/sockets/FDs are near exhaustion; CPU-only autoscaling may miss this completely.

## 35. File Uploads, Local Disk, and Background Jobs

Scaling out quickly exposes single-node assumptions:

**Temporary files:** if an upload is saved to `/tmp/uploads/a.pdf` on Tomcat A, a download request hitting B cannot read that file. Typical solutions use object storage/shared filesystems with clear permissions and lifecycles, or a node-independent upload/download protocol.

**Scheduled jobs:** `@Scheduled`, local Quartz, or Timers inside each WAR can **duplicate work** as nodes are added. Depending on the job and transaction semantics, use leader election, distributed locks, a durable queue, or a dedicated worker process.

**Local cache:** caches on node A can go stale relative to B. Use TTLs, invalidation, cache versioning, or a shared cache per consistency requirements.

**Logs:** log files on local disk do not automatically appear on other nodes. Use centralized logging/tracing with instance IDs and request correlation.

A well-scaled-out system moves resources **that should not depend on a single JVM** out of the node lifecycle.

## 36. Idempotency and Retries in a Cluster

A common failure:

1. Client sends a POST to create an order to Tomcat A.
2. A writes successfully to the DB.
3. A crashes or the proxy times out before the response reaches the client.
4. Client/LB retries the POST to Tomcat B.
5. If the logic is not idempotent, B creates a second order.

HA does not mean "more retries are always safer." For operations with side effects:

- Use idempotency keys or business unique constraints.
- Distinguish connect-before-send failures from timeouts after the request has been transmitted.
- Limit retry attempts and use exponential backoff + jitter.
- Automatically retry only when the method/operation is designed to be safe.
- Define clear transaction boundaries, especially when interacting with databases/message brokers.
- Provide reconciliation logic when the client does not know whether the transaction committed.

Test killing a node **after commit but before the HTTP response** in staging with synthetic data; this is a more critical business test than a simple health-check toggle.

## 37. Autoscaling: Adding Replicas Based on Load

Horizontal Pod Autoscalers or similar mechanisms can scale Tomcat instances up or down based on CPU, memory, or custom metrics.

Potentially useful signals:

| Metric | Suitable When | What It Misses |
|---|---|---|
| CPU utilization | Workload is CPU-bound or CPU reflects load | Blind to DB wait bottlenecks |
| In-flight requests per pod | Measurable request handling capacity | Must account for latency and protocol mix |
| Busy worker ratio | Synchronous Servlet workloads | Shared Executor/virtual thread semantics |
| Request queue/pending | Finite queue with reliable metrics | Growing queue may mean overload is already underway |
| Response latency p95/p99 | Directly tied to SLO | Has lag; must avoid scaling on noise |
| WebSocket active connections | Long-lived connection workloads | Does not reflect message rate or CPU |
| JDBC borrow wait | DB/pool saturation | Scaling out can sometimes make the DB worse |

Effective autoscaling requires **startup/warm-up delays**, min/max replicas, scale-down stabilization, termination draining, and database budget awareness. Do not let HPA push pod counts so high that **total JDBC pool maxima exceed `max_connections`**.

## 38. Scale Out Cannot Cure a Database Bottleneck

Suppose the database safely handles about 500 transactions/s, while Tomcat receives 900 requests/s and each request needs one transaction. Adding 3 more nodes:

- Allows Tomcat to accept requests faster.
- Increases aggregate JDBC pool size.
- Leaves the database capped at its measured ceiling, or slows it down due to contention.
- Causes more requests to wait on the DB; p99 spikes and proxies time out.
- Triggers retries that raise offered load further, potentially collapsing the system.

Possible remedies:

1. Improve indexes/query plans and shorten transactions.
2. Move non-DB I/O out of database transactions whenever possible.
3. Cache suitable reads and manage invalidation.
4. Separate read/write workloads or partition data where architecture allows.
5. Apply admission control/bulkheads instead of unlimited concurrency.
6. Scale database capacity/IOPS based on measurements.
7. Tune cluster-wide JDBC pool totals and borrow timeouts.

Attempting scale-out only makes sense when the bottleneck is **one that replicas can actually relieve**.

## 39. How CPU-Bound vs. I/O-Bound Workloads Affect Scaling

**CPU-bound:** most time is spent in active CPU execution; per-node throughput can grow by adding cores or splitting requests across more nodes. However, locks, shared state, and GC can still limit parallelism.

**I/O-bound:** more concurrent workers can hide network latency as long as downstream services have headroom. Once the DB/pool or remote API hits its quota, adding workers/nodes merely adds waiters.

**Mixed workload:** for example, 70% cache-hit GETs and 30% DB-writing POSTs—overall throughput may scale with CPU for reads while writes remain capped by the database.

Break down metrics by route/business operation and resource usage to know what to scale. A cluster-wide average CPU figure can hide terrible p99 latency on a subset of endpoints.

## 40. Load-Testing a Single Instance Before Scaling Out

Run load tests on staging with a traffic mix close to production:

1. **Baseline:** document single-node CPU/RAM, Connector/Executor, JDBC pool, and DB configuration.
2. **Warm-up:** bring JIT, caches, class loading, connection pools, and query plans to steady state.
3. **Ramp:** step up offered load using a realistic request mix.
4. **Steady state:** hold long enough to observe GC/queueing/SQL contention.
5. **Burst:** validate short spikes matching traffic patterns.
6. **Soak:** run longer below SLO to catch leaks, queue growth, and FD creep.
7. **Failure:** slow down downstream **in an authorized environment** to verify timeouts/admission control.
8. **Recovery:** reduce load and confirm p99/queues/memory recover.
9. **Repeat:** vary CPU, heap, threads, or pool sizes **one change at a time**.
10. **Report:** completed throughput, p95/p99, errors, CPU, heap, GC, busy threads, JDBC latency.

Do not treat requests sent by a load generator as "served" unless they completed. Measure **offered and completed** separately.

## 41. Load-Testing Two, Three, and Five Nodes and Measuring Scaling Efficiency

Once a single node's sustainable throughput within SLO is established, repeat the test with multiple nodes sharing the same database/backends.

Key metrics:

```text
Ideal speedup at N nodes = N
Measured speedup = throughput_N / throughput_1
Scaling efficiency = measured speedup / N
```

Example:

```text
1 node: 300 completed RPS
3 nodes: 780 completed RPS
Measured speedup = 780/300 = 2.6
Efficiency = 2.6/3 ≈ 86.7%
```

**86.7% is not automatically good or bad**: check SLO compliance, DB CPU, and cache contention rather than throughput alone. If 5 nodes only push throughput to 800 RPS, a shared dependency is likely nearing saturation.

Tests must also validate **N-1** after losing a node at peak load, and account for headroom during rolling deployments.

## 42. Controlled Failure/Chaos Test Scenarios

In an authorized staging or canary cluster:

1. Verify all Tomcat nodes are healthy and reporting per-node metrics.
2. Generate a valid traffic mix below the measured safe threshold.
3. Drain one node from the LB using maintenance/readiness controls.
4. Observe latency/errors for both new requests and in-flight requests on the drained node.
5. Verify remaining nodes absorb the extra traffic **without breaching SLO**.
6. Stop a Tomcat process via **graceful stop**, recording completed vs. failed requests.
7. Crash one node **on staging only**; verify LB detection, retry policy, and session behavior.
8. Test WebSocket reconnection if used by the application.
9. Evaluate login callbacks, cart/session, file uploads, and POST idempotency.
10. Bring the node back, observing warm-up, rebalancing, and absence of a connection storm.

Never run kills or artificial delays on production or shared databases without proper authorization, windows, abort thresholds, and recovery plans.

## 43. Kubernetes Example: Resources and Probes

When running Tomcat on Kubernetes, the **abbreviated** Deployment sample below illustrates the concept—replace image, namespace, health endpoints, and security policies for real use:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-tomcat
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-tomcat
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: orders-tomcat
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: tomcat
          image: registry.internal.example/orders:1.0.0
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "768Mi"
            limits:
              cpu: "2"
              memory: "1536Mi"
          readinessProbe:
            httpGet:
              path: /orders/internal/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /orders/internal/live
              port: 8080
            periodSeconds: 15
            timeoutSeconds: 2
          startupProbe:
            httpGet:
              path: /orders/internal/ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
```

Explanation:

- `replicas=3` is an initial target and does not guarantee pods sit on three failure domains; use topology spread/anti-affinity if required.
- `maxSurge=1` can temporarily create an extra pod, bringing an extra JDBC pool; factor this into DB capacity.
- `maxUnavailable=0` limits unavailable pods during rolling updates per strategy, but does not guarantee zero failed requests if draining/health checks are misconfigured.
- Memory limits must exceed the JVM heap cap plus native regions; `-Xmx` must not equal the full 1536 MiB.
- Probe paths must actually exist with proper semantics; this example assumes the app exposes endpoints under Context `/orders`.
- `terminationGracePeriodSeconds=60` does not automatically make Tomcat drain for 60 seconds; startup/shutdown lifecycles and ingress propagation must be verified.

Kubernetes can scale and reschedule pods, but **state lifecycles, JDBC, WebSocket, and DB transactions** still must be designed in the application.

## 44. Adding PodDisruptionBudget and Topology Spread

To prevent too many pods from being evicted simultaneously during maintenance, consider a **PodDisruptionBudget**:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-tomcat-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-tomcat
```

A PDB primarily governs **voluntary disruptions via supported eviction mechanisms**; it does not prevent node crashes, full zone outages, or all deletion/rollout operations. `minAvailable: 2` only makes sense when you know the workload needs at least two pods and their capacity satisfies the SLO.

To avoid scheduling all three pods on the same node, use **`topologySpreadConstraints`**, anti-affinity, or appropriate scheduler policies. Verify that node pools/zones actually have enough capacity; overly strict constraints can leave pods unschedulable.

Do not treat a PDB as a substitute for load balancer health checks, readiness, or N-1 capacity.

## 45. An HPA Can Harm the System If Driven by the Wrong Metric

Example scenario:

- Tomcat request p99 rises due to DB locks.
- JVM CPU per pod is only 25% because workers are waiting on the DB.
- A CPU-based autoscaler **does not scale**, even though users are timing out.

If an autoscaler based on HTTP in-flight requests scales up replicas:

- More Tomcat nodes and JDBC pools are added.
- The database experiences even more contention and heavier lock waits.
- Retries amplify traffic, causing a cascading collapse.

Therefore:

1. Determine whether the bottleneck can actually be relieved by adding replicas.
2. Configure bounded min/max pods and controlled scale-up/down policies.
3. Track aggregate DB connection budgets at the maximum replica count.
4. Use application SLOs, queue lengths, and DB waits as **diagnostic signals**, not just a blind trigger.
5. Implement admission control to protect nodes before the autoscaler finishes adding capacity.
6. Measure startup/readiness delays of new pods before counting them as usable capacity.
7. Design graceful scale-in for sessions and long-lived connections.

Autoscaling is a tool for adapting to load **within a known capacity envelope**, not a cure for every bottleneck.

## 46. Per-Node and Cluster-Wide Observability

Metrics to collect simultaneously:

| Group | Per-Node / Per-Context | Cluster / Shared Resources |
|---|---|---|
| HTTP | Completed RPS, 4xx/5xx, p95/p99 | Offered/completed RPS, overall SLO |
| Threads | Busy/max, Executor queue | Saturation distribution |
| Connections | Open H1/H2/WS, keep-alive | LB backend connections, connect errors |
| JVM | Heap after GC, GC pause, RSS, native | Restarts/OOM by node |
| Sessions | ActiveSessions/Manager, session bytes | Failover/session continuity |
| JDBC | Active/idle/pending, borrow p99 | Aggregate possible DB connections |
| Database | App query errors and latency | DB CPU/IOPS/locks/max_connections |
| Routing | Ready/not-ready, per-node backend errors | Healthy backend count, drain events |
| Deployment | WAR version, warm-up status | Old/new versions, rollout progress |
| Availability | Liveness/readiness/status | Error budget, N-1 capacity/headroom |

Useful JMX MBeans: `Catalina:type=ThreadPool,*`, `Catalina:type=Executor,*`, `Catalina:type=GlobalRequestProcessor,*`, `Catalina:type=Manager,*`, and JVM Memory/GC. When using a shared Executor, monitor **the Executor itself** rather than assuming all workers appear under the Connector MBean.

Do not scrape metrics through a load balancer that picks backends randomly: time series will mix different JVMs, counter resets, and node states. Scrape each instance individually and aggregate in the monitoring backend.

## 47. Alerts Should Reflect Real HA and Capacity

Signals to alert on:

- **Healthy/ready backends below the planned N-1 count** for a significant duration.
- Remaining healthy nodes seeing per-node load rise past sustainable levels.
- Cluster-wide p95/p99 latency or error budget burn increasing.
- Tomcat busy workers and Executor queue growing together.
- JDBC pool `active=max` with rising waiters/borrow p99.
- DB `max_connections`, CPU, locks, or replica lag crossing thresholds.
- Abnormal CrashLoop/OOMKilled/restart events.
- Spiking WebSocket reconnect rates after node removal.
- Session lookup failures or abnormal logouts after rebalancing.
- Prolonged rollouts caused by new pods failing readiness or lacking scheduling capacity.

Do not alert only on `replicas < desired`: sometimes desired replicas are running, yet three pods sit in the same failure domain or the shared DB is saturated. The most actionable SLOs combine **request experience and fault tolerance** with resource metrics.

## 48. Scale Up / Scale Out Troubleshooting Table

| Symptom | Possible Bottleneck / Gap | What to Check |
|---|---|---|
| CPU added to one node, RPS unchanged | DB lock, network, serialized bottleneck | CPU profile, SQL wait, p99 |
| `maxThreads` raised, requests get slower | More workers waiting on DB, contention | Busy threads, JDBC wait, DB locks |
| Tomcat nodes added, total RPS flat | Shared DB/cache/downstream bottleneck | Aggregate DB/query/connection telemetry |
| New node ready, almost zero traffic | Sticky sessions, WS/connection reuse | LB routing, active connections |
| Users randomly logged out after scale-out | Local session not replicated/shared | LB affinity, Manager, session storage |
| WebSockets drop during rolling deploy | Connections pinned to drained node, no reconnect | Connection draining, client reconnect policy |
| Pod OOM after scaling up heap | Insufficient native memory inside cgroup | RSS, Metaspace, direct, thread stacks |
| DB reports too many connections after scale-out | Aggregate JDBC pool max increased | Pods/versions × pool max |
| Node drained yet still receives requests | Readiness propagation/drain/keep-alive | Ingress routes, logs, in-flight requests |
| PDB configured, zone outage still kills app | PDB does not block involuntary disruptions | Failure domains, multi-zone placement |
| Scale-out causes duplicate jobs | Scheduler running on every replica | Job leader/lock/queue, app logs |
| 503/504 during bursts despite low node CPU | Proxy backlog, Executor queue, DB wait | Offered/completed, timeout chain |
| Node A overloaded, B idle | Sticky/hot sessions, uneven placement | Per-node p99, CPU, connection count |
| HPA scales up pods, latency worsens | Shared DB bottleneck, scale storm | DB locks/connections, autoscaling history |
| Rollout errors on only one version | Schema/session incompatibility | Build ID, database migrations, session format |

Investigate end-to-end from **client → proxy → Tomcat → JVM → JDBC/DB → downstream** using matching request correlation IDs and timestamps. Avoid changing multiple parameters or architectural pieces at once before finding the root cause.

## 49. Lab 1: Scaling Up a Single Tomcat Instance

Perform on an isolated staging environment without affecting live services:

1. Prepare Tomcat + a test WAR containing a CPU-light GET endpoint and a test DB-read endpoint.
2. Capture a 1-node baseline recording CPU/RAM, `-Xmx`, `maxThreads`, and JDBC pool max.
3. Warm up and ramp load cleanly; record completed RPS, p95/p99, errors, CPU, heap/GC, and DB wait.
4. Hold the traffic mix constant and increase vCPU or CPU quota by **one step**.
5. Re-run the test and check whether the CPU-bound endpoint genuinely increases throughput.
6. Test increasing heap only if GC pressure is evident; do not increase just because RAM is free.
7. Test adjusting worker limits when downstream capacity is known to be available.
8. Evaluate throughput/cost efficiency and the point where extra resources stop helping.
9. Verify failover: a single node remains a single point of failure.
10. Document the comparison table and revert lab configuration changes.

**Never** apply `/health` benchmark results to heavy transactional business workflows.

## 50. Lab 2: Scaling Out and Measuring Cluster Efficiency

1. Set up a staging load balancer and 1 Tomcat node with the same WAR/config.
2. Measure completed throughput within SLO under the defined traffic mix.
3. Add a second node on a separate host/container; verify readiness and backend routing.
4. Repeat the test with 2 and 3 nodes, keeping the same DB and node config.
5. Calculate scaling efficiency = `throughput_N / (N × throughput_1)`.
6. Measure DB CPU/IOPS/locks, aggregate pool connections, and session behavior.
7. Compare per-node RPS/latency to detect uneven distribution.
8. Observe GC/memory overhead multiplied across JVMs.
9. Try draining one node under load below N-1 capacity and monitor SLO compliance.
10. Conclude whether the current limit lies in Tomcat or a shared dependency.

During testing, avoid using a synthetic endpoint that just returns 200 without touching the DB if production workflows depend on the DB.

## 51. Lab 3: Session Affinity and Node Failure

1. Build a staging WAR using `HttpSession` to store a small test counter.
2. Place two Tomcat nodes behind an LB **without sticky sessions** and without replication.
3. Send multiple requests from the same browser and observe the counter diverging across nodes.
4. Enable sticky routing and verify the counter stays consistent as requests hit the same node.
5. Stop the node holding the session and observe session continuity/failure.
6. Enable a designed mechanism: Tomcat session replication or an external session adapter.
7. Verify session attributes serialize/deserialize properly for compatibility.
8. Repeat failover, verifying login/cart/callback flows against the application contract.
9. Test parallel WAR versions to uncover session schema incompatibilities.
10. Clean up resources and summarize the pros/cons of each strategy.

Sticky sessions stabilize routing, but **do not make sessions durable across a node crash**.

## 52. Lab 4: Draining and Graceful Rollout

1. Set up 3 staging Tomcat nodes with a real readiness endpoint.
2. Generate short sync requests, controlled slow requests, and WebSocket test clients if applicable.
3. Record active connections, in-flight requests, errors, and build ID per node.
4. Mark one node `not ready`/maintenance and wait for the LB to stop sending new requests.
5. Monitor requests already on the node and how long they take to finish.
6. Have WebSocket clients receive a maintenance/reconnect signal if the protocol supports it.
7. Send the stop signal per the app lifecycle and wait for a bounded graceful window.
8. Confirm the remaining 2 nodes keep p95/p99 and errors within SLO.
9. Bring the new node online and observe warm-up/rebalancing.
10. Practice rolling back if the new node fails readiness, ensuring no duplicate background jobs occur.

If testing ungraceful crashes, run them only in authorized staging with synthetic data and recovery procedures in place.

## 53. Production Scale-Out Deployment Runbook

1. **Inventory:** Tomcat/JDK/proxy versions, Connector/Executor settings, WARs, JDBC pools, session strategy, backend dependencies.
2. **Capacity baseline:** measure one node and the cluster: completed RPS, p95/p99, errors, CPU, heap, memory/FD, and DB.
3. **Failure model:** choose N-1, multi-zone, or target scenarios; document associated SLO/RTO/RPO.
4. **Architectural readiness:** externalize state/files/jobs where needed, ensure idempotency and compatible database schemas.
5. **LB controls:** health/readiness, timeouts, retry budgets, trusted proxy headers, backend routing.
6. **Connection budget:** calculate total max JDBC connections at max replicas and during old/new rollouts.
7. **Staging:** 1→N load tests, session failover, WebSocket reconnects, graceful draining, DB slowness injection.
8. **Canary rollout:** add one node/version, validate health and SLOs before expanding.
9. **Scale-out:** add nodes incrementally while monitoring shared resources and saturation.
10. **Graceful scale-in:** drain traffic, wait for completion, clean up JDBC/schedulers/Context, then stop.
11. **Observability:** per-node JMX, app/proxy metrics, tracing, logs, and DB telemetry.
12. **Rollback:** retain previous config/artifacts, verify version compatibility, and know how to restore old nodes.
13. **Post-change review:** update capacity models, failure runbooks, and min replicas from observed numbers.

Never consider adjusting `replicas` or `maxThreads` as "completing HA" without testing node failures and stateful application flows.

## 54. Production Checklist

- [ ] Defined instance = JVM/Context per actual architecture, without confusing a WAR with a node.
- [ ] Clear throughput targets, latency/error SLOs, and failure model documented.
- [ ] Single-node limits measured: CPU, heap/native, GC, threads, FDs, connections, DB wait.
- [ ] `maxThreads`/Executor/`maxConnections`/`acceptCount` tuned to protocol mix and load tests.
- [ ] Scale up guided by bottlenecks; heap/threads not increased on guesswork.
- [ ] Scale out backed by request/state independence and downstream headroom.
- [ ] HA load balancer/proxy in place with healthy backend detection and true readiness.
- [ ] N-1 or failure-domain loss tested within SLO with spare capacity available.
- [ ] Aggregate JDBC pool max calculated across rollouts/parallel deployments.
- [ ] Session strategy explicitly chosen: stateless, sticky, replication, or external store.
- [ ] Sticky sessions not relied upon to preserve state across node crashes.
- [ ] Session attributes kept small/serializable/compatible if using replication.
- [ ] WebSocket/SSE/long-poll clients implement reconnect/resubscribe/backoff.
- [ ] Files, scheduled jobs, caches, and logs do not depend solely on one node.
- [ ] POST side effects protected by idempotency/reconciliation against proxy/client retries.
- [ ] Health/liveness/readiness/startup probes have proper semantics without causing restart storms.
- [ ] Graceful drain precedes scale-in/redeploy with a measured termination deadline.
- [ ] CPU/replica autoscaling enforces max budgets compatible with the database and shared services.
- [ ] Per-node metrics/traces collected directly rather than scraping JMX randomly through an LB.
- [ ] Load/burst/soak/failover tests executed on staging with defined abort thresholds.
- [ ] Anti-affinity/topology spread or fault-domain distribution configured where SLA requires.
- [ ] Canary, rollback, and database/session schema compatibility across old/new WARs verified.
- [ ] Cluster capacity never claimed by multiplying node count without measuring shared bottlenecks.

## 55. Self-Check Questions

1. How do scale up and scale out differ in execution, operational cost, and failure domains?
2. Why does a very large Tomcat instance still fail to achieve high availability?
3. Can two Tomcat JVMs on a single VM survive a host failure?
4. Which resources commonly constrain a Tomcat instance before it runs out of heap?
5. What distinct limits do `maxThreads`, `maxConnections`, and `acceptCount` govern?
6. With a shared Executor, why can't each Connector's `maxThreads` be treated as independent worker capacity?
7. How do HTTP keep-alive, HTTP/2, and WebSocket make connection counts differ from request counts?
8. If one node sustains 300 RPS, what is the ideal N-1 capacity of 5 nodes?
9. Why can ideal N-1 capacity become unachievable when the database saturates?
10. When two WAR versions run concurrently, how do total JDBC connections and Metaspace change?
11. What different questions should readiness, liveness, and startup probes answer?
12. Why can a liveness probe that strictly depends on the DB cause a restart storm?
13. Does marking a node not ready mean all keep-alive/WS connections immediately disappear?
14. Why are sticky sessions insufficient to preserve logins when the session-holding node crashes?
15. What type of state do Tomcat `DeltaManager`/`BackupManager` handle, and what are their limitations?
16. Why cannot an open WebSocket session be live-migrated to another node via HTTP session replication?
17. Which local filesystem/background scheduler assumptions make an application hard to scale out?
18. How must retries be handled when a POST commits to the DB but the response is lost?
19. Why can an HPA adding replicas actually slow down the database?
20. When should you scale up first, and when should you scale out first?
21. How do you measure scaling efficiency instead of multiplying single-node RPS by node count?
22. When an availability zone fails, is node-level N-1 calculation enough?
23. Which load/failure test scenarios must pass before calling a cluster HA?
24. Which metrics reveal that a load balancer is distributing load unevenly across nodes?
25. Why does a PodDisruptionBudget not prevent all forms of node/zone failure?

## 56. Conclusion

**Scale up** increases the capacity of a single Tomcat JVM within CPU, RAM, GC, thread, connection, FD, and dependency limits; **scale out** distributes workloads across multiple instances and can improve availability when a node fails. However, **multiple Tomcat nodes do not automatically produce a highly available system**: the load balancer, database, session state, file storage, background jobs, retry semantics, and failure domains must all be designed coherently.

The practical path is to **measure single-node capacity with a realistic traffic mix**, locate bottlenecks, build **N-1 capacity and headroom** across the entire chain, manage state so requests can land on any healthy node, and test failures, draining, and rolling deployments before production. Sticky sessions, session replication, external session stores, and stateless designs each carry distinct trade-offs; WebSockets and long-lived connections require dedicated reconnect mechanisms. Autoscaling must respect database limits and startup/drain latencies rather than blindly increasing replica counts.

The ultimate goal is a Tomcat cluster that **meets its SLOs both under rising load and when a component undergoes maintenance or fails**, backed by clear telemetry, runbooks, and rollback capability — not merely a cluster that "has many servers."
