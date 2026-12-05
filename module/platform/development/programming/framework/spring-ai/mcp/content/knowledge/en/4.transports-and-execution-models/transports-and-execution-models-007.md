# Choosing Synchronous or Asynchronous APIs and Coordination Limits

> **Chapter:** Choosing Transports and Execution Models  
> **Module:** `SPRING_AI_MCP`  
> **Scope:** How to choose and coordinate synchronous (sync) and asynchronous (async) APIs in Spring AI and the MCP Java SDK when an AI application uses `ChatClient` to access tools, resources, and prompts via an MCP Server/Client.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **sync**, **async**, **blocking**, **non-blocking**, **reactive**, **concurrency**, and **streaming**.
2. Choose between `McpSyncClient` and `McpAsyncClient` and understand that the two MCP sides do not have to use the same Java API style.
3. Trace the path `ChatClient` → tool callback → MCP Client → transport → MCP Server → backend to locate where threads are blocked.
4. Combine blocking work with Spring WebFlux without stalling the event loop.
5. Cap concurrent tool calls, timeouts, retries, and request cancellation when one or more tools fail to respond.
6. Test correctness, performance, security, and failure impact across sync/async boundaries.

## 1. A Real-World Problem

Suppose a user asks an order assistant:

> "Check the status of DH-42, look up the return policy, and explain the next steps."

The Spring AI application may need to call `get_order_status` on an order-management MCP Server, read a policy resource from another server, and pass the data back to the model through `ChatClient`.

With few users, invoking each operation sequentially using a synchronous API is straightforward. When hundreds of requests wait on network I/O, dedicating one thread per request can exhaust the thread pool. An asynchronous API represents results as future work and uses threads more efficiently, especially when independent I/O steps can progress concurrently.

However, **asynchronous does not guarantee faster execution**. If the MCP Server runs tools over blocking JDBC, the model spends several seconds reasoning, or a backend limits concurrency to one connection, switching the MCP Client to async will not speed up business execution by itself.

What you must choose is **the execution model for each boundary**, while preserving the MCP contract, access controls, and accurate results.

## 2. Distinguishing Core Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Sync API** | Caller receives the result or exception when the call finishes | `McpSyncClient.callTool(...)` |
| **Async API** | Caller receives a handle/Publisher representing a future result | `McpAsyncClient.callTool(...)` returning `Mono` |
| **Blocking** | Thread is held while an operation remains unfinished | Calling a blocking REST client, `Mono.block()` |
| **Non-blocking** | Thread does not sit idle waiting on I/O | Reactive HTTP client using an event loop |
| **Reactive** | Handles data, error, and completion signals through a Publisher | Reactor `Mono`, `Flux` |
| **Concurrent** | Multiple tasks making progress during overlapping time intervals | Four MCP calls awaiting results |
| **Parallel** | Multiple tasks genuinely executing simultaneously across multiple resources | Multiple CPU cores/workers |
| **Streaming** | Results delivered incrementally in multiple parts | Model tokens via `Flux`, event streams |

An API returning `Mono` can still **wrap a blocking call** if an author puts blocking JDBC inside `map` or `fromCallable` without switching schedulers. Conversely, a synchronous API can sit atop a streaming-capable HTTP transport while the caller simply waits for the final result.

**Do not treat these pairs as synonyms:** sync/async describes the API calling contract, blocking/non-blocking describes thread usage, transport describes the communication channel, and MCP protocol revision describes message structure.

## 3. Three Separate Decisions: Revision, Transport, and Execution API

```mermaid
flowchart LR
    U["User"] --> A["ChatClient / model runtime"]
    A --> T["ToolCallback / MCP adapter"]
    T --> C["MCP Client<br/>sync or async"]
    C <-->|"MCP JSON-RPC<br/>stdio or HTTP"| S["MCP Server<br/>sync or async"]
    S --> B["REST / JDBC / business SDK"]
```

- **Protocol revision:** client and server must agree on lifecycle, request metadata, methods, and capabilities. In MCP versions spanning legacy and modern modes, this is a separate choice.
- **Transport:** `stdio`, Streamable HTTP, or another SDK/starter-supported channel. It governs connection setup/teardown, authentication, network failures, and wire overhead.
- **Execution API:** within each JVM, whether calls are sync or async, whether blocking work is offloaded, and how concurrency is capped.

An MCP Client using `McpSyncClient` can communicate with an MCP Server running async handlers. Nothing requires every process to be synchronous or every process to be asynchronous. Both sides only need to share **the chosen protocol and transport**.

Switching `SYNC` → `ASYNC` is not a protocol revision upgrade; nor does it fix mismatched endpoints or access permissions.

## 4. Synchronous vs. Asynchronous Flows

### 4.1. Synchronous Flow

```mermaid
sequenceDiagram
    participant H as Request handler
    participant C as McpSyncClient
    participant S as MCP Server
    H->>C: callTool(request)
    C->>S: tools/call
    Note over H: Thread waits for result
    S-->>C: result or error
    C-->>H: return result or throw error
```

Advantages: linear stack traces, readable code, easy serialization of dependent steps. Drawback: the caller thread stays occupied while waiting for the tool unless the application explicitly offloads it to another executor.

### 4.2. Asynchronous Flow

```mermaid
sequenceDiagram
    participant H as Reactive handler
    participant C as McpAsyncClient
    participant S as MCP Server
    H->>C: callTool(request)
    C-->>H: Mono result
    H->>C: Runtime subscribes
    C->>S: tools/call
    S-->>C: result or error
    C-->>H: onNext / onError / onComplete
```

A Reactor `Mono` generally executes only when subscribed; creating a `Mono` and discarding it does not send the request. In Spring WebFlux, let the framework subscribe to the publisher. Avoid calling `subscribe()` manually to launch untracked background work detached from the request lifecycle.

Both approaches still require timeouts, schema validation, identity verification, and error handling for MCP Server/backend failures.

## 5. When to Choose Sync vs. Async

| Environment and Load | Initial Approach | Reason |
|---|---|---|
| Small Spring MVC app, single read-only tool | **Sync** | Fewer moving parts, simpler diagnostics |
| Small batch, sequential tool calls where each depends on the prior result | **Sync** or sequential async chain | Little benefit from parallelization |
| Spring WebFlux with many I/O-bound requests | **Async** end to end along waiting paths | Avoids holding the event loop |
| Reading multiple independent resources or order lookups | **Async with concurrency limit** | Can dispatch independent requests concurrently |
| MCP Server calling blocking JDBC/JPA | **Sync**, or async with bounded offloading | The word async does not make JDBC non-blocking |
| MCP Server using truly reactive HTTP/DB drivers | **Async** | Easily leverages non-blocking I/O |
| CPU-heavy tool | CPU worker pool / bounded queue | Async I/O does not fix CPU bottlenecks |
| Write, payment, or refund tool | Whichever meets SLA; requires authorization/idempotency | Correctness and side effects outweigh API labels |

Pick the API based on **SLA, concurrency level, downstream behavior, thread pools, and acceptable complexity**. Async shines brightest in I/O-bound apps, at the cost of extra responsibility for backpressure, error propagation, and security context.

## 6. MCP Java SDK: Reading Sync and Async Contracts

The MCP Java SDK provides common client types:

- `McpSyncClient`: operations return values directly or throw exceptions.
- `McpAsyncClient`: operations return Reactor Publishers such as `Mono`/`Flux` depending on the method.
- Client builders may offer `McpClient.sync(transport)` or `McpClient.async(transport)` in SDK lines that expose this API.

The snippets below **illustrate contracts and usage**, not complete runnable programs: exact imports, builders, lifecycles, transports, and types must match your locked Spring AI BOM and MCP Java SDK.

### 6.1. Synchronous Form

```java
// Illustration for legacy MCP Java SDK; transport must be created first.
McpSyncClient client = McpClient.sync(transport).build();

// For legacy protocol, complete handshake per SDK lifecycle.
client.initialize();

var result = client.callTool(
        new McpSchema.CallToolRequest(
                "get_order_status",
                Map.of("orderId", "DH-42")
        )
);
handle(result); // Runs only after the call returns.
```

Do not force a legacy `initialize()` call onto a modern client if that revision uses a different lifecycle. Let the starter manage client initialization and shutdown when using auto-configuration; avoid creating a brand-new client every time the model requests a tool.

Synchronous calls must specify a **request timeout**. Otherwise, threads blocked on network I/O can grow unbounded with incoming requests.

### 6.2. Asynchronous Form

```java
// Illustration for reactive API, assuming the client is already initialized.
McpAsyncClient client = McpClient.async(transport).build();

Mono<McpSchema.CallToolResult> result = client.callTool(
        new McpSchema.CallToolRequest(
                "get_order_status",
                Map.of("orderId", "DH-42")
        )
);

return result
        .timeout(Duration.ofSeconds(3))
        .map(this::toOrderStatus)
        .onErrorMap(ex -> new OrderLookupException(
                "Unable to retrieve order information", ex
        ));
```

The final chain belongs inside a method returning `Mono<OrderStatus>`; `toOrderStatus` and `OrderLookupException` are application types. Never replace `return result` with `result.block()` if running on a Reactor event loop.

### 6.3. Handling Errors and Results by Type

| Synchronous Side | Asynchronous Side |
|---|---|
| `Result x = client.callTool(req)` | `Mono<Result> x = client.callTool(req)` |
| Exception thrown at call site | Error delivered via `onError` |
| Wrap calls in `try/catch` | Use `onErrorMap`, `onErrorResume`, or subscriber handlers |
| Sequential Java statements | Chain with `flatMap`, `then`, `zip` as appropriate |
| Caller thread waits on request | Publisher can release I/O thread if implementation is non-blocking |

Do not confuse a business error returned by an MCP tool with a transport exception: a tool can return a result flagging an execution error in the MCP schema even when the JSON-RPC exchange succeeded. Handlers must inspect **both tool result error status and transport/protocol errors**.

## 7. Spring AI Starters and Selecting the Execution Type

In Spring AI MCP starter releases supporting execution-type selection, `spring.ai.mcp.client.type` and `spring.ai.mcp.server.type` typically distinguish `SYNC` from `ASYNC`. Verify exact property names and generated bean types against your release's documentation.

Example **sync MCP Client**:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders:
              url: http://localhost:8081
```

Example **switching the client to async** in another configuration profile:

```yaml
spring:
  ai:
    mcp:
      client:
        type: ASYNC
```

Example **async MCP Server**, with a supporting starter and adapter:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp-server
        version: 1.0.0
        type: ASYNC
```

Additional requirements: pick the stdio or web server starter, configure endpoints, protocol revision, and authentication, then verify which beans are actually registered. `type: ASYNC` does not automatically enable `MODERN`, turn a legacy server into a modern one, create tool providers, or convert blocking Java callbacks into non-blocking code.

**Check before changing settings:** resolve dependencies from the Spring AI BOM, check the MCP Java SDK version, inspect the beans/clients/providers created by that version, and verify lifecycle behavior. In particular, never mix a newer SDK's builder API with older Spring AI starter documentation.

## 8. Limits When Combining MCP with `ChatClient`

`ChatClient` coordinates the model, tool schemas, and execution results:

1. The application provides tools to the model.
2. The model proposes a tool call.
3. The runtime uses a `ToolCallback` or adapter to execute it.
4. The result goes back to the model to compose an answer.

Never infer that **async MCP Client ⇒ entire `ChatClient` is async**. A path may use a synchronous callback that invokes `Mono.block()` inside an adapter. `ChatClient.stream()` may stream model tokens while tool callbacks still execute blocking depending on the implementation.

```mermaid
flowchart TD
    A["ChatClient"] --> T["ToolCallback"]
    T --> M{"Is the execution path truly reactive?"}
    M -->|"Yes"| B["McpAsyncClient / Mono"]
    M -->|"Callback needs immediate value"| C["Blocking boundary"]
    C --> D["McpSyncClient or block()"]
    B --> E["Transport / Server"]
    D --> E
```

In Spring AI, `ToolCallbackProvider` and MCP adapters may have distinct sync and async variants by version. Inspect the actual APIs your application uses, how beans are wired, and where tools attach to `ChatClient`. When MCP connects successfully yet the model sees no tools, the bug is usually in **tool discovery/wiring**, not necessarily sync/async mode.

Even when the model emits multiple tool calls in one turn, the runtime does not guarantee parallel execution. If you need guaranteed coordination across independent sources, build an orchestration tool in your application that explicitly invokes multiple services and returns a unified result, while still enforcing limits and permissions per source.

## 9. Coordinating with Spring MVC and Spring WebFlux

### 9.1. Spring MVC and Sync Calls

In the traditional MVC model, a worker thread may wait on `McpSyncClient`. At moderate traffic this is convenient. Still, configure remote call timeouts, cap thread and connection pools, and monitor queued requests.

Spring MVC also supports async programming (such as `DeferredResult` and `CompletableFuture`, depending on APIs). You do not have to rewrite every endpoint to WebFlux just to call an async client.

### 9.2. Spring WebFlux: Never Block the Event Loop

An easy anti-pattern to fall into:

```java
Mono<OrderStatus> getOrderBad(String id) {
    return Mono.fromSupplier(
            () -> blockingGateway.getOrder(id)
    );
    // fromSupplier does not automatically offload the call to another thread.
}
```

When subscribed on the event loop, this blocks the event loop while waiting on the backend. If a blocking API is unavoidable, shift it to an appropriate scheduler:

```java
Mono<OrderStatus> getOrderFromBlockingApi(String id) {
    return Mono.fromCallable(
                    () -> blockingGateway.getOrder(id)
            )
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(3));
}
```

`Schedulers.boundedElastic()` is built for bounded blocking tasks; it does not make the backend non-blocking, and the scheduler itself has thread and queue caps. Under heavy load, dedicated schedulers and bulkheads may be needed. Never write `Mono.just(blockingGateway.getOrder(id))` because the blocking call executes **before** Reactor even receives a publisher.

When a truly reactive gateway exists:

```java
Mono<OrderStatus> getOrderReactive(String id) {
    return asyncGateway.getOrder(id)
            .timeout(Duration.ofSeconds(3))
            .map(this::validateAndMap);
}
```

Verify the whole backend path: a method returning `Mono` can still hide blocking JDBC if poorly implemented. Use tracing or blocking-detection tools to verify rather than trusting method signatures.

## 10. Multiple Concurrent Tools: Concurrency, Ordering, and Backpressure

Suppose 10 independent orders must be looked up. In Reactor, `flatMap` dispatches future work concurrently up to a limit:

```java
Flux<OrderStatus> fetchOrders(List<String> orderIds) {
    return Flux.fromIterable(orderIds)
            .flatMap(
                    id -> asyncGateway.getOrder(id)
                            .timeout(Duration.ofSeconds(3)),
                    4 // At most four in-flight work items.
            );
}
```

`flatMap` can emit items in **completion order**. If input order must be preserved, inspect `flatMapSequential` or `concatMap`; each carries trade-offs in buffering, wait time, and concurrency.

Where limits belong:

| Limit Point | Risk | Safeguard |
|---|---|---|
| Model/tool runtime | Model proposes too many tool calls | Turn caps, call caps, allowlists |
| Client/transport | Too many connections, backed-up requests | In-flight caps, connection pools, timeouts |
| MCP Server | Overloaded process or workers | Semaphores, bounded queues, bulkheads |
| Backend DB/API | Rate limits, DB connection exhaustion | Quotas, sized pools, circuit breakers |
| Results fed to model | Huge responses, data exposure | Pagination, filtering, payload size caps |

Reactor backpressure governs how a subscriber requests items from a publisher per Reactive Streams; it **does not automatically impose quotas on an MCP Server**. Once a request is sent and the server starts work, cancelling a subscription does not guarantee the server immediately halts processing.

With `stdio`, a single MCP Server process can become a bottleneck under concurrent tool calls; with HTTP, pooling and replica counts affect throughput. An async client cannot cure a slow single server or a strictly sequential backend.

## 11. Timeouts, Errors, and Cancellation

### 11.1. Overlapping Deadlines

A request may traverse:

```text
HTTP inbound -> ChatClient/ChatModel -> ToolCallback
             -> MCP Client/transport -> MCP Server -> REST/DB
```

The end-to-end time budget must account for the model plus all tool calls. Do not let the user-facing HTTP request expire while the MCP transport keeps waiting far longer. Set timeouts across transport, tool call, model, and overall request according to SLA.

```java
Mono<OrderStatus> getOrder(String id) {
    return asyncGateway.getOrder(id)
            .timeout(Duration.ofSeconds(3))
            .onErrorMap(
                    TimeoutException.class,
                    ex -> new OrderLookupTimeoutException(
                            "MCP tool timed out", ex
                    )
            );
}
```

`timeout` emits an error signal and cancels the upstream subscription under Reactor semantics; it **does not prove** the MCP Server or database stopped executing. Design assuming the server may still finish after the user navigates away.

### 11.2. Conditional Retries

A read-only tool may be retried on transient network failures using bounded retries with backoff. Never retry unconditionally on authorization errors, validation errors, or protocol mismatches.

```java
return asyncGateway.getOrderReadOnly(id)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100))
                        .filter(this::isTransientError)
        )
        .timeout(Duration.ofSeconds(5));
```

Because `timeout` sits after `retryWhen`, the budget applies across the initial attempt and retries combined. Reordering these operators changes timeout semantics.

**Write tools** such as creating orders, issuing refunds, or sending emails require an idempotency key/operation ID or reliable status reconciliation before allowing automatic retries. When a client times out after the server already wrote successfully, re-invoking can perform the action twice.

### 11.3. Cancellation Does Not Mean Rollback

Some MCP revisions and SDKs support sending cancellation notifications, yet whether cancellation stops work depends on the server, transport, and backend. Never build business rules assuming that closing a browser tab automatically rolls back a backend transaction.

## 12. Security When Work Crosses Threads

In sync code, user context often lives in `ThreadLocal`, `SecurityContextHolder`, or MDC. Once execution crosses Reactor schedulers:

- Subsequent stages may run on a different thread.
- `ThreadLocal` is not automatically propagated per subscription.
- A singleton MCP Client may serve many requests; **never** store per-user access tokens in mutable fields on a singleton.
- Concurrent tools must never read another user's identity, tokens, or data.

Example passing business context explicitly:

```java
record OrderQuery(String orderId, String userId) {}

Mono<OrderStatus> lookup(OrderQuery query) {
    return gateway.getAuthorizedOrder(
            query.orderId(),
            query.userId()
    );
}
```

A `userId` inside a payload is just data, not proof of authentication: the MCP Server and backend must still rely on verified identity, tokens/claims, and per-order access checks. With WebFlux/Spring Security, propagate context via Reactor Context or request-scoped authentication; run concurrent multi-user tests to detect context leaks.

Treat external tool/resource payloads as **untrusted with respect to instructions**, never letting them override policy or expand tool execution privileges in `ChatClient`.

## 13. Sync/Async APIs on the MCP Server Side

The MCP Server exposes tools, resources, and prompts per the protocol. On the Java side, handlers can be sync or async (where supported by the SDK/starter), though overall throughput still depends on the backend.

```java
// Illustrative business interface, not an official MCP SDK signature.
interface OrderService {
    OrderStatus getOrderBlocking(String id, UserPrincipal principal);
    Mono<OrderStatus> getOrderAsync(String id, UserPrincipal principal);
}
```

If an async MCP Server calls `getOrderBlocking` on the event loop, it risks stalling. If a sync MCP Server calls `getOrderAsync(...).block()`, the server still waits for a result. That can be valid on a dedicated worker thread provided timeouts and concurrency caps are enforced.

Business logic updating the same order needs database transactions or optimistic locking; never rely on the transport executing sequentially to protect data integrity. Side-effecting tools must enforce validation and authorization on the server/backend.

## 14. How Transport Affects Performance and Lifecycle

### 14.1. stdio

- The MCP Client typically manages a server process, exchanging messages via stdin/stdout.
- Never write logs, stack traces, or Spring banners to protocol stdout.
- Handle process exits, restarts, stderr draining, timeouts, and OS permissions.
- One process blocked by a synchronous handler can stall subsequent calls even if the client uses async APIs.

### 14.2. HTTP / Streamable HTTP

- Fits when MCP Client and Server run on separate machines or containers.
- Requires TLS, authentication, exact endpoints, connection pooling, and concurrent request limits.
- Async HTTP exploits non-blocking I/O, yet **does not prove** tool business logic is async.
- Legacy Streamable HTTP, legacy stateless behavior, and modern protocols differ across revisions; verify against the exact revision in use.

**A streaming-capable transport** is different from **`McpAsyncClient`**; one is the wire transport mechanism, while the other is the caller's Java API contract.

## 15. Testing Results, Flows, and Limits

| Test Group | Test Case | Passing Signal |
|---|---|---|
| Normal tool | `tools/list` and `tools/call` on an MCP fixture | Schemas and data match |
| Lazy async execution | Build Publisher then subscribe in test | Request starts at expected lifecycle point |
| WebFlux blocking check | Simulate slow sync backend | Event loop is not held by blocking I/O |
| Concurrency | 20 requests through `flatMap(..., 4)` cap | In-flight count never exceeds 4 |
| Ordering | Server responds out of order | Results correlate by ID without cross-wiring |
| Timeout | Server/Mono never responds | Timeout error surfaces within budget |
| Retry | Transient failure on read-only call | Bounded retries occur; 403 is not retried |
| Cancellation | Client cancels subscription | Does not assume remote stopped; logs clear status |
| Side effects | Send two requests with same operation ID | No duplicate side effects when idempotency applies |
| Security | Two accounts invoke concurrently | No leaked tokens or cross-user orders |
| `ChatClient` | Model emits valid tool call | Callback invokes MCP; answer never fabricates data on error |

Example using Reactor Test for timeouts:

```java
@Test
void reportsTimeoutForUnresponsiveTool() {
    Mono<OrderStatus> result = Mono.<OrderStatus>never()
            .timeout(Duration.ofMillis(100));

    StepVerifier.create(result)
            .expectError(TimeoutException.class)
            .verify();
}
```

In real tests, replace `Mono.never()` with a fake MCP gateway that intentionally stalls or a slow server fixture. Also test application error mapping and post-test resource cleanup; avoid calling paid model APIs or production data in default unit/integration suites.

In live systems, measure model, client, transport, server, and downstream latencies separately; track in-flight requests, timeouts, queues, retries, cancellations, and circuit breakers. Never log tokens, sensitive prompts, or customer data.

## 16. Practice Exercise: Coordinating One Async Source and One Blocking Source

**Scenario:** `support-assistant` runs Spring WebFlux. To answer, the app must query an MCP order service (async) and a policy repository backed by blocking JDBC. The two sources are independent and must return a combined summary within SLA.

**Approach that risks blocking the event loop:**

```java
Mono<Summary> buildSummaryBad(String id) {
    return Mono.just(
            summarize(
                    blockingMcpGateway.getOrder(id),
                    jdbcPolicyRepository.getPolicy(id)
            )
    );
}
```

Both blocking calls execute before the `Mono` is even constructed. If the controller runs on Netty's event loop, the system stalls as concurrency rises.

**Controlled coordination approach:**

```java
Mono<Summary> buildSummary(String id) {
    Mono<OrderStatus> order = asyncMcpGateway.getOrder(id)
            .timeout(Duration.ofSeconds(2));

    Mono<Policy> policy = Mono.fromCallable(
                    () -> jdbcPolicyRepository.getPolicy(id)
            )
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(2));

    return Mono.zip(order, policy)
            .map(tuple -> summarize(tuple.getT1(), tuple.getT2()))
            .timeout(Duration.ofSeconds(3));
}
```

`Mono.zip` combines two independent Publishers once both emit results; if either errors, it fails fast rather than guessing missing data. A blocking backend still occupies a thread in `boundedElastic`, so size the pool and cap concurrent calls.

To complete the exercise, add logic to:

1. Use data only from authorized sources; enforce authentication/authorization at the MCP Server and backend.
2. Cap concurrent calls to `buildSummary` and in-flight requests to the repository.
3. If one source fails, report **insufficient information** or return a partial result clearly marking the unverified source.
4. Set an overall request deadline covering the time `ChatClient` spends sending tool results back to the model.
5. Test timeouts, invalid schemas, missing permissions, server network drops, user cancellation, and repeated calls for the same order.

## 17. Common Mistakes

**"Switching the client to ASYNC makes the whole chatbot non-blocking."** Check `ChatClient`, `ToolCallback`/adapters, transport, and the backend too. A single `block()` remains a blocking boundary.

**"WebFlux cannot be blocked."** JDBC, sync SDKs, or `Thread.sleep` on the event loop will block it. Offload blocking tasks or adopt non-blocking drivers.

**"Using Flux automatically limits requests on the server."** Reactive backpressure does not replace quotas, concurrency caps, and rate limits at the MCP Server/backend.

**"A client timeout means the write tool was cancelled."** The remote side may still finish executing. Use idempotency and state reconciliation.

**"A sync client can talk only to a sync server."** Java execution styles on the two sides are independent. MCP compatibility depends on protocol revision, transport, schemas, capabilities, and permissions.

**"Async always lowers latency."** Async mainly reduces thread holding during I/O waits and enables concurrent coordination of independent work. A single backend's latency may stay unchanged.

## 18. Execution Model Selection Checklist

- [ ] I know where the real bottleneck sits: model, network I/O, threads, CPU, DB, or MCP Server.
- [ ] I distinguish sync/async, blocking/non-blocking, transport, and protocol revision.
- [ ] I verified the Spring AI BOM, MCP Java SDK version, and actual registered classes/providers.
- [ ] I checked whether `ChatClient` → callback → MCP Client has any blocking boundaries.
- [ ] WebFlux never runs blocking I/O on the event loop; any offloading uses a bounded scheduler.
- [ ] Per-hop timeouts, overall deadline, in-flight limits, and payload size limits are set.
- [ ] Retries target specific transient errors only; write tools have idempotency where needed.
- [ ] Cancellation, access permissions, and user context propagate safely across threads.
- [ ] Tests cover relevant tools/resources/prompts, invalid schemas, network errors, concurrency, and unauthorized callers.
- [ ] Tracing/metrics distinguish delays in the model, MCP Client, transport, server, and backend.

## Conclusion

In `SPRING_AI_MCP`, **synchronous vs. asynchronous is a decision about how Java code waits for and coordinates work**, independent of MCP transport and protocol. Sync fits short paths, low concurrency, or inherently blocking backends. Async fits high I/O concurrency and minimizing blocked threads, provided every layer from `ChatClient` to the MCP Server is verified in practice. Regardless of style, the system still needs proper access control, resource limits, explicit timeouts, error handling, and idempotency for side-effecting actions.

### Reference Documentation

- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/) — sync/async APIs and lifecycle.
- [Spring AI — MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html) — MCP integration in Spring AI.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html) — client types, transports, and connections.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html) — server modes and exposed capabilities.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — how the runtime invokes tools.
- [Project Reactor Reference](https://projectreactor.io/docs/core/release/reference/) — `Mono`, `Flux`, schedulers, concurrency, and backpressure.
- [Model Context Protocol Specification](https://modelcontextprotocol.io/specification/) — protocol contract and changes across revisions.
