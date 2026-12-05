# Advisor Order and Components Inside vs. Outside the Loop

When using tool calling with `ChatClient`, a single user request can produce multiple model invocation turns: the model requests a tool, the application executes the tool, the result is sent back to the model, and the model continues until it generates a final answer. From Spring AI 2.0 onward, `ToolCallingAdvisor` manages this cycle directly within the advisor chain. Therefore, advisor order determines which advisors run once for the entire request and which run again on each iteration of the tool-calling loop.

To position advisors properly, think of `ToolCallingAdvisor` as the loop boundary. Advisors with a lower order than the boundary run outside; advisors with a higher order sit after the boundary and run on every iteration. This distinction directly affects how memory is loaded/saved, how RAG executes, and how logging, metrics, and prompt augmentation behave.

## First, Distinguish Spring AI 1.x and 2.0+

The tool-calling architecture changed substantially between these two release lines. You cannot apply the same advisor-order interpretation to both.

| Version | Where does the tool-calling loop live? | Can advisors run between tool-call iterations? |
| --- | --- | --- |
| Spring AI 1.0.x | Inside each `ChatModel` implementation, using `ToolCallingManager` | No. `ChatClient`'s advisor chain wraps a single `ChatModel` call; internal model calls occur inside that call. |
| Spring AI 2.0 onward | In the advisor chain, managed by `ToolCallingAdvisor` | Yes. Advisors positioned after `ToolCallingAdvisor` are invoked again as it loops across iterations. |

In Spring AI 1.x, `ChatModel` checked responses for tool calls itself, asked `ToolCallingManager` to run callbacks, appended results to history, and called the model again. `ChatClient` advisors saw only the request entering `ChatModel` and the response after the entire internal loop finished. Observing individual turns in 1.x required user-controlled tool execution or a custom orchestrator.

Starting in Spring AI 2.0, `ToolCallingAdvisor` brings the loop into the advisor chain. `ChatClient` auto-registers this advisor when tools are present, unless the application disables auto-registration. When calling `ChatModel` directly in the new architecture, the model returns a raw response that may contain tool calls; the caller must execute tools and invoke the model again manually, or use `ChatClient` for the automatic loop.

The remainder focuses on Spring AI 2.0+'s `ToolCallingAdvisor` model. When maintaining a Spring AI 1.x project, use the comparison above to understand why advisor order cannot place an advisor between internal `ChatModel` calls.

## The Loop Managed by ToolCallingAdvisor

`ToolCallingAdvisor` is a recursive advisor. It invokes the portion of the advisor chain positioned after it, inspects the model response, executes any tool calls, and re-invokes that downstream sub-chain with the updated history. The cycle ends when the response no longer has eligible tool calls, or when a termination condition such as a `returnDirect` tool applies.

A typical cycle:

1. `ChatClient` builds the request and starts the advisor chain.
2. Outer advisors prepare the request, such as loading memory or inspecting metadata.
3. `ToolCallingAdvisor` begins the loop and calls advisors positioned after it.
4. The framework's terminal advisor sends the prompt to `ChatModel`.
5. If the model returns tool calls, `ToolCallingAdvisor` forwards the requests to `ToolCallingManager`.
6. `ToolCallingManager` resolves `ToolCallback`, executes the callback, and collects the result.
7. `ToolCallingAdvisor` appends the tool call request and result to history, then invokes the downstream advisor sub-chain again.
8. When the model returns an answer with no tool calls, `ToolCallingAdvisor` ends the loop and returns the response to outer advisors.

```mermaid
sequenceDiagram
    actor User as User
    participant Client as ChatClient
    participant Outer as Advisor outside loop
    participant Loop as ToolCallingAdvisor
    participant Inner as Advisor inside loop
    participant Model as ChatModel
    participant Manager as ToolCallingManager
    participant Callback as ToolCallback

    User->>Client: Send request
    Client->>Outer: ChatClientRequest
    Outer->>Loop: Prepared request
    Loop->>Inner: Iteration 1
    Inner->>Model: Prompt + tool definitions
    Model-->>Inner: Tool call
    Inner-->>Loop: ChatClientResponse
    Loop->>Manager: Execute tool call
    Manager->>Callback: Invoke callback
    Callback-->>Manager: Tool result
    Manager-->>Loop: ToolExecutionResult
    Loop->>Inner: Iteration 2 + tool history
    Inner->>Model: Updated prompt
    Model-->>Inner: Final answer
    Inner-->>Loop: Final response
    Loop-->>Outer: Final response
    Outer-->>Client: ChatClientResponse
    Client-->>User: Answer
```

`ToolCallingAdvisor` is the boundary between the two advisor zones. `ToolCallingManager` and `ToolCallback` are called inside the cycle, between two model invocations. They are not advisors in the chain, but execution components used by the loop.

## The Order Rule: Lower Is Outside, Higher Is Inside

Spring AI's advisor chain is sorted by `getOrder()`:

- A lower order value has higher precedence and processes the request earlier.
- The advisor chain behaves like a stack: an advisor entered earlier handles the response last.
- If two advisors share the same order, execution order is not guaranteed.

In Spring AI 2.0+, `ToolCallingAdvisor` defaults to order `Ordered.HIGHEST_PRECEDENCE + 300`. Because it builds a sub-chain containing only advisors after it, positions split as follows:

| Relative order | Position | Behavior |
| --- | --- | --- |
| Lower than `ToolCallingAdvisor` | Outside the loop | Runs once before the loop; processes the final response after the loop ends. |
| Equal to `ToolCallingAdvisor` | Avoid using | Ordering is non-deterministic when advisors share the same order. |
| Higher than `ToolCallingAdvisor` | Inside the loop | Runs again on every iteration of the tool-calling loop. |

Example using default offsets:

```java
Ordered.HIGHEST_PRECEDENCE + 200  // advisor outside the loop
Ordered.HIGHEST_PRECEDENCE + 300  // default ToolCallingAdvisor
Ordered.HIGHEST_PRECEDENCE + 400  // advisor inside the loop
```

`HIGHEST_PRECEDENCE` is the lowest integer value (`Integer.MIN_VALUE`). Thus `+200` is lower than `+300`, and `+400` is higher than `+300`. Do not misread these numbers as higher numbers running first; in Spring `Ordered`, smaller numbers have higher precedence.

An outer advisor can modify the prompt before the loop begins and process the final outcome after the loop finishes. An inner advisor receives each iteration's request/response; it can observe individual model invocations, inject per-round data, or record per-round metrics.

## Which Components Are Inside and Outside the Loop?

| Component | Typical position | Reason |
| --- | --- | --- |
| `ChatClient` request and response | Wraps the entire chain | Represents a single application interaction turn. |
| Advisors with order lower than `ToolCallingAdvisor` | Outside | Prepare the request once and process the final response once. |
| `ToolCallingAdvisor` | Loop boundary | Decides when to execute tool calls and trigger the next iteration. |
| Advisors with order higher than `ToolCallingAdvisor` | Inside | Re-invoked for each model iteration. |
| Terminal advisor sending requests to `ChatModel` | Inside | Each iteration requires a model call. |
| `ToolCallingManager` | Inside, between model iterations | Resolves and executes tool calls from responses. |
| `ToolCallback` | Inside, when tool calls occur | Runs tool logic and returns results to the manager. |
| `ChatMemory` | Depends on memory advisor order | Can load/save only the final exchange or handle full tool transcripts per iteration. |

Not every request executes multiple iterations. If the model answers directly, inner advisors run only once. If the model calls tools across multiple consecutive turns, inner advisors are re-invoked on each model turn. If a tool sets `returnDirect = true`, the loop can stop right after that tool returns its result.

## Outer Advisor: Load Memory Once, Save Final Result

`MessageChatMemoryAdvisor` defaults to order `Ordered.HIGHEST_PRECEDENCE + 200`, which is lower than `ToolCallingAdvisor`'s default order of `+300`. Therefore, the default memory advisor sits outside the loop.

Behavior of outer memory:

1. Loads conversation history before the model is called the first time.
2. Passes the history-enriched prompt into the tool-calling loop.
3. Does not see intermediate tool-call requests and tool responses.
4. Once the loop completes, saves the user message and final assistant response.

In this setup, `ToolCallingAdvisor` manages intermediate history internally within the loop. This fits when your memory repository does not need to store specialized messages like `AssistantMessage` with tool calls and `ToolResponseMessage`.

Example configuring memory outside the loop:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;

@Configuration
class ChatClientConfiguration {

    @Bean
    ChatClient chatClient(ChatModel chatModel, ChatMemory chatMemory) {
        var memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
                .order(Ordered.HIGHEST_PRECEDENCE + 200)
                .build();

        var toolCallingAdvisor = ToolCallingAdvisor.builder()
                .advisorOrder(Ordered.HIGHEST_PRECEDENCE + 300)
                .build();

        return ChatClient.builder(chatModel)
                .defaultAdvisors(memoryAdvisor, toolCallingAdvisor)
                .build();
    }
}
```

This explicit configuration makes the order boundary visible. In Spring Boot applications, `ChatClient` normally auto-registers `ToolCallingAdvisor` when tools are used; most apps do not need to construct it manually if defaults suffice. When configuring manually, ensure only one `ToolAdvisor` exists in the chain.

The example uses `MessageChatMemoryAdvisor`'s `.order(...)` builder API in Spring AI 2.1. Some 2.0 releases named this builder method `.advisorOrder(...)`. Use the method name matching your project's minor version; the order comparison rule against `ToolCallingAdvisor` stays the same.

## Inner Advisor: Observing Each Iteration

Place an advisor with an order higher than `ToolCallingAdvisor` when logic must execute on each model call iteration. For example, an audit advisor can record iteration count, model call duration, number of returned tool calls, or status after each turn completes.

```java
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.core.Ordered;

public final class IterationAuditAdvisor implements CallAdvisor {

    private final ToolIterationAudit audit;

    public IterationAuditAdvisor(ToolIterationAudit audit) {
        this.audit = audit;
    }

    @Override
    public String getName() {
        return "iterationAuditAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long startedAt = System.nanoTime();
        ChatClientResponse response = chain.nextCall(request);

        this.audit.recordIteration(
                request.prompt(),
                response.chatResponse(),
                System.nanoTime() - startedAt);

        return response;
    }
}
```

`ToolIterationAudit` is an application-defined audit service. The snippet only illustrates advisor placement and where requests/responses can be observed; in real implementations, avoid logging prompts, arguments, or results containing sensitive data. Since the class implements only `CallAdvisor`, it applies to `.call()`. If the application uses `.stream()`, implement `StreamAdvisor` as well to observe the streaming path.

Inner advisors can be used to:

- Record per-model-call metrics and tracing.
- Log sanitized tool-call requests and tool responses.
- Augment or normalize prompts before each iteration.
- Update the list of available tools according to workflow state, if policy permits.
- Inspect each turn's response before the loop decides to continue.

When using an inner advisor, remember it can run multiple times per request. Never place one-shot operations—such as creating transactions, sending emails, or incrementing non-idempotent business counters—in code that re-executes on every iteration.

## Placing Memory Inside the Loop

Sometimes memory must see the full tool transcript. For instance, the application wants to save every tool call and result so future conversations can review which tools were called, or wants the memory advisor to construct the prompt for each iteration.

To run the memory advisor inside the loop, set an order higher than `ToolCallingAdvisor`, such as `Ordered.HIGHEST_PRECEDENCE + 400`:

```java
var toolCallingAdvisor = ToolCallingAdvisor.builder()
        .advisorOrder(Ordered.HIGHEST_PRECEDENCE + 300)
        .disableInternalConversationHistory()
        .build();

var memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(Ordered.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(toolCallingAdvisor, memoryAdvisor)
        .build();
```

When a memory advisor sits inside the loop, avoid letting both the memory advisor and `ToolCallingAdvisor` manage and record iteration history. Therefore, when constructing `ToolCallingAdvisor` manually, call `.disableInternalConversationHistory()` so the advisor passes only the relevant messages down the chain and lets the memory advisor manage per-turn history.

When using the auto-registered `ToolCallingAdvisor` from `DefaultChatClient`, the framework can detect a `MemoryAdvisor` inside the loop and disable internal history automatically. This automatic behavior depends on the version; when manually building the advisor or replacing the builder, configure it explicitly and check the docs for your minor version.

The memory repository must also support storing tool-calling messages. If a repository only supports plain user/assistant text, moving memory inside the loop can drop or mishandle tool-call requests and tool responses. Verify repository support for these message types before changing the order.

## Choosing Positions for Common Advisors

| Advisor type | Suggested position | When to choose that position |
| --- | --- | --- |
| Chat memory | Outside by default | Only need to load history before the request and save the final answer. |
| Chat memory | Inside | Need to persist and restore individual tool calls and tool responses. |
| Overall request audit | Outside | Need a single record for the entire request and final result. |
| Per-model-iteration metrics | Inside | Need to measure each model invocation individually. |
| RAG/retrieval advisor | Outside | Only need to retrieve once and reuse results throughout the loop. |
| RAG/retrieval advisor | Inside | Each iteration needs fresh retrieval based on tool results or updated context. |
| Prompt normalization | Outside | Normalize once before processing starts. |
| Per-iteration prompt augmentation | Inside | Inject instructions or state that change after each tool call. |
| Final output validation | Outside | Only need to validate the completed answer. |
| Per-model-response inspection | Inside | Need to intercept or adjust responses on every iteration before continuing. |

There is no single best position for every advisor. Determine what data the advisor needs to observe and how many times it should run. If an advisor needs visibility into intermediate tool calls, place it inside the loop. If it only needs the initial input request and final output, place it outside to avoid redundant executions.

## Adjusting the Boundary via Configuration

Spring Boot lets you adjust the position of the auto-registered `ToolCallingAdvisor` via property:

```yaml
spring:
  ai:
    chat:
      client:
        tool-calling:
          advisor-order: -2147483348
```

This value equals `Ordered.HIGHEST_PRECEDENCE + 300` in Java. In real configurations, maintain a constant or explanatory comment for the calculation instead of scattering hard-to-read negative numbers across multiple files. Advisors intended to run outside must have an order lower than the boundary; advisors intended to run inside must have a higher order.

If you change `advisor-order`, review every existing advisor. For example, moving the boundary from `+300` down to `+100` shifts the default `+200` memory advisor from outside to inside the loop. A single order change can alter advisor invocation counts and how memory stores history without changing a single line of that advisor's code.

You can disable auto-registration globally:

```yaml
spring:
  ai:
    chat:
      client:
        tool-calling:
          enabled: false
```

Or disable it for a single request:

```java
String response = chatClient.prompt("Look up order")
        .tools(orderTools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .content();
```

When `ToolCallingAdvisor` is disabled, tool definitions can still be sent to the model, but tool calls in responses will not be executed automatically by the advisor. The application must inspect responses, invoke `ToolCallingManager`, and send results back to the model manually, or supply a custom `ToolAdvisor` replacement.

## Calling ChatModel Directly

When an application calls `ChatModel` directly, there is no `ChatClient` advisor chain and no `ToolCallingAdvisor` order boundary. The application receives `ChatResponse`, checks `hasToolCalls()`, calls `ToolCallingManager.executeToolCalls(...)`, builds a new prompt from conversation history, and calls the model again.

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.model.tool.ToolExecutionResult;
import org.springframework.ai.support.ToolCallbacks;

ToolCallingManager toolCallingManager = ToolCallingManager.builder().build();

ChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(ToolCallbacks.from(new OrderTools()))
        .build();

Prompt prompt = new Prompt("Look up order ORD-100", options);
ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    ToolExecutionResult execution = toolCallingManager.executeToolCalls(prompt, response);
    prompt = new Prompt(execution.conversationHistory(), options);
    response = chatModel.call(prompt);
}

String answer = response.getResult().getOutput().getText();
```

In this approach, application code drives the loop. The snippet assumes tools do not use `returnDirect`; if they do, the application must check `execution.returnDirect()` and return the tool result per its contract instead of calling the model again. If logging, memory, or validation is needed on each iteration, place those steps directly inside the `while` loop or build a dedicated orchestrator. Do not expect a `ChatClient` advisor's `getOrder()` to affect standalone `ChatModel` calls.

## ReturnDirect and Loop Termination Conditions

By default, tool results are sent back to the model as a `ToolResponseMessage` so the model can continue reasoning. If a tool sets metadata `returnDirect = true`, `ToolCallingAdvisor` can return the tool result directly to the client and terminate the loop without calling the model again.

This affects inner advisors: inner advisors run only for iterations that actually execute. Never assume there is always a model turn following a callback. If you need to audit tool actions even when results return directly, record the audit inside the callback or a tool-execution observer rather than relying solely on an advisor handling the final response.

By default, `ToolCallingAdvisor` continues when a response has tool calls. You can customize `ToolExecutionEligibilityChecker` to apply additional rules, such as checking the provider's finish reason. Whenever changing this condition, also test responses that carry tool calls but are not eligible to continue the loop.

## Streaming and Advisor Order

`ToolCallingAdvisor` implements both `CallAdvisor` and `StreamAdvisor`. If your application uses `.stream()`, any advisor observing individual iterations must implement the streaming counterpart as well. A class implementing only `CallAdvisor` will not observe the stream path automatically.

By default, applications typically receive only the final result stream after tool-calling iterations finish. If you need to emit intermediate chunks for individual iterations, configure streaming tool-call responses according to the capabilities of your Spring AI version. When observing streams, distinguish model invocation chunks from tool calls/results; do not treat every chunk as a complete iteration.

In stream advisors, response handling generally requires aggregating an iteration's chunks before determining whether tool calls exist. This is especially important when controlling the loop manually at the `ChatModel` layer.

## Testing Advisor Order and Execution Counts

Test with a fake model or a fixed sequence of responses to avoid relying on nondeterministic live model decisions. Construct a scenario with two tool-call iterations followed by one final response:

| Component | Expected count |
| --- | ---: |
| Outer advisor | 1 time entering request and 1 time handling final response |
| `ToolCallingAdvisor` | 1 time managing the overall loop |
| Inner advisor | 3 times, corresponding to 3 model invocations |
| `ChatModel` | 3 times |
| `ToolCallingManager` | 2 times when each of the first two iterations has tool calls |
| `ToolCallback` | Per actual tool calls; e.g., 2 times |

Key tests to run:

1. Verify advisors with order lower than `ToolCallingAdvisor` run only once per request.
2. Verify advisors with higher order re-run on each iteration.
3. Verify advisors sharing the same order are never relied upon for deterministic ordering.
4. Verify outer memory saves only user message and final assistant response as configured.
5. Verify inner memory receives tool-call requests and tool responses, with `ToolCallingAdvisor` internal history disabled when needed.
6. Verify `returnDirect` terminates the loop and triggers no further model iterations.
7. Verify disabling auto-registration prevents tool calls from executing automatically.
8. Verify the `.stream()` path invokes advisors implementing `StreamAdvisor` and handles each iteration's response properly.
9. Verify calling `ChatModel` directly does not accidentally depend on a `ChatClient` advisor chain.

A simple test can use counters inside advisors:

```java
AtomicInteger outerCalls = new AtomicInteger();
AtomicInteger innerCalls = new AtomicInteger();

// Outer advisor: getOrder() = HIGHEST_PRECEDENCE + 200
// Inner advisor: getOrder() = HIGHEST_PRECEDENCE + 400

// After a mocked request with two tool-call rounds and one final response:
assertThat(outerCalls).hasValue(1);
assertThat(innerCalls).hasValue(3);
```

Counters are just an illustration. Integration tests should also inspect prompts on each iteration, confirm tool responses are appended properly to history, and verify advisors do not unexpectedly alter message order.

## Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Logging advisor only logs one final response | Advisor sits outside `ToolCallingAdvisor` | Increase order to move the advisor into the looped portion of the chain if per-iteration visibility is needed. |
| Memory misses tool-call messages | Memory advisor sits outside the loop | Move memory advisor inside the loop and use a repository that supports tool messages. |
| Memory records duplicate history | Memory advisor inside the loop alongside `ToolCallingAdvisor` internal history | Disable internal conversation history when the inner memory advisor manages per-turn history. |
| Advisor invoked multiple times unexpectedly | Advisor order is higher than the loop boundary | Re-check `getOrder()` and the `advisor-order` value. |
| Advisor does not run on some requests | Auto-registration or tool-calling advisor disabled; request has no tools | Check configuration, request parameters, and attached toolset. |
| Two advisors execute in unstable order | They share the same order | Assign distinct orders with clear spacing. |
| Calling ChatModel directly but tools don't run | Using low-level path without `ToolCallingAdvisor` | Drive the loop manually with `ToolCallingManager` or switch to `ChatClient`. |
| Stream handler misses individual iterations | Only implemented `CallAdvisor` or default stream emits only final output | Implement `StreamAdvisor` and enable intermediate response emission if needed. |

## Order Selection Workflow

1. Decide whether an advisor needs to run once or on every model invocation.
2. Keep `ToolCallingAdvisor` at its default `HIGHEST_PRECEDENCE + 300` unless there is a clear reason to move it.
3. Place one-shot advisors at orders lower than `+300`, such as `+200`.
4. Place per-iteration advisors at orders higher than `+300`, such as `+400`.
5. Avoid duplicate orders and never change `advisor-order` without reviewing existing advisors.
6. If memory sits inside the loop, ensure the memory repository supports tool messages and only one component manages history.
7. Test advisor invocation counts using controllable mock model responses.
8. When calling `ChatModel` directly or using Spring AI 1.x, design the orchestration loop for that version's architecture rather than applying `ToolCallingAdvisor` order rules.

Once you clearly understand `ToolCallingAdvisor`'s boundary, choosing advisor order becomes intentional: components handling the overall request belong outside the loop, while components observing or modifying individual model iterations belong inside. This keeps memory free of duplicates, prevents redundant advisor runs, and ensures intermediate tool calls are observed at the exact right layer.

## References

- [Spring AI 1.0.9 Reference — Tool Calling (internal loop in ChatModel)](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 2.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html)
- [Spring AI 2.0 Reference — ChatClient API and advisor order](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 Reference — Advisors API](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.1 Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 Reference — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html)
