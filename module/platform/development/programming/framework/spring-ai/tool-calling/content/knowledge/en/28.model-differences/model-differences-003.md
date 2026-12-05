# Auto, Required, or Forced Named Tool Modes When Supported by the API

In **SPRING_AI_TOOL_CALLING**, the application exposes business tools to a language model via `@Tool`, `ToolCallback`, and parameter schemas. However, **having tools available to call** and **requiring the model to select a tool under a specific mode** are two different decisions. This lesson focuses on the second decision, especially when switching between OpenAI, Anthropic, Google GenAI, and models without identical configuration capabilities.

After this lesson, you will be able to:

- Distinguish `auto`, `required`/`any`, forcing a specific named tool, and `none`.
- Configure the right provider-specific `ChatOptions` type in **Spring AI 2.1**, avoiding treating `toolChoice` as a universal option across all models.
- Choose a strategy per **reasoning turn**, while managing execution loops, access permissions, and testing on the application side.

## 1. What Does Tool Choice Control?

Suppose an order support assistant has three tools:

| Tool | Meaning | Impact level |
| --- | --- | --- |
| `getOrderStatus(orderId)` | View order status | Read-only |
| `estimateShipping(orderId)` | Calculate estimated shipping fee | Read-only |
| `cancelOrder(orderId)` | Request order cancellation | State-mutating |

When a user asks “Where is order DH-102?”, the model may need `getOrderStatus`. When a user asks “What can you do?”, the model can answer directly. Tool selection mode governs this decision, provided the **provider, endpoint, and specific model** all support it.

| Logical mode | Expectation on **a single model call turn** | Suitable scenario |
| --- | --- | --- |
| **Auto** (`auto`) | The model may respond with text or generate 0, 1, or multiple tool call requests | Mixed conversations, looking up data only when genuinely needed |
| **Required** (`required` on OpenAI, `any` on Anthropic/Gemini) | The model must request at least one provided tool, per API capability | A mandatory step to retrieve facts before answering |
| **Forced named tool** | Instructs the model to call a specific target tool using provider-specific syntax | Flows where the exact business operation to invoke is already determined |
| **No tools** (`none`) | Do not generate function tool call requests on that turn | Steps dedicated to summarizing, explaining, or presenting results |

Common misconceptions:

1. `required` **does not specify which tool**. If three tools are provided, the model still picks among them. To target a specific tool, use named tool mode or provide only the single relevant tool.
2. “Required” constrains **a model request turn**, not a guarantee that the business action executed successfully. The API may reject the request, return an error, or produce arguments that require validation.
3. `auto` does not guarantee the model will fetch fresh data; it might answer immediately. For business facts that must come from the system, the application needs its own control flow.
4. `none` restricts **the model from emitting tool calls** in the request; it does not revoke permissions at the service layer and does not replace authorization rules.

### Three Layers to Keep Separate

```text
Allowed tool list      ->  Model tool selection mode  ->  Application execution decision
   (allowlist)                  (tool choice)              (authz, schema, quota)
```

`tools(...)` or `toolCallbacks(...)` defines **which tools are included in the request**. `toolChoice` defines **how the model may/must choose**. `ToolCallingAdvisor` or the application's orchestrator handles execution. No step replaces identity authentication, per-resource permission checks, and side-effect controls.

## 2. Spring AI 2.1: Common Configuration vs. Provider-Dependent Options

In Spring AI 2.1, `ChatClient` is the standard choice for conversational applications. `ToolCallingAdvisor` is registered automatically when tools are used and can orchestrate multiple model turns, execute tools, and feed results back into the conversation. Conversely, calling `ChatModel.call(new Prompt(...))` directly **returns the tool call request without executing it**; the caller must orchestrate the loop if needed. This is a major change from the built-in loop inside `ChatModel` in Spring AI 1.x.

Two configuration parts have different levels of portability:

- **Providing tools**: `@Tool`, `ToolCallback`, `ToolCallbacks.from(...)`, `ChatClient.prompt().tools(...)` are standardized by Spring AI at the API level.
- **Choosing tools**: `toolChoice` representations may be strings, provider SDK objects, or dedicated option classes. There is no single shared `ToolChoice` enum that applies across every provider in Spring AI 2.1.

When using `ChatModel` directly, create `OpenAiChatOptions` for `OpenAiChatModel`, `AnthropicChatOptions` for `AnthropicChatModel`, and `GoogleGenAiChatOptions` for `GoogleGenAiChatModel`. Do not expect an OpenAI-oriented configuration to carry the exact same meaning across other models.

### Behavior Comparison Table

| Provider / endpoint in Spring AI 2.1 | Auto | Require one or more tools | Force specific tool | Disable function calls |
| --- | --- | --- | --- | --- |
| **OpenAI Chat Completions** (`OpenAiChatOptions`) | `"auto"` | `"required"` | Function structure containing tool name | `"none"` |
| **OpenAI Responses API** (`OpenAiResponsesChatOptions`) | `"auto"` | `"required"` | Function structure containing tool name, **different JSON shape** from Chat Completions | `"none"` |
| **Anthropic** (`AnthropicChatOptions`) | `ToolChoiceAuto` | `ToolChoiceAny` | `ToolChoiceTool(name)` | `ToolChoiceNone` |
| **Google GenAI** (`GoogleGenAiChatOptions`) | `AUTO` | `ANY` | `ANY` + `allowedFunctionNames` containing only the target name | `NONE` |
| **Ollama / OpenAI-compatible / other providers** | Depends on endpoint and model | Equivalent support not guaranteed by default | Must verify per deployment | Must verify per deployment |

Google GenAI also has `VALIDATED`: the model **may call a function or return text**, while enforcing the allowed name list if provided; therefore, do not equate `VALIDATED` with `ANY`. `allowedFunctionNames` only takes effect with `ANY` or `VALIDATED` and is ignored under `AUTO` and `NONE`.

The names in the table describe **application-executed function calling**. Tools executed directly on the provider's server (such as built-in web search in OpenAI Responses or Google GenAI) have their own permission model, configuration, and observability. Do not treat every kind of “tool” as a Java `@Tool`.

> **Version rule:** Examples in this lesson target **Spring AI 2.1.0**. Builder names, enums, properties, and support depend on the exact Spring AI version, underlying SDK, API endpoint, and model name. Never copy `toolChoice` configuration across providers without testing a real request.

## 3. Java Example: Letting the Model Decide (`auto`)

The following example uses a mocked data tool to highlight the boundary between declaration, selection, and execution:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class DemoOrderTools {

    @Tool(name = "getOrderStatus",
          description = "Get the current status of an order by order ID")
    public String getOrderStatus(
            @ToolParam(description = "Order ID to look up") String orderId) {
        return "Order " + orderId + ": in transit"; // Mock data for lesson
    }
}
```

Pass the tool into a `ChatClient` call:

```java
import org.springframework.ai.chat.client.ChatClient;

// chatModel is a ChatModel bean configured with connection settings and API key.
ChatClient client = ChatClient.create(chatModel);

String answer = client.prompt("What is the status of order DH-102?")
    .tools(new DemoOrderTools())
    .call()
    .content();
```

Here `.tools(...)` exposes `getOrderStatus`, while the provider's default selection mode is typically `auto` when function tools are present. If the model requests a tool call, `ChatClient`'s `ToolCallingAdvisor` handles the call loop. In production, replace mock data with a service that enforces proper access control, error handling, and rate limits.

**Note on tool sets:** `ChatClient.Builder.defaultTools(...)` registers tools for every request on that client; `prompt().tools(...)` **appends** to the default set. For tools with side effects, grant access per request. At the direct `ChatModel` level, request options replace default options, including the tool list; the two lists are not merged automatically.

## 4. OpenAI: `auto`, `required`, and Naming a Tool

### 4.1. `auto` or `required` in Java

With `OpenAiChatModel` using Chat Completions, configure via `OpenAiChatOptions.builder().toolChoice(...)`:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.ai.tool.ToolCallbacks;

// chatModel is a configured OpenAiChatModel.
OpenAiChatOptions firstRound = OpenAiChatOptions.builder()
    .model("gpt-4o-mini")
    .toolCallbacks(ToolCallbacks.from(new DemoOrderTools()))
    .toolChoice("required")
    .parallelToolCalls(false)
    .build();

ChatResponse response = chatModel.call(
    new Prompt("Look up status of order DH-102", firstRound));

boolean requestedTool = response.hasToolCalls();
// ChatModel only returns the request; the application has not executed getOrderStatus().
```

- Switch to `.toolChoice("auto")` to allow the model to answer without calling a tool.
- Switch to `.toolChoice("none")` if this turn may only return text.
- `.parallelToolCalls(false)` restricts requesting multiple tools in parallel on supported APIs/models; it is a **separate option** from `toolChoice`.

This example intentionally uses `ChatModel` to observe the first-round request. For real execution, either use `ChatClient` with its advisor, or build an orchestration loop with `ToolCallingManager`, append tool results, and call the model again. Never conclude a tool ran merely because `response.hasToolCalls()` is `true`.

### 4.2. Forcing a Specific Tool per Request

OpenAI APIs support forcing a named tool. The two endpoints **differ in JSON structure**, so do not copy a raw object directly between them:

**Chat Completions — `tool_choice` shape:**

```json
{
  "tool_choice": {
    "type": "function",
    "function": { "name": "getOrderStatus" }
  }
}
```

**Responses API — `tool_choice` shape:**

```json
{
  "tool_choice": {
    "type": "function",
    "name": "getOrderStatus"
  }
}
```

The two JSON blocks above are **configuration shape excerpts**, not complete HTTP requests. `OpenAiChatOptions.toolChoice(Object)` accepts types supported by Spring AI's converter and the OpenAI SDK; when forcing a name, construct the matching structure/type and verify with an integration test. `OpenAiResponsesChatOptions` is a **separate** options class for Responses with its own `toolChoice` property. In Spring Boot configuration, Responses uses `spring.ai.openai.responses.tool-choice`, while Chat Completions uses `spring.ai.openai.chat.tool-choice`.

With OpenAI, `required` means **at least one** function call is needed; it does not guarantee `getOrderStatus` specifically when multiple tools exist. Specifying a name steers the model to that tool, but the application must still verify the name is in the request's allowlist, the schema is valid, and execution permissions still hold.

## 5. Anthropic: Using the SDK's `ToolChoice` Types

Spring AI 2.1 integrates the Anthropic Java SDK; `AnthropicChatOptions` takes `toolChoice` objects rather than copying OpenAI strings. Example using Anthropic's API:

```java
import com.anthropic.models.messages.ToolChoiceAny;
import com.anthropic.models.messages.ToolChoiceNone;
import com.anthropic.models.messages.ToolChoiceTool;
import org.springframework.ai.anthropic.AnthropicChatOptions;
import org.springframework.ai.tool.ToolCallbacks;

var callbacks = ToolCallbacks.from(new DemoOrderTools());

// At least one tool is chosen.
var any = AnthropicChatOptions.builder()
    .toolCallbacks(callbacks)
    .toolChoice(ToolChoiceAny.builder().build())
    .build();

// Force getOrderStatus.
var named = AnthropicChatOptions.builder()
    .toolCallbacks(callbacks)
    .toolChoice(ToolChoiceTool.builder().name("getOrderStatus").build())
    .build();

// Do not generate tool calls in this turn.
var noTools = AnthropicChatOptions.builder()
    .toolCallbacks(callbacks)
    .toolChoice(ToolChoiceNone.builder().build())
    .build();
```

`AUTO` is Anthropic's default; to state it explicitly, you can use `ToolChoiceAuto`. The `disableParallelToolUse` option is an independent setting: when enabled, the model emits at most one tool call per response. Required or named modes neither grant extra privileges to the model nor bypass service authentication.

## 6. Google GenAI: `ANY` and `allowedFunctionNames`

Google GenAI maps `GoogleGenAiChatOptions.ToolChoice` to `FunctionCallingConfig`. Example forcing the model to pick `getOrderStatus` from an allowed list:

```java
import java.util.List;
import org.springframework.ai.google.genai.GoogleGenAiChatOptions;

var options = GoogleGenAiChatOptions.builder()
    .toolChoice(new GoogleGenAiChatOptions.ToolChoice(
        GoogleGenAiChatOptions.ToolChoice.Mode.ANY,
        List.of("getOrderStatus")))
    .build();
```

In a real `Prompt`, you must still supply `getOrderStatus` via `toolCallbacks(...)` or the corresponding `ChatClient.tools(...)` path; names in `allowedFunctionNames` **do not register tools automatically**. You can also configure it via `application.yml`:

```yaml
spring:
  ai:
    google:
      genai:
        chat:
          tool-choice:
            mode: ANY
            allowed-function-names:
              - getOrderStatus
```

| Google mode | Allowed to return text immediately? | Applies `allowedFunctionNames`? |
| --- | --- | --- |
| `AUTO` | Yes | No |
| `ANY` | No, expects a function call | Yes |
| `VALIDATED` | Yes | Yes |
| `NONE` | Yes, no function calls | No |

If only `getOrderStatus` is listed for `ANY`, the practical effect is equivalent to **forcing selection from a single-element set**. However, this is Gemini's allowlist mechanism rather than the exact same “named function” construct used by Anthropic or OpenAI.

## 7. Why You Cannot Leave `required` Enabled for the Entire Loop

Tool choice is sent **on every model invocation**. A single business request can span multiple model request turns:

```mermaid
flowchart TD
    A[User needs order status] --> B[App authenticates and restricts read tools]
    B --> C[Model turn 1: required or forced getOrderStatus]
    C --> D[Model returns tool call request]
    D --> E[App checks permissions, arguments, and executes]
    E --> F[Add tool result to history]
    F --> G[Model turn 2: auto or expose no tools]
    G --> H[Respond to user]
```

If every round keeps `required`, the model may **keep requesting tool calls** even after receiving the result, driving iterations up to the limit. `ToolCallingAdvisor` cannot automatically infer that the business intent is complete from that forced configuration. Therefore:

1. Force tool calling only in the **fact-gathering phase**; once the tool returns data, switch the answer-generation turn to `auto` or `none` depending on the workflow.
2. If each stage has distinct responsibilities, split them into two `Prompt`/orchestration steps or use `ChatModel` with `ToolCallingManager` to control state transitions.
3. Set maximum turns, tool call budgets, deadlines, idempotency guards, and stop conditions; handle error results, permission denials, and missing parameters explicitly.

Example: request “Read order DH-102 and explain the delivery status.” The lookup step forces `getOrderStatus`; the explanation step must not force calling it again. Conversely, for “Cancel order,” forcing `cancelOrder` upfront is dangerous: you must first authenticate, inspect order state, and require appropriate user confirmation.

## 8. Using Selection Modes as Part of Business Policy

An ordering system should decide the mode server-side based on the request's objective:

| Scenario | Exposed tools | Suggested mode | Reason |
| --- | --- | --- | --- |
| General shipping policy question | No tools or public lookup tool only | `auto` / `none` | Real order data is not necessarily needed |
| Query status of a user-owned order | `getOrderStatus` | Required or forced tool in lookup step | Avoid guessing order status |
| Estimate shipping fee for an authenticated order | `estimateShipping` | Forced tool in calculation step | Rate must come from business logic |
| Request to cancel an order | Read tools only initially | Multi-step workflow; grant `cancelOrder` after checks and confirmation | Mutates state |
| Rewrite retrieved result for readability | Do not expose state-mutating tools | `none` | Prevents generating new action requests |

**Three safety boundaries must always hold:**

- **Identity and authorization:** an `orderId` provided by the model is an untrusted parameter. The application must use the identity issued by authentication and verify the caller has permission on that **exact order** before querying or mutating. Use `ToolContext` to pass trusted context without letting the model self-declare the user.
- **Validation and errors:** tool arguments must pass schema and business validation; reject requests with malformed order IDs, insufficient permissions, or expired states. `required` does not make model-generated data trustworthy.
- **Execution limits:** timeouts, turn limits, controlled retries, duplicate-action locks, and audit logging belong in the application. Never confuse `tool_choice` with result guarantees, transaction confirmation, or deduplication.

### When the Provider Does Not Support Forced Tools

Do not blindly set `toolChoice("required")` on every `ChatOptions` and hope the SDK translates it. For unverified models/endpoints:

1. If you already know which operation must run, have the application **call the Java service directly** and use the LLM to explain the result if needed.
2. Or expose only the valid tool in the request and leave the model in `auto`; treat the no-tool-call case as a valid branch in your algorithm rather than assuming it is mandatory.
3. If the business workflow strictly requires a tool call, inspect `response.hasToolCalls()` and tool name/arguments after the response. If missing, stop or fall back to application logic instead of retrying endlessly with a prompt saying “you must call the tool.”

A system prompt saying “always call the tool” is **not equivalent** to a provider `required` constraint. Even when the API permits forcing, the final decision to **execute** must rest with the application.

## 9. Testing Behavior Across Providers

Run test cases against the **exact Spring AI 2.1.x version, model, and deployed endpoint**. Use mock callbacks that count executions without touching real orders.

| Case | Configuration | What to verify |
| --- | --- | --- |
| General question | `auto`, one read tool | May produce zero tool calls; complete response |
| Lookup request | `required`/`ANY`, one read tool | First model turn includes a tool call when API supports it; tool runs once per orchestration |
| Forced name | Forced `getOrderStatus` | Requested tool name matches declaration; arguments validated |
| Tools disabled | `none`/`NONE` | No tool calls in the corresponding model turn |
| Two tools allowed | `required` | May pick any suitable tool; do not assume a fixed name |
| After receiving result | Switch from `required` to `auto`/`none` | Produces final answer without infinite tool loops |
| Unauthorized resource | Any mode | Service rejects; no order details leaked |
| Model unsupported mode | `required` or forced | Error is detected and handled cleanly, never silently treated as success |

Beyond outcomes, observe requested tool names, model request turns, callback execution counts, latency, error status, and stop reasons; avoid logging full sensitive arguments/results. Separately test cases where the model returns **multiple tool calls in one response** and where it returns zero tool calls under `auto`.

## 10. Common Pitfalls and Misconceptions

**“Calling `.tools(...)` forces the tool to run.”** False: `.tools(...)` declares tools; under `auto` the model can still respond with text.

**“`required` means calling one specific tool.”** False: it requires at least one tool call from the supplied set. Use a forced named tool or restrict the allowed name set when supported by the API.

**“Anthropic's `ToolChoiceAny` can be passed straight to OpenAI.”** False: SDK types and request structures differ. Write provider-specific adapters if your system needs an abstraction.

**“Putting `required` in default options for every request is safe.”** False for multi-turn assistants: explanation-only turns may be forced to call tools again. Set it per step and cap loop turns instead.

**“The model chose `cancelOrder`, so cancellation is authorized.”** False: access control, action confirmation, and business preconditions are enforced in the application, never inferred from model selection.

**“Calling `ChatModel.call()` already executes the tool.”** False in Spring AI 2.1: it only returns the model's output; use `ChatClient`/`ToolCallingAdvisor` or orchestrate manually.

## 11. Practical Summary

Choose `auto` for assistants that can answer or look up data; choose `required`/`ANY` when **a single step** must not skip requesting a tool; force a named tool when business logic already knows the exact action required; choose `none` for answer-only steps. Every mode is scoped to a single request, a valid tool set, and specific provider capabilities. In Spring AI 2.1, syntax differs across OpenAI, Anthropic, and Google GenAI; `ChatClient` and `ToolCallingAdvisor` handle the call loop, while the application always owns authorization, validation, error handling, and limits.

### Reference Documentation

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): declaring/supplying tools and execution loops via `ChatClient`.
- [Spring AI 2.1 — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): `spring.ai.openai.chat.tool-choice`, `parallel-tool-calls`, and Chat Completions specifics.
- [Spring AI 2.1 — OpenAI Responses API](https://docs.spring.io/spring-ai/reference/api/chat/openai-responses-chat.html): dedicated endpoint, `OpenAiResponsesChatOptions`, and `spring.ai.openai.responses.tool-choice`.
- [Spring AI 2.1 — Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html): `ToolChoiceAuto`, `ToolChoiceAny`, `ToolChoiceTool`, `ToolChoiceNone`.
- [Spring AI 2.1 — Google GenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/google-genai-chat.html): `AUTO`/`ANY`/`VALIDATED`/`NONE` and `allowedFunctionNames`.
- [Spring AI — Upgrading to 2.0](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): `ChatModel` execution loop changes from 1.x, applicable to 2.1.
- [OpenAI API — Function calling](https://developers.openai.com/api/docs/guides/function-calling): semantics of `tool_choice` modes and tool call counts.
