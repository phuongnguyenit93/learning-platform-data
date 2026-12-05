# Choosing WebMVC or WebFlux Based on Load and Business Libraries

## Context and Goal

In **Spring AI MCP**, an application can act as an **MCP Server** exposing tools, resources, and prompts, or an **MCP Client** invoking them from `ChatClient`. When exposing MCP over HTTP, Spring AI typically provides starters for both **Spring WebMVC** and **Spring WebFlux**. Choosing the wrong execution model can inflate latency, exhaust worker threads, overload connection pools, or create an application that looks "reactive" on paper yet blocks threads on every business operation.

This lesson belongs to the **Choosing Transports and Execution Models** chapter and centers on one question: **should you choose WebMVC or WebFlux based on actual workload and your business library ecosystem?**

After studying this lesson, you will be able to:

1. Distinguish **MCP transport**, **web stack**, and **synchronous/asynchronous execution model**.
2. Audit business libraries (JPA/JDBC, R2DBC, REST clients, third-party SDKs) before picking a stack.
3. Design an MCP Server and MCP Client tailored to WebMVC or WebFlux.
4. Recognize the impact of concurrent calls, I/O wait times, streaming, timeouts, and resource pools.
5. Run load tests and justify architectural choices with measurements while preserving per-tool-call access control.

> **Version note:** Spring AI, the MCP Java SDK, Spring Boot, and the MCP specification evolve on separate release cycles. Starter names, properties, and APIs shown below reflect common patterns in the `spring-ai-starter-mcp-*` family; verify them against your active version before copying configurations. This lesson illustrates architectural selection principles; do not treat any specific benchmark number or property name as universally valid across all environments.

## 1. First, Separate Three Different Decisions

Projects often conflate **WebFlux = asynchronous = Streamable HTTP** or **WebMVC = synchronous = STDIO**. In reality, these are distinct decision axes.

| Decision Axis | Options | Question to Answer |
| --- | --- | --- |
| **MCP Transport** | STDIO, Streamable HTTP; legacy HTTP+SSE when needed for compatibility | Over which channel do Client and Server exchange MCP messages? |
| **Web application stack** | Spring WebMVC, Spring WebFlux | How does the application process HTTP connections and requests? |
| **Execution API** | Synchronous API, reactive (`Mono`/`Flux`), SDK async callbacks | How do tool calls and business logic return results, await I/O, and propagate errors? |
| **Data/integration libraries** | JDBC/JPA, R2DBC, `RestClient`, `WebClient`, vendor SDKs | Are the critical path components genuinely **blocking** or **non-blocking**? |

An MCP Server using **Streamable HTTP** can run on either **WebMVC** or **WebFlux**, depending on starter/version support. **STDIO** uses process stdin/stdout, so comparing WebMVC vs. WebFlux is largely irrelevant to the STDIO channel itself. Likewise, setting `server.type: ASYNC` (if your version has that property) does not magically turn JDBC libraries non-blocking.

~~~mermaid
flowchart LR
    User["User"] --> Chat["ChatClient Application"]
    Chat --> Client["Spring AI MCP Client"]
    Client --> Transport{"MCP transport"}
    Transport -->|STDIO| Proc["Child-process MCP Server"]
    Transport -->|Streamable HTTP| Stack{"HTTP web stack"}
    Stack --> MVC["Spring WebMVC"]
    Stack --> Flux["Spring WebFlux"]
    MVC --> Business["Business tools"]
    Flux --> Business
    Business --> Downstream{"Business libraries"}
    Downstream --> Blocking["Blocking JDBC/JPA/SDKs"]
    Downstream --> Reactive["R2DBC/WebClient/reactive SDKs"]
~~~

**Key takeaway:** Load capacity comes not from a "reactive" label, but from the entire end-to-end path: HTTP ingress → MCP dispatcher → tool handler → service → database/external API → response back to the model.

## 2. How Do WebMVC and WebFlux Operate?

### 2.1. WebMVC: The Familiar Servlet Model

Spring WebMVC typically runs on a Servlet container such as Tomcat. For a synchronously handled request, the container assigns a worker thread; if a tool executes JDBC and waits 400 ms, that thread may remain occupied until I/O finishes. This model works smoothly when business services, auth libraries, and data stores expose blocking APIs.

Practical advantages:

- Seamless integration with **Spring MVC, Servlet Spring Security, Spring Data JPA, JDBC, Hibernate**, and synchronous SDKs.
- Easy-to-follow sequential call flows, transaction boundaries, and imperative exception handling.
- Lower friction when the team and existing monitoring are already standardized on Servlet stacks.
- Handles high request volumes effectively by tuning thread pools, timeouts, connection pools, and—on compatible versions—**virtual threads**.

Limitations to factor in: requests waiting on long I/O can tie up concurrent threads; large thread counts increase scheduling overhead and memory footprint. While WebMVC supports Servlet async/streaming mechanisms, neither assume every MVC handler blocks a thread for its entire lifetime nor assume WebMVC cannot stream.

### 2.2. WebFlux: The Reactive and Event-Loop Model

Spring WebFlux supports a reactive programming model, typically running on Reactor Netty. Event-loop threads multiplex I/O without dedicating a blocked thread per socket or request, while `Mono` and `Flux` represent future single values or streams of items.

Standout advantages when the path is **genuinely non-blocking**:

- Keeps thread count low across many connections waiting on network I/O.
- Suits workflows calling multiple reactive HTTP services or reactive databases and holding long-lived streaming connections.
- Reactor provides operators for timeouts, composition, cancellation, and backpressure across the pipeline.
- Aligns well with teams already standardized on `WebClient`, R2DBC, and reactive service/SDK stacks.

Primary risk: **blocking the event loop**. A JDBC `repository.findById(...)`, `Thread.sleep(...)`, `.block()`, or synchronous SDK executed directly on an event-loop thread can stall many unrelated requests simultaneously.

~~~mermaid
flowchart TD
    Request["HTTP MCP request"] --> Choice{"Business I/O"}
    Choice -->|Blocking JDBC/JPA| MVC["WebMVC + imperative service"]
    Choice -->|End-to-end reactive| WF["WebFlux + reactive service"]
    Choice -->|Mixed libraries| Hybrid["Load test / isolate blocking / consider WebMVC"]
    Hybrid --> DBPool["Limit pools and concurrency"]
    MVC --> Measure["Benchmark the real MCP path"]
    WF --> Measure
    DBPool --> Measure
~~~

WebFlux does not guarantee lower latency than WebMVC for an individual request. For CPU-bound, blocking DB-heavy, or low-concurrency workloads, gains are often small while complexity increases.

### 2.3. Feature-by-Feature Comparison

| Criterion | WebMVC | WebFlux |
| --- | --- | --- |
| Dominant business style | Imperative; methods return values directly | Reactive with `Mono`/`Flux` |
| Typical threading | Servlet worker threads; async processing supported | Event loop for I/O plus schedulers where needed |
| Blocking JPA/JDBC integration | Natural | Must isolate blocking calls; still constrained by connection pool |
| `WebClient`, R2DBC integration | Can invoke some reactive APIs from MVC | Natural fit for end-to-end non-blocking pipelines |
| Streaming / long-lived HTTP | Possible with proper async/thread/resource management | Natural fit with compatible publishers and backpressure |
| Complexity for imperative teams | Generally lower | Adds Reactor, context propagation, cancellation, error signals |
| Potential at high concurrent I/O | Scales via tuning / virtual threads | Typically advantageous when end-to-end non-blocking |
| Best-fit use cases | Existing business services on MVC/JPA/blocking SDKs | Gateways/aggregators with many concurrent I/O links and reactive SDKs |

Never pick by slogan ("WebFlux for production, WebMVC for demos"). **Both are production-ready** when evaluated against real workloads and libraries.

## 3. Reading Load to Decide: Concurrency Matters More Than Raw RPS

An MCP Server does more than return trivial HTTP responses. A single `tools/call` may wait on a database, call internal APIs, await approval, or query multiple sources. Those wait times dictate concurrency and queue depth.

By Little's Law in a stable system:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of requests in the system (both executing and waiting);
- \(\lambda\): average completion throughput, in requests/second;
- \(W\): average time a request spends in the system, in seconds.

For example, if a service completes **150 tool calls/second** and each call spends an average of **0.4 seconds** in the system, there will be roughly **60 concurrent calls** in flight at steady state. If a downstream API slows down, in-flight concurrency rises even if the client request rate stays unchanged.

**This relationship holds for averages**—never plug p95/p99 latency directly into Little's Law to compute average concurrency. For capacity sizing, also measure bursts, latency distributions, thread limits, and connection pools.

### 3.1. Watch Downstream Bottlenecks

Suppose `get_order_status` reads from PostgreSQL via JPA using a connection pool capped at 20 connections. Even if a WebFlux MCP Server handles thousands of HTTP sockets concurrently, concurrent database queries remain bounded by that 20-connection pool, SQL performance, and PostgreSQL capacity. If hundreds of calls queue for 20 connections, changing the web stack will not eliminate database queueing.

Limits to measure independently:

| Resource | Overload Signal | Mitigation Direction |
| --- | --- | --- |
| Servlet thread pool | Active threads near max, growing queue | Measure I/O wait time; tune threads/timeouts or revisit execution model with evidence |
| Reactor Netty event loop | Rising event-loop latency; throughput drops under blocking | Hunt down `.block()`/JDBC/blocking SDKs on the event loop and fix execution flow |
| JDBC/R2DBC connection pool | Rising acquire latency, pending acquisitions, timeouts | Optimize SQL, pool sizing, concurrency caps, and DB capacity |
| Downstream HTTP | Rising p95/p99, frequent timeouts, rate limits | Tune timeouts, bulkheads, caching, and concurrency limits |
| CPU / model inference | CPU or model quota saturated | Reduce CPU work, scale resources, enforce quotas |
| Memory / GC | Rising heap, allocations, GC pauses | Optimize buffering, object lifetimes, streaming, and queues |

### 3.2. When Do Long-Lived Streaming Connections Change the Choice?

The **Streamable HTTP** transport can stream responses when supported by the contract and version. A single client may hold multiple streams awaiting data. WebFlux shines when the rest of the pipeline is reactive and many connections wait on I/O simultaneously. However, **HTTP streaming does not automatically make business tool execution non-blocking**: if the underlying handler blocks on a synchronous API, the bottleneck stays.

Observe the full lifecycle: open stream counts, session hold times, time to first chunk after tool start, client disconnects/cancellations, and gateway idle-timeout behavior.

## 4. Audit Business Libraries Before Deciding

Before switching web stacks, inventory every component **on the actual tool execution path**. A project can run WebFlux in the controller layer while calling a synchronous SDK in the business layer; throughput remains governed by the blocking part.

| Library / Component | Typical Characteristic | Reasonable Choice |
| --- | --- | --- |
| Spring Data JPA / Hibernate | Blocking JDBC and synchronous transactions | **WebMVC** is usually simpler |
| Spring JDBC / `JdbcTemplate` | Blocking | WebMVC; or isolate off the event loop if WebFlux is mandatory |
| R2DBC / reactive repositories | Non-blocking API when driver and path support it | Favors WebFlux |
| `RestTemplate`, `RestClient` | Blocking HTTP requests | WebMVC or isolate blocking calls |
| `WebClient` | Reactive API | Pairs well with WebFlux; still usable from WebMVC |
| Vendor SDK with sync-only methods | Typically blocking; inspect actual implementation | Never invoke directly on the event loop |
| Vendor SDK with async API | May use callbacks/futures/non-blocking; verify internals | Decide from SDK behavior, not the word "Async" |
| Servlet Spring Security | Request/thread-bound context model | Fits MVC; requires context rework if moving to WebFlux |
| Reactive Spring Security | Reactor context, reactive authorization | Fits WebFlux; preserve context across schedulers |
| LLM / model client | Depends on provider and call/stream API | Check actual Spring AI / model starter APIs |

**First rule of thumb:** If most business logic relies on JPA/JDBC and synchronous REST clients, **start with WebMVC**; switch to WebFlux only when measurements prove substantial gain and every major blocking point has been addressed. If your use case mostly proxies or aggregates reactive sources with high concurrent I/O wait, **WebFlux is a strong candidate**.

### 4.1. Difference Between Concurrency and Parallelism

**Concurrency** means interleaving multiple in-flight operations while awaiting I/O; **parallelism** means executing multiple CPU tasks simultaneously across cores. WebFlux improves concurrency with fewer threads along non-blocking paths. It does not make CPU-heavy computation inside a tool run faster or execute in parallel by itself.

For CPU-intensive tools, optimize algorithms and assign dedicated executors/schedulers; keep heavy computation off the event loop. For DB-bound tools, optimize queries and pools before scaling concurrency endlessly.

## 5. Structuring a Spring AI MCP Server for WebMVC

Suppose `orders-mcp` exposes an order-status tool backed by Spring Data JPA. Choose the WebMVC starter matching your Spring AI version:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
~~~

The Spring Boot application can be configured as follows (illustrative for Spring AI branches supporting Streamable HTTP):

~~~yaml
server:
  port: 8090

spring:
  application:
    name: orders-mcp
  ai:
    mcp:
      server:
        enabled: true
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        capabilities:
          tool: true
~~~

Depending on the Spring AI version, the `protocol` key, `capabilities.tool`, HTTP endpoint path, and enum names may differ. Verify that **`initialize`** and **`tools/list`** succeed on the actual endpoint rather than assuming Spring Boot startup equals a working MCP Server.

A simple tool illustrating service-level authorization checks:

~~~java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Component
class OrderTools {

    private final OrderQueryService service;

    OrderTools(OrderQueryService service) {
        this.service = service;
    }

    @Tool(description = "Look up status of an order the user is authorized to view")
    public String getOrderStatus(
            @ToolParam(description = "Order ID") String orderId) {
        return service.getVisibleStatus(orderId);
    }
}

@Configuration
class McpToolsConfiguration {
    @Bean
    ToolCallbackProvider orderCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
~~~

**`OrderQueryService` is a custom business service**, which must read the verified identity of the **current MCP caller** and enforce scopes, tenant isolation, and permissions on `orderId`. Never assume every user is permitted to invoke an advertised tool. Real business, security, and repository classes belong in your application codebase.

WebMVC suits this synchronous implementation cleanly because a request enters the tool, checks authorization, and executes JPA. Key items to verify are timeouts, worker thread pool sizing, DB connection pool limits, and resource cleanup on failed requests.

### 5.1. Virtual Threads Are a Middle Ground, Not a Cure-All

On **Spring Boot 3.2+ with Java 21+ and compatible runtimes**, enabling:

~~~yaml
spring:
  threads:
    virtual:
      enabled: true
~~~

allows Spring Boot-managed components to use **virtual threads** where supported. This can lower the cost of holding many I/O-waiting threads and help imperative applications handle higher concurrency on suitable workloads.

However:

- Virtual threads **do not increase** database connection counts or external API quotas; downstream limits remain.
- Carrier-thread pinning, native calls, `synchronized` blocks, and container settings can affect real-world gains.
- Verify framework compatibility and benchmark latency, memory, and throughput—not just thread counts.
- Never substitute a single flag for proper timeouts, bulkheads, permission checks, and transaction boundaries.

If your team relies on a blocking JPA stack yet needs higher concurrent I/O wait capacity, WebMVC + virtual threads is worth benchmarking before rewriting business logic into reactive pipelines.

## 6. Structuring a Spring AI MCP Server for WebFlux

For a server primarily calling reactive HTTP APIs or reactive databases, use the WebFlux starter **if supported by your chosen Spring AI version**:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webflux</artifactId>
</dependency>
~~~

Illustrative configuration with matching MCP intent:

~~~yaml
server:
  port: 8090

spring:
  application:
    name: orders-mcp-reactive
  ai:
    mcp:
      server:
        enabled: true
        name: orders-mcp-reactive
        version: 1.0.0
        type: ASYNC
        protocol: STREAMABLE
        capabilities:
          tool: true
~~~

**There is no universal rule saying "WebFlux mandates type ASYNC" across every release.** How MCP tools register and how sync/async callbacks map depend on your Spring AI MCP starter and SDK. Properties only show intent; verify that your actual builder/provider/handler supports reactive return types before exposing tools.

In the **business service**, `WebClient` avoids blocking threads when calling a downstream API:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
class ReactiveOrderGateway {
    private final WebClient client;

    ReactiveOrderGateway(WebClient.Builder builder) {
        this.client = builder
                .baseUrl("http://orders-internal")
                .build();
    }

    public Mono<OrderStatus> findStatus(String orderId) {
        return client.get()
                .uri(uri -> uri.path("/orders/{id}/status")
                        .build(orderId))
                .retrieve()
                .bodyToMono(OrderStatus.class);
    }
}
~~~

`OrderStatus` is a custom DTO; `http://orders-internal` is an illustrative URL. **This is the reactive business layer, not a complete MCP tool callback.** When wiring it into an MCP Server, use the async/reactive tool registration API of your **exact SDK version**, and enforce authentication/authorization within the reactive pipeline. Never assume `@Tool` returning `Mono<OrderStatus>` is automatically serialized and subscribed by every adapter: verify the actual API.

### 6.1. If Blocking Libraries Cannot Be Replaced Immediately

Sometimes WebFlux is mandated at the platform layer while one query still uses JDBC. Never run JDBC directly on the event loop. You can **offload the blocking call** onto a dedicated scheduler:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

class LegacyOrderAdapter {
    private final BlockingOrderRepository repository;

    LegacyOrderAdapter(BlockingOrderRepository repository) {
        this.repository = repository;
    }

    Mono<OrderStatus> findStatus(String orderId) {
        return Mono.fromCallable(() -> repository.findStatus(orderId))
                .subscribeOn(Schedulers.boundedElastic());
    }
}
~~~

`BlockingOrderRepository` and `OrderStatus` are illustrative types. `boundedElastic()` prevents blocking the event loop by offloading blocking work to a separate pool; **it does not turn the JDBC query non-blocking**. Concurrent blocking tasks must still be bounded according to connection pools, downstream quotas, and timeouts. If most of your codebase relies on adapters like this, WebMVC is often the saner choice.

If legacy code relies on Spring Security `ThreadLocal` or thread-bound transaction contexts, switching to `boundedElastic` requires verifying how **security and transaction contexts propagate**. Never read the wrong principal or leak security context between concurrent calls.

### 6.2. Backpressure Does Not Mean Infinite Downstream Capacity

Reactive Streams define **backpressure** between compliant publishers and subscribers. However, simply returning `Flux` in source code does not mean an external HTTP service, JDBC adapter, or partner API honors your backpressure. For MCP tools:

- Cap concurrent downstream requests (concurrency limits / bulkheads).
- Configure timeouts, item caps, and response size limits; avoid buffering huge payloads in memory.
- Handle cancellation when clients disconnect, without assuming side-effecting business operations rolled back automatically.
- When streaming chunks over HTTP, verify gateways and proxies do not buffer responses or drop connections unexpectedly.

## 7. Do MCP Client and ChatClient Need the Same Web Stack?

**Not necessarily.** An MCP Client is an outbound component; a `support-assistant` built with WebMVC can seamlessly connect to a WebFlux MCP Server over a compatible HTTP transport. The reverse is equally true. The MCP contract over JSON-RPC and the transport forms the boundary between the two processes.

~~~mermaid
flowchart LR
    MVCApp["WebMVC Assistant"] --> MCPClient1["MCP Client"]
    FluxApp["WebFlux Assistant"] --> MCPClient2["MCP Client"]
    MCPClient1 -->|Streamable HTTP| MCPServer["WebMVC or WebFlux MCP Server"]
    MCPClient2 -->|Streamable HTTP| MCPServer
~~~

When choosing an MCP Client starter, check which client setups and transports your **Spring AI release** supports. Common artifact families include:

~~~xml
<!-- Application using MCP Client: choose the starter matching your stack/version. -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
~~~

Some releases also publish `spring-ai-starter-mcp-client-webflux`. Do not include duplicate starters simultaneously without knowing the auto-configurations they activate. Do not pick a client starter based on whether the remote server uses WebFlux: choose based on **your client application's own runtime and API**.

Example Streamable HTTP MCP Client connection (exact keys depend on starter version):

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 30s
        streamable-http:
          connections:
            orders:
              url: ${MCP_ORDERS_URL:http://localhost:8090}
~~~

The URL here is the **MCP Server's HTTP target**; check the endpoint path such as `/mcp` and whether the starter expects a base URL or full URL. Never treat HTTP 200 at `/` as a successful handshake. In production, require an explicit environment variable instead of falling back to `localhost`.

### 7.1. Attaching Tools to ChatClient

When your Spring AI version exposes a `ToolCallbackProvider` from the MCP Client:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatConfiguration {
    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpCallbacks) {
        return builder
                .defaultToolCallbacks(mcpCallbacks)
                .build();
    }
}
~~~

This assumes a single suitable **MCP provider** bean in the application context. If multiple providers exist or another Spring AI release exposes distinct adapters, use supported qualifiers or aggregation. The model may propose tool calls, but the **MCP Server** must still authenticate and authorize every `tools/call`. Never expose all sensitive tools to every user and rely on the prompt for protection.

Whether the server runs WebMVC or WebFlux does not determine whether the model can call a tool. Verify all three phases: `initialize` → `tools/list` → `tools/call`.

## 8. Security and Context Under Concurrency

When multiple users call the same MCP Server concurrently, performance cannot be separated from **isolation**. Picking WebFlux with broken context propagation can cause a tool to read another user's data; picking WebMVC while sharing mutable state in a singleton bean creates the same bug.

### 8.1. Crucial Differences in Security Context

| Aspect | WebMVC | WebFlux |
| --- | --- | --- |
| Typical Spring Security context | Servlet request, thread-bound `SecurityContextHolder` | Reactor Context / reactive security |
| Across thread switches | Must explicitly propagate principal/context via trusted wrappers | Must preserve Reactor Context across schedulers/async boundaries |
| Inside MCP tool execution | Extract principal from incoming request and check scope/resource | Extract principal from reactive pipeline/context and check scope/resource |
| Common pitfall | Stale or missing `ThreadLocal` on custom executors | Lost context when bridging imperative calls or subscribing manually |

MCP SDK/starter implementations may dispatch tool callbacks on a different thread or executor than the one that authenticated the HTTP request. Therefore, **never assume `SecurityContextHolder.getContext()` always holds the right actor inside every tool callback**. Design reliable request-context propagation tested over the real transport; never store a global principal in a singleton bean or trust a model-supplied `userId` argument.

Server-side flow should include:

1. Authenticate the HTTP token or connection identity via transport-appropriate mechanisms.
2. Bind actor and tenant into a trusted request context.
3. On each tool call, re-verify permissions against **the specific tool, resource ID, and business state**.
4. Reject unauthorized calls before touching databases or triggering side effects.
5. Write audit logs with request ID, tool name, and outcome; never log raw bearer tokens or sensitive payloads.

For STDIO, the trust model differs from HTTP: the client process manages the child server process, so control the executable command, filesystem access, process environment, and whether servers are shared across users.

### 8.2. Timeouts, Retries, and Cancellation

A read tool like `get_order_status` may safely allow bounded retries. A side-effecting tool like `approve_refund` must never be blindly retried after a timeout because the server may have completed the action before the client received the response.

Distinguish clearly:

- **HTTP/transport errors**: e.g., connection refused, HTTP 401/403, gateway timeout.
- **JSON-RPC errors**: e.g., `-32601 Method not found`, parse errors, or protocol invalid params.
- **Tool execution errors**: the server ran `tools/call` and returned a business failure, typically flagged with `isError: true` in MCP.

Each error class requires distinct logging, metrics, and retry strategies. A WebFlux cancellation signal does not automatically roll back a database transaction or external API call; WebMVC must likewise handle client disconnects and clean up resources.

## 9. Load Testing to Prove Your Choice

A defensible decision should rest on **realistic scenarios**, not a "hello world" endpoint or empty HTTP benchmarks.

### 9.1. Defining an MCP Workload

Suppose an AI assistant invokes a server with three tools:

| Tool | Business Path | Workload to Simulate |
| --- | --- | --- |
| `get_order_status` | Single DB query + permission check | High volume of short calls, concurrent bursts |
| `search_orders` | DB + search API | Variable latency, pagination, payload caps |
| `export_order_report` | CPU + DB + long-running task | Lower call rate, longer resource hold times |

Run both variants against the same dataset, auth setup, timeouts, connection pools, and downstream limits. If the WebFlux variant is rewritten with R2DBC while WebMVC still uses JDBC with different SQL, the benchmark measures multiple simultaneous changes; document them clearly to avoid misattributing causes.

### 9.2. Metrics That Actually Matter

- **Completed throughput:** requests/sec and tool calls/sec, along with success rate.
- **Latency:** p50, p95, p99, and downstream wait durations.
- **Concurrency:** active requests, active streams, executing tools, queue depths.
- **CPU, heap, GC,** thread counts, and event-loop lag / blocked event-loop warnings.
- **DB/API pools:** active connections, acquire wait time, downstream quotas/throttling.
- **Timeouts, cancellations, HTTP/JSON-RPC/tool errors,** retry rates, and duplicate side effects.
- **Security:** unauthorized requests consistently rejected with zero cross-tenant leakage under high concurrency.

Ramp load in stages long enough to observe steady state and burst behavior; watch latency curves as load approaches saturation. A clean p95 at 10 req/s proves nothing about stack behavior at 500 req/s.

### 9.3. Minimum Test Matrix

| Scenario | What to Observe on WebMVC | What to Observe on WebFlux |
| --- | --- | --- |
| 10–50 short concurrent calls | Thread utilization, DB latency | Event loop, DB/API latency |
| Many calls awaiting slow HTTP | Servlet/virtual threads, queue depth | Event-loop responsiveness, publisher timeouts |
| Blocking JDBC calls | Connection pool and request threads | Verify JDBC never executes on the event loop |
| Many long-lived streams | Async Servlet / resource cleanup | Backpressure, cancellation, memory buffering |
| Downstream errors/timeouts | Queues and thread release | Cancellation, queues, scheduler behavior |
| Burst containing unauthorized calls | Never returns another user/tenant's data | Never drops Reactor security context |
| Client disconnects mid-call | No resource leaks; clear tool state | Publisher cancellation; controlled side effects |
| Two tools invoked concurrently | Pools, contention, transactions | Concurrency caps, event loop, schedulers |

You do not need to run two production implementations just for pretty charts. If your project already uses MVC/JPA and load is well below limits, benchmark to establish a baseline and tune real bottlenecks. Switch stacks only when technical and economic evidence clearly justifies it.

## 10. Project Decision Process

### 10.1. Quick Selection Matrix

| Real-World Condition | Preferred Direction | Why |
| --- | --- | --- |
| Tools primarily call JPA/JDBC, Hibernate, sync SDKs | **WebMVC** | Clear imperative code; fewer blocking bridges |
| Many connections awaiting HTTP/reactive DB with end-to-end non-blocking SDKs | **WebFlux** | High concurrency efficiency under non-blocking I/O |
| Team experienced in MVC, moderate throughput, stable ops | **WebMVC** | Lower complexity, strong team alignment |
| Many long-lived streaming responses in a reactive pipeline | **WebFlux** worth evaluating | Leverages publishers, cancellation, and backpressure |
| WebFlux app where most tools call blocking JDBC | **Consider moving back to MVC** | Offloading blocking only treats the symptom |
| Java 21+ with many calls waiting on blocking I/O | **Benchmark MVC + virtual threads** | Can boost concurrency density without rewriting business code |
| CPU-bound work or SQL is the bottleneck | **Measure and fix the bottleneck first** | Switching web stacks rarely fixes CPU or DB limits |
| Pure STDIO MCP Server | **Do not choose MVC/WebFlux for STDIO** | Process-pipe transport does not rely on an HTTP web stack |

### 10.2. Decision Tree

~~~mermaid
flowchart TD
    A["Must the app serve MCP over HTTP?"] -->|No: STDIO| Z["Pick STDIO starter and callback style"]
    A -->|Yes| B{"Is the business path mostly non-blocking?"}
    B -->|No: sync JDBC/JPA/SDKs| C["Prefer WebMVC"]
    B -->|Yes: WebClient/R2DBC| D{"High I/O concurrency or streaming?"}
    D -->|Yes| E["Evaluate WebFlux"]
    D -->|Low| F["Either MVC or WebFlux is viable"]
    C --> G["Measure threads, DB pool, p95, throughput"]
    E --> G
    F --> G
    G --> H{"Meets SLO under load and errors?"}
    H -->|Yes| I["Keep the measured architecture"]
    H -->|No| J["Fix bottlenecks, retries/bulkheads, then re-measure"]
~~~

**SLOs** (Service Level Objectives) must be defined by the application—for example, tool p95 under a target threshold at a stated concurrency, error rate below budget, and zero cross-tenant data access. Never adopt an arbitrary RPS target as a universal standard for every MCP service.

## 11. Practice Exercise: Same Tool, Two Approaches

**Problem:** Build an `orders-mcp` MCP Server exposing `get_order_status(orderId)`, invoked by a Spring AI assistant with `ChatClient`. The system holds multi-tenant data; every request must be authenticated and authorized before reading an order.

### Option A — WebMVC + JPA

1. Pick the WebMVC MCP Server starter matching your Spring AI version; configure Streamable HTTP and `type: SYNC` if supported.
2. Register the tool via `@Tool`/`ToolCallbackProvider`, calling a synchronous service that queries JPA.
3. Validate `orderId` and principal/tenant inside the business service.
4. Configure pools/timeouts and measure active threads, DB connection wait times, and p95 as concurrency ramps up.
5. On Java 21+ and a compatible Spring Boot release, test virtual threads as an isolated variant.

### Option B — WebFlux + Reactive Downstream

1. Pick the WebFlux MCP Server starter matching your Spring AI version and verify the async/reactive tool registration API.
2. Build a non-blocking service using `WebClient` or R2DBC; never call `.block()` inside the pipeline or event loop.
3. Propagate principal/request context cleanly across schedulers; enforce tenant authorization at tool invocation time.
4. Measure event-loop latency, publisher cancellation, concurrency, connection pools, p95, and memory.
5. If JDBC is unavoidable, isolate it on a bounded scheduler, cap concurrency, and measure bridging overhead explicitly.

### Shared Test Suite

Run the exact same suite against both options:

~~~text
TC1: initialize -> server capabilities match MCP version.
TC2: tools/list -> get_order_status appears with expected inputSchema.
TC3: reader(tenant A) calls ORD-A1 -> succeeds.
TC4: reader(tenant A) calls ORD-B1 -> rejected by server.
TC5: revoke scope after tools/list -> subsequent tools/call is rejected.
TC6: 100 concurrent calls -> zero tenant leakage; measure p50/p95/p99.
TC7: downstream latency spikes -> timeouts/backpressure/queues stay bounded.
TC8: client disconnects -> no leaked connections/tasks; side effects remain explicit.
TC9: MCP Client with ChatClient receives tool results and never fabricates data on tool failure.
~~~

`TC6` is merely an **illustrative starting load**; scale concurrent calls up or down to match your environment capacity and SLO goals without overloading shared resources.

### Decision Report Template

Fill in this table with actual measurements after running your tests:

| Criterion | WebMVC | WebFlux | Notes |
| --- | --- | --- | --- |
| p95 `tools/call` at target load | Measure | Measure | Does it meet the SLO? |
| Completed throughput | Measure | Measure | Were any errors/timeouts ignored? |
| CPU, memory, active threads | Measure | Measure | How do resources scale with load? |
| DB pool wait / downstream HTTP | Measure | Measure | Where is the real bottleneck? |
| Effort to adapt business libraries | Estimate | Estimate | Would JPA/SDKs need replacement? |
| Security context preservation | Test | Test | Does principal stay accurate per request? |
| Operational complexity | Assess | Assess | Does the team have adequate debugging tools? |

**Completion criterion:** Your recommendation between WebMVC and WebFlux is backed by **business library analysis and measurements**, the MCP Client calls tools over the proper transport, zero cross-tenant data leaks occur, and the system handles real timeouts and failures cleanly.

## 12. Key Takeaways

- **WebMVC/WebFlux is the HTTP processing model; STDIO/Streamable HTTP is the MCP transport; SYNC/ASYNC is the API/execution model.** They are not interchangeable.
- **Choose based on the slowest segment on your business path.** With blocking JPA/JDBC/SDKs, WebMVC is usually the right starting point. With end-to-end non-blocking I/O and many concurrent waiting connections, WebFlux deserves serious evaluation.
- WebFlux **does not turn blocking APIs non-blocking**. `boundedElastic()` only isolates blocking work and still requires pool and concurrency caps.
- WebMVC supports async/streaming; virtual threads can help on compatible runtimes, though they do not expand database capacity.
- Measure **p95/p99, throughput, queues, CPU, DB pools, event-loop lag, and error rates** along the real `tools/call` path; test unauthorized callers under load.
- `ChatClient` can consume tools from an MCP Client regardless of the MCP Server's web stack; **execution permissions must still be enforced server-side on every request**.

**Version reference docs:** Spring AI MCP Reference: https://docs.spring.io/spring-ai/reference/api/mcp.html; Spring Framework Web on Servlet Stack and Reactive Stack: https://docs.spring.io/spring-framework/reference/web.html; MCP Specification: https://modelcontextprotocol.io/specification. Always consult the documentation for your exact release before using starter names, properties, or tool callback APIs in production.
