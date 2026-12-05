# Dynamic Resolution

## The Role of `ToolCallbackResolver`

When the model requests to call a tool, the response contains the tool name along with arguments matching the JSON Schema provided earlier. The application needs to locate the exact logic capable of handling that name. In Spring AI, `ToolCallbackResolver` handles the step of resolving a name into a `ToolCallback` instance.

The resolver sits between the tool call request and the execution step. It allows the application to look up a callback from a static list, the Spring application context, or a custom registry. `ToolCallingManager` uses the resolved callback to execute the tool, convert the result into a tool response, and continue the conversation loop.

In the `SPRING_AI_TOOL_CALLING` module, understanding this boundary is essential for designing secure integrations: the model only proposes a name and arguments; the resolver selects a callback from the set managed by the application; and the callback executes the business logic and must validate data, access permissions, and operational preconditions itself.

### 1. What Problem Does `ToolCallbackResolver` Solve?

If an application already has callbacks ready, the simplest approach is to pass them directly in the request or set them as defaults on `ChatClient`. However, some systems need to select callbacks by name at runtime. For example:

- An agent can use tools configured in a registry.
- An application integrating multiple business modules wants to look up callbacks by namespace.
- A tool can be represented by a proxy callback that forwards calls to an external service.
- A plugin system needs to map tool names to allowed implementations.

`ToolCallbackResolver` provides a minimal contract to address those scenarios:

```java
import org.jspecify.annotations.Nullable;
import org.springframework.ai.tool.ToolCallback;

public interface ToolCallbackResolver {

    @Nullable
    ToolCallback resolve(String toolName);
}
```

The `resolve` method takes a tool name and returns the corresponding callback. If no match is found, the resolver returns `null`. The resolver does not receive JSON arguments, `ToolContext`, user identity, or the `Prompt` object; it is solely responsible for mapping a name to a callback.

| Component | Responsibility |
| --- | --- |
| Model | Proposes the tool name and JSON arguments |
| `ToolDefinition` | Describes the name, purpose, and input schema visible to the model |
| `ToolCallbackResolver` | Looks up a `ToolCallback` by name when the orchestration mechanism needs dynamic resolution |
| `ToolCallback` | Holds the tool definition and execution logic |
| `ToolCallingManager` | Selects the callback, invokes it, and handles execution results and errors |
| `ToolCallingAdvisor` | Orchestrates the tool calling loop when using `ChatClient` |

Crucially, the resolver does not execute business logic. It does not query a database, send an email, or update an order simply because it received a tool name. It returns the callback; execution happens afterward inside `ToolCallingManager`.

### 2. Resolution and Execution Flow of a Tool Call

In Spring AI 2.x, when using `ChatClient`, `ToolCallingAdvisor` manages the loop. If the model returns a tool call, the advisor passes the response to `ToolCallingManager`. The manager searches the callbacks attached to the request first. Only when no matching callback is found and resolution fallback is enabled does the manager consult `ToolCallbackResolver`.

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant M as Model
    participant A as ToolCallingAdvisor
    participant T as ToolCallingManager
    participant R as ToolCallbackResolver
    participant CB as ToolCallback
    participant S as Business Service

    U->>C: Send question
    C->>A: Request + tool definitions + ToolContext
    A->>M: Send prompt and tool list
    M-->>A: Tool call (name + JSON arguments)
    A->>T: executeToolCalls(...)
    T->>T: Search callbacks attached to request
    opt Not found and fallback enabled
        T->>R: resolve(toolName)
        R-->>T: ToolCallback or null
    end
    T->>CB: call(arguments, ToolContext) if callback was found
    CB->>S: Execute business logic
    S-->>CB: Result
    CB-->>T: Tool result
    T-->>A: ToolExecutionResult
    A->>M: Send tool response and updated history
    M-->>A: Final answer or next tool call
    A-->>C: Final result
    C-->>U: Reply
```

The diagram illustrates the happy path. If neither the request list nor the resolver finds a callback, or if fallback is disabled when the request lacks the callback, `ToolCallingManager` throws an `IllegalStateException` and does not invoke any tool. This flow has two paths for locating a callback. The primary path is the list of callbacks attached to the request. The secondary path is resolver fallback, which runs only when the callback is absent from the request and fallback is enabled.

Therefore, whether a callback exists in the Spring application context and whether that callback is permitted to execute in a given request are two distinct concepts. The resolver may know about a callback, yet a request can still be restricted to running only explicitly attached callbacks.

### 3. Distinguishing the Resolver from `ToolCallbackProvider`

These two abstractions are related, not interchangeable:

| Abstraction | Primary Contract | When to Use |
| --- | --- | --- |
| `ToolCallbackResolver` | `resolve(String toolName)` returns a single callback or `null` | When looking up a callback by name at runtime |
| `ToolCallbackProvider` | Provides a group of `ToolCallback` instances | When a component owns or aggregates multiple callbacks |
| `StaticToolCallbackResolver` | Resolves from a known list of callbacks | Small, fixed registries configured by the application |
| `DelegatingToolCallbackResolver` | Delegates resolution across multiple child resolvers | Combining multiple callback lookup sources |

For example, an MCP client can expose a `ToolCallbackProvider` representing tools from an MCP server. By contrast, a resolver accepts a specific name and locates the matching callback when queried. `ToolCallbackProvider` is not a name-based resolver; it is a source that supplies a list of callbacks.

### 4. Default Resolver in Spring AI 2.1.0

In a typical Spring Boot setup, Spring AI auto-configures a resolution mechanism based on `ToolCallback` beans in the application context. The Spring AI 2.1.0 documentation describes `StaticToolCallbackResolver` as auto-configured with:

- Beans of type `ToolCallback`.
- Callbacks supplied by `ToolCallbackProvider` beans.
- MCP providers excluded from automatic enumeration to avoid making network calls to every MCP server during application startup or tool scanning. MCP providers must be injected and explicitly attached to `ChatClient` or a request.

Example of declaring a callback bean:

```java
@Configuration(proxyBeanMethods = false)
public class WeatherToolConfiguration {

    @Bean
    ToolCallback currentWeather(WeatherService weatherService) {
        return FunctionToolCallback.builder(
                "current_weather",
                (WeatherRequest request) -> weatherService.getWeather(request.location()))
            .description("Look up the current weather by city name.")
            .inputType(WeatherRequest.class)
            .build();
    }
}
```

The callback is managed by Spring and can be found by name through the default resolver. If a request needs to use that callback explicitly, inject the bean and attach it to the request:

```java
String answer = chatClient.prompt()
    .user("What is the current weather in Da Nang?")
    .tools(currentWeather)
    .call()
    .content();
```

A common point of confusion: a `ToolCallback` bean discovered for name-based lookup does not automatically become available to every request. In Spring AI 2.1.0, resolution fallback defaults to `false`; callbacks must be attached to the request or client to be executed in the normal flow.

### 5. When Does `ToolCallingManager` Use the Resolver?

In Spring AI 2.1.0, `ToolCallingManager` looks up callbacks in the following order:

1. Search the `ToolCallback` list attached to the request's `ToolCallingChatOptions`.
2. If found, use that callback.
3. If not found and `resolutionFallbackEnabled` is `true`, call `ToolCallbackResolver.resolve(toolName)`.
4. If still not found, execution fails with an `IllegalStateException` reporting that no `ToolCallback` exists for that tool name.

For example, if the request includes a `lookup_order` callback and the resolver also contains a callback with the same name, the manager uses the callback attached to the request first. The resolver is not consulted when the callback is already found.

If the request does not include `lookup_order`:

- With fallback disabled, the manager does not call the resolver and refuses to execute the tool.
- With fallback enabled, the manager queries the resolver to look up the callback by name.

This rule allows each request to control the set of capabilities permitted to execute. It also means enabling fallback changes the execution boundary: a callback outside the request's list can still run if the resolver returns a callback with the matching name.

### 6. Resolution Fallback and Security Boundaries

Since Spring AI 2.0.1, resolution fallback can be configured via a property:

```properties
spring.ai.tools.resolution.fallback.enabled=true
```

The default value is `false`. When disabled, only callbacks attached to the request are executed. If constructing `ToolCallingManager` manually, the same behavior can be configured on its builder:

```java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
    .toolCallbackResolver(toolCallbackResolver)
    .resolutionFallbackEnabled(true)
    .build();
```

Only enable fallback when the application fully controls the entire set of callbacks the resolver can return. If the resolver has visibility into tools that read sensitive data, issue refunds, delete records, or mutate state, a tool call emitted by the model could cause those callbacks to execute even when the request did not attach them.

In particular, `resolve(String toolName)` receives only the tool name. It does not receive `ToolContext`, `userId`, `tenantId`, or request permissions. Therefore, the resolver is not the right place to decide which data a specific user is allowed to view or modify.

Place security checks in the proper layers:

- Restrict which callbacks are attached to a request based on the feature and user permissions.
- Pass trusted identity attributes into `ToolContext` per request.
- Enforce tenant isolation, resource ownership, and operation permissions inside the callback or business service.
- For actions with side effects, require confirmation and record audit logs before or during execution.
- Never treat a tool name sent by the model as proof of user authorization.

For example, the resolver might return the `lookup_order` callback for every request. The callback must still verify `tenantId` and `userId` from `ToolContext` before reading an order. If a user in tenant A requests an order ID belonging to tenant B, the service must deny access even though the resolver found the right callback.

### 7. Customizing the Resolver with Your Own Registry

If the application needs a strategy different from the default static registry, you can provide a custom `ToolCallbackResolver` bean. Spring AI provides an example of replacing the default resolver with `StaticToolCallbackResolver`:

```java
@Configuration(proxyBeanMethods = false)
public class ToolResolverConfiguration {

    @Bean
    ToolCallbackResolver toolCallbackResolver(List<ToolCallback> toolCallbacks) {
        return new StaticToolCallbackResolver(toolCallbacks);
    }
}
```

This approach fits when you want direct control over the static callback list. When replacing the default resolver, proactively account for every callback source the application needs to support, such as `ToolCallbackProvider` or custom resolvers. Do not assume replacing the bean merely adds a new source on top of the existing configuration.

For a dynamic registry, you can implement the resolver interface to look up callbacks from an application-managed catalog:

```java
import java.util.Optional;
import org.jspecify.annotations.Nullable;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.resolution.ToolCallbackResolver;

public interface ToolCallbackCatalog {
    Optional<ToolCallback> findEnabledCallback(String toolName);
}

public final class CatalogToolCallbackResolver implements ToolCallbackResolver {

    private final ToolCallbackCatalog catalog;

    public CatalogToolCallbackResolver(ToolCallbackCatalog catalog) {
        this.catalog = catalog;
    }

    @Override
    public @Nullable ToolCallback resolve(String toolName) {
        return catalog.findEnabledCallback(toolName).orElse(null);
    }
}
```

`ToolCallbackCatalog` is an application-owned abstraction. It may read metadata from a database or registry, but it should return callbacks constructed from implementations already approved by the application. Never use catalog data to load arbitrary classes, invoke reflection on user-supplied class names, or execute code stored in a database.

Register the custom resolver in the application context:

```java
@Bean
ToolCallbackResolver toolCallbackResolver(ToolCallbackCatalog catalog) {
    return new CatalogToolCallbackResolver(catalog);
}
```

This bean replaces the auto-configured resolver. If the application still requires static callback sources or other providers, combine them explicitly inside the custom resolver.

When combining multiple sources, `DelegatingToolCallbackResolver` lets you chain a list of child resolvers. For example, you might use a static resolver for internal tools and a catalog resolver for extension tools. Clearly define which source takes precedence and ensure each tool name maps to a single valid callback. When multiple sources return a callback for the same name, delegation order determines which callback is chosen.

### 8. Using a Resolver for Tools from External Services

A resolver can look up callbacks representing tools hosted by remote services. However, distinguish the resolution step from the service invocation step:

1. `resolve("search_documents")` finds or constructs a callback representing the remote tool.
2. `ToolCallingManager` invokes `ToolCallback.call(toolInput, toolContext)`.
3. The proxy callback sends the JSON arguments to the remote service or MCP client.
4. The callback converts the external service response into a string following the tool result contract.

The resolver must not perform business actions during `resolve`. If it sends an email, updates an order, or triggers a payment while resolving a name, the side effect would happen before `ToolCallingManager` executes the callback under its proper lifecycle.

With a dynamic registry or remote catalog, consider the following:

- Cache metadata and callback wrappers by name or version to avoid redundant queries.
- Set timeouts for both registry lookups and remote service calls.
- Distinguish "tool does not exist" from "registry failed or is unreachable." Do not silently convert connection errors into `null`.
- Restrict tool names using allowlists and namespaces; never accept arbitrary URLs or class names from the model.
- Treat remote callbacks as a separate trust boundary: authenticate the service, validate schemas, enforce timeouts, apply bounded retries, and ensure idempotency for actions with side effects.
- Do not log tokens, secrets, personal data, or full sensitive payloads when recording errors.

If tools come from an MCP server, Spring AI typically exposes the callbacks through a `ToolCallbackProvider`. Applications should inject the provider and attach it explicitly via `.tools(provider)` or `.defaultTools(provider)` as needed. Excluding MCP providers from automatic enumeration avoids network round-trips to every MCP server during application startup.

### 9. Differences Between Spring AI 1.x and 2.x

`ToolCallbackResolver` has existed since the 1.x line, but how applications use dynamic resolution has evolved.

| Topic | Spring AI 1.0.9 | Spring AI 2.x / 2.1.0 |
| --- | --- | --- |
| Resolver contract | `resolve(String toolName)` returns a callback or `null` | Uses the same contract |
| Requesting resolution by name | Clients could pass `toolNames(...)` or `defaultToolNames(...)` | The model primarily works with explicitly registered callbacks; name-based fallback is optional |
| Resolver for functional beans | Included `SpringBeanToolCallbackResolver` for `Function`, `Supplier`, `Consumer`, and `BiFunction` beans | Spring AI 2.0 removed the bare function bean pattern resolved via `toolNames(...)` |
| Static resolver | `StaticToolCallbackResolver` searches a callback list | `StaticToolCallbackResolver` is used for `ToolCallback` beans and provider callbacks in auto-configuration |
| Fallback mechanism | Name-based dynamic specification was used directly via tool names | Since 2.0.1, fallback resolution for tools not attached to the request is disabled by default |
| Registering function tools | Could use function beans and bean names | Build a `FunctionToolCallback` and register it as a `ToolCallback` bean or pass it directly |

Example of dynamic specification in 1.0.9:

```java
ChatClient.create(chatModel)
    .prompt("What is the weather in Hanoi?")
    .toolNames("currentWeather")
    .call()
    .content();
```

`SpringBeanToolCallbackResolver` could locate the function bean named `currentWeather`. In Spring AI 2.x, this pattern was removed. Declare the callback explicitly instead:

```java
@Bean
ToolCallback currentWeather(WeatherService weatherService) {
    return FunctionToolCallback.builder(
            "currentWeather",
            (WeatherRequest request) -> weatherService.getWeather(request.location()))
        .description("Look up the current weather by city.")
        .inputType(WeatherRequest.class)
        .build();
}
```

Then pass the callback to the request or client using `.tools(currentWeather)` or `.defaultTools(currentWeather)`. If the application genuinely needs resolver fallback to find callbacks not attached to the request, configure fallback explicitly and review the full set of tools the resolver can return.

### 10. Handling Tool-Not-Found Cases

Several situations cause the resolver to return `null`:

- The tool name in the model response does not match the name in `ToolDefinition`.
- The callback has not been registered or added to the registry.
- The tool was disabled or removed from the catalog.
- The request has no matching callback and resolution fallback is disabled.
- The tool name was altered or truncated by the model when generating the response.

In Spring AI 2.1, if the manager cannot find a callback, execution fails with an `IllegalStateException` such as `No ToolCallback found for tool name: ...`. Configuration errors should be distinguished from registry failures:

| Scenario | Handling Strategy |
| --- | --- |
| No tool exists with that name | Return a not-found error; inspect the tool name and callback list |
| Tool is in registry but fallback is off | Attach the callback to the request or enable fallback in a controlled manner |
| Registry is unreachable | Surface a safe infrastructure error; do not pretend the tool does not exist |
| Duplicate names across sources | Namespace names or reject the configuration at startup |
| Tool has been disabled | Do not return the callback from the resolver and record the catalog state |

Do not catch every exception inside the resolver and return `null`. Doing so hides database errors, timeouts, or configuration faults, leaving the manager to report only "tool not found." Return `null` only when no matching name exists; represent infrastructure failures explicitly so the application can handle and observe them.

### 11. Testing the Resolver and Manager

Tests should cover both name mapping and the decision of whether a callback is allowed to execute.

**Unit tests for the resolver:**

- A registered name returns the exact callback.
- A nonexistent name returns `null`.
- Duplicate names are rejected when building the registry instead of picking arbitrarily.
- Dynamic resolvers handle callbacks that are disabled or no longer present.
- Registry errors are distinguished from tool-not-found cases.

**Integration tests for `ToolCallingManager`:**

- Callbacks attached to the request are chosen before consulting the resolver.
- When fallback is off, a callback not attached to the request does not execute even if the resolver can find it.
- When fallback is on, a callback missing from the request is resolved and executed.
- An unknown name produces a clear error.
- JSON arguments and `ToolContext` are forwarded accurately to the callback.
- Under concurrent requests, the resolver holds no mutable state storing a previous request's tenant or user.

**Security tests:**

- The model requests a dangerous tool name absent from the request; verify that disabling fallback prevents the callback from running.
- If fallback is enabled, verify that the registry only returns allowlisted tools.
- Read callbacks must verify tenant and user from `ToolContext`.
- Mutating callbacks must verify permissions, confirmation, idempotency, and audit logging.

Simple test example for a custom static resolver:

```java
@Test
void resolvesRegisteredCallbackByExactName() {
    ToolCallback callback = mock(ToolCallback.class);
    ToolDefinition definition = ToolDefinition.builder()
        .name("lookup_order")
        .description("Look up an order")
        .inputSchema("{\"type\":\"object\"}")
        .build();
    given(callback.getToolDefinition()).willReturn(definition);

    ToolCallbackResolver resolver =
        new StaticToolCallbackResolver(List.of(callback));

    assertThat(resolver.resolve("lookup_order")).isSameAs(callback);
    assertThat(resolver.resolve("delete_order")).isNull();
}
```

A separate integration test should construct `DefaultToolCallingManager` with a mock resolver and test both values of `resolutionFallbackEnabled`. This test verifies the boundary between request-attached callbacks and callbacks reachable only through the resolver.

### 12. Observing Resolution Activity

When a tool call fails to run, you need to isolate which step failed: what name the model emitted, whether the callback was in the request, whether fallback was enabled, whether the resolver found the callback, and whether callback execution succeeded.

Spring AI provides observability for tool execution via the Micrometer observation `spring.ai.tool`, capturing the tool name, metadata, and execution duration. Tracing context is propagated when a tracer is present. Exporting arguments and results as span attributes is disabled by default because those values may contain sensitive data.

For diagnostics in development environments, you can enable DEBUG logging:

```properties
logging.level.org.springframework.ai=DEBUG
```

For custom resolvers, add metrics or structured logs for:

- Resolution counts per tool name.
- Hit and miss rates.
- Registry or catalog query latency.
- Timeouts, data source errors, and disabled callbacks.
- Callback registration version or source.

Log only the tool name, request ID, and necessary status. Do not log full JSON arguments, results, tokens, or credentials without an appropriate data-protection policy.

### 13. Common Misconceptions

1. **"The resolver is the tool itself."** The resolver only returns a callback. The callback holds the execution logic.
2. **"Having a `ToolCallback` bean means the model can automatically use it."** The bean may be discovered for name-based lookup, but the request must still attach the tool or have fallback enabled.
3. **"The resolver sends the tool list to the model."** The resolver only receives a name to look up a callback. Tool definitions must be supplied through the appropriate tool registration mechanism.
4. **"Enabling fallback is safe as long as only the resolver returns callbacks."** When fallback is enabled, any callback the resolver can return becomes eligible to execute if the model calls the matching name.
5. **"The resolver can enforce per-tenant permissions."** `resolve` only receives `toolName`; per-request authorization must be enforced inside the callback or service using trusted context.
6. **"Tool not found and registry failure are the same."** These are two distinct states and must be handled separately.
7. **"You can still use bare Function beans like before 1.x."** Spring AI 2.0 removed the `SpringBeanToolCallbackResolver` pattern for function beans; create an explicit `FunctionToolCallback` instead.

### 14. `ToolCallbackResolver` Design Checklist

- Use stable, unique, and namespaced tool names when combining multiple sources.
- Prefer attaching callbacks explicitly to the request or `ChatClient` when the tool list is known.
- Use a dynamic resolver only when runtime lookup by name is genuinely required.
- Keep resolution fallback disabled unless there is a clear requirement for it.
- If fallback is enabled, tightly control the entire set of callbacks the resolver can return.
- Do not use the resolver as a per-user or per-tenant authorization layer.
- Enforce permissions in the callback/service using `ToolContext` and trusted identity.
- Keep the resolver free of side effects; let the callback execute business logic.
- Cache and set timeouts for dynamic registries; distinguish registry failures from missing names.
- Test lookup, fallback, unknown tools, duplicate names, concurrency, and access control.
- Monitor resolution latency, lookup outcomes, and errors without exposing sensitive payloads.

`ToolCallbackResolver` helps Spring AI locate the right callback from a tool name requested by the model. In the 2.1 architecture, callbacks attached to the request remain the default execution boundary; resolver fallback only widens that boundary when explicitly enabled. Keep the resolver focused on name mapping, let `ToolCallingManager` orchestrate execution, and keep authorization and business correctness inside your callbacks and services.

### References

- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 API — ToolCallbackResolver](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/resolution/ToolCallbackResolver.html)
- [Spring AI 2.1.0 API — StaticToolCallbackResolver](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/resolution/StaticToolCallbackResolver.html)
- [Spring AI 2.1.0 API — DelegatingToolCallbackResolver](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/resolution/DelegatingToolCallbackResolver.html)
- [Spring AI 1.0.9 Reference — Tool Calling and Dynamic Specification](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 1.0.9 API — ToolCallbackResolver](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/resolution/ToolCallbackResolver.html)

The fallback and resolver configuration examples in this article are based on Spring AI 2.1.0; the `toolNames(...)` and `SpringBeanToolCallbackResolver` sections describe the 1.0.9 line. During migration, verify your exact dependency version and confirm that callbacks are attached or resolved according to your application's policy.
