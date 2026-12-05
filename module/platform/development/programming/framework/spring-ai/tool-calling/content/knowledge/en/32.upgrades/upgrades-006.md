# Migrating Name-Resolved Function Beans to Explicit Callback Registration When Needed

> **Chapter:** Upgrades  
> **Module:** `SPRING_AI_TOOL_CALLING` — the model requests tool calls from a Spring AI application; the Java application manages registration, execution, input data, permissions, and errors.  
> **Version Scope:** From Spring AI **1.x** to **2.0/2.1**, focusing on APIs used in **Spring AI 2.1.0**. Snippets labeled "before" represent legacy code for comparison and **must not be used verbatim on 2.1**.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize legacy code using `@Bean Function<...>` or `Supplier`/`Consumer` and passing names via `toolNames(...)`.
2. Explain why Spring AI 2.1 requires a tool to be declared as a `ToolCallback` or `@Tool` method instead of expecting function beans to become tools automatically.
3. Rewrite legacy function beans into `FunctionToolCallback` instances with explicit names, descriptions, and input schemas; attach them cleanly to `ChatClient` via `.tools(...)`.
4. Distinguish a **Spring bean name**, the **AI tool name seen by the model**, and the **lookup name used by `ToolCallbackResolver`**.
5. Choose appropriately between explicit callbacks, `@Tool`, or dynamic resolution; understand the risks of enabling name-based resolution fallback.
6. Verify the migration by testing tool selection, arguments, authorization, execution counts, and version-specific failures.

## 1. The Legacy Pattern: Function Beans Looked Up by Name

In many Spring AI 1.x applications, a business operation was wrapped in a Java bean of type `Function<Input, Output>`, `Supplier<Output>`, or `Consumer<Input>`. The application registered the bean in the Spring context and exposed its **name** to the AI via `toolNames(...)`. The legacy resolution mechanism relied on `SpringBeanToolCallbackResolver` to find the bean and turn it into a tool.

A **historical example from Spring AI 1.x**:

```java
// LEGACY CODE — ILLUSTRATIVE ONLY, DOES NOT COMPILE WITH SPRING AI 2.1

@Bean
@Description("Get the current weather for a city")
Function<WeatherRequest, WeatherResponse> currentWeather(
        WeatherService weatherService) {
    return weatherService::getWeather;
}

// Legacy app referenced by bean name:
chatClient.prompt()
    .user("What is the current weather in Hanoi?")
    .toolNames("currentWeather")  // API removed since 2.0
    .call()
    .content();
```

This approach made a single string serve both as a bean lookup key and as the implicit selector for which tool was exposed. When refactoring bean names, changing APIs, or scaling to multiple tool sources, applications easily ran into subtle bugs: misspelled names, unclear schema generation, or beans residing in the Spring context being callable on requests that should never have access to them.

**Key version changes:**

- Spring AI **1.x**: name-based function bean resolution was supported. Prior to 2.x, legacy code could use `toolNames(...)` or APIs named `functions(...)`.
- Spring AI **2.0.0**: removed `SpringBeanToolCallbackResolver` and `toolNames(...)`; removed deprecated legacy `FunctionCallback` APIs. Tools must be described via `ToolCallback` or objects containing `@Tool` methods.
- Spring AI **2.0.1 onward, including 2.1.0**: fallback resolution of a `ToolCallback` by name when **not attached to the request** is **disabled** by default (`spring.ai.tools.resolution.fallback.enabled=false`).
- Spring AI **2.1.0**: `ChatClient` automatically orchestrates the tool-calling loop via `ToolCallingAdvisor` in standard setups; when using `ChatModel` directly, the application must handle the tool request/response cycle itself.

Therefore, this is more than a method rename. You must **explicitly declare which tools are visible and executable on each request**.

## 2. Before/After Upgrade Map

| Component | Legacy Pattern to Identify | Usage in Spring AI 2.1 |
|---|---|---|
| Bean representing a tool | `@Bean Function<I,O>` looked up by name | `@Bean ToolCallback`, or an object with `@Tool` |
| Exposing to the model | `.toolNames("currentWeather")` | `.tools(currentWeatherCallback)` |
| Default tools | `defaultFunctions(...)` or function names in legacy APIs | `defaultTools(...)` for tools genuinely needed everywhere |
| Explicit callback | Legacy `FunctionCallback` | `FunctionToolCallback`, `MethodToolCallback`, or custom `ToolCallback` |
| Name and schema | Often over-relied on bean name/annotations | Explicitly specify tool name, `description`, and `inputType` / schema |
| Dynamic resolution | `SpringBeanToolCallbackResolver` for function beans | `ToolCallbackResolver` for registered **`ToolCallback`** instances |
| Tool execution | Some 1.x `ChatModel` paths auto-looped internally | Prefer `ChatClient`/`ToolCallingAdvisor`; direct `ChatModel` needs a manual loop |
| Allowed scope | Hard to restrict when relying solely on context names | Per-request allowlist plus authentication/authorization in Java handlers |

**Migration decision:** you **do not necessarily need to change the business logic** in `weatherService.getWeather(...)`. Replace the **AI boundary layer**: move from registering function beans and resolving by name to building callbacks with explicit definitions and attaching them intentionally per request.

## 3. The New Operating Model: Separating Spring Beans from AI Tools

Keep three concepts distinct—they may share strings, yet serve different roles:

1. **Bean name:** the object identifier in Spring DI; e.g., `weatherToolBean` created by `@Bean("weatherToolBean")`. Used to inject the bean via `@Qualifier` or parameter names.
2. **AI tool name:** the value passed as the first argument to `FunctionToolCallback.builder("currentWeather", ...)`. This is the name inside `ToolDefinition` that the model uses when requesting a tool call.
3. **Callback lookup name:** `ToolCallbackResolver.resolve("currentWeather")` looks up by **AI tool name**, not an arbitrary `Function` bean named `currentWeather`.

```mermaid
flowchart TD
    A["WeatherService: business logic"] --> B["ToolCallback bean: name + description + schema + executor"]
    B --> C["ChatClient .tools(callback)"]
    C --> D["Model receives ToolDefinition"]
    D --> E{"Model requests currentWeather?"}
    E -->|No| F["Answer directly / ask follow-up"]
    E -->|Yes| G["ToolCallingAdvisor / ToolCallingManager"]
    G --> H["Invoke attached ToolCallback"]
    H --> A
    H --> I["Result returns to model"]
```

**Registering a `ToolCallback` bean does not automatically advertise it to every model request.** The bean becomes known to the callback resolution subsystem, yet the most predictable usage is **passing the specific callback instance** into `.tools(...)` or `.defaultTools(...)`. That safety-enhancing change ensures the request author decides which tools are available.

## 4. Complete Conversion: From a `Function` Bean to `FunctionToolCallback`

Assume the existing business layer has the following interface and DTOs:

```java
// Project DTOs shared between business logic and input schema.
public record WeatherRequest(String city) {}
public record WeatherResponse(String city, String condition, double temperatureC) {}

public interface WeatherService {
    WeatherResponse getWeather(WeatherRequest request);
}
```

Here is the **registration pattern in Spring AI 2.1.0**:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class WeatherToolConfiguration {

    @Bean("weatherToolBean")
    ToolCallback weatherToolBean(WeatherService weatherService) {
        return FunctionToolCallback.builder(
                    "currentWeather", weatherService::getWeather)
            .description(
                "Look up current weather for a city provided by the user. " +
                "Only call when latest weather data is needed.")
            .inputType(WeatherRequest.class)
            .build();
    }
}
```

In this example:

- `weatherToolBean` is the **Spring bean name**; `currentWeather` is the **AI tool name**. Keeping them distinct is valid and clarifies their roles intentionally.
- `weatherService::getWeather` preserves the existing business method. You can supply an existing `Function<WeatherRequest, WeatherResponse>` instead of a method reference.
- `description(...)` explains the tool's purpose and usage conditions. The model reads this description when deciding whether to invoke the tool.
- `inputType(WeatherRequest.class)` generates the **input JSON Schema** for the `city` field. It does not replace Java validation: blank cities, invalid locations, or unauthorized requests must still be handled.
- The callback deserializes JSON sent by the model into the DTO, invokes the Java function, and feeds the result back into the conversation per the Spring AI API.

Next, inject the callback and **attach it to the exact request**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class WeatherAssistant {

    private final ChatClient chatClient;
    private final ToolCallback weatherTool;

    WeatherAssistant(
            ChatClient.Builder builder,
            @Qualifier("weatherToolBean") ToolCallback weatherTool) {
        this.chatClient = builder
            .defaultSystem("""
                You are a weather assistant. When you need the current weather
                for a clearly named city, use currentWeather.
                If the user has not specified a city, ask for clarification.
                Do not guess current weather from model memory.
                """)
            .build();
        this.weatherTool = weatherTool;
    }

    String answer(String question) {
        return chatClient.prompt()
            .user(question)
            .tools(weatherTool)    // Provide this AI tool to the current request
            .call()
            .content();
    }
}
```

**Environment prerequisites:** the application must have a configured `ChatModel` and matching Spring AI starter/dependencies; `WeatherService` needs a real or stub implementation. Each Java `public record` and `public interface` above must live in its own valid Java source file per language rules; code blocks here are grouped so learners clearly see responsibilities. The example does not fabricate a live weather service or credentials.

### When Should You Use `defaultTools(...)`?

If every request issued by **this specific client** is a weather conversation, you can register the callback on the builder:

```java
ChatClient weatherOnlyClient = builder
    .defaultTools(weatherTool)
    .build();
```

For multi-purpose assistants or tools that mutate data, attach individual callbacks via `.tools(...)` per request/role/context. Under the 2.1 API, `.tools(...)` **appends to** `.defaultTools(...)`; it **does not override** the default list. Therefore, to prevent exposing sensitive tools to unrelated requests, never put them in defaults to begin with.

## 5. What If Other Systems Still Use the Old `Function` Bean?

You do not need to delete a Java function bean that still serves **non-AI consumers**. You can keep it and declare **a separate `ToolCallback` bean** wrapping it:

```java
import java.util.function.Function;

import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class SharedWeatherConfiguration {

    // Function bean serving ordinary Java code; does not become an AI tool by itself.
    @Bean("weatherFunction")
    Function<WeatherRequest, WeatherResponse> weatherFunction(
            WeatherService service) {
        return service::getWeather;
    }

    // Explicit AI boundary: defines tool name, description, and schema.
    @Bean("weatherCallback")
    ToolCallback weatherCallback(
            @Qualifier("weatherFunction")
            Function<WeatherRequest, WeatherResponse> function) {
        return FunctionToolCallback.builder("currentWeather", function)
            .description("Look up current weather by city")
            .inputType(WeatherRequest.class)
            .build();
    }
}
```

This is an **alternative** to the configuration in section 4—**do not register both examples simultaneously** under the tool name `currentWeather`. Accidentally registering two callbacks with the same AI tool name causes a conflict. Every place calling `weatherFunction.apply(request)` continues using the Java logic as before; `ChatClient` call sites simply inject `weatherCallback`.

Likewise, for `Supplier` or `Consumer`, migrate by building a `FunctionToolCallback` with the matching overload, describing its outcome or effect, and verifying the schema. Never assume class names or generic types automatically convey sufficient business documentation.

## 6. Choosing `@Tool` or `MethodToolCallback` When Appropriate

You do not have to wrap every operation as a `Function`. The right choice depends on whether you can modify the business class and how much customization you need:

| Definition Style | Use When | Notes |
|---|---|---|
| `@Tool` on a method | You own the class/method and want concise code with `ToolContext` passed to the handler | Defaults to the method name; add `@ToolParam`, enforce permissions in handler |
| `FunctionToolCallback.builder(...)` | You already have a `Function`/method reference/lambda and need an explicit AI tool definition | Must provide accurate name, description, and `inputType`; `BiFunction` overload accepts `ToolContext` |
| `MethodToolCallback.builder(...)` | You need to build a callback from a method via reflection, or cannot annotate the owning class | Must supply `ToolDefinition`, `Method`, and target object for instance methods |
| Custom `ToolCallback` implementation | You need a specialized integration proxy or custom conversion logic | Increases responsibility for schemas, errors, I/O, and observability |

Example using method annotation:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
class WeatherTools {

    private final WeatherService service;

    WeatherTools(WeatherService service) {
        this.service = service;
    }

    @Tool(
        name = "currentWeather",
        description = "Look up current weather when given a city name")
    WeatherResponse currentWeather(
            @ToolParam(description = "Name of the city to look up")
            String city) {
        return service.getWeather(new WeatherRequest(city));
    }
}

// On a request requiring weather functionality:
chatClient.prompt()
    .user("What is the current weather in Hanoi?")
    .tools(weatherTools)   // weatherTools is a bean of the class above
    .call()
    .content();
```

This is also an alternative approach: **pick one registration mechanism for `currentWeather` per request**, avoiding passing both `WeatherTools` and a callback named `currentWeather` together. If you need to pass internal identity/tenant data to the method, `@Tool` can accept `ToolContext` and the application supplies verified values via `.toolContext(...)`; those values are never model-generated.

## 7. Name Resolution Still Exists in 2.1—But Very Differently from Legacy Function Beans

Spring AI 2.1 retains the interface:

```java
public interface ToolCallbackResolver {
    ToolCallback resolve(String toolName); // May return null if not found.
}
```

Auto-configuration's `StaticToolCallbackResolver` knows about **`ToolCallback` beans** and callbacks from certain `ToolCallbackProvider` instances. This lookup does not revive resolving **bare `Function` beans** via `toolNames(...)`: the old API and resolver were removed.

In practice, prefer two clean patterns:

- **Attach a specific callback:** inject the bean and call `.tools(weatherCallback)`. This is the simplest, clearest, and most tightly scoped path.
- **Select callbacks dynamically:** the application maintains a per-role/per-tenant allowlist and selects specific tools at runtime. You can call `ToolCallbackResolver.resolve(...)` **in application code**, validate the result, and pass only the authorized callback into the request.

Conceptual example of a dynamic router:

```java
// Selection core inside a service that already has chatClient/resolver.
// The allowed list must come from a trusted server-side policy.
Set<String> allowedToolNames = Set.of("currentWeather");

String toolName = "currentWeather"; // Chosen by application logic.
if (!allowedToolNames.contains(toolName)) {
    throw new SecurityException("Tool not allowed");
}

ToolCallback selected = toolCallbackResolver.resolve(toolName);
if (selected == null) {
    throw new IllegalStateException("Valid ToolCallback not found");
}

String reply = chatClient.prompt()
    .user("What is the current weather in Hanoi?")
    .tools(selected)
    .call()
    .content();
```

Key point: **the application router** selects valid callbacks *before* calling the model. The `toolName` string should never come straight from user text or model-claimed names while bypassing permission policies.

### Be Careful with `spring.ai.tools.resolution.fallback.enabled`

In Spring AI **2.1.0**, the default is:

```properties
# Defaults to false since Spring AI 2.0.1; set explicitly for easier review.
spring.ai.tools.resolution.fallback.enabled=false
```

With `false`, `ToolCallingManager` only executes callbacks **attached to the request**. If you explicitly set `true`, whenever the model requests a tool absent from the request list, the framework can look up a callback of that name via `ToolCallbackResolver` and execute it. This widens execution scope beyond the request allowlist—especially dangerous if the resolver knows about tools that mutate state.

| Configuration | Did the model receive the tool definition? | Can an unattached tool run via resolver? |
|---|---|---|
| `.tools(callback)` + fallback `false` | Yes | No fallback needed; that exact callback is already on the request |
| No `.tools(callback)` + fallback `false` | No | **No**; having a bean in the context is not enough |
| No `.tools(callback)` + fallback `true` | Not by default | Possible if model emits the exact name and resolver finds it; **do not use this to expose tools to the model** |
| Callback in `defaultTools(...)` | Yes, on every request of that client | Attached by default per client policy |

Fallback **does not fix migration errors** from old `@Bean Function` code: it resolves `ToolCallback` instances and does not restore `toolNames(...)` or `SpringBeanToolCallbackResolver`. In most applications, keep `false` and pass permitted callbacks explicitly per request.

## 8. Changes Beyond Callbacks When Moving from 1.x to 2.1

Changing tool registration often coincides with orchestration changes; fixing only `FunctionToolCallback` while keeping legacy expectations can still leave tests failing.

**ChatClient and ChatModel.** In Spring AI 2.x, `ChatClient` auto-registers `ToolCallingAdvisor`, handles model tool-call responses, executes tools, and feeds results back to the model until a final answer emerges. Direct `ChatModel.call(...)` does not run that loop automatically; the app must build the loop via `ToolCallingManager` if needed. Reading low-level tool calls without running callbacks often gets misdiagnosed as "tool not found."

**Duplicate names.** In 2.1, `ChatClient` checks for duplicate tool names within the merged callback set and can throw `IllegalStateException`. When assembling options manually and calling `ChatModel` directly, that validation may not run, causing ambiguous resolution on colliding names. Enforce unique names (especially when mixing local and MCP tools) and validate the tool set prior to execution.

**List merging.** Request `.tools(...)` appends to `.defaultTools(...)`. Mechanically renaming `defaultFunctions(...)` to `defaultTools(...)` without reviewing roles can accidentally grant excessive capabilities to every request. Never register write/delete/refund tools as defaults on a shared client just to mimic old behavior.

**Untrusted arguments.** JSON Schema helps the model produce valid structure; it does not authenticate users or enforce business permissions. Avoid letting the model supply tenant IDs, tokens, or user IDs from prompts as model-controlled arguments. Pass verified context into Java handlers via `ToolContext` when needed, then enforce resource-level checks.

**Re-execution and cost.** When callbacks mutate state, address idempotency, timeouts, confirmation, and tool-call limits; models can issue multiple rounds. Updating the callback API does not automatically solve transactional safety.

## 9. Step-by-Step Project Migration Process

### Step 1 — Inventory Old AI Entry Points

Locate all occurrences of `toolNames(...)`, `SpringBeanToolCallbackResolver`, `FunctionCallback`, `defaultFunctions(...)`, `functions(...)`, and AI-related `@Bean Function`/`Supplier`/`Consumer` declarations. Separate function beans still used by other Java consumers from beans solely acting as AI tools. Document each legacy tool name, description, DTO, service, and required permissions.

### Step 2 — Choose Replacement Strategies

- If the function wraps a method reference: create a `FunctionToolCallback`.
- If you own the method and need `ToolContext`/explicit parameters: consider `@Tool`.
- If reflection-based definition and invocation control is required: use `MethodToolCallback`.
- If a `Function` bean is still used elsewhere: preserve that Java bean and add a **separate** `ToolCallback` wrapper bean so AI code stops depending on function bean names.

### Step 3 — Verify Callback Contracts

Lock down a unique **AI tool name**, a `description` explaining when to invoke it, `inputType`/JSON Schema with accurate properties and required/optional flags, result conversion, and error handling. For instance, `WeatherRequest.city` must let the model emit valid JSON, while the service handles blank or nonexistent cities cleanly.

### Step 4 — Attach Callbacks Deliberately

Replace `.toolNames("currentWeather")` with `.tools(weatherTool)`; if client defaults are warranted, place only safe, appropriate tools in `.defaultTools(...)`. For role/tenant-scoped requests, build a server-side allowlist before selecting callbacks. Keep `resolution.fallback.enabled=false` unless a security-reviewed need exists.

### Step 5 — Migrate the Orchestration Loop If Needed

If legacy code called `ChatModel` expecting automatic function execution, move to `ChatClient` or implement an explicit loop with `ToolCallingManager`. Avoid letting the same request run through `ToolCallingAdvisor` while custom code also invokes callbacks a second time.

### Step 6 — Verify Before Removing Legacy Paths

After running dedicated project tests, remove old API calls, broad fallback settings, and duplicate-name configurations. Observe invocation counts, validated inputs/outputs, error behavior, and latency. Never judge a migration solely by compilation or plausible-looking model text.

## 10. Required Behavioral Test Matrix

| Test Case | Condition | Expected Result |
|---|---|---|
| M1: definition | Spring initializes `weatherToolBean` | Bean is a `ToolCallback`, tool name = `currentWeather`, schema includes `city` |
| M2: attachment | Request calls `.tools(weatherTool)` | Model receives exact tool definition and description |
| M3: lookup needed | "What is the current weather in Hanoi?" | Model may request `currentWeather` with the right city; Java runs only if request is valid |
| M4: no tool needed | "What does 'feels like' temperature mean?" | Answers directly without unnecessary weather API calls |
| M5: missing parameter | "What is the weather like right now?" | Asks for the city instead of fabricating a value |
| M6: unattached | Client has no defaults, request omits `.tools(...)`, fallback `false` | `ToolCallback` bean exists yet never executes |
| M7: invalid name | Router looks up `unknownTool` | Resolver returns `null` or app errors clearly; never picks another tool |
| M8: duplicate name | Two callbacks share the same AI tool name | `ChatClient` tool set is rejected rather than silently picking the wrong tool |
| M9: authorization | Cross-tenant lookup attempt on sensitive business tool | Handler blocks based on real identity and permissions even if model requested it |
| M10: service failure | Weather API timeout/503 | Returns controlled message and trace log; never fabricates weather data |
| M11: accidental fallback | Bean configured, global resolver fallback enabled | Confirms unattached callback could be invoked by name; verify blocking and revert to `false` |
| M12: execution loop | Direct `ChatModel` or `ChatClient` | Tool executes exactly once per intended call without duplicate runs |

Callback-level checks do not always require calling a live model: you can test the callback with a fake `WeatherService` or inspect `getToolDefinition()` to verify name, description, and schema; use stub models for tool-selection tests; and use controlled integration tests when verifying specific providers.

**Example callback-level contract check (JUnit idea):**

```java
// With weatherTool injected from Spring context:
ToolDefinition definition = weatherTool.getToolDefinition();

assertEquals("currentWeather", definition.name());
assertTrue(definition.description().contains("weather"));
assertTrue(definition.inputSchema().contains("city"));

// With a fake WeatherService making no network calls:
String result = weatherTool.call("{\"city\":\"Hanoi\"}");
assertTrue(result.contains("Hanoi"));
```

This snippet illustrates key assertions rather than a complete test class; it assumes the stub returns the matching city. For exact version and runtime verification, implement full test classes in your project suite without relying on nondeterministic live model outputs.

## 11. Common Mistakes and Diagnostics

**"Added `@Bean Function` yet the model doesn't see the tool."** Expected behavior in 2.1: a plain `Function` bean is not exposed as a name-callable tool via the removed API. Declare a `ToolCallback`/`@Tool` and attach it to the request.

**"Enabling `spring.ai.tools.resolution.fallback.enabled=true` will make `toolNames(...)` work again."** It cannot restore removed APIs, and it risks letting tools outside the request list execute. Update code to pass explicit callbacks.

**"Since `weatherToolBean` exists, I called `.tools("weatherToolBean")`."** `.tools(...)` accepts tool objects/callbacks/providers—not bean names for 1.x `Function` resolution. Inject the actual callback object, e.g., with `@Qualifier("weatherToolBean")`. The name the model sees is `currentWeather` if that is what you configured in the builder.

**"I renamed the bean method from `currentWeather` to `weatherToolBean`, so the tool name changed too."** Not automatically: the AI tool name is the string passed to `FunctionToolCallback.builder(...)`; check `getToolDefinition().name()`.

**"I attached both old and new callbacks to the request as a backup."** If they share the same AI tool name, they collide. If names differ with the same side effect, the model may pick the wrong one. Migrate per call site and remove duplicates.

**"After upgrading, `ChatModel.call(...)` stopped running tools."** That is the architectural change since 2.0, not a `FunctionToolCallback` bug. Use `ChatClient` with `ToolCallingAdvisor` or orchestrate manually via `ToolCallingManager`.

**"The model chose the right tool, so it's safe."** The model has no authority over business authorization. Validators and service-layer policies remain essential for arguments, tenant checks, action confirmation, and sensitive data protection.

## 12. Migration Completion Checklist

- [ ] Production code no longer calls removed `toolNames(...)`, `SpringBeanToolCallbackResolver`, or `FunctionCallback`.
- [ ] Every AI tool is defined via `ToolCallback` or `@Tool` with a unique AI tool name.
- [ ] Spring bean names and AI tool names are clearly distinguished; `@Qualifier` is used where needed.
- [ ] `description` clearly guides the model on when to call; schema matches the real DTO.
- [ ] Requests attach only necessary callbacks; `defaultTools(...)` and resolver fallback are audited.
- [ ] Authorization and input validation remain in application handlers/services rather than system prompts.
- [ ] `ChatClient` vs. direct `ChatModel` usage is clear to prevent skipped or duplicate tool execution.
- [ ] Tests cover name/schema, tool vs. no-tool requests, invalid names, duplicate names, service errors, and out-of-scope permissions.
- [ ] Observable behaviors are verified: callback executions, arguments, outputs, latency, and call-loop limits.

## Self-Check Questions

1. Why are `@Bean Function<WeatherRequest, WeatherResponse>` and `.toolNames("currentWeather")` no longer valid on Spring AI 2.1?
2. Given `@Bean("weatherToolBean")` and `FunctionToolCallback.builder("currentWeather", ...)`, which name does the model see?
3. Why is having a `ToolCallback` bean in `ApplicationContext` insufficient to guarantee the model sees it on a request?
4. If an existing `Function` bean must remain for legacy Java consumers, how can you add an AI tool without breaking those consumers?
5. How does enabling name-based resolution fallback differ from attaching a callback via `.tools(...)`?
6. When moving from direct `ChatModel` to `ChatClient`, what should you check to avoid duplicate or skipped tool execution?

## References

1. [Spring AI 2.1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html), sections **Upgrading to 2.0.0 / Removed: `SpringBeanToolCallbackResolver` and `toolNames()`** and **Tool Resolution Fallback Disabled by Default** (changed in 2.0.1).
2. [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `@Tool`, `FunctionToolCallback`, `MethodToolCallback`, callback beans, passing tools, resolvers, and schemas.
3. [Spring AI 2.1.0 — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): configuring `ChatClient`, `.tools(...)`, `.defaultTools(...)`, and the advisor loop.
4. [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): using `ToolCallingManager` for low-level manual model orchestration.
5. [Spring AI — `FunctionToolCallback` Java API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/function/FunctionToolCallback.html): builder overloads and `call(...)` methods.

*Practical note:* the `WeatherService` interface and DTOs in this lesson are simplified examples. Migration is complete when tools are declared and attached via explicit callbacks, legacy resolution paths are replaced, business authorization holds firm, and tool-calling behavior is verified on the exact provider and model used by your project.
