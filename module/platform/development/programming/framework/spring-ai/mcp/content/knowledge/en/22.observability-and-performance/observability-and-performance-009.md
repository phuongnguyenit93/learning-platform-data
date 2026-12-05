# Pinpointing Bottlenecks in Thread Pools, Network Connections, and Dependent Services

In the **Observability and Performance Optimization** chapter of the **SPRING_AI_MCP** module, this lesson teaches how to diagnose **why an MCP tool call is slow or times out** when a Spring AI application uses `ChatClient` to connect **MCP Clients/Servers** and access **tools, resources, and prompts** over the Model Context Protocol (MCP). Three common bottleneck sources are **thread pools/queues**, **network connections/transport**, and **dependent services** (databases, HTTP APIs, auth services, model providers, etc.). They share identical user-facing symptoms—“the assistant responds slowly”—yet have completely different root causes and fixes.

Running example: a user asks “What is the status of order DH-1001?”; `ChatClient` calls the model, the model proposes `lookup_order`, Spring AI invokes the MCP Client, the MCP Client sends `tools/call` over Streamable HTTP or `stdio`, the MCP Server queries the Orders API and database, and returns the result to the model. Wait time may stem from **queued workers**, **waiting for pooled connections**, **DNS/TLS/HTTP**, **database connections**, **slow queries**, **downstream API quotas**, or **model inference**. Without per-stage measurements, blindly “raising `maxPoolSize`” or “retrying every timeout” can make things worse.

Our practical objective is building **observable evidence**: latency histograms, p95/p99, queue depth, active threads, pending connection acquisitions, in-flight requests, error/timeout categories, and distributed traces with correlation IDs. Then use load testing and fault injection to separate **local saturation**, **transport saturation**, and **downstream saturation**, verifying that changes genuinely improve SLOs without leaking data or executing side-effecting tools twice.

> **Version note:** Spring AI, Spring Boot, Micrometer, Reactor Netty, and the MCP Java SDK evolve metric names, transport configuration, auto-observation features, and lifecycles across releases. Examples below illustrate **architectural patterns and application code** for compatible Spring Boot 3.x / Spring AI lines; verify your project's **BOM, public APIs, metric names, and actual transports** before applying them. Metrics prefixed with `app.mcp.` are defined by these examples, **not default MCP metrics**. All benchmark numbers are **hypothetical scenarios for reasoning**, not measurements from your system.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Map the `ChatClient → model → ToolCallback → MCP Client → MCP Server → downstream` path and spot every potential wait point.
2. Distinguish **latency caused by queuing**, **connection waits**, **dependent service execution**, and **model token generation**.
3. Read and explain p50/p95/p99, throughput, concurrency, error rate, timeout rate, queue size, active threads, pending connections, CPU, and GC.
4. Apply **Little's Law** to sanity-check concurrent request counts without confusing concurrency with thread counts in non-blocking models.
5. Distinguish `ThreadPoolTaskExecutor`, Servlet/Tomcat request threads, Reactor Netty event loops, virtual threads, and MCP Java SDK workers.
6. Recognize signs of thread pool starvation, bounded/unbounded queues, blocking on an event loop, and thread contention.
7. Break network latency into **pool acquisition, DNS, TCP connect, TLS handshake, request send, time-to-first-byte, and body/stream consumption**.
8. Diagnose `stdio` pipe backpressure and Streamable HTTP session/connection issues without blaming the backend wrongly.
9. Measure latency separately for the Orders API, database/HikariCP, OAuth/JWKS, and model provider.
10. Create **Micrometer timers/gauges/counters** and traces with safe cardinality, keeping tokens and customer data out of metrics.
11. Design timeout budgets, concurrency limits, bulkheads, circuit breakers, and retry policies **that never create duplicate side effects**.
12. Design load tests, stress tests, fault-injection experiments, and bottleneck investigation runbooks with verified outcomes.

## 2. Path of an MCP Tool Call: Where Is It Slow?

```mermaid
flowchart LR
    U[User] --> H[Spring AI Host]
    H --> M[ChatModel provider]
    M -->|Tool call| C[ToolCallback]
    C --> CL[MCP Client]
    CL --> T[stdio / Streamable HTTP]
    T --> S[MCP Server]
    S --> A[AuthN/AuthZ]
    A --> W[Worker / Event loop]
    W --> API[Orders API]
    API --> CP[DB connection pool]
    CP --> DB[(Database)]
    DB --> CP
    CP --> API
    API --> W
    W --> S
    S --> T
    T --> CL
    CL --> C
    C --> H
    H --> M
    M --> H
    H --> U
```

A tool-using conversation usually involves **at least two model turns**: the model selects tools, then interprets results. When the model picks multiple tools, downstream hops multiply. Always separate **total conversation time** from **tool-only time**.

### 2.1. Decomposing Latency

An approximate model for a synchronous tool call:

\[
T_{\text{tool}} =
T_{\text{hostQueue}} +
T_{\text{transportAcquire}} +
T_{\text{networkRequest}} +
T_{\text{serverQueue}} +
T_{\text{auth}} +
T_{\text{backend}} +
T_{\text{networkResponse}} +
T_{\text{decode}}
\]

Where:
- `T_hostQueue`: waiting for an executor or bulkhead permit to run the callback.
- `T_transportAcquire`: waiting for a pooled HTTP connection or spawning a process/session.
- `T_networkRequest`: DNS/TCP/TLS/request transmission when no reusable connection is warm.
- `T_serverQueue`: waiting for a request worker, event loop, application executor, or rate limiter.
- `T_auth`: verifying JWT, scopes, object-level policy, and sometimes calling JWKS/introspection.
- `T_backend`: calling the Orders API, acquiring a DB connection, executing queries/transactions.
- `T_networkResponse`: receiving HTTP/SSE response bytes or reading stdout.
- `T_decode`: parsing JSON-RPC and mapping the result into a tool response.

This formula is an **additive timing framework**, not a claim that every stage is independently measurable or sequential in async systems. Under concurrency, steps overlap; traces reveal the **critical path**, rather than summing every child span onto the parent duration.

Total request time:

\[
T_{\text{chat}} \approx
T_{\text{model-choose}} +
T_{\text{tool-critical-path}} +
T_{\text{model-final}} +
T_{\text{host-overhead}}
\]

When multiple tools run in parallel, `T_tool-critical-path` approximates the slowest branch **plus sequential dependencies**, not the sum of all tools.

### 2.2. Asking the Right Diagnostic Questions Before Optimizing

| Symptom | Hypothesis to Test | Evidence Needed |
|---|---|---|
| High p99, steady p50 | Tail latency, queuing, contention, GC, retries | Histograms + thread/connection queues |
| Throughput plateaus early | Pool, CPU, quota, or downstream saturation | Arrival rate, completion rate, utilization |
| Low CPU yet very high latency | Threads blocked on I/O, locks, or connections | Thread dumps, pending pools, downstream spans |
| Only one MCP Server is slow | Server-specific network/backend or catalog/version issue | Per-connection metrics + traces |
| Only HTTP MCP is slow | HTTP pool, TLS, proxy, or session issue | HTTP client phases, connection metrics |
| Only stdio MCP is slow | Child process CPU, pipes, logging, or framing | Child CPU, pipe backlog, stderr |
| One read tool slow, others fast | Query, index, remote API, or business hot spot | Per-tool spans, DB plans, dependency timers |
| Final answer slow despite fast tools | Post-tool model inference | Model spans, tokens/sec, provider latency |
| Timeout rate rises after adding retries | Retry amplification | Attempts per request, retry budgets, dependency load |

**Never jump to conclusions from a single chart.** Rising p99 can stem from thread starvation, JVM GC, external API latency, or the model provider. Gather at least one measurement **pinpointing the wait stage** and one experiment confirming root cause.

## 3. Three Bottleneck Categories and Responsibility Boundaries

### 3.1. Thread Pool / Scheduler Saturation

Signs:
- `activeThreads` near its cap.
- `queueDepth` climbing steadily.
- **Submit → start** wait time rising.
- `RejectedExecutionException` or queue timeouts.
- CPU may stay **low** if threads block on I/O.
- Thread dumps show many `WAITING`/`TIMED_WAITING` frames on HTTP clients, DB pools, or locks.

Fixes depend on whether threads are **computing**, **waiting on I/O**, or **locked**. Adding threads when the database pool is exhausted merely creates a longer line of waiting workers.

### 3.2. Network / Transport Saturation

Signs:
- Long HTTP connection acquisition waits.
- Connect timeouts, TLS handshake delays, connection resets, pending pool counts.
- Gateway `502/503/504`, HTTP `429`, dropped streams.
- Elevated DNS or proxy latency.
- Over stdio: busy child process, blocked pipes, or logs flooding stdout.

Fixes: verify pool settings on the right client instance, keep-alive/HTTP/2 semantics, timeout budgets, proxies/gateways, DNS/TLS, and stream lifecycles. **Never blindly raise HTTP connection limits** when downstream is already overloaded or rate-limited.

### 3.3. Downstream Dependency Saturation

Signs:
- Orders API spans dominate tool latency.
- DB query p95 rises alongside high lock waits.
- HikariCP `pending connections` climbs with active connections pinned at max.
- Downstream returns `429/503` or hits concurrency caps.
- Periodic slowdowns during OAuth introspection or JWKS refreshes.
- Model provider queuing, rising TTFT, or falling tokens/sec.

Fixes: tune queries/indexes, shorten transactions, cap fan-out, cache legitimately, scale downstream capacity, and prevent retry storms. Never bypass permissions or quotas with service-admin credentials as a “workaround.”

### 3.4. One Symptom Can Mask Another Root Cause

If the DB pool runs out of connections, MCP Server threads block waiting on the DB. Consequently:
- The MCP Server thread pool fills up.
- HTTP responses stall.
- Clients time out.
- Host retries multiply incoming calls.

**The true root cause is the DB pool or long transactions**, even though outer layers report network and thread-pool errors. Trace from **the slowest span down to the deepest dependency** instead of patching the first symptom visible.

## 4. Defining SLOs and Baselines Before Tuning Configuration

### 4.1. Suggested SLIs

User-centric indicators:

- `chat_answer_latency`: elapsed time until a valid final answer arrives.
- `mcp_tool_call_latency`: time from host dispatch until a tool result or protocol error returns.
- `mcp_tool_success_rate`: **business** success rate (never count `isError=true` as success just because HTTP returned 200).
- `mcp_tool_timeout_rate`: fraction of requests missing their deadline.
- `dependency_availability`: fraction of downstream calls honoring contract.
- `side_effect_uncertain_rate`: side-effecting actions ending in `UNKNOWN`.
- `queue_wait_latency`: wait time before a worker begins execution.
- `connection_acquire_latency`: time waiting for a pooled connection when measurable.

Set SLOs **per use case**: read-only `lookup_order` has different targets than `generate_report` or `cancel_order`. Thresholds must be agreed upon by operations, never copied from sample numbers as MCP standards.

### 4.2. Hypothetical Baseline Example

| Signal (Hypothetical) | Normal Load | Under Higher Load | Clue |
|---|---:|---:|---|
| Tool p50 | 110 ms | 130 ms | Most requests stay fast |
| Tool p95 | 260 ms | 980 ms | Queuing/tail begins climbing |
| Tool p99 | 430 ms | 2,800 ms | Severe tail degradation |
| Queue wait p95 | 4 ms | 620 ms | Suspect executor saturation |
| HTTP connection acquire p95 | 2 ms | 15 ms | Not the primary bottleneck yet |
| Orders API p95 | 180 ms | 210 ms | Downstream largely steady |
| Error rate | 0.2% | 5% | Likely queue timeouts/rejections |

**Reasoning:** here, `queue wait` climbed sharply alongside p95/p99 while Orders API and HTTP acquire stayed flat. Prioritize **measuring executor saturation and why workers stay occupied**. Still confirm with thread dumps, traces, and controlled load tests—never conclude with certainty from a single table.

### 4.3. Never Look Only at Averages

With 99 requests at 100 ms and 1 request at 5,000 ms, the mean looks benign while one user waited 5 seconds. You need well-resolved histograms and p95/p99 over windows with sufficient samples.

**Never average per-instance p95s to compute system-wide p95.** Aggregate histogram buckets/observations as supported by your monitoring backend, then compute the combined quantile rather than averaging quantiles.

## 5. Little's Law and Queuing: Estimating Reasonable Concurrency

In a stable system, Little's Law states:

\[
L=\lambda W
\]

Where:
- `L`: average number of jobs in the system (both executing **and** waiting).
- `\lambda`: steady-state arrival/completion throughput (jobs/s).
- `W`: average time a job spends in the system (s).

Hypothetical example: 25 tool calls/sec with 0.4 s average duration:

\[
L = 25 \times 0.4 = 10 \text{ average concurrent tool calls}
\]

**Do not conclude you need exactly 10 Java threads.** If callbacks are blocking and hold a worker for the full 0.4 s, you need enough concurrency capacity plus headroom. If callbacks are non-blocking, 10 in-flight operations can run on fewer threads. If `W` includes queue wait, `L` covers queued + executing jobs, not active workers alone.

### 5.1. When Throughput Exceeds Capacity

Suppose a blocking worker pool has 8 threads and each job holds a thread for 0.4 s on average. Ideal peak capacity is near:

\[
\mu_{\max} \approx 8 / 0.4 = 20 \text{ jobs/s}
\]

Sustaining 25 jobs/s causes queues to grow without bound unless backpressure/limits reject excess load or service time improves. Real systems also pay CPU, locking, I/O variance, and framework overhead, so 20 jobs/s is **not a guaranteed ceiling**.

### 5.2. Tail Latency Spikes Before 100% Utilization

Near saturation, variance in arrivals and service times drives sharp spikes in queue waits and p99. Never size pools tightly to average load. Always:
- Measure peak and burst arrival rates.
- Track p95/p99 service time and queue wait.
- Enforce bounded queues and backpressure.
- Test realistic load profiles (not just constant RPS).
- Bound concurrency to downstream backend capacity.
- Account for CPU, memory, and replica counts.
- Verify failure behavior when traffic exceeds projections.

### 5.3. Never Infer Health from Low CPU Alone

25% CPU + long thread queues often signals **I/O-bound** blocking. 95% CPU + long queues usually points to CPU-bound work, serialization, or GC contention. Yet inside containers with cgroup quotas, a process can suffer CPU throttling even when host CPU looks low. Inspect `process CPU`, `system CPU`, cgroup throttled time, GC pauses, and thread states together.

## 6. `ThreadPoolTaskExecutor` in Spring Boot: Right Place, Right Purpose

### 6.1. One Executor Does Not Govern Every Thread

A Spring AI/MCP app can contain:
- Tomcat/Jetty request threads for Spring MVC.
- Reactor Netty event-loop threads for WebFlux and reactive HTTP clients.
- Application `ThreadPoolTaskExecutor` beans for blocking tool work.
- MCP Java SDK transport workers/schedulers.
- HikariCP database pool: **a connection pool**, not a Java thread pool.
- HTTP client worker threads.
- Virtual threads where enabled by JDK/framework config.
- Model provider SDK or async task executors.

**Declaring a new `ThreadPoolTaskExecutor` bean does not automatically attach it to every MCP tool handler.** It only takes effect where the app or framework **actually submits work to that executor**. Verify execution paths in tests before assuming changing `corePoolSize` will affect tool latency.

### 6.2. Bounded Executor Example

```java
package example.observability;

import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ToolExecutorConfiguration {

    @Bean(name = "mcpBlockingToolExecutor")
    ThreadPoolTaskExecutor mcpBlockingToolExecutor() {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();

        executor.setThreadNamePrefix("mcp-blocking-");
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(32);
        executor.setKeepAliveSeconds(30);
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(15);

        return executor;
    }
}
```

**Numbers 8/16/32 are illustrative**, not sizing recommendations. With a positive-capacity queue, `ThreadPoolExecutor` typically **queues tasks once core threads are busy before scaling up to `maxPoolSize`**. With an oversized or unbounded queue, the pool may never grow to max size as expected; queue sizing often impacts behavior more than `maxPoolSize`.

`AbortPolicy` fails fast rather than queuing unboundedly. Pair it with a handler that turns rejections into **controlled backpressure errors**, without dumping stack traces or blindly retrying mutations. `CallerRunsPolicy` executes rejected tasks on the **caller thread (potentially an event loop or servlet request thread)**—dangerous for blocking tasks because it stalls request ingress. Never pick a rejection policy merely “to avoid exceptions.”

### 6.3. Measuring Queue Wait Separately from Execution Time

Putting a timer solely around the handler method misses how long the task **sat in the queue before starting**. Instead:
- Capture `submittedAt` on enqueue.
- Capture `startedAt` when the worker starts.
- `queueWait = startedAt - submittedAt`.
- `executionTime = finishedAt - startedAt`.
- `endToEnd = finishedAt - submittedAt`.

A simple wrapper:

```java
package example.observability;

import java.time.Duration;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicInteger;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class TimedExecutor {

    private final Executor delegate;
    private final Timer queueWait;
    private final Timer workTime;
    private final AtomicInteger submitted = new AtomicInteger();

    public TimedExecutor(
            Executor delegate,
            MeterRegistry meters) {
        this.delegate = delegate;
        this.queueWait = meters.timer(
            "app.mcp.executor.queue.wait", "pool", "blocking-tools");
        this.workTime = meters.timer(
            "app.mcp.executor.work", "pool", "blocking-tools");
    }

    public void execute(Runnable task) {
        long enqueuedAt = System.nanoTime();
        submitted.incrementAndGet();

        try {
            delegate.execute(() -> {
                long startedAt = System.nanoTime();
                queueWait.record(
                    Duration.ofNanos(startedAt - enqueuedAt)
                );
                try {
                    task.run();
                } finally {
                    workTime.record(
                        Duration.ofNanos(
                            System.nanoTime() - startedAt
                        )
                    );
                    submitted.decrementAndGet();
                }
            });
        } catch (RuntimeException error) {
            submitted.decrementAndGet();
            throw error;
        }
    }

    public int submittedButNotFinished() {
        return submitted.get();
    }
}
```

This is an **illustrative application wrapper**. `submittedButNotFinished` tracks queued + executing tasks, **not queue depth alone**. If the executor shuts down or cancels unstarted tasks, counters need dedicated cleanup; production code should use proper `ThreadPoolExecutor`/task instrumentation to avoid drift. Always use `System.nanoTime()` for elapsed durations, never wall-clock time subject to NTP jumps.

### 6.4. When Should You NOT Grow the Thread Pool?

- Thread dumps show most workers **blocked waiting on Hikari connections**.
- Downstream `429` or `503` responses signal quota exhaustion.
- CPU is already throttled, so extra threads add context-switching overhead.
- A `synchronized` block or lock serializes all tasks anyway.
- A synchronous tool callback is blocking the event loop.
- Memory/stack footprints or open connections would exceed container limits.
- A business API lacks idempotency, so higher parallelism causes races or duplicate writes.

In all these cases, **bounding concurrency** or shortening connection/lock hold times beats adding threads.

## 7. Spring MVC, WebFlux, and Virtual Threads: Different Observation Signals

### 7.1. Servlet / Spring MVC

Synchronous HTTP handling holds a servlet worker thread. When an endpoint calls `ChatClient.call()` and waits on the model/tools over the network:
- Servlet threads remain occupied throughout I/O.
- Once request threads hit max, new requests queue at the servlet container.
- Thread dumps show threads blocked in HTTP client calls.
- Depending on architecture, async handling, virtual threads, or bounded concurrency may help.

**Do not blame every slow `http.server.requests` metric on MCP tools**; pre-tool/post-tool model inference and container request queues also contribute latency.

### 7.2. WebFlux / Reactor Netty

Event loops excel at non-blocking work and **must never run slow blocking handlers**. Calling:
- `Thread.sleep(...)`;
- synchronous `JdbcTemplate` queries;
- blocking HTTP clients;
- blocking local filesystem I/O;
- heavy CPU-bound Java computations;

directly on an event loop stalls many concurrent connections at once.

Mitigations:
- Use non-blocking downstream clients where appropriate.
- When blocking APIs are unavoidable, offload onto a bounded blocking scheduler/executor.
- Monitor Reactor Netty event-loop delay, active tasks, thread dumps, and blocking detection (e.g., BlockHound) in tests.
- Ensure **security and tracing context propagation** across Reactor schedulers; never stuff roles or access tokens into `ToolContext` as a quick workaround.

Never call `subscribe()` inside an HTTP handler just to “return fast,” losing tool lifetime tracking, authorization, and outcome reporting.

### 7.3. Virtual Threads

JDK 21+ and Spring Boot can enable virtual threads on certain execution paths, yet:
- Virtual threads lower the cost of blocking platform threads, **without increasing database or downstream API capacity**.
- Semaphores and bulkheads are still needed to prevent thousands of virtual threads from slamming a 20-connection DB pool.
- `synchronized` pinning or native blocking must be measured via JFR on your exact JDK version.
- Virtual-thread apps still suffer **connection pool starvation**, rate limits, and lock contention.

Tests must confirm the executor/framework is actually using virtual threads rather than assuming global flags migrated every tool callback.

## 8. Micrometer and Actuator: Adding Grounded Measurements

### 8.1. Common Dependencies

For Spring Boot with Micrometer/Actuator (Maven example):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Versions are normally managed by Spring Boot's BOM. Distributed tracing also requires a Micrometer tracing bridge and exporter matching OpenTelemetry/Zipkin per architecture.

Example test configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  tracing:
    sampling:
      probability: 0.1
```

**Never expose `/actuator/prometheus`, `/actuator/env`, `/actuator/heapdump`, or thread-dump endpoints publicly.** Lock down observability endpoints with network rules, RBAC, and authentication, and disable secret-bearing endpoints. `0.1` sampling is illustrative; balance diagnostic detail against overhead.

### 8.2. Suggested Metric Set

| Group | App or System Metric | Used to Identify |
|---|---|---|
| Host | `app.mcp.chat.duration` | Total `ChatClient` turn duration |
| Model | `app.mcp.model.duration` | Model/provider slowness |
| Tool callback | `app.mcp.tool.duration` | Tool-level execution time |
| Executor | `app.mcp.executor.queue.wait` | Worker queue wait |
| Executor | `app.mcp.executor.work` | Processing time after worker starts |
| Executor | `app.mcp.executor.active` | Busy workers |
| Executor | `app.mcp.executor.queue.depth` | Queue backlog |
| HTTP client | `app.mcp.http.acquire.duration` | Pooled connection acquisition wait |
| HTTP client | `app.mcp.http.response.duration` | Network/response latency |
| DB | `hikaricp.connections.active` / `pending` | DB connection exhaustion |
| JVM | `jvm.threads.live` / `jvm.gc.pause` | Thread/GC health |
| Dependency | `app.mcp.orders_api.duration` | Slow Orders API |
| Reliability | `app.mcp.tool.failures` | Classified error counts |
| Reliability | `app.mcp.tool.unknown_outcomes` | Side effects with unknown outcome |

`app.mcp.` names are **custom proposals**; `hikaricp.*` and `jvm.*` are **common defaults** that appear only when their binders are active. Spring AI and Micrometer conventions vary by release. **Verify `/actuator/metrics` or your live registry** instead of assuming a metric exists automatically.

### 8.3. Instrumenting a Tool with `Timer.Sample`

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class ObservedOrderTools {

    private final OrderService orders;
    private final MeterRegistry metrics;

    public ObservedOrderTools(
            OrderService orders,
            MeterRegistry metrics) {
        this.orders = orders;
        this.metrics = metrics;
    }

    @Tool(
        name = "lookup_order",
        description = "Look up an order the user is permitted to view"
    )
    public OrderSummary lookup(
            @ToolParam(description = "Order ID such as DH-1001")
            String orderId) {

        Timer.Sample sample = Timer.start(metrics);
        String outcome = "success";

        try {
            // OrderService MUST check principal, tenant, and object ACL.
            return orders.findAuthorizedOrder(orderId);
        } catch (RuntimeException error) {
            outcome = "error";
            throw error;
        } finally {
            Timer timer = Timer.builder("app.mcp.tool.duration")
                .description("Business tool handler duration")
                .tag("tool", "lookup_order")
                .tag("outcome", outcome)
                .register(metrics);

            sample.stop(timer);
        }
    }
}
```

`OrderService` and `OrderSummary` are **application classes you implement**. `@Tool` can register local tool calling or be exposed via a supporting MCP Server adapter depending on your Spring AI version. This timer measures **only handler execution time**, **excluding pre-handler queue wait**, transport latency, and model latency. Avoid **double counting** if the framework already observes the exact same boundary.

### 8.4. Gauges for the Executor Actually in Use

```java
package example.observability;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ExecutorMetricsConfiguration {

    @Bean
    ApplicationRunner bindMcpExecutorMetrics(
            @Qualifier("mcpBlockingToolExecutor")
            ThreadPoolTaskExecutor executor,
            MeterRegistry registry) {

        return args -> {
            Gauge.builder(
                "app.mcp.executor.active",
                executor,
                e -> e.getActiveCount()
            ).tag("pool", "blocking-tools")
             .register(registry);

            Gauge.builder(
                "app.mcp.executor.queue.depth",
                executor,
                e -> e.getThreadPoolExecutor().getQueue().size()
            ).tag("pool", "blocking-tools")
             .register(registry);

            Gauge.builder(
                "app.mcp.executor.pool.size",
                executor,
                e -> e.getPoolSize()
            ).tag("pool", "blocking-tools")
             .register(registry);
        };
    }
}
```

Running inside `ApplicationRunner` ensures Spring has initialized the executor before calling `getThreadPoolExecutor()`. Note that some registries hold **weak references** to gauge targets or manage lifecycle bindings differently—verify live values in monitoring. Above all: **this executor must be the one actually executing the work**. A gauge pinned at 0 proves nothing if MCP callbacks actually run on a different pool.

### 8.5. Counters vs. Timers vs. Histograms

- Counter: cumulative event counts, such as `timeout_total` or `rejection_total`.
- Timer: invocation counts plus durations per operation.
- Gauge: instantaneous readings, such as active threads or pending connections.
- Distribution summary: response byte sizes or sampled queue depths.
- Histogram: latency distributions for computing window percentiles.

**Slowly polled queue-depth gauges can miss brief bursts**; pair them with queue-wait histograms, rejection counters, and traces. Never use an “average latency” to represent tail behavior.

## 9. Tracing: Locating Which Hop Is Actually Slow

### 9.1. Target Span Tree

```text
HTTP POST /assistant/chat                 [server span]
  ├─ chatclient.model.select             [client/model]
  ├─ chatclient.tool.lookup_order        [host tool callback]
  │    └─ mcp.client.tools_call          [MCP client]
  │         └─ HTTP POST /mcp            [network client]
  │              └─ mcp.server.tools_call [server handler]
  │                   ├─ authz.evaluate
  │                   └─ orders_api.lookup [downstream client]
  │                        └─ db.query    [database]
  └─ chatclient.model.final              [client/model]
```

This is a **target trace structure**, not auto-generated Spring AI span names. Spans only connect across the network when **context propagation** and compatible sampling/collectors exist. Over `stdio`, propagation mechanics differ from HTTP; never assume every MCP SDK forwards W3C `traceparent` inside JSON-RPC `_meta` automatically.

### 9.2. A Good Trace Answers Three Questions

1. **Where did time go?** Long host tool span with short server handler span points to pool/network/serialization. Long server span with long DB span points to DB.
2. **How many calls happened?** One chat request can loop multiple tools, retry on faults, or fan out. One trace ID does not equal one attempt when retries occur.
3. **Where did errors originate?** `CallToolResult.isError=true` is a tool execution error, distinct from a JSON-RPC protocol `error` or a resultless HTTP timeout.

When traces have gaps, instrument the unmeasured boundary rather than guessing across the gap.

### 9.3. Span Signals and Safe Labels

Safe low-cardinality tags:
- `tool.name=lookup_order`.
- `mcp.connection=orders-http` (trusted registry alias).
- `transport=streamable-http`.
- `outcome=success|tool_error|protocol_error|timeout`.
- `dependency=orders-api`.
- `retry.attempt=1` or a small bounded bucket.

Handle with extreme caution:
- `user.id`, `tenant.id`, `orderId`.
- Raw arguments, prompts, results.
- OAuth tokens, cookies, session credentials.
- URLs with sensitive query parameters.
- Exception messages carrying PII, SQL, or private file paths.

**High-cardinality tags** (trace ID, order ID, user ID) must never enter metric labels. Correlation IDs can reside in access-controlled logs/spans governed by retention and redaction policies.

### 9.4. Overlapping Spans and “Unaccounted” Time

When a 1,500 ms parent span contains two parallel child spans of 1,000 ms each, the parent does not have to be 2,000 ms. To find the critical path:
- Inspect the span Gantt timeline.
- Compare **wall-clock duration**, not summed child durations.
- Measure queue wait and pending connection wait apart from handler execution.
- Check clock skew across hosts if timestamps look inconsistent.
- Use service graphs and error rates to isolate affected dependencies.

### 9.5. Sampling and Hunting Rare Failures

10% sampling can miss rare p99 spikes. During investigations:
- Temporarily raise sampling **with time bounds** on key routes/environments where permitted.
- Use head or tail-based sampling if supported by your pipeline.
- Keep metric histograms enabled so tails stay visible even when traces drop.
- Never turn on raw prompt/token logging “for quick debugging.”
- Use correlation IDs or exemplars to link metrics to traces where supported.

## 10. Diagnosing Connection Pools and Network Latency

### 10.1. Breaking Down HTTP Phases

An HTTP request to an MCP Server involves:

```text
t0  submit HTTP request
t1  acquire connection from pool
t2  DNS lookup (if new connection)
t3  TCP connection established
t4  TLS handshake completed
t5  request headers/body sent
t6  first response headers/bytes received (TTFB)
t7  response body/stream complete
t8  MCP JSON-RPC decode complete
```

DNS/TCP/TLS **do not run on every request** under connection reuse or HTTP/2 multiplexing. Instrument using your actual HTTP client's APIs (Reactor Netty, JDK `HttpClient`, Apache HC5, or SDK transport hooks). Never assume “MCP provides one universal `connectTimeout` property for every client” without verifying.

### 10.2. Timeout Types to Distinguish

| Type | Condition | Can You Infer Request Never Executed? |
|---|---|---|
| Connection acquisition timeout | Could not borrow a connection | Usually not sent on that connection; verify dispatcher evidence |
| DNS failure | Hostname resolution failed | Request did not reach target via that connection |
| TCP connect timeout | Socket connection never established | Usually no HTTP body sent |
| TLS handshake failure | Secure channel failed | Never disable TLS verification; request unsent on that channel |
| Response/read timeout | Request sent or response streaming | **No**; backend may have committed |
| HTTP gateway 504 | Proxy timed out waiting on upstream | **No**; upstream may have processed it |
| Stream idle timeout | Stream silent past idle limit | Does not prove background task/job stopped |
| Total request deadline | End-to-end budget expired | Does not imply side effects rolled back |

Proper timeout handling requires **outcome classification**. For `cancel_order` after the request may have left the host, the honest status is `UNKNOWN` until reconciled—not `FAILED_FINAL` just because the client timed out.

### 10.3. Pool Wait vs. Truly Slow Network

Suppose connection acquisition p95 = 900 ms, new TCP/TLS = 20 ms, and TTFB = 90 ms. Here, **pool wait** dominates network transit. Increasing `readTimeout` will not drain the pool backlog. Investigate:
- Max connections vs. in-use and pending counts.
- HTTP keep-alive and connection reuse.
- Number of long-lived open streams.
- Unconsumed or unclosed response bodies leaking connections.
- Session and timeout lifecycles.
- Unrelated requests accidentally sharing the same pool.
- Downstream concurrency/bulkhead limits.

**HTTP/2 multiplexing and long-lived streams** break the “one request = one connection” mental model. Rely on active stream counts, pending acquisitions, and actual implementation metrics rather than assuming one HTTP connection handles one MCP call at a time.

### 10.4. Streamable HTTP Specifics

MCP over Streamable HTTP uses standard HTTP request/response or streaming responses depending on protocol version. Monitor:
- Exact endpoint URLs and TLS identity.
- SDK-managed sessions and headers.
- Reverse-proxy buffering on streaming/SSE responses.
- Load-balancer/reverse-proxy connection and idle timeouts.
- Session expiration and re-initialization.
- Stream closure and resource release.
- Concurrent `tools/call` volume.
- `401/403` authorization errors classified distinctly from network restarts.

Never auto-restart or retry a side-effecting tool solely because an HTTP session dropped. A new session does not prove the prior operation never ran.

## 11. `stdio`: Processes, stdout, and Backpressure

`stdio` avoids HTTP connection pools for host↔server traffic, yet still suffers **I/O and process bottlenecks**.

### 11.1. Signs of `stdio` Bottlenecks

- High child-process CPU or long GC pauses.
- `stdout` blocked because the host drains output too slowly.
- Host `stdin` writes blocking or hitting broken pipes.
- Server printing debug logs to `stdout`, corrupting MCP framing.
- A single blocking tool handler stalling all other requests in the process.
- Excessive child process spawns/restarts.
- Server holding in-memory locks/queues or waiting on downstream DBs.
- Huge tool payloads causing slow JSON serialization.

### 11.2. What to Measure

| Source | Signals to Collect | Scope |
|---|---|---|
| Host | Message send/receive times, queue, parse times | MCP Client |
| Child process | CPU, RSS, thread states, GC, uptime | MCP Server process |
| `stdio` pipe | Bytes in/out, backlog/blocking | Transport IPC |
| Server handler | Per-tool duration, concurrency, outcomes | Tool code |
| Backend | Query/API latency | Dependencies |
| Lifecycle | Process exits, restart counts | Availability |

Never print ordinary metrics/logs to `stdout` when transport reserves it for MCP messages. Use `stderr`, files, or an out-of-band metrics exporter. For `stdio` MCP, **never assume an `/actuator` HTTP endpoint exists unless configured independently**.

### 11.3. Never Tune “HTTP Max Connections” for `stdio`

If the bottleneck sits in the `stdio` pipe or child process, Host HTTP pool settings are **irrelevant**. Conversely, the child process may use its own HTTP client to call the Orders API, making the **downstream HTTP pool inside the Server** the real place to measure. Always draw the right boundary and inspect the right client instance.



### 12.1. HikariCP: Connection Pool, Not a Thread Pool

Consider a tool handler:

```text
MCP handler
  -> OrderService
     -> repository
        -> HikariCP acquire DB connection
           -> SQL query
```

A single request might spend:
- 800 ms **waiting for a connection** from Hikari.
- 20 ms running the SQL query.
- 5 ms mapping the DTO.

Measuring only query execution misses the primary bottleneck. Useful Hikari metrics:
- `hikaricp.connections.active`.
- `hikaricp.connections.idle`.
- `hikaricp.connections.pending`.
- `hikaricp.connections.max`.
- `hikaricp.connections.acquire` / `usage` (per binder/version).

**Never assume `hikaricp.connections.max=20` should simply be bumped to 200.** Databases enforce session, CPU, and I/O limits; adding connections can increase lock contention and worsen p99. Inspect transaction hold times, slow queries, missing indexes, locks, and actual throughput first.

### 12.2. Orders API: Timeouts, Quotas, and Locks

An Orders API can:
- Return `429` under rate limits.
- Return `503` during deployments.
- Saturate its own internal worker pool.
- Exhaust its own downstream DB pool.
- Contend on row/mutex locks for a hot `orderId`.
- Trigger optimistic lock conflicts under concurrent updates.

When a tool slows down, compare:
- `mcp.server.handler.duration`.
- `orders_api.client.duration`.
- `orders_api.server.duration` if distributed tracing spans it.
- DB query spans and lock metrics.
- Retry attempts and response status codes per dependency.

If the MCP Server span is 1.5 s and the Orders API span is 1.4 s, investigate the Orders API before touching Host thread pools.

### 12.3. OAuth / JWKS / Introspection

Authentication itself is a dependency:
- Local JWT verification is fast once signing keys are cached.
- JWKS refreshes during key rotation trigger network calls.
- Opaque token introspection can hit the network per request depending on caching/policy.
- Identity provider outages stall or block `tools/call`.

**Never “fix” auth latency by disabling signature/audience validation or skipping authorization.** Measure cache TTLs, timeouts, retry budgets, and fail-closed behavior. When policy cannot verify permissions, the server must never default to ALLOW just to stay fast.

### 12.4. The Model Provider Is an Independent Dependency

`ChatClient` may call the model twice in a tool workflow. Model latency depends on:
- Provider queuing time.
- Time to first token (TTFT).
- Prompt and context size.
- Generated output token count.
- Large tool schemas inflating prompt processing.
- Model rate limits and extra turns triggered by tool errors.
- Streaming vs. non-streaming mode.

If tool handler p95 is only 100 ms while total chat p95 is 8 s, inspect model spans **before and after tools**. Never scale MCP Server CPU before checking whether the model provider is the bottleneck.

### 12.5. Fan-Out Turns One Request into Many Dependency Calls

One chat turn can trigger:
- 1 model request to pick tools.
- 3 MCP tool calls.
- 2 downstream API calls per MCP tool.
- 1 final model synthesis request.

At 10 chat requests/sec, downstream load reaches **60 API requests/sec** if each turn invokes 3 tools × 2 APIs. Model retries amplify fan-out further. Track:
- Tools per chat turn.
- Downstream calls per tool.
- Retry attempts per original intent.
- Peak concurrent connections.
- Rate limits per tenant, user, and service.

**Never capacity-plan solely from inbound `ChatClient` HTTP request rates.**


## 13. Hypothesis-Driven Diagnosis Instead of Symptom Guessing

### 13.1. Step 1: Bound the Scope and Incident Window

Before touching config:
1. Pick a **specific time window** showing elevated p95/p99.
2. Compare against a normal window with matching traffic mix.
3. Isolate routes: overall `ChatClient`, `lookup_order`, `cancel_order`, resources/prompts, and individual servers.
4. Confirm arrival counts, completions, rejections, timeouts, and retry attempts.
5. Check for recent deploys, JVM GC spikes, autoscaling, DB failovers, or model provider shifts.
6. Pull 3–5 **representative slow traces** across layers.
7. Check metrics for scrape gaps, sampling bias, or clock skew.
8. Write down your initial hypothesis, missing measurements, and falsification criteria.

**Every config change needs before/after measurements under equivalent load.** “Raised the timeout and errors vanished” proves nothing if p99 tripled and queues keep growing.

### 13.2. Step 2: Determine Whether Slowness Sits Before or After the MCP Server

Trace triage guide:

| Observation | What to Inspect First |
|---|---|
| `ChatClient` slow, `ToolCallback` fast | Model provider, prompt length, or tool-selection loop |
| Host `ToolCallback` slow, MCP Server handler fast | HTTP pool, network/proxy, callback scheduling, serialization |
| MCP Server handler slow, Orders API fast | Server worker queue, auth, JSON serialization, locks |
| Orders API span is long | DB acquire, queries, remote dependencies, locks, quotas |
| Traces missing server spans | Propagation, sampling, or clock skew; insufficient evidence to assume |
| Tool p99 climbs while server CPU stays low | Queue waits, I/O/connection acquisition, downstream |
| Tool latency scales with response payload size | Serialization, streaming, transfer, model context |
| Many tool calls per single chat | Model/tool loop, fan-out, retries, missing termination |

When MCP Client and Server do not share trace context, **correlate logs via an app-assigned request ID or operation ID**. Ensure that ID never grants permissions and never leaks tokens or PII.

### 13.3. Step 3: Separate Queue Wait, Connection Wait, and Backend Service Time

```mermaid
flowchart TD
    A[Tool latency p95/p99 rises] --> B{Queue wait rises?}
    B -- Yes --> C{Active workers near max?}
    C -- Yes --> D[Thread pool saturation / workers blocked on I/O?]
    C -- No --> E[Check scheduler, locks, rejections, instrumentation]
    B -- No --> F{HTTP connection acquire rises?}
    F -- Yes --> G[Pool saturation / stream leak / connection reuse]
    F -- No --> H{Downstream span rises?}
    H -- Yes --> I[API/DB/quota/lock/GC in dependency]
    H -- No --> J{Model/serialization/other spans rise?}
    J -- Yes --> K[Check model tokens, JSON size, context, GC]
    J -- No --> L[Instrumentation gap: collect more telemetry]
```

In practice, **multiple bottlenecks often occur together**. For example, a full DB connection pool stalls handlers, which then exhausts the Server thread pool. Resolving the issue permanently requires tracing causality, not picking one box in isolation.

### 13.4. Step 4: Change One Variable and Verify

If queuing is suspected:
- Shorten thread hold times or move blocking I/O to the right scheduler.
- Enforce bounded queues and backpressure.
- Size workers **in proportion** to downstream limits.
- Re-measure queue wait, rejections, p99, and CPU before/after.

If HTTP connections are suspected:
- Hunt for connection leaks or unclosed response bodies.
- Verify max connections and HTTP/2 multiplexing on the active client.
- Tune pending acquisition timeouts/budgets.
- Re-measure in-use/pending connections, connect/TLS latency, p99, and downstream error rates.

If backend is suspected:
- Inspect slow queries and DB locks.
- Add indexes or shorten transactions.
- Cache safely with scoped keys and TTLs—never across tenants.
- Cut fan-out/retries and cap concurrency.
- Re-measure dependency p95 and verify business correctness.

## 14. Diagnosing with Thread Dumps, JFR, and Profiling

### 14.1. When to Capture a Thread Dump

Capture when:
- Executor queues grow while CPU stays low.
- Servlet/request threads stay pinned abnormally long.
- Deadlocks or monitor contention are suspected.
- `ThreadPoolTaskExecutor.active` hits max while the handler timer doesn't climb.
- Certain MCP calls hang past expected dependency timeouts.

A sample thread dump frame:

```text
"mcp-blocking-7" WAITING
  at java.util.concurrent.locks.LockSupport.park(...)
  at ...HikariPool.getConnection(...)
  at ...OrderRepository.findById(...)
  at ...OrderTools.lookup(...)
```

This is an **illustrative stack trace**, not real output. When many workers park inside `HikariPool.getConnection(...)`, measure DB pool pending/acquire waits and transaction lifetimes; adding MCP Server threads will only pile more waiters onto the DB pool.

### 14.2. JVM Diagnostic Commands

Commands for authorized operators in permitted environments:

```bash
# Use only with the PID of a service you are authorized to operate.
jcmd <java-pid> Thread.print

# Inspect JVM status, depending on JDK and access policy.
jcmd <java-pid> VM.info

# Start Java Flight Recorder under controlled policy.
jcmd <java-pid> JFR.start name=mcp-diag settings=profile
```

These are **illustrative commands**, not instructions to execute during this lesson. Thread dumps and JFR recordings can expose class names, endpoints, and sensitive request data while adding overhead. Require operator authorization, short capture windows, and strict retention; never upload dumps to public channels.

### 14.3. Separating CPU-Bound Work from Blocking I/O

If threads stay `RUNNABLE` and CPU profiles point to JSON serialization, hashing, or loops, optimize the CPU hot path. If threads sit in `WAITING`/`TIMED_WAITING`, see whether they wait on connections, locks, sleeps, queues, or schedulers.

**A `RUNNABLE` thread is not always burning CPU** across all JVM/native I/O implementations. Combine CPU profiles, wall-clock/async-profiler flames, and traces so native socket waits are not mistaken for computation.

### 14.4. Never Leave Unbounded Profilers Running

JFR and async-profiler add overhead; production profiling requires careful monitoring. Never trigger full heap dumps just to investigate network latency. When heap or lock dumps are required, approve scope and data protection controls first. Start with lightweight metrics and tracing before escalating to targeted profiling.

## 15. Network Connections: Testing with Real Clients and Gateways

### 15.1. Measuring HTTP Phases in a Test Environment

Using `curl` against an **authorized test HTTP endpoint** to estimate DNS/TCP/TLS/TTFB (note: this does not test a full MCP workflow):

```bash
# TARGET_URL points to an authorized test endpoint.
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  "$TARGET_URL"
```

`time_...` values are cumulative **from request start**, not independent durations to sum directly. Subtract adjacent milestones to get per-phase durations. This also does not reflect Java HTTP pool wait times, since `curl` uses its own client/connection.

Real MCP endpoints may require specific headers, auth, sessions, and versioned JSON-RPC bodies. Never fire a bare `GET` without protocol framing and interpret `405` or `401` timings as real `tools/call` latency.

### 15.2. Scoping an HTTP Client Pool Properly

Example `WebClient` for a **downstream Orders API**—note this does not automatically wire into the Spring AI MCP Client:

```java
package example.observability;

import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class OrdersApiClientConfig {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider ordersConnectionProvider() {
        return ConnectionProvider.builder("orders-api")
            .maxConnections(40)
            .pendingAcquireTimeout(Duration.ofMillis(500))
            .build();
    }

    @Bean
    WebClient ordersApiWebClient(
            WebClient.Builder builder,
            ConnectionProvider ordersConnectionProvider) {

        HttpClient http = HttpClient
            .create(ordersConnectionProvider)
            .option(
                ChannelOption.CONNECT_TIMEOUT_MILLIS,
                1000
            )
            .responseTimeout(Duration.ofSeconds(3));

        return builder
            .baseUrl("https://orders-api.example.internal")
            .clientConnector(
                new ReactorClientHttpConnector(http)
            )
            .build();
    }
}
```

This is an **illustrative config for a dedicated Orders API client**, where 40 / 500 ms / 1 s / 3 s are tuning examples. It **does not alter the MCP Java SDK's pool**: tuning MCP HTTP transport requires the API, customizer, or HTTP client factory **supported by your SDK version**. Align all timeouts with your total deadline and backend SLO, and dispose connection providers cleanly on shutdown to prevent leaks.

### 15.3. Why `pendingAcquireTimeout` Must Match Workload

When a pool exhausts connections, clients wait before even sending the HTTP request. Expiring `pendingAcquireTimeout` is a **local pool acquisition error**. Labeling it “Orders API returned 504” misleads operators.

Track:
- Pending acquire count.
- Acquire wait duration.
- In-use and idle connections.
- Active HTTP/2 streams where applicable.
- Response body consumption/connection release.
- Actual backend server latency.

If pending acquires climb while server latency stays low, increasing pool size **after** checking quotas/budgets may help. If the server itself is slow and connections sit occupied waiting on responses, growing the pool simply pushes more load onto an already struggling backend.

### 15.4. TLS and DNS Are Not “Overhead to Turn Off for Speed”

- Never disable certificate or hostname verification because handshakes look slow or fail.
- Never downgrade protected MCP resources from HTTPS to plain HTTP for latency.
- Never cache DNS indefinitely when service discovery rotates IPs.
- Never skip token audience validation to “save auth time.”
- With mTLS, measure handshake, session resumption, and connection reuse properly within contract.

Performance tuning **must never compromise security boundaries**.

## 16. Bounded Concurrency and Backpressure: Protecting Dependencies

If the Orders API stably handles 20 concurrent requests, the MCP Server needs a **bulkhead/concurrency limiter** so it never blasts 200 simultaneous calls into that dependency.

### 16.1. Simple Semaphore Limiter

```java
package example.observability;

import java.util.concurrent.Semaphore;

public final class BoundedOrderLookup {

    private final Semaphore permits = new Semaphore(16, true);
    private final OrderService orders;

    public BoundedOrderLookup(OrderService orders) {
        this.orders = orders;
    }

    public OrderSummary lookup(String orderId) {
        if (!permits.tryAcquire()) {
            throw new DependencyBusyException(
                "ORDERS_DEPENDENCY_BUSY"
            );
        }

        try {
            return orders.findAuthorizedOrder(orderId);
        } finally {
            permits.release();
        }
    }
}
```

`OrderService`, `OrderSummary`, and `DependencyBusyException` are **application-defined types**. The limit `16` is an **illustrative cap**, not a default. `tryAcquire()` fails fast when saturated; another policy might allow a short bounded wait if the total deadline permits.

**Never mistake a semaphore for authorization.** Services must still enforce principal, tenant, and object scopes, and side-effecting operations still need idempotency and approvals.

### 16.2. Scope Limits Appropriately

Limit concurrency:
- Per MCP connection.
- Per tool/action.
- Per downstream backend.
- Per tenant/user so one noisy tenant cannot starve others.
- Globally across the cluster when dependencies enforce shared quotas.

An in-memory `Semaphore` caps only **a single JVM instance**. With 10 pods each allowing 16 calls, downstream sees 160 concurrent calls. Plan cluster-wide capacity or global rate limits when quotas are shared.

### 16.3. Backpressure Is Not Infinite Retrying

When a limiter rejects:
- Return a safe, classified error such as `DEPENDENCY_BUSY`.
- Optionally suggest retrying later without triggering unbounded loops.
- Respect remaining deadlines and trusted `Retry-After` headers.
- Never auto-retry `cancel_order` when side-effect status is unverified.
- Track rejected, queued, and dropped counts against SLOs.

If every layer independently retries 3 times, traffic explodes. With 50 user requests/sec averaging two extra retries per tool call:

\[
\lambda_{\text{tool attempts}}
= 50 \times (1 + 2)
= 150 \text{ attempts/s}
\]

When a dependency is overloaded, blind retries worsen the outage. Maintain **one intentional retry policy** instead of letting HTTP clients, MCP SDKs, services, and worker queues stack retries without tracking total attempts.

## 17. Setting Deadlines and Timeouts Along the Execution Path

### 17.1. Total Budget

Suppose a specific use case has an 8-second user-facing deadline (hypothetical figures):

| Stage | Sample Budget | Note |
|---|---:|---|
| Model selects tool | 2.0 s | Bounded per provider |
| MCP tool call | 3.0 s | Covers queue, network, handler, and dependency |
| Model generates final answer | 2.0 s | Depends on output tokens |
| Overhead / retry headroom | 1.0 s | Total must stay ≤ 8 s |
| **Total** | **8.0 s** | Workshop target |

**These do not magically add up cleanly in async execution**; this is a budgeting template. If the first model call consumes 4 s, downstream stages cannot still spend 3 s + 2 s + 1 s and finish inside 8 s. Propagate **remaining budget/deadlines** down the call chain.

### 17.2. Timeout Hierarchy

A sensible ordering typically ensures:
- Connect timeout is shorter than total tool deadline.
- Connection acquisition wait has its own tight cap.
- Response/idle timeouts suit streaming semantics.
- Downstream API timeouts never exceed remaining tool budget.
- DB connection acquisition and query timeouts are explicitly configured.
- Host cancellation is never assumed to roll back business state.

No single numeric formula fits every RPC. On long SSE streams, `responseTimeout` and `idleTimeout` behave differently from `totalDeadline`—verify your client SDK.

### 17.3. Cancellation Does Not Mean Rollback

If the Host cancels a `ChatClient` call or closes an MCP connection after deadline expiration:
- The MCP Server may still be executing the tool.
- The downstream Orders API may already have committed.
- The acknowledgment/response may simply be lost in transit.
- The business outcome may be `UNKNOWN`.

For truly read-only tools, retrying is usually safe. For mutations, rely on operation ledgers, idempotency, and reconciliation. Never treat `Thread.interrupt()` as proof the backend aborted a transaction.

### 17.4. Never Stretch Timeouts Just to Hide Queuing

If queue wait p95 climbs to 4 seconds, raising the HTTP client timeout from 5 s to 30 s reduces timeout errors at the cost of:
- Holding connections and threads longer.
- Inflating in-flight call counts.
- Making p99 much worse.
- Increasing GC and memory pressure.
- Leaving more uncertain outcomes if servers restart.

Fix the root cause first—reduce queue wait, tune capacity, apply backpressure, speed up dependencies, or trim fan-out—and adjust timeouts afterward.

## 18. Micrometer Histograms, Prometheus, and Alerts

### 18.1. Enabling Histograms on Application Timers

Sample timer configured with SLO buckets:

```java
Timer timer = Timer.builder("app.mcp.tool.duration")
    .description("Tool handler latency")
    .tag("tool", "lookup_order")
    .tag("outcome", "success")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        java.time.Duration.ofMillis(100),
        java.time.Duration.ofMillis(500),
        java.time.Duration.ofSeconds(2)
    )
    .register(meterRegistry);
```

This assumes an injected `meterRegistry`. These Micrometer APIs exist across multiple releases, though exact behavior depends on your dependency version. Bucket series carry storage costs; pick sensible **SLO boundaries** and tag cardinality. Prometheus `histogram_quantile` requires `_bucket` series in the registry; **timer `_count` and `_sum` alone are not enough**.

### 18.2. Illustrative PromQL

Assuming the timer exports as `app_mcp_tool_duration_seconds_bucket`, 5-minute per-tool p95:

```promql
histogram_quantile(
  0.95,
  sum by (le, tool) (
    rate(app_mcp_tool_duration_seconds_bucket[5m])
  )
)
```

Tool call rate (from timer count):

```promql
sum by (tool) (
  rate(app_mcp_tool_duration_seconds_count[5m])
)
```

Application error ratio (when `outcome` tag is attached):

```promql
sum(rate(app_mcp_tool_duration_seconds_count{outcome="error"}[5m]))
/
sum(rate(app_mcp_tool_duration_seconds_count[5m]))
```

**Caveat:** exported metric names depend on registry naming conventions and Micrometer config; verify actual series names. Division expressions must guard against zero denominators, sparse windows, and real label sets. Never cite a PromQL snippet as “proof Spring AI exports all timers automatically.”

### 18.3. Multi-Signal Alert Conditions

An alert firing on “p99 > X ms” alone is noisy under low traffic. Combine signals:
- p95/p99 breaches SLO over 5–15 minutes.
- Minimum sample volume met.
- Queue wait rises alongside active pool near max.
- Dependency error rate or timeout rate climbs.
- Pending HTTP connections exceed threshold.
- Saturation persists across instances.
- Business errors are separated from transport errors.

Distinguish **user-facing SLOs** from **internal system health**. A tool blocked with `403` per security policy is a correct security outcome, not a server outage.

### 18.4. Cause-and-Effect Dashboards

A practical operational dashboard includes:
1. End-to-end chat p50/p95/p99 and success rate.
2. Model selection/synthesis latency and token rates.
3. MCP tool duration p95/p99 by connection and tool.
4. Executor active workers, pool size, queue wait, and rejections.
5. HTTP client pending acquires, TTFB, and connect errors.
6. MCP Server handler duration and concurrency.
7. Orders API p95/p99, error rates, and 429s.
8. Hikari active, idle, pending, acquire, and query latency.
9. JVM CPU, GC pauses, threads, and cgroup throttling.
10. Retry attempts, timeouts, and `UNKNOWN` business outcomes.

You do not need 10 separate dashboards if one unified view offers clean drill-downs. The goal is **comparing signals side by side over the exact same time window** to spot causality.

## 19. Load Testing: Measuring Saturation Instead of Single Requests

### 19.1. Designing Workloads

Load tests should mimic a realistic **use-case mix**:
- 70% small, cache-friendly read `lookup_order`.
- 20% paginated list `search_orders`.
- 10% slower compute/reporting tool.

Percentages are **workshop examples**, not universal traffic distributions. For mutations like `cancel_order`, target test backends and synthetic fixtures—never cancel real production orders during load tests.

Record:
- Arrival rate (requests/s).
- Target concurrent users.
- Completion throughput.
- Error and timeout rates.
- p50/p95/p99 latencies.
- Mean and peak in-flight counts.
- Queue wait and connection acquire wait.
- Dependency saturation and resource utilization.
- Tool fan-out per chat turn.
- Simulated vs. live model provider.

### 19.2. Step Load and Hold Long Enough to Stabilize

Hypothetical step schedule (not a ready-to-run command):

| Phase | Sample Load | What to Observe |
|---|---|---|
| Baseline | 5 requests/s | Per-request cost and correctness |
| Step 1 | 10 requests/s | Queue/connection waits |
| Step 2 | 20 requests/s | p95/p99 and throughput |
| Step 3 | 30 requests/s | Where saturation begins |
| Stress | 40–50 requests/s | Rejections and recovery |
| Cooldown | 5 requests/s | Queue drain and memory leak checks |

Keep workloads, tool results, and fake models identical for repeatability. If running against a live model provider, provider rate limits may cap throughput before MCP saturates, making results **unrepresentative of MCP Server capacity**.

### 19.3. Illustrative k6 Script for a Test Endpoint

```javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '1m', target: 10 },
    { duration: '2m', target: 20 },
    { duration: '1m', target: 0 }
  ],
  thresholds: {
    http_req_failed: ['rate<0.02'],
    http_req_duration: ['p(95)<1500']
  }
};

const BASE = __ENV.TEST_BASE_URL;
const TOKEN = __ENV.TEST_BEARER_TOKEN;

export default function () {
  if (!BASE || !TOKEN) {
    throw new Error('Missing test endpoint/token');
  }

  const payload = JSON.stringify({
    message: 'Look up test order DH-1001'
  });

  const res = http.post(
    BASE + '/api/assistant/chat',
    payload,
    {
      headers: {
        'Content-Type': 'application/json',
        Authorization: 'Bearer ' + TOKEN
      },
      timeout: '8s'
    }
  );

  check(res, {
    'HTTP success': (r) => r.status === 200
  });
  sleep(0.2);
}
```

**This k6 script targets a hypothetical `/api/assistant/chat` app endpoint**, not raw MCP `/mcp` wire calls. Running it requires a permitted test environment and test token. The 2% / 1,500 ms thresholds are examples—replace with real SLOs. Never log or commit tokens, and never aim load scripts at production or real customer orders without explicit authorization.

**Important:** `stages.target` here sets closed-workload virtual users, **not fixed requests/s**. To enforce exact arrival rates, use k6 `constant-arrival-rate` or `ramping-arrival-rate` executors with sufficient pre-allocated VUs. Reports must distinguish virtual users from actual measured RPS.

### 19.4. Separating Model Latency from MCP Latency in Load Tests

Run two tiers:
- **Test A:** Scripted/Fake `ChatModel` deterministically picking `lookup_order` and emitting a fixed response. Isolates Host, tools, MCP, and backend.
- **Test B:** Live provider model in staging at smaller bounded volume. Evaluates tool-selection quality, provider latency/rate limits, and full E2E behavior.

Never blame MCP transport saturation when Test B hits `429` limits at the model provider.

### 19.5. Include Positive Controls in Tests

If a mocked tool short-circuits inside the Host without crossing MCP, load tests can show blazing throughput while never touching the Server. Assert that:
- Real `tools/call` traffic was sent.
- MCP Server counters incremented matching the workload.
- Mock backend/test DB received the expected request count.
- Zero calls crossed tenant or permission boundaries.
- Errors and p99 reflect the complete tool path.

## 20. Fault Injection: Deliberately Creating Bottlenecks to Verify Telemetry

### 20.1. Inducing Thread Pool Saturation

In a test environment:
1. Configure an executor with `corePoolSize=2`, `maxPoolSize=2`, queue capacity 4.
2. Submit barrier-blocked tasks to pin all workers.
3. Ramp incoming requests until the queue fills.
4. Observe queue depth and queue wait climb, followed by rejections.
5. Verify tool failures return safely without hanging.
6. Release the barrier and verify clean recovery.
7. Confirm zero mutations were retried twice.

Never inject `Thread.sleep(...)` into production endpoints. Keep fault injection strictly isolated to test fixtures without touching real data.

### 20.2. JUnit Test for a Bounded Executor

```java
package example.observability;

import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

class ExecutorSaturationTest {

    @Test
    void boundedPoolRejectsWhenBusyAndQueueFull()
            throws InterruptedException {

        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(1);
        executor.setMaxPoolSize(1);
        executor.setQueueCapacity(1);
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.initialize();

        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            executor.execute(() -> {
                entered.countDown();
                try {
                    release.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });

            assertTrue(entered.await(2, TimeUnit.SECONDS));

            // Worker busy; this task takes the only queue slot.
            executor.execute(() -> {});

            // Next submission must be rejected.
            assertThrows(RuntimeException.class, () ->
                executor.execute(() -> {})
            );
        } finally {
            release.countDown();
            executor.shutdown();
        }
    }
}
```

This is a **unit/integration test for a Java executor**, independent of `ChatClient`/MCP. Depending on your Spring version, the thrown exception may be `TaskRejectedException` or another `RuntimeException` wrapper; assert a verified runtime rejection. Latches confirm the worker is occupied; the 2 s await guards against hung tests, not a business timeout standard.

### 20.3. Injecting Connection Acquisition Timeouts

Set up a test HTTP client pool with low capacity against a slow server:
- Pin all pooled connections with in-flight requests.
- Submit an additional request.
- Observe pending acquires and acquisition timeout.
- Confirm it is not misclassified as a `JSON-RPC error`.
- If transport evidence confirms the request never left, classify as `NOT_SENT_CONFIRMED`.
- If response times out after dispatch, mark side-effecting operations `UNKNOWN`.

**Never force pool timeouts in production using real mutation tools.**

### 20.4. Injecting Downstream Latency

Simulate Orders API responding after 1.5 s while MCP Server CPU stays low:
- Tool handler span elongates.
- Orders API span dominates elapsed time.
- With blocking threads, active threads climb and queues form.
- With proper reactive callbacks, event loops remain unblocked during non-blocking waits.
- Under sustained slow responses, concurrency limiters and retry budgets engage.

Goal: prove **slow dependency** is the root cause before adding server threads.

### 20.5. Injecting Hikari Pool Saturation

In a test DB:
- Set a small DB connection pool limit.
- Use a barrier inside test transactions to hold connections deliberately.
- Send concurrent queries through the MCP tool.
- Observe `hikaricp.connections.pending` and acquire latency climb.
- Separate worker queue wait from DB pool wait.
- Release transactions and confirm clean recovery.
- Verify object-level authorization remains intact under load.

Never hold long-lived transactions on a shared team database; use an isolated test DB and teardown hooks.

### 20.6. Injecting Server Restart After Business Commit

For `cancel_order`:
1. Persist an operation ID / idempotency key in durable storage.
2. Let the backend commit the action once.
3. Kill or disconnect the MCP Server before it sends the response.
4. Host observes timeout/EOF and records `UNKNOWN`.
5. Reconnect transport as needed and refresh catalog/session.
6. Reconcile status with the backend by operation key.
7. Confirm final status `SUCCEEDED` and **side-effect count = 1**.
8. Never auto-retry the mutation under a fresh key or against another server.

**Performance tuning must never break business correctness.** Retrying to boost availability while issuing duplicate refunds is a severe regression.

## 21. Analyzing Three Incidents Using Hypothetical Metric Tables

### 21.1. Case A — MCP Server Thread Pool Saturation

| Signal | Normal | During Incident |
|---|---:|---:|
| Tool p95 | 250 ms | 2,300 ms |
| Queue wait p95 | 5 ms | 1,700 ms |
| Active workers | 4/16 | 16/16 |
| Queue depth | 0 | 30/32 |
| HTTP acquire p95 | 5 ms | 7 ms |
| Orders API p95 | 180 ms | 210 ms |
| DB pending | 0 | 0 |

**Primary hypothesis:** workers and queue are saturated while Orders API and network remain healthy.

**Next checks:** why are workers held so long? Inspect thread dumps for I/O or lock waits, verify sync tool callbacks use the right pool, check serialization times, and check whether arrival rates exceeded capacity.

**Trial fixes:** shorten worker hold times or offload blocking I/O onto the right scheduler, cap fan-out, and tune pool/queue sizes within backend capacity.

**Do not:** raise timeouts to 30 s without measuring queue wait.

### 21.2. Case B — Host HTTP Connection Pool Saturation

| Signal | Normal | During Incident |
|---|---:|---:|
| Tool p95 | 250 ms | 1,500 ms |
| Host executor queue p95 | 3 ms | 5 ms |
| HTTP pending acquire | 0 | 70 |
| HTTP acquire p95 | 2 ms | 1,050 ms |
| MCP Server handler p95 | 170 ms | 180 ms |
| Orders API p95 | 130 ms | 140 ms |
| HTTP request errors | 0.2% | 4.0% |

**Primary hypothesis:** connection pool acquisition is bottlenecking before requests ever reach the server.

**Next checks:** verify response bodies are consumed/closed; check for long-lived streams or unintended pool sharing across destinations; inspect HTTP/2 multiplexing; check max pending/acquire timeouts; verify server quotas allow more connections.

**Trial fixes:** plug connection leaks, tune pools on the actual client/connection instance, and bound concurrency to server limits. Raising pool size against an already overloaded backend merely pushes failures downstream.

### 21.3. Case C — Orders DB Pool Exhaustion

| Signal | Normal | During Incident |
|---|---:|---:|
| Tool p95 | 250 ms | 3,100 ms |
| Queue wait p95 | 5 ms | 400 ms |
| MCP Server handler p95 | 220 ms | 2,500 ms |
| Orders API p95 | 160 ms | 2,400 ms |
| DB acquire p95 | 3 ms | 1,900 ms |
| Hikari active | 5/20 | 20/20 |
| Hikari pending | 0 | 45 |
| Query execution p95 | 80 ms | 95 ms |

**Primary hypothesis:** DB connection starvation or transactions holding connections too long; actual SQL execution barely slowed.

**Next checks:** inspect transaction scopes, long-held locks, `pod count × pool size` vs. DB max connections, and blocking HTTP/model calls inside DB transactions. Before raising pool size from 20 to 40 per pod, verify the database can handle it.

**Trial fixes:** shorten transactions, never hold DB connections across HTTP or model calls, tune pool sizing across pods, and bound concurrency. Growing MCP Server threads here only piles more waiters onto DB pending.

## 22. Common Observability and Optimization Pitfalls

### 22.1. “CPU Is Low, So There Is No Bottleneck”

False. I/O-bound tools can occupy every platform thread and connection at low CPU. Check queue waits, thread states, and connection pools.

### 22.2. “Raising `maxPoolSize` Always Boosts Throughput”

False. With an unbounded queue, the executor may never spawn extra workers. When the backend is saturated, adding workers increases contention and pressure.

### 22.3. “HTTP 200 Means Success”

False. MCP can return a JSON-RPC `result` with `CallToolResult.isError=true`—a business failure. JSON-RPC `error` and HTTP transport errors are distinct failure layers too.

### 22.4. “Timeout Means the Request Never Reached the Server”

False. Read timeouts and HTTP `504`s can happen **after the backend committed**. Mutations require reconciliation.

### 22.5. “Prometheus Has `app_mcp_tool_duration`, So All Chat Is Covered”

False. A tool timer normally wraps only the handler; model calls, queues, network, and final synthesis require separate metrics.

### 22.6. “Tagging `traceId`/`orderId`/`userId` Makes Filtering Easier”

Wrong for cost, cardinality, and privacy. Keep metric tags low-cardinality; put correlation IDs in protected traces and logs.

### 22.7. “Logging Method Execution Time Is Enough”

False. Queue waits, connection acquisition, and GC outside the method often dominate p99. Measure boundary-to-boundary and critical paths.

### 22.8. “Raising Every Timeout Makes Services More Reliable”

False. It holds threads and connections longer, hiding timeouts while worsening tail latency and resource exhaustion.

### 22.9. “WebFlux Is Always Non-Blocking”

False. One `.block()`, JDBC call, or `Thread.sleep` on an event loop stalls the entire loop. Verify actual runtime paths.

### 22.10. “Virtual Threads Fix Database Limits”

False. Virtual threads optimize blocking-thread efficiency; they never add DB connections or raise downstream quotas.

### 22.11. “MCP Client HTTP Config Also Tunes the Orders API HTTP Pool”

Not by default. MCP transport and downstream Orders API often use separate client instances, pool implementations, and timeouts.

### 22.12. “Connection Reset Means the Server Restarted”

Insufficient evidence. Proxies, firewalls, idle timeouts, TLS, deploys, and client leaks all cause resets.

### 22.13. “Averaging Pod p95s Gives System-Wide p95”

False. Aggregate histogram buckets/observations instead of averaging per-instance quantiles.

### 22.14. “Retry Fixes Saturation”

Not by default. Against an overloaded dependency, unbounded retries amplify traffic—and risk duplicate mutations.

### 22.15. “Fail Over to Another Server Sharing the Same Tool Name When Slow”

Unsafe without an explicit failover contract. Matching tool names do not guarantee identical backends, tenants, authorization, or idempotency stores.


## 23. Bottleneck Test Matrix and Required Evidence

The table below is a **test plan**, not executed results. For every case, record Spring AI/MCP SDK versions, transport, load level, test environment, dependency settings, and observed evidence (metrics, traces, backend state, and thread dumps if needed).

### 23.1. Thread Pools and Schedulers

| Code | Scenario | Evidence Required |
|---|---|---|
| TP01 | Normal tool calls at low load | Low queue wait; handler measured cleanly |
| TP02 | Small fixed core/max pool, rising arrival rate | Active hits max; queue grows |
| TP03 | Bounded queue fills | Rejections recorded and safe error returned |
| TP04 | Unbounded queue above capacity | Queue grows endlessly; `maxPoolSize` never reached |
| TP05 | Workers blocked on downstream HTTP | Low CPU yet high active threads / growing queue |
| TP06 | Workers blocked on Hikari acquisition | Thread dumps + DB pending climb together |
| TP07 | CPU-bound tool under concurrent load | CPU, GC, and active threads measured together |
| TP08 | `CallerRunsPolicy` triggered from event loop | Blocking risk caught; never used in prod |
| TP09 | Reactive handler intentionally calls `block()` in test | Event-loop delay spikes; caught by test |
| TP10 | Blocking handler offloaded to bounded scheduler | Event loop no longer stalls |
| TP11 | Virtual threads enabled by config | Not confused with downstream connection capacity |
| TP12 | Executor bean unused by actual tool path | Gauge reads 0 while traces prove tool ran elsewhere |
| TP13 | Task cancelled before execution starts | Queue/in-flight gauges never leak |
| TP14 | Pool shuts down mid-flight | No lost audits/outcomes; clean teardown |
| TP15 | Two tenants send heavy bursts simultaneously | Per-tenant fairness/quotas enforced per policy |

### 23.2. Network, Transport, and Connection Pools

| Code | Scenario | Evidence Required |
|---|---|---|
| NW01 | Connection reuse at steady load | DNS/TCP/TLS do not repeat unnecessarily |
| NW02 | HTTP connection pool saturated | Pending acquires and acquire p95 climb |
| NW03 | HTTP response body left unclosed in test | Leak/pending count caught cleanly |
| NW04 | HTTP/2 multiplexing active | One-request-per-connection assumption avoided |
| NW05 | Slow DNS lookups | DNS phase climbs; not misattributed to queries |
| NW06 | TCP connect timeout | Classified as connect error, not MCP error |
| NW07 | TLS handshake mismatch | Fails closed; certificate verification stays enabled |
| NW08 | Reverse proxy inflates TTFB | Client vs. server spans and gateway metrics compared |
| NW09 | Streamable HTTP session expires | Re-initializes cleanly per version; no blind mutation retry |
| NW10 | Stream/SSE drops after tool processing | Marked unverified; reconciled if side effects exist |
| NW11 | HTTP 401/403 calling MCP | Classified as auth failure, not network saturation |
| NW12 | HTTP 429 from MCP Server | Policy, quota, and deadlines respected |
| NW13 | `stdio` child process CPU high | Child metrics spike; Host HTTP pool unaffected |
| NW14 | `stdio` stdout corrupted by plain logs | Framing error caught; logs moved to stderr |
| NW15 | `stdio` process crashes mid-tool-call | Restart never treated as rollback |

### 23.3. Dependent Services and Data Layer

| Code | Scenario | Evidence Required |
|---|---|---|
| DP01 | Orders API fast, MCP handler slow | Isolates server queue, auth, or serialization |
| DP02 | Orders API intentionally delayed | Downstream span dominates critical path |
| DP03 | Downstream returns 429 | Retries do not amplify past quota |
| DP04 | Downstream returns 503 | Circuit breaker/backoff acts at right boundary |
| DP05 | Hikari connection pool exhausted | Active=max; pending/acquire latency climbs |
| DP06 | Slow SQL query from missing index (test DB) | Query execution span climbs |
| DP07 | DB lock contention | Lock wait and transaction durations climb |
| DP08 | Transaction holds DB connection while awaiting HTTP | Unnecessary connection pinning surfaced |
| DP09 | Multiple pods × Hikari max pool | Total DB connections stay within DB capacity |
| DP10 | Slow JWKS refresh / network introspection | Auth dependency timed separately |
| DP11 | JWT has wrong audience/issuer | Rejected without weakening security for speed |
| DP12 | First model inference slow | Model selection span rises while tool span stays steady |
| DP13 | Final model inference slow | Model final span rises; not blamed on MCP |
| DP14 | Oversized context / tool schema | Model latency, token usage, and payload measured |

### 23.4. Observability and Statistics

| Code | Scenario | Evidence Required |
|---|---|---|
| OB01 | Tool handler wrapped in `Timer.Sample` | Timer count/duration increments accurately |
| OB02 | Pre-handler queue grows while handler stays fast | Independent queue-wait metric reflects it |
| OB03 | One callback executes twice | Counts and traces reveal duplication |
| OB04 | `isError=true` with HTTP 200 | Never counted as business success |
| OB05 | JSON-RPC error vs. HTTP timeout | Error categories remain distinct |
| OB06 | Metric uses `userId`/`orderId` as label | Blocked by cardinality policy |
| OB07 | Raw prompt/token appears in trace | Security check FAILS; sanitize |
| OB08 | Distributed trace lacks MCP Server span | Propagation gap documented explicitly |
| OB09 | Parallel trace spans | Critical path never summed from child durations |
| OB10 | Low sampling misses a p99 spike | Histograms/sampling plan still provide evidence |
| OB11 | Pods report different p95 values | Cluster quantile computed from histograms, never averaged |
| OB12 | Agent and custom tool metrics overlap | No double counting on the same boundary |

### 23.5. Resilience, Load, and Business Correctness

| Code | Scenario | Evidence Required |
|---|---|---|
| RL01 | Ramp load from low to high | Saturation point empirically established |
| RL02 | Sustained high load | Bounded queues stabilize without unbounded growth |
| RL03 | Load drops after stress | Queues and latency recover; no leaks |
| RL04 | 2 retries at 50 req/s | Metrics reflect traffic amplification |
| RL05 | Connect timeout before dispatch | Classified accurately using dispatch evidence |
| RL06 | Timeout after `cancel_order` commits | Marked `UNKNOWN`, then reconciled |
| RL07 | Mutation retried with existing idempotency key | Backend records exactly one side effect |
| RL08 | Same key retried with different payload | Backend rejects fingerprint mismatch |
| RL09 | Downstream policy denies | No admin-token fallback |
| RL10 | Requester permission revoked before dispatch | Blocked even if callback stays registered |
| RL11 | Load test using fake model | Verified traffic actually crossed MCP Server |
| RL12 | Load test using real model hits 429 | Provider quota separated from MCP capacity |
| RL13 | Two MCP Servers share tool name | Never fails over to wrong server under saturation |
| RL14 | Executor max size changed in test | Before/after p99, queue, DB pending, and errors compared |
| RL15 | Reconnect storm after server restart | Backoff/jitter + single-flight reconnects |
| RL16 | MCP SDK upgrade | Metric names and callback execution re-verified |

### 23.6. Grading Test Outcomes

Never write “PASS because API returned 200.” Every test record should capture:
- **Initial conditions**: concurrency, RPS, pool sizes, protocol/SDK versions.
- **Fault injection point**: pre-enqueue, connection acquire, pre/post DB commit.
- **Observations**: timers, counters, gauges, traces, and CPU/GC.
- **Expected behavior**: bounded queues, HTTP response shape, denials, retry behavior.
- **Business outcome**: side-effect count, idempotency key, authorization.
- **Exit criteria**: meets SLOs, preserves permissions, zero duplicate side effects.
- **Status**: `PASS`, `FAIL`, `NOT_RUN`, or `SKIPPED_WITH_REASON`.

## 24. Hands-On Lab: Pinpointing the Bottleneck in `lookup_order`

### 24.1. Lab Architecture

```mermaid
flowchart LR
    LOAD[k6 / JUnit Load Driver] --> HOST[Spring AI Host]
    HOST --> FAKE[Scripted ChatModel]
    HOST --> MCPCL[MCP Client]
    MCPCL --> MCPS[MCP Server]
    MCPS --> ORD[Controlled Orders API]
    ORD --> DB[(Test DB)]
    HOST --> OBS[Micrometer Registry]
    MCPS --> OBS
    ORD --> OBS
    OBS --> DASH[Grafana / Trace Backend]
```

Use a **fake `ChatModel`** to control tool-call counts and stop model provider latency from masking MCP. The MCP Server and Client must still communicate over a **real tested transport**; never mock out `ToolCallback` entirely and claim you measured MCP performance.

### 24.2. Setup

1. Pin Spring Boot/Spring AI BOM, MCP Java SDK, JDK, and protocol versions.
2. Pick `stdio` or Streamable HTTP; if your app uses both, repeat tests for both.
3. Stand up a test `lookup_order` backend with synthetic fixtures—never production orders.
4. Configure `ChatClient` with a scripted/fake model that always calls `lookup_order("DH-1001")` once and returns a final answer.
5. Verify the MCP Server exposes `lookup_order` in `tools/list` with the right `inputSchema`.
6. Add timers at Host callback, Server handler, Orders API, and DB queries.
7. Add gauges for active/queued executor work and pending HTTP/DB connections on the real clients/pools.
8. Enable tracing safely; keep tokens and raw order data out of spans.
9. Run a smoke request and assert **MCP Server backend counter = 1**.
10. Run low, medium, and high load levels with windows holding enough samples for p95/p99.

### 24.3. Exercise A — Simulating Worker Pool Saturation

1. Pick the blocking tool executor **actually in use** and cap core/max low for the test.
2. Configure a controlled backend delay.
3. Increase arrival rate so the queue gradually fills.
4. Measure `queueWait` and `workTime` separately.
5. Locate the rejection threshold.
6. Show how reducing backend delay or raising concurrency shifts queue wait.
7. If adding threads pushes DB pending up, note that the bottleneck shifted rather than declaring optimization success.

**Expected outcome:** pre-handler queue wait climbs visibly, bounded rejections trigger cleanly, and audit/authorization remain intact.

### 24.4. Exercise B — Simulating HTTP Pool Saturation

1. Use the pinned HTTP test transport with a small pool size.
2. Fire parallel read-only tool calls.
3. Measure pending acquires, acquire timeouts, and HTTP response latency.
4. Observe the MCP Server handler staying fast while the Host tool timer climbs.
5. Verify response bodies are consumed and released.
6. Vary pool size or concurrency and compare queue waits.
7. Never let tests point at the wrong server/endpoint or disable TLS verification to pass.

**Expected outcome:** evidence proves the bottleneck sits **upstream of the server** in connection acquisition, not backend queries.

### 24.5. Exercise C — Simulating DB Pool Saturation

1. Have the MCP Server call the test Orders API.
2. Give the backend a small Hikari pool and cap DB concurrency in an isolated test environment.
3. Use a barrier so a few transactions deliberately hold connections.
4. Ramp `lookup_order` requests.
5. Measure Hikari pending/acquire and query execution separately.
6. Show acquire wait spiking while query execution time stays nearly flat.
7. Shorten transaction hold times or cap callers, then re-measure.
8. Compare total latency, tool p99, and business outcomes.

**Expected outcome:** proves root cause sits in database connection waits; raising MCP threads fails to fix it.

### 24.6. Exercise D — Verifying Duplicate-Execution Protection Under Load

1. Add `cancel_order` in the test backend with authorization and approval checks.
2. Assign a durable idempotency key per operation.
3. Inject a fault **after backend commit but before MCP response delivery**.
4. Ensure the Host does not auto-retry with a new key.
5. Reconcile outcome via backend status lookup.
6. Assert side-effect count = 1 despite reconnects/retries for the same operation.
7. Test permission revocation mid-wait → no new execution allowed.
8. Verify metrics/traces clearly show `UNKNOWN` followed by `SUCCEEDED` after reconciliation.

**Expected outcome:** resilience measures never compromise **business correctness**.

### 24.7. Lab Report

Short template:

```text
Use case: lookup_order
Tool: lookup_order
Model: scripted fake
Transport: streamable-http
Concurrency profile: [fill in]
Arrival rate / actual throughput: [fill in]
Client p95/p99: [fill in]
Server handler p95/p99: [fill in]
Executor queue-wait p95: [fill in]
HTTP acquire p95: [fill in]
Orders API p95: [fill in]
DB acquire/query p95: [fill in]
Error categories: [fill in]
Root cause hypothesis: [fill in]
Evidence confirming/rejecting hypothesis: [fill in]
Change applied: [fill in]
Before/after comparison: [fill in]
Security/business correctness: PASS/FAIL/NOT_RUN
```

Never fill in fake numbers as production results. Mark unexecuted runs `NOT_RUN`; this lesson teaches the method rather than fabricating evidence.

## 25. Runbook: Investigating a Sudden p99 Spike

### 25.1. Minimum Data to Collect During the Incident Window

1. **Triage:** impacted endpoints/tools/tenants, time window, and user-facing severity.
2. **SLOs:** p95/p99, throughput, and errors before vs. during the spike.
3. **Traces:** sample slow requests across model, tool, network, and downstream timelines.
4. **Threads:** executor queue wait/active/rejections; thread dumps if needed.
5. **Network:** pending connection acquisitions, connect/TLS/TTFB/timeouts.
6. **Dependencies:** Orders API p95, DB/Hikari, locks, quotas/rate limits.
7. **JVM:** CPU, GC pauses, memory, cgroup throttling.
8. **Fan-out:** calls per chat, retries, backoff, concurrent streams.
9. **Change events:** deploys, SDK upgrades, policy/OAuth rotations, autoscaling.
10. **Correctness:** any `UNKNOWN` operations or duplicate side effects?

### 25.2. Safe Temporary Mitigations Within Boundaries

When overloaded:
- Cap concurrency at ingress, tools, and downstream edges.
- Stop amplifying retries.
- Trim tools per request where possible without breaking functionality.
- Prioritize read-only paths if business policy allows.
- Trip circuit breakers on failing dependencies.
- Pause risky mutation tools if outcomes cannot be verified.
- Reconcile `UNKNOWN` operations.
- Verify authorization is never bypassed when enabling fallbacks or caches.

**Never “mitigate” by disabling auth, disabling TLS, sending admin tokens, deleting idempotency ledgers, or retrying transactions with fresh keys.**

### 25.3. Verifying Recovery

After mitigating:
1. Tool p95/p99 returns within defined SLOs.
2. Queue waits stabilize instead of growing continuously.
3. Pending connections drop with zero leaks.
4. Downstream p95 and 429/503 rates improve.
5. Error/timeout rates fall at the **right layer**.
6. Throughput meets demand without retry storms.
7. Zero identity, PII, or trace data leaks occur.
8. Side-effecting operations are reconciled with no dangling unknown outcomes.
9. Regression tests cover the incident trigger.
10. A revert plan exists if capacity changes cause side effects.

## 26. Production Readiness Checklist

### 26.1. Measurement Boundaries

- [ ] End-to-end chat, model, callback, MCP transport, server handler, and dependencies measured distinctly.
- [ ] Per-tool and per-connection p50/p95/p99 tracked, not averages alone.
- [ ] Queue wait measured independently of handler execution time.
- [ ] HTTP connection acquisition/timing measured where client supports it.
- [ ] DB pool acquisition and query duration separated.
- [ ] Model selection/synthesis latencies and tools per chat tracked.
- [ ] `isError=true` never counted as business success.
- [ ] Trace spans/metrics include source identity rather than merging by ambiguous tool names.
- [ ] Versions and metric/Observation conventions documented clearly.

### 26.2. Executors, Network, and Dependencies

- [ ] Actual executor running each MCP tool/callback is known.
- [ ] Queues are bounded and rejections handled safely.
- [ ] Reactor event loops never blocked by I/O, JDBC, or `Thread.sleep`.
- [ ] Threads are never scaled up while downstream or DB pools are exhausted.
- [ ] HTTP pools, connection reuse, and stream lifecycles are monitored.
- [ ] TLS and OAuth verification stay intact during performance incidents.
- [ ] Hikari pool sizes account for total pod count vs. DB capacity.
- [ ] Per-connection and per-tool concurrency limits match downstream capacity.
- [ ] Timeout budgets fit inside total request deadlines.
- [ ] No infinite retries or unauthorized cross-server failovers.
- [ ] For `stdio`, `stdout` carries only protocol messages per transport while logging goes elsewhere.

### 26.3. Correctness and Security

- [ ] Model, `ToolContext`, and `_meta` are never trusted for access grants.
- [ ] MCP Server checks principal, tenant, and object-level access before executing.
- [ ] Logs, traces, and metrics exclude tokens, raw prompts, and unnecessary PII.
- [ ] Metrics never use high-cardinality `userId`/`orderId`/`traceId` labels.
- [ ] Backpressure never triggers un-idempotent mutation retries.
- [ ] Timeouts after sending mutations record `UNKNOWN` and trigger reconciliation.
- [ ] Real idempotency keys/ledgers enforced in the backend.
- [ ] Server restarts/reconnects never blindly re-execute business actions.
- [ ] Fault-injection tests cover commit-before-response and revoked permissions.

### 26.4. Operations and Testing

- [ ] Synchronized time-window dashboards cover Host, MCP Server, and dependencies.
- [ ] Alerts combine latency **and** saturation/error rates with minimum sample guards.
- [ ] Authorized playbook covers thread dump/JFR capture and safe retention.
- [ ] Fake-model load tests isolate MCP capacity from model providers.
- [ ] Provider smoke tests kept separate from MCP benchmarks.
- [ ] Tests cover full queues, pending connections, Hikari pending, and downstream delays.
- [ ] Before/after measurements follow every pool, concurrency, or timeout change.
- [ ] Optimizations never declared successful if p99 or correctness regresses.
- [ ] Re-verified after upgrading Spring AI, MCP Java SDK, Netty, Boot, and Micrometer.

## 27. Summary

- **A slow answer alone never reveals the bottleneck.** Decompose `ChatClient → ToolCallback → MCP Client → MCP Server → downstream` and inspect the critical path.
- **Thread-pool saturation** shows up as high active workers, rising queue wait, and rejections—though the deeper cause may be workers waiting on I/O or DB connections.
- **Connection pool/network saturation** shows up as pending acquires, DNS/TCP/TLS/TTFB delays, and proxy/stream timeouts—distinct from slow server processing.
- **Dependent-service saturation** shows up in Orders API latency, Hikari pending counts, SQL locks/queries, OAuth introspection, or model providers.
- **Little's Law** checks steady-state concurrency; never misread it as a rigid Java thread-count formula.
- **Micrometer timers + gauges + histograms + tracing** support evidence-based hypotheses; exact metric names and instrumentation depend on your dependency versions.
- **Never put `traceId`, `userId`, or `orderId` into metric labels** due to cardinality, privacy, and storage costs; keep correlation safe in logs and traces.
- **Bounded queues, bulkheads, backpressure, and deadline budgets** usually outperform blindly raising threads, connections, or timeouts.
- **Retries worsen overload** during dependency saturation and risk double execution on mutations.
- **Timeouts after dispatch never prove a side effect failed.** Side-effecting tools require idempotency, reconciliation, and evidence-backed outcomes.
- **Performance tests must verify business correctness**: a load test with great p99 that leaks across tenants or issues double refunds fails.

**Self-check question:** `lookup_order` p99 jumped from 400 ms to 3 s. MCP Server CPU is only 20%, all worker threads are busy, `hikaricp.connections.pending` climbed from 0 to 45, DB connection acquisition p95 hit 1.9 s, while query execution p95 only moved from 80 ms to 95 ms. Should you immediately raise `ThreadPoolTaskExecutor.maxPoolSize`? **No.** Evidence shows the primary bottleneck is **DB connection acquisition** or transactions holding connections too long. Inspect pools, transactions, DB capacity, and concurrency limits first; adding more workers will only push more requests to stall on the DB.

## 28. Version and Tool Reference Sources

Consult these references when building instrumentation and tests for your dependency stack (links are for reference only, **not confirmation that every metric appears automatically in every version**):

- **Spring AI Reference:** `ChatClient`, tool calling, MCP Client/Server, and version-specific observability features. https://docs.spring.io/spring-ai/reference/
- **MCP Specification:** `tools/call`, results/errors, `stdio`/Streamable HTTP, sessions/authorization by protocol version. https://modelcontextprotocol.io/specification
- **MCP Java SDK:** transport, lifecycle, tool callbacks, and request/response APIs by release. https://github.com/modelcontextprotocol/java-sdk
- **Spring Boot Actuator & Observability:** metrics, tracing, health, and exposure policies. https://docs.spring.io/spring-boot/reference/actuator/observability.html
- **Micrometer Reference:** Timers, Gauges, Distribution Statistics, Percentile Histograms, Observation API, and meter filters. https://docs.micrometer.io/micrometer/reference/
- **Reactor Netty Reference:** HTTP clients, connection providers, metrics, timeouts, and event-loop behavior. https://projectreactor.io/docs/netty/release/reference/
- **Spring Framework Task Execution/Scheduling:** `ThreadPoolTaskExecutor` and executor configuration. https://docs.spring.io/spring-framework/reference/integration/scheduling.html
- **HikariCP Project:** pool properties and connection metrics per release. https://github.com/brettwooldridge/HikariCP
- **OpenTelemetry:** distributed tracing, context propagation, cardinality, and spans. https://opentelemetry.io/docs/
- **Prometheus:** histograms, rates, `histogram_quantile`, and alerting. https://prometheus.io/docs/
- **Grafana k6:** load testing, arrival-rate scenarios, thresholds, and scripting. https://grafana.com/docs/k6/latest/
- **Java Flight Recorder (JFR):** JVM profiling and diagnostics per JDK version. https://docs.oracle.com/en/java/

**Final principle:** to optimize Spring AI MCP properly, first answer **“is the request waiting on a worker, a connection, or which dependency?”** Answer with **queue waits, connection acquisition metrics, dependency spans, and backend evidence**, test fixes under controlled conditions, and verify **latency, throughput, security, and business correctness** all hold.
