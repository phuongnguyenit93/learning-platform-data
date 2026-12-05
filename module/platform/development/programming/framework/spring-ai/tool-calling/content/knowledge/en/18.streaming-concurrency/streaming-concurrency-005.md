# Distinguishing Multiple Tool Calls in One Turn from Parallel Execution

A model response can contain multiple tool calls. That means the model proposed multiple operations within the same response turn; it does not imply that the application will run those operations concurrently. In Spring AI, `parallelToolCalls` on some providers controls the model's ability to emit multiple calls in a single response, whereas `DefaultToolCallingManager` currently executes each call sequentially in list order via a synchronous loop.

To understand the behavior accurately, separate three concepts:

- **Multiple tool calls in one response:** a single `AssistantMessage` has multiple entries in `getToolCalls()`.
- **Concurrent/parallel execution:** the application starts multiple callbacks before earlier callbacks finish, typically via an executor or reactive mechanism.
- **Multiple tool rounds:** the model receives a batch's results, reasons further, and sends a new response with additional tool calls. These rounds are sequential because the later round needs results from the earlier round.

In the `SPRING_AI_TOOL_CALLING` module, the application is responsible for orchestrating and executing tools. Therefore, to reduce latency across multiple independent operations, you must explicitly decide where to introduce concurrency, bound resources, and preserve results mapped to the right tool-call IDs.

## 1. One Turn Can Contain Multiple Tool Calls

For example, the user asks: "Tell me the weather in Hanoi, Da Nang, and Can Tho." The model may return a single `AssistantMessage` containing three tool calls:

```text
AssistantMessage
  toolCall(id="call-1", name="getWeather", arguments={"city":"Hanoi"})
  toolCall(id="call-2", name="getWeather", arguments={"city":"Da Nang"})
  toolCall(id="call-3", name="getWeather", arguments={"city":"Can Tho"})
```

This is a batch of three requests. The application must return one result per call, preserve each ID, and assemble them into a `ToolResponseMessage`. Then, the entire batch's results are sent back to the model in the next iteration.

```mermaid
sequenceDiagram
    participant U as User
    participant M as Model
    participant S as Spring AI / ToolCallingManager
    participant T1 as getWeather Hanoi
    participant T2 as getWeather Da Nang
    participant T3 as getWeather Can Tho

    U->>M: Weather for 3 cities?
    M-->>S: AssistantMessage with 3 tool calls
    S->>T1: call-1
    T1-->>S: ToolResponse call-1
    S->>T2: call-2
    T2-->>S: ToolResponse call-2
    S->>T3: call-3
    T3-->>S: ToolResponse call-3
    S->>M: One ToolResponseMessage with 3 results
    M-->>U: Summary of weather for 3 cities
```

The diagram above depicts the ordering of the current `DefaultToolCallingManager`: each callback finishes before the next callback starts. A custom executor can overlap independent calls while still assembling the results into a single batch.

## 2. Distinguishing Batches, Concurrency, and Model Rounds

| Concept | What happens? | Example |
| --- | --- | --- |
| Multiple tool calls in one response | The model emits multiple requests in a single `AssistantMessage` | Fetching weather for three cities |
| Sequential execution | The second callback starts only after the first callback finishes | Hanoi completes before calling Da Nang |
| Concurrent execution | Multiple callbacks are submitted to an executor before waiting for results | Three weather calls run with overlapping execution time |
| Multiple model rounds | The model receives current results before deciding the next tool call | Look up order, then use the tracking number to look up shipment |

A batch can be executed sequentially or concurrently. Conversely, multiple model rounds remain sequential even when each individual batch runs concurrently: the model needs the previous batch's results to construct arguments for the next batch.

## 3. `parallelToolCalls` Controls the Model Side

Some model APIs, such as OpenAI Chat Completions, provide a `parallel_tool_calls` option (represented in the Spring AI OpenAI adapter as `parallelToolCalls`). This option lets the model return multiple tool calls in a single response when it deems appropriate.

It does not configure an executor, spawn threads, or make `ToolCallback.call(...)` run concurrently on its own. It only affects how the model is allowed to emit tool calls.

| Provider value | Meaning on the model side |
| --- | --- |
| `parallelToolCalls = true` | The model can return multiple tool calls in the same response if supported by the API/model and deemed appropriate |
| `parallelToolCalls = false` | Requests the model not to emit multiple parallel tool calls in a response, subject to provider support |
| Unset | Provider uses the API/model default |

This is a provider-specific option, not a universal property guaranteed on every `ChatOptions`. Check the adapter and model in use before configuring it. Some providers do not support it or interpret it differently.

**Request-side example:**

```yaml
spring:
  ai:
    openai:
      chat:
        parallel-tool-calls: true
```

This property name belongs to the OpenAI adapter. Setting it to `true` only allows the model to generate multiple calls in a response. If the application uses `DefaultToolCallingManager`, execution still follows the manager's implementation.

## 4. How Does DefaultToolCallingManager Execute a Batch?

`ToolCallingAdvisor` orchestrates the loop for `ChatClient`. When a response contains tool calls, the advisor forwards the response to `ToolCallingManager`. The manager resolves callbacks by name, executes them, and builds tool responses. Then the advisor sends the updated history back to the model.

In the current `DefaultToolCallingManager` implementation, batch handling iterates over `assistantMessage.getToolCalls()` with a `for` loop, invokes `toolCallback.call(...)` for each item, and appends the response only after that call returns. Therefore, calls within the same batch are processed sequentially.

```java
List<AssistantMessage.ToolCall> toolCalls = assistantMessage.getToolCalls();

for (int i = 0; i < toolCalls.size(); i++) {
    AssistantMessage.ToolCall toolCall = toolCalls.get(i);
    ToolCallback callback = resolveToolCallback(toolCallbacks, toolCall.name());

    String result = callback.call(toolCall.arguments(), toolContext);

    toolResponses.add(new ToolResponseMessage.ToolResponse(
            toolCall.id(), toolCall.name(), result));
}
```

The simplified snippet above illustrates the loop structure; it does not replace Spring AI's actual implementation. The key point is that each `call(...)` completes before the loop moves on to the next callback.

For example, with three tools taking 2, 3, and 2 seconds respectively:

```text
Sequential (2s + 3s + 2s):
0s      2s          5s      7s
| Tool 1 |  Tool 2   | Tool 3 |

Concurrent (independent calls):
0s      2s          3s
| Tool 1 |
| Tool 2 |-----------|
| Tool 3 |
```

Ideal concurrent duration is roughly the duration of the slowest call (3 seconds in the example). Actual duration also depends on pool size, network latency, downstream service limits, and resource contention.

Therefore, do not assume "the model returned multiple tool calls" means "Spring AI runs them in parallel." To change execution behavior, the application needs a dedicated concurrency strategy or a composite tool aggregating independent operations.

### Differences Between Spring AI 1.x and 2.x

In Spring AI 1.x, the tool execution loop was embedded inside each `ChatModel` implementation. Starting in Spring AI 2.x, the loop moved to `ToolCallingAdvisor` in `ChatClient`; calling `ChatModel` directly simply returns responses containing tool calls for the application to orchestrate. This change affects where custom orchestration lives, but does not turn `parallelToolCalls` into an executor configuration. Inspect the source of your exact pinned dependency version before relying on `DefaultToolCallingManager` implementation details.

## 5. Identifying Which Calls Are Truly Independent

Not all tool calls in the same response are safe to run concurrently. Only fan out when operations do not depend on each other's outputs and do not contend over state that must be serialized.

Examples safe to run concurrently:

- Reading weather across multiple cities.
- Fetching a customer profile, invoices, and support history when the three sources are independent.
- Querying prices from multiple independent suppliers.

Examples requiring sequential execution or dedicated coordination:

- Creating an order and then using the new `orderId` to create a shipment.
- Reading an account balance and then executing a transaction based on that balance.
- Updating a record's state and then calling another tool that relies on the new state.
- Two write operations targeting the same account, order, or inventory item.

```mermaid
flowchart TD
    A[Receive list of tool calls] --> B[Analyze dependencies and side effects]
    B --> C{Independent calls?}
    C -- Yes --> D[Submit to bounded executor]
    C -- No --> E[Split into ordered stages]
    D --> F[Collect all results]
    E --> G[Run earlier stage]
    G --> H[Read results and build next stage]
    H --> F
    F --> I[Assemble ToolResponse in original call order]
    I --> J[Send history back to model]
```

The model may propose multiple calls in one response, but the application must still verify business constraints. Never treat the model emitting a batch as proof that the operations are independent.

## 6. Simple Approach: A Composite Tool Running Internal Fan-Out

If operations always belong to a single composite business action, you can create a single tool. The tool callback uses an executor to call multiple independent services, awaits the results, and returns an aggregated DTO. This keeps `DefaultToolCallingManager` unchanged; the manager only needs to execute one callback.

Example of a tool building a customer overview from three read sources:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Component;

@Component
class CustomerOverviewTools {

    private final CustomerService customerService;
    private final InvoiceService invoiceService;
    private final SupportService supportService;
    private final Executor toolExecutor;

    CustomerOverviewTools(
            CustomerService customerService,
            InvoiceService invoiceService,
            SupportService supportService,
            Executor toolExecutor) {
        this.customerService = customerService;
        this.invoiceService = invoiceService;
        this.supportService = supportService;
        this.toolExecutor = toolExecutor;
    }

    @Tool(description = "Aggregate profile, recent invoices, and support tickets for a customer")
    CustomerOverview getCustomerOverview(
            String customerId,
            ToolContext toolContext) {

        String tenantId = (String) toolContext.getContext().get("tenantId");
        if (tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException("Missing authenticated tenant");
        }

        CompletableFuture<Customer> customer = CompletableFuture.supplyAsync(
                () -> customerService.find(customerId, tenantId), toolExecutor);

        CompletableFuture<List<Invoice>> invoices = CompletableFuture.supplyAsync(
                () -> invoiceService.findRecent(customerId, tenantId), toolExecutor);

        CompletableFuture<List<SupportTicket>> tickets = CompletableFuture.supplyAsync(
                () -> supportService.findOpenTickets(customerId, tenantId), toolExecutor);

        try {
            CompletableFuture.allOf(customer, invoices, tickets).join();
            return new CustomerOverview(customer.join(), invoices.join(), tickets.join());
        }
        catch (CompletionException exception) {
            throw new CustomerOverviewUnavailableException(
                    "Unable to aggregate customer overview right now", exception.getCause());
        }
    }
}
```

`Customer`, `Invoice`, `SupportTicket`, `CustomerOverview`, and the services are application-defined business types. The example assumes the three operations are read-only and can run independently. `ToolContext` provides the tenant authenticated by the application; services must still enforce access control on each resource.

Creating a bounded executor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.Executor;

@Configuration(proxyBeanMethods = false)
class ToolExecutorConfiguration {

    @Bean
    Executor toolExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("tool-io-");
        return executor;
    }
}
```

Do not use `ForkJoinPool.commonPool()` by default for all tool I/O in a loaded application. A dedicated executor caps concurrency, isolates tool work, and makes queue/thread settings explicit. Pool sizing should be balanced against connection pools, API quotas, and concurrent request volume.

A composite tool fits when those pieces of data are always used together. If the model needs to choose tools individually, needs per-call auditing, or needs separate approvals, keep separate tools and use an appropriate batch orchestration strategy.

## 7. Running Separate Tool Calls Concurrently

To run separate callbacks sent by the model in a single `AssistantMessage`, you need to replace or extend the batch execution step. With manual orchestration, the application can:

1. Retrieve the list of `AssistantMessage.ToolCall` items in original order.
2. Resolve all callbacks, check for duplicate/missing names, and verify permissions for each call.
3. Check confirmation, tool-call limits, and business preconditions before launching any task.
4. Submit each independent call to a bounded executor.
5. Collect results using an all-settled strategy or a defined error policy.
6. Assemble `ToolResponse` entries in original order, not completion order.
7. Append `AssistantMessage` and `ToolResponseMessage` to conversation history and call the model again.

Fan-out/fan-in pattern:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.model.tool.ToolExecutionResult;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.util.StringUtils;

record IndexedToolResponse(
        int index,
        ToolResponseMessage.ToolResponse response) {
}

List<AssistantMessage.ToolCall> calls = assistantMessage.getToolCalls();
List<CompletableFuture<IndexedToolResponse>> futures = new ArrayList<>();

for (int i = 0; i < calls.size(); i++) {
    final int index = i;
    final AssistantMessage.ToolCall call = calls.get(i);

    futures.add(CompletableFuture.supplyAsync(() -> {
        ToolCallback callback = callbackRegistry.get(call.name());
        String arguments = StringUtils.hasText(call.arguments())
                ? call.arguments() : "{}";

        String result = executeWithApplicationErrorPolicy(callback, arguments, toolContext);

        return new IndexedToolResponse(index,
                new ToolResponseMessage.ToolResponse(call.id(), call.name(), result));
    }, toolExecutor).handle((outcome, failure) -> {
        if (failure == null) {
            return outcome;
        }

        Throwable cause = failure instanceof CompletionException && failure.getCause() != null
                ? failure.getCause() : failure;
        if (cause instanceof Error error) {
            throw error;
        }

        String safeResult = toolFailureMapper.toSafeToolResult(call.name(), cause);
        return new IndexedToolResponse(index,
                new ToolResponseMessage.ToolResponse(call.id(), call.name(), safeResult));
    }));
}

CompletableFuture.allOf(futures.toArray(CompletableFuture[]::new)).join();

List<ToolResponseMessage.ToolResponse> orderedResponses = futures.stream()
        .map(CompletableFuture::join)
        .sorted(Comparator.comparingInt(IndexedToolResponse::index))
        .map(IndexedToolResponse::response)
        .toList();

ToolResponseMessage responseMessage = ToolResponseMessage.builder()
        .responses(orderedResponses)
        .build();

List<Message> history = new ArrayList<>(prompt.getInstructions());
history.add(assistantMessage);
history.add(responseMessage);

boolean returnDirect = calls.stream().allMatch(call ->
        callbackRegistry.get(call.name()).getToolMetadata().returnDirect());

ToolExecutionResult executionResult = ToolExecutionResult.builder()
        .conversationHistory(history)
        .returnDirect(returnDirect)
        .build();
```

This is the core fan-out/fan-in logic, not a complete `ToolCallingManager`. `callbackRegistry`, `executeWithApplicationErrorPolicy`, `toolContext`, and `toolExecutor` belong to the application. When implementing a custom manager, preserve the responsibilities provided by `DefaultToolCallingManager`: tool resolution, call limits, confirmation, exception processing, `returnDirect`, metrics/observation, ToolContext, and duplicate tool name checks.

In production implementations, resolve and validate all callbacks before submitting the first task to the executor. Use an immutable per-request registry so each task invokes the validated callback. If a callback is missing or names collide, fail before any side effect starts.

In the example, `handle(...)` converts each future's failure into a safe result via `toolFailureMapper` so the batch can collect results in an all-settled fashion. `toolFailureMapper` is application-defined: it can return a filtered business error or rethrow an error that policy requires to halt execution. JVM `Error` is rethrown immediately. If the mapper throws, `allOf().join()` may throw `CompletionException`; the application must record partial outcomes and handle any completed side effects. `returnDirect` in the example is only true when all callbacks allow direct return and no call was denied; a custom executor must account for policy decisions as well.

## 8. Preserving Tool Response Order

Concurrent callbacks can complete in any order. The model still needs results bound to the exact tool-call IDs. Do not use completion order as the response order.

For example, the model requests A, B, C in order, but C finishes first and A finishes last:

| Call | Model request order | Completion order | Position in ToolResponseMessage |
| --- | ---: | ---: | ---: |
| A | 1 | 3 | 1 |
| B | 2 | 2 | 2 |
| C | 3 | 1 | 3 |

Keep an index for each call and sort results by index before building `ToolResponseMessage`. Also preserve each call's `id()` and `name()` when creating `ToolResponse`. Do not generate new IDs or merge results of two calls with the same name into a single response.

## 9. Managing Errors per Call

When running sequentially, an unhandled exception can halt the loop before later calls run. With concurrency, other calls may have already finished before one call fails. The application must select an appropriate strategy:

| Strategy | Behavior | When suitable |
| --- | --- | --- |
| All-settled | Wait for all tasks to finish; each call returns a success or error result | Independent operations where the model can process partial results |
| Fail-fast | On critical errors, abort the batch and report failure to caller | Operations must succeed together or an error makes continuing unsafe |
| Partial result | Return completed results and mark remaining calls failed/canceled | Dashboards or aggregations that tolerate missing data |

Do not treat canceling a `CompletableFuture` as a guarantee that side effects stopped. An HTTP request may already have reached the server; a transaction may have committed before the thread was interrupted. For write operations, use idempotency keys, execution state tracking, and compensating actions if required by the domain.

Example error handling for a single task:

```java
String executeWithApplicationErrorPolicy(
        ToolCallback callback,
        String arguments,
        ToolContext toolContext) {
    try {
        return callback.call(arguments, toolContext);
    }
    catch (ToolExecutionException exception) {
        // Use the application's configured ToolExecutionExceptionProcessor.
        return toolExecutionExceptionProcessor.process(exception);
    }
}
```

If the processor is configured to throw exceptions rather than return strings, the future completes exceptionally. The batch layer must decide whether to halt or map that error into a safe result according to policy. Never catch every `Throwable` and return a fake "success"; JVM errors such as `OutOfMemoryError` must be handled at the appropriate system level.

## 10. Limits to Enforce When Running Concurrently

### Bounded Concurrency and Backpressure

Do not spawn unbounded threads per tool call. If 100 requests simultaneously ask for 5 tools each, the application could create 500 concurrent tasks. Use bounded pools, bounded queues, timeouts, and per-dependency rate limits. When the queue is full, return a recoverable overload error or reject requests early.

### Thread Safety of Callbacks and Services

Tool callbacks are often singleton Spring beans. If multiple tasks invoke the same callback concurrently, mutable fields inside the callback must be synchronized or eliminated. Avoid storing arguments, user IDs, or invocation results in bean fields.

### ToolContext and Security Context

Each task must receive the exact context of its request. Do not pass tenant/user data via custom `ThreadLocal` variables and hope the executor inherits them automatically. Build context from authenticated data, share only immutable/thread-safe values, and ensure a task's tenant never leaks across requests.

### Transactions and Persistence Context

Standard Spring transactions are thread-bound. Three tasks running on three threads do not automatically participate in the same transaction. Never share the same JPA `EntityManager` or transaction-scoped objects across tasks. If operations require atomicity, design a single business transaction or use a saga/outbox pattern instead of arbitrary parallel execution.

### Dependency Quotas and Connection Pools

Concurrency can reduce single-request latency while increasing request bursts against databases, MCP servers, or external APIs. Cap concurrency per dependency, not just across the global pool. If an API enforces 10 requests/second, opening 50 threads causes 429 errors instead of higher throughput.

### Timeouts and Deadlines

Set a deadline for the whole batch and timeouts for individual calls. Subtract elapsed time from the remaining budget before invoking dependencies. A call timeout should be reflected in the corresponding `ToolResponse` or fail the batch according to policy; never let the model wait indefinitely.

## 11. ToolContext, Observation, and Tracing

In Spring AI, `ToolContext` is passed to the callback when the manager executes it. When creating a custom executor, propagate context to every invocation. Do not put tenant IDs, principals, or credentials inside model-generated JSON arguments.

Each task should have a child trace/span tagged with the tool name and tool-call ID. Spring AI creates tool execution observations by default in `DefaultToolCallingManager`; if you replace the manager or invoke callbacks directly, the application must emit equivalent observations to preserve dashboards and distributed tracing. When running via an executor, configure context propagation appropriately for Micrometer Observation, tracing, and MDC.

Do not record raw arguments or sensitive results in span attributes by default. Use tool name, outcome, duration, correlation ID, and sanitized error categories.

## 12. Confirmation and returnDirect in Batches

In Spring AI 2.1.0, `ToolCallConfirmationPolicy` is evaluated before the batch executes. If at least one call requires user confirmation, `DefaultToolCallingManager` pauses the entire batch before executing any call. The application must collect decisions for each tool call before resuming. A custom concurrent executor must uphold the same rule: do not launch other calls in the batch while any call is still awaiting confirmation.

`returnDirect` is also a batch-level property. If the model requests multiple calls in one response, results are returned directly to the caller only when all callbacks have `returnDirect = true`. If any call does not have this flag enabled, batch results go back to the model for synthesis. If any call is denied, do not treat the batch as a complete direct result.

## 13. Tool-Call Limits Are Not Concurrency Limits

Spring AI 2.1 provides limits on the number of tool calls per turn to prevent expensive loops. The current defaults in `DefaultToolCallingManager` are at most 40 calls per tool and 150 total calls in a turn. These can be configured via builder or properties.

```java
ToolCallingManager manager = ToolCallingManager.builder()
        .maxCallsPerTool(20)
        .maxTotalToolCalls(60)
        .onLimitExceeded(ToolCallLimitBehavior.RETURN_ERROR_RESPONSE)
        .build();
```

These limits control total calls within a turn, not the number of tasks running concurrently. If you implement concurrency, you still need a semaphore, bounded executor, or bulkhead to control active concurrent invocations.

## 14. Streaming: Execute Only Complete Tool Calls

During streaming, some providers send tool names and arguments across multiple deltas. A partial `ToolCallPart` is merely an argument fragment, typically not yet valid JSON, and must not be treated as a complete tool call.

Spring AI marks these parts as partial. `AssistantMessage.getToolCalls()` and `hasToolCalls()` ignore partial parts; `ToolCallingManager` receives only complete tool calls in the aggregated response. Thus:

- The UI can show progress while the model is constructing a tool call.
- Do not invoke callbacks per delta.
- Wait for the complete response before building the batch and deciding sequential vs. concurrent execution.
- When using manual streaming, aggregate chunks using Spring AI's aggregator before dispatching.

Do not execute partial arguments and then re-execute when the remaining fragments arrive. That can cause duplicate side effects or execute a truncated request.

## 15. When to Choose Which Approach?

| Scenario | Recommended approach |
| --- | --- |
| Few tools, fast execution, simple behavior needed | Use `ChatClient` and default `ToolCallingAdvisor`; accept sequential execution in the current manager |
| A business action aggregates multiple independent read sources | Create a composite `@Tool` and use a bounded executor internally |
| Model needs to pick individual tools, per-call audit/approval, and concurrent batch execution | Drive the loop manually or implement a custom `ToolCallingManager` with fan-out/fan-in |
| Tools depend on each other's outputs | Split into multiple model rounds or execute via DAG/stages |
| Tools have side effects on the same resource | Serialize by resource key or use locking/idempotency mechanisms |
| Provider does not support multiple tool calls in one response | Let the model invoke each tool across separate rounds or use a composite tool |

Do not write a custom manager just to shave off a few milliseconds if a composite tool solves the problem. A custom manager must replicate many important Spring AI responsibilities and requires thorough testing.

## 16. Testing Concurrency and Batch Integrity

Tests must verify both relative concurrency behavior and data contracts. Avoid tests relying solely on `Thread.sleep()`, which are prone to flakiness. Use latches/barriers or fake services with controllable completion timing.

| Test case | What to verify |
| --- | --- |
| One response with multiple calls | Exactly one result exists per tool-call ID |
| Default manager | Callbacks execute in list order under the current implementation |
| Parallel executor | Two independent tasks have overlapping execution windows |
| Results finish out of order | ToolResponse preserves original call order and exact IDs |
| One task raises a business error | Error result maps to the right call; other tasks follow policy |
| One task raises a system error | Batch saves partial outcomes or aborts per fail-fast policy |
| Mixed returnDirect | Does not return directly if any tool does not enable `returnDirect` |
| Confirmation | No task runs before the batch has all decisions |
| ToolContext | Each task receives the request's exact principal/tenant |
| Executor overloaded | Bounded queue/pool engages; overload errors are handled cleanly |
| Timeout/cancel | Does not assume side effects rolled back when futures are canceled |
| Concurrent requests | No mutable state leaks across invocations or tenants |
| Streaming partials | No callback runs from an incomplete delta |

Example test idea for preserving order:

```java
assertThat(orderedResponses)
        .extracting(ToolResponseMessage.ToolResponse::id)
        .containsExactly("call-1", "call-2", "call-3");
```

This test example assumes `orderedResponses` came from a batch with those three calls in order. Another test should use `CountDownLatch` to prove two callbacks can enter the execution region concurrently before either is released to finish.

## 17. Safe Implementation Workflow

1. Check whether the provider/model supports returning multiple tool calls in a single response.
2. Review whether tools in the batch are independent in terms of data and side effects.
3. Keep the sequential manager if concurrency does not provide a clear benefit.
4. If only aggregating multiple read sources, build a composite tool with a bounded executor.
5. If separate callbacks must execute concurrently, implement fan-out/fan-in in custom orchestration while preserving all manager responsibilities.
6. Bound pools, queues, per-dependency concurrency, timeouts, and rate limits.
7. Preserve tool-call IDs and response order; explicitly define all-settled, fail-fast, or partial result semantics.
8. Enforce confirmation, permissions, and limits before starting tasks.
9. Use idempotency and execution state tracking for writes; do not rely on future cancellation for rollback.
10. Test batches, errors, ordering, ToolContext, streaming, and concurrent load.

Multiple tool calls in one response merely describe how the model groups requests. Parallel execution is an orchestration choice made by the application. Distinguishing these two layers lets teams keep predictable default execution while adding bounded concurrency for independent batches without losing tool response order, access controls, or business consistency.

## References

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI — ToolCallingChatOptions API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/model/tool/ToolCallingChatOptions.html)
- [Spring AI — DefaultToolCallingManager source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/model/tool/DefaultToolCallingManager.java)
- [Spring AI — OpenAiChatOptions source](https://github.com/spring-projects/spring-ai/blob/main/models/spring-ai-openai/src/main/java/org/springframework/ai/openai/OpenAiChatOptions.java)
