# Identifying Data Dependencies Before Running Tools Concurrently

A model response may request multiple tools in a single turn. Running independent tools concurrently can reduce waiting time, especially when they call different remote services. However, parallel execution is only safe when the application understands the data each tool reads, writes, and requires from another tool's output.

Before submitting calls to an executor, identify dependency relationships, resource access conflicts, and business consistency requirements. Calls that do not depend on each other can belong to the same execution group. A call needing the output of a previous step must wait until that step finishes. If two operations modify the same resource and the application has not established the exact ordering, halt parallel scheduling and require an explicit business rule.

## Multiple Tool Calls in One Response Do Not Imply Parallelizability

The model can return multiple `AssistantMessage.ToolCall` entries in a single `ChatResponse`. Each call has an ID, tool name, and JSON arguments. This list indicates which tools the model wants the application to execute; it does not fully describe data dependencies, write permissions, or transactional constraints among them.

For example, the following two calls can be independent if both are read operations:

```json
[
  {
    "id": "call-1",
    "name": "getInventory",
    "arguments": { "sku": "SKU-2048" }
  },
  {
    "id": "call-2",
    "name": "getTaxRate",
    "arguments": { "postalCode": "700000" }
  }
]
```

These two calls use different kinds of data and do not need each other's results. If the business contract confirms they are read-only, share no mutable state, and do not require a single shared consistent snapshot, the application can run them concurrently.

Conversely, two calls affecting the same order are not inherently independent:

```text
updateOrderAddress(orderId = ORD-2048)
createShipment(orderId = ORD-2048)
```

If `createShipment` must use the new address, it must run after `updateOrderAddress`. If two operations can overwrite each other's data or depend on order state, running them simultaneously could create a shipment with the old address or an invalid state.

## How Does Spring AI Execute Tool Calls?

In Spring AI 2.1.0, `ChatModel.call(prompt)` returns the raw model response, which may contain one or more tool calls. `ChatModel` does not execute those calls itself. The application passes the response to `ToolCallingManager.executeToolCalls(prompt, response)` to resolve callbacks, invoke tools, and produce a `ToolExecutionResult`.

With `ChatClient`, `ToolCallingAdvisor` manages the model and tool loop. `ToolCallingManager` invokes callbacks and feeds results back into conversation history. The public API contract does not promise that a batch of tool calls will run in parallel. In the current `DefaultToolCallingManager` implementation, elements in the tool call list are iterated with a `for` loop and callbacks are invoked directly inside that loop. Therefore, do not assume that merely having the model emit multiple tool calls causes Spring AI to spawn concurrent tasks automatically.

If you want parallel control across multiple tool calls, the application needs its own orchestration layer—such as a custom `ToolCallingManager` or custom `ToolAdvisor`—to plan dependencies before execution. For many systems, a simpler approach is to keep the default tool loop and let a single business tool coordinate parallel independent service calls inside its own method.

## Distinguishing Data Dependencies from Access Conflicts

A dependency graph must capture at least two things: which output a tool needs from another tool, and which tools access the same resources with conflicting read/write permissions.

### Output Dependencies: A Later Step Needs an Earlier Step's Output

For example, `getOrder(orderId)` returns the SKU and shipping address. `getInventory(sku)` needs the SKU, while `getTaxRate(destination)` needs the address. Only after obtaining both results does the application have enough data to calculate a quote.

```mermaid
flowchart TD
    A[getOrder] --> B[getInventory]
    A --> C[getTaxRate]
    B --> D[calculateQuote]
    C --> D
```

The topological execution groups are:

| Group | Work | Reason |
|---|---|---|
| 1 | `getOrder` | Needs to retrieve SKU and address from the order |
| 2 | `getInventory` and `getTaxRate` | Both calls need Group 1's output but do not need each other's output |
| 3 | `calculateQuote` | Needs both inventory and tax results |

This is a classic example of dependency-aware parallelism: run in parallel layer by layer, not all nodes at once.

### Read/Write Conflicts on the Same Resource

Name resources within an authenticated scope, such as `tenant/acme/order/ORD-2048`. Each tool can declare the set of resources it reads and the set of resources it writes.

| Relationship | Example | Handling |
|---|---|---|
| Read–Read | `getOrder` and `getOrderHistory` both read the same order | Usually can run in parallel unless a shared snapshot is required |
| Read–Write | `getOrder` reads an order while `updateOrder` writes the same order | Must establish ordering or use an appropriate snapshot/locking |
| Write–Read | `updateOrder` writes the order before `createShipment` reads the address | Create dependency `updateOrder → createShipment` |
| Write–Write | `updateOrderAddress` and `cancelOrder` both modify order state/order | Must have explicit business ordering or reject ambiguous batch |

The basic conflict rule for two calls A and B is:

```text
conflict(A, B) =
    intersects(A.writes, B.reads)
    OR intersects(A.writes, B.writes)
    OR intersects(B.writes, A.reads)
```

Two calls can be placed in the same parallel group only when there is no output dependency, no unordered read/write conflict, and no other business constraint preventing concurrent execution.

### Non-Data Constraints

Two calls may read/write completely different resources and still should not run at the same time if:

- They share an API with a low quota or concurrency limit.
- They share a connection pool or an exclusive device/resource.
- An operation requires a distributed lock or holds a long transaction.
- A downstream system requires call ordering, such as creating a session before sending commands into it.
- An operation requires user approval before any side effect in the batch can execute.

Therefore, the dependency planner must consider data, side effects, and operational service policies together.

## Deriving Dependencies from Tool Contracts

JSON Schema describes argument names, types, and constraints. `ToolDefinition` does not by itself fully describe which resources a tool reads/writes or the business ordering between tools. The application should maintain a dedicated registry/policy for scheduling purposes.

A policy per tool can declare:

- Resource keys read.
- Resource keys written.
- Tool calls or workflow steps that must finish beforehand.
- Whether the tool is read-only or has side effects.
- Whether a consistent snapshot, transaction, lock, or confirmation is required.
- Maximum concurrency level for the tool or downstream service.

Example types for an access plan:

```java
public record ResourceKey(
        String tenantId,
        String resourceType,
        String resourceId) {
}

public record ToolAccessPlan(
        Set<ResourceKey> reads,
        Set<ResourceKey> writes,
        Set<Integer> dependsOnCallIndexes,
        boolean requiresConsistentSnapshot) {
}

public record PlannedToolCall(
        int originalIndex,
        AssistantMessage.ToolCall toolCall,
        ToolCallback callback,
        ToolAccessPlan accessPlan) {
}
```

`originalIndex` retains the call's position in the assistant message. It helps return tool responses in the original order even if tasks finish in a different order. `dependsOnCallIndexes` is produced by the application's policy, not taken directly from an arbitrary field supplied by the model.

A registry can map tool names to policies:

```java
public interface ToolAccessPolicy {

    String toolName();

    ToolAccessPlan describe(
            AssistantMessage.ToolCall toolCall,
            ToolContext trustedContext,
            int originalIndex);
}
```

For instance, the policy for `getInventory` parses SKU from arguments, reads the tenant from `ToolContext`, and declares a read resource `tenant/{tenantId}/inventory/{sku}`. The policy for `reserveInventory` declares the same resource in its `writes` set. Consequently, the planner detects a conflict between the two operations despite their different tool names.

Do not trust `tenantId`, `userId`, or permissions supplied by the model in JSON arguments. Resource keys must be constructed from authenticated data in `ToolContext` or an application-managed principal. Every callback must still validate arguments and authorization inside the service before executing.

## Do Not Infer Business Ordering from Model Tool Call Order

The order in `AssistantMessage.getToolCalls()` is the order in which calls appeared in the response. It is not a transactional contract stating that the second tool call must observe the first tool call's result. When two operations conflict, the application needs a business policy to determine the dependency direction.

For example, given `readBalance(accountId)` and `deposit(accountId, amount)`, knowing both target the same account is not enough to decide whether to read first or deposit first. If the user's request is "deposit money and then tell me the new balance", the policy must set `deposit → readBalance`. If the request is "record the current balance and then deposit money", the order is `readBalance → deposit`. When no deterministic contract exists, reject batch scheduling and ask the workflow/model to issue explicitly ordered turns.

A tool call in the same response also cannot implicitly use the runtime result of a sibling tool call because all arguments were generated by the model before any callback ran. If B needs an ID that can only come from A's result, execute A first, return the result to the model, or let the application workflow pass the ID to B in the next step.

## Building the Dependency Graph and Execution Waves

Each tool call is a node. Add edge `A → B` when B must wait for A—for example, B needs A's output or must observe state after A writes data. After adding all edges, verify the graph is acyclic and partition it into topological layers.

```mermaid
flowchart TD
    A[Parse arguments and permissions] --> B[Build access plan]
    B --> C[Add dependency edges]
    C --> D[Check unordered conflicts]
    D --> E{Valid graph?}
    E -->|No| X[Reject batch / request clarification]
    E -->|Yes| F[Check for cycles]
    F --> G{Has cycles?}
    G -->|Yes| X
    G -->|No| H[Create topological waves]
    H --> I[Run nodes in wave concurrently]
    I --> J[Collect results by call index]
    J --> K{More waves?}
    K -->|Yes| I
    K -->|No| L[Create tool response message]
```

Layered scheduling algorithm:

1. Build the list of tool calls and their corresponding access plans.
2. Verify every dependency points to an existing call in the workflow.
3. For every pair with a resource conflict, require a directed path in the graph. If no business ordering exists, halt and report an ambiguous batch.
4. Collect unrun nodes whose dependencies are all complete. This forms the next wave.
5. Verify no two conflicting nodes appear in the same wave.
6. Run the wave, await results, and mark nodes complete.
7. Repeat until no nodes remain. If no nodes are ready while unrun nodes still exist, the graph has a cycle or an unsatisfiable dependency.

Example graph:

```text
loadOrder
   |
   +----> getInventory ----+
   |                      +----> calculateQuote
   +----> getTaxRate ------+
```

The waves are `[loadOrder]`, `[getInventory, getTaxRate]`, `[calculateQuote]`. No step runs before its required input data is ready.

## Checking Conflicts Before Scheduling

A helper can test intersection between resource sets:

```java
private boolean intersects(Set<ResourceKey> left, Set<ResourceKey> right) {
    return left.stream().anyMatch(right::contains);
}

private boolean conflicts(ToolAccessPlan a, ToolAccessPlan b) {
    return intersects(a.writes(), b.reads())
            || intersects(a.writes(), b.writes())
            || intersects(b.writes(), a.reads());
}
```

`conflicts(...)` only indicates that two calls must not run concurrently under the current access plan. It does not by itself decide which call must run first. Edge direction must come from a business policy or defined workflow. If policy cannot determine order, reject the batch or transition to a new conversation turn to obtain an explicit decision.

Do not automatically add edges based on model output position merely to turn the graph into a DAG. That can produce a technically valid order that is wrong for the business domain. Also detect cycles, such as A waiting for B while B waits for A; in that case no wave can start.

## Example of Parallel Coordination Inside a Business Tool

If independent steps are known in advance by the business domain, the simplest approach is to keep a single tool method and run service calls in parallel inside it. For example, after reading an order to obtain its SKU and address, the application can fetch inventory and tax rates concurrently.

```java
@Component
public class QuoteTools {

    private final OrderService orderService;
    private final InventoryService inventoryService;
    private final TaxService taxService;
    private final QuoteService quoteService;
    private final Executor quoteExecutor;

    public QuoteTools(
            OrderService orderService,
            InventoryService inventoryService,
            TaxService taxService,
            QuoteService quoteService,
            @Qualifier("quoteExecutor") Executor quoteExecutor) {
        this.orderService = orderService;
        this.inventoryService = inventoryService;
        this.taxService = taxService;
        this.quoteService = quoteService;
        this.quoteExecutor = quoteExecutor;
    }

    @Tool(description = "Calculate order quote after checking inventory and tax")
    public QuoteSummary calculateQuote(
            String orderId,
            ToolContext toolContext) {

        String tenantId = requireTenantId(toolContext);

        // Dependent step: must read order first to get SKU and shipping address.
        Order order = orderService.getVisibleOrder(tenantId, orderId);

        // The next two steps only read separate resources and do not need each other's output.
        CompletableFuture<InventoryAvailability> inventoryFuture =
                CompletableFuture.supplyAsync(
                        () -> inventoryService.getAvailability(
                                tenantId, order.sku()),
                        quoteExecutor);

        CompletableFuture<TaxRate> taxFuture =
                CompletableFuture.supplyAsync(
                        () -> taxService.getRate(
                                tenantId, order.destination()),
                        quoteExecutor);

        CompletableFuture.allOf(inventoryFuture, taxFuture).join();

        return quoteService.calculate(
                order,
                inventoryFuture.join(),
                taxFuture.join());
    }

    private String requireTenantId(ToolContext context) {
        Object value = context.getContext().get("tenantId");
        if (!(value instanceof String tenantId) || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant context.");
        }
        return tenantId;
    }
}
```

`Order`, `InventoryAvailability`, `TaxRate`, `QuoteSummary`, and the services are illustrative business types. `ToolContext` is used to retrieve the authenticated tenant; the tenant is passed explicitly to services running on the executor. Do not rely on `SecurityContextHolder` or transaction ThreadLocals propagating automatically to worker threads.

The executor should enforce bounded concurrency and queue capacity:

```java
@Configuration(proxyBeanMethods = false)
public class ToolExecutorConfiguration {

    @Bean("quoteExecutor")
    ThreadPoolTaskExecutor quoteExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("quote-tool-");
        return executor;
    }
}
```

Do not use an unbounded executor or `parallelStream()` on the common pool for every tool call. Bound threads, queues, timeouts, and per-downstream-service concurrency so one AI request cannot exhaust the entire application's resources.

This example preserves Spring AI's default tool loop. A single tool callback coordinates two independent queries inside the service. This approach is typically much less complex than replacing `ToolCallingManager` solely to run multiple callbacks in parallel.

## When You Need to Run Multiple ToolCallbacks in the Same Batch

If the application wants to schedule multiple `AssistantMessage.ToolCall` instances in parallel, it needs an orchestration layer that receives the call list, resolves callbacks from the request's permitted set, builds the access plan, and runs each wave. `ToolCallback` provides `call(String)` and the `call(String, ToolContext)` overload; the result is a string sent back to the model. Each tool response must keep the exact `id` and `name` of the original call.

An execution skeleton for a single wave can use `CompletableFuture`:

```java
List<CompletableFuture<IndexedToolResult>> futures = readyWave.stream()
        .map(plan -> CompletableFuture.supplyAsync(
                () -> invokeTool(plan, toolContext),
                toolExecutor))
        .toList();

CompletableFuture.allOf(
        futures.toArray(CompletableFuture[]::new)).join();

for (CompletableFuture<IndexedToolResult> future : futures) {
    IndexedToolResult result = future.join();
    resultsByOriginalIndex.set(result.originalIndex(), result.response());
}
```

`invokeTool(...)` invokes the previously resolved and validated callback:

```java
private IndexedToolResult invokeTool(
        PlannedToolCall plan,
        ToolContext toolContext) {

    String result;
    try {
        result = plan.callback().call(
                plan.toolCall().arguments(),
                toolContext);
    }
    catch (ToolExecutionException ex) {
        result = exceptionProcessor.process(ex);
    }

    ToolResponseMessage.ToolResponse response =
            new ToolResponseMessage.ToolResponse(
                    plan.toolCall().id(),
                    plan.toolCall().name(),
                    result == null ? "" : result);

    return new IndexedToolResult(plan.originalIndex(), response);
}
```

`PlannedToolCall`, `IndexedToolResult`, `resultsByOriginalIndex`, `toolContext`, `toolExecutor`, and `exceptionProcessor` belong to the custom orchestrator. This is an illustrative skeleton for running one wave, not a built-in concurrency toggle on `DefaultToolCallingManager`.

After all waves complete, build `ToolResponseMessage` in the original order of assistant tool calls, not the order futures completed:

```java
ToolResponseMessage responseMessage = ToolResponseMessage.builder()
        .responses(resultsByOriginalIndex)
        .build();
```

Then the custom manager builds a `ToolExecutionResult` containing the prior history, the assistant message with tool calls, and the tool response message. When continuing to call the model, preserve the link between each tool call ID and its tool response. With multiple tools in a batch, `returnDirect` is true only if all executed tools have `returnDirect = true` metadata and no call was denied.

A complete custom `ToolCallingManager` must also preserve Spring AI's other responsibilities: checking confirmation before running any call in the batch, enforcing the tool callback allowlist, passing `ToolContext`, enforcing per-tool/total call limits, exception processing, observation/tracing, and building conversation history. Do not replace the default implementation with a simple `CompletableFuture` loop that drops these policies.

## Handling Errors and Side Effects When a Wave Runs Concurrently

When a wave has multiple futures, one task can succeed while another fails. There is no automatic transaction spanning threads just because they belong to the same tool batch. If one callback has already written data successfully and another callback times out, canceling the future does not automatically roll back the side effect that already happened.

Decide your policy before implementing:

- **Read-only wave:** collect success/error results; individual read calls may be retried if freshness and quotas permit.
- **Wave with writes:** only run in parallel if resources are independent and services support idempotency; record each operation's status.
- **Batch requiring all-or-nothing:** use a transaction or proper business-level workflow/compensation. Do not assume `CompletableFuture.allOf()` creates a distributed transaction.
- **One future fails:** stop subsequent dependent waves; do not launch next steps based on incomplete results.
- **Timeout:** determine whether the operation committed before retrying; a timeout does not prove the downstream service did not execute it.
- **Cancellation:** pass cancellation tokens/deadlines to the client if downstream supports them. `CompletableFuture.cancel(true)` does not guarantee external side effects stop.

If tasks in a wave are independent and one fails, the remaining results may still have completed. Keep results keyed by call ID to produce an accurate response or let the application handle partial failure state. Do not blindly re-run the entire batch.

## Keeping Context, Authorization, and Transactions Correct Across Thread Switches

When callbacks run on an executor, the execution thread may differ from the HTTP request thread. This affects thread-bound contexts:

- `ToolContext` must be passed explicitly to callbacks or downstream services. Spring AI's context map does not automatically become executor thread context.
- `SecurityContextHolder` is typically thread-bound; if services depend on Spring Security context, configure context propagation or pass authenticated principals/authorities explicitly in a controlled manner.
- JDBC/JPA transactions are typically thread-bound; do not assume two futures share the caller's transaction.
- Micrometer observation/tracing needs proper context propagation so traces do not break across executor handoffs.
- Mutable objects shared among callbacks must be thread-safe; prefer immutable DTOs/records and never share `EntityManager` or mutable persistence entities across tasks.

Authorization must be checked before scheduling and re-checked by services on every resource. Never let the model dictate tenant or user IDs. Every resource key in an access plan must carry an authenticated tenant/user scope.

## Concurrency Limits and Pressure on Downstream Systems

Concurrency lowers latency for one request while increasing concurrent load on downstream systems. If each AI request runs 8 tool calls, 100 concurrent requests can open hundreds of connections to a single service.

Apply these safeguards:

1. Limit the number of tool calls in a batch and the number of waves in a turn.
2. Use executors with bounded core/max pool sizes and bounded queue capacity.
3. Use a dedicated semaphore or bulkhead per downstream service.
4. Set per-service timeouts and an overall request deadline.
5. Limit result sizes to avoid holding excessive data in memory.
6. Apply per-tenant/user rate limiters if quotas are user-scoped.
7. Collect metrics on queue depth, active threads, latency, timeouts, and rejected tasks.

`DefaultToolCallingManager`'s tool-call count limits guard against runaway loops, but they are not concurrency limits. These two policies must be configured separately.

## Testing the Dependency Planner and Parallel Execution

Tests should not merely verify that futures run at the same time; they must prove the scheduler does not run operations with dependencies or resource conflicts in parallel.

| Test case | What to verify |
|---|---|
| Two read-only tools on independent resources | Placed in the same wave and allowed to run concurrently |
| One tool needs another tool's output | Dependent tool starts only after producer completes |
| Read–Write on the same resource | Not in the same wave; ordering comes from business policy |
| Write–Write on the same resource | Never run concurrently; planner rejects batch if ordering is missing |
| Two reads on the same resource needing a snapshot | Scheduler uses an appropriate snapshot/transaction or serializes per policy |
| Different tenants | Resource keys are tenant-scoped; no false dependencies or cross-tenant access |
| Non-existent dependency ID | Planner rejects before execution |
| Dependency graph has a cycle | Planner detects it and launches no tools |
| Two conflicting calls with no edge direction | Batch rejected due to ambiguous business order |
| One future fails | Dependent waves do not run; partial failure state is preserved |
| Results complete out of order | Tool responses remain sorted in original order with matching call IDs |
| Executor reaches capacity | Bounded queue/concurrency engages; requests are rejected or backpressured per policy |
| Timeout after side effect | No blind retry; idempotency/state checked first |
| Context on worker thread | Authenticated tenant/user propagated properly; not relying on implicit ThreadLocals |

A test can use `CountDownLatch` or `CyclicBarrier` to verify two independent tasks genuinely overlap. For dependent tasks, use an event log or mock service to verify the later task starts only after the earlier task finishes. Write a dedicated test verifying the planner rejects an ambiguous batch before any callback is invoked.

## Pre-Concurrency Checklist

1. Have you identified which resources each tool reads and writes?
2. Do resource keys include a trusted tenant/user scope?
3. Does any tool depend on another tool's output?
4. Are there read/write or write/write pairs on the same resource?
5. Is dependency direction explicitly defined by business policy?
6. Is the dependency graph free of cycles and dangling call references?
7. Is every conflicting pair ordered or rejected?
8. Are executor, queue, timeouts, and downstream concurrency bounded?
9. Are security context, transactions, and observations propagated properly across threads?
10. Are policies defined for partial failure, cancellation, retry, and idempotency?
11. Are tool responses returned with exact IDs and original ordering?
12. Do tests prove independent tools run concurrently and dependent tools run sequentially?

## Conclusion

To run multiple tools concurrently, the application must determine data dependencies and resource access before execution. Declare read/write resource sets per tool, build a dependency graph from trusted business rules, detect conflicts and cycles, and execute each topological layer with a bounded executor. Preserve tool response order and IDs, propagate authenticated context across threads, and handle partial failures and idempotency at the service layer. Spring AI 2.1.0 provides the tool calling loop and `ToolCallback`; dependency-aware parallel scheduling is the responsibility of the application's orchestration layer.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — tool calling architecture, `ToolCallingAdvisor`, `ToolDefinition`, and application execution responsibilities.
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html) — raw tool call responses, `ToolCallingManager`, and manual orchestration loop.
- [Spring AI 2.1.x — ToolCallback API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/ToolCallback.html) — synchronous callback contract with JSON input and `ToolContext`.
- [Spring AI 2.1.x — AssistantMessage.ToolCall API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/AssistantMessage.ToolCall.html) — ID, name, and arguments of each tool call.
- [Spring AI — DefaultToolCallingManager source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/model/tool/DefaultToolCallingManager.java) — current implementation iterates tool calls in list order and invokes callbacks sequentially; this is an implementation detail, not a public API concurrency guarantee.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html) — configuring executors, thread pools, and task bounds.
