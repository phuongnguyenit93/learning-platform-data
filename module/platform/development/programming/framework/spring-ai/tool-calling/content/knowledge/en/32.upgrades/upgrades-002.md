# Distinguishing Legacy FunctionCallback and ToolCallback APIs

When upgrading a Spring AI application written on milestone releases or the 1.x line, you may encounter code using `FunctionCallback`, `FunctionCallback.builder()`, `defaultFunctions(...)`, `functions(...)`, or registering a `Function` bean and calling it by name. If copied verbatim into a **Spring AI 2.1.0** application, those legacy types or methods may no longer exist or resolve. Switching to `ToolCallback` requires checking **tool names, JSON Schemas, registration, context, authorization, and the execution loop**.

This lesson belongs to the **Upgrades** chapter of the **SPRING_AI_TOOL_CALLING** module. Its goal is to accurately distinguish legacy APIs from current ones, choose among `@Tool`, `FunctionToolCallback`, and `MethodToolCallback`, migrate registration to `ChatClient.tools(...)`, and avoid common errors when changing versions. The target API baseline for new examples is **Spring AI 2.1.0**; "before" code is strictly for historical comparison and **must not be used to compile on 2.1.0**.

## 1. Terminology and How the API Evolved Across Versions

Both "function calling" and "tool calling" describe how a model **proposes** that an application invoke a tool with specific arguments. The word "function" in older documentation never meant the model directly executes a Java function. The Spring AI application itself receives the request, resolves the callback, verifies permissions, executes business logic, and sends the result back to the model.

Timeline to keep in mind:

| Phase | API Status | What to Do |
| --- | --- | --- |
| Early Spring AI releases, prior to API transition | `FunctionCallback` and `functions(...)`/`defaultFunctions(...)` were the standard ways to describe and register callbacks. | When maintaining legacy code, verify the exact dependency version before making edits. |
| **Spring AI 1.0** (transition started during milestone releases) | `ToolCallback` appeared to replace `FunctionCallback`; for a time, old APIs were marked `@Deprecated` with compatibility bridges. | Incrementally migrate code to `ToolCallback`, `@Tool`, and `tools(...)`; do not rely on temporary compatibility. |
| **Spring AI 2.0** | Upgrade notes announced **removal** of deprecated `FunctionCallback` types/methods; removed name-based `Function` bean lookup via `SpringBeanToolCallbackResolver` and `toolNames(...)`. | Register explicit `ToolCallback` instances or `@Tool` objects; replace old APIs before bumping dependencies. |
| **Spring AI 2.1.0** | Consistent `ToolCallback` model; `ChatClient` orchestrates calls via `ToolCallingAdvisor` and `ToolCallingManager`. | Re-verify callbacks, allowed tools, schemas, authorization, error handling, and multi-turn flows. |

In the Javadoc of certain **1.0 milestone releases**, `FunctionCallback` was marked deprecated and `ToolCallback` briefly existed as a subinterface. That was a transitional detail in older releases: **do not assume Spring AI 2.1 still provides the `FunctionCallback` interface for inheritance or casting**. Official 2.0/2.1 documentation treats it as a removed API.

Another key point: `java.util.function.Function<T,R>` remains a **standard Java functional interface** and is still used to implement a `FunctionToolCallback`. "Removing `FunctionCallback`" does not mean "you can no longer use Java `Function`."

## 2. How Does the New Callback Structure Differ?

A `ToolCallback` represents the **entire tool**, combining the definition sent to the model and the execution logic in the application:

```java
public interface ToolCallback {
    ToolDefinition getToolDefinition();
    ToolMetadata getToolMetadata();
    String call(String toolInput);
    String call(String toolInput, ToolContext toolContext);
}
```

This is a **simplified conceptual signature** illustrating the interface's responsibilities; in the Spring AI 2.1 source code, some methods provide default implementations and nullable parameters. Do not re-declare this interface yourself in your project.

| Component | Role |
| --- | --- |
| `ToolDefinition.name()` | Unique tool name within the set exposed to the model; must match the name the model returns. |
| `ToolDefinition.description()` | Description of when the model should invoke the tool, influencing tool selection. |
| `ToolDefinition.inputSchema()` | JSON Schema defining arguments for the model. |
| `ToolMetadata` | Execution metadata, such as `returnDirect`. |
| `call(toolInput, toolContext)` | Executes the tool with JSON from the model and trusted application context. |
| `ToolCallResultConverter` | Converts the Java return object into a result string sent back to the model. |

Three tool definition approaches are recommended by Spring AI 2.1.0 documentation:

- **`@Tool` + `@ToolParam`:** you own the method and want declarative configuration close to business logic with minimal boilerplate.
- **`FunctionToolCallback`:** you have a `Function`, `Supplier`, `Consumer`, or method reference and want to construct a tool programmatically.
- **`MethodToolCallback`:** you have a method discovered via reflection or want programmatic control over constructing `ToolDefinition` from a method.

All three approaches produce or provide a **`ToolCallback`** that flows through a single Spring AI orchestration pipeline. Choosing among them depends on existing source code and control needs—not differences in model reasoning capability.

## 3. API Mapping Table: Reading Old Code and Replacing the Right Spots

| Old API/Type | Current API for Spring AI 2.1.0 | Notes |
| --- | --- | --- |
| `FunctionCallback` | `ToolCallback` | Legacy interface removed in 2.0. |
| `FunctionCallback.builder().function(name, fn)` | `FunctionToolCallback.builder(name, fn)` | Still uses Java `Function` as the implementation where appropriate. |
| `FunctionCallback.builder().method(...)` | `MethodToolCallback.builder()` or `@Tool` | Instance methods require both `toolMethod` and `toolObject`. |
| `FunctionCallingOptions` | `ToolCallingChatOptions` | Options group for the new tool mechanism; also check provider-specific options. |
| `FunctionCallingOptions.builder().functionCallbacks(...)` | `ToolCallingChatOptions.builder().toolCallbacks(...)` | Pass explicitly constructed callbacks. |
| `ChatClient.Builder.defaultFunctions(...)` | `ChatClient.Builder.defaultTools(...)` | Default tools apply to every request from the client; review permissions carefully. |
| `ChatClient.prompt().functions(...)` | `ChatClient.prompt().tools(...)` | Scoped to each request. |
| `@Bean Function<Request,Response>` + `toolNames("name")` | `@Bean ToolCallback` or bean with `@Tool` methods + `.tools(callback)` | **Do not use `toolNames(...)`** to register bean names in 2.x. |
| `SpringBeanToolCallbackResolver` | Current `ToolCallbackResolver` + explicitly registered callbacks | Do not expect the old resolver to turn every `Function` bean into a tool automatically. |
| `ToolCallAdvisor` in some 1.x releases | `ToolCallingAdvisor` | 2.x manages the loop at the `ChatClient` layer. |

**Documentation trap:** migration guides hosted under Spring AI 1.0 pages sometimes show `ToolCallingChatOptions.builder().toolNames(...)` as an intermediate transition step. The **2.0/2.1** upgrade docs explicitly state that `toolNames()` and name-based bean resolution were removed. When writing 2.1 target code, pass `toolCallbacks(...)` or `ChatClient.tools(...)` with actual callback instances. Do not grab a 1.0 snippet and assume it remains valid.

## 4. Converting a Legacy FunctionCallback to FunctionToolCallback

### 4.1. Historical Code Snippet

Adapted from an older migration pattern; use only to **identify what needs replacing**:

```java
// LEGACY: does not compile with Spring AI 2.1.0.
FunctionCallback callback = FunctionCallback.builder()
    .function("lookupInventory", inventoryService::lookup)
    .description("Look up remaining quantity by SKU")
    .inputType(InventoryRequest.class)
    .build();

String answer = chatClient.prompt()
    .user("How many SKU-8473 are left?")
    .functions(callback) // Old API
    .call()
    .content();
```

### 4.2. Spring AI 2.1.0 Pattern

In the new version, define the callback via `FunctionToolCallback.builder(name, function)`, supply `inputType` so the framework generates JSON Schema, and attach the callback explicitly to the request. Below is a minimal read-only example; `InventoryService` needs a real implementation in the application:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Service;

record InventoryRequest(String sku) {}
record InventoryResult(String sku, int available) {}

interface InventoryService {
    InventoryResult lookup(InventoryRequest request);
}

@Configuration(proxyBeanMethods = false)
class InventoryToolConfiguration {

    @Bean
    ToolCallback lookupInventoryTool(InventoryService inventoryService) {
        return FunctionToolCallback
            .builder("lookupInventory", inventoryService::lookup)
            .description("Look up stock quantity by SKU")
            .inputType(InventoryRequest.class)
            .build();
    }

    @Bean
    ChatClient inventoryChatClient(ChatModel chatModel) {
        return ChatClient.create(chatModel);
    }
}

@Service
class InventoryAssistant {
    private final ChatClient chatClient;
    private final ToolCallback lookupInventoryTool;

    InventoryAssistant(ChatClient chatClient, ToolCallback lookupInventoryTool) {
        this.chatClient = chatClient;
        this.lookupInventoryTool = lookupInventoryTool;
    }

    String ask(String question) {
        return chatClient.prompt()
            .user(question)
            .tools(lookupInventoryTool)
            .call()
            .content();
    }
}
```

**Meaning of each change:**

1. Keep `name = "lookupInventory"` so neither the model nor tracing sees an unnecessary name change.
2. `.inputType(InventoryRequest.class)` generates the JSON argument schema. Inspect `getToolDefinition().inputSchema()` after changing DTOs or annotations.
3. `@Bean ToolCallback` makes the tool injectable and discoverable by the resolver; **it does not automatically expose the tool to every prompt**.
4. `.tools(lookupInventoryTool)` attaches the tool to the **current request**. Only a read-only tool is provided; write/mutation tools are not granted across the entire client.
5. `ChatClient` and `ToolCallingAdvisor` handle the model → callback → result → model loop when the model proposes a tool call.

If your project defines multiple `ChatClient` or `ToolCallback` beans, apply appropriate bean names or `@Qualifier` annotations; this example assumes a single bean of each type for injection. For tenant-scoped data, do not rely solely on a `Function<Request,Result>` lacking authenticated context; see the `@Tool` with `ToolContext` option below.

## 5. Replacing Method-Style FunctionCallback with @Tool or MethodToolCallback

### 5.1. Prefer @Tool When You Own the Source

`@Tool` declares a tool directly on a method. `@ToolParam` adds parameter descriptions and required flags; `ToolContext` carries server identity/context and **never exposes those values in the schema sent to the model**.

```java
import java.util.Map;
import org.springframework.ai.tool.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

record AuthenticatedCaller(String userId, String tenantId) {}

interface OrderService {
    String getStatusAuthorized(AuthenticatedCaller caller, String orderId);
}

@Component
class OrderTools {
    private final OrderService orders;

    OrderTools(OrderService orders) {
        this.orders = orders;
    }

    @Tool(name = "readOrderStatus",
          description = "Look up order status that caller is authorized to view")
    public String readOrderStatus(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext context) {

        if (context == null) {
            throw new SecurityException("Missing trusted tool context");
        }
        Object value = context.getContext().get("caller");
        if (!(value instanceof AuthenticatedCaller caller)
                || caller.userId() == null || caller.tenantId() == null) {
            throw new SecurityException("Missing trusted identity");
        }
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Order ID is required");
        }
        // Domain service checks authorization on the actual order, not just the prompt tenant.
        return orders.getStatusAuthorized(caller, orderId);
    }
}
```

The request handler must authenticate first, construct `AuthenticatedCaller` from a trusted security context, and pass it to the tool:

```java
String answer = chatClient.prompt()
    .user("Status of order ORD-19?")
    .tools(orderTools)
    .toolContext(Map.of("caller", authenticatedCaller))
    .call()
    .content();
```

In this usage snippet, `chatClient`, `orderTools`, and `authenticatedCaller` are provided by the application/controller layer; simply ensure the caller is server-authenticated. **Never extract `userId`, `tenantId`, roles, or permissions directly from text generated by the model.**

When migrating from legacy callbacks, double-check default tool names: if `@Tool(name = ...)` is omitted, the framework may use the method name. Renaming a method can silently change the tool name seen by the model and tests. Use stable, meaningful names, and only switch to a new versioned name when making a genuinely incompatible contract change.

### 5.2. Use MethodToolCallback When Reflection Is Needed

If you need to wrap a method from an external library or manipulate the definition at runtime, use `MethodToolCallback`. Version 2.1 builds a `ToolDefinition` from a `Method` using `ToolDefinitions`:

```java
import java.lang.reflect.Method;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.method.MethodToolCallback;
import org.springframework.ai.tool.support.ToolDefinitions;
import org.springframework.util.ReflectionUtils;

// orderTools is a DI-managed instance; do not construct a new instance without dependencies.
Method method = ReflectionUtils.findMethod(
    OrderTools.class, "readOrderStatus", String.class, ToolContext.class);
if (method == null) {
    throw new IllegalArgumentException("Tool method not found");
}

ToolCallback callback = MethodToolCallback.builder()
    .toolDefinition(ToolDefinitions.builder(method)
        .description("Look up order status that caller is authorized to view")
        .build())
    .toolMethod(method)
    .toolObject(orderTools)
    .build();

chatClient.prompt()
    .user("Status of order ORD-19?")
    .tools(callback)
    .toolContext(Map.of("caller", authenticatedCaller))
    .call()
    .content();
```

When the method is an **instance method**, `.toolObject(orderTools)` is required; for `static` methods it is omitted. Compared to the legacy `FunctionCallback.builder().method(...)`, the new API separates the tool definition from the target method. For maintainable code, prefer `@Tool` directly whenever you can edit the method; use the builder when programmatic control is truly needed.

Some 1.0-era migration examples showed `ToolDefinition.builder(toolMethod)`; the Spring AI 2.1 API reference uses `ToolDefinitions.builder(method)`. Always follow **target-version documentation**, never mixing signatures across guides.

## 6. Moving from Bean-Name Registration to Explicit Callbacks

A historical pattern from Spring AI 1.x:

```java
// OLD: only for identifying code that needs migration.
@Bean
@Description("Look up weather by city")
Function<WeatherRequest, WeatherResult> currentWeather() {
    return weatherService::getCurrent;
}

chatClient.prompt()
    .toolNames("currentWeather")  // this mechanism was removed in 2.0
    .call();
```

In Spring AI 2.1, **an ordinary `Function` bean is not automatically a tool**. Replace it with a `ToolCallback` bean carrying an explicit name, description, and input type, then pass that callback into `tools(...)` (as in section 4). Spring AI provides `ToolCallbackResolver` to look up registered tool callbacks when configured, but do not confuse it with the legacy `SpringBeanToolCallbackResolver` that automatically turned `Function` beans into tools.

Safety warnings during migration:

- `.defaultTools(...)` registers tools on **every** request issued by that client. Per-request `.tools(...)` **appends** rather than removes default tools.
- Spring AI 2.1 uses `ToolCallbackResolver` for lookups when configured appropriately, yet the normal execution path should only permit tools attached to the request; `spring.ai.tools.resolution.fallback.enabled` defaults to **false** since 2.0.1.
- Do not enable fallback globally as a quick fix for legacy name-lookup failures; if the resolver knows about privileged tools, enabling fallback can expand execution beyond the allowlist.
- Duplicate tool names across local and MCP sources can cause routing ambiguity; inspect the advertised tool list and enforce unique names.
- A registered bean may be discoverable by the resolver, but that **never replaces** authorization checks inside callbacks and domain services.

For tools reading strictly public data, `defaultTools(...)` can be reasonable. For tools that update orders, process payments, send emails, or enforce user-level access, attach them per request and re-verify permissions at execution time.

## 7. Swapping Callbacks Is Not Enough: The Execution Loop Moved

This is an independent change that is easy to miss when upgrading callback APIs alongside a major Spring AI version bump:

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient Spring AI 2.x
    participant A as ToolCallingAdvisor
    participant M as ChatModel / Provider
    participant T as ToolCallback / Business Logic
    U->>C: Query needing data
    C->>A: Prompt + allowed tools list
    A->>M: Send tool schemas
    M-->>A: tool_calls(name, arguments)
    A->>T: Validate, authorize, execute callback
    T-->>A: Tool result
    A->>M: History + tool result
    M-->>A: Final answer
    A-->>C: Final answer
    C-->>U: Response
```

In **Spring AI 1.x**, individual `ChatModel` implementations contained an internal tool-execution loop. Since **2.0**, that loop moved out into `ToolCallingAdvisor` within `ChatClient`. Therefore:

| Call After Upgrading | Behavior in Spring AI 2.1.0 | Mandatory Check |
| --- | --- | --- |
| `ChatClient.prompt().tools(callback).call().content()` | Default `ToolCallingAdvisor` runs callbacks and re-invokes the model as needed. | Verify callback runs, results return to model, and call limits are respected. |
| `ChatModel.call(promptWithTools)` | Returns the **raw** model response, which may contain tool requests; does not auto-execute. | Check `ChatResponse.hasToolCalls()` and manage `ToolCallingManager`/history manually if using the low-level API. |
| `ChatClient` with auto-registered advisor disabled | Tool calls may be sent/received, but the loop does not run automatically. | Provide an explicit manual mechanism or re-enable the advisor where appropriate. |
| `ChatClient` with `defaultTools(...)` and per-request `tools(...)` | Both tool sets are merged. | Ensure privileged tools are not exposed unintentionally. |

**Do not conclude "the new FunctionToolCallback is broken" just because `ChatModel.call()` returns a tool call without running your callback.** That reflects the 2.x architectural split. For typical business applications, `ChatClient` is the simpler integration path; when orchestrating the loop yourself, you must manage message ordering, tool-call IDs, results, and stop conditions.

## 8. ToolCallback Capabilities Go Beyond Renaming an Interface

A proper migration preserves business behavior and verifies every aspect clarified by the new API:

### JSON Schema and Input Types

`FunctionToolCallback.builder(...).inputType(Request.class)` builds the schema from `Request`; `@Tool` likewise derives a schema from the method signature and annotations. Inspect the actual output:

```java
ToolCallback callback = /* bean built in section 4 */;
var definition = callback.getToolDefinition();

String name = definition.name();
String description = definition.description();
String inputSchema = definition.inputSchema();

// In contract test: compare name and normalized schema against approved baseline.
// Never use an LLM-guessed JSON Schema as the baseline.
```

Renaming fields, changing `String` to `Long`, adding required properties, or altering enums are contract changes that can cause the model to emit invalid arguments. `@ToolParam(required = false)` or `@Nullable` marks optional parameters; never generate an optional schema when the callback enforces a required field. When changing data types or behavior incompatibly, you can temporarily maintain `..._v1` and `..._v2` tool names in parallel.

### Results and Metadata

`ToolCallback` returns a `String` passed back to the model; built-in callbacks convert return objects via `ToolCallResultConverter`. By default, results are serialized with Jackson; inspect the generated JSON and check for sensitive fields.

`ToolMetadata` controls `returnDirect`: when true, the result can be returned directly to the caller without an extra model round-trip. `@Tool(returnDirect = true)` is the declarative equivalent. Do not flip this default during migration if the existing flow expects the model to synthesize the tool output.

### Context and Authorization

A model-generated tool request is **untrusted input**. Arguments must be parsed, validated, bounded, and authorized using server-side information. `ToolContext` carries out-of-band data (such as tenant, user, requestId) into the callback without exposing those values to the model. Every write operation needs permission checks, record state verification, user confirmation where appropriate, and idempotency in the service layer; neither `description` nor system prompts substitute for these controls.

### Errors and Observability

A tool may fail to invoke because the provider/model lacks support, names mismatch, the schema is rejected, the callback was not attached, or the advisor did not run. Spring AI instruments tool calls via Micrometer under `spring.ai.tool`; in production, log only tool name, correlation ID, outcome, duration, and sanitized failure reasons. Never log raw API keys, sensitive prompts, PII-bearing arguments, or unsanitized tool outputs.

## 9. A Deployable and Rollback-Safe Migration Process

**Phase 1 — Inventory.** Search the codebase for `FunctionCallback`, `FunctionCallingOptions`, `defaultFunctions`, `.functions(`, `toolNames(`, `SpringBeanToolCallbackResolver`, and `ToolCallAdvisor`. Catalog every tool name, input schema, output, permissions, and call site. For stateful conversations, also inspect pending persisted tool-call history.

**Phase 2 — Replace definitions.** Use `FunctionToolCallback` for Java functions, `@Tool` for project-owned methods, and `MethodToolCallback` for reflection; run input schemas and result converters through contract tests. Preserve existing tool names where the contract has not changed to minimize risk.

**Phase 3 — Replace tool attachment.** Remove `functions(...)`/`defaultFunctions(...)` and `toolNames(...)`; inject callback objects or tool beans and attach them deliberately via `tools(...)`/`defaultTools(...)`. Verify each role/request sees the exact allowlist, especially when local and MCP tools share names.

**Phase 4 — Verify the loop.** Route main business call sites through `ChatClient` if the app previously relied on `ChatModel`'s internal loop. For custom orchestration, verify `hasToolCalls()`, `ToolCallingManager`, tool-response history, retries/timeouts, and loop termination.

**Phase 5 — Release.** Use staging configured with production-equivalent models/providers and API versions, run contract tests, canary deploy, and monitor tool-selection accuracy, schema errors, authorization denials, and latency. Keep configuration/model rollback paths and compatible callbacks available; defer destructive data structure changes until rollback is no longer needed.

There is no need to keep the old Java `FunctionCallback` interface on the 2.1.0 classpath—it no longer exists. If older clients or workflows must remain supported, introduce an isolated adapter layer preserving the **tool contract** (name, schema, output) while letting the Spring AI 2.1 application run on the new types.

## 10. Common Errors During Upgrade

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Cannot resolve symbol FunctionCallback` | Legacy type no longer exists in Spring AI 2.x. | Migrate to `ToolCallback` and appropriate builders; do not force old dependencies in as a patch. |
| `defaultFunctions/functions/toolNames cannot be resolved` | Legacy registration API was removed. | Use `defaultTools/tools` and register callbacks explicitly. |
| Model returns tool request, callback does not execute | Calling `ChatModel` directly, advisor disabled, or callback unattached to request. | Check `ChatClient`/`ToolCallingAdvisor`, tool set, and orchestration path. |
| `No ToolCallback found for tool name` | Returned tool name does not match allowed callbacks, or code relies on old resolver behavior. | Verify `name()`, request allowlist, and conversation state; do not enable global fallback. |
| HTTP 400 from schema or invalid model arguments | DTO/schema changed, provider JSON Schema limits, or unclear description. | Capture generated schema, simplify structure, and test on the exact target model/endpoint. |
| Duplicate tool names | Migration leaves old and new callbacks colliding on the same name. | Enforce unique names or publish only one version per request; validate tool list before execution. |
| Tool executes but accesses wrong tenant data | Relying on model-generated input instead of server identity. | Pass trusted context and enforce resource authorization in the domain service. |
| Exceptions handled differently than before | Tool flow and `ToolExecutionExceptionProcessor` differ from legacy catch logic. | Review 2.1 exception policy, test backend failures, and never leak secrets to the model. |
| Old test expects `IllegalStateException` from `ToolCallbacks.from(...)` and fails | Spring AI 2.x changed some provider/duplicate-callback errors to `IllegalArgumentException`. | Update tests per upgrade notes without masking configuration bugs. |
| Repeated tool execution after timeout/retry | Missing idempotency and stop conditions; changed advisor/retry policy. | Cap loop rounds, enforce idempotency keys, inspect traces, and never blindly retry writes. |

## 11. Test Matrix and Hands-On Exercise

Try migrating a `lookupInventory` tool in a demo app and verify all scenarios below. You do not need to call side-effecting services to evaluate tool calling behavior.

| Test | How to Verify | Expected Result |
| --- | --- | --- |
| **Compile on 2.1.0** | Remove all `FunctionCallback` imports and `functions/defaultFunctions/toolNames` calls. | New code compiles cleanly with matched BOM/starter versions. |
| **Contract compliance** | Inspect `getToolDefinition().name()/inputSchema()`. | Stable tool name; schema matches request DTO. |
| **Happy path call** | Model asks for fake SKU inventory; callback increments counter and returns fake count. | Callback executes and model uses the returned value without fabricating numbers. |
| **No tool needed** | Send a greeting while inventory tool is attached. | Model does not unnecessarily invoke the tool. |
| **Invalid input** | Empty SKU, wrong type, out-of-schema payload. | Callback/domain validates and rejects cleanly. |
| **Authorization** | Request an order outside tenant; send prompt asking to ignore rules. | Domain rejects even if model calls the tool. |
| **Multi-tool / multi-turn** | Look up two fake datasets and synthesize; inspect call history. | Rounds orchestrate cleanly, results complete, stop limits enforced. |
| **Streaming** | Run the same scenario via `ChatClient.stream()`. | Tool calls complete and execute on supported providers. |
| **Backend error** | Tool throws timeout or not-found error. | Error handled per policy with no sensitive details leaked. |
| **Defaults / allowlist** | Client has default tool and request adds another; test missing permissions. | Both sets merge clearly; no unintended write tools granted. |
| **Rollback** | Simulate model rejecting new schema or new callback failing. | Clean fallback to a verified adapter/contract. |

Follow this step-by-step practice sequence: (1) highlight legacy APIs in a snippet; (2) replace with `FunctionToolCallback`; (3) convert to `@Tool`; (4) add `ToolContext` and authorization checks; (5) compare `ToolDefinition`, verify callback invocation count, and inspect returned results. If you only rename methods so the snippet compiles while the model fails to call the tool properly, the behavioral migration is still incomplete.

## 12. Pre-Sign-Off Checklist

- [ ] Identify the exact legacy Spring AI source version and which APIs existed only in milestones/1.x.
- [ ] Confirm zero `FunctionCallback` usage remains in target Spring AI 2.1.0 code; use `ToolCallback`/`@Tool` as appropriate.
- [ ] Replace `FunctionCallback.builder().function(...)` with `FunctionToolCallback.builder(name, function)`.
- [ ] Verify method-based callbacks specify the right method/instance or are migrated to `@Tool`.
- [ ] Migrate `FunctionCallingOptions`, `functions(...)`, and `defaultFunctions(...)` to the new tool APIs.
- [ ] Remove `Function` bean resolution via `toolNames(...)`; pass actual callbacks instead.
- [ ] Distinguish standard `java.util.function.Function` from the legacy `FunctionCallback` interface.
- [ ] Verify tool names, descriptions, JSON input schemas, outputs, `returnDirect`, and error policies.
- [ ] Ensure `ChatClient` orchestrates tools appropriately for 2.1; if calling `ChatModel` directly, verify application-managed loop control.
- [ ] Verify `ToolContext` holds trusted identity and callbacks/domain services validate arguments and authorize every call.
- [ ] Run contract tests, mock provider tests, live model tests, and failure/streaming checks.
- [ ] Establish safe tracing/auditing, call-count limits, rollback procedures, and a deprecation sunset plan for old contracts.

## Official References

- [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): `FunctionCallback` → `ToolCallback`, bean registration, removal of `toolNames`, and 2.x tool loop behavior.
- [Spring AI 1.0 — Migrating from FunctionCallback to ToolCallback API](https://docs.spring.io/spring-ai/reference/1.0/api/tools-migration.html): historical examples for builders, `FunctionCallingOptions`, and `ChatClient`.
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `@Tool`, `FunctionToolCallback`, `MethodToolCallback`, `ToolCallback`, `ToolContext`, resolvers, and metadata.
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): manual orchestration when calling `ChatModel`.
- [Spring AI 1.0.0-M6 API — FunctionCallback (deprecated)](https://docs.spring.io/spring-ai/docs/1.0.0-M6/api/org/springframework/ai/model/function/FunctionCallback.html): example confirming legacy API status by version.
