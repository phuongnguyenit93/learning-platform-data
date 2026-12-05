# Applying Circuit Breakers, Bulkheads, and Concurrency Limits

## Objectives and Context

In **Spring AI MCP** (`SPRING_AI_MCP`), an application using `ChatClient` lets the model invoke tools on MCP Servers, read resources, or fetch prompts over a unified protocol. However, a single tool call crosses many layers: the model selects a tool, Spring AI tool callbacks forward the call to the MCP Client, STDIO/Streamable HTTP transports communicate with the server, and the handler runs business logic and returns results. **If even one layer stalls or fails repeatedly**, the entire conversation flow can drag out, overflow queues, exhaust threads/connections, and cascade into other healthy tools.

In the **Tool Error Handling and Resilience** chapter, this lesson focuses on three coordinated mechanisms:

- **Circuit breaker:** stops sending new calls to a downstream showing abnormal failure rates or latency; probes recovery with a bounded number of calls.
- **Bulkhead:** prevents a slow server/tool from consuming all threads, connections, execution slots, or queues needed by other servers/tools.
- **Concurrency limit:** caps the number of simultaneously active requests/tool calls; coordinates with timeouts, deadlines, rate limits, and admission policies.

**Example problem:** A Customer Support assistant connects to two MCP Servers: `catalog-mcp` for product lookups and `orders-mcp` for reading orders or creating return requests. When `orders-mcp` slows down to 20 seconds, 50 users querying order status simultaneously can jam the entire application. The goal is to cap `orders-mcp` at 8 concurrent calls, fail fast on excess load, trip the circuit when the server fails persistently, and **leave product lookups on `catalog-mcp` unaffected**.

After this lesson, you will be able to:

1. Classify MCP **transport, JSON-RPC, tool-level, authorization, and business** errors before selecting resilience policies.
2. Describe the exact `CLOSED`, `OPEN`, and `HALF_OPEN` states of a circuit breaker.
3. Apply **semaphore bulkheads**, recognize when thread-pool bulkheads are needed, and set limits per connection/tool.
4. Design **deadlines, timeouts, concurrency budgets, queues/backpressure, and retries** without amplifying load.
5. Build a Spring AI MCP Client adapter combining **Resilience4j** with safe error mapping.
6. Protect both synchronous `McpSyncClient` and asynchronous `McpAsyncClient`, understanding blocking risks on WebFlux.
7. Never blindly retry tools with **side effects**; enforce idempotency and transaction state checks.
8. Design degraded modes, grounded fallbacks, telemetry, stress/chaos tests, and operational runbooks.

> **Version note:** How Spring AI MCP starters construct `McpSyncClient`/`McpAsyncClient`, build `ToolCallbackProvider`, define MCP Java SDK exception types, and integrate Resilience4j can vary across releases. Examples use standard Resilience4j APIs and **application-defined** gateway classes; do not assume Spring AI automatically activates circuit breakers/bulkheads just because dependencies or YAML exist. Thresholds and durations are **illustrative engineering parameters** that must be tuned using real SLOs and telemetry.

## 1. Where Does Resilience Sit in an MCP Call?

~~~mermaid
flowchart LR
    User["User"] --> Chat["ChatClient / Model"]
    Chat --> Callback["ToolCallback"]
    Callback --> Authorize["Policy / authorization"]
    Authorize --> Admission["Concurrency limit / bulkhead"]
    Admission --> Breaker["Circuit breaker"]
    Breaker --> Timeout["Deadline / timeout"]
    Timeout --> McpClient["McpSyncClient / McpAsyncClient"]
    McpClient --> Transport["STDIO / Streamable HTTP"]
    Transport --> Server["MCP Server handler"]
    Server --> Backend["DB / external APIs"]
~~~

This is a **recommended application architecture**, not a mandatory decorator order imposed by one library. What matters is placing guards **before consuming downstream resources**, while the server independently enforces authorization and business rules.

### 1.1. Two Places Where Controls Should Live

**On the MCP Client / Spring AI application side:**

- Select the right connection/server and verify the tool is permitted.
- Cap calls initiated per user, session, or model request.
- Isolate distinct dependency groups with separate bulkheads/circuit breakers.
- Enforce timeouts/deadlines, classify errors, and trigger degraded modes.
- Prevent the model from looping indefinitely on tool calls.

**On the MCP Server side:**

- Authorize every `tools/call`; never trust model-supplied arguments.
- Cap in-process concurrency, DB pools, and downstream API calls.
- Protect stateful tools with transactions and idempotency.
- Enforce bounded queues and file/process/network quotas per tool category.
- Return clear errors when busy, avoiding unbounded background work after client timeouts.

Putting breakers only on the client without protecting the backend still lets **other clients** overload the server. Putting limits only on the server while a client spawns thousands of concurrent calls can exhaust threads or backlogs inside the AI host.

### 1.2. Difference Between Concurrency Limits and Rate Limits

| Control | What It Measures | Example |
| --- | --- | --- |
| **Concurrency limit** | Calls executing **simultaneously** | Max 8 active MCP calls to `orders-mcp` |
| **Rate limiter** | Calls admitted per **time window** | Max 60 tool calls/minute/actor |
| **Circuit breaker** | Downstream health based on error/slow-call rates | Pause calls when failures exceed 50% |
| **Timeout** | Wait limit for one operation | Do not wait on `resources/read` past 3 seconds |
| **Retry** | Whether to re-attempt transient failures | Max 1 retry on read-only tools |
| **Bulkhead** | Resource isolation across operation groups | Busy `orders-mcp` does not stall `catalog-mcp` |

Rate limits **do not automatically bound concurrency**: if each request takes 20 seconds, just 10 requests/second can build up ~200 in-flight calls. Conversely, a concurrency cap of 8 **does not stop one actor from firing thousands of short sequential requests**; that requires rate limits and quotas.

## 2. Classify Errors Before Enabling a Breaker

MCP uses JSON-RPC, yet **protocol errors differ from tool errors**. Never count every `isError: true` or HTTP 403 as "the MCP Server is dead" and trip the breaker.

| Category | Indicator | Should Count Toward Infra Circuit Breaker? |
| --- | --- | --- |
| **Transport failure** | EOF, connection reset, HTTP 502/503, crashed server process | **Usually yes**, when reflecting downstream unavailability |
| **Timeout / slow downstream** | Deadline exceeded, connect/read timeout | **Usually yes**, per slow-call policy |
| **JSON-RPC protocol / compatibility** | Version/method mismatch, malformed response | May count as **contract error** and alert; never retry infinitely |
| **Unknown tool / schema mismatch** | `tools/call` invokes non-existent name, invalid arguments | **Usually not** a sign of server overload |
| **Authentication / authorization** | HTTP 401/403, disallowed tool | **No**; fix tokens, scopes, or policies |
| **Business rule denied** | Refund disallowed, ineligible order | **No** |
| **Tool result error** | `CallToolResult.isError == true` | **Must classify**; never assume all tool errors are infra |
| **Local client bug** | Null pointer in adapter, bad mapping | **No**; fix code and alert |
| **Bulkhead overload** | `BulkheadFullException` | **Must not** trip the server's breaker falsely |
| **Breaker already `OPEN`** | `CallNotPermittedException` | **Must not** record as a new downstream failure |

### 2.1. MCP Tool-Level Errors Differ from JSON-RPC Errors

Example where the tool executed yet business rules rejected it:

~~~json
{
  "jsonrpc": "2.0",
  "id": 17,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order is not eligible for return."
      }
    ],
    "isError": true
  }
}
~~~

This is **not necessarily** a transport failure. A breaker counting this as an infrastructure fault can trip open while the server is completely healthy and properly rejecting invalid requests.

Conversely, a request can fail before any `CallToolResult` exists because the MCP Server failed to spawn a STDIO process or establish an HTTP connection.

### 2.2. Defining an Error Taxonomy in the Application

~~~text
INFRA_UNAVAILABLE:
  connection refused, EOF, 502/503, process died

INFRA_TIMEOUT:
  deadline exceeded while waiting for MCP

PROTOCOL_CONTRACT:
  unsupported method/version, invalid transport framing

TOOL_BUSINESS_ERROR:
  isError=true with business validation/denial category

UNAUTHENTICATED / FORBIDDEN:
  invalid credentials, missing scope, tenant access denied

LOCAL_OVERLOAD:
  bulkhead rejected, local queue full

LOCAL_CIRCUIT_OPEN:
  call rejected before downstream execution
~~~

This list is a **suggested internal taxonomy**, not standard MCP error codes. Your MCP Java SDK adapter layer should map actual exceptions and responses into consistent groups. Inside `ToolCallback`/`ChatClient`, return safe messages to users/models without leaking tokens, stack traces, or internal server details.

## 3. Circuit Breakers: States and Admission Decisions

A circuit breaker kicks in when a downstream **consistently fails or slows down**, avoiding piling more load onto an unhealthy dependency.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure/slow-call threshold reached
    OPEN --> HALF_OPEN: wait interval elapsed + probe allowed
    HALF_OPEN --> CLOSED: probe calls pass configured criteria
    HALF_OPEN --> OPEN: probe calls fail configured criteria
~~~

| State | Behavior | Key Notes |
| --- | --- | --- |
| **CLOSED** | Admits calls; tracks failures/latency | Does not guarantee the server is healthy |
| **OPEN** | Fails fast without calling downstream | Users get fast degraded responses instead of long timeouts |
| **HALF_OPEN** | Admits **a small number** of probe calls | Avoids unleashing full traffic all at once |

Some libraries also offer special states like `DISABLED`, `FORCED_OPEN`, and `METRICS_ONLY`. Those are **implementation features**, not MCP protocol states.

### 3.1. Illustrative Thresholds

~~~text
slidingWindowSize = 20 calls
minimumNumberOfCalls = 10
failureRateThreshold = 50%
slowCallDurationThreshold = 4 seconds
slowCallRateThreshold = 75%
waitDurationInOpenState = 30 seconds
permittedCallsInHalfOpenState = 2
~~~

These are **not** Spring AI defaults or copy-paste production recommendations. For example, once the window reaches 10 calls, 6 recorded failures (60%) can trip the breaker `OPEN`; 8/10 calls exceeding the slow-call threshold (80%) can also trip it. Exact triggers depend on how your library computes windows, failures, and slow calls.

### 3.2. Watch Out for Low Traffic Volumes

If a tool runs once an hour, `minimumNumberOfCalls=20` can mean the breaker **almost never opens**. Conversely, setting thresholds too low lets one transient DNS blip cut off all traffic. Choose count-based or time-based sliding windows matched to actual call volume.

### 3.3. Breakers Do Not Replace Timeouts and Bulkheads

Breakers react based on recorded outcomes. Before enough samples accumulate, many requests can already hang. Therefore:

- **Timeouts/deadlines** bound wait duration.
- **Bulkheads** bound concurrent calls.
- **Circuit breakers** shed new traffic after detecting faults.
- **Rate limiters** bound admission rate.

The first three are normally used **together** rather than picking one to replace the others.

### 3.4. `HALF_OPEN` Probes Must Be Safe

When a breaker admits probe calls, **never trigger a financial transaction or delete data just to probe server health**. Prefer lightweight read-only checks if available and truly reflective of dependency health. If a write tool happens to be the first live call upon recovery, it must still undergo normal authorization, confirmation, idempotency, timeout, and side-effect controls.

## 4. Bulkheads: Isolating Slow Connections from Everything Else

Bulkheads borrow from ship compartments so one flooded hull section does not sink the entire vessel. In an MCP application, each dependency group receives **its own resource budget**.

~~~text
                       SPRING AI APPLICATION
     +------------------------------------------------+
     | Catalog MCP         Orders MCP       Billing MCP|
     | bulkhead=12         bulkhead=8       bulkhead=3 |
     | fast read           DB-backed        high risk  |
     +------------------------------------------------+
         |                    |                  |
     catalog-mcp          orders-mcp        billing-mcp
~~~

When `orders-mcp` slows down, **at most 8** calls run inside its bulkhead; the 9th call fails fast or waits briefly. The rest of the application keeps full capacity for catalog and billing.

### 4.1. Semaphore Bulkheads

A **semaphore bulkhead** limits concurrent calls without spawning a dedicated executor per request. It fits applications with existing thread management, especially synchronous gateways.

Key parameters:

- `maxConcurrentCalls`: maximum permits.
- `maxWaitDuration`: how long to wait for a permit before rejecting.
- Bulkhead name: tie to a **connection/dependency group**, never recreate per call.

Setting `maxWaitDuration=0` enables **fail-fast** when full. If waiting is allowed, ensure wait time counts against the **end-to-end deadline**. Never let 100 callers queue unboundedly for 8 permits.

### 4.2. Thread-Pool Bulkheads

A **thread-pool bulkhead** supplies an isolated executor and bounded queue to contain **blocking operations**. When using one:

- Set finite thread counts and queue capacities.
- Ensure timed-out/cancelled tasks clean up as much as APIs permit.
- Never assume cancelling a future rolled back downstream side effects.
- Pick an executor that does not starve or clash with the Reactor event loop.

With non-blocking `McpAsyncClient` on Reactor, **do not create a thread pool per MCP connection by default**; use reactive bulkheads/backpressure first unless isolating genuinely blocking work.

### 4.3. One Bulkhead per Server or per Tool?

| Limit Scope | What It Protects | Risk If Used Alone |
| --- | --- | --- |
| **Application-wide** | Total threads/memory/admission | One slow server can consume every slot |
| **Per MCP connection** | Isolates servers | One heavy tool can consume the server's entire quota |
| **Per heavy tool** | Stops reports/exports from starving reads | Multiple tools combined can still exceed server capacity |
| **Per actor/tenant** | Fairness; stops one noisy actor | Combined actors can still overload dependencies |
| **Per model request** | Bounds uncontrolled model fan-out | Aggregate requests can still exceed shared quotas |

Production systems commonly layer **global caps + per-connection caps + per-expensive-tool caps + actor quotas**. Keep permit acquisition order deterministic, release in `finally`/termination hooks, and avoid holding permits while waiting on user confirmation.

## 5. Calculating Concurrency Limits from Load and Latency

A handy estimate is **Little's Law** (assuming steady state):

\[
L \approx \lambda W
\]

where `L` is average active calls, `λ` is arrival rate in calls/second, and `W` is average processing duration in seconds.

For instance, if `orders-mcp` receives 4 calls/second averaging 2 seconds each, average concurrency is **8 active calls**. If latency jumps to 10 seconds at the same arrival rate, active calls climb toward **40** unless capped.

### 5.1. Model Fan-Out Multiplies Load Quickly

One user request does not always equal one MCP call:

~~~text
10 concurrent users
  × 3 parallel tool calls / model turn
  × 2 model-tool rounds
  = up to 60 tool calls generated across turns
~~~

That counts **total calls**, not necessarily 60 simultaneous ones. Still, if the model/adapter executes parallel tool calls per round, concurrency can easily exceed naive user-count estimates.

### 5.2. Picking Meaningful Caps

Suppose the backend has a **16-connection DB pool**, and each MCP call holds a DB connection most of the time. Never set `maxConcurrentCalls=100` simply because the Spring AI client can allocate 100 futures.

An experimental policy:

~~~text
orders-mcp:
  maxConcurrentCalls = 8
  reservedCapacityForOtherTraffic = 8 DB connections
  maxWaitDuration = 0ms

export_report:
  maxConcurrentCalls = 2
  server-wide cap = 8

catalog-mcp:
  separate bulkhead = 12
~~~

These budgets are illustrative only. **True concurrency limits must come from p95/p99 latencies, CPU/DB saturation, arrival rates, backpressure, and real SLOs.**

### 5.3. 8 MCP Calls Does Not Equal 8 OS Threads

In async/non-blocking flows, 8 active calls may run on fewer or different threads. **Concurrency** measures active in-flight operations, while thread count measures execution workers. In blocking calls, each I/O-bound operation typically pins a thread. Match guards to your execution model.

### 5.4. Queue Wait Time Is Part of Latency

Waiting 5 seconds for a permit followed by a 10-second tool timeout means the user waited **up to 15 seconds** before model synthesis even starts. Deadlines must cover **admission wait + downstream call + retries + serialization**. Prefer failing fast over endless queueing.

## 6. Choosing Guard Keys: Connection, Tool, and Actor

A Spring AI host with multiple MCP Servers needs reliable dependency identifiers:

~~~text
Connection: catalog
  serverInfo.name = catalog-service
  tools: search, get_product

Connection: orders
  serverInfo.name = orders-service
  tools: get_order_status, create_return_request, export_report
~~~

**Connection name** is managed by client config; **`serverInfo.name`** is self-reported by the server; **tool name** comes from `tools/list`. Never use bare strings like `search` or `serverInfo.name` as security guard keys.

### 6.1. Illustrative Naming Policy

~~~text
Circuit breaker key:
  mcp:orders:remote-dependency

Server bulkhead key:
  mcp:orders:all-tools

Expensive-tool bulkhead key:
  mcp:orders:export_report

Tenant/actor admission key:
  authenticatedTenantId + actorId + connectionId
~~~

These are **application-managed keys**, not MCP wire metadata. If a connection switches to a **new endpoint**, reset/re-evaluate guard state and catalogs/versions; never let an old server's breaker state claim a brand-new server is healthy or broken.

### 6.2. Shared vs. Separate Circuit Breakers Across Tools?

- When tools share a process, transport, or backend with a **shared failure mode**, a per-connection breaker often makes sense.
- When `export_report` hits a separate engine or is far heavier than `get_order_status`, an operation/backend-scoped breaker protects fast reads.
- Never share one breaker across **sandbox** and **production**, or two distinct endpoints sharing the same `serverInfo.name`.
- Read and write tools on the same server have different fallback/retry rules and **may need distinct guards** despite sharing a connection.

Never instantiate a new breaker or bulkhead **on every tool call**: rolling windows stay empty and concurrency limits vanish across isolated instances. Use **shared, bounded registries** keyed by known dependencies.

### 6.3. Avoid Registry Explosion

Never use `orderId`, email, `requestId`, or arbitrary tenants as **new circuit breaker instance names** under high traffic. That spawns unbounded objects, metric cardinality explosions, and memory leaks. Place actor/tenant quotas inside **TTL/capacity-bounded rate limiters or admission registries**, keeping circuit breakers on a small, fixed set of dependencies.

## 7. Spring Boot Wiring and Dependencies

Illustrative Maven setup with compatible project-managed Spring AI BOM and Resilience4j versions:

~~~xml
<!-- Spring AI MCP Client starter; requires compatible Spring AI BOM -->
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>

<!-- Resilience4j APIs for circuit breaker and semaphore bulkhead -->
<dependency>
  <groupId>io.github.resilience4j</groupId>
  <artifactId>resilience4j-circuitbreaker</artifactId>
</dependency>
<dependency>
  <groupId>io.github.resilience4j</groupId>
  <artifactId>resilience4j-bulkhead</artifactId>
</dependency>
~~~

If using Resilience4j/Micrometer Spring Boot auto-configuration, match **the starter/dependencies to Boot 3 / Boot 4** and library versions. Some Resilience4j YAML bindings activate only with the corresponding starter; adding only the core API artifacts above **does not auto-enable Spring annotations/aspects or automatically wrap MCP calls**.

### 7.1. MCP Connection Configuration

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 8s
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.test/mcp
            catalog:
              url: https://catalog-mcp.example.test/mcp
~~~

`example.test` is a placeholder address. `request-timeout` and `streamable-http` keys depend on your Spring AI starter release; verify timeouts actually take effect on live calls. HTTP pooling, authentication, and TLS still require transport-level configuration.

### 7.2. Separating Policy Config from Transport

~~~yaml
app:
  mcp:
    resilience:
      orders:
        max-concurrent-calls: 8
        max-wait: 0ms
        slow-call-threshold: 4s
        window-size: 20
        min-calls: 10
        failure-rate-threshold: 50
        open-for: 30s
        half-open-probes: 2
      catalog:
        max-concurrent-calls: 12
        max-wait: 0ms
~~~

**`app.mcp.resilience.*` is a custom application namespace**, not a built-in Spring AI or Resilience4j property set. Your project must bind, validate, and construct guards from it. Never drop custom YAML into production and claim bulkheads are active without code wiring it up.

## 8. Initializing Resilience4j `CircuitBreaker` and `Bulkhead`

Bean configuration example for **one** MCP dependency. Illustrative thresholds:

~~~java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersResilienceConfiguration {

    @Bean("ordersCircuitBreaker")
    CircuitBreaker ordersCircuitBreaker() {
        var config = CircuitBreakerConfig.custom()
                .slidingWindowSize(20)
                .minimumNumberOfCalls(10)
                .failureRateThreshold(50.0f)
                .slowCallRateThreshold(75.0f)
                .slowCallDurationThreshold(Duration.ofSeconds(4))
                .waitDurationInOpenState(Duration.ofSeconds(30))
                .permittedNumberOfCallsInHalfOpenState(2)
                .recordException(error ->
                        error instanceof RemoteMcpUnavailableException
                        || error instanceof RemoteMcpTimeoutException)
                .build();
        return CircuitBreaker.of("mcp:orders", config);
    }

    @Bean("ordersBulkhead")
    Bulkhead ordersBulkhead() {
        var config = BulkheadConfig.custom()
                .maxConcurrentCalls(8)
                .maxWaitDuration(Duration.ZERO)
                .build();
        return Bulkhead.of("mcp:orders", config);
    }
}
~~~

In this example, `RemoteMcpUnavailableException` and `RemoteMcpTimeoutException` are **application-defined exception types in your adapter**, not MCP Java SDK classes. Define and map them from real exceptions in your pinned release. `recordException` deliberately excludes business errors and local bulkhead rejections from downstream health tracking; verify your Resilience4j version's semantics and test the exception subclasses recorded.

**Register guards as singleton/shared beans** so sliding windows and permits aggregate across all calls to that dependency. For multiple connections, use a bounded factory/registry keyed by trusted connection names.

### 8.1. Do Not Equate the Spring AI MCP Starter with Resilience4j

The Spring AI MCP Client manages MCP connections and integrates tool callbacks. Resilience4j guards **application** callables or publishers. You must **wrap the right invocation boundary**—typically the adapter/tool-callback handler or service calling `McpSyncClient.callTool(...)`. Wrapping only a broad `ChatClient.prompt().call()` mixes model provider failures with MCP Server failures, muddying diagnostics.

### 8.2. When to Use Resilience4j Annotations?

Some Resilience4j starters offer `@CircuitBreaker`, `@Bulkhead`, and Spring aspects depending on version. While convenient, verify:

- Methods are actually invoked **through a Spring proxy**, avoiding self-invocation.
- MCP SDK annotation scanners do not invoke the same bean directly, bypassing proxies.
- Aspect ordering and exception counting align with policy.
- Bulkhead instances are not recreated per method invocation.
- Reactive vs. synchronous return types are handled properly.

For MCP handlers coordinating multiple servers/tools with explicit error classification, **decorators or explicit gateways are usually easier to verify**. Never assume annotations are active merely because the code compiles.

## 9. Java Gateway: Guarding a Synchronous MCP Tool

Define an **application port** decoupled from the MCP SDK so you can control the error taxonomy and swap transports without rewriting business services:

~~~java
enum ToolOutcomeCategory {
    SUCCESS, BUSINESS_ERROR, LOCAL_BUSY, UNAVAILABLE
}

record ToolOutcome(
        ToolOutcomeCategory category,
        String safeMessage) {

    static ToolOutcome ok(String message) {
        return new ToolOutcome(ToolOutcomeCategory.SUCCESS, message);
    }

    static ToolOutcome businessError(String message) {
        return new ToolOutcome(
                ToolOutcomeCategory.BUSINESS_ERROR, message);
    }

    static ToolOutcome busy(String message) {
        return new ToolOutcome(ToolOutcomeCategory.LOCAL_BUSY, message);
    }

    static ToolOutcome unavailable(String message) {
        return new ToolOutcome(ToolOutcomeCategory.UNAVAILABLE, message);
    }
}

interface OrdersMcpTransportPort {
    ToolOutcome readOrderStatus(String orderId);
}

class RemoteMcpUnavailableException
        extends RuntimeException {
    public RemoteMcpUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

class RemoteMcpTimeoutException
        extends RuntimeException {
    public RemoteMcpTimeoutException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

`ToolOutcome` represents the domain-translated result. `BUSINESS_ERROR`, `LOCAL_BUSY`, and `UNAVAILABLE` **must never be conflated**; business errors never throw infrastructure exceptions. The transport adapter wraps `McpSyncClient` and classifies transport/timeout/protocol exceptions per SDK. Package-private types here can live in one illustrative file or separate files in a project.

### 9.1. Composing Outer Bulkhead and Inner Circuit Breaker

~~~java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadFullException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import java.util.function.Supplier;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class GuardedOrdersToolService {

    private final OrdersMcpTransportPort transport;
    private final CircuitBreaker breaker;
    private final Bulkhead bulkhead;
    private final OrdersAccessPolicy policy;

    public GuardedOrdersToolService(
            OrdersMcpTransportPort transport,
            @Qualifier("ordersCircuitBreaker") CircuitBreaker breaker,
            @Qualifier("ordersBulkhead") Bulkhead bulkhead,
            OrdersAccessPolicy policy) {
        this.transport = transport;
        this.breaker = breaker;
        this.bulkhead = bulkhead;
        this.policy = policy;
    }

    public ToolOutcome getOrderStatus(
            TrustedActor actor, String orderId) {

        // Permissions verified before consuming downstream slots.
        policy.requireCanReadOrder(actor, orderId);

        Supplier<ToolOutcome> guarded =
                Bulkhead.decorateSupplier(
                        bulkhead,
                        CircuitBreaker.decorateSupplier(
                                breaker,
                                () -> transport.readOrderStatus(orderId)));

        try {
            return guarded.get();
        } catch (BulkheadFullException overloaded) {
            return ToolOutcome.busy(
                    "Order lookup is currently busy; please try again.");
        } catch (CallNotPermittedException open) {
            return ToolOutcome.unavailable(
                    "Order lookup service is temporarily unavailable.");
        }
    }
}
~~~

`TrustedActor` and `OrdersAccessPolicy` are **application-defined types** backed by verified identity and business authorization. `policy.requireCanReadOrder` is only a client-side check; **the MCP Server must still re-verify scope, actor, tenant, and order** on every `tools/call`.

**Why is the bulkhead outside the breaker here?** When permits run out, `BulkheadFullException` is thrown **outside** the circuit breaker supplier, so **client-side** overload is not misrecorded as an MCP Server failure. When the breaker is `OPEN`, a bulkhead permit is acquired and released almost instantly; measure that overhead, knowing it will not record bogus infrastructure faults.

A complete implementation must also catch `RemoteMcpUnavailableException`/`RemoteMcpTimeoutException` with safe error mapping, deadlines, and telemetry. **Never swallow those errors and return business success**; let the breaker record real failures while the upper layer chooses policy-compliant fallbacks.

### 9.2. Illustrative MCP Adapter

~~~java
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.spec.McpSchema;
import java.util.Map;

public class SyncOrdersMcpAdapter implements OrdersMcpTransportPort {

    private final McpSyncClient client;

    public SyncOrdersMcpAdapter(McpSyncClient client) {
        this.client = client;
    }

    @Override
    public ToolOutcome readOrderStatus(String orderId) {
        var request = new McpSchema.CallToolRequest(
                "get_order_status",
                Map.of("orderId", orderId));

        McpSchema.CallToolResult result;
        try {
            result = client.callTool(request);
        } catch (RuntimeException failure) {
            // PSEUDOCODE CLASSIFICATION:
            // Inspect exact SDK exception type/status before mapping.
            // Map only true transport failures/timeouts to
            // RemoteMcpUnavailableException / RemoteMcpTimeoutException.
            // Do NOT treat auth/business/schema errors as infra failures.
            throw failure;
        }

        // For illustration, content must be parsed/redacted according
        // to the real MCP SDK content blocks and application schema.
        if (Boolean.TRUE.equals(result.isError())) {
            return ToolOutcome.businessError(
                    "Unable to look up order under current conditions.");
        }
        return ToolOutcome.ok("Lookup completed.");
    }
}
~~~

**Crucially:** this adapter **omits** full content parsing and exception mapping; `throw failure` merely marks where your classifier belongs. Deployed verbatim, the breaker **would not record failures** because `recordException` expects your custom exception types—so **implement exact exception mapping before production use**. Never treat this snippet as a compile-ready adapter or complete error classifier.

If a response sets `isError: true` while describing a backend infrastructure failure, use a **structured error contract** and trusted policy to distinguish it. Never grep for `"timeout"` in model/server prose to trigger retries.

### 9.3. Decorators Are Not a Security Boundary

Breakers and bulkheads only shape load. A malicious client could call the MCP Server directly, bypassing the gateway; the server must still enforce authorization, rate limits, and side-effect guards. Never let `CallNotPermittedException` skip user verification on alternate paths.

## 10. Async and Reactive: `McpAsyncClient`

When Spring AI MCP Client uses `type: ASYNC` and Reactor, tool calls can return `Mono<McpSchema.CallToolResult>`. Apply guards **to the live publisher/subscription**, not merely when building the `Mono`.

### 10.1. Reactor Example with `resilience4j-reactor`

When your project includes a compatible `resilience4j-reactor` artifact:

~~~java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import io.modelcontextprotocol.client.McpAsyncClient;
import io.modelcontextprotocol.spec.McpSchema;
import java.time.Duration;
import java.util.Map;
import reactor.core.publisher.Mono;

public final class ReactiveOrdersAdapter {

    private final McpAsyncClient client;
    private final CircuitBreaker breaker;
    private final Bulkhead bulkhead;

    public ReactiveOrdersAdapter(
            McpAsyncClient client,
            CircuitBreaker breaker,
            Bulkhead bulkhead) {
        this.client = client;
        this.breaker = breaker;
        this.bulkhead = bulkhead;
    }

    public Mono<McpSchema.CallToolResult> readOrderStatus(String orderId) {
        var request = new McpSchema.CallToolRequest(
                "get_order_status", Map.of("orderId", orderId));

        return Mono.defer(() -> client.callTool(request))
                .timeout(Duration.ofSeconds(5))
                .transformDeferred(CircuitBreakerOperator.of(breaker))
                .transformDeferred(BulkheadOperator.of(bulkhead));
    }
}
~~~

This illustrates **operator ordering**: outer bulkhead so local overload rejections never become downstream failures, and inner timeout inside the circuit breaker so timeouts are recorded. Verify **reactive bulkhead semantics in your Resilience4j version**, permit release on cancellation, and exact SDK types. This snippet does not claim verified execution against a specific BOM.

### 10.2. Bounding Fan-Out with Reactor

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.util.List;

public Flux<ToolOutcome> readOrders(
        List<String> orderIds,
        java.util.function.Function<String, Mono<ToolOutcome>> fetch) {
    int maxParallelPerRequest = 4;
    return Flux.fromIterable(orderIds)
            .flatMap(fetch, maxParallelPerRequest);
}
~~~

`flatMap(..., 4)` caps inner subscriptions **within this single batch**, yet **does not enforce a global application cap**, does not stop concurrent users from launching overlapping batches, and does not guarantee downstream stops immediately on cancellation. Combine with shared connection/server bulkheads.

### 10.3. Never `block()` on the WebFlux Event Loop

~~~java
// ANTI-PATTERN on the event loop:
// return asyncClient.callTool(request).block();
~~~

`block()` can stall the event loop. If a backend API is genuinely blocking, offload it to a **bounded executor/scheduler** accounted for inside the concurrency budget. `boundedElastic` bounds threads yet does not replace per-connection semaphores, timeouts, or business idempotency.

### 10.4. Cancellation Does Not Guarantee Server Rollback

When `Mono.timeout` fires and cancels the upstream subscription, the **MCP Server may already have started business logic**. Separate four distinct steps:

- Client stops awaiting a result.
- Transport actually closes/cancels a request.
- MCP Server receives and honors cancellation.
- Backend transaction may or may not have committed.

Never treat any earlier step as automatic proof of later steps. Write tools require idempotency, job status, and reconciliation.

## 11. Deadlines and Timeouts: Avoid Uncontrolled Stacking

A `ChatClient` request typically has layered budgets:

~~~text
User request deadline: 15 seconds total
  Model reasoning/tool selection: up to 4s
  Bulkhead admission: at most 100ms
  MCP tool read: up to 5s
  Model final response: reserve 4s
  Safety margin: remaining budget
~~~

Numbers are illustrative. Allowing a 10-second tool call when only 2 seconds remain on the user deadline wastes work—the answer would arrive too late anyway. **Tool budgets must receive the request's remaining deadline** rather than stacking independent timeouts at every layer.

### 11.1. Distinct Timeout Levels

| Level | Covers | On Expiration |
| --- | --- | --- |
| Connection establishment | DNS/TLS/process startup/initialize | Initialization/connection failure |
| Transport request | Sending `tools/call` and awaiting MCP response | Timeout/protocol exception |
| Tool-specific deadline | Bounds specific business tool | Stop waiting; handle uncertain state |
| Bulkhead wait | Waiting for a permit | Local rejection / deadline exceeded |
| End-to-end `ChatClient` | Model + tools + reply | Overall timeout/error response |

Do not lump connection startup/`initialize` and individual tool calls into one **unclassified breaker window**, as lifecycle/capability errors often require different remediation.

### 11.2. One Timeout Does Not Automatically Mean Server Overload

Timeouts can stem from:

- Network partitions.
- MCP Server overload.
- Slow backend databases.
- Model/tool adapters starving threads.
- Client setting a deadline shorter than a valid operation needs.
- STDIO streams wedged because stdout/stderr were not drained properly.

Breakers may count timeouts as failures, yet telemetry must measure **per-hop durations** so you do not "fix" client threading or STDIO pipe bugs by widening circuit breakers.

## 12. Retries: Pick the Boundary and Tool Type Before Retrying

Retries recover from transient blips, yet can **amplify load** onto a struggling MCP Server. In model tool-calling, automatic retries can also **inflate cost and unintended side effects**.

### 12.1. Policy by Operation Type

| Tool Type | Auto-Retry | Conditions |
| --- | --- | --- |
| `get_order_status` (read-only) | Possible, small cap | Transient transport error, remaining deadline, backoff/jitter |
| `search_catalog` (read-only) | Possible | Rate/concurrency limits enforced; no overload |
| `resources/read` | Possible | Fixed URI/version within freshness policy |
| `create_return_request` | **Never blindly retry** | Requires server-side idempotency and status checks |
| `approve_refund` | **No auto-retry** by default | Approval, idempotency, settlement reconciliation |
| `send_email` | Only with deduplication | Trusted message/job ID |

**A tool is not proven read-only** just because its description says `"look up"`. Whenever a tool causes even minor side effects, analyze timeout/duplicate risks and compensating actions.

### 12.2. Choosing Retry and Breaker Order

Two common orders behave differently:

~~~text
Bulkhead -> CircuitBreaker -> Retry -> MCP call
  The breaker usually sees the final result of one logical operation,
  absorbing inner retries if decorators compose this way.

Bulkhead -> Retry -> CircuitBreaker -> MCP call
  The breaker observes every attempt, tripping faster.
~~~

No single order fits every system. **Decide explicitly whether the breaker should count raw attempts or logical calls**, ensure the bulkhead covers the full retry chain, and keep local queue rejections out of remote fault counts. For retries:

- Retry only **transient, recoverable** errors.
- Use exponential backoff and jitter with capped attempts.
- Honor the overall deadline.
- Respect `Retry-After` when remote HTTP/protocol provides it.
- Never retry `401`/`403`, business validation, or schema mismatches.
- Never spin-retry against an `OPEN` breaker.

### 12.3. Retry Storms

If 100 clients call a slow server and each retries 3 times, 100 calls turn into **400 attempts** (1 initial + 3 retries). When the backend is already saturated, latency and failure rates spike further.

Contain retries using **per-dependency retry budgets**, rate limits, and breakers. Never stack an MCP Client retry on top of HTTP transport retries and domain-service retries without accounting for total attempts.

### 12.4. Idempotency for Write Tools

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant DB as Database
    C->>S: create_return_request(key=req-17)
    S->>DB: Commit return request
    DB-->>S: Committed
    Note over C,S: Response lost / timeout
    C->>S: Retry same key + same business payload
    S->>DB: Lookup idempotency record
    DB-->>S: Already completed, return original result
    S-->>C: Same logical result, no duplicate
~~~

Idempotency records must bind **actor, tenant, operation, and normalized payload**; same key with a different payload must be rejected. Never rely on a model-generated key to prove authorization. In distributed workflows, verify transactions/outboxes/reconciliation before declaring `"definitely failed"`.

## 13. How to Respond When the Circuit Is `OPEN` or Bulkhead Is `FULL`

Neither case should send another downstream call, yet their causes differ:

| State | Cause | Appropriate Behavior |
| --- | --- | --- |
| `CircuitBreaker OPEN` | Dependency suspected unhealthy | Do not call; report temporarily unavailable or use approved fallback |
| `Bulkhead FULL` | Local concurrency slots exhausted | Fail fast or brief wait; report system busy |
| Deadline nearly expired | User request lacks time | Admit no new calls; stop or degrade gracefully |
| Authorization denied | User lacks permission | Deny; **never** fall back to another server |
| Backend business error | Disallowed by business rules | Return safe reason; never auto-retry or swap fallback |

### 13.1. Fallbacks for Read-Only Tools

For `get_product` or public policies, a **cached snapshot** may be served when the primary source fails **provided**:

1. The cache came from a verified source.
2. It remains within business TTL/freshness limits.
3. Access is authorized for the current actor/tenant.
4. The reply explicitly notes the data is a snapshot with its timestamp/version.
5. You never bypass permissions via cache or fill gaps with unverified model memory.

### 13.2. Fallbacks for Write Tools

For `approve_refund` or `create_return_request`, **never silently write to a different server** or claim `"completed"` when the circuit is `OPEN`. Return **not executed / unverified**, or enqueue onto a **durable queue** only when explicitly permitted by workflow design with idempotency, confirmation, and reconciliation.

### 13.3. Never Turn Resilience into a Permission Bypass

If orders MCP returns HTTP 403, never:

- Retry using a higher-privileged service account.
- Fail over to another connection exposing an identically named tool to "route around it".
- Serve another tenant's cache because the backend is unreachable.
- Let the model claim the business action happened.

**Availability must never override authorization.**

### 13.4. Keeping `ChatClient` Honest About Missing Data

An application-level message might be:

~~~text
Order lookup is currently overloaded, so we cannot verify your order
status right now. No live data is available to confirm delivery or
refunds. Please try again shortly.
~~~

This is **truthful degraded mode**, unlike letting the model guess order statuses to keep the chat sounding smooth.

## 14. Multi-User Permissions and Concurrency Design

Per-connection limits protect downstream dependencies, yet one noisy actor sending bursts can still starve all permits for others.

### 14.1. Multi-Layer Admission Policy

~~~mermaid
flowchart TD
    Request["User/ChatClient request"] --> Auth["Authenticate + authorize"]
    Auth --> Budget["Per-actor / per-model-request budget"]
    Budget --> Global["Global in-flight budget"]
    Global --> Conn["Per-connection bulkhead"]
    Conn --> Tool["Expensive-tool bulkhead"]
    Tool --> CB["Circuit breaker"]
    CB --> MCP["MCP Client -> Server"]
~~~

**Every limit should fail fast or enforce bounded waits** so external queues never grow silently. When acquiring multiple semaphores, acquire in a fixed global order, release in `finally`/termination hooks, and avoid holding slots while waiting for user confirmation.

### 14.2. Dedicated Quotas for Resource-Heavy Tools

Suppose `orders-mcp` exposes both `get_order_status` and `export_report`. If `export_report` takes 2 minutes, never allow 8 report exports to occupy all 8 server slots and starve `get_order_status`.

Strategies:

- Give report tools their own bulkhead capped at 2 calls.
- Carve out dedicated capacity or an explicit priority queue for reads.
- Move exports to background jobs + status tools rather than holding MCP calls open for minutes.
- Never grant "priority" by letting reads bypass the server's global safety cap entirely.

### 14.3. Concurrency Across Multiple Instances

An in-JVM semaphore capped at 8 **bounds only one instance**. Deploying 5 replicas allows up to 40 simultaneous MCP calls. Calculate:

~~~text
effectiveMaximum = perInstanceLimit × numberOfInstances
~~~

If the backend handles at most 20 calls, lower per-instance caps or use **distributed admission/rate controls** and backend throttling. Distributed semaphores introduce lease, partition, and fairness complexity—avoid heavy machinery when server-side concurrency caps suffice.

### 14.4. Fairness and Starvation

Semaphores alone do not guarantee fairness across actors or tenants. One busy group can monopolize permits. Add:

- Per-actor quotas.
- Bounded admission queues with explicit priority rules.
- Maximum permit hold durations.
- Caps on model tool-call loops.
- Backpressure when clients or servers saturate.

Never let a high-privilege actor starve downstream for everyone via unbounded priority queueing.

## 15. Observability: What to Measure to Prove Guards Work

Circuit breakers and bulkheads cannot be tuned by guesswork. Collect telemetry per **MCP connection/tool** and exact error layer.

### 15.1. Metrics to Collect

| Metric / Group | Purpose |
| --- | --- |
| Calls succeeded/failed by error class | Separates infra faults from auth/business errors |
| Circuit breaker state/transitions | Tracks `OPEN`/`HALF_OPEN`/`CLOSED` and timestamps |
| Circuit breaker not-permitted calls | Counts calls rejected while `OPEN` |
| Bulkhead available permits | Remaining local capacity |
| Bulkhead rejected/wait counts | Client-side overload pressure |
| MCP request latency p50/p95/p99 | Validates SLOs and slow-call thresholds |
| Active in-flight calls | Live concurrency per connection/tool |
| Timeouts/cancellations/unknown outcomes | Guides incident investigation and side-effect audits |
| Retry attempts per logical call | Detects retry amplification |
| Fallback/cache hits and freshness | Evaluates reliability of degraded responses |
| Backend CPU/DB pool/queue depth | Pinpoints true capacity bottlenecks |

Resilience4j exposes event publishers and Micrometer bindings depending on version. Exact metric names vary across library versions; **never build dashboards around guessed metric names** without checking your live registry.

### 15.2. Safe Logging

Example **PII-free** log fields:

~~~text
connectionId = orders
originalToolName = get_order_status
guard = ordersCircuitBreaker
breakerState = OPEN
outcome = REJECTED_CIRCUIT_OPEN
remainingDeadlineMs = 2500
correlationId = req-471
attempt = 1
durationMs = 2
~~~

Propagate correlation IDs from the user request through MCP calls, while keeping bearer tokens, raw tool arguments holding order IDs/PII, prompts, tool results, and credentials out of logs. Over STDIO, server logs must never corrupt stdout reserved for MCP JSON-RPC.

### 15.3. Combining Logs and Distributed Tracing

A trace should separate spans:

~~~text
HTTP user request
  -> ChatClient model inference
  -> tool selection
  -> admission/bulkhead wait
  -> circuit breaker decision
  -> MCP transport request
  -> MCP server handler
  -> backend query
  -> result-to-model
~~~

When latency spikes, traces reveal whether requests spent time **waiting for a permit** or **waiting on the server**. Never label an incident `"MCP Server slow"` if the request never even left the host.

## 16. Tuning and Operational Runbook

### 16.1. Start from Measurements and SLOs

A practical tuning process:

1. Define the user request SLO and time budget allocated to tools.
2. Measure healthy p50/p95/p99 per connection and tool.
3. Measure backend capacity and saturation points (e.g., DB pool, CPU).
4. Set concurrency caps at or below true backend capacity.
5. Set timeouts from valid latencies and remaining request deadlines.
6. Size breaker windows and thresholds with enough samples to avoid hair-trigger trips.
7. Test HTTP 503s, latency spikes, network partitions, and reconnects.
8. Watch for false `OPEN` trips, bulkhead rejections, and end-to-end p95.
9. Iterate gradually and document owners and rationale for every threshold.

### 16.2. Never Manually Force Breakers Carelessly

Resilience4j offers APIs to force state transitions, yet control them strictly:

- Who is authorized to force `OPEN`/`CLOSED`?
- Are manual overrides audited and alerted?
- When does automatic recovery resume?
- Could forcing state unleash a traffic spike onto an unhealthy downstream?

**Forcing `CLOSED`** while the server is still failing can unleash a stampede. Prefer natural `HALF_OPEN` probes and gradual recovery.

### 16.3. When Should You Skip a Circuit Breaker?

- Rarely called tools lacking enough statistical samples.
- Critical actions that cannot be probed safely and belong in dedicated job workflows.
- Failures dominated by **validation/authorization** rather than downstream health.
- Servers already protected by complex admission/queue/retry layers where client-side breakers create confusing interactions.

Never add resilience patterns just because a library exists; use them to **isolate faults and protect UX** against real failure modes.

## 17. Common Configuration and Operational Mistakes

| Symptom | Root Cause | Fix |
| --- | --- | --- |
| Breaker never opens | Recreated per call or sample window too large | Use shared registry; tune window/min calls |
| Breaker opens on business validation errors | Every `isError` counted as infra fault | Separate error taxonomy; ignore business errors |
| Breaker opens when bulkhead fills | Wrong decorator order | Put bulkhead outside breaker or exclude local rejections |
| Server still receives floods when slow | Only breaker used, no bulkhead | Add concurrency caps and deadlines |
| Bulkhead cap=8 yet 5 replicas send 40 calls | Cap is per-JVM only | Account for replica count vs. backend capacity |
| `ChatClient` hangs when bulkhead is full | Unbounded wait queue / ignored deadline | Use bounded wait or fail fast |
| Tool times out yet still writes data | Client cancel does not roll back server | Enforce idempotency, job status, reconciliation |
| HTTP 401/403 triggers repeated retries | Retry policy lacks classification | Never retry auth/authorization errors |
| `CallToolResult.isError` treated as full success | Checking only HTTP/JSON-RPC status | Classify tool-level outcomes |
| STDIO server crashes and loops restarts | Uncontrolled process/transport lifecycle | Add restart backoff and retry caps |
| Model fabricates answers when breaker is `OPEN` | No degraded-mode policy | Fail closed or use valid, attributed cache |
| `export_report` starves fast reads | Single shared server bulkhead | Separate report bulkhead / priority budget |
| Semaphore permits leak | Missing `finally` or cancel cleanup | Use decorators and test cleanup paths |
| Thread pool grows unboundedly | Unbounded executor/queue | Set max threads/queues and rejection policy |
| Reactive chain calls `block()` on event loop | Execution model mismatch | Stay async; offload blocking to bounded scheduler |
| Metrics contain `orderId`/tokens | High-cardinality or PII tags/logs | Use low-cardinality fields and redaction |
| Half-open probe triggers a refund | Write tool used as health probe | Never auto-run side-effecting probes |
| Schema error fails over to backup server | Policy-violating fallback | Never bypass auth/contracts across servers |
| Old breaker state applied to new endpoint | Connection key reused across deploy | Reset/revalidate guard generation |
| Stacked retries trigger load storm | Uncoordinated multi-layer retries | Enforce single attempt budget and jitter |

### 17.1. Incident Diagnosis Checklist

~~~text
1. Are auth/permissions valid and is the right MCP connection/tool targeted?
2. Was the request admitted or rejected by the bulkhead?
3. Is the circuit breaker CLOSED, OPEN, or HALF_OPEN?
4. Did the request actually reach the MCP transport?
5. Is the failure network/protocol, business/isError, or auth?
6. Did the tool cause side effects, or is the outcome unknown?
7. Are retries or fallbacks firing automatically at another layer?
8. What are backend health, queue depths, CPU, and DB pools doing?
9. After recovery, do catalogs, connections, or sessions need refreshing?
10. Do tests verify SLOs and fault isolation after tuning?
~~~

Never blindly bump timeouts to "fix" errors. If the database is already saturated, longer timeouts hold permits and threads even longer, worsening the outage.

## 18. Test Matrix for Circuit Breakers, Bulkheads, and Concurrency

| Test ID | Scenario | Expected Outcome |
| --- | --- | --- |
| R01 | 10 healthy calls, breaker `CLOSED` | None blocked; metrics accurate |
| R02 | Failure rate exceeds threshold after min calls | Breaker trips `OPEN` |
| R03 | Breaker `OPEN`, client sends more calls | Fails fast; zero MCP requests sent |
| R04 | Open wait interval elapses | Limited `HALF_OPEN` probes admitted |
| R05 | Probes succeed | Breaker returns to `CLOSED` per config |
| R06 | Probes fail | Breaker trips `OPEN` again |
| R07 | Tool business `isError=true` | Not recorded as an infra failure |
| R08 | HTTP 401/403 | Neither retried nor trips breaker `OPEN` |
| R09 | Real timeout error | Classified as infra failure per policy |
| R10 | Local `BulkheadFullException` | Never counted as remote server failure |
| R11 | 8 concurrent calls, cap 8 | At most 8 active per instance |
| R12 | 9th call with zero wait | Rejected fast |
| R13 | Call finishes or cancels | Permit released cleanly |
| R14 | Orders MCP slow, Catalog healthy | Catalog requests stay fast |
| R15 | `export_report` capped at 2, reads separate | Reports cannot starve reads |
| R16 | 5 app replicas | Total effective concurrency accounted for |
| R17 | 100 concurrent callers | No unbounded queues or thread growth |
| R18 | Read-only retry on transient 503 | Attempts and jitter stay within budget |
| R19 | 401/403/schema failure | Zero retries |
| R20 | Write tool times out post-commit | Zero duplicates with same idempotency key |
| R21 | Write tool lacks idempotency | Never auto-retried |
| R22 | Client deadline has 1s left | Does not enqueue a 5s call |
| R23 | Reactive `Mono.timeout` | Emits timeout and cleans up guards per contract |
| R24 | WebFlux event loop | Zero `block()` calls |
| R25 | `McpAsyncClient` multiple subscriptions | Respects shared bulkhead |
| R26 | Model tool fan-out exceeds budget | Admission rejects excess calls |
| R27 | Identical tool names on two MCP servers | Guards/routing stay scoped per connection |
| R28 | Breaker `HALF_OPEN` on write tool | Never invents side-effecting probes |
| R29 | Expired fallback cache | Never served as live state |
| R30 | Tenant A cache, Tenant B request | Zero cross-tenant fallback leakage |
| R31 | Forced breaker transition | Audited and operator-authorized |
| R32 | SDK / Spring AI upgrade | Bean wiring, error mapping, and decorators stay intact |

### 18.1. Unit Testing the Breaker with a Fake Gateway

A test can use a fake `OrdersMcpTransportPort` throwing `RemoteMcpUnavailableException` for the first N calls before returning `ToolOutcome.ok(...)`. Configure small test windows/minCalls rather than waiting 30 real seconds. **Avoid long sleeps to test state transitions** when the library provides clock or transition APIs.

~~~text
Given:
  circuit breaker window=4, minimumCalls=4,
  failureRateThreshold=50%
  fake gateway returns infra failure for first 3 calls

When:
  call four times (with one success)

Then:
  state becomes OPEN under test configuration
  next call is rejected locally
  fake gateway invocation count does not increase
~~~

This is a **test specification**, not concrete JUnit code. Also test business exceptions and local bulkhead rejections to confirm they are **never miscounted**.

### 18.2. Integration Testing with Two MCP Servers

Prepare two server fixtures:

- `orders-mcp` exposing a mock `get_order_status` that deliberately stalls, returns 503, or drops connections.
- `catalog-mcp` exposing a fast, stable `get_product`.

Run the Spring AI MCP Client application and simulate concurrent `ChatClient` tool calls. Assert active calls to orders never exceed cap 8 while catalog stays within its SLO. Do not inspect only HTTP replies from `ChatClient`—**count actual tool requests hitting each server**.

### 18.3. Chaos Tests

| Controlled Fault | What It Proves |
| --- | --- |
| Kill STDIO MCP Server mid-call | EOF/timeout classified accurately; clean process cleanup |
| Drop HTTP connection or break DNS | Downstream fault detected; breaker responds |
| Return continuous HTTP 503 | Breaker trips `OPEN` after enough samples; no retry storm |
| Server returns business `isError=true` | Breaker does not trip falsely |
| Inject 10-second latency | Bulkhead caps active calls and slow-call detection triggers |
| Abort client request during server write | Reconciliation/idempotency prevents duplicates |
| Upgrade server version and tool schema | Contract errors not confused with capacity faults |
| Restart application while breaker is `OPEN` | State initializes cleanly per policy without stale trust |

Run chaos tests only in authorized test environments with synthetic data and non-destructive tools. Never deliberately overload production just to test a circuit breaker.

## 19. Hands-On Lab: Protecting `orders-mcp` with Resilience4j

**Assignment:** Build a Spring AI application with two MCP Clients connected to `orders-mcp` and `catalog-mcp`. Expose `get_order_status` to `ChatClient` through an application adapter guarded by a **Resilience4j `CircuitBreaker`** and **Semaphore `Bulkhead`**. When orders degrades, catalog keeps serving; business errors are never logged as infrastructure faults.

### Step 1. Lock Versions and Verify Connectivity

Select compatible Spring AI / MCP Java SDK, Java runtime, Spring Boot, and Resilience4j versions. Configure two real test MCP connections. Verify `initialize`, `tools/list`, and `tools/call` before adding guards so transport faults stay distinct from configuration errors.

### Step 2. Define the Error Taxonomy

~~~text
Orders tool get_order_status:
  TRANSIENT_REMOTE -> connection reset, timeout, 503
  CONTRACT_ERROR -> unknown tool / invalid schema
  BUSINESS_ERROR -> order not found/not allowed by policy
  AUTH_ERROR -> 401/403
  LOCAL_BUSY -> bulkhead full
  CIRCUIT_OPEN -> breaker rejected
~~~

Map **real** SDK exceptions into this taxonomy inside `OrdersMcpTransportPort`. Unit-test mapping before measuring breaker behavior.

### Step 3. Create Shared Guards

- Circuit breaker: window 20, minimum 10, failure threshold 50%, open wait 30s.
- Bulkhead: 8 concurrent calls, `maxWaitDuration=0`.
- Tool deadline: e.g., 5s, bounded inside the user request deadline.
- Read-only retry: max 1 attempt with jitter and overall retry budget.
- Zero auto-retries on `create_return_request` / `approve_refund`.

**These values are for lab use only**; recalibrate using real p95/p99 measurements.

### Step 4. Wire Guards at the Adapter Before the MCP Client

Use `GuardedOrdersToolService` from Section 9 and implement `OrdersMcpTransportPort` calling the orders `McpSyncClient`. Never wrap the entire `ChatClient` if you want to separate model provider faults from MCP faults.

If a Spring AI `ToolCallbackProvider` exposes raw MCP tools automatically, ensure `ChatClient` uses **guarded callbacks** per your SDK version rather than accidentally invoking unguarded raw callbacks.

### Step 5. Simulate Overload

Send 16 concurrent read-only requests to a slow `orders-mcp` with cap 8. Verify:

1. Concurrent downstream calls never exceed 8 per **app instance**.
2. Excess calls reject fast without unbounded queuing.
3. Catalog MCP keeps serving smoothly in parallel.
4. Metrics record bulkhead rejections and available permits.
5. Zero sensitive credentials or arguments appear in logs.

### Step 6. Simulate Breaker `OPEN` and Recovery

Inject enough remote failures/slow calls per test config. Verify the breaker opens and subsequent calls fail fast **without hitting the orders server**. After the wait interval elapses, verify bounded `HALF_OPEN` probes and automatic closure once the server recovers.

### Step 7. Test Business Errors and Write Tools

- Query a non-existent order (tool `isError=true`) → breaker stays `CLOSED` despite business errors.
- Call without sufficient permissions → server denies; zero credential switching/retries.
- Simulate a transport failure after `create_return_request` commits → system avoids duplicates.
- If using cached fallbacks, attach freshness/tenant checks and clear source attribution.

### Step 8. Experimental Report

| Criterion | Evidence to Collect |
| --- | --- |
| Spring AI / MCP SDK / Resilience4j versions | Pinned versions |
| `orders-mcp`, `catalog-mcp` routing | Exact connections and tool schemas |
| Bulkhead max concurrency | Observed active calls ≤ 8/app instance |
| Rejected calls and response times | Before/after measurements |
| Circuit state transitions | `CLOSED` → `OPEN` → `HALF_OPEN` → `CLOSED` |
| `isError` classification | Business errors do not falsely trip `OPEN` |
| p50/p95/p99 latency | Before/after guards and chaos |
| Retry attempts | Within budget |
| Side-effect handling | Zero duplicates on timeout |
| Catalog availability | Unaffected during orders outage |
| Logs/metrics | Zero tokens or PII leaked |

**Completion criteria:** the system caps concurrent MCP calls, stops one slow server from exhausting shared resources, trips/recovers breakers strictly on **real infrastructure faults**, preserves authorization and business correctness, and responds honestly when dependencies degrade.

## 20. Summary

- **Circuit breakers** detect persistent downstream errors or slowness and shed new calls; they do not replace timeouts or bulkheads.
- **Semaphore bulkheads** cap concurrent calls; **thread-pool bulkheads** isolate blocking operations needing separate executors; never allow unbounded queues.
- **Concurrency limits differ from rate limits.** Across multiple users, tool fan-out, and multiple replicas, calculate aggregate capacity alongside actor/tenant quotas.
- **Classify errors before feeding breakers**: transport failures and timeouts usually count, while business validation, 401/403, business `isError`, and local rejections must not masquerade as broken servers.
- **Place guards at the exact MCP invocation boundary**—never assume they exist automatically just from adding Spring AI starters, Resilience4j dependencies, annotations, or YAML.
- **Share breakers and bulkheads per connection/dependency**, never instantiating them per call or keying them on unbounded user-supplied IDs.
- **Synchronous and reactive paths need different tactics**: avoid `block()` on WebFlux event loops, use reactive operators, and cap system-wide subscriptions/concurrency.
- **Deadlines span the whole lifecycle**: permit wait, MCP call, retries, and model response. Client timeouts never prove backend rollback.
- **Never blindly retry write tools**; side effects require idempotency, confirmation, and reconciliation, and `HALF_OPEN` must never invent fake mutations as probes.
- **Fallbacks must be safe, attributed, and authorized**: never serve expired or cross-tenant caches or fail over to another server to bypass authorization.
- **Telemetry, tracing, and chaos tests** calibrate real thresholds and prevent false `OPEN` trips and retry storms.
- **End-to-end tests from `ChatClient` → guarded callback → MCP Client → server → backend state** prove guards truly work.

**Reference docs for version verification:** MCP Specification (Tools, Transports, Lifecycle) — https://modelcontextprotocol.io/specification; Spring AI MCP Client — https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html; Spring AI Tool Calling — https://docs.spring.io/spring-ai/reference/api/tools.html; MCP Java SDK — https://github.com/modelcontextprotocol/java-sdk; Resilience4j CircuitBreaker — https://resilience4j.readme.io/docs/circuitbreaker; Resilience4j Bulkhead — https://resilience4j.readme.io/docs/bulkhead; Resilience4j Reactor — https://resilience4j.readme.io/docs/getting-started-1; Reactor reference — https://projectreactor.io/docs/core/release/reference/. When implementing, verify exact APIs, bean wiring, and policies with end-to-end tests on your active Spring AI / MCP Java SDK / Resilience4j versions.
