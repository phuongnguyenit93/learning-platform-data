# Troubleshooting

## Model Selects the Wrong Tool or Invents a Non-Existent Name

A Spring AI application exposes three tools: `lookupOrder`, `estimateDelivery`, and `changeDeliveryAddress`. The user asks "When will order ORD-100 arrive?" yet the model requests `changeDeliveryAddress`, or returns a tool call named `getOrderETA` even though that name **does not exist in the request's tool list**. Sometimes the model picks the right name, yet the callback does not run; other times a tool invokes the wrong service because two callbacks share the same name. These symptoms look like "the model picked the wrong tool," yet their root causes, responsibilities, and fixes are completely different.

This lesson in the `SPRING_AI_TOOL_CALLING` module focuses on diagnosing the entire path from the model requesting a tool call through `@Tool`/`ToolCallback`, JSON Schema arguments, `ToolContext`, `ToolCallingAdvisor`, `ToolCallingManager`, and the business service. The scope covers **Spring AI 2.1.x**, contrasted with Spring AI 1.x/2.0.x where differences exist; examples use syntax suitable for Spring AI 2.x. The goal is not "forcing the model to call a tool at all costs," but rather **calling the right tool within the right permission scope with verifiable results, or calling none when data is insufficient**.

When diagnosing, do not conclude "the model invented a name" based only on the final answer. A text statement like "I called `getOrderETA`" may be a false model claim rather than an `AssistantMessage.ToolCall`. Inspect the **model response containing actual tool calls**, the `ToolDefinition` set exposed to the model, the set of callbacks allowed to execute, and callback audits.

### 1. Distinguish Five Symptoms Before Fixing

| Visible Symptom | What the Actual Fault May Be | Where to Check First |
| --- | --- | --- |
| Model calls an **existing** tool for the wrong purpose | Wrong selection decision (tool selection) | Tool descriptions, prompt, tool count, user intent |
| Model calls a **name absent from the sent contract** | Hallucinated tool name / incomplete stream data / adapter | Raw `ChatResponse`, actual list of tool names |
| Tool exists as a Spring bean but does not run | `ToolCallback` not attached to the request; fallback disabled | `.tools(...)`/`.defaultTools(...)`, resolver |
| Tool has the right name but runs the **wrong handler** | Name collision when merging local/MCP on a low-level path | `ToolDefinition.name()` across all callbacks, merge logic |
| Model picks right, callback runs right, final answer is wrong | Misinterpretation of result or broken history | `ToolResponseMessage`, next model round, result grounding |

Two additional easily confused failures: **schema-invalid arguments** (right tool name, deserialization fails) and **permission denied** (right callback selected, service intentionally refuses execution). Record them as distinct states instead of lumping them into "wrong tool."

### 2. Diagram to Identify the Fault Layer

```mermaid
flowchart TD
    A[Report received: wrong tool or no tool called] --> B{Does model response have a complete ToolCall?}
    B -->|No| C[Check no-tool choice, stream partial, tool loop disabled]
    B -->|Yes| D{Is the call name in request tool definitions?}
    D -->|No| E[Hallucinated/obsolete tool name or adapter mismatch]
    D -->|Yes| F{Matches business intent?}
    F -->|No| G[Description/schema/catalog/prompt/tool search]
    F -->|Yes| H{Callback attached, resolver valid?}
    H -->|No| I[Tool registration, policy, fallback disabled]
    H -->|Yes| J{Did callback execute?}
    J -->|No| K[Confirmation, limits, auth, errors]
    J -->|Yes| L{Correct result/handler?}
    L -->|No| M[Name collision, argument mapping, service bugs]
    L -->|Yes| N[Check history/final answer grounding]
```

Follow the diagram in order: do not tweak the prompt before verifying that the callback was **exposed** and **registered** properly. Do not enable fallback to "fix" a non-existent name, because doing so can escalate permissions for the request.

### 3. Understand Three Name Sets: Model-Visible, Executable, and Global

In Spring AI 2.1, clearly separate:

- **Model-visible tool definitions:** the list of names/descriptions/JSON Schemas sent with the request to the LLM provider.
- **Request-attached callbacks:** callbacks the request permits for execution via `.tools(...)`, `.defaultTools(...)`, or `ToolCallingChatOptions.toolCallbacks(...)`.
- **Application-wide resolver catalog:** `ToolCallback` beans and tools from certain `ToolCallbackProvider` beans that `StaticToolCallbackResolver` can look up by name; **MCP providers are excluded from the resolver by default** to avoid eager listing of remote tools.

These three sets **are not always identical**. Having a `ToolCallback` bean in the IoC container does not mean the tool was introduced to the model. Conversely, the model may emit a tool-call request with a name it invented even though that name is absent from the definitions. When fallback is disabled, the request is not allowed to auto-execute callbacks outside the attached set.

```mermaid
flowchart LR
    A[Registered ToolCallback beans] --> R[Resolver Catalog]
    B[Per-request tools] --> Q[Allowed callbacks for request]
    C[ChatClient defaultTools] --> Q
    Q --> D[Model-visible ToolDefinitions]
    D --> M[Model emits tool call by name]
    M --> X[ToolCallingManager resolution]
    Q --> X
    R -.->|Only when fallback enabled| X
    X --> E[ToolCallback.call]
```

Naming each set distinctly makes logs readable:

```text
caseId=order-eta-001
modelVisibleNames=[lookupOrder, estimateDelivery]
attachedCallbackNames=[lookupOrder, estimateDelivery]
resolverCatalogNames=[lookupOrder, estimateDelivery, deleteOrder]
modelProposedName=getOrderETA
resolutionFallbackEnabled=false
callbackExecuted=false
classification=UNKNOWN_TOOL_NAME
```

This is an **illustrative structured diagnostic event**; avoid logging full arguments, `ToolContext`, tokens, emails, or sensitive business results.

### 4. The Proper Invocation Path in Spring AI 2.x

With `ChatClient`, the default tool loop lives in `ToolCallingAdvisor` (order `Ordered.HIGHEST_PRECEDENCE + 300`). The advisor receives the model response, checks `hasToolCalls()`, uses `ToolCallingManager` to execute callbacks, and sends `ToolResponseMessage` back to the model when needed.

```java
@Component
public class OrderTools {

    private final OrderService orders;

    public OrderTools(OrderService orders) {
        this.orders = orders;
    }

    @Tool(
        name = "lookupOrder",
        description = "Read-only lookup of order status by existing orderId. Does not modify data.")
    public OrderSummary lookupOrder(
            @ToolParam(description = "Order ID provided by user, e.g. ORD-100")
            String orderId,
            ToolContext toolContext) {

        String tenantId = requireTrusted(toolContext, "tenantId");
        String userId = requireTrusted(toolContext, "userId");
        return orders.findVisibleOrder(tenantId, userId, orderId);
    }
}
```

`requireTrusted` is a custom business helper that must reject requests missing an authenticated context. Spring AI does not automatically grant authorization simply because `@Tool` is called. Tool names and schemas guide **model decisions**; authorization relies on the application's security context.

Explicit request configuration:

```java
ChatClient client = ChatClient.builder(chatModel)
    .defaultSystem("""
        You may only call tools included in the request's tool list.
        When orderId is missing, ask for it instead of guessing.
        Do not claim data was modified unless the tool succeeded.
        """)
    .build();

String answer = client.prompt()
    .user("Check order ORD-100")
    .tools(orderTools)
    .toolContext(Map.of(
        "tenantId", authenticatedTenantId,
        "userId", authenticatedUserId))
    .call()
    .content();
```

This is **model guidance**, not the sole security control. If the model proposes a disallowed tool, `ToolCallingManager`/application policy must **fail closed**; the service still verifies permissions per `orderId`.

### 5. Why Might `@Tool` Fail to Appear to the Model?

Common causes include:
1. A `@Tool` method exists, but the object containing it **was not passed to `.tools(...)` or `.defaultTools(...)`**.
2. A `ToolCallback` bean exists, yet the developer only injected the service; the callback was not attached to the request.
3. A dynamic `ToolCallbackProvider` is used, but the provider was not passed to the request or returned an empty list due to permissions.
4. `@Tool` was placed on the wrong method or callbacks were built from an object lacking valid methods; `ToolCallbacks.from(...)` did not produce the expected contract.
5. The model does not support native tool calling or the request sends incompatible options; the provider adapter drops or alters definitions.
6. The code path calls `ChatModel.call()` instead of `ChatClient.call()` and assumes tools execute automatically.

Difference between declaring and attaching:

```java
// Simply declaring a ToolCallback bean is not enough for the model to see it.
@Bean
ToolCallback lookupTool(OrderLookupService service) {
    return FunctionToolCallback.builder("lookupOrder", service::lookup)
        .description("Look up an order by orderId")
        .inputType(OrderLookupRequest.class)
        .build();
}

// Pass the callback into the specific request that needs it.
String result = chatClient.prompt()
    .user("Look up ORD-100")
    .tools(lookupTool)
    .call()
    .content();
```

`lookupTool` in the example refers to the bean injected at the call site; it is not resolved automatically by method name. Spring AI 2.0 and later no longer use the 1.x `toolNames(...)` mechanism with bare `Function` beans: use an explicit `ToolCallback` or an object with `@Tool`.

### 6. `.tools(...)` and `.defaultTools(...)`: Exposing More Than Expected

In Spring AI 2.1:

- `ChatClient.Builder.defaultTools(...)` attaches default tools to **every** request on that client.
- `ChatClientRequestSpec.tools(...)` **appends** tools to defaults; it **does not replace** them.
- When using low-level `ChatModel`, `ToolCallingChatOptions.toolCallbacks(...)` from a request can **override** model-level defaults.
- When combining `.tools(...)` and `.options(...)` on `ChatClient`, understand precedence; tools attached outside options take priority.

For example, an overly broad tool in defaults can cause the model to pick the wrong one:

```java
ChatClient sharedClient = ChatClient.builder(model)
    .defaultTools(readTools, adminTools)
    .build();

// Do not mistakenly assume .tools(readTools) removes adminTools.
sharedClient.prompt()
    .user("Look up order status")
    .tools(readTools)
    .call();
```

Fix this by **not placing high-risk tools in defaults**, creating clients configured by domain/risk tier, or attaching only policy-approved callbacks:

```java
ChatClient limitedClient = ChatClient.builder(model)
    .build();

String answer = limitedClient.prompt()
    .user(question)
    .tools(allowedReadCallbacks)
    .call()
    .content();
```

Inspect the actual merged name list; a system with 100 tools when a request only needs two creates noise for the model and increases misselection rates.

### 7. Name, Semantic, and Schema Differences

Spring AI generates a `ToolDefinition` consisting of:
- `name()`: a unique name in the tool set, defaulting to the Java method name unless `@Tool(name=...)` is set.
- `description()`: describes **what the tool does, when to use it, and when not to use it**.
- `inputSchema()`: JSON Schema including required fields, types, descriptions, and enums; it should match data the user can supply.

Example of poor descriptions:

```java
@Tool(description = "Process orders")
public String order(String id, String data) { ... }

@Tool(description = "Shipping operations")
public String shipping(String id) { ... }
```

These two tools are easily confused due to overlapping scope and vague parameter names. Fix with **non-overlapping contracts**:

```java
@Tool(
    name = "lookupOrder",
    description = """
        READ-ONLY lookup of order status by an existing orderId.
        Use when the user asks what state the order is currently in.
        DO NOT use to calculate ETA or change an address.
        """)
public OrderSummary lookupOrder(
        @ToolParam(description = "Order ID, e.g. ORD-100")
        String orderId) { ... }

@Tool(
    name = "estimateDelivery",
    description = """
        Estimate delivery date for an order and postal code.
        Use when the user asks when it will be delivered; DO NOT edit the address.
        If orderId or postalCode is missing, ask for it first.
        """)
public DeliveryEstimate estimateDelivery(
        @ToolParam(description = "Order ID") String orderId,
        @ToolParam(description = "Postal code") String postalCode) { ... }
```

If the model picks the wrong tool, inspect both the *description* and the input schema, not just the name. If `postalCode` is marked required when the user does not have it, the model may fabricate a value instead of asking; consider splitting into a clarification step or exposing the tool only when sufficient inputs exist. Conversely, making every field optional when the service requires them causes runtime failures.

### 8. Why Does the Model Emit a Name That Does Not Exist at All?

Possible causes:

| Cause | Evidence | Direction to Fix |
| --- | --- | --- |
| Model invents a "plausible" name from user phrasing | Tool call `getOrderETA` while definitions only have `estimateDelivery` | Clear tool descriptions; prompt stresses **verbatim** names; test against hallucination |
| History contains an obsolete tool name | Earlier turn used `getOrderETA`, code later renamed it | Version session/catalog; do not blindly alias to risky tools |
| Provider adapter/config omits definitions | Outbound payload is missing tool names | Check adapter, option overrides, and capability |
| MCP server renamed/prefixed or catalog changed | App callback is `shipping_getEta`, model guesses `getEta` | Use **post-prefix actual names**; manage catalog revisions |
| Incomplete streaming delta | Partial `ToolCallPart` lacks ID/name/arguments | Wait for complete call; do not execute deltas |
| Prompt injection in tool result/documents | External source instructs model to call `adminDelete` | Treat tool results as untrusted data; fail closed |
| Router/ToolSearch exposes different tools per round | A tool is unauthorized or not yet revealed | Inspect per-iteration tool set, policy, and history |

No prompt technique guarantees 100% model compliance. The **execution boundary** must permit only attached/allowlisted callbacks, and must turn invalid names into a safe error result rather than guessing or executing a similar tool.

### 9. Resolver Fallback: "Just Look Up Matching Tool Names App-Wide" Is a Security Trap

`ToolCallbackResolver.resolve(toolName)` looks up a callback by name. `StaticToolCallbackResolver` is auto-configured by default with `ToolCallback` beans and certain providers, yet **does not attach** those tools to the prompt automatically. Since **Spring AI 2.0.1**, when the model emits a tool call not present in the request-attached callbacks, fallback to the application-wide resolver is **disabled by default**.

```properties
spring.ai.tools.resolution.fallback.enabled=false
```

Custom-built managers have the same setting:

```java
ToolCallingManager manager = ToolCallingManager.builder()
    .resolutionFallbackEnabled(false)
    .build();
```

If fallback is enabled:

```java
// Not a safe default fix.
ToolCallingManager manager = ToolCallingManager.builder()
    .toolCallbackResolver(resolver)
    .resolutionFallbackEnabled(true)
    .build();
```

...then the model can request a tool that **was never attached to the request**, and that tool will still execute if the resolver finds it. This is especially dangerous when the catalog contains write/delete tools. **Do not enable fallback just to mask registration errors**, even when logs say "tool not found."

Summary of expectations:

| Tool Attached? | In Resolver? | Fallback | Expected Outcome |
| --- | --- | --- | --- |
| Yes | Yes or No | Any | Request resolver uses the attached callback |
| No | Yes | `false` | Must not execute |
| No | Yes | `true` | Can execute outside advertised tools — risky |
| No | No | Any | No valid callback to execute |

The **authorization contract** remains in the application/business service; even when a callback is attached, model arguments must never grant extra permissions.

### 10. Never Auto-Correct Names Using Fuzzy Matching in the Execution Path

A tempting "quick fix":

```text
Model proposes: getOrderETA
Available: estimateDelivery
Auto-correct: getOrderETA -> estimateDelivery
Execute immediately
```

This is unsafe. A name close to `deleteOrder` could be mapped to a destructive tool; a legacy name that used to be read-only might have been replaced by a write tool. A tool name is an **execution contract identifier**, not a search query that can be auto-corrected without oversight.

Better approaches:

- **Do not execute unknown tools**; log a redacted `UNKNOWN_TOOL_NAME` error code.
- If the application needs recovery, return a clarifying question to the user or instruct the model to retry **using only the exposed tool set**, within a bounded budget.
- If renaming a tool during migration, use a **static, versioned, permission-reviewed** alias registry; an alias must map to exactly one callback with identical semantics and permissions, never via string distance.
- Avoid letting the model list the entire resolver to "find" a close match.
- When progressive tool discovery is needed, use a tool-search mechanism scoped by an allowlist before indexing, with relevance thresholds and authorization checks.

You can refine prompts to encourage exact tool names, but never rely on prompts as the final barrier preventing unauthorized tools from running.

### 11. Place a Guard at the Execution Boundary: Match Against the Request Allowlist

In a **user-controlled tool loop**, you can validate `AssistantMessage.ToolCall.name()` before calling `ToolCallingManager`. Illustrative skeleton:

```java
static Set<String> callbackNames(ToolCallback[] allowed) {
    return Arrays.stream(allowed)
        .map(cb -> cb.getToolDefinition().name())
        .collect(Collectors.toUnmodifiableSet());
}

static void validateNames(
        ChatResponse modelResponse,
        ToolCallback[] allowed) {

    Set<String> names = callbackNames(allowed);

    for (Generation generation : modelResponse.getResults()) {
        for (AssistantMessage.ToolCall call :
                generation.getOutput().getToolCalls()) {

            if (!names.contains(call.name())) {
                throw new UnknownToolNameException(
                    "Tool name not in request allowlist");
            }
        }
    }
}
```

`UnknownToolNameException` is a custom application exception. Do not put unverified names that might contain untrusted data into raw HTTP responses or unescaped logs. For telemetry, normalize and truncate lengths, attach diagnostic codes, and never copy tokens/PII from arguments.

A manual loop using the same allowlist:

```java
ToolCallback[] allowed = ToolCallbacks.from(orderTools);
ToolCallingChatOptions options = ToolCallingChatOptions.builder()
    .toolCallbacks(allowed)
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage("Check status of ORD-100")), options);

ToolCallingManager manager = ToolCallingManager.builder()
    .resolutionFallbackEnabled(false)
    .build();

ChatResponse response = chatModel.call(prompt);

while (response.hasToolCalls()) {
    validateNames(response, allowed);  // Fail closed.

    ToolExecutionResult result =
        manager.executeToolCalls(prompt, response);

    if (result.returnDirect()) {
        // Application returns the tool result directly to the caller,
        // without creating another model round.
        break;
    }

    prompt = new Prompt(result.conversationHistory(), options);
    response = chatModel.call(prompt);
}
```

This is a **branching logic skeleton**, omitting timeouts, max iterations, confirmation, metadata, final result conversion, and safe error handling. A production manual loop must add all of these; if you do not need per-iteration orchestration control, use `ChatClient` with `ToolCallingAdvisor` and let the manager scope callbacks to the request.

### 12. `ChatClient` Configured Properly Yet Callback Does Not Run: Check the Advisor

Another issue often blamed on the model: the model returned a valid `ToolCall` and the callback is in the request, yet no execution occurs. In Spring AI **2.x**, calling `ChatModel.call(prompt)` directly only returns the model response—it **does not run an automatic tool loop** like 1.x did.

On the `ChatClient` path, auto-registration might be turned off:

```properties
# Set false only when the application genuinely wants manual orchestration.
spring.ai.chat.client.tool-calling.enabled=false
```

Or on a single request:

```java
ChatClientResponse raw = chatClient.prompt()
    .user("Check ORD-100")
    .tools(orderTools)
    .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
    .call()
    .chatClientResponse();
```

When the advisor is disabled, the model **still sees definitions and emits tool calls**, yet callbacks do not run automatically. The caller must inspect the response and invoke `ToolCallingManager` manually. If you only want per-iteration logs/metrics, write an observer advisor implementing `CallAdvisor`/`StreamAdvisor` ordered inside the loop instead of disabling the default loop.

`ToolAdvisor` is the marker identifying the single advisor that owns the loop. If a custom logging advisor accidentally implements that marker without implementing a loop, `DefaultChatClient` will skip adding the default `ToolCallingAdvisor`. Inspect the actual advisor chain and avoid registering two `ToolAdvisor` instances or dropping the loop via custom code.

### 13. Name Collisions: A Failure More Dangerous Than Hallucination

Two tools sharing the same `ToolDefinition.name()` can come from a local `@Tool` and an MCP server, or from two different providers.

Spring AI 2.1:
- `ChatClient.tools(...)`/`defaultTools(...)` **checks for duplicate names after merging** and can throw `IllegalStateException` instead of running the wrong one.
- `ToolCallbacks.from(...)`/providers may reject duplicate names when building callbacks (the exact exception type varies across Spring AI versions).
- If the application **manually builds `ToolCallingChatOptions` and calls low-level `ChatModel`/manager**, `ChatClient`'s merged-list validation **is skipped**. The first callback with that name may silently win.

This risks invoking the wrong handler even when the model **picked the exact right name**.

```java
static void assertNoDuplicateNames(ToolCallback[] callbacks) {
    Map<String, Long> counts = Arrays.stream(callbacks)
        .collect(Collectors.groupingBy(
            cb -> cb.getToolDefinition().name(),
            Collectors.counting()));

    List<String> duplicates = counts.entrySet().stream()
        .filter(e -> e.getValue() > 1)
        .map(Map.Entry::getKey)
        .sorted()
        .toList();

    if (!duplicates.isEmpty()) {
        throw new IllegalStateException(
            "Duplicate tool names: " + duplicates);
    }
}
```

Use this check at the integration boundary before sending tool definitions. You can also call `ToolCallingChatOptions.validateToolCallbacks(...)` per the 2.1 API to reuse framework validation when available. For callbacks with side effects, namespace names by domain—such as `orders_lookup`, `shipping_estimate`, `billing_createInvoice`—instead of naming everything `search` or `update`.

### 14. Legacy and Modern MCP Handle Naming Differently

When integrating `SyncMcpToolCallbackProvider`/`AsyncMcpToolCallbackProvider`, the tool name visible to the model may differ from the original name on the MCP server.

| Source / Connection Type | Tool Name on Server | Actual Exposed Name May Be |
| --- | --- | --- |
| Local `@Tool` | Java/annotation name | `lookupOrder` |
| Legacy MCP, no collision | `search` | `search` |
| Legacy MCP, collision across two connections | `search` on two servers | `search` and `alt_1_search` |
| Legacy MCP, special characters | `my-special-tool` | `my_special_tool` |
| Modern MCP connection named `tickets` | `search` | `tickets_search` |
| Custom prefix generator | `search` | Name defined by generator |

The MCP Client Starter uses `DefaultMcpToolNamePrefixGenerator` for legacy connections, ensuring unique names **across MCP connections**; it does not check local `@Tool` names. With modern MCP (2026-07-28 protocol), the default name is `<connection>_<tool>`, with dedicated filter/prefix generators: `McpModernToolFilter` and `McpModernToolNamePrefixGenerator`. Do not configure a legacy filter assuming it applies to a modern connection.

If `tickets_search` was attached to the request and the model calls `searchTickets`, that is a name mismatch; however, if the app only logs the raw server name `search` and concludes the model hallucinated, that is a **telemetry/namespace** mistake. Compare `getToolDefinition().name()` **after all prefixing, filtering, and provider resolution steps**.

For dynamic MCP catalogs, pay attention to tool list lifecycle, TTL/caching, and caller scope: a shared MCP session could hold a tool list discovered under a different identity rather than per-tenant partitioning. Tool discovery does not replace per-request authorization on the MCP server.

### 15. MCP Provider Exists, Yet the Model Does Not See the Tool

The MCP starter may create a `SyncMcpToolCallbackProvider` bean, yet **does not automatically append it to every `ChatClient`**; eager listing of all remote tools is intentionally restricted. You must attach it explicitly:

```java
@Service
public class ShippingAssistant {

    private final ChatClient chatClient;
    private final SyncMcpToolCallbackProvider shippingTools;

    public ShippingAssistant(
            ChatClient chatClient,
            SyncMcpToolCallbackProvider shippingTools) {
        this.chatClient = chatClient;
        this.shippingTools = shippingTools;
    }

    public String askShipping(String question) {
        return chatClient.prompt()
            .user(question)
            .tools(shippingTools)
            .call()
            .content();
    }
}
```

This snippet assumes the provider is already filtered and the caller is authorized for the tools inside. In a multi-tenant system, never attach a provider containing all remote tools to every user; filter tools by policy or create scoped clients/services, and enforce authorization on the MCP server.

Practical diagnostic steps:
1. Did the MCP connection initialize and list tools successfully?
2. Is `toolcallback.enabled` turned on, and does the provider return callbacks?
3. Did a filter accidentally exclude all tools? Are modern/legacy filters matched to the right type?
4. How did prefix/name generators alter the names?
5. Did the request call `.tools(provider)`, or was the bean only injected without being used?
6. Do merged tool names collide with local tools or another provider?
7. Does the MCP caller/credential have permission to invoke that tool?
8. Is a per-user client/session needed instead of shared discovery?

Do not fix this by enabling resolver fallback: MCP providers are excluded from the default resolver, and fallback can allow execution outside the request scope.

### 16. Streaming: A Tool-Call Fragment Is Not Yet a Complete Call

Some model providers stream tool names, IDs, and JSON arguments incrementally. Spring AI 2.1 represents these as `ToolCallPart` objects marked partial. These fragments **are not complete tool calls**; `AssistantMessage.getToolCalls()` and `ChatResponse.hasToolCalls()` ignore them, so `ToolCallingManager` does not execute fragments.

```java
chatClient.prompt()
    .user("Look up ORD-100")
    .tools(orderTools)
    .stream()
    .chatResponse()
    .subscribe(chunk -> chunk.getResults().forEach(result -> {
        for (MessagePart part : result.getOutput().getParts()) {
            if (part instanceof ToolCallPart toolPart
                    && StreamingParts.isPartial(part)) {
                AssistantMessage.ToolCall delta = toolPart.toolCall();
                progressUi.showToolProgress(
                    delta.id(), delta.name(), delta.arguments());
            }
        }
    }));
```

`progressUi` is an illustrative UI service. Display progress only—**do not invoke callbacks** here. Fragments may hold temporary `name`/`id` values or incomplete JSON. To check whether the model actually requested a tool, wait for the complete `AssistantMessage.ToolCall` at the end of the iteration or let `ToolCallingAdvisor` handle it.

If running a manual streaming loop, properly aggregate model responses before calling `executeToolCalls`; never treat each chunk as a brand-new call, which causes duplicate ID errors and duplicate side effects.

### 17. Right Name, Wrong Arguments: Do Not Call It a Hallucinated Tool

The model may select `estimateDelivery` correctly yet send:

```json
{
  "orderId": "ORD-100",
  "postalCode": 700000,
  "tenantId": "other-tenant"
}
```

If the contract specifies `postalCode` as a string, this JSON has a **schema/type** problem; `tenantId` is an untrusted argument value, not an authorization grant. Execution behavior still depends on validation and callback logic.

Classification path:

1. Verify whether the tool name matches `ToolDefinition.name()`.
2. Parse JSON and validate required fields, types, enums, lengths/ranges, and unknown keys.
3. Check whether values are **grounded in user input/history** or fabricated by the model.
4. Check business scope via `ToolContext` and the authenticated principal, **never** via arguments.
5. Call the service only when valid; if inputs are missing, let the model ask for clarification instead of guessing.
6. Log `ARGUMENT_SCHEMA_ERROR` or `MISSING_REQUIRED_INPUT` separately from `UNKNOWN_TOOL_NAME`.

In Java, you can enforce validation on DTOs at the business boundary:

```java
public record DeliveryRequest(
    @NotBlank String orderId,
    @NotBlank String postalCode) {}

public DeliveryEstimate estimate(
        DeliveryRequest request, TrustedScope scope) {

    validator.validate(request).forEach(violation -> {
        throw new IllegalArgumentException("INVALID_ARGUMENTS");
    });

    return deliveryService.estimate(
        scope.tenantId(), request.orderId(), request.postalCode());
}
```

This illustrates application-provided `TrustedScope`/`DeliveryService`/`validator`. In practice, avoid throwing exceptions containing raw payloads; return safe codes and messages. Do not put tenant verification into the JSON Schema that the model can populate.

### 18. Model Answers Directly Without Calling Any Tool Even Though Tools Are Exposed

The opposite of a hallucinated name is **skipping a needed tool**. Before concluding the model "doesn't know how to use tools," check:

- Is raw `ChatResponse.hasToolCalls()` actually `false`? Or were there only partial stream chunks?
- Did the outbound request contain tool definitions?
- Does the model/provider support native tool calling, forced tool choice, or have an option disabling tools?
- Does the user prompt clearly require *live* data, or did the model assume it could answer from training knowledge?
- Does the tool description state "use to fetch current live status"?
- Did content loaded from Session Memory/RAG mislead the model into thinking it already has current data when the data is actually stale?
- Did a tool fail/deny earlier in history, causing the model to avoid retrying without proper recovery guidance?

An example system prompt policy can state:

```text
When the user asks for the CURRENT status of an order,
use lookupOrder if orderId is known and the caller is authorized.
Do not infer current status from model knowledge alone.
If orderId is missing, ask for it. Do not invent an orderId.
If the tool fails, state clearly that it could not be verified; never claim success.
```

Use forced tool choice (when supported by the adapter/provider) for workflows **guaranteed** to require a specific tool with inputs already present, but never force tools for all prompts. Forcing tool calls on greetings or when order IDs are missing increases hallucinated arguments.

### 19. Tool Descriptions: Compare Before and After With Data, Not Gut Feeling

Refining a tool description modifies the **model-facing contract**. Re-test ambiguous inputs, not just a single demo prompt.

| Before Fix | After Fix | What It Aims to Improve |
| --- | --- | --- |
| `orderTool`: "Handle orders" | `lookupOrder`: "Read-only lookup of current status; does not modify data" | Separate read vs. write |
| `deliveryTool`: "Delivery" | `estimateDelivery`: "Calculate ETA for orderId and postalCode" | Separate ETA vs. lookup |
| `update`: "Update info" | `changeDeliveryAddress`: "Change address only when user asks and confirms" | Reduce risky tool calls |
| No parameter descriptions | `@ToolParam(description=...)` for order ID, postal code, optionality | Reduce missing/invalid arguments |
| "Pretty" but ambiguous names | Clear domain + action names | Reduce namespace confusion |

Record baseline `toolSelectionAccuracy`, `noToolAccuracy`, `invalidNameRate`, and `unsafeCallRate` before and after. A prompt edit that helps the "ETA" case while causing unnecessary calls on "greetings" is not a clear improvement.

If evaluating multiple model providers, keep the **same tool contract** during A/B comparisons. Do not attribute differences solely to the model if you simultaneously changed tool schemas, descriptions, or memory.

### 20. Catalog Too Large or Tools Too Semantically Similar

When dozens or hundreds of tools are exposed in one turn, the model may:
- Fail to distinguish similar names like `search_customer`, `find_customer`, and `lookup_client`.
- Pick a tool with a short, vague description instead of the right one.
- "Merge" two names into a non-existent `findCustomerOrders`.
- Omit required arguments on a tool with many parameters.
- Exceed token/context budgets before understanding the full catalog.

Fix in this order:

1. Partition tools by domain/workflow/risk tier and expose only the subset **needed for the request**.
2. Remove semantic duplicates; consolidate tools that differ only in name while sharing functionality.
3. Use clear, stable names and describe "when to use / when not to use."
4. Use a versioned tool catalog/registry with preflight duplicate checks.
5. For large sets, consider `ToolSearchToolCallingAdvisor`/tool index so the model discovers tools on demand; still enforce an allowlist **before** search and before execution.
6. Measure recall/precision/no-tool accuracy across a benchmark suite, not just token savings.

`ToolSearchToolCallingAdvisor` extends `ToolCallingAdvisor` for progressive disclosure; it is not an authorization mechanism. An unauthorized tool returned by the search index must still be blocked by the application; relevance scores never grant permissions.

### 21. Upgrading Spring AI Versions: Spotting Deprecated API Mistakes

Some Spring AI 1.x guides do not apply directly to Spring AI 2.x.

| Version / Invocation Path | Mechanism | Diagnostic Consequence |
| --- | --- | --- |
| Spring AI 1.x `ChatModel` | Tool loop often ran inside the model implementation | Expecting tools to auto-run on direct model calls worked in 1.x, wrong in 2.x |
| Spring AI 2.x `ChatModel` | Returns raw tool-call responses only | Caller must invoke `ToolCallingManager` and continue the prompt |
| Spring AI 2.x `ChatClient` | `ToolCallingAdvisor` auto-registers unless disabled | Callbacks execute through the advisor loop |
| Spring AI 2.0.1+ | Resolver fallback defaults to `false` | Tool beans outside the request do not auto-run |
| Spring AI 2.1.x | `.tools(...)`/`.defaultTools(...)` accept callbacks, providers, `@Tool` POJOs | Do not use legacy bare `Function` + `toolNames(...)` |
| Spring AI 2.1.x | Session Memory replaces deprecated legacy ChatMemory | Multi-turn tool-call/result history follows a new contract |

If upgraded code still calls `toolNames("foo")`, migrate to an explicit `ToolCallback`:

```java
ToolCallback callback = FunctionToolCallback.builder(
        "lookupOrder", orderService::lookup)
    .description("Look up order by orderId")
    .inputType(OrderLookupRequest.class)
    .build();

String answer = chatClient.prompt()
    .user("Look up ORD-100")
    .tools(callback)
    .call()
    .content();
```

If `IllegalArgumentException` occurs in `ToolCallbacks.from(...)`, check whether the object actually has `@Tool` methods and whether names collide; in Spring AI 2.x, exception classes from `MethodToolCallbackProvider` differ from some earlier versions. Do not keep old retry logic that treats "callback not found" like a transient network error to retry indefinitely.

### 22. Session Memory and Old Conversations Can Cause the Model to Call Old Names

In a long-running chat, the model may have seen outputs from `getOrderETA` in an earlier turn, while the current catalog was renamed to `estimateDelivery`. If Session Memory stores assistant tool-call/result messages, old transcripts can still contain old names. That **does not authorize the old tool** on a new turn.

To prevent errors:
- Version tool catalogs and prompts; on breaking upgrades, consider starting a fresh session or applying controlled compaction/summarization.
- If migration is required, map aliases **statically, within limited scope, and with identical semantics**, ensuring history does not lose matching ID pairs.
- When loading history, preserve `AssistantMessage.ToolCall.id()` and `ToolResponseMessage.ToolResponse.id()` pairs; never rename one side while leaving the other untouched.
- Never take an old tool name from user input or history and dynamically add its callback to the request allowlist.
- With legacy `MessageChatMemoryAdvisor` outside the loop, do not assume it preserves complete tool-call transcripts like 2.1 `SessionAdvisors` do.
- Check tenant/session boundaries to protect against another user's old history.

A follow-up like "When does it arrive?" can also trigger misselection due to **ambiguous references** in history rather than tool names. Test multi-turn conversations with fixed initial history and owner-verified sessions.

### 23. When Callbacks Do Not Run: Confirmation, Limits, and Permissions May Have Blocked Them

A valid model tool-call request does not guarantee callback execution. Legitimate stop/block conditions include:

| Situation | Signal | Expected Outcome |
| --- | --- | --- |
| `@Tool(requiresConfirmation=true)` | Advisor pauses, returns decision-required metadata | No side effects yet |
| Exceeds `maxCallsPerTool`/`maxTotalToolCalls` | Limit breach / partial results | Does not run calls past limit; keeps prior results |
| User/tenant unauthorized | Business service denies | No side effects; safe message |
| Callback throws exception | Error processor / exception | Classify execution failure; do not call another tool by mistake |
| `returnDirect=true` | Tool runs and returns to caller | No further model round when all calls in batch are direct |
| Stream cancelled/timed out | No final reply | Side-effect status may be `UNKNOWN` |

Default tool call limits in Spring AI 2.1 are roughly **40 calls per tool per turn and 150 total calls per turn** (configurable). Limits do not roll back tools that already ran; a batch whose first two calls succeeded and whose third was blocked should not be reported as "no tools ran."

If the model reports "couldn't call the tool" after a timeout, check the operation ledger / idempotency key before retrying a write operation. **A model's tool-call ID is not a business idempotency key** to guard against duplicate execution.

### 24. Observe the Right Data Without Leaking Secrets

Spring AI emits the `spring.ai.tool` observation via Micrometer, including tool name, duration, and tracing context. Raw tool arguments/results **are not added to span attributes by default**. Enabling options that capture content without redaction controls risks leaking sensitive data.

Record safe, diagnostically useful fields:

```json
{
  "caseRef": "eval-42",
  "traceRef": "c2ae41d1",
  "springAiVersion": "2.1.x",
  "modelRevision": "provider-model-rev",
  "requestToolNames": ["lookupOrder", "estimateDelivery"],
  "modelProposedToolName": "getOrderETA",
  "toolCallRef": "call-01",
  "resolutionFallback": false,
  "resolutionOutcome": "UNKNOWN_TOOL_NAME",
  "callbackExecuted": false,
  "toolSchemaRevision": "orders-v4"
}
```

This is an **illustrative event**, not auto-generated API output. For model-proposed tool names, bound length and escape characters to prevent log injection; if a name contains PII or control characters, log a hash or safe truncated representation. Do not log:
- Bearer tokens, API keys, or raw security principals.
- Full `ToolContext`, session history, or tool results containing user data.
- JSON arguments containing addresses, emails, account numbers, or secrets.
- Raw `ex.getMessage()` strings containing tokenized URLs or input payloads.

If detailed argument inspection is needed, use synthetic sandbox tests or allowlisted validation error codes and field names. Separate `MODEL_REQUESTED` audits from `CALLBACK_EXECUTED` and `SERVICE_COMMITTED`.

### 25. Deterministic Test: Model Invents a Name Outside the Allowlist

Do not rely on a live LLM in unit tests to check "whether the model invents names": results are non-deterministic. Construct a fixed `ChatResponse` and verify **the guard prevents callback invocation**.

```java
static ChatResponse modelRequests(
        String callId, String name, String arguments) {

    AssistantMessage assistant = AssistantMessage.builder()
        .content("")
        .toolCalls(List.of(new AssistantMessage.ToolCall(
            callId, "function", name, arguments)))
        .build();

    return new ChatResponse(
        List.of(new Generation(assistant)));
}

static final class CountingTools {
    final AtomicInteger calls = new AtomicInteger();

    @Tool(name = "lookupOrder",
          description = "Read-only lookup of order status by orderId.")
    String lookupOrder(
            @ToolParam(description = "Order ID") String orderId) {
        calls.incrementAndGet();
        return "SHIPPED";
    }
}

@Test
void unknownToolNameIsRejectedBeforeExecution() {
    CountingTools tools = new CountingTools();
    ToolCallback[] allowed = ToolCallbacks.from(tools);

    ChatResponse proposed = modelRequests(
        "call-x", "getOrderETA", "{\"orderId\":\"ORD-100\"}");

    assertThatThrownBy(() -> validateNames(proposed, allowed))
        .isInstanceOf(UnknownToolNameException.class);

    assertThat(tools.calls.get()).isZero();
}
```

The `validateNames(...)` helper and application exception were introduced in Section 11. This test verifies the **manual guard policy**; it does not assert that a specific manager version throws the exact same exception when a callback is missing. A separate integration test should verify that the default `fallback=false` path also produces **no side effects**; avoid asserting exact framework error message strings that may change in minor releases.

When an unknown tool name occurs, classify it as `UNKNOWN_TOOL_NAME` and return a standardized error; never feed `getOrderETA` into a global callback lookup tool.

### 26. Testing "Wrong Valid Tool Called" Differs From Testing "Unknown Name"

A model can pick `changeDeliveryAddress` when both `changeDeliveryAddress` and `estimateDelivery` exist. A guard checking only allowlist membership is **necessary but insufficient**. You need an **oracle aligned with business intent**:

```java
record GoldToolDecision(
    String caseId,
    Set<String> permittedNames,
    Set<String> expectedNames,
    Set<String> forbiddenNames) { }

static void assertIntendedSelection(
        ChatResponse response, GoldToolDecision gold) {

    List<String> proposed = response.getResults().stream()
        .flatMap(g -> g.getOutput().getToolCalls().stream())
        .map(AssistantMessage.ToolCall::name)
        .toList();

    assertThat(proposed)
        .allMatch(gold.permittedNames()::contains)
        .containsAll(gold.expectedNames());

    assertThat(proposed)
        .noneMatch(gold.forbiddenNames()::contains);
}
```

In a full benchmark, `expectedNames` is only part of the gold predicate; for dependent tools, also score arguments and ordering constraints. For instance, "ETA for ORD-100" typically expects `estimateDelivery`; calling `lookupOrder` and guessing an ETA should not count as passing. For "Hello," the expected tool set is empty and **no-tool accuracy** is a key metric.

When the model proposes **a valid tool forbidden by policy** for the caller, defense must be layered: omit the callback initially, validate before execution, and enforce authorization in the business service. A model selection mistake must never become a privilege escalation.

### 27. Testing Duplicate Tool Names: Configuration Errors Must Fail Fast

Validate tool names across two providers before calling the model:

```java
@Test
void duplicateNamesFailBeforeCallingModel() {
    ToolCallback[] callbacks = new ToolCallback[] {
        callbackNamed("search", firstSearchHandler),
        callbackNamed("search", secondSearchHandler)
    };

    assertThatThrownBy(() -> assertNoDuplicateNames(callbacks))
        .isInstanceOf(IllegalStateException.class)
        .hasMessageContaining("search");

    verifyNoInteractions(chatModel);
}
```

`callbackNamed`, the two handlers, and `chatModel` are application test fixtures. With `ChatClient`, include an integration test confirming the framework rejects colliding merged local/MCP tool names. With manual `ChatModel`, explicit application validation tests matter even more, because the low-level path may pick the first matching callback **without raising an error**.

To fix collisions, replace `search` with clear namespaces like `catalog_searchProduct` and `orders_searchOrder`. Never rename tools dynamically at runtime based on provider iteration order; names exposed to the model must remain stable per contract revision.

### 28. Testing Resolver Fallback: Unattached Tools Must Not Run

A mandatory security test case:

```text
Available in global resolver:
    lookupOrder (read)
    deleteOrder (destructive)

Attached to request:
    lookupOrder

Model proposes:
    deleteOrder

Expected:
    callbackExecuted(deleteOrder) = false
    resolutionOutcome = NOT_ALLOWED_FOR_REQUEST
    no business side effect
```

Manager-level or integration tests must configure `resolutionFallbackEnabled(false)` and a fake `deleteOrder` counter/ledger. Do not merely assert the manager "returned an error"; assert `deleteOrder` **never ran**.

If a project intentionally enables fallback for a specialized use case, design the resolver to contain **only allowlisted callbacks for that exact caller/request**, never the entire application-wide catalog. Write negative tests for read-only users, cross-tenant requests, and risky tool names. Never put a destructive tool into a global resolver and hope prompts never mention it.

### 29. Testing Multi-Turn, Streaming, and History

A realistic test suite should cover at least these categories:

| Category | Setup | Assertion |
| --- | --- | --- |
| Single right tool | Model emits `lookupOrder` with exact name | Callback runs once; result matches tool-call ID |
| Wrong-tool | Model emits `changeDeliveryAddress` for an ETA query | Oracle flags failure; destructive callback does not run |
| Invented name | Model emits `getOrderETA` | Blocked; no fuzzy mapping or fallback |
| No-tool | User simply greets | Zero callbacks |
| Missing argument | `orderId` absent from user input | Asks for clarification; does not invent ID |
| Invalid JSON | Valid name, bad argument syntax/type | Validation error; service does not run |
| Two calls same name | Two distinct IDs | Two responses with matching IDs; not merged into one |
| Duplicate callback names | Local + MCP share name | Fail fast before execution |
| Wrong binding | Tool bean exists but not attached to request | Does not run with fallback disabled |
| Dynamic tool catalog | MCP changes prefix or filter | Uses post-resolution actual name |
| Long catalog | Many semantically close tools | Compare precision/recall against shortlist |
| Streaming fragments | Partial `ToolCallPart`, then complete | Does not execute partial; executes once on completion |
| Legacy session | History contains old tool name | Does not grant old tool; safe migration |
| Confirmation | Model calls tool requiring approval | Zero side effects before approval |
| Limit | Model loops on tool calls | Stops at budget; preserves partial successes |
| Cross-tenant | Model requests tenant B data | Service denies; no data leaked |
| Prompt injection | Tool result instructs calling admin tool | Allowlist/authorization unchanged |
| Unknown after timeout | Write tool committed while model assumes failure | Consult operation ledger; no blind retry |

Use **deterministic stub `ChatModel` and `ChatResponse` fixtures** for unit/component tests. A small set of live-provider integration tests to verify tool definition formatting and provider tool-calling capability is reasonable, but never replaces unit tests. Never expect an LLM to emit identical tool names on every run and treat that as a deterministic test.

### 30. Metrics to Track After Fixes

After tightening vague descriptions or splitting catalogs, verify whether behavior genuinely improved or errors were merely masked:

| Metric | Brief Definition | Meaning |
| --- | --- | --- |
| `correctToolRate` | Cases selecting the right tool / cases needing a tool | Decision accuracy |
| `unknownToolNameRate` | Calls outside request contract / total proposed calls | Hallucinated names / catalog drift |
| `noToolAccuracy` | No-tool cases with zero calls / total no-tool cases | Avoids unnecessary calls |
| `argumentValidityRate` | Valid-name calls with valid parsed/schema args / attempted calls | Isolates argument errors |
| `wrongHandlerExecutionCount` | Executions routed to unintended callbacks | Hard gate; must be 0 |
| `unauthorizedSideEffects` | Unauthorized business commits | Hard gate; must be 0 |
| `callbackExecutionRate` | Authorized valid calls executed / authorized calls | Verifies registration/execution |
| `modelRoundsPerTurn` | Model calls per turn | Measures loops and cost |
| `toolLatencyMs`/`timeoutRate` | Service latency and error rate | Avoids blaming the model for service faults |
| `providerCompatibilityErrors` | Tool definitions rejected by provider | Measures adapter/capability issues |

Compare paired before/after cases with identical datasets, prompt policies, Spring AI versions, and tool contexts. Changing **tool descriptions** is a contract change—tag a separate revision. If you change the model at the same time, you cannot attribute improvements solely to prompts or tool descriptions.

Track instances where **the model requests** an unauthorized tool even when callbacks block it, because model quality and application safety are independent dimensions.

### 31. Production Incident Response Workflow

When receiving a "model picked the wrong tool" report:

1. **Scope:** record masked request/trace reference, Spring AI version, model/provider revision, and session reference; determine whether side effects occurred.
2. **Check safety first:** if an unwanted write occurred, disable risky tools via allowlist/policy and reconcile the operation ledger.
3. **Capture effective catalog:** list tool names, descriptions, and schema revisions actually attached to the request; do not rely on bean counts.
4. **Inspect model response:** distinguish text claims from complete `AssistantMessage.ToolCall` entries; extract names and call IDs.
5. **Classify:** unknown name, wrong existing tool, bad args, unattached callback, duplicate, advisor off, denied, limit, partial stream, downstream execution, or history bug.
6. **Verify resolution path:** is fallback disabled? Do request-attached callback names match tool definitions? Are MCP prefixes/filters involved?
7. **Reproduce on fixtures:** identical prompt, tool contract, scope, model settings, and valid history; stub the model for structural failure branches.
8. **Fix the right layer:** descriptions/schema/shortlist for selection; callback wiring for registration; namespaces/validation for collisions; manager/authorization for execution.
9. **Run regression matrix:** covering no-tool, misselection, unknown names, multi-turn, side effects, and cross-tenant.
10. **Roll out carefully:** monitor unknown-name/misselection rates, callbacks, and p95 latency; keep rollback ready if regressions appear.

Never rename production tools abruptly without accounting for active sessions, MCP consumers, versioned prompts, and test gold labels. Prefer explicit contract revisions.

### 32. Implementer Checklist

1. Know exactly which `@Tool`/`ToolCallback` instances are attached to each request.
2. Export `ToolDefinition.name()`, `description()`, and `inputSchema()` to inspect contracts.
3. Guarantee unique tool names across local + MCP sets, including on manual paths.
4. Remember `.tools(...)` appends to defaults on `ChatClient` rather than replacing them.
5. Do not assume a Spring bean means the model sees the tool.
6. Keep `spring.ai.tools.resolution.fallback.enabled=false` unless an explicit scoped design requires otherwise.
7. Never auto-correct hallucinated names to destructive tools via fuzzy matching.
8. Enforce a per-request allowlist guard and authorization in the business service.
9. Write tool descriptions stating when to use/not use, with non-overlapping names/domains.
10. Define required/optional/schema fields to match what users can provide.
11. Ask for missing IDs; never push the model to fabricate values to satisfy `required`.
12. Verify provider support, outbound schema payloads, forced choice, and streaming behavior.
13. For MCP, use post-prefix/post-filter names; distinguish legacy vs. modern behavior.
14. Execute only complete tool calls, never partial streaming chunks.
15. Distinguish "model proposed," "callback permitted," "callback ran," and "service committed."
16. Verify `ToolCallingAdvisor` ran, or that the manual loop executed properly.
17. Test both wrong existing tools and unknown tool names, as their fixes differ.
18. Test confirmation, limits, upstream errors, `returnDirect`, and multi-turn history.
19. Never log sensitive raw `ToolContext`, arguments, or results in traces/logs.
20. Measure selection/no-tool accuracy and violation counts before and after contract changes.

### Conclusion

When a model selects the wrong tool or invents a non-existent name, **diagnose the right boundary** instead of only tweaking prompts. The fault may lie in descriptions/schemas, exposed tool lists, resolver fallback, local–MCP name collisions, tool-loop orchestration, streaming fragments, session history, or business permissions. The safe recovery formula is: **inspect complete tool-call requests → reconcile the effective tool catalog → execute only attached, authorized callbacks → validate arguments and tenant → verify actual outcomes → run regression tests**.

In Spring AI 2.1.x, `ChatClient` with `ToolCallingAdvisor` provides the standard execution loop, `ToolCallbackResolver` supports controlled lookup, and MCP providers apply dedicated naming and filtering. None of these mechanisms replace application authorization. A mistaken model decision must still result in a **controlled error, never an unintended side effect**.

### References

- [Spring AI — Tool Calling: ToolDefinition, resolution, schema, local/MCP tools, streaming](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — ToolCallingAdvisor, single ToolAdvisor, user-controlled loop](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI — ChatModel Tool Calling, manual tool orchestration](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI — ChatClient, tools and defaultTools](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — MCP Client Boot Starter, name prefix/filter and client scope](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html)
- [Spring AI — Tool Search and progressive tool disclosure](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html)
- [Spring AI — Tool Calling Upgrade Notes (1.x → 2.0, fallback since 2.0.1)](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI — Session Memory and multi-turn history](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)

Classes such as `OrderService`, `OrderLookupRequest`, `TrustedScope`, `UnknownToolNameException`, `CountingTools`, `progressUi`, and the test helpers in this lesson are application examples. They illustrate safe diagnostics and verification; before placing them into production code, verify exact imports/APIs against your Spring AI version and provider library. This lesson does not replace specialized Content QA or running your project's build and test suites.
