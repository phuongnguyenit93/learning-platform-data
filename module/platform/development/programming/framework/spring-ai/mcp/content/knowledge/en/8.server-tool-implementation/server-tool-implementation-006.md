# Handling Sync and Async Return Types Appropriate for the Server

When implementing tools for **Spring AI MCP** (Spring AI integrating the **Model Context Protocol**), choosing a Java method's return type directly impacts how the MCP Server executes the tool, handles timeouts, and builds **CallToolResult** for the MCP Client. A method returning **StockResult** immediately has a different execution path than one returning **CompletableFuture<StockResult>**, **Mono<StockResult>**, or a **Flux<StockResult>** stream.

This lesson belongs to the **Server-Side Tool Implementation and Registration** chapter. It explains how to distinguish the MCP Server **SYNC/ASYNC** execution model, service/tool return types, how to register matching handlers, and how to propagate valid results from business services through the MCP Client to **ChatClient**. This is essential when building MCP Servers over STDIO or Streamable HTTP, providing tools/resources/prompts under a unified contract, and handling tool-invocation failure scenarios.

**Key takeaway:** The MCP Client receives one result under the **tools/call** contract; whether the backend executes synchronously or asynchronously is a server-side decision. A Java method returning **Mono** or **CompletableFuture** does not automatically make the MCP Server understand, await, and serialize the inner value unless the adapter/SDK in use supports that return type.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **MCP Server SYNC/ASYNC mode**, **Java return type**, **STDIO/HTTP transport**, and **ChatClient streaming**.
2. Design synchronous tools returning clear values or empty-data outcomes while accurately reflecting success/error state.
3. Transform outcomes from **CompletionStage/CompletableFuture** and **Reactor Mono** into lifecycle-correct **CallToolResult** objects.
4. Know when **Flux** fits business data and why Flux does not automatically emit multiple independent `tools/call` results.
5. Classify business errors, exceptions, timeouts, and cancellations; protect side-effecting operations with idempotency.
6. Register Java tools in Spring AI and recognize provider limitations when encountering reactive/future return types.
7. Verify actual Spring AI/MCP Java SDK capabilities, server configuration, and what clients observe on the wire.
8. Build test suites for SYNC/ASYNC, structured data, authorization errors, disconnects, and resource limits.

## 2. Scenario: Two Warehouse Tools with Different Processing Times

Let us build an **inventory-mcp-server** publishing:

- **get_stock(sku, warehouseCode)**: reads stock from a local data source or very short query.
- **estimate_restock(sku, warehouseCode)**: aggregates forecasts from a slow HTTP API or external analytics service.

User question:

> How much SKU-18 is left in warehouse HCM, and if we restock, when will it arrive?

The assistant application has **ChatClient**, an **MCP Client**, and an **MCP Server** containing **InventoryTools**. The model may propose calling both tools. The first tool can be implemented synchronously because the backend responds quickly. The second fits asynchronous execution if waiting on the network while handling many concurrent requests.

Two sample business outputs:

~~~json
{
  "sku": "SKU-18",
  "warehouseCode": "HCM",
  "available": 42,
  "asOf": "2026-11-28T08:30:00Z"
}
~~~

~~~json
{
  "sku": "SKU-18",
  "warehouseCode": "HCM",
  "estimatedDays": 5,
  "confidence": "MEDIUM"
}
~~~

This is mock data for learning. Real paths must authenticate callers, check warehouse permissions, handle failing data sources, and return bounded results. **Using an asynchronous method does not automatically make data or calls authorized.**

## 3. Distinguishing Four Frequently Confused Dimensions

| Dimension | Question It Answers | Example |
|---|---|---|
| **MCP transport** | Over what channel do messages travel between client and server? | STDIO, Streamable HTTP, or legacy compatible transports. |
| **MCP Server execution model** | How does the server SDK coordinate handlers and results? | SYNC or ASYNC/reactive, depending on starter and API. |
| **Java return type** | In what form does the Java method deliver its result to its caller? | StockResult, String, Mono<StockResult>, CompletionStage<StockResult>. |
| **MCP protocol output** | What does the MCP Client receive from tools/call? | JSON-RPC response containing CallToolResult or a contract-compliant error. |

One crucial example: an MCP Server running over **Streamable HTTP** can still execute a tool using a synchronous Java method. An MCP Server over **STDIO** can have async adapters if supported by the SDK. Transport choice does not prove which method return types are accepted.

Similarly, **streaming LLM answers through ChatClient** differs from an MCP tool returning **Flux**. LLM streaming serves conversational UI; Flux in Java is a publisher type emitting zero or more items. MCP `tools/call` typically expects **one logical result per request**; delivering progress or multiple messages requires protocol mechanisms supported by both client and server.

### 3.1. Execution Path to the User

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Spring AI ChatClient
    participant L as LLM
    participant T as ToolCallback / MCP Client
    participant S as MCP Server
    participant B as Business Service
    U->>C: Ask stock and forecast
    C->>L: Prompt + tool definitions
    L-->>C: tool_call estimate_restock(...)
    C->>T: Execute callback
    T->>S: MCP tools/call
    S->>B: Start business task
    Note over S,B: SYNC: return directly or ASYNC: complete later
    B-->>S: Success value or error
    S-->>T: CallToolResult over JSON-RPC
    T-->>C: Tool result
    C->>L: Feed result into next model turn
    L-->>C: Answer for user
    C-->>U: Synthesized text
~~~

**SYNC/ASYNC changes how waiting happens in the middle**; it does not alter requirements for input validation, user authentication, action authorization, or MCP contract structure.

## 4. Common Java Method Return Types

| Return Type | Nature | Sensible Usage | What to Verify with MCP Server |
|---|---|---|---|
| **String** | Synchronous textual value. | Tool returns brief description; no field extraction needed by app. | Converts cleanly to text content without sensitive data. |
| **record/POJO/Map** | Synchronous structured value. | Tool returns business DTO. | SDK serializes to content/structuredContent as expected; accurate schema. |
| **List/array** | Synchronous multi-item value. | Small lists, explicit pagination. | JSON/structured output stays within size limits. |
| **void/Void** | No explicit business payload. | Side-effect-only actions still needing confirmation contract. | Determine how SDK represents success; avoid confusion with error/null. |
| **Optional<T>** | Value that may be absent. | Internal service representing search results. | Convert into status DTO or tool error before publishing. |
| **CompletableFuture<T> / CompletionStage<T>** | Value completing in the future. | Integrating async APIs, composing multiple tasks. | Does provider/handler await completion or just serialize the Future object? |
| **Mono<T>** | Reactor publisher emitting 0 or 1 item. | Reactive handler or ASYNC adapter. | Does server subscribe/await properly and map terminal signals? |
| **Flux<T>** | Reactor publisher emitting 0 to many items. | Internal streaming/multi-record reads or bounded page collection. | Never assume each `onNext` becomes a CallToolResult; needs adapter/protocol support. |

**Method return types are not a wire-format guarantee.** In Spring AI, reflection-based providers may use JSON conversion to turn a return value into text. In another SDK, handlers may need to return **CallToolResult** directly. Therefore, after registering a tool, always inspect **tools/list** and run **tools/call** to see what clients actually receive.

### 4.1. Synchronous Does Not Always Mean Fast

A method directly returning **StockResult** might wait 60 seconds on an API, pinning a worker thread and exhausting the pool. Conversely, a method returning **Mono<StockResult>** can still harbor a blocking JDBC query. Real evaluation must examine **I/O behavior, timeouts, thread pools, and how the SDK invokes handlers**, not merely the return type name.

## 5. Synchronous Tools: Returning Clear DTOs and Mapped Errors

A simple warehouse read tool can use a Java record for data:

~~~java
// Publicly exposed DTO; do not use an entity containing secret fields.
public record StockResult(
    String sku,
    String warehouseCode,
    int available,
    String asOf
) {}
~~~

The business service processes directly and checks permissions:

~~~java
@Service
public class InventoryService {
    private final InventoryRepository repository;
    private final StockAccessPolicy accessPolicy;

    public InventoryService(
        InventoryRepository repository,
        StockAccessPolicy accessPolicy
    ) {
        this.repository = repository;
        this.accessPolicy = accessPolicy;
    }

    public StockResult getStock(
        String sku, String warehouseCode, AuthenticatedCaller caller
    ) {
        accessPolicy.requireRead(caller, warehouseCode);

        InventorySnapshot snapshot =
            repository.findCurrent(sku, warehouseCode)
                .orElseThrow(() -> new StockNotFoundException(sku));

        if (snapshot.available() < 0) {
            throw new InvalidStockStateException("Negative quantity");
        }

        return new StockResult(
            sku, warehouseCode,
            snapshot.available(),
            snapshot.asOf().toString()
        );
    }
}
~~~

`InventoryRepository`, `StockAccessPolicy`, `AuthenticatedCaller`, and custom exceptions are domain abstractions to be implemented in the project; this snippet focuses on the tool contract rather than a standalone compilable Java program.

A Spring AI tool can be declared as:

~~~java
@Component
public class InventoryTools {
    private final InventoryService service;
    private final CurrentCallerProvider callerProvider;

    public InventoryTools(
        InventoryService service, CurrentCallerProvider callerProvider
    ) {
        this.service = service;
        this.callerProvider = callerProvider;
    }

    @Tool(
        name = "get_stock",
        description = "Look up inventory stock of SKU at a permitted warehouse"
    )
    public StockResult getStock(
        @ToolParam(description = "SKU code") String sku,
        @ToolParam(description = "Warehouse code") String warehouseCode
    ) {
        return service.getStock(
            sku, warehouseCode,
            callerProvider.requireAuthenticated()
        );
    }
}
~~~

In annotation-driven Spring AI setups, **@Tool** and **@ToolParam** supply descriptions/inputs for the callback. A common registration setup:

~~~java
@Configuration
public class ToolRegistration {
    @Bean
    ToolCallbackProvider inventoryToolCallbacks(InventoryTools tools) {
        return MethodToolCallbackProvider.builder()
            .toolObjects(tools)
            .build();
    }
}
~~~

**Important:** the callback above handles a method **returning a synchronous DTO**. This provider works with a compatible MCP Server starter when it supports exporting Spring AI ToolCallbacks. How the DTO becomes **CallToolResult**, whether `structuredContent` or `outputSchema` is emitted, and exact package/import names depend on your Spring AI/MCP Java SDK version. Do not assume a returned record is always published under `structuredContent` solely from declaring `@Tool`.

### 5.1. Synchronous Error Path

When an SKU does not exist, **StockNotFoundException** is a different business outcome than **available = 0**:

- **0** means the SKU exists and available stock is zero.
- **Not found** means no SKU exists within the permitted lookup scope.
- **Unauthorized** means the caller cannot view the information.

At the MCP boundary, the adapter must decide how exceptions map to **error tool results** or appropriate SDK errors. Never let arbitrary exceptions leak stack traces, SQL, or tokens via content. Illustrative tool error result:

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Unable to look up SKU within permitted scope"
      }
    ],
    "isError": true
  }
}
~~~

**isError: true** indicates the tool call executed but failed per tool contract. JSON-RPC errors and transport errors can be represented differently; never force every failure into a success DTO.

## 6. SYNC and ASYNC Server Modes in Spring AI/MCP SDK

Many Spring AI MCP Server integration releases distinguish **SYNC** and **ASYNC** in configuration or server instantiation type. At the MCP Java SDK layer, there are corresponding APIs like **McpSyncServer** and **McpAsyncServer**; depending on version, builders, feature lists, and registration handlers have different signatures.

| Aspect | SYNC | ASYNC |
|---|---|---|
| **Orchestration style** | Handler finishes before synchronous call returns. | Handler may return a publisher/future tracked by the server until completion. |
| **Best suited for** | Short, synchronous work, properly bounded blocking logic. | Non-blocking I/O, multi-request orchestration, or high concurrency. |
| **Typical Java tool** | DTO/String value or synchronous callback. | Handler returning Mono<CallToolResult> or matching SDK async abstraction. |
| **Primary risks** | Thread blocking, timeouts, worker pool exhaustion. | Improper subscription, unmapped errors, overload, cancellation, lost context. |
| **What does not change automatically** | MCP tools/call, authentication, permissions, schema, transport. | MCP tools/call, authentication, permissions, schema, transport. |

**Do not equate an ASYNC server with a `@Tool` method returning Mono.** They are two separate layers. Some provider versions simply invoke methods via reflection and turn the return value directly into a string; if a method returns Mono/CompletableFuture and the adapter does not unwrap it properly, clients may receive a stringified publisher/future or a serialization error. Setting **type: ASYNC** also does not automatically add unwrapping logic for arbitrary tool return types.

### 6.1. Reference Configuration

Some Spring AI MCP Server starters support server mode settings like:

~~~yaml
spring:
  ai:
    mcp:
      server:
        name: inventory-mcp
        version: 1.0.0
        type: SYNC
~~~

In another variant, deployment may use:

~~~yaml
spring:
  ai:
    mcp:
      server:
        name: inventory-mcp
        version: 1.0.0
        type: ASYNC
~~~

These are **configuration orientation examples**, not a guarantee that flipping `type` alone switches the entire app to non-blocking processing. You must verify **WebMVC/WebFlux or STDIO starter**, **Spring AI version**, **MCP Java SDK**, callback/handler model, and compatible transport constraints. Properties and defaults may vary by version. On older setups, you may need programmatic server registration rather than starter configuration.

### 6.2. Do Not Choose Based on "Async Is Always Better"

If the backend uses blocking JDBC, wrapping the outer handler in Mono while still calling JDBC on the event loop can make things worse. If business logic merely returns an in-memory DTO with low latency, SYNC is simpler, easier to trace, and appropriate. If thousands of async I/O operations wait on HTTP, ASYNC can reduce occupied workers, provided timeouts, concurrency limits, and resource controls are in place.

## 7. CompletionStage and CompletableFuture: Results Arriving Later

**CompletionStage<T>** represents a computation completing in the future. **CompletableFuture<T>** is a common implementation, often returned by async HTTP clients or tasks scheduled on an executor.

Service example:

~~~java
public CompletionStage<RestockEstimate> estimateRestockAsync(
    String sku, String warehouseCode, AuthenticatedCaller caller
) {
    accessPolicy.requireRead(caller, warehouseCode);

    return asyncForecastGateway
        .getEstimate(sku, warehouseCode)
        .thenApply(dto -> new RestockEstimate(
            sku, warehouseCode, dto.estimatedDays(), dto.confidence()
        ));
}
~~~

Do not register a method returning **CompletionStage<RestockEstimate>** directly as a Spring AI `@Tool` without confirming the provider **awaits/unwraps** it properly. Use an adapter matching the server type:

~~~text
Business service:
    CompletionStage<RestockEstimate>

Async MCP handler adapter:
    CompletionStage<RestockEstimate>
        → await completion asynchronously
        → validate data and permissions
        → build CallToolResult
        → complete tools/call response

Client:
    receives 1 CallToolResult or error for the request
~~~

If the MCP SDK uses **Reactor Mono** as the handler return type, you can bridge the future to Mono:

~~~java
// Snippet illustrating type conversion in Reactor.
Mono<RestockEstimate> mono =
    Mono.fromCompletionStage(() ->
        service.estimateRestockAsync(sku, warehouseCode, caller)
    );
~~~

This only creates a publisher used **inside the adapter**. To finish the job, the adapter must return that publisher to the SDK handler API and map **RestockEstimate → CallToolResult**. Wrapping a Future in Mono does not register an MCP tool by itself.

### 7.1. Choosing a Sensible Execution Source

Do not spawn unbounded **CompletableFuture.supplyAsync** tasks on the common pool for every slow request while ignoring resource limits. Use a dedicated executor or async HTTP client, bound task counts, enforce timeouts, and define overload rejection policies. For network-bound workloads, a true async client saves threads compared to offloading blocking calls onto another pool.

## 8. Reactor Mono: Representing a Single Asynchronous Result

In reactive architectures, **Mono<T>** emits at most one success value, completes empty, or emits an error signal. Thus it naturally aligns with a business call having **one final outcome**.

Service example using a reactive repository/HTTP client:

~~~java
public Mono<RestockEstimate> estimateRestockReactive(
    String sku, String warehouseCode, AuthenticatedCaller caller
) {
    return accessPolicy.requireReadReactive(caller, warehouseCode)
        .then(forecastWebClient.getEstimate(sku, warehouseCode))
        .map(dto -> new RestockEstimate(
            sku, warehouseCode, dto.estimatedDays(), dto.confidence()
        ))
        .switchIfEmpty(Mono.error(
            new ForecastUnavailableException("No forecast data available")
        ));
}
~~~

The snippet above is an illustrative service layer; **requireReadReactive**, **getEstimate**, and exceptions are project-defined APIs. Values wrapped by Mono are only evaluated when properly subscribed to within the pipeline.

### 8.1. Building CallToolResult from Mono

The MCP Server must convert domain values into MCP result structures. **resultMapper**, **exceptionMapper**, and **schemaValidator** below are illustrative abstractions:

~~~java
// Pseudocode for MCP Server async handler.
// Type names/server API registration must match the exact MCP Java SDK.
Mono<CallToolResult> executeEstimate(
    EstimateArgs args, AuthenticatedCaller caller
) {
    return estimateService
        .estimateRestockReactive(
            args.sku(), args.warehouseCode(), caller
        )
        .timeout(Duration.ofSeconds(4))
        .map(dto -> {
            schemaValidator.requireValid(dto);
            return resultMapper.toSuccessfulCallToolResult(dto);
        })
        .onErrorResume(error ->
            Mono.just(exceptionMapper.toSafeToolError(error))
        );
}
~~~

Exact behavior depends on the SDK version contract: async handlers usually must return an abstraction like **Mono<CallToolResult>** so the SDK keeps the request open and writes the result to JSON-RPC. **Never call `subscribe()` manually inside a handler and return early**: doing so lets the SDK treat the call as done while work runs detached without producing a proper response.

### 8.2. Mono.empty() Is Not a Default Success Result

If the service returns **Mono.empty()**, the handler must decide its business meaning:

- If no data exists, convert to a **tool error** or domain outcome such as **found: false**, per contract.
- If a side-effecting operation succeeded without a payload, return a **CallToolResult** confirming the action and reference ID.
- Never let the pipeline complete empty when the SDK awaits a **CallToolResult**, unless the SDK API explicitly defines handling for empty completion.

A conversion pattern:

~~~java
return estimateService.estimateRestockReactive(sku, warehouseCode, caller)
    .map(resultMapper::toSuccessfulCallToolResult)
    .switchIfEmpty(Mono.just(
        resultMapper.toSafeNotFoundToolResult()
    ));
~~~

Without distinguishing **empty**, **null**, **not found**, and **error**, ChatClient might wrongly infer that the forecast is 0 days.

### 8.3. Do Not Block the Event Loop to Extract a Result

Avoid:

~~~java
// Wrong inside a reactive request handler if running on the event-loop.
RestockEstimate estimate =
    estimateService.estimateRestockReactive(sku, warehouseCode, caller)
        .block();
return resultMapper.toSuccessfulCallToolResult(estimate);
~~~

**block()** ties up the thread until the publisher finishes; on a non-blocking event loop, this can throw errors or severely degrade concurrency. The proper approach is **returning the pipeline** to an async adapter built to handle it.

If calling a blocking API inside a reactive pipeline is unavoidable, offload it to an appropriate scheduler/pool and bound load:

~~~java
// Simply a bridging strategy for a blocking API.
Mono<StockResult> stockMono =
    Mono.fromCallable(() -> blockingInventoryService.getStock(
        sku, warehouseCode, caller
    )).subscribeOn(Schedulers.boundedElastic());
~~~

This **does not turn a blocking backend into non-blocking**; it only moves the operation onto a thread pool managed for blocking work. Tune pool sizes, concurrency limits, and eventually replace with a reactive driver/client if gains justify it.

## 9. Reactor Flux: Multiple Business Items Do Not Mean Multiple Tool Results

**Flux<T>** emits multiple items. For example, finding all low-stock SKUs:

~~~java
Flux<LowStockItem> findLowStock(String warehouseCode) {
    return repository.findLowStockReactive(warehouseCode);
}
~~~

If you register this method as an MCP tool expecting each **onNext** to become an independent **tools/call response**, you are conflating the protocol with the reactive type.

One `tools/call` invocation has one **request ID** and typically expects **one terminal result**. Intentional options include:

1. **Bounded collection** of items, then creating **one CallToolResult** holding the list.
2. **Cursor-based pagination**, returning one page per call so the host can request the next page.
3. **Dedicated progress/notification mechanisms** if supported by protocol/SDK and progress updates are needed, without treating each notification as a tool result.
4. **Resources or a separate streaming API** when the product genuinely needs to deliver millions of records over long streams.

Example collecting at most 100 items:

~~~java
Mono<LowStockPage> page =
    repository.findLowStockReactive(warehouseCode)
        .take(101)
        .collectList()
        .map(items -> {
            boolean hasMore = items.size() > 100;
            List<LowStockItem> firstPage =
                items.subList(0, Math.min(100, items.size()));
            return new LowStockPage(firstPage, hasMore);
        });
~~~

This is a simple size-bounding example; large datasets should paginate at the repository rather than fetching many records and slicing in memory. Afterward, the adapter must still convert **LowStockPage** into **one CallToolResult**.

### 9.1. Flux Has Backpressure, Yet Real Payload Bounds Are Still Needed

Reactive streams backpressure coordinates speed between producers and supporting consumers. However, **collectList()** still buffers items in memory until completion. A multi-million-item Flux can cause out-of-memory errors if unbounded or unpaginated.

For MCP tools, enforce **maxItems**, **maxBytes**, **deadlines**, **pagination cursors**, and per-turn tool-call limits on the host. Avoid dumping megabytes of raw data into ChatClient's context.

## 10. Registering Handlers Matching the MCP Server Type

Distinguish two implementation paths.

### 10.1. Path A — Spring AI `@Tool` with Synchronous Callbacks

Use when tool methods return values immediately and the starter/SDK supports exporting Spring AI **ToolCallbackProvider** as MCP tools:

~~~text
@Tool Java method → MethodToolCallbackProvider
                  → MCP Server tool registration
                  → tools/list
                  → tools/call
                  → DTO or text result
~~~

Return types are typically valid DTOs/Strings/Maps. **Registering a bean is not proof the tool is published:** verify actual **initialize capabilities**, **tools/list**, and **tools/call**.

### 10.2. Path B — ASYNC MCP Handler via SDK APIs

Use when the server must handle **Mono/CompletionStage** natively via the MCP Java SDK async mechanism:

~~~text
MCP Async Tool Specification (version-matching API)
      ↓
Handler: arguments → Mono<CallToolResult>
      ↓
Async MCP Server
      ↓
tools/call → one JSON-RPC result or error
~~~

Pseudocode:

~~~java
// PSEUDOCODE: registerAsyncTool, AsyncToolSpec, and View types
// only illustrate the idea, not a guaranteed compilable API.
AsyncToolSpec spec = new AsyncToolSpec(
    toolName,
    inputJsonSchema,
    (exchange, arguments) ->
        estimateService
            .estimateRestockReactive(
                arguments.sku(),
                arguments.warehouseCode(),
                trustedCallerFromExchange(exchange)
            )
            .map(resultMapper::toSuccessfulCallToolResult)
            .onErrorResume(error ->
                Mono.just(exceptionMapper.toSafeToolError(error))
            )
);

asyncMcpServer.registerAsyncTool(spec);
~~~

Class names, registration methods, how **exchange** is extracted, and how **CallToolResult** is built must come from the **MCP Java SDK matching your project's Spring AI version**. Some SDKs provide APIs like **McpServerFeatures.AsyncToolSpecification** or equivalent abstractions; never guess exact APIs from the snippet above.

**Selection rule:** if the framework has an adapter supporting async return types, use it; otherwise, implement the SDK handler with its exact signature or keep callbacks synchronous with controlled thread/timeout limits. Never register a Mono/CompletableFuture like an ordinary DTO hoping the serializer extracts the final value.

### 10.3. Verifying Actual Capabilities Before Changing Code

| Question | How to Verify |
|---|---|
| Is MCP Server running **SYNC** or **ASYNC**? | Check starter config and the actual server bean/type initialized. |
| Are `@Tool` methods returning Mono unwrapped? | Call tool with deterministic output and inspect actual JSON-RPC response. |
| Does the provider generate proper inputSchema? | Call **tools/list** after initialize. |
| What async handler signature does SDK support? | Check API and docs for your project's exact dependency version. |
| Do DTO-returning tools emit structuredContent/outputSchema? | Inspect **tools/list** and **tools/call** on the wire; never guess from Java records. |
| How do service errors get mapped? | Run negative tests; inspect **isError**, JSON-RPC error, HTTP status/STDIO exceptions. |
| Does security context reach async callbacks? | Test with real identities and actual scheduler/transport boundaries. |

## 11. Never Return Objects Representing an In-Progress Computation

An implementation bug can look like:

~~~java
@Tool(name = "estimate_restock")
public CompletableFuture<RestockEstimate> estimate(String sku) {
    return forecastClient.estimateAsync(sku);
}
~~~

If your callback provider version **does not** unwrap Futures, the tool may emit meaningless structures like a CompletableFuture object, incomplete state, or serialization exceptions. That is **not** a forecast result.

With **Mono**, a similar failure occurs when serializing the publisher/class name instead of **RestockEstimate**. Verify the response contains actual business content:

~~~json
{
  "sku": "SKU-18",
  "warehouseCode": "HCM",
  "estimatedDays": 5,
  "confidence": "MEDIUM"
}
~~~

Never accept strings like **MonoFlatMap**, **CompletableFuture[Not completed]**, or Java class names as valid tool results. If a tool is intended merely to start a long-running job, return a meaningful **jobId/status** DTO paired with a status-polling tool, rather than passing a Java Future across the MCP boundary.

## 12. Timeouts, Cancellation, and Concurrency Limits

Async does not eliminate the need for time limits. A task waiting forever still retains resources, request contexts, or subscribers, even without occupying a blocking thread.

### 12.1. Three Deadline Layers

~~~mermaid
flowchart TD
    A["ChatClient / Host: tool-call budget"] --> B["MCP Client: request timeout"]
    B --> C["MCP Server: handler deadline"]
    C --> D["Business Service: backend deadline"]
    D --> E["External API / Database"]
~~~

Each layer needs an explicit **maximum duration** per policy. A host timeout before the server finishes does not mean the backend cancelled its work. In Spring AI/MCP Server, determine how timeouts propagate/map and whether downstream APIs support cancellation.

Example:

~~~java
Mono<CallToolResult> result =
    estimateService.estimateRestockReactive(sku, warehouseCode, caller)
        .timeout(Duration.ofSeconds(4))
        .map(resultMapper::toSuccessfulCallToolResult)
        .onErrorResume(TimeoutException.class, error ->
            Mono.just(resultMapper.toSafeTimeoutToolError())
        );
~~~

The snippet illustrates a handler deadline; actual exceptions and mapping depend on the pipeline. Never erase timeout signals from monitoring or replace them with a fake business value like **estimatedDays = 0**.

### 12.2. Cancellation Is Not Rollback

If a client cancels a request or disconnects:

- A reactive publisher may receive cancellation, but not every backend halts work already underway.
- A **CompletableFuture.cancel** does not guarantee a database transaction rolled back.
- An outbound HTTP request may already have reached an external service before the host stopped waiting.
- Write tools require **idempotency keys**, transactions, and auditing; never rely on cancellation to guarantee "nothing happened."

For example, **reserve_stock** succeeds on the service, yet the HTTP response is lost. Client retries can deduct inventory twice if the service lacks deduplication. Place idempotency in the business layer rather than relying on JSON-RPC **id**, which primarily correlates requests and responses.

### 12.3. Concurrency Limits and Backpressure

For slow tools, the application should enforce:

- **Semaphores/concurrency limits** on active calls.
- **Timeouts** and bounded queue sizes.
- **Rate limits** per user, tenant, or data source.
- **Circuit breakers** when backends become unavailable.
- **Payload limits** on arguments, returned data, and tool calls per ChatClient turn.
- **Metrics** for started, succeeded, timed-out, cancelled, and failed tasks.

An ASYNC Server can accept many requests, yet without bounds it can still overwhelm databases or fire thousands of concurrent API calls.

## 13. Errors: Separate Business Outcomes from Technical Failures

| Scenario | Classification | Appropriate Handling |
|---|---|---|
| SKU does not exist | Business outcome | Return tool error or well-defined status DTO; never return stock 0. |
| Caller lacks permission | Authorization | Deny and conceal details of unauthorized data. |
| Mono.empty() due to not found | Empty outcome needing interpretation | Map to contract not-found/empty result; never end ambiguously empty. |
| Mono.error / Future completed exceptionally | Handler/service error | Map to safe tool error; keep internal trace. |
| DTO serialization failure or outputSchema mismatch | Contract violation | Never emit fake success; log and alert per policy. |
| MCP Client/transport timeout | Communication or slow-processing error | Distinguish operations that may have executed; bounded retry only if safe. |
| SDK does not support async return type | Integration error | Choose matching adapter or change handler model. |
| Flux too large when collecting | Resource overload | Paginate/limit item count, payload size, and deadline. |
| Lost principal across scheduler switch | Security context bug | Propagate verified identity properly; never trust LLM arguments. |
| Tool finishes cleanly with no payload | Unclear contract | Return explicit confirmation, ID, or defined status. |

### 13.1. Three MCP Error Layers

**Tool error:** a valid **CallToolResult** with **isError: true** and a controlled message when the tool encounters a business error or policy-mapped execution error.

**JSON-RPC error:** reflects method, message, or protocol-processing issues. Never conflate with business tool errors in the same structure.

**Transport error:** STDIO EOF, HTTP 401/403/404/5xx, timeouts, or network failures. Some failures occur before any handler runs.

On the host, ChatClient must never fabricate "Forecast is 5 days" when the MCP Client has not received a confirmed result. A safe response is: "Restock forecast is currently unavailable; please try again later."

### 13.2. Be Careful with onErrorResume

A handler chain like:

~~~java
.onErrorResume(error ->
    Mono.just(resultMapper.toSafeToolError(error))
)
~~~

can be handy for turning business exceptions into tool errors. However, **never blindly swallow every system error**, turning authentication failures, serialization bugs, or protocol failures into a generic message without recording the error type and trace ID. Classify by exception type/handler at the proper boundaries.

## 14. Security Across Async Boundaries

In SYNC mode, some apps pull principals from request-scoped context or thread-bound **SecurityContextHolder**. When hopping across schedulers, futures, or reactive pipelines, **threads can change**. If security relies on an unpropagated thread-local, permissions can disappear, pick up the wrong identity, or fall back to an overly broad default account.

A clean design:

~~~text
HTTP/MCP boundary:
    authenticate request
    → construct trusted AuthenticatedCaller
    → attach caller to handler's internal context/arguments
    → async service checks permissions against this caller
    → return only DTOs within permitted scope
~~~

On reactive stacks, use **Reactor Context / reactive security context** rather than ordinary thread-locals. With CompletionStage, pass the verified principal via service parameters or a verified context propagation mechanism. Avoid storing user principals in mutable singleton fields.

More importantly, **never read userId/tenantId/role from model-generated JSON arguments** as proof of authority. A tool may take `warehouseCode` to identify a business target; the service must still verify the caller's permissions for that warehouse.

Tool outputs, even when schema-valid, may contain text entered by other users. They remain **untrusted data at the instruction level**; never promote them to system prompts or let them invoke privileged tools automatically.

## 15. Practical Testing for Both Return Types

Choose tests with deterministic inputs and outputs to isolate server bugs from model tool-selection behavior.

### 15.1. Test Matrix

| ID | Setup | Expectation |
|---|---|---|
| **R01** | Sync `@Tool` returning StockResult. | `tools/list` shows get_stock, `tools/call` returns valid data; no internal Java object leaked. |
| **R02** | Sync service throws StockNotFoundException. | Safe tool error; does not return available = 0. |
| **R03** | Async handler returns Mono with RestockEstimate. | Client receives **one** CallToolResult after pipeline completion. |
| **R04** | Future completes successfully. | Adapter unwraps final value; does not serialize Future object. |
| **R05** | Future completes exceptionally. | Exception mapped with internal trace; request does not hang. |
| **R06** | Mono.empty(). | Adapter returns empty/not-found per defined contract. |
| **R07** | Mono.error(TimeoutException). | Timeout classified properly; host does not guess outcome. |
| **R08** | Reactive pipeline calls blocking JDBC on event loop. | Load/config test detects blocking; moved to appropriate pool or reactive driver. |
| **R09** | Flux with 101 items, max page 100. | Output capped at 100 and includes hasMore/cursor per contract. |
| **R10** | Write tool times out and is retried. | Idempotency prevents duplicate transactions. |
| **R11** | User A queries warehouse restricted to user B. | Blocked at server/service in both SYNC and ASYNC. |
| **R12** | Request context crosses scheduler boundary. | Caller identity stays intact; no cross-request context leak. |
| **R13** | Client disconnects while tool runs. | Server handles cancellation/timeout cleanly; never assumes automatic rollback. |
| **R14** | Provider lacks Mono/CompletableFuture support. | Contract test catches non-DTO output; switch adapter or server mode. |
| **R15** | DTO gains a sensitive field. | Data blocked/filtered before reaching CallToolResult. |
| **R16** | ASYNC server runs over STDIO or Streamable HTTP per SDK support. | Initialize/tools/list/tools/call work over configured transport without transport-name assumptions. |

### 15.2. Unit Testing the Business Layer

Test **InventoryService** with in-stock, out-of-stock, non-existent SKUs, and invalid inputs. For ForecastGateway, mock **normal completion**, **empty completion**, **exceptions**, and **timeouts**. In reactive pipelines, use appropriate reactive test tools like StepVerifier if Reactor Test is in the project; for CompletionStage, assert completion/exception directly and avoid long sleeps.

Unit tests confirm logic correctness, but cannot verify how the MCP SDK serializes and publishes tools.

### 15.3. Integration Testing via MCP Client

Start the server in the chosen mode; use a compatible MCP Client to:

1. Perform **initialize**, confirming protocol version and **tools** capability.
2. Call **tools/list**, verifying tool names and schemas.
3. Call **tools/call** for `get_stock` and `estimate_restock`.
4. Verify actual CallToolResult contents, including **content**, **structuredContent** if supported by server, and **isError**.
5. Send invalid inputs or trigger backend failures, verifying exception mapping and timeouts.
6. Disconnect and re-initialize; never reuse stale callbacks/sessions if invalid.

The most important test for async is verifying **one accurate final value returns**, rather than a future/publisher object or premature completion.

### 15.4. End-to-End with ChatClient

Use a mock model with deterministic tool calls to test the path:

~~~text
ChatClient → MCP ToolCallback → MCP Client
           → MCP Server → Inventory/Forecast service
           → CallToolResult → ChatClient → model response
~~~

Then test with a real model. Because models can choose whether to call a tool depending on prompts, **never use model behavior as sole proof of MCP Server return-type compatibility**.

### 15.5. Signals to Watch in Logs and Metrics

Capture: correlation ID, tool name, handler type, start/end timestamps, backend latency, active request count, timeouts, cancellations, mapping errors, `isError` status, and result size. Mask tokens, private content, and sensitive tool values before logging. With STDIO, diagnostic logs must go to **stderr**, never mixed into protocol **stdout**.

## 16. Hands-On Exercise: Building Variants of get_stock and estimate_restock

Build an MCP Server with a synchronous **get_stock** tool and an asynchronous **estimate_restock** tool. Use consistent DTOs, contracts, and authorization rules across matching variants; choose server/starter configuration compatible with your actual Spring AI release.

### 16.1. Tasks to Complete

1. Implement **get_stock** returning `StockResult` directly and handling missing SKUs with a classified error.
2. Implement **estimate_restock** at the service layer returning **CompletionStage<RestockEstimate>** or **Mono<RestockEstimate>** using a real async client or fake gateway with deterministic completion.
3. Decide whether a **SYNC callback** or **ASYNC MCP handler** will invoke the service. If the SDK does not automatically unwrap Future/Mono, write an adapter using supported APIs.
4. Configure timeouts, concurrency limits, and business error mapping.
5. Return forecast data as a complete **CallToolResult**, reporting 5 days only when confirmed by the backend.
6. Call directly via an MCP Client to verify real output, including timeout and unauthorized errors.
7. Test sequentially over STDIO or Streamable HTTP in supporting environments without altering tool semantics across transports.
8. Attach tool callbacks to `ChatClient` and verify users never receive fabricated results when forecasting fails.

### 16.2. Decision Table

~~~text
Scenario                                          | Sound Design
--------------------------------------------------+-------------------------------------
Service returns DTO immediately, short I/O        | SYNC tool returning clear DTO
Service already returns CompletionStage           | Async handler/adapter awaits completion
Reactive HTTP client returns Mono                 | Async handler returns SDK-supported pipeline
Service returns Flux with very many items         | Paginate/bounded collect before CallToolResult
Tool only writes data, no payload                 | Explicit confirmation/action ID and status DTO
Mono completes empty                              | Convert to explicit not-found/empty contract
SDK does not unwrap Mono from @Tool               | SDK async adapter or change method return type
Backend slow/unresponsive                         | Timeout and classified tool error
Write operation retried after disconnect          | Idempotency/transactions in service
~~~

### 16.3. Self-Check Questions

**Q1.** Server is configured ASYNC, yet `@Tool` method returns `CompletableFuture`. Will clients definitely receive the value inside the Future?

**Hint:** no. Check whether the adapter/provider supports unwrapping; inspect `tools/call` on the wire. Server mode and Java method return type are two separate layers.

**Q2.** Does returning `Flux<StockResult>` from a tool make the MCP Client receive each SKU as an independent response?

**Hint:** not automatically. You need bounded collection, pagination, or notification/streaming mechanisms supported by both SDK and protocol.

**Q3.** Why should `Mono.empty()` not default to stock quantity 0?

**Hint:** `Mono.empty()` only indicates the publisher emitted no value; the business cause could be not found, filtered out, or missing data. Convert it to an explicit result or error.

**Q4.** Does wrapping JDBC calls in `Mono.fromCallable` make JDBC non-blocking?

**Hint:** no. It merely wraps and schedules a blocking call; place it on an appropriate scheduler/pool, bound concurrency, and consider a reactive driver if needed.

**Q5.** If a client times out calling `reserve_stock`, can it safely retry immediately because the server is ASYNC?

**Hint:** no. Async does not prove the work failed to finish. Check transaction status or use an idempotency key to prevent duplicates.

## 17. Takeaways for Server-Side Tool Implementation

1. **Choose return types based on backend nature** and concurrency requirements, not merely transport names.
2. **MCP Server SYNC/ASYNC differs from Java return types.** Verify that the adapter in use unwraps Future/Mono and maps cleanly to CallToolResult.
3. **One `tools/call` usually yields one logical result.** Flux must be boundedly collected or paginated, never assumed to become multiple MCP responses automatically.
4. **Never serialize Future/Mono as business DTOs** and never call `block()` carelessly on a reactive event loop.
5. **Mono.empty, null, exceptions, timeouts, and cancellations mean different things**; map them to explicit results or errors.
6. **Output DTOs, content, and structuredContent** must align with the contract; never assume `outputSchema`/`structuredContent` appears automatically just because a method returns a Java record.
7. **Authorization must run inside the server/service**, with identity propagated cleanly across thread/reactive boundaries; never trust model-generated roles/userIds.
8. **Async does not guarantee exactly-once.** Write operations require idempotency and transactions regardless of transport.
9. **Test with a real MCP Client** to separate handler/serialization bugs from model behavior when integrating ChatClient.
10. **SDKs and starters evolve across versions**; use actual handler signatures/configs and run negative tests before expanding to production.

When return types and execution lifecycles are handled properly, **SPRING_AI_MCP** can integrate both slow and fast business services under the same MCP contract, giving ChatClient access to published tools, resources, and prompts while maintaining control over errors, permissions, and performance.
