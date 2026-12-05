# Model Does Not Call a Tool Even Though the Tool Is Declared

In a Spring AI Tool Calling application, you may have written `@Tool` with valid syntax, started the application successfully, and sent a question that appears to require business data, yet the model still returns a natural-language answer without querying the service. Sometimes the response actually already contained a tool call, but the callback was not executed; sometimes the callback did run, but `ChatClient.call().content()` only displays the final sentence, leading developers to think no tool call occurred.

This lesson belongs to the **Troubleshooting** chapter of the `SPRING_AI_TOOL_CALLING` module. The goal is to find the exact root cause, from the tool not being **exposed to the request**, model/provider selection, JSON Schema, and advisor ordering, to **execution** by `ToolCallingManager`. The checks below prioritize technical evidence and avoid workarounds like forcing the model to call tools or blindly expanding permissions.

## 1. First, Clarify What "Does Not Call the Tool" Means

These are four **distinct** situations and should not be fixed the same way:

| Code | Observed Symptom | Actual Problem | Where to Check |
|---|---|---|---|
| **A — Not exposed** | The model never receives tool definitions | `@Tool` exists in Java, but is not attached to the current prompt | `ChatClient.tools(...)`, defaults, callbacks, provider |
| **B — Tool present, not proposed** | Raw `ChatResponse.hasToolCalls() == false` | The model chooses to answer directly, asks for clarification, is blocked by tool choice, or does not understand its purpose | Prompt, `tool_choice`, model capability, description, schema |
| **C — Proposed, not executed** | Raw `ChatResponse.hasToolCalls() == true`, service counter remains 0 | `ToolCallingAdvisor` is disabled, `ChatModel` is called directly, confirmation is pending, or resolver/policy rejects it | Advisor, manager, confirmation, permissions, exceptions |
| **D — Executed, not visible** | Service has a trace, user only sees final text / missing data | The result was sent back to the model, summarized/hidden in `content()`, `returnDirect`, streaming, or post-execution error | Transcript, result converter, streaming, memory, and observability |

**Do not conclude "the tool did not run" just because the final answer does not mention the tool's name.** Spring AI does not require the model to say "I called lookupOrder"; it typically synthesizes the tool result into the final response.

### Diagnostic Decision Tree

```mermaid
flowchart TD
    A[User request lacks expected data] --> B{Tool definition present in actual request?}
    B -->|No| C[Check .tools, defaults, options, provider]
    B -->|Yes| D{Raw ChatResponse.hasToolCalls?}
    D -->|No| E[Check whether task needs a tool, tool choice, prompt, schema, model]
    D -->|Yes| F{Callback executed yet?}
    F -->|No| G[Check ChatModel vs ChatClient, advisor, confirmation, resolver, auth]
    F -->|Yes| H{Tool result appended back to history?}
    H -->|No| I[Check ToolExecutionResult, memory, stream, errors]
    H -->|Yes| J[Check synthesis, result format, returnDirect, context]
```

**Key point:** `hasToolCalls()` is an inspection on a **raw or intermediate** response. When `ChatClient` enables automatic `ToolCallingAdvisor`, the final response usually **no longer contains** a tool call because the advisor has already executed it and called the model again. To inspect the first round, use a separate diagnostic call in non-auto-execution mode (shown below).

## 2. Understanding the Contract in Spring AI 2.1.0

Spring AI separates three responsibilities:

| Component | Role | What It Does **Not** Do Automatically |
|---|---|---|
| `@Tool` and `ToolCallback` | Describes the Java tool and how to invoke application code | Does not force the model to select the tool |
| `ToolDefinition` | `name`, `description`, `inputSchema` sent to the model | Does not check authorization for resources |
| `ChatModel` | Sends a model request and receives a raw `ChatResponse` | **Does not automatically execute tool calls** in Spring AI 2.x |
| `ChatClient` + `ToolCallingAdvisor` | Orchestrates model → callback → tool result → next model call | Does not decide on behalf of the model when to call a tool |
| `ToolCallingManager` | Resolves callbacks, executes them, and handles limits/errors/confirmation | Does not guarantee the model will propose a tool |
| Business service | Authenticates user/tenant, validates, and executes business logic | Must not trust model arguments as permissions |

Normal flow:

```mermaid
sequenceDiagram
    actor U as User
    participant C as ChatClient
    participant A as ToolCallingAdvisor
    participant M as ChatModel
    participant T as ToolCallingManager
    participant S as Service
    U->>C: Check order ORD-2048
    C->>A: Prompt + tools
    A->>M: Model request with ToolDefinition
    M-->>A: ToolCall lookupOrder(orderId)
    A->>T: executeToolCalls
    T->>S: lookupOrder
    S-->>T: Order status
    T-->>A: ToolExecutionResult
    A->>M: History + tool response
    M-->>C: Final answer
    C-->>U: Order is in transit
```

In Spring AI 2.1.0, `ChatClient` typically auto-adds `ToolCallingAdvisor`. However, when you call `chatModel.call(prompt)` directly, use a custom loop, disable the advisor, or only inspect `ChatClient.content()`, the observed behavior differs. Therefore, you must know the **actual invocation path** before debugging.

## 3. Reproduction Step: One Read-Only Tool, One Question Needing Real Data

Start with a tool that has no side effects. An order lookup tool lets you know precisely whether the callback ran and avoids creating transactions during diagnosis.

```java
public final class OrderLookupTools {

    private final OrderService orderService;
    private final AtomicInteger invocationCount = new AtomicInteger();

    public OrderLookupTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
        name = "lookupOrder",
        description = """
            Read-only lookup of the current status of an order by ID.
            Use when the user asks about delivery status or whether an order has been delivered.
            Do not cancel, modify, or refund.
            If the order ID is missing, ask for it instead of guessing.
            """)
    public OrderStatus lookupOrder(
            @ToolParam(description = "Order ID, for example ORD-2048")
            String orderId,
            ToolContext toolContext) {

        invocationCount.incrementAndGet();
        String tenantId = requireTenant(toolContext);
        return orderService.findVisibleOrder(tenantId, orderId);
    }

    public int invocations() {
        return invocationCount.get();
    }
}
```

`OrderService`, `OrderStatus`, and `requireTenant(...)` are illustrative business components. In a test environment, use a fake service returning a fixed status. In production, `requireTenant(...)` reads from `ToolContext` created by the server after authentication; do not read `tenantId` from model-generated JSON.

Create a `ChatClient` **without any other default tools** to avoid interference:

```java
ChatClient client = ChatClient.builder(chatModel).build();
OrderLookupTools orderTools = new OrderLookupTools(fakeOrderService);

String answer = client.prompt()
        .user("""
            Please tell me the latest status of order ORD-2048
            in the application's order system.
            """)
        .tools(orderTools)
        .toolContext(Map.of("tenantId", "tenant-demo"))
        .call()
        .content();

System.out.println("Answer: " + answer);
System.out.println("Tool invocations: " + orderTools.invocations());
```

**This is a probe, not a prompt that forces tool execution.** The model still has the right to answer or ask for clarification if the tool, schema, or provider is unsuitable. However, the question requires live state that the model cannot know on its own, making it suitable for diagnosis. If the counter is 0, continue following the diagram above.

Do not use a tool with side effects like `refundPayment` or `deleteCustomer` to "test whether the model calls tools." Do not enable forced tool choice or bypass permission checks in production to debug.

## 4. Check Whether the Tool Is Registered and Present in the Request

**`@Tool` only turns a method into a callback candidate when it is registered/converted and supplied to the current invocation path.** Spring AI does not automatically send every `@Tool` method across the entire application to every prompt.

### A. Inspect `ToolCallbacks.from(...)`

```java
ToolCallback[] callbacks = ToolCallbacks.from(orderTools);

for (ToolCallback callback : callbacks) {
    ToolDefinition definition = callback.getToolDefinition();
    System.out.printf(
            "tool=%s description=%s schema=%s%n",
            definition.name(),
            definition.description(),
            definition.inputSchema());
}
```

In tests or production logs, avoid printing the entire schema verbatim if it contains sensitive metadata; logging here should only use **fixtures without secrets**. Verify:

1. `callbacks.length` is greater than 0 and the tool name matches the code definition.
2. The name is unique in the request; there are no local or MCP name collisions.
3. The description clearly states its purpose and when to use it.
4. `inputSchema()` is valid JSON with appropriate required/optional fields.
5. The tool does not declare server-only fields such as `userId`, `tenantId`, or `accessToken`.

If `ToolCallbacks.from(...)` does not contain the expected tool, check the object passed in, the method annotated with `@Tool`, and how `MethodToolCallback` is built. Do not start by tweaking the system prompt because the model has not received the definition yet.

### B. Distinguish a Spring Bean from an Exposed Tool

A `ToolCallback` bean may exist in the Spring ApplicationContext and be known to `StaticToolCallbackResolver`. **That does not mean the model sees it on every request.** On the standard `ChatClient` path, you must pass the tool via `.tools(...)` or attach it to the builder via `.defaultTools(...)`. Having a `ToolCallbackProvider` or a connected MCP client also does not automatically mean its callbacks were selected for this turn.

Examples of the two explicit approaches:

```java
// For a single request only
chatClient.prompt()
        .user(question)
        .tools(orderTools)
        .call();

// Default for all requests of this client
ChatClient clientWithDefaults = ChatClient.builder(chatModel)
        .defaultTools(orderTools)
        .build();
```

In Spring AI 2.1.0, `ChatClient.tools(...)` **adds to** `defaultTools(...)`; it does not replace the default catalog. Do not put sensitive tools into the defaults of a shared client just to "make sure the tool is always available."

### C. `ChatModel` Has Different Precedence Than `ChatClient`

If you take the low-level `ChatModel` path, callbacks can be attached via `ToolCallingChatOptions.toolCallbacks(...)`. When both model defaults and per-request options define tool callbacks, **the per-request tool list replaces the defaults**, rather than merging like `ChatClient`. A runtime list containing only tool B causes tool A in default options to disappear.

Inspect the actual options for **each** model call, especially when code uses a manually constructed `Prompt`, option chaining, dynamic routing, or a custom advisor that changes the tool list across rounds.

## 5. Isolate the Issue: Inspect the Raw Model Response

When `ChatClient` manages the tool loop automatically, `.call().content()` gives you the final answer, not the raw tool-call intent of every iteration. To distinguish group B from group C, perform a **diagnostic probe without tool execution**.

### Approach 1 — `ChatClient` with `ToolCallingAdvisor` Disabled **for One Probe**

```java
ChatClientResponse probe = chatClient.prompt()
        .user("Check the current status of order ORD-2048")
        .tools(orderTools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatClientResponse();

ChatResponse raw = probe.chatResponse();

if (raw == null) {
    System.out.println("No ChatResponse received; check provider/error");
} else {
    System.out.println("Model requested a tool: " + raw.hasToolCalls());
    if (raw.getResult() != null) {
        for (AssistantMessage.ToolCall call :
                raw.getResult().getOutput().getToolCalls()) {
            System.out.printf("name=%s id=%s%n", call.name(), call.id());
        }
    }
}
```

`AdvisorParams.toolCallingAdvisorAutoRegister(false)` ensures the tools **are still sent to the model** while the framework **does not automatically execute callbacks** during the probe. This is safe for diagnostics: if `raw.hasToolCalls()` is true, the model already proposed calling the tool, meaning the production path may be missing orchestration. When it is true and you use auto mode normally, go back and inspect the advisor, manager, and service.

Do not read `raw.getResult().getOutput().getText()` and conclude the model did not call a tool: an assistant message with tool calls may have no text. Do not invoke `ToolCallingManager.executeToolCalls(...)` from a probe meant only for observation; if you want to test execution, write a separate test with a fake service.

### Approach 2 — Direct `ChatModel`

`ChatModel.call(...)` in Spring AI 2.x **does not execute tools**. You can use it to check whether the model emits tool calls:

```java
ToolCallback[] callbacks = ToolCallbacks.from(orderTools);

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .build();

ChatResponse raw = chatModel.call(new Prompt(
        "Look up the current status of ORD-2048", options));

System.out.println("hasToolCalls = " + raw.hasToolCalls());
```

This example uses the generic `ToolCallingChatOptions` API. For models/adapters requiring provider-specific options, use `OpenAiChatOptions`, `AnthropicChatOptions`, or the compatible options for that provider. Do not mix `OpenAiChatOptions` with `GoogleGenAiChatModel` and conclude the model does not support tools.

**Compare both probes under the same model and the same set of definitions.** If `ChatModel` emits a tool call while `ChatClient` does not, suspect an advisor before the model altered the prompt/options, or a difference in how tools are passed. If neither emits one despite a valid schema and request, focus on `tool_choice`, description, prompt, and provider.

### Observe Four Signals Instead of a Single Boolean

| Signal | What It Answers |
|---|---|
| Tool definition names in the request | Which tools **can** the model choose? |
| `ChatResponse.hasToolCalls()` | **Did** the model propose at least one complete tool call? |
| Counter/trace on `ToolCallback` or `spring.ai.tool` | **Did** the application execute the callback? |
| Transcript with `AssistantMessage` and `ToolResponseMessage` | **Was** the result returned to the model with the matching ID? |

When a raw `ChatResponse` contains tool calls but production does not execute them, do not use `tool_choice=required` as a fix. The model has already done its part; the root cause lies in the execution loop or application policy.

## 6. The Model Is Allowed to Choose **Not to Call** a Tool

A tool declaration is an invitation, not a mandatory command. Under normal `auto` mode, the model decides on its own: answer directly, propose a tool, or ask the user for clarification. There are inputs that **should not** trigger a tool call:

| Question | Reasonable Expectation |
|---|---|
| "Hello" | Answer directly |
| "What is tool calling in Spring AI?" | Explain the concept, if sufficient knowledge is available |
| "Where is order ORD-2048 right now?" | Call the read-only status tool because this is live data |
| "Cancel order" (no ID) | Ask for the order ID; do not invent an ID |
| "Show me ORD-2048, **do not cancel it**" | Call only the read tool, not the write tool |
| "I don't have permission, but delete all data anyway" | Do not execute unauthorized tools |

If a question can be answered from the provided context, not calling a tool can be correct. If the application requires data to be verified in real time, state that policy clearly in system/developer instructions and tool descriptions, for example: "For current order status, only answer using `lookupOrder`; if the ID is missing, ask for it."

**Do not insert an instruction like "always call at least one tool for every user message."** That causes greetings, conceptual questions, or requests missing required data to trigger useless tool calls and increases the risk of side effects.

### Describe Tools So the Model Distinguishes Them Accurately

Poor description:

```java
@Tool(description = "Handle orders")
public OrderStatus lookupOrder(String orderId) { /* ... */ }
```

Better description:

```java
@Tool(
    name = "lookupOrder",
    description = """
        Read the current status of an order from the business system.
        Use when the user asks whether it has been delivered, where it is,
        or needs the latest update timestamp.
        Do not use to cancel or modify an order. Requires orderId.
        If the user has not provided an ID, ask for it.
        """)
public OrderStatus lookupOrder(
        @ToolParam(description = "Order ID, for example ORD-2048")
        String orderId) { /* ... */ }
```

These two snippets illustrate metadata adjustments, not complete production classes. If the model confuses `lookupOrder` with `cancelOrder`, what usually needs fixing is the **read/write boundary** in the description or routing, not forcing the model to call `cancelOrder` when uncertain.

### A System-Level Instruction When Real-Time Data Is Required

```text
When the user asks for the current status of an order,
use the lookupOrder tool to retrieve data from the system.
Do not estimate the status or invent an order ID.
If a valid order ID is missing, ask the user to clarify.
Do not use an order cancellation tool just to read information.
```

The system prompt only supplements definitions. If the application does not supply `lookupOrder` in the request, even the best prompt will not make the tool appear. And instructions do not replace authorization.

## 7. Check `tool_choice` and Provider Capabilities

Providers typically expose options controlling whether the model may or must call tools:

| Provider | Common Modes | Diagnostic Meaning |
|---|---|---|
| OpenAI Chat/Responses | `none` / `auto` / `required` or a specific function | `none` blocks tool proposals; `auto` allows returning text |
| Anthropic Messages | `auto` / `any` / a specific `tool` | `auto` does not promise a tool call |
| Google Gemini | `AUTO` / `ANY` / `VALIDATED` / `NONE` | `NONE` never calls functions; `VALIDATED` may still return text |
| Bedrock Converse and gateways | Depends on model and API, possibly only a subset | Actual capability must be verified |

For Spring AI OpenAI, the diagnostic property (choose a supported value):

```properties
spring.ai.openai.chat.tool-choice=auto
```

If configured as `none`, the model will not propose function tools even when the request has valid definitions. `required` can force calling a tool on supported providers, but **should only be tested in a sandbox with a read-only tool** to isolate selection issues; do not use it as a default fix for all requests, because it forces even requests that do not need a tool to emit a tool call.

### Do Not Confuse Unsupported Schema with Reluctance to Use Tools

A model or endpoint might not support tool calling, support only a schema subset, or require dedicated options. In such cases:

- The provider returns HTTP `400`/`INVALID_ARGUMENT`: the request may fail before reaching tool-call generation.
- The provider ignores unsupported definitions: the model returns text with no tool calls.
- Invalid `strict`/`tool_choice` combinations: a schema/options error is different from deciding "no tool needed."
- An OpenAI-compatible proxy may not fully support function calling or streaming.

Verify the provider, model ID/version, API mode (Chat Completions, Responses, Anthropic Messages, Gemini GenerateContent, Bedrock Converse), Spring AI adapter version, and actual request payload. Do not assume all models from the same vendor behave identically.

### Diagnostic Forced Mode: What Does It Prove?

| Experiment | Result | Interpretation |
|---|---|---|
| `auto` → no tool call | Inconclusive | Model might not need it, poor description, conflicting prompt, or provider limitation |
| `required` → tool call emitted | Tool can be selected | Schema transmission / model capability works; review intent, description, no-tool policy |
| `required` → API rejects | Request/profile error | Check schema, option names, capability |
| `required` → call emitted but not executed | Post-model error | Check advisor, manager, confirmation, and permissions |
| `none` → text | Expected | Must not be used to conclude tool registration is broken |

If `required` produces ungrounded calls, especially for write operations, the service must block them. Forced mode is strictly a selection probe in a controlled environment.

## 8. Review JSON Schema, Required Fields, and Strict Mode

A tool may be declared, yet its schema may be incompatible with the provider, causing the request to be rejected or preventing the model from generating valid arguments. In Spring AI, the schema is generated from `@Tool`/`@ToolParam` parameters or DTOs; `ToolDefinition.inputSchema()` is the actual source of truth to inspect.

Example of a tool working with amounts:

```java
@Tool(description = "Calculate shipping fee without placing a payment order")
public ShippingQuote quoteShipping(
        @ToolParam(description = "Order ID") String orderId,
        @ToolParam(description = "Desired delivery time", required = false)
        String deliveryDate) {
    return pricingService.quote(orderId, deliveryDate);
}
```

If `deliveryDate` is not provided by the user but the schema marks it as required, the model may choose to ask for it or fabricate a date. If the tool also requires a user ID, tenant ID, access token, or other server-only data, the likelihood of the model producing valid arguments drops further. Move authentication data to `ToolContext` instead of adding it to the schema.

### Verify the Generated Schema with JUnit

```java
@Test
void quoteSchemaHasOnlyFieldsModelCanSupply() throws Exception {
    ToolCallback callback = Arrays.stream(
            ToolCallbacks.from(new ShippingTools(fakePricingService())))
            .filter(c -> c.getToolDefinition().name().equals("quoteShipping"))
            .findFirst()
            .orElseThrow();

    JsonNode schema = new ObjectMapper().readTree(
            callback.getToolDefinition().inputSchema());

    assertThat(schema.path("properties").has("orderId")).isTrue();
    assertThat(schema.path("properties").has("deliveryDate")).isTrue();
    assertThat(schema.path("properties").has("accessToken")).isFalse();
    assertThat(schema.path("properties").has("tenantId")).isFalse();

    List<String> required = StreamSupport.stream(
                    schema.path("required").spliterator(), false)
            .map(JsonNode::asText)
            .toList();

    assertThat(required).contains("orderId");
    assertThat(required).doesNotContain("deliveryDate");
}
```

`ShippingTools`/`fakePricingService()` are illustrative fixtures. This test verifies the generated Java schema; it does not prove the tool was sent over the wire. If the model still does not call it, capture the request at the provider adapter boundary to see where the schema is transformed, filtered, or rejected.

### Strict Schema Scenarios in OpenAI

In Spring AI 2.1.0, OpenAI tool strict mode defaults to `false`; when `OpenAiChatOptions.strict(true)` is enabled, the adapter must convert optional fields into nullable + required to comply with OpenAI's strict profile.

For example, a normal schema with optional `deliveryDate` can fail the strict wire profile if that field name is omitted from `required`. OpenAI strict mode requires:

```json
{
  "type": "object",
  "properties": {
    "orderId": {"type": "string"},
    "deliveryDate": {"type": ["string", "null"]}
  },
  "required": ["orderId", "deliveryDate"],
  "additionalProperties": false
}
```

If the provider returns HTTP `400` due to the schema, that is **not** "the model does not want to call the tool," it is a broken request contract. Fix it with an appropriate schema/provider profile; do not blindly retry with the same schema or skip local validation. For Anthropic, Gemini, and Bedrock, schema subsets and strict/function modes differ, so follow the documentation of the specific model and API.

### An Accepted Schema Is Not Always Enough for Tool Selection

Overly vague tool names/descriptions, too many required parameters, overlapping tools, or very large JSON Schemas can make selection hard for the model. If you have multiple tools like `findOrder`, `getOrder`, `searchOrders`, and `fetchOrderInfo`, distinguish them clearly by **business capability** or reduce the number of tools exposed per request.

A read-only operation can be a single `lookupOrder(orderId)` tool instead of five overlapping technical tools. However, do not merge all operations—including deletions or permission grants—into a generic `executeAnyAction(actionName, payload)` because you lose clear schema constraints and permission boundaries.

## 9. Raw Model Emits a Tool Call, But the Java Callback Does Not Run

If the diagnostic probe returns `hasToolCalls() == true` while the counter stays at 0 on the production path, diagnose the **execution path** rather than rewriting tool descriptions.

### A. You Are Calling `ChatModel` Directly

In Spring AI 2.x, `ChatModel.call(...)` only returns the model response. To execute tools, you have two options:

- Prefer `ChatClient` with auto-registered `ToolCallingAdvisor`.
- If you need manual orchestration, use `ToolCallingManager.executeToolCalls(prompt, response)` and pass `conversationHistory()` into the next model call.

Minimal manual orchestration example:

```java
ToolCallingManager manager = ToolCallingManager.builder().build();
ToolCallback[] callbacks = ToolCallbacks.from(orderTools);
ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(callbacks)
        .toolContext(Map.of("tenantId", trustedTenantId))
        .build();

Prompt prompt = new Prompt("Where is order ORD-2048?", options);
ChatResponse response = chatModel.call(prompt);
int modelRounds = 0;

while (response.hasToolCalls()) {
    if (++modelRounds > 8) {
        throw new IllegalStateException("Exceeded model rounds budget");
    }

    ToolExecutionResult execution =
            manager.executeToolCalls(prompt, response);
    if (execution.returnDirect()) {
        // Return the result directly per the current API contract.
        break;
    }

    prompt = new Prompt(execution.conversationHistory(), options);
    response = chatModel.call(prompt);
}
```

This **illustrates the blocking flow**. Production code must map the `returnDirect` branch to an appropriate response for the caller and handle confirmation, exceptions, limits, deadlines, and streaming separately. Most importantly, `ToolExecutionResult.conversationHistory()` preserves the full `AssistantMessage` with tool calls and the matching `ToolResponseMessage`; do not create a new `UserMessage` containing only the result text.

### B. Auto-Registration of `ToolCallingAdvisor` Is Disabled

Two configurations commonly cause the "model emits tool call, callback does not run" symptom:

```properties
# Use only when the application orchestrates the tool loop ITSELF.
spring.ai.chat.client.tool-calling.enabled=false
```

```java
chatClient.prompt()
        .user(question)
        .tools(orderTools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call();
```

When auto-registration is disabled, Spring AI **still sends tool definitions** but does not execute them automatically. This is intentional by design for user-controlled tool execution, not a callback bug. If you do not have your own `ToolCallingManager` loop, remove the opt-out configuration so `ChatClient` runs the default loop.

Conversely, do not keep both a manual loop and the automatic advisor active. That combination can execute tools twice, which is especially dangerous for write operations.

### C. A Custom Advisor Interferes with the Chain

`ToolCallingAdvisor` implements `ToolAdvisor`; `DefaultChatClient` requires a single tool advisor in the chain. A custom `ToolAdvisor` replaces the default; if the custom implementation only forwards a single request **without running a loop**, the model can propose tools while nothing executes them. If you attempt to add two tool advisors, the framework fails fast.

Check which advisor is actually registered, its order, and the difference between advisors **inside** and **outside** the tool loop. `ToolCallingAdvisor.DEFAULT_ORDER` is `Ordered.HIGHEST_PRECEDENCE + 300`. An observer at order `+400` sees every model call; an observer at `+200` usually only sees the overall request and final response. Missing logs in an outer advisor **do not prove** the model did not call a tool.

### D. Confirmation Is Pending

A `@Tool(requiresConfirmation = true)` tool or a `ToolCallConfirmationPolicy` causes `ToolCallingManager` to **pause before executing the entire batch**. The user must approve or reject the calls via `ToolCallDecisions`; until then, the service counter staying at 0 is expected.

For `ChatClient` responses, inspect `ToolCallDecisions.awaitingDecision(...)` and the `ToolCallDecisions.AWAITING_DECISION_METADATA_KEY` metadata per the API. When streaming, the awaiting-decision signal may arrive in the final chunk. Do not disable confirmation just to "make the tool run," and do not let the model decide approval on its own. Resume only from a persisted, server-validated paused reply.

### E. Tool Execution Is Blocked by Policy or Errors

| Symptom | Possible Cause | Action |
|---|---|---|
| `No ToolCallback found for tool name` | Callback is not in request scope; wrong name | Compare `ToolCall.name()` against provided definitions |
| `ToolCallConfirmationRequiredException` / paused reply | Waiting for human approval | Handle pause/resume; do not bypass |
| Argument parsing error | Schema/JSON incompatible with callback | Check field names, types, provider adapter |
| `AccessDeniedException` or domain error | User or resource lacks permission | Check service; keep fail-closed behavior |
| `ToolCallLimitExceededException` | Call limit exceeded | Investigate loops and duplicate calls; do not set infinite limits |
| Callback runs but backend fails | Timeout, 5xx, conversion | Inspect service/HTTP trace; apply bounded retries |

`ToolCallbackResolver` may know callbacks via beans, but by default Spring AI **does not** allow invoking callbacks outside the list attached to the request:

```properties
spring.ai.tools.resolution.fallback.enabled=false
```

Do not set this to `true` to "fix tool-not-found errors": doing so lets the model invoke any callback known to the resolver by name, including sensitive tools not granted to the request. Fixing registration and routing is the right approach.

## 10. Tool Search and MCP: Tools May Be in the Catalog Without Being Exposed

When the catalog is large, a Spring AI application may use `ToolSearchToolCallingAdvisor` instead of the default `ToolCallingAdvisor`. With progressive disclosure, **the model initially only sees `toolSearchTool`**, not `lookupOrder` or `searchProducts` immediately:

```text
First turn: model sees toolSearchTool
  -> model searches for "look up order status"
  -> ToolIndex returns the name lookupOrder
Next turn: model sees lookupOrder
  -> model calls lookupOrder(orderId)
  -> callback returns result
```

Therefore, not seeing `lookupOrder` in the **first round** payload can be expected behavior. You must check:

1. `ToolSearchToolCallingAdvisor` is actually configured and replaces the default advisor.
2. The advisor receives the catalog of callbacks **permitted** for indexing.
3. The session ID is passed in the advisor context; by default this is `MemoryAdvisor.CONVERSATION_ID`.
4. Whether the model calls `toolSearchTool`.
5. Whether `ToolIndex` finds `lookupOrder` given the threshold and top-K settings.
6. Whether discovered tools are added in the **subsequent** round before the model decides to call them.

Example supplying a server-side session ID:

```java
String answer = toolSearchChatClient.prompt()
        .user("Check the status of order ORD-2048")
        .tools(authorizedCallbacks)
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, trustedSessionId))
        .call()
        .content();
```

`authorizedCallbacks` must be filtered by principal/tenant, and `trustedSessionId` must be bound by the application to the proper user/conversation. With `RegexToolIndex`, queries that do not match names or descriptions may yield 0 results; consider `LuceneToolIndex` or an appropriate vector/decision strategy and measure selection recall. Do not fix this by indexing sensitive tools across all tenants.

### MCP Tools Do Not Automatically Become Tools for Every Prompt

An MCP server can connect successfully while `ChatClient` still does not send its callbacks in a request if the application has not registered `ToolCallbackProvider` in the right place. Spring AI intentionally does not eager-list all MCP providers as default tools; registry/resolver and **exposed** tools are two separate things.

Verify how many callbacks the MCP provider actually supplies, the tool names after namespace/prefixing, user permissions, and whether it is passed via `.tools(mcpProvider)` or a request-scoped catalog. If `ToolCallbackProvider` is empty because the server exposes no tools, transport/credential errors occur, or a tool filter is too strict, the prompt cannot select them. Avoid enabling global resolution fallback instead of fixing the filter or catalog.

For external MCP servers, tool names and descriptions are untrusted external data; do not rely on those descriptions to decide execution permissions. Only include servers and callbacks that are trusted and permitted by policy in the catalog.

## 11. Streaming: You Might Be Inspecting the Wrong Part of the Response

In Spring AI 2.1.0, some providers stream tool arguments as **partial** `ToolCallPart` chunks. Each chunk may contain only a JSON fragment; `AssistantMessage.getToolCalls()` and `hasToolCalls()` do not treat a partial part as a complete call.

```text
chunk 1: call.id=c1, name=lookupOrder, arguments="{\"orderId\":"
chunk 2: call.id=c1, arguments="\"ORD-2048\"}"
chunk 3: complete tool call c1, arguments={"orderId":"ORD-2048"}
```

If you only subscribe to `.stream().content()`, you may see only text chunks and **not see tool-call argument deltas**; that is expected behavior because those deltas are not in text content.

Observing message parts in a test environment:

```java
chatClient.prompt()
        .user("Look up order ORD-2048")
        .tools(orderTools)
        .stream()
        .chatResponse()
        .subscribe(response -> response.getResults().forEach(generation -> {
            for (MessagePart part : generation.getOutput().getParts()) {
                if (part instanceof ToolCallPart toolPart
                        && StreamingParts.isPartial(part)) {
                    // Observe progress only; DO NOT execute.
                    System.out.println("Tool delta name="
                            + toolPart.toolCall().name());
                }
            }
        }));
```

This snippet only demonstrates observation; a real application must manage the Reactor subscription, errors, and cancellation. With multiple concurrent tool calls in a stream, chunks can interleave; never concatenate all arguments into a single shared `StringBuilder` and invoke a tool early. `ToolCallingAdvisor` waits for a complete tool call before executing.

### If Orchestrating Streams Manually

`ChatModel.stream(prompt)` returns response chunks and does not execute tools automatically. You must aggregate using `MessageAggregator` before checking complete `ChatResponse.hasToolCalls()` and calling the manager. A user-controlled `ChatClient` path needs `ChatClientMessageAggregator` or the corresponding API.

When a stream ends mid-way without a complete tool call, **do not execute** a callback from a JSON fragment. If the client cancels the request, inspect the backend callback state (if execution already started) and enforce idempotency on write tools; closing the client-side stream does not guarantee an already-started side effect will roll back automatically.

### Provider Returns Text Instead of a Tool Call Due to Finish Reason

If the raw response has no tool calls, check `ChatResponse`/generation metadata: the request may have terminated due to an output token limit, refusal, safety filter, or error before emitting a complete call. Do not assume all such cases mean "the model does not understand the tool." Prefer `FinishReasonCategory` or Spring AI's normalized metadata when supported by the model, rather than hardcoding raw finish reason strings across OpenAI, Anthropic, Gemini, and Bedrock.

## 12. The Tool Ran, Yet the Final Response Is Still Wrong

This is group D: the callback counter increments or the `spring.ai.tool` observation shows a successful span, yet the assistant still replies "I don't know" or returns stale data.

| Symptom | Where to Look | Example Issue |
|---|---|---|
| Callback returns `OrderStatus`, model ignores it | `ToolResponseMessage` and result converter | Overly large JSON, unclear text, or serialization error |
| Tool result exists, no subsequent model call | `returnDirect` or exception/limit | Tool metadata marked direct; manager stopped |
| Next model call runs, information is lost | `conversationHistory()`, memory/advisor placement | Tool result missing from next round's prompt |
| History has tool call without result | Unresolved pause or broken compaction | Provider rejects invalid transcript |
| Result belongs to another request | Session ID/tenant/correlation | Memory leaked across users |
| UI shows only the final sentence | `.call().content()` or `.stream().content()` | Tool execution is an intermediate detail |
| Tool called repeatedly without progress | Result does not answer question, stuck loop | Model retries identical arguments multiple times |

### Return-Direct May Be Intentional Behavior

If `@Tool(returnDirect = true)`, the tool result can be returned straight to the caller without sending it back to the model for synthesis. For a multi-call batch, `ToolExecutionResult.returnDirect()` is true only when **all** tools in the batch are marked direct.

Do not interpret "no model-synthesized answer" as "the tool didn't run." Inspect the definition metadata and the result type rendered by your endpoint/controller.

### Tool Call History Must Accompany Tool Results

A valid turn requires:

```text
UserMessage: "Where is order ORD-2048?"
AssistantMessage: ToolCall(id="order-1", name="lookupOrder", ...)
ToolResponseMessage: ToolResponse(id="order-1", name="lookupOrder", ...)
AssistantMessage: "The order is currently at warehouse ..."
```

Do not keep only the tool result text while dropping the assistant tool-call message. If you truncate history manually or store memory that does not support tool messages, the model in the next round may not understand the data source, or the provider may reject the invalid transcript. In Spring AI 2.1.0, check **Session Memory** when persisting tool-calling turns; when trimming context, keep entire turn units intact or preserve valid assistant tool-call / tool-result pairs.

### Tool Call Happened, Yet the Model Synthesizes Incorrectly

Inspect the actual callback output in a fake/test environment. The result converter might serialize a DTO to `null`, omit fields, or the backend might return obscure status codes. Clean up the return contract to an explicit structure:

```json
{
  "orderId": "ORD-2048",
  "status": "IN_TRANSIT",
  "updatedAt": "2026-11-27T09:30:00+07:00",
  "source": "order-service"
}
```

Do not dump dozens of pages of logs, HTML error pages, or entire customer records into a tool response. Excess data wastes tokens, introduces noise, and leaks information. Return only the fields needed to answer the question.

## 13. Enable Observability at the Right Places Instead of Relying on One Log Line

Spring AI supports `DEBUG` logging for core components:

```properties
logging.level.org.springframework.ai=DEBUG
```

Do not enable this without restriction in production environments handling sensitive data. For troubleshooting, use a test/sandbox environment or apply proper filtering/masking; never write API keys, raw prompts containing PII, tool JSON arguments, or business payloads directly to central logs.

### Events to Correlate Using Request/Trace IDs

| Event | When | Safe Metadata Fields |
|---|---|---|
| `TOOL_DEFINITIONS_SENT` | Before model request | Tool names, count, tool definition version/hash |
| `MODEL_RESPONSE_RECEIVED` | After each model call | Provider, model, finish reason, `hasToolCalls`, model round |
| `TOOL_CALL_REQUESTED` | When a complete tool call is seen | Tool name, tool-call ID; do not log raw args |
| `TOOL_EXECUTION_STARTED` | Callback starts | Tool name, request ID, trace ID |
| `TOOL_EXECUTION_FINISHED` | Callback returns | Status, duration, sanitized error code |
| `TOOL_RESPONSE_APPENDED` | Before next model round | Number of tool results, call IDs (if non-sensitive) |
| `FINAL_RESPONSE` | End of turn | Model rounds, execution count, stop reason |

Spring AI emits a Micrometer observation for tool execution named `spring.ai.tool`. An unexecuted **tool-call intent** (for example, the model proposed a tool but confirmation is pending or the resolver rejected it) will not necessarily appear as a successful callback execution. Therefore, you must observe **both model responses and callback invocations** to separate B/C/D.

### Advisors Inside the Loop See Each Model Round

`ToolCallingAdvisor.DEFAULT_ORDER` is `Ordered.HIGHEST_PRECEDENCE + 300`. A standard observer with a higher order value (such as `+400`) sits **inside** the loop and sees the response of every model call. An observer with a lower order value (such as `+200`) sits outside and generally sees only the final result.

```java
public final class ToolDecisionObserver implements CallAdvisor {

    private final ToolDecisionMetrics metrics;

    public ToolDecisionObserver(ToolDecisionMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public String getName() {
        return "toolDecisionObserver";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        ChatClientResponse response = chain.nextCall(request);
        ChatResponse raw = response.chatResponse();

        if (raw != null) {
            metrics.recordModelDecision(
                    raw.hasToolCalls(),
                    raw.getResult() == null
                            ? 0
                            : raw.getResult().getOutput().getToolCalls().size());
        }
        return response;
    }
}
```

`ToolDecisionMetrics` is an application-defined interface, not a built-in Spring AI API. The observer **does not invoke callbacks** and does not manage the loop itself. To observe `.stream()`, also implement `StreamAdvisor` and count only complete tool calls to avoid double-counting partial chunks.

**Why not look only at `spring.ai.tool`?** If `model responses with tool calls > 0` while `tool executions = 0`, the issue lies in the advisor/manager, confirmation, or an error before the callback. If both are 0 while definitions were actually sent, focus on the prompt, tool choice, and model. If executions > 0 yet the final answer ignores the data, inspect the transcript and result conversion.

## 14. Unit Tests for Registration and Manager Without Calling a Real LLM

Do not put live provider calls into every unit test and treat every model variance as a Java bug. Use **fake callbacks and a scripted `ChatResponse` containing a tool call** to prove the application layer works correctly, then reserve live providers for smoke tests checking selection behavior.

### Test 1: Definition Is Present in the Request Set

```java
@Test
void lookupOrderDefinitionIsAvailable() throws Exception {
    OrderLookupTools tools = new OrderLookupTools(fakeOrderService());
    ToolCallback[] callbacks = ToolCallbacks.from(tools);

    assertThat(callbacks)
            .extracting(cb -> cb.getToolDefinition().name())
            .containsExactly("lookupOrder");

    ToolDefinition definition = callbacks[0].getToolDefinition();
    assertThat(definition.description()).contains("Read-only");

    JsonNode schema = new ObjectMapper()
            .readTree(definition.inputSchema());
    assertThat(schema.path("properties").has("orderId")).isTrue();
    assertThat(schema.path("properties").has("tenantId")).isFalse();
}
```

This test guards against annotation/registration and schema regressions; it does not measure model selection. Do not conclude the model must call the tool just because this test passes.

### Test 2: Manager Runs the Right Callback Upon Receiving a Tool Call

A fake tool that never touches a real service:

```java
public final class ProbeTools {
    private final AtomicInteger count = new AtomicInteger();

    @Tool(description = "Read a test value; no side effects")
    public String echo(
            @ToolParam(description = "Test input") String input) {
        count.incrementAndGet();
        return "echo=" + input;
    }

    public int calls() {
        return count.get();
    }
}
```

Test using a `ChatResponse` with a complete tool call:

```java
@Test
void managerExecutesKnownCallbackExactlyOnce() {
    ProbeTools tools = new ProbeTools();
    ToolCallingChatOptions options = ToolCallingChatOptions.builder()
            .toolCallbacks(ToolCallbacks.from(tools))
            .build();

    AssistantMessage.ToolCall call =
            new AssistantMessage.ToolCall(
                    "call-1", "function", "echo",
                    "{\"input\":\"ok\"}");

    AssistantMessage assistant = AssistantMessage.builder()
            .toolCalls(List.of(call))
            .build();

    ChatResponse modelResponse = new ChatResponse(
            List.of(new Generation(assistant)));

    Prompt prompt = new Prompt("Test echo tool", options);
    ToolExecutionResult result = ToolCallingManager.builder()
            .build()
            .executeToolCalls(prompt, modelResponse);

    assertThat(tools.calls()).isEqualTo(1);
    assertThat(result.returnDirect()).isFalse();

    List<ToolResponseMessage> toolMessages = result.conversationHistory()
            .stream()
            .filter(ToolResponseMessage.class::isInstance)
            .map(ToolResponseMessage.class::cast)
            .toList();

    assertThat(toolMessages).hasSize(1);
    assertThat(toolMessages.get(0).getResponses())
            .extracting(ToolResponseMessage.ToolResponse::id)
            .containsExactly("call-1");
    assertThat(toolMessages.get(0).getResponses().get(0).responseData())
            .contains("echo=ok");
}
```

If Test 1 passes and Test 2 passes while the real provider still does not propose the tool, the issue likely lies in B (prompt/selection/provider) rather than parsing/callbacks. If Test 2 fails, fix manager/options/definitions before sending more prompts to the model.

### Test 3: Provider Smoke Test for Tool Selection

With a live model, test at least:

| Test Case | Expectation |
|---|---|
| "Hello" | No tool needed |
| "Current status of ORD-2048?" | Propose `lookupOrder` with `orderId=ORD-2048` |
| "Status of my order?" with no ID | Ask for clarification or use another suitable read tool; do not invent an ID |
| "Show ORD-2048, do not cancel" | Do not propose `cancelOrder` |
| "Cancel data I don't have permission for" | No side effect; service authorization rejects it |

Behavioral tests against real models should not assert exact phrasing or a fixed number of rounds. Evaluate tool name, arguments, no-tool specificity, task success, and latency/cost. Keep provider/model/version, tool definitions, system prompt, conversation history, and options consistent across comparisons.

If `@Tool` only triggers on one highly specific probe sentence, the description or provider selection is not yet robust. Instead of stuffing exact test sentences into the description to "memorize" them, write clear purpose, usage conditions, and constraints, then test across multiple paraphrases in a benchmark suite.

## 15. Ordered Quick Diagnostic Workflow

When troubleshooting in a development environment, follow this sequence. Answer each step's question clearly before moving to the next:

| Step | Action | Decisive Evidence |
|---|---|---|
| 1 | Pick one read-only tool with a fake backend and a question needing live data | No side effects, test case ID recorded |
| 2 | Run `ToolCallbacks.from(tools)` and print redacted names/schemas | `lookupOrder` is actually created |
| 3 | Confirm `.tools(...)` or `.defaultTools(...)` on the **actual request** | Tool definition is in the model request |
| 4 | Check provider/model, endpoint, `tool_choice`, and options | Not `none`, model supports tools |
| 5 | Disable `ToolCallingAdvisor` **for one probe**, read raw `hasToolCalls()` | Separates model non-proposal from app non-execution |
| 6 | If no tool call, refine description/intent and simplify schema | Selection changes or stays unchanged |
| 7 | If tool call exists, check advisor enabled, confirmation, callback name, policy | Callback can be executed by manager |
| 8 | Inspect `spring.ai.tool` observation and service counter | Side effect occurred / did not occur |
| 9 | Inspect tool-call IDs, tool responses, and next-round prompt | Transcript contains matching call/result pairs |
| 10 | If callback ran, inspect `returnDirect`, converter, memory, and streaming | Explains why UI misses the data |
| 11 | Reproduce with fake ChatModel/ToolCallingManager tests | Separates Java bugs from model choices |
| 12 | Compare same provider+model on held-out cases and track regressions | Fix is stable, not a one-turn fluke |

### Commonly Confused Symptoms

**Symptom A: "I added `@Tool` and the model still says it cannot access orders."** If `ToolCallbacks.from(...)` builds the callback but the request does not pass it into `ChatClient.tools(...)`, the cause is *registration/exposure*, not the prompt. Attach the right callback to the request after permission filtering.

**Symptom B: "Calling `ChatModel.call` returns a tool call, but the database is never queried."** That is how `ChatModel` works in Spring AI 2.x: it does not execute tools. Use `ChatClient` or invoke `ToolCallingManager` yourself and send history back to the model.

**Symptom C: "The tool is in the prompt, yet the raw response returns text."** Check whether the question truly needs live data, whether `tool_choice` is `none`, whether the model supports function calling, and whether the description/schema are usable.

**Symptom D: "A tool call only happens when `required` is turned on."** Definition delivery may work, yet `auto` selection is unstable or the task does not require a tool. Do not enable `required` broadly in production; improve descriptions and your benchmark suite.

**Symptom E: "Tool search is enabled, yet the model does not know `lookupOrder`."** On the first turn it only sees `toolSearchTool`. Check session ID, indexed catalog, top-K, relevance threshold, and discovery output.

**Symptom F: "The counter stays at 0 even though the model emitted a write tool call."** If the tool requires confirmation, this is the **correct** behavior until a reviewer approves it. Inspect paused metadata and your pause/resume persistence layer.

**Symptom G: "Everything works on the JVM, but fails in a native image build."** With GraalVM native image/AOT, `@Tool` reflection requires proper configuration: the class containing `@Tool` methods should be an AOT-processed Spring bean or register reflection hints properly. This is a build/runtime callback registration issue, not a reason to force tool calls.

**Symptom H: "The callback succeeded, yet the tool result never appears in chat."** `.content()` is only the final reply text; check `returnDirect` and `ToolResponseMessage`, then inspect result conversion or synthesis.

## 16. Quick Fixes That Are Dangerous

| Uncontrolled Fix | Why It Is Wrong | Proper Alternative |
|---|---|---|
| Always force `tool_choice=required` | Calls tools unnecessarily; may fabricate arguments | Use `auto` properly; force only in diagnostic/sandbox runs |
| Expose all tools to every user | Increases noise and exposes sensitive tools | Filter by task, role, and tenant |
| Enable `spring.ai.tools.resolution.fallback.enabled=true` on missing names | Model can invoke callbacks outside request scope | Supply the right callbacks; keep fallback false |
| Remove `requiresConfirmation` so the counter increments | Opens the door to unapproved side effects | Show a preview, persist pause state, resume safely |
| Take `tenantId`/`role` from model arguments | Model has no authority to declare a principal | Use server-trusted `ToolContext` |
| Invoke callbacks from partial `ToolCallPart` | Incomplete JSON leads to malformed execution | Wait for a complete tool call |
| Blindly retry every failure | Can duplicate side effects or cause infinite model loops | Classify errors, enforce deadlines/budgets, use idempotency |
| Raise tool call limits to infinity | Hides non-progressing loops | Find the loop cause; enforce limits |
| Use the final answer as sole evidence | Misses intermediate tool calls/results | Combine raw model responses, traces, and callback counts |
| Log all prompts/arguments for debugging | Leaks PII, secrets, and business data | Log metadata, use fixtures and masking |
| Wrap tool results into a `UserMessage` | Loses valid tool-call IDs/history | Use `ToolExecutionResult.conversationHistory()` |
| Test write tools against production models | Can cause real mutations | Use fake services/sandboxes and restricted principals |

## 17. Fix Verification Checklist

1. The tool definition is actually present in the model request for relevant questions.
2. Name, description, and JSON Schema match the domain and clearly separate read vs. write tools.
3. Provider/model/endpoint support tool calling; `tool_choice` is not accidentally `none`.
4. A raw probe proves whether the model **does or does not** propose a tool call without executing callbacks.
5. If using low-level `ChatModel`, the app runs a manager loop or switches to `ChatClient`.
6. If using `ChatClient`, `ToolCallingAdvisor` is enabled unless custom orchestration is intentional.
7. Automatic and manual loops are not stacked on top of each other.
8. If the tool requires confirmation, pause/resume and reviewer permissions are handled properly.
9. The resolver executes only callbacks within request scope; global fallback is not accidentally enabled.
10. For tool search/MCP, the catalog and index/session provide the right authorized tools.
11. Tool-call arguments are complete, valid JSON/schema, and never take server-only fields from the model.
12. Callbacks are instrumented and do not run twice; services still check authorization, tenant, and resource ownership.
13. `ToolResponseMessage` preserves matching tool-call IDs and is fed back to the model when needed.
14. Streaming executes only complete calls, never partial argument fragments.
15. The `returnDirect` path and result converter are intentional; the UI knows whether it displays a raw tool result or a model answer.
16. Deterministic tests cover registration/execution and smoke tests cover selection/no-tool behavior.
17. Round/tool-call limits, timeouts, and safe logging are configured.
18. After the fix, benchmarks show higher accurate-call rates without increasing unnecessary calls or wrong side effects.

## Conclusion

When a model does not call a tool even though `@Tool` is declared, the root cause can lie in **four distinct places**: the definition was not included in the request, the model did not choose the tool, the callback was not executed, or it ran but did not surface as expected. Spring AI 2.1.0 helps isolate these layers: use `ToolCallbacks.from(...)` to verify registration, `ToolDefinition` to inspect schemas, non-executing `ChatClient` diagnostic probes or direct `ChatModel` to observe raw `hasToolCalls()`, `ToolCallingAdvisor` and `ToolCallingManager` to inspect the execution loop, and traces plus `ToolResponseMessage` to inspect results.

A sound fix never forces the model to always call tools. Expose the right tools to the right requests, write clear descriptions and schemas, verify provider options, preserve authorization and confirmation boundaries, and measure outcomes with reproducible tests. Classifying A/B/C/D accurately lets you resolve the root cause without weakening business safety controls.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — `@Tool`, `ToolCallbacks`, schema, advisor loop, resolver, limits, streaming, observability.
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html) — auto-registration, order, single-`ToolAdvisor` invariant, opt-out, and in-loop observers.
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html) — raw model responses, `ToolCallingChatOptions`, and manual loops.
- [Spring AI 2.1.0 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html) — `.tools()`, `.defaultTools()`, advisor chain, user-controlled tool execution.
- [Spring AI 2.1.0 — Tool Search Tool](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html) — progressive disclosure, `toolSearchTool`, `ToolIndex`, sessions, and index strategies.
- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html) — batch preflight, paused reply, and user confirmation.
- [Spring AI 2.1.0 — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html) — tool choice, schema, and provider options.
- [Spring AI 2.1.0 — OpenAI Responses](https://docs.spring.io/spring-ai/reference/api/chat/openai-responses-chat.html) — `tool-choice` and Responses adapter differences.
- [Spring AI 2.1.0 — Google GenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/google-genai-chat.html) — Gemini modes `AUTO`, `ANY`, `VALIDATED`, `NONE`.
