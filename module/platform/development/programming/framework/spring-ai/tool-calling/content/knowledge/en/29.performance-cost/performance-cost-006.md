# Running Independent Tools Concurrently When Architecture Allows

When integrating Spring AI Tool Calling, a user request may require multiple data sources: checking order status, looking up a shipment, reading inventory, or verifying promotions. When calls are **independent in data, access permissions, and side effects**, running them concurrently can reduce wait time. However, enabling a provider's "parallel tool calls" option does not mean the application already executes `ToolCallback` instances across multiple threads. Optimization must sit at the right layer: **the model can propose multiple tools; the application decides execution scheduling, concurrency limits, permission checks, and result assembly**.

This lesson belongs to the **Performance and Cost** chapter of the `SPRING_AI_TOOL_CALLING` module. The focus is coordinating `@Tool`/`ToolCallback`, `ToolContext`, the model/tool loop, resource limits, and observability to cut latency without inflating costs or corrupting business outcomes. Every example must be verified against your actual Spring AI and provider versions before production rollout.

## 1. Distinguishing Three Types of "Concurrency"

| Concept | Who decides? | Meaning | Guaranteed parallel callback execution? |
| --- | --- | --- | --- |
| **Model returns multiple tool calls in one reply** | Model and provider options | One model invocation can propose multiple tools | **No** |
| **Multiple callbacks execute concurrently** | Application, `ToolCallingManager`, or custom scheduler | Multiple I/O tasks overlap in time | Only when an executor actually implements it |
| **Multiple user turns/requests at once** | Web server and execution runtime | Multiple users call `ChatClient` concurrently | Does not mean tool calls *within the same reply* run in parallel |

For instance, the OpenAI provider has a `parallel-tool-calls` option (depending on version, usually mapped to `OpenAiChatOptions.parallelToolCalls(true)`). This option primarily allows **the model to propose multiple tool calls in a single response**. It is not a switch that turns `DefaultToolCallingManager`'s Java loop into a parallel executor.

Based on `DefaultToolCallingManager` checked in Spring AI 2.1/main, multiple tool calls in an `AssistantMessage` are iterated in a `for` loop and each callback is invoked sequentially. An issue has been filed proposing parallel execution support in the manager; therefore, **never promise that Spring AI runs callbacks in parallel by default just because the model returns multiple calls**. If a future release adds an executor/execution mode, inspect the source/API of that exact dependency and write a test proving overlap.

## 2. When Should Two Tools Run at the Same Time?

Two tasks are considered independent only if all of the following hold:

1. **No data dependency**: tool B's input does not come from tool A's output.
2. **No business ordering requirement**: A is not required to commit before B.
3. **No resource contention altering semantics**: they do not mutate the same record, inventory, or quota without synchronization.
4. **Caller has permission for each operation**: sharing one `ToolContext` does not mean every action is authorized.
5. **Bounded by a shared budget**: concurrency, timeouts, rate limits, token/tool-call quotas, and costs are controlled.
6. **Clear result and error mapping**: every result maps cleanly back to the requested call or resource.

Examples of tasks that can run independently:

- Looking up an already-authorized order status and looking up shipment tracking using a `shipmentId` **already known before fan-out**.
- Querying inventory across three independent warehouses to summarize fulfillment availability.
- Loading three records within the same tenant scope after backend permission verification.
- Reading customer details and pricing rules from two read-only services that do not depend on each other's output.

Examples of **non-independent** tasks:

- Calling `findOrder(orderNumber)` first to extract `shipmentId` before calling `findShipment(shipmentId)`.
- Deducting inventory and then creating an order: requires ordering and a transaction/saga.
- Granting a permission and then exporting data using that newly granted permission.
- Issuing a refund and then sending a "refund completed" confirmation email.
- Two requests updating the same account or versioned row without concurrency control.
- A tool waiting for user confirmation before side effects can run.

**Technical independence does not mean business independence.** Two distinct HTTP endpoints can still share the same database or backend quota.

## 3. Viewing the Problem as a Dependency Graph (DAG)

Model each tool/service step as a node and each "must finish before" relationship as an edge:

~~~mermaid
flowchart TD
  U["User: Order and delivery status?"] --> A["Authenticate caller + read order metadata"]
  A --> B["Read OrderSummary"]
  A --> C["Read ShipmentSummary"]
  B --> D["Aggregate OrderOverview"]
  C --> D
  D --> M["Model generates response"]
~~~

In this diagram, `B` and `C` can run concurrently **after A completes**. Do not launch `C` upfront if `shipmentId` is unknown or shipment permissions have not been checked yet. A scheduler may only fan out nodes at the same dependency level; never run the entire DAG at once.

Comparison:

~~~text
Sequential:
A ──▶ B ──▶ C ──▶ D
       250ms 320ms

With fan-out after A:
          ┌─ B: 250ms ─┐
A ────────┤             ├──▶ D
          └─ C: 320ms ─┘
~~~

Assuming small spawn/join overhead, the B+C segment drops from roughly 570 ms to nearly 320 ms. **Total user-perceived latency** still includes model round-trips, network, A, D, and response streaming, so it does not necessarily shrink in the same proportion.

## 4. Benefit Estimation Formula and Limits

For `n` independent tasks taking times `T1…Tn`:

\[
T_{\text{serial}} \approx \sum_{i=1}^{n} T_i
\]

\[
T_{\text{parallel}} \approx \max_i(T_i) + T_{\text{scheduler}} + T_{\text{contention}}
\]

This is an approximation; preceding/following model calls, transactions, serialization, and rate limits add separately. In practice:

- `T_parallel` is dominated by the slowest tool ("straggler").
- The wider the fan-out, the higher the probability that at least one dependency is slow or fails.
- Larger pools/connections do not mean infinite throughput; the database can still saturate.
- Running multiple tools simultaneously does not automatically reduce tool call counts or tokens.
- Running faster may reduce *latency* without reducing *provider cost* if prompts and model calls remain unchanged.
- If the model needs multiple rounds because of data dependencies, a Java executor alone cannot eliminate those rounds.

For example, three HTTP requests taking 180, 220, and 280 ms: sequentially they take around 680 ms; concurrently they ideally approach 280 ms plus overhead. Yet if the target service allows only 2 concurrent requests, the third request must wait and real latency will be higher.

## 5. Choosing the Implementation Layer Before Writing a Custom `ToolCallingManager`

Order of preference by complexity:

| Approach | When appropriate | Trade-off |
| --- | --- | --- |
| **One composite `@Tool`, fan-out in service** | Multiple known read-only dependencies serving one business goal | Clear policies, easy testing, minimal Spring AI customization |
| **Batch API on target service** | Backend supports querying multiple IDs in one request | Cuts network overhead; sometimes better than concurrency |
| **Application orchestration DAG** | Multiple dependent steps and checkpoints | Full schedule control; requires managing state/history |
| **Custom concurrent tool-call execution** | Must keep multiple tool calls *proposed by model in one reply* and run them in parallel | Must preserve ToolCall IDs, confirmation, limits, errors, traces, ordering |
| **Keep sequential default** | Side effects, dependencies, low traffic, or predictability matters more than latency | Simplest and most predictable |

If a workflow always needs two independent sources to assemble one report, **creating one semantically clear business tool** is usually better than forcing the model to pick two technical tools and relying on a custom scheduler. The model sees a single `getOrderOverview` contract; the service decides to fetch both dependencies concurrently when safe.

## 6. Composite `@Tool` Example: Fan-Out After Permission Check

Suppose the application has two read-only services: `OrderReadService` and `ShipmentReadService`. The backend reads a metadata record and verifies permissions first, obtaining both `orderId` and `shipmentId`. The two subsequent reads do not depend on each other's output.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderOverviewTools {

    private final OrderAccessService accessService;
    private final OrderReadService orderReadService;
    private final ShipmentReadService shipmentReadService;
    private final Executor toolIoExecutor;

    public OrderOverviewTools(
            OrderAccessService accessService,
            OrderReadService orderReadService,
            ShipmentReadService shipmentReadService,
            Executor toolIoExecutor) {
        this.accessService = accessService;
        this.orderReadService = orderReadService;
        this.shipmentReadService = shipmentReadService;
        this.toolIoExecutor = toolIoExecutor;
    }

    @Tool(description = """
            View an overview of an order and its delivery status
            within the current caller's scope. Read-only, makes no changes.
            """)
    public OrderOverview getOrderOverview(
            @ToolParam(description = "Exact order number")
            String orderNumber,
            ToolContext toolContext) {

        CallerContext caller = requireCaller(toolContext);

        // Ordered step: authenticate caller and retrieve authorized IDs.
        AuthorizedOrderRef ref =
                accessService.requireVisibleOrder(caller, orderNumber);

        var orderFuture = CompletableFuture.supplyAsync(
                () -> orderReadService.readAuthorized(
                        caller, ref.orderId()),
                toolIoExecutor);

        var shipmentFuture = CompletableFuture.supplyAsync(
                () -> shipmentReadService.readAuthorized(
                        caller, ref.shipmentId()),
                toolIoExecutor);

        try {
            // Wait only for the two independent tasks; enforce service timeout.
            CompletableFuture.allOf(orderFuture, shipmentFuture)
                    .orTimeout(2, TimeUnit.SECONDS)
                    .join();
            return new OrderOverview(
                    orderFuture.join(), shipmentFuture.join());
        }
        catch (RuntimeException ex) {
            orderFuture.cancel(true);
            shipmentFuture.cancel(true);
            throw new OrderOverviewUnavailableException(
                    "Unable to build order overview.", ex);
        }
    }
}
~~~

`CallerContext`, `AuthorizedOrderRef`, `OrderOverview`, and the services are application-defined types. `requireCaller` extracts trusted identity from `ToolContext`; never take `tenantId` or `isAdmin` from model arguments. The example assumes both order and shipment exist: if an order has no shipment yet, handle `shipmentId=null` via business policy instead of calling with `null`.

**Important timeout caveat:** `CompletableFuture.orTimeout(...)` only completes the future exceptionally after the deadline; `cancel(true)` on `supplyAsync` tasks **does not guarantee** aborting the HTTP request or freeing the thread immediately. Configure dedicated timeouts on the HTTP client/DB and cap the full request deadline; cancellation is only a best-effort signal. If the service uses Reactor/non-blocking clients, `Mono.zip(...)`/`timeout(...)` can be used, provided client cancellation is verified and `block()` is never called on a Netty event loop.

## 7. Dedicated Thread Pool and Backpressure

Using `ForkJoinPool.commonPool()` for blocking HTTP/database calls can starve unrelated work. In Spring Boot, dedicate a separate executor for these I/O operations.

~~~java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ToolIoConfiguration {

    @Bean("toolIoExecutor")
    ThreadPoolTaskExecutor toolIoExecutor() {
        ThreadPoolTaskExecutor executor =
                new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("tool-io-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        executor.initialize();
        return executor;
    }
}
~~~

The numbers 4/8/32 are only examples. Never use `Executors.newFixedThreadPool(8)` with an unbounded queue and assume the system has backpressure. When the pool and queue are full, the scheduler should return `RESOURCE_BUSY`/429 or fall back per policy rather than waiting indefinitely.

There are **two distinct limits**:

- **Per-request fan-out:** maximum tools in one turn running concurrently.
- **Global/per-tenant concurrency:** total concurrent load across the instance and per dependency.

The pool above caps tasks within **one instance**; with multiple replicas, total load scales by the replica count. Apply bulkheads/semaphores at the service layer, per-tenant rate limits, connection pools, and backend quotas. Never put a semaphore or permission counter in a local variable and assume it applies cluster-wide.

## 8. `ToolContext`, Thread Safety, and Propagation

When invoking two services across two threads:

- `ToolContext` is the call input, yet objects inside its map may be mutable. Pass only **immutable** context DTOs.
- Never share a `HashMap` or mutable collector across tasks without synchronization.
- `SecurityContextHolder`, MDC, and tracing contexts may be thread-local; `CompletableFuture.supplyAsync` **does not automatically guarantee** propagating them to worker threads.
- Pass caller/tenant/request scope explicitly into service methods and verify permissions in the service.
- If continuous tracing is needed, use Micrometer Context Propagation or project-configured task decorators, and verify parent-child spans in practice.
- Never reuse a mutable `ToolContext` across users/tenants; each request needs its own context.

Context DTO example:

~~~java
public record CallerContext(
        String subjectId,
        String tenantId,
        String requestId) {
}

static CallerContext requireCaller(ToolContext context) {
    if (context == null || context.getContext() == null) {
        throw new AccessDeniedException("Missing caller context.");
    }
    Object caller = context.getContext().get("caller");
    if (caller instanceof CallerContext trusted) {
        return trusted;
    }
    throw new AccessDeniedException("Missing caller context.");
}
~~~

The model "knowing" an `orderId` grants no permission to read `shipmentId`. `ShipmentReadService.readAuthorized(...)` must verify caller, tenant, and ACLs, even when `accessService.requireVisibleOrder(...)` already performed an initial check prior to fan-out.

## 9. Failure in One Branch: Fail-Fast or Partial Result?

A pair of independent HTTP reads has three outcomes: both succeed, one fails, or both fail. Handling rules must follow business semantics.

| Contract | When one branch fails | Example |
| --- | --- | --- |
| **All-or-nothing** | Whole tool returns a standardized error | Payment total requiring all line items |
| **Partial result** | Returns successful data + failed section and `partial=true` flag | Summary dashboard tolerating missing shipment tracking |
| **Fallback** | Switches to an authorized secondary source | Querying backup warehouse when primary is temporarily unavailable |
| **Queue/retry async** | Returns a job ID and continues processing in the background | Syncing across many large warehouses |

Clear DTO example:

~~~java
public record SourceResult<T>(
        String source,
        boolean available,
        T data,
        String errorCode) {
}

public record OrderOverviewPartial(
        SourceResult<OrderSummary> order,
        SourceResult<ShipmentSummary> shipment,
        boolean partial) {
}
~~~

Never report "Success" if only 1 of 2 sources completed when the business logic requires both. Nor should the model guess shipment status when the shipment service fails. Return `partial=true` and state the data limitation or trigger a controlled retry.

### The Fail-Fast Trap With Fan-Out

`CompletableFuture.allOf(...)` completes once all futures finish; an exception in one branch makes the aggregated result fail while sibling branches may already have executed or still be running. A parent timeout does not roll back or cancel child side effects. True fail-fast requires explicit cancellation plus per-client timeouts and circuit breakers; for writes, compensation is required.

With two read-only tasks, you can "collect all" and return partial results. With irreversible side effects, **never parallelize solely to shave latency**.

## 10. Preserving Tool-Call IDs and Original Ordering

If the model proposes multiple tool calls in a single reply, each call has a name, arguments, and usually an `id`. Example:

~~~json
{
  "tool_calls": [
    {"id": "call_A", "name": "getOrder", "arguments": "{\"orderNumber\":\"ORD-7\"}"},
    {"id": "call_B", "name": "getShipment", "arguments": "{\"shipmentId\":\"SHIP-4\"}"}
  ]
}
~~~

When executed concurrently, `getShipment` may finish before `getOrder`. **Never build tool responses in completion order** and accidentally assign `call_A` to `call_B`'s payload. Every result must retain its `toolCallId`, tool name, and original index position.

Assembly rules:

1. Index each call by its position in the original assistant tool-calls list.
2. Store each result alongside its matching ID, tool name, and outcome.
3. Wait for/collect tasks permitted to run by policy.
4. Sort back to the original index before constructing `ToolResponseMessage`.
5. Keep the assistant message containing tool calls and a response message matching every ID in conversation history.
6. Never place raw output from tool B into tool A's slot just because it arrived earlier.

Providers may require IDs or have fallback handling when IDs are absent; obey the contract of your provider and Spring AI version. Never alter IDs or swap callback names at runtime.

## 11. Situation to Avoid: Two Tools Mutating the Same Record

Suppose the model proposes:

~~~text
1. reserveInventory(orderId=42, item=A, qty=2)
2. reserveInventory(orderId=42, item=A, qty=3)
~~~

If both callbacks check "in stock" before deducting inventory, overselling can happen. Even though the model wants "reserve 5 total", the two requests are independent in JSON arguments yet **not independent in underlying resources**.

Pick one of these designs:

- Consolidate into one business command `reserveInventoryBatch` with a single transaction/invariant.
- Use optimistic locking/versioning or database row locks.
- Use a per-resource serial queue/actor to enforce ordering.
- Send commands to an inventory service supporting idempotency/atomic reservations.
- Without safety guarantees, keep execution sequential and still guard against races across **multiple user turns**.

**Parallelizing side effects without synchronization trades correctness for speed.** This optimization lesson prioritizes independent read-only queries or writes proven safe.

## 12. Parallelism Policy Based on Dependency and Risk

A scheduler can maintain an application-managed registry:

| Attribute | Purpose |
| --- | --- |
| `toolName` | Callback identifier key |
| `sideEffect` | `READ_ONLY` / `IDEMPOTENT_WRITE` / `NON_IDEMPOTENT` |
| `resourceKey` | Target resource or lock key that may be affected |
| `requiresApproval` | Whether a confirmation gate applies |
| `dependsOn` | Which step's output is needed as input |
| `timeout` | Tool-specific deadline |
| `bulkheadGroup` | Backend/connection quota group |
| `maxConcurrency` | Safe concurrency level for the dependency |
| `retryPolicy` | Retry only when semantics permit |
| `authorizationPolicy` | Required permissions on action/resource |

The model may propose a tool list, yet **must never override policy by writing `sideEffect=false`, `requiresApproval=false`, or `maxConcurrency=100` in arguments**. Policy metadata comes from the server catalog and current resource state.

A conservative starting policy:

- Admit only **read-only tools** with no data dependencies into the default concurrent pool.
- For write tools, permit concurrency only when the business service explicitly guarantees idempotency/locking.
- If approval is pending, pause the entire batch per your version's confirmation contract rather than "running reads early" if the contract requires an atomic pause.
- When independence cannot be proven, fall back to sequential execution or ask for clarification.


## 13. What If You Want to Run Multiple Model-Proposed Tool Calls in Parallel?

Distinguish two cases:

**Case A — one business tool fanning out internally:** `getOrderOverview` is a single callback; its implementation runs two concurrent HTTP reads. `ToolCallingManager` sees one normal tool response. This is the pattern in Section 6, minimizing intrusion into Spring AI internals.

**Case B — model returns two or more tool calls in the same `AssistantMessage`:** running them concurrently requires a **manager/scheduler that actually supports concurrency**. In the checked `DefaultToolCallingManager` implementation, `executeToolCalls(...)` loops over callbacks sequentially; calling this API from two threads or enabling `parallel-tool-calls` on the provider does not automatically parallelize the batch.

In Spring AI 2.x, to orchestrate the tool loop yourself, disable the automatic tool loop per request via:

~~~java
ChatClientResponse rawResponse = chatClient.prompt()
        .user(question)
        .options(chatOptions)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();
~~~

The application then inspects `rawResponse.chatResponse().hasToolCalls()`, classifies calls, executes them, and appends message history for the next round. Spring AI documentation shows user-controlled execution with `ToolCallingManager.executeToolCalls(prompt, response)`; **that example still uses the default manager, so it is not concurrent by default**.

If replacing it with a custom scheduler, you must own all default responsibilities: scoped tool resolution, schema validation, `ToolContext`, logging/tracing, exception processing, call limits, confirmation, `returnDirect`, conversation history, and duplicate side-effect protection. Never drop in `CompletableFuture.allOf(...)` and claim equivalence with `ToolCallingManager`.

## 14. Scheduling Algorithm for an Independent Batch

The pseudocode below is an **application design**, not a built-in Spring AI API:

~~~text
handleToolBatch(prompt, assistantMessage, caller):
    calls = assistantMessage.toolCalls
    checkBatchSizeAndToolCallBudget(calls)
    requireAllConfirmationsResolvedOrPauseWholeBatch(calls)

    planned = []
    for index, call in enumerate(calls):
        callback = requireAttachedAllowedCallback(call.name)
        args = validateSchema(call.arguments)
        authorization.check(caller, call.action, args.resource)
        metadata = policyCatalog.forTool(call.name)
        planned.add(index, call.id, callback, args, metadata)

    groups = dependencyPlanner.buildWaves(planned)
    results = []
    for wave in groups:
        // Run concurrently only calls proven independent.
        futures = submitBounded(wave, deadline, quota)
        waveResults = waitAndCollect(futures)
        results.addAll(waveResults)

        if waveResults contain unsafe failure:
            stop scheduling next waves
            break

    // Sort by original tool call index, not by completion time.
    orderedResponses = sortByOriginalIndex(results)
    return appendAssistantCallAndToolResponses(prompt, orderedResponses)
~~~

The hard part is not creating futures, but proving *which wave is genuinely independent*. If the model supplies no dependency info or the tool catalog lacks clear semantics, keep execution sequential. Splitting into waves generally requires resource IDs, lock keys, side-effect classification, and authorization data from the application—not from model speculation.

When a batch contains a tool awaiting confirmation, Spring AI 2.1 Tool Call Confirmation **pauses the entire reply before execution**; a custom scheduler must uphold that invariant. Do not run read-only tools before showing confirmation if the pipeline guarantees "no tool in the batch runs before approval".

## 15. Returning Tool Responses in the Right Format for the Model

Spring AI uses `ToolResponseMessage` to send callback outputs back to the model. As a rule, every `ToolResponseMessage.ToolResponse` must match the exact tool-call ID and tool name.

Sketch **solely for the assembly step** after a custom executor has finished and checked permissions:

~~~java
public record IndexedToolResult(
        int index,
        String toolCallId,
        String toolName,
        String content) {
}

List<ToolResponseMessage.ToolResponse> responses =
        indexedResults.stream()
                .sorted(Comparator.comparingInt(IndexedToolResult::index))
                .map(result -> new ToolResponseMessage.ToolResponse(
                        result.toolCallId(),
                        result.toolName(),
                        result.content()))
                .toList();

ToolResponseMessage responseMessage =
        ToolResponseMessage.builder()
                .responses(responses)
                .build();
~~~

`indexedResults` is the list produced by your custom scheduler. This code **does not** replace the manager's execution/callback policies. Append it into the full history in order:

~~~text
UserMessage
AssistantMessage(toolCalls: [call_A, call_B, ...])
ToolResponseMessage(responses: [result_A, result_B, ...])
AssistantMessage(final response or next tool calls)
~~~

Never issue a new model call with tool responses while omitting the assistant message containing the tool calls: providers may reject orphaned responses. When a call is denied before execution, emit an error/decision tool response per the supported contract rather than fabricating a "fake success" response.

## 16. `returnDirect`, Confirmation, and Call Limits in a Batch

Three rules to preserve when customizing:

**`returnDirect`:** if a reply contains multiple tool calls, Spring AI's `ToolCallingAdvisor` returns tool results directly without calling the model again only when **all executed tools in the batch request return-direct** (and none were denied). One `returnDirect=true` call alongside a normal call must not abruptly terminate the whole reply. Custom schedulers must preserve this semantics.

**Approval:** `@Tool(requiresConfirmation=true)` in Spring AI 2.1 is a policy about **not executing yet**, not a concurrency policy. If one call requires confirmation, the manager may pause the entire reply. A custom scheduler must not "optimize" by executing other branches early while waiting on the write branch.

**Limits:** per-tool and total tool call limits in a turn must be enforced **before dispatching a wave**, counting duplicate tool names within the same batch as well. In Spring AI 2.1, the manager can be configured via:

~~~java
ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(3)
        .maxTotalToolCalls(8)
        .onLimitExceeded(ToolCallLimitBehavior.THROW)
        .build();
~~~

This example configures limits on the default manager; it **does not** enable concurrent execution. If writing a custom scheduler, enforce equivalent checks or use framework-supported components where available. Never raise `maxTotalToolCalls` indiscriminately just to silence errors; a huge fan-out batch can blow downstream quotas or API budgets.

## 17. Deadlines: Allocating Time Across the Entire Request

A common mistake is setting `timeout=2s` per tool while allowing unlimited model retry rounds. If the caller waits at most 5 seconds, every branch must consume the **remaining deadline**, never start a fresh full timeout at each step.

Allocation example:

~~~text
User request deadline: 5.0s
  Model round #1:      1.2s
  Authorization:       0.1s
  Parallel read group: max 1.5s
  Model round #2:      1.3s
  Serialization/margin: 0.9s
  Total:               5.0s
~~~

This is an illustrative budget, not a default setting. When the model or backend takes longer than planned, check `remainingDeadline` before fanning out further; if too little remains, return an error/partial/queued response per contract instead of starting work doomed to time out.

Distinguish:

- **Connect timeout:** bounds connection establishment.
- **Read/response timeout:** stops hung dependencies.
- **Batch deadline:** bounds the entire concurrently executing group.
- **Model/tool loop deadline:** bounds the full conversation turn.
- **Job deadline:** for background work once switched to an asynchronous workflow.

Canceling a `CompletableFuture` does not guarantee aborting a committed side effect. For writes, a timeout must yield an "unknown" state for reconciliation rather than an immediate retry.

## 18. Backpressure and Protecting Each Backend

Suppose one request fans out three service calls and 100 requests arrive simultaneously: up to 300 dependency calls can fire at once. That can overwhelm a backend even if its isolated p95 latency looked great.

Limit layers to combine:

| Layer | Example | Effect |
| --- | --- | --- |
| Per-turn fan-out | Max 2–3 concurrent tool reads | Prevents a single prompt from exploding |
| Executor queue | Bounded threads + queue | Prevents unbounded memory growth |
| Per-dependency bulkhead | `inventory-read` max 20 in-flight | Protects individual services from overload |
| Tenant/user quota | Max requests/tokens/tool calls | Fairness and abuse prevention |
| DB connection pool | HikariCP max pool size | Caps connections, though not a circuit breaker |
| Client retry policy | Backoff + jitter + max attempts | Avoids multiplying load during backend errors |
| Circuit breaker | Temporarily pauses calls to degraded backends | Prevents cascading failures |

When the worker pool rejects a task because it is full, do not fall back to running directly on the model/event-loop thread unless that is a deliberate, safe choice; `CallerRuns` can stall threads serving many requests. A cleaner policy is returning a transient `RESOURCE_BUSY` error or enqueuing into a durable queue.

Never store per-tenant semaphores in an unbounded `ConcurrentHashMap` without eviction if tenant IDs have high cardinality. Use lifecycle-managed limiters with system-level quota policies.

## 19. Avoid Race Conditions When Updating State

Even read-only fan-out must consider consistency: reading the order at `10:00:00.1` and shipment at `10:00:00.4` can return snapshots from different instants. This is not a Java concurrency bug, but a **data consistency level** issue.

Strategies:

- For read-only dashboards accepting eventual consistency: return `retrievedAt`, `sourceVersion`, and staleness warnings.
- For reports requiring a shared snapshot: pass an `asOf`/snapshot version or use a consistent transaction/read view.
- For financial transactions: never combine independent reads and treat them as an atomic commit.
- For writes to the same record: use optimistic locking/versioning, row locks, resource-level serialization, or atomic batch commands.
- For cross-service writes: use sagas/outbox/idempotency rather than trying to wrap HTTP calls inside one local database transaction.

If results from two branches conflict, return an *inconsistent* status or request re-verification; never let the model pick whichever result "looks right" to declare a transaction complete.

## 20. Reactor/WebFlux: When Async Truly Helps

In a reactive application, two non-blocking network calls can run via `Mono.zip`:

~~~java
Mono<OrderOverview> overview(
        CallerContext caller, AuthorizedOrderRef ref) {

    Mono<OrderSummary> order =
            orderClient.readAuthorized(caller, ref.orderId());

    Mono<ShipmentSummary> shipment =
            shipmentClient.readAuthorized(caller, ref.shipmentId());

    return Mono.zip(order, shipment)
            .map(tuple -> new OrderOverview(
                    tuple.getT1(), tuple.getT2()))
            .timeout(Duration.ofSeconds(2));
}
~~~

This is a **reactive service** example. Calling a `@Tool` method via `ToolCallback` still depends on the callback contract and framework/version mechanics; never assume returning a `Mono` from any `@Tool` will automatically be awaited or serialized as a resolved result. If a tool callback requires a synchronous result, use a framework-supported adapter or run a blocking service on a suitable executor; **never call `block()` on a Netty event loop**.

`Mono.zip` also carries Reactor fail-fast and cancellation semantics. Test what happens when one source errors or emits empty, when the subscriber cancels, and when a dependency already triggered a side effect. Reactive code never replaces authorization, quotas, or idempotency.

## 21. Running Multiple Conversations Concurrently: A Different Problem

When 50 user requests call one `ChatClient` simultaneously, the application has **request-level** concurrency even if callbacks inside each model reply run sequentially. Therefore:

- Never store `conversationId`, `CallerContext`, advisor state, or result lists in mutable singleton fields.
- Never reuse user A's `ToolContext` for user B.
- Share `ChatClient`/services only when their dependencies are thread-safe.
- When maintaining session memory, isolate session IDs by user/tenant and verify permissions.
- Avoid running two mutating turns of the same conversation concurrently when conversational ordering matters.
- Multi-replica deployments still require quotas/locks at the data or gateway layer.

A benchmark claiming "100 concurrent requests achieved high throughput" **does not prove** tool calls within a single reply executed in parallel. Both concurrency dimensions must be measured and tested separately.

## 22. Observing Performance and Cost Properly

Spring AI provides Micrometer observations `spring.ai.tool` for callback execution, `gen_ai.client.operation` for model calls, and `spring.ai.chat.client` for `ChatClient`. You can add application metrics:

| Metric | Meaning |
| --- | --- |
| `app.ai.batch.tool.count` | Tool proposals/executions in a batch |
| `app.ai.batch.parallelism.max` | Peak active concurrent tasks |
| `app.ai.batch.duration` | Duration from wave dispatch to collection |
| `app.ai.tool.wait.duration` | Time spent queued in the executor |
| `app.ai.tool.timeout.count` | Branches exceeding deadline |
| `app.ai.tool.business.outcome` | `SUCCESS`/`PARTIAL`/`DENIED`/`DEPENDENCY_FAILED` |
| `app.ai.turn.model.calls` | Model rounds per turn |
| `app.ai.turn.duration` | User-facing end-to-end latency |
| `app.ai.turn.token.usage` | Provider tokens by category, when available |
| `app.ai.bulkhead.rejected` | Tasks rejected by quota |

The `app.ai.*` names are **suggested application metrics**, not built-in Spring AI meters. Never put `conversationId`, `userId`, raw URLs, tool arguments, or `toolCallId` in Prometheus labels; keep IDs inside access-controlled traces/audits. When tracing across executors, verify context propagation to child spans and avoid recording sensitive payloads.

Never sum `ChatClient` + model + tool timers and call that total latency, as timers nest. Compare end-to-end p50/p95/p99, model calls/turn, tool count/turn, backend load, and token cost before and after optimization.

## 23. Cost Analysis: Parallelization Is Not Always Cheaper

A fair comparison tracks more than latency alone:

| Change | Potentially better | Potentially worse |
| --- | --- | --- |
| One model reply calling multiple tools | Fewer model rounds if model batches well | Unnecessary tools called simultaneously |
| Three concurrent reads | Lower wait latency | Higher peak traffic/connections/quota draw |
| Composite tool returning compact DTO | Model sees less metadata, easier to use | Backend executes extra aggregation logic |
| Partial result | UI receives data sooner | Model may speculate from incomplete data |
| Parallel retries | Higher chance one branch finishes fast | Retry storms, extra cost, duplicate side effects |
| Caching read sources | Fewer HTTP calls / lower latency | Stale data / ACL leakage if keys are wrong |
| Batch API instead of fan-out | Less network and CPU overhead | Backend API can become a central bottleneck |

**Optimize total cost per completed value**, not just p50 latency. If three parallel tool reads cause the entire request to fail whenever one source is overloaded, apparent speed rises while task completion drops.

When benchmarking, hold model/version, dataset, tool catalog, backend load, and quotas constant; measure at minimum:

- `turn p50/p95/p99`, `tool p95`, queue wait, and throughput.
- `total tool executions`, model rounds, input/output tokens, and estimated cost.
- Error/timeout/partial-result rates and task completion rate.
- DB connections, downstream RPS, retry counts, and bulkhead rejections.

Never claim "2x faster" from a single measurement; warm up and run multiple repetitions at realistic load, reporting sample counts, confidence, and test conditions.

## 24. Test Proving Two Branches Actually Overlap

Wall-clock timing tests can flake across CI/CPU environments. Use a `CountDownLatch` to prove both services are invoked before either returns:

~~~java
@Test
void independentReadsShouldStartBeforeEitherCompletes()
        throws Exception {

    CountDownLatch bothStarted = new CountDownLatch(2);
    CountDownLatch releaseReads = new CountDownLatch(1);

    // Two fake read services sharing this behavior:
    // bothStarted.countDown();
    // if (!releaseReads.await(2, TimeUnit.SECONDS)) {
    //     throw new AssertionError("Read timed out in fixture");
    // }
    // return mocked composite DTO;

    try {
        CompletableFuture<OrderOverview> result =
                CompletableFuture.supplyAsync(
                        () -> overviewTools.getOrderOverview(
                                "ORD-TEST-1", trustedToolContext));

        assertThat(bothStarted.await(1, TimeUnit.SECONDS))
                .as("Both branches must start before either completes")
                .isTrue();
        releaseReads.countDown();

        assertThat(result.get(3, TimeUnit.SECONDS))
                .isNotNull();
    }
    finally {
        releaseReads.countDown(); // Avoid hanging fixture when assertion fails.
    }
}
~~~

This is a **test template** assuming mocked/fake `OrderReadService` and `ShipmentReadService` call `bothStarted.countDown()` and then wait on `releaseReads`. If one service starts only after the other finishes, `bothStarted.await(...)` fails deterministically without millisecond jitter.

Add tests verifying accurate ID mapping, tenant scoping, and timeouts—not just overlap.

## 25. Test Matrix Required Before Enabling Parallelism

| Scenario | Expectation |
| --- | --- |
| Two independent read-only tools | Execution overlaps, results accurate |
| Tool B depends on tool A output | B never runs before A completes |
| Two calls mutating the same resource | Sequential/locked/idempotent, no lost updates |
| One branch `DENIED` | No request sent to the forbidden resource |
| One tool requires confirmation | Entire model reply pauses before any callback runs per 2.1 contract |
| Two tool calls finish out of order | `ToolResponseMessage` preserves exact IDs, names, and indices |
| One branch times out | Sibling may finish, but policy decides partial/error; real client timeout triggers |
| One-of-two failure | All-or-nothing or partial result matches contract |
| Executor saturated | Rejection/bulkhead engages, no unbounded queue |
| Multiple concurrent tenants | No mixing of `ToolContext`/SecurityContext/MDC |
| User disconnects | No duplicated side effects; accepted jobs continue per their own lifecycle |
| Provider emits two tool calls in one turn | Never assume default callbacks run in parallel |
| `returnDirect=true` callback mixed with normal callback | Batch semantics preserved |
| Tool call limit exceeded | Stops dispatching beyond quota; partial work logged/reconciled properly |
| One call retried | Idempotency holds and metrics do not double-count |
| Multi-round streaming/tool loop | Full tool-call/tool-response history preserved without lost IDs |

For integration tests of the default `ToolCallingManager`, verify your actual version's behavior; do not infer concurrency from the name `parallelToolCalls`. For custom schedulers, also test error-result serialization, observability context propagation, callback resolution, and cancellation.

## 26. Project Adoption Checklist

- [ ] Draw the dependency DAG for tool/service steps.
- [ ] Fan out only branches with no data dependencies and no conflicting side effects.
- [ ] Distinguish "model proposes multiple tool calls" from "application executes concurrently".
- [ ] Verify `DefaultToolCallingManager` behavior on your exact Spring AI version.
- [ ] Prefer a composite `@Tool` or batch service API before writing a custom manager.
- [ ] Keep `ToolContext`/caller immutable; check authorization per tool and per resource.
- [ ] Never store mutable request state in singletons or unpropagated thread-locals.
- [ ] Use a dedicated executor, bounded queue, per-request fan-out cap, and per-backend quotas.
- [ ] Enforce client timeouts, batch deadlines, overall turn deadlines, and cancellation policies.
- [ ] With a custom scheduler, preserve IDs, ordering, error mapping, `returnDirect`, confirmation, call limits, and history.
- [ ] Retry only idempotent operations, with backoff and reconciliation when outcomes are uncertain.
- [ ] Define clearly when to return partial results vs. fail the whole batch.
- [ ] Control consistency/snapshots if parallel reads must observe the same point in time.
- [ ] Measure p95/p99 latency, queue wait, backend RPS, tool counts, model rounds, token costs, and task completion.
- [ ] Include latch-based overlap tests, out-of-order completion tests, timeout, bulkhead, and cross-tenant tests.
- [ ] Plan rollout/canary and rollback if latency drops while errors or downstream load climb.

## References

- [Spring AI 2.1 — Tool Calling and Tool Calling Loop](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ToolCallingAdvisor, user-controlled execution, and returnDirect](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI 2.1 — Tool Call Limits](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/tools/reference.html)
- [Spring AI — OpenAI Chat Options: parallel-tool-calls](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI source — DefaultToolCallingManager](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/model/tool/DefaultToolCallingManager.java)
- [Spring AI issue #5195 — Discussion on concurrent execution of multiple tool calls](https://github.com/spring-projects/spring-ai/issues/5195)
- [JDK — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Project Reactor — Mono.zip](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)

Running multiple tools concurrently is an **application architecture decision**, not an automatic consequence of the model emitting a batch of tool calls. Identify dependencies first, prefer fanning out independent reads inside services, apply bounded executors and quotas, preserve caller context, handle deadlines/errors/partial responses transparently, and test correctness under load. If you must replace Spring AI's full batch execution, uphold every rule for tool-call IDs, confirmation, authorization, results, and history. **Lower latency is only valuable when cost, system load, and business outcomes remain under control.**
