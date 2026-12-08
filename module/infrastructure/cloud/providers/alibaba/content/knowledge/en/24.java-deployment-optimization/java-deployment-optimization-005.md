# Configuring Thread Pools and Connection Pools for Cloud Resources

A Spring Boot application may run fine on a developer machine yet slow down abruptly once deployed to Alibaba Cloud ECS, ACK, or Serverless App Engine (SAE). HTTP requests stall for seconds, RDS reports `Too many connections`, worker queues grow continuously, or CPU sits very low while p99 latency spikes. The root cause often lies in how **thread pools, JDBC connection pools, and HTTP connection pools interact**, especially when multiple replicas share RDS, OSS, Redis/Tair, and cloud APIs.

This lesson belongs to the **Java Deployment and Optimization** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The module teaches deploying and operating Alibaba Cloud applications across accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, events, security, monitoring, and cost. This lesson focuses on choosing concurrency bounds based on CPU/RAM, downstream capacity, max replica count, wait times, and load test measurements, with examples in **Java 17+, Spring Boot 3.x, Tomcat Servlet, HikariCP, `ThreadPoolTaskExecutor`, and Reactor Netty**. Java 21 virtual threads are addressed separately.

**The configuration numbers below are examples for load testing.** There is no single optimal set of thread/connection counts for every Alibaba Cloud instance. Production values must come from instance sizing, driver/framework versions, SLO targets, and measured capacity of RDS, upstream HTTP services, OSS, and networking.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish Tomcat request threads, background executors, reactive event loops, JDBC connections, and outbound HTTP connections.
2. Inventory CPU, RAM, network, vCPU quotas, HPA, rolling updates, RDS limits, and cloud service quotas.
3. Use Little's Law, wait/compute estimates, and cluster-wide connection budgets to pick initial settings.
4. Configure `server.tomcat.threads.*`, `ThreadPoolTaskExecutor`, `spring.datasource.hikari.*`, and WebClient connection providers.
5. Design timeouts, backpressure, bounded queues, retry budgets, and concurrency limits to protect dependencies.
6. Track active/idle/pending connections, executor queues/rejections, GC, CPU throttling, RDS sessions, and latency via Spring Actuator/Micrometer and Alibaba Cloud ARMS/CloudMonitor.
7. Design controlled load tests and explain when to lower concurrency, optimize queries, or add capacity.

## 2. An HTTP Request Can Block at Multiple Layers

~~~mermaid
flowchart TD
    U["Client"] --> LB["ALB / API Gateway / Ingress"]
    LB --> T["Tomcat worker thread"]
    T --> S["Spring Service"]
    S --> D["HikariCP JDBC pool"]
    D --> R["Alibaba Cloud RDS"]
    S --> H["HTTP outbound connection pool"]
    H --> C["OSS / OpenAPI / REST service"]
    S --> Q["Async task queue"]
    Q --> E["Executor workers"]
    E --> D
    E --> H
    R -. "CPU / IOPS / max_connections" .-> D
    C -. "QPS / rate limit / network" .-> H
~~~

A Tomcat request thread might wait 300 ms for an HTTP call while borrowing a JDBC connection for only 20 ms. An async task may occupy an executor thread and then compete with Tomcat workers for DB connections. Pools are **resource gates**, without a fixed 1:1 ratio.

| Pool or Resource | What It Limits | When Saturated | Do Not Confuse With |
|---|---|---|---|
| Tomcat HTTP threads | Concurrent workers serving synchronous Servlet requests | Requests queue or are rejected per connector/LB | Socket count or JDBC connections |
| `ThreadPoolTaskExecutor` | Running tasks and queued tasks | Queue grows; tasks are rejected | Tomcat pool or durable message queues |
| HikariCP | Concurrent JDBC connections a single JVM can borrow | `connectionTimeout`, rising pending waits | DB CPU/IOPS or SQL query efficiency |
| Reactor Netty HTTP pool | Outbound HTTP connections per target/pool | Acquire waits or timeouts | Java threads or RDS connections |
| CPU and RAM | Compute capacity and container memory | CPU throttling, `OOMKilled`, context switching | Concurrent request count |
| RDS/OSS/Redis quotas | Downstream service capacity | Slow queries, throttling, 429/5xx | Per-JVM pool size |

When performance degrades, ask **which layer is stalling requests** before enlarging any pool.

## 3. Inventorying ECS, ACK, SAE, and Dependency Resources

| Alibaba Cloud Environment | What to Check | Impact on Sizing |
|---|---|---|
| **ECS** | Instance vCPU/RAM, bandwidth, co-located processes, VPC/network, socket limits | Pools must fit the actual capacity left for the JVM |
| **ACK** | `resources.requests`, `resources.limits`, CPU throttling, replicas/HPA, `maxSurge`, node allocatable | A 2-CPU Pod limit cannot use all 8 node cores |
| **SAE** | Instance CPU/memory, min/max instances, autoscaling, deployment rollouts | Each Java instance opens its own pools |
| **Function Compute** | Memory, concurrency, timeouts, warm/cold runtimes | Multiple execution environments open separate pools; singletons live per runtime |
| **RDS** | Instance family, engine/version, `max_connections`, `max_user_connections`, CPU/IOPS/locks | Allowed connections do not guarantee heavy queries run fast |
| **Redis/Tair** | Command latency, memory, client model, connection/command limits | Not every client needs 1 TCP connection per Java thread |
| **OSS/OpenAPI** | Region, endpoint, QPS, rate limits, timeouts, egress network | Large HTTP pools do not bypass server-side throttling |

**Running hypothetical scenario:** a Spring Boot Pod runs in ACK with a 2 vCPU limit and 4 GiB memory limit; HPA min 3 / max 8; rolling update `maxSurge=2`; the app calls RDS MySQL and OSS. Initial candidates are Tomcat max 64, I/O executor core 8/max 16/queue 64, Hikari max 12, and outbound HTTP pool max 32. These numbers must be benchmarked to keep or adjust.

### 3.1. How Many CPUs Does the JVM See?

~~~java
public final class CapacityProbe {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        System.out.println("processors=" + runtime.availableProcessors());
        System.out.println("maxHeapBytes=" + runtime.maxMemory());
    }
}
~~~

Modern JDKs detect container limits, but verify the **exact JDK version and cgroups** on ECS/ACK. `availableProcessors()` is only an input signal; Kubernetes CPU requests and CPU limits behave differently. Containers also use off-heap memory: native stacks, metaspace, direct buffers, TLS/network buffers, JIT, and native libraries. Thus a Pod can be `OOMKilled` even if heap has not reached `-Xmx`.

Under a 2 vCPU limit, spawning 200 platform threads doing CPU-bound work does not give the JVM 198 extra CPUs. Under heavy CPU throttling, latency rises even when thread pools still have idle workers.

## 4. Three Foundational Formulas

### 4.1. Little's Law

In a relatively steady state:

\[
L = \lambda \times W
\]

`L` is average concurrent items in the system, `λ` is throughput (items/second), and `W` is average residence time in the measured scope (seconds).

**Example:** each Pod serves 100 requests/second with an average response time of 0.3 seconds. Average in-flight requests are roughly:

\[
L_{\mathrm{HTTP}}=100\times0.3=30
\]

If each request **holds a JDBC connection** for only 0.04 seconds, average busy connections are roughly:

\[
L_{\mathrm{JDBC}}=100\times0.04=4
\]

Do not conclude Tomcat must be exactly 30 threads or Hikari exactly 4 connections: bursts, p95/p99, heavy queries, queue time, lock contention, and retries alter real concurrency. The formula establishes a hypothesis for load testing.

### 4.2. Estimating Platform Threads for CPU/I/O

A reference heuristic:

\[
N_{\mathrm{threads}}\approx N_{\mathrm{CPU}}\left(1+
\frac{W_{\mathrm{wait}}}{C_{\mathrm{compute}}}\right)
\]

If a Pod has 2 vCPUs and tasks wait on I/O 5 times longer than they use CPU, the initial estimate is around 12 threads. This is a **heuristic**, not a mandatory engineering law. CPU-bound tasks generally stay near core count; I/O-bound tasks can use more threads if downstream has capacity, timeouts, and memory headroom.

### 4.3. Cluster-Wide JDBC Connection Budget

\[
C_{\mathrm{total}} =
N_{\mathrm{max\ instances}}\times C_{\mathrm{pool\ per\ instance}}
+C_{\mathrm{other}}+C_{\mathrm{reserve}}
\]

Suppose operations **assume** a safe RDS threshold of **180 connections**. Other systems/batches use at most 20; reserve 40 for admin, migrations, and buffer; HPA can reach 8 Pods plus 2 surge Pods = **10 Pods**.

\[
C_{\mathrm{pool\ per\ Pod}}\le
\left\lfloor\frac{180-20-40}{10}\right\rfloor=12
\]

With `maximumPoolSize=12`, ten Pods use up to 120 connections; plus 20 others and 40 reserve equals 180. If a developer picks `maximumPoolSize=40` because only 3 Pods currently run, scaling/rollouts can hit 400 connections **before even counting other clients**.

**180 is an illustrative practice number, not an Alibaba Cloud RDS default.** Actual `max_connections` varies by engine, edition, instance type, and configuration. RDS may exhaust CPU/IOPS well before hitting its connection limit.

## 5. Configuring Tomcat in Spring Boot

For Spring Boot 3.x using the **Servlet stack with Tomcat and platform threads**:

~~~yaml
server:
  tomcat:
    threads:
      max: 64
      min-spare: 8
    max-connections: 1024
    accept-count: 128
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

| Property | Meaning | What to Avoid |
|---|---|---|
| `threads.max` | Maximum request worker threads | Equating with JDBC pool size |
| `threads.min-spare` | Minimum idle workers kept ready | Setting near `max` on tiny workloads without measuring |
| `max-connections` | Max connections Tomcat accepts/manages at the connector | Mistaking for active requests or SQL queries |
| `accept-count` | OS/connector backlog queue length when busy | Treating as application-level queueing/backpressure |
| `shutdown=graceful` | Drains cleanly during shutdown | Forgetting to align LB draining and termination grace |

Raising `threads.max` from 64 to 500 can queue hundreds of requests **waiting on a 12-connection Hikari pool**, worsening memory and p99 latency. When request workers are busy yet RDS CPU is low, trace where threads block: `getConnection()`, HTTP calls, `synchronized` locks, or CPU tasks.

WebFlux/Netty, async Servlets, and Java virtual threads have different semantics; do not apply these properties blindly.

## 6. Configuring Dedicated Executors for Background Tasks

Spring's `ThreadPoolTaskExecutor` handles `@Async`, background processing, and submitted jobs. Example for small blocking I/O workloads:

~~~java
package sample.tuning;

import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class WorkerPoolConfig {

    @Bean(name = "cloudIoExecutor")
    public ThreadPoolTaskExecutor cloudIoExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("cloud-io-");
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(64);
        executor.setKeepAliveSeconds(60);

        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());

        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        executor.initialize();
        return executor;
    }
}
~~~

~~~java
package sample.tuning;

import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class InvoiceWorker {

    @Async("cloudIoExecutor")
    public CompletableFuture<String> process(String objectKey) {
        // In production: enforce timeouts, payload limits, retry/idempotency.
        return CompletableFuture.completedFuture("processed:" + objectKey);
    }
}
~~~

### 6.1. Exact Relationship Between Core, Max, and Queue

In executors backed by `java.util.concurrent.ThreadPoolExecutor`:

1. Below `corePoolSize`, the executor creates new workers.
2. At core size, subsequent tasks enter the **queue** if space remains.
3. Only when the queue is full does the executor expand up to `maxPoolSize`.
4. When both threads and queue are full, tasks are **rejected**.

Thus `core=8, max=64, queue=100000` will pile up massive queues with extreme wait times and almost never spin up 64 workers. Unbounded queues mask overload, inflate RSS, and create unbounded latency.

| Decision | Risk if Misconfigured |
|---|---|
| `corePoolSize` too high | Idle platform threads consume memory and add contention |
| `maxPoolSize` too high | Floods shared RDS/OSS/OpenAPI endpoints simultaneously |
| `queueCapacity` too large | Memory and queueing latency grow, breaking SLOs |
| Unhandled rejections | Cryptic 500 errors or dropped tasks |
| Casual `CallerRunsPolicy` | Pushes heavy work back onto Tomcat threads, stalling APIs |
| `DiscardPolicy` for critical jobs | Silent work loss |

For synchronous APIs, map rejections to HTTP 429/503 per contract with backoff retry guidance. For mandatory jobs, **persist tasks in a durable queue** instead of relying on in-memory JVM queues.

### 6.2. Separating Pools by Workload Type

- **CPU-bound:** PDF/image rendering, encryption, compression, large parsing; cap near vCPU capacity and benchmark before adding threads.
- **Blocking I/O-bound:** OSS, HTTP SDKs, JDBC; isolate worker pools and bulkheads per downstream.
- **Scheduled:** cron/reconciliation jobs; avoid sharing pools with request hot paths.
- **Message consumers:** RocketMQ, EventBridge handlers or workers; size by queue count, throughput, retries, and DB/HTTP dependencies.

Multiple executors increase **total thread count**; include all native thread stack memory in the Pod budget.

## 7. `@Async`, Transactions, and Context Propagation

`@Async` typically operates through Spring proxies. **Self-invocation** within the same object bypasses the proxy and runs synchronously. Furthermore, `@Transactional` from a request thread does not propagate to executor threads, and JPA `EntityManager` is not thread-safe. Pass immutable IDs/DTOs and open properly scoped transactions inside the worker.

MDC, `SecurityContext`, and tracing context also **do not propagate safely by default** across reused platform threads. Example for propagating MDC:

~~~java
import java.util.Map;
import org.slf4j.MDC;
import org.springframework.core.task.TaskDecorator;

public final class MdcDecorator implements TaskDecorator {
    @Override
    public Runnable decorate(Runnable delegate) {
        Map<String, String> submitted = MDC.getCopyOfContextMap();
        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (submitted == null) MDC.clear();
                else MDC.setContextMap(submitted);
                delegate.run();
            } finally {
                if (previous == null) MDC.clear();
                else MDC.setContextMap(previous);
            }
        };
    }
}
~~~

Register `executor.setTaskDecorator(new MdcDecorator())` before `initialize()`. This example **propagates only MDC**; it does not automatically propagate Spring Security or OpenTelemetry contexts. Use proper context propagation for each library and clear `ThreadLocal`s on task completion to prevent cross-request data leaks.

## 8. HikariCP: JDBC Pooling for Alibaba Cloud RDS

With HikariCP on the classpath in Spring Boot, an initial configuration for the sample Pod:

~~~yaml
spring:
  datasource:
    # url/username/password retrieved from secret store or secure config
    hikari:
      pool-name: order-rds
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 1500
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1500000
      keepalive-time: 120000
  jpa:
    open-in-view: false
~~~

Hikari durations in this example are in **milliseconds**. `max-lifetime=1500000` (25 minutes) is appropriate only after checking server/proxy idle lifetimes and connection policies; if the network drops connections sooner, lower it alongside `keepalive-time` per documentation.

| Property | Explanation |
|---|---|
| `maximumPoolSize` | Maximum JDBC connections **per JVM** |
| `minimumIdle` | Minimum idle connections Hikari tries to maintain; not a hard cap |
| `connectionTimeout` | Wait time to **borrow** a connection; distinct from SQL query timeout |
| `validationTimeout` | Timeout for validating whether a connection is alive |
| `idleTimeout` | Idle duration before retiring connections above `minimumIdle` |
| `maxLifetime` | Max connection age in pool; should be shorter than infrastructure idle limits |
| `keepaliveTime` | Keepalive interval for idle connections when supported and validly configured |

By default, if `minimumIdle` is omitted, Hikari maintains an idle pool near `maximumPoolSize`. Lowering `minimumIdle` cuts idle DB sessions on scale-out at the cost of connection creation latency during bursts.

`maxLifetime` never kills an active in-transaction connection immediately; the pool retires it once returned/eligible. `keepaliveTime` does not fix slow queries or hung transactions.

### 8.1. A Smaller Pool Can Deliver Higher Throughput Than a Large Pool

More connections do not make a database run queries faster. RDS is constrained by CPU, IOPS, memory, lock contention, and competing sessions. When Hikari reaches 12/12 active, check:

- Is `hikaricp.connections.pending` rising?
- Where does **borrow time** vs. **hold time** increase?
- What are RDS `Threads_running`, CPU/IOPS, slow queries, and lock waits?
- Are transactions making HTTP/OSS calls while holding open DB connections?
- Are there N+1 queries, missing indexes, connection leaks, or missing query timeouts?

If RDS is saturated at 95% CPU, bumping Hikari from 12 → 48 usually worsens contention and p99. HikariCP advises against over-provisioning pools and recommends sizing to measured database capacity.

### 8.2. Connection Budgets Must Include Other Clients

If one JVM defines **two `DataSource`s**, it likely opens **two Hikari pools**. Batch workers, migrations, dashboards, admin tools, DMS, and other services may share the same RDS instance. During autoscaling, never multiply only current replicas; budget **HPA max + rollout surge + all consumers + reserve**.

| Source | Worst-Case Connections in Example |
|---|---:|
| 10 API Pods × 12 | 120 |
| Batch + dashboard + other services | 20 |
| Reserve budget | 40 |
| **Assumed total safe threshold** | **180** |

In practice, verify `max_connections` and `max_user_connections` on the exact RDS instance/engine. Keep the connection budget below the physical limit if benchmarks show RDS hitting CPU/IOPS limits sooner.

## 9. Why Shorten Connection Hold Times?

A risky pattern:

~~~java
@Transactional
public void saveAndCallRemote(Order order) {
    orderRepository.save(order);

    // May wait seconds on HTTPS/OSS inside the transaction.
    paymentClient.notifyExternalService(order.id());
}
~~~

Depending on when JPA flushes SQL and the driver acquires connections, this transaction can hold a JDBC connection across the entire network call. Under concurrent requests, active Hikari connections quickly saturate even at low RDS CPU.

Improved pattern:

~~~java
@Transactional
public void saveOrderAndOutbox(Order order) {
    orderRepository.save(order);
    outboxRepository.save(OrderCreatedEvent.from(order));
}

// Worker reads the transactional outbox and emits messages/HTTP calls
// after the local transaction commits, with retries and idempotency.
~~~

**Transactional outbox** records business state and event intent atomically in one DB transaction; a worker executes external side effects asynchronously afterward. Pair it with idempotency and reconciliation rather than assuming event/HTTP delivery is atomic with the database.

Avoid holding open `ResultSet`/`Stream`/connections, eliminate N+1 queries, tune indexes, and use `try-with-resources` for manual JDBC. Distinguish a **connection leak** (never returning a connection) from **legitimate long holds** (slow transactions).

## 10. Outbound HTTP Connection Pools for OSS, OpenAPI, and External Services

Outbound HTTP maintains separate TCP/TLS connections from JDBC. Creating a new SDK HTTP client per request increases DNS/TLS handshakes, `TIME_WAIT` sockets, ephemeral port exhaustion, and SNAT/NAT Gateway pressure.

### 10.1. Bounded WebClient / Reactor Netty Pools

Example using Spring WebClient with Reactor Netty on the classpath:

~~~java
package sample.tuning;

import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class HttpClientPoolConfig {

    @Bean(destroyMethod = "dispose")
    public ConnectionProvider upstreamPool() {
        return ConnectionProvider.builder("cloud-upstream")
                .maxConnections(32)
                .pendingAcquireMaxCount(64)
                .pendingAcquireTimeout(Duration.ofMillis(800))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .build();
    }

    @Bean
    public WebClient cloudWebClient(ConnectionProvider upstreamPool) {
        HttpClient http = HttpClient.create(upstreamPool)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .responseTimeout(Duration.ofSeconds(8));

        return WebClient.builder()
                .clientConnector(new ReactorClientHttpConnector(http))
                .build();
    }
}
~~~

| Setting | Meaning |
|---|---|
| `maxConnections=32` | Max connections per pool / remote target host |
| `pendingAcquireMaxCount=64` | Max queued borrow requests |
| `pendingAcquireTimeout=800 ms` | Max wait to acquire a connection |
| `CONNECT_TIMEOUT_MILLIS=3000` | TCP connect timeout |
| `responseTimeout=8 s` | Reactor Netty response timeout |
| `maxIdleTime` / `maxLifeTime` | Caps reuse of idle or aged connections |

**Important:** Reactor Netty typically manages connection pools **per remote host**; `maxConnections=32` does not cap total JVM sockets if calling multiple hosts. Overall business deadlines also differ from individual client timeouts: if an API SLO is 2 seconds, an 8-second response timeout is too long for that path and must be lowered.

In Spring MVC, `WebClient.block()` still holds a Tomcat thread while waiting. In Spring WebFlux, never execute blocking JDBC or synchronous SDK calls directly on event-loop threads; offload to a bounded worker scheduler or pick the Servlet stack for blocking workloads. Do not treat `WebClient` as an automatic cure for blocking calls.

### 10.2. Alibaba Cloud SDKs Maintain Separate Clients/Pools

The OSS Java SDK, ECS/OpenAPI Java SDK, messaging clients, and Redis clients use their own transports; they **do not share** WebClient's `ConnectionProvider`. Read the documentation for your exact SDK/version, configure transport connections/timeouts/retries, reuse long-lived clients where supported, and close them properly on shutdown.

## 11. Network/VPC Also Enforces Connection Limits

On Alibaba Cloud, additionally watch for:

- **Private vs. public endpoints and Region:** connect to same-VPC RDS via internal endpoints where appropriate; cross-region traffic adds latency and cost.
- **SNAT/NAT Gateway and ephemeral ports:** high outbound connection churn can exhaust ports or conntrack tables.
- **File descriptors:** large numbers of open sockets can trigger `Too many open files`.
- **DNS:** stale DNS caches can hold outdated IPs after endpoint switches or failovers.
- **Proxy/ALB/SLB idle timeouts:** intermediate networks can silently close pooled idle connections; configure keepalive/validation properly.
- **TLS handshakes:** constant connection teardown/recreation spikes CPU and latency.
- **Bandwidth/packet loss:** opening more connections cannot bypass physical network limits.

Do not pick an `internal` endpoint merely by name: the client must actually sit on a route reaching it. If an ACK cluster accesses OSS via Internet/NAT, verify topology and egress costs before expanding pools.

## 12. Timeouts and Retries Must Fit a Global Deadline

| Timeout | Scope | Distinction |
|---|---|---|
| HTTP request deadline | End-to-end API target, e.g., 2 s | Bounds the entire workflow |
| Executor queue wait | Max valid time a task may sit queued | Not `keepAliveSeconds` |
| Hikari connection timeout | Waiting to borrow a DB connection, e.g., 1.5 s | Does not bound slow SQL execution |
| JDBC statement/query timeout | Caps SQL query runtime | Behavior depends on driver/DB cancellation |
| HTTP connect timeout | Opening TCP/TLS to endpoint | Excludes upstream processing |
| HTTP read/response timeout | Waiting for response data | Does not guarantee the server aborted a write |
| Retry total budget | Total time and attempts across retries | Must fit inside the outer deadline |

For instance, an API with a 2 s SLO **cannot** spend `1.5 s` waiting on Hikari, `8 s` on HTTP, and retry three times while still meeting its commitment. Allocate time budgets along the critical path and fail fast when the deadline expires.

### 12.1. Retry Storms Amplify Pool Pressure

If middleware A, HTTP client B, and SDK C each retry up to 3 times, worst-case calls to downstream multiply dramatically. When RDS or OSS slows down, simultaneous retries swell pending queues and delay recovery.

- Assign **a single layer** responsibility for retrying an operation whenever possible.
- Cap attempts and total time, using exponential backoff + jitter.
- Retry only genuinely transient errors; HTTP 400 (bad input) and 403 (forbidden) will not heal on retry.
- For mutating operations, enforce **idempotency / state reconciliation** before retrying.
- Use circuit breakers, rate limits, and **concurrency bulkheads** so one slow dependency cannot bring down others.

## 13. Business-Layer Concurrency Limits

A semaphore separate from Tomcat/HTTP pools can protect a dependency when multiple endpoints call the same upstream:

~~~java
package sample.tuning;

import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class CloudCallGate {
    private final Semaphore permits = new Semaphore(12);

    public String run(CloudOperation operation) throws Exception {
        if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new TooBusyException("Cloud dependency saturated");
        }
        try {
            return operation.call(); // Call must still enforce its own timeout.
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface CloudOperation {
        String call() throws Exception;
    }

    public static class TooBusyException extends RuntimeException {
        public TooBusyException(String message) {
            super(message);
        }
    }
}
~~~

This semaphore caps **12 concurrent calls within a single JVM**, not 12 QPS and not cluster-wide. Across 10 Pods, worst-case concurrency is 120. If upstream enforces QPS quotas, add a rate limiter; in reactive pipelines, use non-blocking primitives rather than blocking the event loop. Map `TooBusyException` to HTTP 429 or 503 consistently with API contracts.

## 14. RDS, Redis/Tair, Queues, and Schedulers Are Distinct Dependencies

### 14.1. RDS Connections and Query Capacity

On RDS MySQL, inspect with authorized diagnostic SQL:

~~~sql
SELECT @@max_connections AS max_connections;
SHOW STATUS LIKE 'Threads_connected';
SHOW STATUS LIKE 'Threads_running';
SHOW STATUS LIKE 'Max_used_connections';
SHOW GLOBAL STATUS LIKE 'Aborted_connects';
~~~

`Threads_connected` counts open client sessions; `Threads_running` counts actively executing threads. Never conclude the DB is healthy solely from low connection counts; inspect slow queries, CPU, IOPS, lock waits, and memory. `max_user_connections` can cap a specific DB account before reaching instance-wide `max_connections`.

### 14.2. Redis/Tair Differs from JDBC

A Redis client like Lettuce multiplexes many in-flight requests over shared event-loop connections, whereas Jedis and Redisson have their own version-specific pooling models. Do not copy Tomcat thread counts as Redis connection counts. Measure command latency, hot keys, cache hit rates, queues, networking, and client metrics before raising connection limits.

### 14.3. RocketMQ / EventBridge

Consumer threads/concurrency depend on CPU capacity, queue counts, downstream speed, retry/DLQ handling, idempotency, and consumer instances. If every message queries RDS, total consumer concurrency competes with HTTP requests for the **same Hikari pool**. Never allow a batch worker consuming thousands of messages concurrently to starve read APIs of database connections.

### 14.4. `@Scheduled` Jobs

Cron jobs running on every Pod can unleash synchronized query storms. Depending on the system, use a job coordinator, leader election/leases, proper distributed locks, or a managed scheduler. Isolate scheduler pools with dedicated bounds so slow jobs cannot delay time-critical tasks.

## 15. Java 21 Virtual Threads

Java 21 introduces virtual threads, allowing high I/O concurrency without allocating one OS platform thread per task. On supported Spring Boot versions:

~~~yaml
spring:
  threads:
    virtual:
      enabled: true
  main:
    keep-alive: true
~~~

Use only on **JDK 21+** after validating framework and driver compatibility. When enabled, traditional pool properties such as Tomcat worker max sizes may no longer apply as with platform threads. Spring Boot also notes virtual threads are daemon threads in certain contexts, making `spring.main.keep-alive=true` useful for keeping scheduled-task-driven JVMs alive.

**Virtual threads do not increase CPU, RDS connections, HTTP quotas, or network bandwidth.** Ten thousand virtual threads competing for 12 Hikari connections still create thousands of queued tasks. **Pinned virtual threads** or blocking inside native/monitor locks can still occur depending on JDK/library versions; measure with JFR/JDK tools and benchmark p99, GC, RSS, and DB pending counts before broad rollout.

## 16. HPA, Rolling Updates, and Cluster-Wide Optimization

~~~mermaid
flowchart LR
    A["Traffic increases"] --> B["ACK HPA / SAE autoscaling"]
    B --> C["Replicas increase"]
    C --> D["Total Hikari + HTTP pools grow"]
    D --> E["RDS / OSS / Redis load grows"]
    E --> F["Latency + retries rise"]
    F --> A
    G["Global budget + bulkhead + timeouts"] -. "Breaks loop" .-> D
~~~

ACK HPA can scale on CPU, memory, or custom metrics. When all threads wait on **RDS**, Pod CPU may stay low while p99 climbs. If HPA adds Pods when RDS is already slow, aggregate connections and retries worsen DB pressure. Always review **HPA `maxReplicas`, rollout surge, and connection budgets together**.

Condensed manifest illustrating Pod requests/limits and surge:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 35
      containers:
        - name: order-api
          image: registry.example.invalid/order-api:1.0
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "4Gi"
~~~

The image here is a placeholder, not a real deployable image. `requests.cpu=500m` and `limits.cpu=2` mean distinct things; a Pod is not guaranteed continuous 2-CPU access if the node lacks capacity, though it cannot exceed its limit normally. ACK also reserves node allocatable capacity for system daemons. HPA max 8 Pods is a separate resource/setting; do not infer it from `replicas: 3`.

During scale-down or rolling updates, ensure graceful shutdown, proper readiness, LB/Ingress draining, task completion/checkpointing, and JDBC/HTTP client closure. Avoid liveness probes tightly coupled to RDS so transient DB issues do not restart the entire fleet.

## 17. Observability Across Java and Alibaba Cloud

You cannot tune by intuition when you cannot see where time is spent. Collect metrics and traces at three layers: **app/JVM**, **cloud dependencies**, and **deployment scale**.

| Layer | Metrics to Watch | Saturation Signals |
|---|---|---|
| Tomcat | Active/max threads, requests, response p95/p99, 5xx | Threads hitting max, rising request latency |
| Executor | Active/core/max, queue length, task wait, rejections | Deep queues, long waits, rising rejections |
| Hikari | `hikaricp.connections.active`, `idle`, `pending`, `max`, `timeout` | Sustained pending > 0, active near max |
| HTTP outbound | Active/pending connections, connect/read/acquire timeouts, 429/5xx | Acquire waits, socket churn, throttling |
| RDS | CPU/IOPS, sessions, max connections, slow queries, lock waits | High query latency or `Too many connections` |
| Redis/Tair | Command latency, hot keys, connections, cache hit rate | Cache becoming bottleneck |
| JVM/container | RSS, heap, GC pauses, native threads, CPU throttling, OOM | Thread/memory growth, unstable latency |
| Scaling | HPA replica count, deploy surge, pending Pods | Replica growth pushing total pools over budget |
| Cost | ECS/ACK/SAE size, RDS tier, NAT/network, ARMS/SLS | Rising spend without throughput gains |

### 17.1. Spring Boot Actuator / Micrometer

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: order-api
~~~

`/actuator/prometheus` requires compatible `spring-boot-starter-actuator` and `micrometer-registry-prometheus` dependencies. Protect metrics endpoints via network/auth controls; never expose full management endpoints to the Internet.

### 17.2. Alibaba Cloud ARMS / CloudMonitor

ARMS Application Monitoring documents support for thread pool, connection pool, and JVM monitoring, though **check edition and agent version**. Per agent 4.1.x documentation, metrics such as `arms_thread_pool_active_thread_count`, `arms_thread_pool_queue_size`, `arms_connection_pool_connection_count`, and `arms_connection_pool_pending_request_count` exist for supported frameworks.

CloudMonitor/RDS tracks connection usage, CPU, IOPS, and related indicators; MySQL exposes `Threads_connected` and `Threads_running`. Do not assume Micrometer and ARMS share identical metric names; build dashboards from metrics confirmed present in your environment.

## 18. Symptom-Based Troubleshooting

| Symptom | Primary Suspect | Check / Action |
|---|---|---|
| Pod CPU 15%, HTTP p99 high, Hikari pending rising | Long-held transaction connections, locks, or leaks | Trace JDBC borrow/hold duration, thread dumps, slow queries |
| Pod CPU 95%, raising threads worsens p99 | CPU-bound work, GC, throttling, locks | Lower concurrency, profile, adjust CPU/memory |
| RDS `Too many connections` after HPA scale | Per-Pod Hikari pool too large | Sum pools across max replicas + surge + batch |
| Executor queue grows, `maxPoolSize` rarely reached | Oversized queue prevents worker expansion | Shrink queue, monitor rejections, measure task service time |
| OSS HTTP timeouts with high new-socket rate | Per-request client creation / SNAT or DNS issues | Reuse clients, per-host pools, check NAT/VPC/FDs |
| RDS CPU 100%, high Hikari pending | Queries/IOPS/locks are the bottleneck | Optimize indexes/transactions, cut concurrency, consider DB scaling |
| `@Async` runs on the request thread | Self-invocation or proxy misconfiguration | Check bean boundaries, `@EnableAsync`, executor/thread names |
| Virtual threads enabled yet DB pool still stalls | DB capacity unchanged | Bulkheads, shorter transactions, RDS optimization |
| RSS near 4 GiB with low heap usage | Native stacks, direct buffers, metaspace | Heap/native profiling, trim threads/queues or add RAM |
| Slow after scaling while CPU stays low | Downstream bottleneck or queueing | Trace and measure RDS/HTTP; do not blindly add replicas |

### 18.1. Misinterpreting Hikari Errors

`SQLTransientConnectionException: Connection is not available, request timed out` indicates **failure to borrow a connection within the timeout**, which is not sufficient to conclude "raise `maximumPoolSize`." If RDS is saturated, enlarging the pool worsens contention; if connections are leaking, fix connection release.

### 18.2. Masking Executor Errors

`RejectedExecutionException` or `TaskRejectedException` when a queue fills can represent **a successful protective circuit**. Return appropriate errors or persist jobs durably rather than infinitely resubmitting tasks until the system collapses.

## 19. Iterative Load Testing and Tuning Workflow

### Step 1. Choose SLOs and Realistic Workloads

Example test targets: p95 < 300 ms at 100 req/s/Pod, p99 < 800 ms during bursts, error rate < 1%, within safe RDS thresholds, and zero OOMs. These are **illustrative** SLOs; every API and tenant has its own requirements.

Use realistic GET/POST ratios, SQL counts, payload sizes, OSS access, and dependency latencies. Benchmarking only cached GETs reveals nothing about RDS write performance.

### Step 2. Record Baseline

Measure QPS, p50/p95/p99, 5xx, CPU/RSS/GC, thread counts, Tomcat active, executor queues/rejects, Hikari active/pending, HTTP pending/acquire timeouts, RDS CPU/IOPS/connections, and HPA replica counts. Run in a sandbox matching production Pod/RDS/network sizes when possible.

### Step 3. Step Up Load Gradually

For example, 25 → 50 → 100 → 150 req/s/Pod, warming up before recording; hold each step long enough to observe metrics. Tools include k6, Gatling, or JMeter. Verify stability of mock upstreams and traffic models.

### Step 4. Test One Hypothesis at a Time

| Run | Tomcat max | Executor core/max/queue | Hikari max | Objective |
|---|---:|---|---:|---|
| Baseline | 64 | 8 / 16 / 64 | 12 | Locate bottleneck |
| A | 32 | 8 / 16 / 64 | 12 | Reduce workers; inspect queues and CPU |
| B | 64 | 8 / 12 / 32 | 12 | Test earlier overload rejection |
| C | 64 | 8 / 16 / 64 | 8 | See if smaller pool helps RDS |
| D | 64 | 8 / 16 / 64 | 12 | Keep pool, optimize queries/transactions, re-measure |

Start each run from a **clean baseline** rather than stacking unrecorded tweaks. Compare throughput, p95/p99, error %, RDS CPU/IOPS, RSS/GC, network, and cost.

### Step 5. Run Soak, Spike, Rollout, and Failure Tests

- **Soak 30–120 minutes:** detect memory creep, connection leaks, or long connection holds.
- **Spike:** inspect queues, throttling, rejections, and recovery time.
- **Rollout/HPA:** scale 3 → 8 Pods with deployment surge and watch total RDS sessions.
- **Downstream failure injection:** use mock HTTP/DB adapters or isolated environments to simulate timeouts/429/5xx.
- **Scale-down:** verify task completion, graceful shutdown, and connection release.

Never inject network faults or stress test production resources without strict, authorized controls.

## 20. Hands-On Exercise: Tuning an Order Management App on ACK

**Context:** a Spring Boot API writes orders to RDS MySQL, calls a mock payment service, and stores invoices in OSS. It runs on ACK with 2 vCPU / 4 GiB per Pod, HPA 3–8 replicas, and rolling update surge 2.

**Tasks:**

1. Configure Tomcat 64 threads, `cloudIoExecutor` 8/16/64, Hikari max 12 / `minIdle` 2, and HTTP pool 32 in a sandbox environment.
2. Check `Runtime.availableProcessors()`, actual CPU limits, and Pod memory headroom.
3. Given an assumed RDS budget of 180, 20 connections for other services, and 40 reserve, verify the max is **12 JDBC connections/Pod** across up to 10 Pods.
4. Enable Actuator/Micrometer and ARMS or CloudMonitor; measure p95/p99 and all 4 pending/queue metrics.
5. Drive 100 req/s/Pod with a mix of 70% GET, 20% POST order, and 10% invoice reads; record metrics.
6. Compare Hikari max 8 vs. 12; explain differences via RDS CPU/IOPS/lock waits and connection hold times.
7. Intentionally invoke remote HTTP inside a transaction in sandbox, then refactor to transactional outbox and compare Hikari pending counts.
8. Simulate outbound 429/503 responses; verify retry budgets and bulkheads keep queues/rejections bounded.
9. Test scale-out and rolling updates under load to confirm the connection budget holds.
10. Clean up test OSS objects, metadata, and temporary infrastructure; record a before/after table with relative cost.

**Pass criteria:** zero `Too many connections`, zero OOMs, bounded queues, p95/p99 within SLO, no retry amplification, total connections within budget at scale, and recorded measurement evidence.

## 21. Common Design Mistakes

1. Setting Tomcat, executor, Hikari, and outbound HTTP pools to the exact same number assuming they are equivalent.
2. Sizing a CPU-limited Pod using the **ECS node's** vCPU count.
3. Calculating connections from current Pods while ignoring `maxReplicas`, rollout surge, workers, and migrations.
4. Enlarging Hikari when queries are slow due to missing indexes, locks, IOPS, or long-held transactions.
5. Creating unbounded queues to avoid rejections, turning overload into massive latency and OOMs.
6. Using `CallerRunsPolicy` on HTTP paths without realizing heavy tasks stall Tomcat workers.
7. Holding `@Transactional` across HTTP/OSS calls or passing lazy JPA entities to `@Async`.
8. Creating HTTP SDK clients per request, exhausting TLS/SNAT/FDs.
9. Retrying across multiple layers without idempotency and global deadlines.
10. Enabling Java virtual threads and removing all JDBC/HTTP concurrency limits.
11. Sharing one executor across CPU rendering, background I/O, cron jobs, and message consumers.
12. Checking only average latency/CPU while ignoring p99, pending counts, and throttling.
13. Copying an 8-core laptop config to a 1–2 core production Pod.
14. Ignoring off-heap native memory or connection churn during HPA scale-out.
15. Neglecting graceful shutdown, readiness, and pool closure during rolling updates.

## 22. Pre-Production Operations Checklist

- [ ] Exact JDK, Spring Boot, CPU/memory limits, max Pods/instances, and native memory headroom are known.
- [ ] Real SLOs/QPS, p50/p95/p99 latencies, error rates, and workload models are defined.
- [ ] HTTP workers, async executors, DB pools, outbound HTTP pools, and message/scheduler workers are isolated.
- [ ] Executors have bounded queues, explicit rejection policies, and timeouts/backpressure.
- [ ] Hikari `maximumPoolSize` fits the RDS budget across max replicas + surge + other clients + reserve.
- [ ] `minimumIdle`, `idleTimeout`, `maxLifetime`, and `keepaliveTime` align with RDS/network lifecycles.
- [ ] Transactions are short and JDBC connections are released properly without spanning outbound network calls.
- [ ] HTTP/OSS/OpenAPI SDK clients are reused, closed cleanly on lifecycle end, and enforce connect/read/acquire timeouts.
- [ ] Rate limiting, concurrency bulkheads, and retry budgets are tested against slow downstreams.
- [ ] VPC/SNAT/FD/DNS/TLS and endpoints/Regions are verified for the real topology.
- [ ] ARMS/Actuator/CloudMonitor export metrics for threads, queues, Hikari pending, RDS sessions, and CPU throttling.
- [ ] Load, soak, spike, rollout, and recovery tests passed in sandbox.
- [ ] Rollback configs and before/after cost tracking are in place.

## 23. Self-Check Questions

1. Why does `server.tomcat.threads.max=100` not mean Hikari should be 100?
2. If a 2-vCPU Pod spends most time waiting on I/O, what limitations does the thread-estimation formula have?
3. How does `Hikari connectionTimeout` differ from `SQL query timeout` and HTTP `responseTimeout`?
4. With an RDS budget of 180, other clients 20, reserve 40, max 8 Pods, and surge 2, what is the maximum pool size per Pod within budget?
5. Why can an executor with `core=8, max=64` fail to spin up 64 threads if its queue is unbounded?
6. When Hikari pending grows while RDS CPU stays low, which causes should you investigate?
7. Why do virtual threads not solve JDBC connection limits?
8. When HPA scales out Pods, how do total Hikari pools and outbound HTTP sockets change?
9. Why is a concurrency-limiting semaphore not equivalent to a QPS rate limit?
10. What happens when an app retries 3 times across multiple layers while downstream is overloaded?
11. Why might `@Async` fail to run asynchronously during self-invocation?
12. Which metrics must you measure before increasing `maximumPoolSize`?
13. What is the difference between CPU request and CPU limit in an ACK Pod?
14. Why can enabling `spring.threads.virtual.enabled=true` render traditional thread pool settings ineffective?
15. What is the relationship between short transactions, active Hikari connections, and p99 latency?

## 24. References

Use the references below and cross-check the **exact SDK, framework, service, and instance versions** in production:

- [Spring Boot 3.4 — Common Application Properties](https://docs.spring.io/spring-boot/3.4/appendix/application-properties/) — Tomcat threads, task execution, virtual threads, and runtime settings.
- [Spring Boot 3.4 — Virtual threads](https://docs.spring.io/spring-boot/3.4/reference/features/spring-application.html) — Java 21+ requirements, platform thread pool caveats, and keep-alive.
- [Spring Framework — ThreadPoolTaskExecutor](https://github.com/spring-projects/spring-framework/blob/main/spring-context/src/main/java/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.java) — core, max, queue, rejection, and monitoring relationships.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP/wiki/Configuration) — `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `maxLifetime`, and keepalive.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing) — compact sizing and dependence on DB CPU/IO capacity.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — `ConnectionProvider`, per-host pools, pending acquire, and response/connect timeouts.
- [Alibaba Cloud RDS MySQL — Maximum connections parameters](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/modify-the-parameters-that-specify-the-maximum-number-of-connections-to-an-apsaradb-rds-for-mysql-instance) — `max_connections` and `max_user_connections`.
- [Alibaba Cloud RDS MySQL — Too many connections](https://www.alibabacloud.com/help/en/rds/support/what-do-i-do-if-the-number-of-connections-to-an-apsaradb-rds-for-mysql-instance-reaches-the-upper-limit) — diagnosing sessions and database connection limits.
- [Alibaba Cloud ACK — Horizontal Pod Autoscaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/horizontal-pod-autoscaling) — workload scaling via CPU/memory/custom metrics.
- [Alibaba Cloud ACK — Auto Scaling Overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/) — workload scaling and node scaling.
- [Alibaba Cloud ARMS — Thread pool and connection pool monitoring](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/thread-pool-monitoring) — agent/edition support and pool metrics.
- [Alibaba Cloud ARMS — Application monitoring metrics](https://www.alibabacloud.com/help/en/arms/application-monitoring/developer-reference/application-monitoring-metrics) — thread/connection/JVM/host metrics.
- [Alibaba Cloud CloudMonitor — MySQL metrics](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/integrate-apsaradb-rds-for-mysql) — current connections, active queries, slow queries, and errors.

**Key takeaway:** size pools according to **per-instance CPU and RAM, measured wait times, dependency capacity, and cluster-wide max replicas**. Keeping queues, timeouts, and retries bounded, shortening transactions, and reusing clients consistently yield better results than mechanically raising thread or connection counts.
