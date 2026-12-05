# Mocking ChatModel with Responses With and Without Tool Calls

In a Spring AI application using tool calling, the model can either **answer directly** or **request that the application invoke a tool**. Both branches must be tested independently to catch bugs such as calling a tool unnecessarily, failing to call a tool when requested, looping endlessly, dropping tool results in the next turn, or returning a final answer before the callback finishes.

You should not rely on real LLM APIs to test basic orchestration logic. Real responses vary by model, prompt, sampling, and service state, making bugs hard to reproduce. Instead, **mock `ChatModel` with deterministic `ChatResponse` fixtures**, then inspect turn counts, prompt contents, executed tool callbacks, and the final result delivered to the user.

In the `SPRING_AI_TOOL_CALLING` module, this lesson focuses on testing the boundary among `ChatModel`, `ChatClient`, `ToolCallingAdvisor`, `ToolCallback`, and `ToolContext`. The goal is to confirm the application executes tools at the right time, with the right arguments, permissions, and invocation counts—not merely asserting a text reply.

## 1. Distinguishing the Two Execution Paths

In Spring AI 2.1.x, `ChatModel.call(Prompt)` is a low-level API: it only returns the model's response. **`ChatModel` does not execute tool calls automatically.** If an application uses `ChatModel` directly, the application must check `ChatResponse.hasToolCalls()` and orchestrate `ToolCallingManager` itself.

Conversely, when using `ChatClient` with registered tools, `ToolCallingAdvisor` is automatically added to the advisor chain under the default configuration. The advisor detects tool calls, delegates to `ToolCallingManager`, appends tool results to the conversation, and calls the model again until it receives a response with no tool calls.

~~~mermaid
flowchart TD
    A[User request] --> B[Fake ChatModel returns ChatResponse]
    B --> C{hasToolCalls?}
    C -->|No| D[Return final answer, no tool called]
    C -->|Yes| E[ToolCallingAdvisor inspects request]
    E --> F[ToolCallingManager invokes ToolCallback]
    F --> G[ToolResponseMessage with callId and result]
    G --> H[ChatModel receives next-turn prompt]
    H --> B
~~~

| System under test | Mocked response | Expectation |
| --- | --- | --- |
| `ChatModel` directly | No tool call | `hasToolCalls() == false`; no callback executes |
| `ChatModel` directly | With tool call | `hasToolCalls() == true`; callback still has not run |
| `ChatClient` + tool advisor | No tool call | Single model turn, zero callbacks run |
| `ChatClient` + tool advisor | Tool call then final answer | Callback runs once; model is re-called with tool result |
| `ChatClient` + tool advisor | Multiple sequential tool calls | Executes controlled sequence and stops at final answer |

Do not apply Spring AI 1.x semantics to this lesson: older versions embedded tool execution loops inside many specific `ChatModel` implementations. Starting in 2.0, that loop moved to `ToolCallingAdvisor` or is managed manually by the application.

## 2. Choosing the Right Test Type

| Test layer | What to mock/fake | What it verifies |
| --- | --- | --- |
| Business service unit test | No `ChatModel` needed | Validation, authorization, idempotency, and business state |
| Callback unit test | Service/mock repository | Parsing, `ToolContext`, errors, and side effects |
| `ChatClient` component test | Fake `ChatModel` and counter-instrumented tool | Model → tool → model loop |
| Manual `ChatModel` orchestration test | Fake `ChatModel` + `ToolCallingManager` | App checks `hasToolCalls()` and decides when to stop |
| Real integration test | Sandbox model/provider in an isolated environment | Provider compatibility, schemas, streaming, and deployment config |

Both **with-tool** and **without-tool** branches belong to component tests and do not necessarily require booting a full `@SpringBootTest`. An in-JVM fake is fast, deterministic, and can inspect exact call counts. Integration tests against real providers should supplement, not replace, deterministic assertions.

## 3. Building ChatResponse Fixtures With and Without Tool Calls

A `ChatResponse` typically contains `Generation` entries; each `Generation` holds an `AssistantMessage`. In Spring AI 2.1.x, `AssistantMessage.ToolCall` is a record with four fields:

- `id`: identifies a tool call within the response, used to correlate the tool result.
- `type`: typically `function` for function-calling tools.
- `name`: tool name, which must match a registered tool definition.
- `arguments`: JSON string containing the parameters proposed by the model.

Text-only reply:

~~~java
static ChatResponse textReply(String content) {
    AssistantMessage message = AssistantMessage.builder()
        .content(content)
        .build();

    return new ChatResponse(List.of(new Generation(message)));
}
~~~

Reply requesting a tool call:

~~~java
static ChatResponse lookupOrderCall() {
    AssistantMessage.ToolCall call = new AssistantMessage.ToolCall(
        "call-001",
        "function",
        "lookup_order",
        "{\"orderId\":\"ORD-100\"}"
    );

    AssistantMessage message = AssistantMessage.builder()
        .content("")
        .toolCalls(List.of(call))
        .build();

    return new ChatResponse(List.of(new Generation(message)));
}
~~~

Verify fixtures before using them:

~~~java
assertThat(textReply("Hello").hasToolCalls()).isFalse();
assertThat(lookupOrderCall().hasToolCalls()).isTrue();
~~~

Never build a fixture that merely puts `"calling lookup_order"` inside the text content expecting the framework to recognize a tool call: that is still plain text. Likewise, JSON appearing inside a text answer does not become a tool invocation. A valid tool call must be an `AssistantMessage.ToolCall` attached to the response's `AssistantMessage`.

## 4. A Scripted Fake ChatModel

We need a fake with these properties:

1. Accepts a sequence of predetermined `ChatResponse` objects.
2. Records every `Prompt` sent to the model.
3. Fails immediately if the application calls the model more times than scripted.
4. Makes no HTTP requests and calls no real provider.

Example fake for blocking tests:

~~~java
static final class ScriptedChatModel implements ChatModel {

    private final Deque<ChatResponse> responses = new ArrayDeque<>();
    private final List<Prompt> prompts = new ArrayList<>();

    ScriptedChatModel(ChatResponse... script) {
        for (ChatResponse reply : script) {
            responses.addLast(reply);
        }
    }

    @Override
    public ChatResponse call(Prompt prompt) {
        prompts.add(prompt);
        if (responses.isEmpty()) {
            throw new AssertionError(
                "Application called ChatModel more times than scripted");
        }
        return responses.removeFirst();
    }

    @Override
    public ChatOptions getOptions() {
        return ChatOptions.builder().build();
    }

    // This fake supports the blocking API only.
    @Override
    public Flux<ChatResponse> stream(Prompt prompt) {
        return Flux.error(new UnsupportedOperationException(
            "Use a separate streaming fake for stream tests"));
    }

    List<Prompt> capturedPrompts() {
        return List.copyOf(prompts);
    }

    int remainingReplies() {
        return responses.size();
    }
}
~~~

This fake does not invent an empty reply when its script runs out. If an unexpected tool loop occurs, the test fails on the extra call, catching missing termination conditions early.

If you use Mockito instead of writing a fake, you can stub `when(model.call(any(Prompt.class))).thenReturn(reply1, reply2)` and use `ArgumentCaptor<Prompt>`. However, Mockito does not automatically catch extra calls unless you `verify` exact counts; a scripted fake tells you precisely which scripted step was consumed.

## 5. An Observable Tool with an Execution Counter

A fake model does not mean a fake tool. You need a simple, observable tool callback to verify whether `ToolCallingManager` actually executed the code:

~~~java
static final class OrderTools {

    private final AtomicInteger invocations = new AtomicInteger();

    @Tool(
        name = "lookup_order",
        description = "Look up order status by order ID")
    public String lookupOrder(
            @ToolParam(description = "Order ID")
            String orderId) {

        invocations.incrementAndGet();
        if (!"ORD-100".equals(orderId)) {
            throw new IllegalArgumentException("Unknown order");
        }
        return "PAID:" + orderId;
    }

    int calls() {
        return invocations.get();
    }
}
~~~

The `lookup_order` name in the annotation must match `name` in the tool call fixture. `arguments` must be JSON containing an `orderId` field matching the schema parameter. `AtomicInteger` keeps counting accurately even if part of the execution runs on another thread later.

For tools that mutate real data, never test against billing databases, email servers, or production APIs. Replace downstream dependencies behind the tool with fake repositories or mock services, and test permissions, idempotency, and business effects in dedicated tests.

## 6. Complete JUnit 5 Test Class

Below is a self-contained test class for the blocking path using Spring AI 2.1.x, JUnit Jupiter, and AssertJ. No API keys, Docker, or model server are required. In a Spring Boot project, `spring-boot-starter-test` typically supplies JUnit and AssertJ; ensure the project also includes the Spring AI `ChatClient`/`ChatModel` APIs matching your BOM.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.tool.ToolCallbacks;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import reactor.core.publisher.Flux;

import static org.assertj.core.api.Assertions.assertThat;

class ToolCallingChatModelTest {

    static ChatResponse textReply(String text) {
        return new ChatResponse(List.of(new Generation(
            AssistantMessage.builder().content(text).build()
        )));
    }

    static ChatResponse toolReply() {
        AssistantMessage.ToolCall call = new AssistantMessage.ToolCall(
            "call-001",
            "function",
            "lookup_order",
            "{\"orderId\":\"ORD-100\"}"
        );
        return new ChatResponse(List.of(new Generation(
            AssistantMessage.builder()
                .content("")
                .toolCalls(List.of(call))
                .build()
        )));
    }

    static final class OrderTools {
        private final AtomicInteger invocations = new AtomicInteger();

        @Tool(name = "lookup_order",
              description = "Look up the status of an order")
        public String lookupOrder(
                @ToolParam(description = "Order ID") String orderId) {
            invocations.incrementAndGet();
            return "PAID:" + orderId;
        }

        int calls() {
            return invocations.get();
        }
    }

    static final class ScriptedChatModel implements ChatModel {
        private final Deque<ChatResponse> responses = new ArrayDeque<>();
        private final List<Prompt> prompts = new ArrayList<>();

        ScriptedChatModel(ChatResponse... script) {
            for (ChatResponse reply : script) {
                responses.addLast(reply);
            }
        }

        @Override
        public ChatResponse call(Prompt prompt) {
            prompts.add(prompt);
            if (responses.isEmpty()) {
                throw new AssertionError("Unexpected extra model call");
            }
            return responses.removeFirst();
        }

        @Override
        public ChatOptions getOptions() {
            return ChatOptions.builder().build();
        }

        @Override
        public Flux<ChatResponse> stream(Prompt prompt) {
            return Flux.error(new UnsupportedOperationException(
                "Blocking test only"));
        }

        List<Prompt> prompts() {
            return List.copyOf(prompts);
        }

        int remaining() {
            return responses.size();
        }
    }

    @Test
    void textOnly_doesNotInvokeToolOrRecallModel() {
        ScriptedChatModel model =
            new ScriptedChatModel(textReply("Hello!"));
        OrderTools tools = new OrderTools();
        ChatClient client = ChatClient.builder(model).build();

        String answer = client.prompt()
            .user("Hello there")
            .tools(tools)
            .call()
            .content();

        assertThat(answer).isEqualTo("Hello!");
        assertThat(tools.calls()).isZero();
        assertThat(model.prompts()).hasSize(1);
        assertThat(model.remaining()).isZero();
    }

    @Test
    void toolCall_executesOnce_thenUsesResultInSecondPrompt() {
        ScriptedChatModel model = new ScriptedChatModel(
            toolReply(),
            textReply("Order ORD-100 has been paid.")
        );
        OrderTools tools = new OrderTools();
        ChatClient client = ChatClient.builder(model).build();

        String answer = client.prompt()
            .user("Has order ORD-100 been paid?")
            .tools(tools)
            .call()
            .content();

        assertThat(answer)
            .isEqualTo("Order ORD-100 has been paid.");
        assertThat(tools.calls()).isEqualTo(1);
        assertThat(model.prompts()).hasSize(2);
        assertThat(model.remaining()).isZero();

        Prompt firstPrompt = model.prompts().get(0);
        ToolCallingChatOptions options =
            (ToolCallingChatOptions) firstPrompt.getOptions();
        assertThat(options.getToolCallbacks())
            .extracting(c -> c.getToolDefinition().name())
            .contains("lookup_order");

        Prompt secondPrompt = model.prompts().get(1);
        ToolResponseMessage toolResult = secondPrompt.getInstructions()
            .stream()
            .filter(ToolResponseMessage.class::isInstance)
            .map(ToolResponseMessage.class::cast)
            .findFirst()
            .orElseThrow();

        assertThat(toolResult.getResponses()).hasSize(1);
        var result = toolResult.getResponses().get(0);
        assertThat(result.id()).isEqualTo("call-001");
        assertThat(result.name()).isEqualTo("lookup_order");
        assertThat(result.responseData()).contains("PAID:ORD-100");
    }

    @Test
    void rawChatModelDoesNotExecuteToolAutomatically() {
        ScriptedChatModel model = new ScriptedChatModel(toolReply());
        OrderTools tools = new OrderTools();
        ChatOptions options = ToolCallingChatOptions.builder()
            .toolCallbacks(ToolCallbacks.from(tools))
            .build();

        ChatResponse reply = model.call(
            new Prompt("Look up order ORD-100", options));

        assertThat(reply.hasToolCalls()).isTrue();
        assertThat(reply.getResult().getOutput().getToolCalls())
            .hasSize(1);
        assertThat(tools.calls()).isZero();
        assertThat(model.prompts()).hasSize(1);
    }
}
~~~

### Interpreting the test results

In `textOnly_doesNotInvokeToolOrRecallModel`, the fake has **one** response containing a direct answer. The test confirms the callback does not run and `ChatClient` makes no extra model turn. If a bug triggers a second model call, the fake fails because the script is exhausted.

In `toolCall_executesOnce_thenUsesResultInSecondPrompt`, the fake has **two** responses: the first requests a tool, and the second provides the final answer. The test confirms:

- The right tool name was supplied to the model in the request.
- The callback executed once.
- `call-001` was preserved when constructing `ToolResponseMessage`.
- The second-turn prompt contains `PAID:ORD-100` from the tool.
- The client returns the final answer and makes no third model call.

In `rawChatModelDoesNotExecuteToolAutomatically`, the test calls `ChatModel.call(Prompt)` directly and receives a response with a tool call, but neither `ToolCallingManager` nor an advisor is involved. Thus, the callback counter remains 0. This is a common pitfall when migrating code from Spring AI 1.x.

**Note:** the final `textReply(...)` in the fake does not actually read the tool result and reason over it. It is a pre-scripted reply. The test verifies **the orchestration loop and result forwarding**, not that a real LLM would interpret order status accurately. Reasoning quality and linguistic correctness require separate evaluations or integration tests.

## 7. Inspecting Messages per Turn Rather Than Comparing Text Only

An assertion like `assertThat(answer).contains("paid")` is insufficient. Code could return a canned answer without ever calling the tool, or call the tool twice and still produce the expected text.

Inspect three layers simultaneously:

| Observation | Suggested assertion | Bug caught |
| --- | --- | --- |
| Model call count | `model.prompts().size()` | Loop runs too few or too many turns |
| Callback execution count | Counter or Mockito `verify(times(n))` | Skipped tool or duplicated side effects |
| Tool definitions sent to model | `ToolCallingChatOptions.getToolCallbacks()` | Missing tool, wrong name, or over-exposed tools |
| Turn-two history | `Prompt.getInstructions()` contains `ToolResponseMessage` | Lost tool result or broken call ID link |
| Tool result content | `ToolResponse.responseData()` | Wrong data returned or stale result reused |
| Final output | `ChatClient.call().content()` | Missing expected final answer |

The tool-call ID correlates a tool response to its originating call. It is not a business action idempotency key. For tools with side effects, the service must enforce an independent operation ID and duplicate-execution protection.

## 8. Variant with ToolContext

In real applications, `ToolContext` passes non-model values such as tenant or request IDs to callbacks. In tests, never let the model invent `tenantId` in JSON arguments. Attach context on the request side:

~~~java
String answer = client.prompt()
    .user("Look up ORD-100")
    .tools(orderTools)
    .toolContext(Map.of(
        "tenantId", "tenant-test",
        "requestId", "req-42"
    ))
    .call()
    .content();
~~~

The tool can accept a `ToolContext` parameter:

~~~java
@Tool(name = "lookup_order", description = "Look up order by tenant")
public String lookupOrder(
        @ToolParam(description = "Order ID") String orderId,
        ToolContext toolContext) {

    String tenantId =
        (String) toolContext.getContext().get("tenantId");
    if (tenantId == null) {
        throw new IllegalStateException("Missing tenant");
    }
    return orderService.findForTenant(tenantId, orderId);
}
~~~

Tests should verify the right `tenantId` reaches the service; when missing or unauthorized, the callback/service rejects it. Attaching context does not replace principal authentication and resource authorization checks. With `ToolCallingChatOptions`, you can inspect `getToolContext()` on prompts recorded by the fake to confirm server-supplied values.

## 9. Negative Cases and Safety Boundaries

### Nonexistent tool name

The fake returns an `AssistantMessage.ToolCall` named `delete_all_orders`, while the request only registered `lookup_order`. Never allow a model knowing or guessing a tool name to run an administrative service. Under Spring AI 2.1.x defaults, resolution fallback is disabled: tools not attached to the request are not resolved automatically. Verify the callback is not called; how errors surface or throw depends on `ToolExecutionExceptionProcessor` and application configuration.

### Invalid JSON arguments

The fake might return `arguments = "{bad json"` or omit a required field. Verify that the exception/result is handled cleanly and never calls the business service with guessed defaults. A valid schema does not replace business validation.

### Tool throws an exception

For example, the callback calls a service returning a `403` or `500` error. Tests must verify the chosen error policy:

- Never retry authorization or validation failures.
- Runtime exceptions may be returned to the model as a tool result under the default processor.
- With `spring.ai.tools.throw-exception-on-error=true`, the caller may receive the exception directly instead of a normal final response.
- Never send stack traces, secrets, or sensitive payloads to the model or default logs.

Do not script the fake to always return a "success" second reply after a tool has failed; when testing error branches, script outcomes matching your implemented error-handling policy.

### Model keeps requesting tools

A fake scripted with `toolCall → toolCall → text` tests multi-round loops. Configure iteration limits and deadlines in your application or advisor, and add a test for when the model never stops requesting tools. The fake should fail when its scripted responses run out rather than silently returning `null` or repeating the same reply.

### No tools registered, yet model requests a tool

Write a test for a request with no callbacks registered where the model still emits a tool call. That is not proof the model executed anything. The application must reject or handle it per policy rather than silently resolving dangerous tools from an application-wide resolver.

### returnDirect and confirmation

A tool with `returnDirect=true` can terminate the loop right after execution without calling the model again; do not apply a "must have two model calls" assertion to that branch. When a tool requires confirmation, the workflow must pause awaiting a decision; never simulate confirmation by having the fake immediately return a success reply.

## 10. How Does Streaming Differ from Blocking Tests?

The test class above intentionally tests `.call()` only. Do not reuse a blocking `ScriptedChatModel` for `.stream()` expecting identical behavior. Streaming flows through `Flux<ChatResponse>` and `MessageAggregator`, requiring a properly ordered chunk script.

Spring AI 2.1.x can emit incremental `ToolCallPart` chunks while the model streams arguments. **A partial tool-call delta is not a complete tool call**: `getToolCalls()` and `hasToolCalls()` ignore these fragments, so `ToolCallingManager` must not execute just because a JSON fragment arrived. The streaming response must emit a **complete tool call** after the deltas for the aggregator/advisor to recognize an executable call.

When extending tests for streaming:

1. Build a fake `ChatModel.stream(Prompt)` returning a `Flux` of scripted chunks.
2. Have the fake emit one or more partial argument chunks, followed by a complete tool call.
3. Verify the callback does **not** run on partial fragments and runs exactly once after the complete tool call.
4. Verify the tool result feeds into the next iteration and the final text output matches.
5. Test cancellation, timeouts, and time limits if your application uses SSE or WebFlux.

Do not manually combine every `ChatResponse` chunk by concatenating raw tool call lists; rely on Spring AI's aggregation mechanism to avoid duplicate tool calls or executing incomplete JSON.

## 11. Minimum Test Matrix

| Scenario | Expected model turns | Expected tool executions | Primary assertion |
| --- | --- | --- | --- |
| Text-only reply | 1 | 0 | No tool invoked |
| Tool reply, then text | 2 | 1 | Tool result present in turn-2 prompt |
| Two tool calls in one reply, then text | 2 | 2 | Both results matched to call IDs |
| Tool calls across two consecutive turns, then text | 3 | 2 | Correct ordering and history |
| Reply contains text saying "call tool" with no `ToolCall` | 1 | 0 | Text is not misread as a tool call |
| Unregistered tool name | Per error policy | 0 | Nothing executes outside allowlist |
| Invalid JSON/schema arguments | Per error policy | 0 successful | Validation stops before side effects |
| Unauthorized tool call | Per error policy | 0 side effects | Service enforces authorization |
| `returnDirect` tool | 1 | 1 | Tool result not sent back to model |
| Tool requiring confirmation | 1 before approval | 0 before approval | Pauses properly without auto-executing |
| Streaming partial `ToolCallPart` | Per chunks/turns | 0 on partials | Executes only on complete call |
| Model continuously requests tools | Stopped by limit | Finite | No infinite loop |

Exact turn counts depend on the number of tool calls, `returnDirect`, confirmations, and error policies. Never hardcode a universal "a tool call always causes two model calls" expectation across all workflows.

## 12. Common Mistakes When Mocking ChatModel

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only asserting the final text answer | Misses skipped or repeated tool calls | Assert call counts and prompt history |
| Returning a JSON string in text content to fake a tool call | `hasToolCalls()` stays false | Construct `AssistantMessage.ToolCall` |
| Wrong tool name in fixture | Tool manager cannot find callback | Match `@Tool(name=...)` annotation |
| Fake returns a final response endlessly | Hides infinite loop bugs | Use a finite queue, fail fast when empty |
| Calling `ChatModel` directly expecting callbacks to run | Misunderstands 2.x architecture | Use `ChatClient` or call `ToolCallingManager` explicitly |
| Mocking both `ChatModel` and `ToolCallingManager` together | Fails to test real wiring between layers | Mock at the right boundary; keep real manager/advisor in component tests |
| Calling external APIs in unit tests | Slow, flaky, causes side effects | Fake the model, mock downstream services |
| Not inspecting `ToolContext` | Misses tenant/user scoping bugs | Assert server-supplied context and service authorization |
| Streaming fake emits only partial tool calls | No complete call ever executes | Emit a complete `ToolCallPart` after deltas |
| Relying on a single model provider | Misses schema/provider differences | Add separate contract/integration tests |

## Hands-On Exercise

Build a read-only assistant with two tools: `lookup_order` and `lookup_customer`. Create a `ScriptedChatModel` capable of emitting:

1. A plain text answer with no tool calls.
2. A single `lookup_order` tool call followed by a final answer.
3. Two tool calls in the same response followed by a final answer.
4. A tool call with an unregistered name.
5. A tool call with invalid JSON or targeting an unauthorized resource.

Write JUnit assertions verifying model turn counts, callback execution counts, tool-call IDs, `ToolResponseMessage` contents, `ToolContext`, and loop termination. Then create a separate streaming fake emitting partial tool-call arguments followed by a complete tool call, ensuring the callback does not execute during the partial stage.

**Self-check questions:** Why does `ChatResponse.hasToolCalls() == true` not mean a tool has already executed? Why assert `ToolResponseMessage` on the second prompt instead of checking only the final answer? Why can't the same blocking scripted fake prove streaming correctness?

## Key Takeaways

Mocking `ChatModel` with predetermined `ChatResponse` fixtures is the most reliable way to test branches with and without tool calls. In Spring AI 2.1.x, `ChatModel` returns raw responses, while `ChatClient` with `ToolCallingAdvisor` orchestrates tool callbacks and re-invokes the model. The no-tool path must return immediately with 0 executions; the tool-calling path must execute the right callback, record the result with its call ID in history, and then obtain the final answer. Always assert turn counts, arguments, tool results, permissions, stop conditions, and side effects—never compare text alone.

## References

- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Javadocs 2.1.x — AssistantMessage.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/AssistantMessage.Builder.html)
- [Spring AI Javadocs 2.1.x — ChatResponse](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ChatResponse.html)
- [Spring AI Javadocs 2.1.x — ToolResponseMessage](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.html)
- [Spring AI 2.1.0 — Streaming Tool Call Arguments](https://docs.spring.io/spring-ai/reference/api/tools.html#streaming-tool-call-arguments)
