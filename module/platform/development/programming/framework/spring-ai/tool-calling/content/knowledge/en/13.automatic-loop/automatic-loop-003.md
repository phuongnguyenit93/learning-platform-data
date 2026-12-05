# ToolCallingManager and the Process of Resolving, Invoking, and Collecting Tool Results

When a model returns a tool call request, the application needs to locate the right registered tool, pass arguments to its execution logic, collect the result, and correlate that result back to the original request. In Spring AI, `ToolCallingManager` handles this execution orchestration. It works with `ToolCallback`, `ToolCallbackResolver`, `ToolExecutionExceptionProcessor`, and `ToolExecutionResult` to turn a response containing tool calls into an updated conversation history that includes the tool results.

`ToolCallingManager` is neither a language model nor an authorization engine that decides what a user is allowed to do. The model proposes tool names and arguments; the application provides the callback list, enforces permissions in services, and decides whether to continue calling the model. With `ChatClient`, `ToolCallingAdvisor` manages the loop automatically and calls the manager on each iteration. When using `ChatModel` directly or building a custom orchestrator, the application invokes `ToolCallingManager` explicitly.

## ToolCallingManager's Place in the Architecture

The main components hold distinct responsibilities:

| Component | Responsibility |
|---|---|
| `ChatModel` | Sends prompts and tool definitions to the provider; returns model responses that may contain tool calls |
| `ToolCallingChatOptions` | Carries the `ToolCallback` list, tool context, and tool-calling options for a request |
| `ToolDefinition` | Describes a tool's name, description, and JSON Schema so the model can choose it and generate arguments |
| `ToolCallback` | Provides both the definition and execution logic of a tool |
| `ToolCallbackResolver` | Resolves a callback by tool name from the callbacks the application allows |
| `ToolCallingManager` | Resolves tools, executes tool calls, and produces an execution result attached to conversation history |
| `ToolExecutionExceptionProcessor` | Decides how to handle errors raised while executing a callback |
| `ToolExecutionResult` | Returns the conversation history updated with tool results and indicates whether results can be returned directly |
| `ToolCallingAdvisor` | Automatically runs the model-call loop, tool execution, and follow-up model calls when using `ChatClient` |

```mermaid
flowchart TD
    A[Prompt + ToolCallingChatOptions] --> B[ChatModel sends request to provider]
    B --> C[ChatResponse from model]
    C --> D{Has tool call?}
    D -->|No| Z[Return final response]
    D -->|Yes| E[ToolCallingManager]
    E --> F[Read name and arguments of each tool call]
    F --> G[ToolCallbackResolver finds matching callback]
    G --> H[ToolCallback executes]
    H --> I[Tool result or exception handling]
    I --> J[ToolExecutionResult + conversation history]
    J --> K{returnDirect?}
    K -->|Yes| L[Return tool result to caller]
    K -->|No| M[Create new Prompt from conversation history]
    M --> B
```

This flow can be driven automatically by `ToolCallingAdvisor` or implemented manually by the application. Either way, callbacks are executed only by the application. The model never gets direct access to databases, HTTP clients, or services behind the callbacks.

## What Operations Does ToolCallingManager Provide?

In Spring AI 2.1.0, the `ToolCallingManager` interface belongs to the `org.springframework.ai.model.tool` package and exposes two primary operations:

```java
public interface ToolCallingManager {

    List<ToolDefinition> resolveToolDefinitions(
            ToolCallingChatOptions chatOptions);

    ToolExecutionResult executeToolCalls(
            Prompt prompt,
            ChatResponse chatResponse);
}
```

`resolveToolDefinitions(...)` extracts the list of tool definitions from tool-calling options. Providers use these definitions to send names, descriptions, and schemas to the model. `executeToolCalls(...)` takes the prompt sent to the model along with the response containing tool calls, locates the matching callbacks, and executes those requests.

Applications usually do not need to call `resolveToolDefinitions(...)` directly in standard chat flows; `ChatModel` and `ToolCallingAdvisor` handle exchanging tool definitions. This method is useful when building provider integrations, custom orchestrators, or infrastructure components that need to inspect resolved definitions.

Spring Boot auto-configures `DefaultToolCallingManager` when the appropriate Spring AI configuration is present. Without auto-configuration, you can construct the default implementation with its builder:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
        .build();
```

You do not need to create a new manager for every tool call. `DefaultToolCallingManager` is designed to be shared across requests; limit counters are computed from the current turn's history rather than stored as per-request mutable state in the manager.

## How the Manager Finds the Right ToolCallback

The model does not send a Java reference or object address. It returns a tool call with a name and JSON arguments. For example, a response might request:

```json
{
  "id": "call_7f2a",
  "name": "lookupOrder",
  "arguments": {
    "orderId": "ORD-2048"
  }
}
```

The manager uses the name `lookupOrder` to find the corresponding `ToolCallback`. The callback carries a `ToolDefinition` describing that same name, schema, and execution logic. Tool names must be unique within the callback set supplied to a request; if two callbacks share a name, resolution may pick the wrong one or the request may be rejected depending on the call path and list validation mechanism.

Spring AI provides `ToolCallbackResolver` with a `resolve(String toolName)` operation. The default resolver is `StaticToolCallbackResolver`, auto-configured from `ToolCallback` beans in the application context and eligible callback providers. When using `ChatClient`, the most common pattern is passing callbacks explicitly via `.tools(...)` or `.defaultTools(...)`. When using `ChatModel` directly, pass callbacks via `ToolCallingChatOptions.toolCallbacks(...)`.

Example registering and passing callbacks:

```java
ToolCallback[] tools = ToolCallbacks.from(new OrderTools(orderService));

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(tools)
        .build();

Prompt prompt = new Prompt(
        "Check status of order ORD-2048",
        options);
```

`ToolCallbacks.from(...)` converts an object with `@Tool` methods into callbacks. You can pass a custom `ToolCallback` implementation directly or callbacks built with `MethodToolCallback`/`FunctionToolCallback`.

### Resolution Rules and Allowed Boundaries

In Spring AI 2.1.0, the fallback mode that resolves a global tool bean even if that callback was not attached to the request is disabled by default. With fallback disabled, the manager only executes callbacks present in the list authorized for the request. This is important because a tool bean may hold write permissions or perform sensitive operations; a bean existing in the application context does not mean every request should be able to invoke it.

You can enable fallback with `spring.ai.tools.resolution.fallback.enabled=true` or `.resolutionFallbackEnabled(true)` on the builder. Enable it only when the resolver is tightly controlled and every tool it might return is permitted within the request's scope. If enabled indiscriminately, the model could request a globally available tool even when the application did not intend to expose it for the current request.

When combining local callbacks with MCP tools, avoid name collisions. `ChatClient` checks the merged tool list and raises an error on duplicate names. With custom loops and direct `ChatModel` calls, validate the callback list yourself before sending the request; do not rely on callback ordering to always select the intended tool.

## Executing a Tool Call

Once the callback is found, the manager passes the JSON arguments to `ToolCallback.call(...)`. Depending on the implementation, the callback parses JSON, maps parameters to Java types, invokes the business service, and converts the result to a string.

A tool call typically proceeds through these steps:

1. Read the name, ID, and arguments from `AssistantMessage.ToolCall` returned by the model.
2. Locate the callback with the matching name within the request's allowed callback scope.
3. Check execution conditions and call limits.
4. Invoke the callback with the JSON input and `ToolContext` if present.
5. Receive the result string or handle exceptions via `ToolExecutionExceptionProcessor`.
6. Build a tool response linked to the original tool call's ID and name.
7. Append the assistant message containing the tool call request and the tool response to the conversation history.

Preserving the exact ID association is essential because providers need to know which tool response answers which tool call. Do not simply concatenate results as free-form text into the prompt and drop protocol correlation metadata.

If a response contains multiple tool calls, the manager processes the requests in the batch and collects the corresponding tool responses. Each callback remains responsible for validating arguments and access permissions. If tools have data dependencies or side effects, the service design must guarantee ordering and business consistency; do not rely on the model to guarantee a safe transaction sequence.

## What Does ToolExecutionResult Collect?

`executeToolCalls(...)` returns a `ToolExecutionResult`, rather than just a single result string. This interface provides two critical pieces of information:

```java
public interface ToolExecutionResult {

    List<Message> conversationHistory();

    boolean returnDirect();
}
```

`conversationHistory()` contains the messages needed to continue the conversation: prior prompt history, the assistant response containing tool calls, and the `ToolResponseMessage` produced by the callbacks. The application supplies this list as the messages of the next prompt. This lets the model see which tools it requested and what each tool returned.

`returnDirect()` indicates whether tool results should be returned straight to the caller instead of being sent back to the model. This value is `true` when every tool invoked in the current iteration has `returnDirect = true` configured. If even one tool in the batch does not enable `returnDirect`, the results are sent back to the model so it can synthesize an answer.

For example, suppose the model invokes two tools, `lookupCustomer` and `lookupOrders`. If both are pure lookups configured to return directly, the application can return the tool transcript/results according to its endpoint contract. If one tool requires the model to interpret or combine data, the application continues calling the model with the updated conversation history.

## Manual Loop with ChatModel

From Spring AI 2.0 onward, `ChatModel.call(prompt)` and `ChatModel.stream(prompt)` return only the raw model response. They do not execute tool calls automatically. This is a major change from Spring AI 1.x, where each `ChatModel` contained an internal tool-execution loop.

With the lower-level API, the application checks `ChatResponse.hasToolCalls()`, calls the manager, and sends the updated history back to the model:

```java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.model.tool.ToolExecutionResult;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbacks;

public class ManualToolOrchestrator {

    private final ChatModel chatModel;
    private final ToolCallingManager toolCallingManager;
    private final ToolCallback[] tools;

    public ManualToolOrchestrator(
            ChatModel chatModel,
            ToolCallingManager toolCallingManager,
            OrderTools orderTools) {
        this.chatModel = chatModel;
        this.toolCallingManager = toolCallingManager;
        this.tools = ToolCallbacks.from(orderTools);
    }

    public List<Message> answer(String question) {
        ToolCallingChatOptions options = ToolCallingChatOptions.builder()
                .toolCallbacks(tools)
                .build();

        Prompt prompt = new Prompt(question, options);
        ChatResponse response = chatModel.call(prompt);

        while (response.hasToolCalls()) {
            ToolExecutionResult result =
                    toolCallingManager.executeToolCalls(prompt, response);

            if (result.returnDirect()) {
                return result.conversationHistory();
            }

            prompt = new Prompt(result.conversationHistory(), options);
            response = chatModel.call(prompt);
        }

        return List.of(response.getResult().getOutput());
    }
}
```

The example returns `List<Message>` to clearly show both termination forms: when `returnDirect` is `true`, the caller receives the history containing tool results; when the model gives a final answer, the caller receives the final assistant message. In a real application, the API layer can map these two forms to dedicated response DTOs. If you need to keep the full transcript, return or persist `conversationHistory` along with the final assistant message rather than keeping only the text content.

`ToolCallingManager` can be injected from Spring Boot auto-configuration. If the application does not use auto-configuration, initialize it via `ToolCallingManager.builder().build()` or configure the builder with the appropriate resolver, limits, and observations.

## ChatClient Invokes the Manager Automatically via ToolCallingAdvisor

For standard chat applications, prefer `ChatClient`. `DefaultChatClient` automatically registers `ToolCallingAdvisor`, which calls the model, checks for tool calls, delegates execution to `ToolCallingManager`, appends tool results to history, and calls the model again until the response has no tool calls.

```java
String answer = chatClient.prompt()
        .user("What is the status of order ORD-2048?")
        .tools(orderTools)
        .call()
        .content();
```

Here, the application does not write a `while` loop or call `executeToolCalls(...)` manually. `ToolCallingAdvisor` handles the loop and returns the final content. Using `ChatClient` enables the tool loop to integrate cleanly with other advisors such as memory, observability, retries, or application logic.

Do not register two `ToolCallingAdvisor` instances in the same advisor chain. `DefaultChatClient` enforces this invariant and fails if more than one tool advisor is present. If you need to alter loop behavior, consider a custom `ToolAdvisor`/`ToolCallingAdvisor` and its pre/post-iteration hooks instead of building a second parallel loop.

## When Do You Need to Control the Loop Yourself?

Some scenarios require the application to control each iteration:

- Waiting for user or system approval before executing a tool.
- Sending per-iteration progress to SSE/WebSocket.
- Applying business conditions between two model calls.
- Stopping the loop on a cancellation signal or side-channel event.
- Integrating with a workflow engine or another agent framework.

You can disable advisor auto-registration for a single request using `AdvisorParams.toolCallingAdvisorAutoRegister(false)`. When doing so, the application must inspect the response and invoke the manager itself. Never disable the advisor and assume `ChatClient` will still run the tool loop automatically.

If you only need to display streaming progress, you can use the streaming API and aggregate chunks per iteration before inspecting complete tool calls. A partial `ToolCallPart` contains only a fragment of a name or JSON arguments; do not execute callbacks from such fragments. `MessageAggregator` or `ChatClientMessageAggregator` helps assemble responses before invoking the manager.

## Call Limits and Preventing Runaway Loops

A model may request tools multiple times, for example to paginate results or fetch supplemental data. Without limits, however, a reasoning loop or failing callback can inflate costs and hold requests open too long.

`DefaultToolCallingManager` provides default limits per conversation turn:

| Limit | Spring AI 2.1.0 Default | Purpose |
|---|---:|---|
| Calls per tool | 40 | Prevents a single tool from being called excessively |
| Total tool calls | 150 | Caps total executions across all tools in a single turn |

You can customize these via the builder:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
        .maxCallsPerTool(10)
        .maxCallsPerTool("lookupOrder", 5)
        .maxTotalToolCalls(30)
        .onLimitExceeded(ToolCallLimitBehavior.RETURN_ERROR_RESPONSE)
        .build();
```

`ToolCallLimitBehavior.THROW` throws `ToolCallLimitExceededException` when exceeded. `RETURN_ERROR_RESPONSE` skips the over-limit tool call and produces an error tool response so the model can see the limit was reached. When calling the manager directly, the application must handle the exception or error response according to its configuration. Do not disable limits simply to let a loop keep running; if business logic legitimately needs many calls, set an appropriate per-request budget.

Tool call limits do not replace timeouts, API quotas, token caps, or concurrency limits. The application should enforce an overall request deadline and separate timeouts for each downstream service. For write operations, add idempotency keys or duplicate-execution guards because a timeout does not prove an operation failed to complete.

## Error Handling During Resolution and Execution

Errors can arise at multiple stages:

| Stage | Example error | Handling approach |
|---|---|---|
| Name resolution | No callback exists for the name requested by the model | Reject the tool call; inspect tool list and callback names |
| Argument parsing | Malformed JSON or missing fields | Return a sanitized error or stop per policy |
| Permission check | User lacks access to the resource | Do not call downstream; enforce denial at the application layer |
| Callback execution | Service timeout, missing data, or business conflict | Distinguish business errors from infrastructure errors; never fake success |
| Result conversion | DTO cannot be serialized | Log the error and avoid sending malformed output |
| Loop continuation | Provider error, token exhaustion, or request timeout | Stop gracefully and return an appropriate status |

`ToolCallingManager` collaborates with `ToolExecutionExceptionProcessor` when a callback throws `ToolExecutionException`. The default processor can return `RuntimeException` messages to the model; checked exceptions and `Error` are rethrown to the caller. When implementing callbacks manually, wrap errors in `ToolExecutionException` so the framework handles them under the same contract.

Never include stack traces, SQL, tokens, API keys, or sensitive data in error messages that may be sent back to the model. For authorization errors and system failures, the application may choose to throw to the caller instead of letting the model try alternative tools.

## Confirmation Before Tool Execution

High-impact tools such as canceling orders, issuing refunds, changing permissions, or sending notifications require human confirmation. Spring AI 2.1.0 supports tool confirmation. If `executeToolCalls(prompt, response)` encounters a tool requiring confirmation, the manager can throw `ToolCallConfirmationRequiredException` without running any tools in that batch.

After the user decides, the application resumes using the overload accepting `ToolCallDecisions`. Every tool call in the response needs a decision; a callback runs only if allowed and still tied to the original prompt. When resuming, use the stored tool-call response returned by the model, never a tool call resubmitted or edited by the client.

Confirmation does not replace authorization. Even after the user approves, the service must still verify identity, tenant, permissions, and business state right before execution. A call generated by the model also does not by itself prove that the user consented to that action.

## Observing Tool Resolution and Invocation

Spring AI emits Micrometer observations for tool calls under the name `spring.ai.tool`. You can track:

- Tool name and definition metadata.
- Execution duration.
- Tracing context when a `Tracer` is present.
- Successes, failures, and call counts per request.

Arguments and results can be included as span attributes if configured, though this is disabled by default for sensitivity reasons. Do not log entire prompts, access tokens, personal data, or sensitive outputs purely for debugging convenience. In development, you can enable `DEBUG` for `org.springframework.ai`; in production, use structured logs, correlation IDs, and minimal data.

When investigating a request, you should be able to answer: which tools the model requested, which callbacks were resolved, whether each tool ran or was blocked, what the outcome/error type was, whether the loop continued, and why it stopped.

## Testing ToolCallingManager

Test both callback resolution and conversation outcomes, rather than verifying only that a service was called.

| Test case | What to verify |
|---|---|
| Valid tool name | Manager finds the exact callback and invokes it with matching JSON arguments |
| Unregistered tool name | Does not execute a similarly named or higher-privileged callback |
| Multiple tool calls in one response | Each tool call has a tool response tagged with the matching ID and name |
| Tool returns success | `conversationHistory()` contains the assistant tool call and tool result |
| Tool throws exception | Processor applies the configured policy; no stack traces or secrets leaked |
| All tools set `returnDirect` | `returnDirect()` is `true` and no further model call is needed |
| Some tools omit `returnDirect` | Results are sent back to the model to continue the conversation |
| Per-tool/total limit exceeded | Manager throws or returns an error response per configuration |
| Tool requires confirmation | No tool in the batch runs before a decision; only approved callbacks run |
| Tool callback name collision | Request is rejected or list is namespaced/validated before use |
| Per-request context | Callback receives the current request's tenant/user context, not another request's |
| Continuing history | Next prompt contains all prior assistant tool calls and tool responses |

A callback unit test can use Mockito to verify the service; manager tests should build a `Prompt` with `ToolCallingChatOptions`, construct a `ChatResponse` containing tool calls, and call `executeToolCalls(...)`. Then inspect `ToolExecutionResult.conversationHistory()` and verify the expected callback ran. For the full loop, use a fake `ChatModel` returning a tool call first and a final assistant message second; verify the model is called the right number of times and receives the right history.

## Checklist for Using ToolCallingManager

1. Supply the exact `ToolCallback` set per request and keep tool names unique.
2. Verify tool calls exist before invoking `executeToolCalls(...)`.
3. Let callbacks parse/validate arguments and services enforce authorization.
4. Use `ToolExecutionResult.conversationHistory()` as input to the next model turn.
5. Check `returnDirect()` before calling the model again.
6. Maintain appropriate call limits, timeouts, quotas, and concurrency caps.
7. Protect sensitive operations with confirmation and service-level authorization.
8. Preserve the correlation between tool call IDs and tool responses in history.
9. Do not enable global resolution fallback unless the resolvable tool list is tightly controlled.
10. Emit observations and logs sufficient for tracing without exposing sensitive arguments/results.

## Conclusion

`ToolCallingManager` is the central low-level execution component for tool calling in Spring AI. It resolves definitions and callbacks, executes tool calls from model responses, collects tool responses, and returns a `ToolExecutionResult` containing the conversation history to continue. `ToolCallingAdvisor` uses the manager to run the loop automatically for `ChatClient`; with `ChatModel` directly, the application checks `hasToolCalls()`, invokes the manager, and passes the new history back to the model. Understanding this boundary helps you pick the right API, control the callback list, enforce call limits, handle errors, and keep execution authority in the application.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — tool-calling architecture, ToolCallback, ToolCallbackResolver, ToolCallingAdvisor, limits, and observability.
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html) — manual loop with `ToolCallingManager`, `ToolExecutionResult`, and `returnDirect`.
- [Spring AI 2.1.0 — ToolCallingManager API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallingManager.html) — `resolveToolDefinitions` and `executeToolCalls`.
- [Spring AI 2.1.0 — ToolExecutionResult API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolExecutionResult.html) — `conversationHistory()` and `returnDirect()`.
- [Spring AI 2.1.0 — DefaultToolCallingManager API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/DefaultToolCallingManager.html) — default implementation and tool call limits.
