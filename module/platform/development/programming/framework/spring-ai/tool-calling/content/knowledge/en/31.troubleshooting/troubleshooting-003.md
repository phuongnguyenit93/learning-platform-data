# Tool Is Created as a Bean But Missing From Requests

A common situation when integrating Spring AI is that Spring Boot starts normally, the `@Component` or `@Bean` for the tool appears in `ApplicationContext`, yet the assistant still never calls the tool. In request traces, the tool definitions list is empty; sometimes the model answers from its own knowledge, and sometimes it returns a tool call that cannot be resolved. The problem is usually **not dependency injection**, but the boundary between **a bean created by Spring** and **a tool actually attached to the request sent to the model**.

In the `SPRING_AI_TOOL_CALLING` module, `@Tool`, `ToolCallback`, JSON schema, and `ToolContext` let an application expose and execute business capabilities. However, the model only sees definitions that the application registers for the given invocation. The application still owns choosing which tools may appear, checking permissions when callbacks run, handling errors, confirmation, and observing multi-round calls.

This lesson focuses on Spring AI **2.1.0** (differences in 1.x/2.0 are noted separately). The goal is evidence-based diagnosis from the Spring context to the request—distinguishing **not registered**, **not selected by the model**, and **selected but not executed**—and fixing it without enabling global tool resolution that introduces security risks.

## 1. Quick Takeaway: Having a Bean Does Not Mean the Tool Is Exposed

Consider this example:

```java
@Component
public class WeatherTools {

    @Tool(description = "Look up the temperature of a city")
    public String currentWeather(String city) {
        return "23 °C (simulated data)";
    }
}
```

And a client constructed like this:

```java
@Service
public class WeatherAssistant {

    private final ChatClient client;

    public WeatherAssistant(ChatClient.Builder builder) {
        this.client = builder.build();
    }

    public String answer(String question) {
        return client.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

`WeatherTools` may be a valid bean, but the second snippet **does not put that bean into `ChatClient`'s tool set**. `@Component` tells Spring to create the object; `@Tool` supplies metadata for Spring AI to build callbacks **when the object is passed through a registration mechanism**; neither annotation automatically adds the tool definition to every request.

Fix this in one of two primary ways: **register per turn** using `.tools(weatherTools)` or **register by default for a specific `ChatClient`** using `.defaultTools(weatherTools)`. The choice also depends on caller permissions and whether the tool is read-only or mutating.

## 2. Distinguish Four Verification Layers

| Layer | Question | How to Verify | What Fault Does It Indicate? |
|---|---|---|---|
| **Spring bean** | Does the object exist in `ApplicationContext`? | `getBean(...)` / injection | Component scan, profile, or condition error |
| **ToolCallback** | Does the object produce a valid tool definition? | `ToolCallbacks.from(bean)`, check `name` and `inputSchema` | Missing `@Tool`, wrong factory, broken schema |
| **Request tool set** | Is the tool attached to the right request/model call? | Check `ToolCallingChatOptions.getToolCallbacks()` before sending to model | Forgot `.tools`/`.defaultTools`, override, wrong client |
| **Execution path** | Did the model request the tool and did the loop run the callback? | `ChatResponse.hasToolCalls()`, spy callback, manager/trace | Model didn't select, advisor off, permission/limit/confirmation |

Diagnosis should proceed **from left to right**. If the request contains no tool definitions at all, editing the prompt with "You must call a tool" will not fix the root cause.

## 3. Tool Lifecycle Diagram

```mermaid
flowchart TD
    B[Spring @Component / @Bean] --> O[Tool object, ToolCallback, or Provider]
    O --> R{Registered on request?}
    R -->|No| X[Model receives no tool definition]
    R -->|Yes| SET[ChatClient defaultTools + tools / ChatModel options]
    SET --> M{Did model emit ToolCall?}
    M -->|No| N[Tool not called: check description/capability/prompt]
    M -->|Yes| ADV{ToolCallingAdvisor or manual loop?}
    ADV -->|No| RAW[Raw ToolCall only; callback not executed]
    ADV -->|Yes| MAN[ToolCallingManager resolves tool]
    MAN --> P{Policy / confirmation / limit?}
    P -->|Stop| PAUSE[Awaiting approval, denied, or limit exceeded]
    P -->|Allow| E[ToolCallback → Business service]
    E --> AUDIT[Check permissions, record result, audit]
```

This diagram does not imply Spring Boot automatically scans every `@Tool` bean and adds it to `ChatClient`. A tool can **exist in the resolver** and still **not be permitted to appear or execute** on a request because fallback is disabled by default.

## 4. Step 1 — Confirm the Bean Is in the Right ApplicationContext

If Spring fails to create the bean, there is nothing to attach to a request. Common reasons:

- The class is outside Spring Boot's component scan.
- Missing `@Component` / `@Service` / `@Configuration` or corresponding `@Bean` declaration.
- `@Profile`, `@ConditionalOnProperty`, or `@ConditionalOnClass` is not satisfied.
- A test slice context does not load the bean the way the production context does.
- Two distinct `ApplicationContext` instances exist: parent/child, test context, or separate deployment modules.
- The bean is wrapped in a proxy or factory object of a different type than what you are looking up.

Verifying via injection is stronger than inferring from a "Created bean" log:

```java
@SpringBootTest
class WeatherToolsBeanTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void weatherToolObjectExists() {
        assertThat(applicationContext
                .getBeansOfType(WeatherTools.class))
                .isNotEmpty();
    }
}
```

Having the bean **only proves dependency injection succeeded**. Do not stop diagnosis here; continue checking callbacks and request tools.

## 5. Step 2 — Is There Actually a `@Tool` Method?

A Spring-managed class is not automatically a tool. For example:

```java
@Component
class CustomerService {
    public CustomerInfo getCustomer(String customerId) {
        return repository.find(customerId);
    }
}
```

This method is a regular business service; to expose it declaratively, place `@Tool` on an appropriate wrapper:

```java
@Component
public class CustomerLookupTools {

    private final CustomerService customers;

    public CustomerLookupTools(CustomerService customers) {
        this.customers = customers;
    }

    @Tool(name = "get_customer",
          description = "Read-only lookup of a single customer in the current tenant.")
    public CustomerView getCustomer(
            @ToolParam(description = "Customer ID") String customerId,
            ToolContext context) {

        String tenantId = requireTrustedTenant(context);
        return customers.getCustomerForTenant(tenantId, customerId);
    }
}
```

`CustomerService`, `CustomerView`, and `requireTrustedTenant` are illustrative application code. Never accept `tenantId` from model-generated JSON to self-grant permissions; `ToolContext` should carry server-authenticated data.

A `@Tool` method on a **different bean instance** not included in the object passed to `ToolCallbacks.from(...)` will not be exposed either.

## 6. Step 3 — Verify the Generated `ToolCallback`

Spring AI provides `ToolCallbacks.from(...)` to convert an object with `@Tool` methods into a `ToolCallback[]` array. This is an independent check you can run before calling a model:

```java
ToolCallback[] callbacks = ToolCallbacks.from(weatherTools);

assertThat(callbacks).hasSize(1);

assertThat(callbacks[0].getToolDefinition().name())
        .isEqualTo("currentWeather");

assertThat(callbacks[0].getToolDefinition().inputSchema())
        .contains("city");
```

`weatherTools` must be the exact injected bean. If the callback count is 0 or the factory throws an error, check the annotation, the object passed in, method signatures, and the Spring AI version. When there are multiple `@Tool` methods, each method becomes a corresponding callback.

Some failures surface only when the callback factory builds the schema: do not blame the model or provider for everything. Check errors at **callback creation time** before attempting a request.

## 7. Three Ways to Express Tools, One Registration Point

Spring AI 2.1 supports these input types:

| Type | Example | How to Pass to ChatClient |
|---|---|---|
| Object with `@Tool` methods | `WeatherTools` | `.tools(weatherTools)` |
| Explicitly built `ToolCallback` | `FunctionToolCallback` / `MethodToolCallback` | `.tools(weatherCallback)` |
| `ToolCallbackProvider` | Provider returning callback array | `.tools(provider)` |
| Combined arrays/collections | Multiple objects and callbacks | `.tools(readTools, provider, callback)` |

`.tools(...)` and `.defaultTools(...)` accept these corresponding types. Not every tool has to be an annotated method: if tools are generated dynamically or represent external services, a provider or callback may fit better.

However, **registering as a bean** and **attaching to a request** remain two separate steps even when callbacks exist.

## 8. Fix Option A: `.tools(...)` Per Request

Use this when per-request permissions or use cases determine the available catalog:

```java
@RestController
class WeatherController {

    private final ChatClient chatClient;
    private final WeatherTools weatherTools;

    WeatherController(
            ChatClient.Builder builder,
            WeatherTools weatherTools) {
        this.chatClient = builder.build();
        this.weatherTools = weatherTools;
    }

    @GetMapping("/weather")
    String ask(@RequestParam String city) {
        return chatClient.prompt()
                .user("What is the temperature in " + city + "?")
                .tools(weatherTools)
                .call()
                .content();
    }
}
```

Here the object is injected by Spring and **attached directly to the request**. If a request goes through a different code branch that omits `.tools(weatherTools)`, the model in that branch still has no definition.

Advantage: easy to enforce allowlists, per-request permissions, and tenant filtering; avoids exposing write tools unnecessarily. Write tools must still re-verify authorization inside the callback/service rather than relying solely on the attached catalog.

## 9. Fix Option B: `.defaultTools(...)` When Building `ChatClient`

If a tool genuinely belongs in **every request of a specific `ChatClient`**, register it on the builder:

```java
@Configuration(proxyBeanMethods = false)
class AssistantClientConfiguration {

    @Bean
    ChatClient weatherChatClient(
            ChatClient.Builder builder,
            WeatherTools weatherTools) {

        return builder
                .defaultTools(weatherTools)
                .build();
    }
}
```

`WeatherTools` must still be a valid bean or object; however, the decisive step is `defaultTools(weatherTools)`. Requests built from `weatherChatClient` will include that tool without repeating `.tools(...)`.

**Do not put dangerous write tools into `defaultTools`.** If you have `cancelOrder`, `transferMoney`, or `grantRole`, attach them only in qualifying requests or workflows. A client shared across multiple actors should not carry destructive defaults that cannot be separated by permissions.

## 10. `.tools()` Adds to `.defaultTools()`, Rather Than Replacing It

In Spring AI 2.1's `ChatClient`, request-level `.tools(...)` **appends** to client defaults. For example:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultTools(publicFaqTools)
        .build();

String answer = client.prompt()
        .user(question)
        .tools(orderLookupTools)
        .call()
        .content();
```

The effective list for this request is the **union** of both groups. Do not think `.tools(orderLookupTools)` means "clear all defaults and keep only the order tool." This is critical for access control: a write tool in defaults could still be exposed on a read-only request.

Conversely, if a developer builds **another** `ChatClient.builder(chatModel).build()` in a controller instead of injecting the configured `client` bean above, the defaults from the configured client do not carry over to the new instance.

## 11. Multiple `ChatClient` Instances: Configured the Right Client, Called the Wrong Instance

A frequent bug:

```java
@Bean
ChatClient orderClient(
        ChatClient.Builder builder,
        OrderTools orderTools) {
    return builder.defaultTools(orderTools).build();
}
```

Yet the handler writes:

```java
public OrderController(ChatModel chatModel) {
    this.client = ChatClient.create(chatModel); // Different client, without orderTools
}
```

The Spring context holds the `orderClient` bean, yet requests go through `ChatClient.create(...)`, bypassing that bean. The fix is to inject the **right instance**:

```java
public OrderController(@Qualifier("orderClient") ChatClient client) {
    this.client = client;
}
```

When multiple `ChatClient` or `ChatModel` beans exist, use `@Qualifier`, constructor injection, and an integration test on the **actual request path** to prove which client is used. Do not merely assert that the bean exists in configuration.

## 12. Auto-Configured `ChatClient.Builder` vs. Manually Created Builders

Spring Boot may provide a prototype-scoped `ChatClient.Builder`. A builder injected into a controller does not automatically inherit tools from every `@Component` in the application.

The following are **not equivalent**:

```java
// Builder may include Spring Boot autoconfiguration/customizers.
ChatClient clientA = injectedBuilder
        .defaultTools(weatherTools)
        .build();

// Builder created directly from ChatModel; does not inherit clientA's tools.
ChatClient clientB = ChatClient.builder(chatModel).build();

// Also a brand-new client; does not inherit clientA's defaultTools.
ChatClient clientC = ChatClient.create(chatModel);
```

When creating multiple clients for multiple models/providers, `ChatClientBuilderConfigurer` can help retain customizers and observability from Spring Boot auto-configuration. Yet **even with customizers applied**, the tool set still needs to be registered on the appropriate client/request per policy.

## 13. `ToolCallback` Bean: Present in Resolver Does Not Mean Present in Request

Another variation:

```java
@Configuration
class WeatherToolConfiguration {

    @Bean
    ToolCallback currentWeatherTool(WeatherService weatherService) {
        return FunctionToolCallback.builder(
                    "currentWeather",
                    weatherService::getWeather)
                .description("Look up weather by city")
                .inputType(WeatherRequest.class)
                .build();
    }
}
```

A `ToolCallback` bean may be added to `StaticToolCallbackResolver` auto-configured by Spring Boot. Yet Spring AI 2.1 **does not automatically attach all callback beans to every `ChatClient` request**. You still need:

```java
@Bean
ChatClient weatherChatClient(
        ChatClient.Builder builder,
        ToolCallback currentWeatherTool) {

    return builder.defaultTools(currentWeatherTool).build();
}
```

The same applies to `ToolCallbackProvider` beans: a provider can supply callbacks, yet unless attached to a request or `ChatClient`, the model will not see them automatically.

## 14. `ToolCallbackProvider` Does Not Exempt You From Registration

When tools are created by a provider:

```java
@Bean
ToolCallbackProvider reportingProvider(ToolCallback reportCallback) {
    return ToolCallbackProvider.from(reportCallback);
}

@Bean
ChatClient reportingClient(
        ChatClient.Builder builder,
        ToolCallbackProvider reportingProvider) {

    return builder.defaultTools(reportingProvider).build();
}
```

`ToolCallbackProvider.getToolCallbacks()` returns a callback array. To diagnose the actual tool count, inspect it:

```java
ToolCallback[] provided = reportingProvider.getToolCallbacks();

assertThat(provided)
        .extracting(c -> c.getToolDefinition().name())
        .contains("generateReport");
```

In this example, `reportCallback` must genuinely have the tool name `generateReport`; the assertion passes only if the fixture builds that callback. If the provider returns an empty array due to configuration or connection issues, successfully injecting the provider still does not prove tools are available.

## 15. Spring AI 2.x Differs From Legacy `Function` Beans

An older Spring AI 1.x example might look like:

```java
@Bean
Function<WeatherRequest, WeatherResponse> weatherFunction() {
    return weatherService::getWeather;
}
```

Legacy code then relied on the bean name so the model could invoke it via `toolNames(...)` or Spring-bean function resolution. Starting in Spring AI 2.0+, the old `SpringBeanToolCallbackResolver` and `toolNames()` were removed. A bare `Function` bean **does not automatically become a `ToolCallback`** on a request.

Migrate to an explicit callback:

```java
@Bean
ToolCallback weatherTool(WeatherService service) {
    return FunctionToolCallback.builder(
                "currentWeather",
                service::getWeather)
            .description("Check weather for a city")
            .inputType(WeatherRequest.class)
            .build();
}
```

Then attach `.tools(weatherTool)` or `.defaultTools(weatherTool)`. When migrating, follow version-matched documentation; do not try to "fix" it by bringing back `defaultFunctions(...)` / `functions(...)` / `toolNames(...)` from 1.x examples.

## 16. Direct `ChatModel` Is Not Equivalent to `ChatClient`

If the application uses the low-level API:

```java
ChatResponse response = chatModel.call(
        new Prompt("Hanoi weather?"));
```

Then no tool list is attached unless `ChatModel` has appropriate model default options. Even if the model returns a tool call, in Spring AI 2.x direct `ChatModel` **does not run callbacks automatically**.

To send definitions, use `ToolCallingChatOptions`:

```java
ToolCallback[] callbacks = ToolCallbacks.from(weatherTools);

ToolCallingChatOptions options =
        ToolCallingChatOptions.builder()
                .toolCallbacks(callbacks)
                .build();

Prompt prompt = new Prompt("Hanoi weather?", options);
ChatResponse response = chatModel.call(prompt);

if (response.hasToolCalls()) {
    // Application must invoke ToolCallingManager and handle history/loop itself.
}
```

This illustrates the common options interface; some providers implement provider-specific options types, so verify the builder/options type used by your provider. Do not infer from a model returning a tool call that `ChatModel.call(...)` already executed the tool.


## 17. Override Semantics in `ChatModel` Can Make Tools "Disappear"

`ChatClient` and `ChatModel` have different semantics when combining default tools with request tools:

| API | Default Configuration | Per-Request Configuration | Effective Tools |
|---|---|---|---|
| `ChatClient` | `.defaultTools(a)` | `.tools(b)` | `a + b` |
| `ChatModel` | Model default `toolCallbacks(a)` | Request options `toolCallbacks(b)` | **`b` replaces `a`** |
| `ChatModel` | Model default has tools | Request does not override options | May use model defaults |
| `ChatModel` | Model default has tools | Request overrides other options | Verify exact options/provider semantics |

Example:

```java
// Suppose the model has 5 default tool callbacks.
// When passing the request options below:
ToolCallingChatOptions requestOptions =
        ToolCallingChatOptions.builder()
                .toolCallbacks(ToolCallbacks.from(orderTools))
                .build();

ChatResponse response = chatModel.call(
        new Prompt("Look up order", requestOptions));
```

By contract, the model sees only the tool callbacks from `requestOptions`, **not plus the 5 default tools**. If you want to preserve both groups when using `ChatModel`, merge the lists explicitly before building request options.

This is an easily missed cause of "the bean exists, model defaults exist, yet the tool vanished on this turn" when switching from `ChatClient` to the low-level API.

## 18. Do Not Put `ToolCallback` Only in Prompt Text and Expect a Schema

A tool definition is metadata/options sent to the provider, not merely prose inside a `SystemMessage`.

The following **is not equivalent to registering a tool**:

```java
ChatClient client = ChatClient.create(chatModel);

String answer = client.prompt()
        .system("You have a currentWeather(city) tool. Use it when needed.")
        .user("Da Nang weather?")
        .call()
        .content();
```

The model might mention the tool name in text, yet the provider **receives no tool definition with a corresponding JSON Schema**. The right way:

```java
String answer = client.prompt()
        .system("If you need the latest weather, use the provided tool.")
        .user("Da Nang weather?")
        .tools(weatherTools)
        .call()
        .content();
```

The prompt guides tool choice; it does not alter the API tool contract sent to the provider.

## 19. An MCP Server Tool Does Not Automatically Appear in `ChatClient`

The Spring AI MCP client provides beans such as `SyncMcpToolCallbackProvider` or `AsyncMcpToolCallbackProvider`. Having these beans exist and connect to an MCP server **does not mean MCP tools appear automatically in every `ChatClient`**.

Explicit declaration example:

```java
@Bean
ChatClient mcpChatClient(
        ChatClient.Builder builder,
        SyncMcpToolCallbackProvider mcpToolProvider) {

    return builder.defaultTools(mcpToolProvider).build();
}
```

Or supply it only to appropriate requests:

```java
String answer = chatClient.prompt()
        .user(question)
        .tools(mcpToolProvider)
        .call()
        .content();
```

Spring AI 2.1 does not automatically push MCP providers into the default `StaticToolCallbackResolver` because listing tools from remote servers could trigger network round-trips at startup. Therefore, if "the MCP client connects successfully yet the model sees no tools," check **whether the provider is actually attached to the request** and **which callbacks the remote provider returns** before blaming the model.

If the MCP server is not ready or the tool catalog is filtered by connection/permissions, `getToolCallbacks()` may return empty or throw an error. Do not treat the mere existence of an MCP bean as proof that remote tools are callable.

## 20. Do Not Confuse MCP Server Auto-Registration With the MCP Client Consumer

Two different paths:

- **MCP server starter** may discover `ToolCallback` beans or `ToolCallbackProvider` beans to **expose tools to MCP clients**.
- **An application using `ChatClient` to call a model** must attach the providers/callbacks that the request's model is allowed to see.

A tool successfully published by an MCP server does not automatically become usable in another application's `ChatClient`. You need an MCP client connection and callbacks registered along the consuming application's request path.

When diagnosing, identify the exact path: "Spring bean → MCP server" or "MCP client provider → `ChatClient` → model." Using `ToolCallback` in both places does not eliminate request-level configuration.

## 21. `ToolSearchToolCallingAdvisor` Intentionally Omits the Full Catalog Initially

A special case: beans and callbacks are registered, yet the **first model request** trace shows only `toolSearchTool`.

If the application enables `ToolSearchToolCallingAdvisor`, this may be **by design**, not a bug. Under progressive tool disclosure:

1. The advisor indexes tools by session.
2. The first model turn exposes only the `toolSearchTool` search tool.
3. The model requests a search for a capability.
4. `ToolIndex` returns matching definitions.
5. The advisor injects discovered tools into the subsequent turn.
6. Only then does the model invoke the business callback.

If the model fails to find the tool after searching, inspect session ID, index strategy, query, tool name/description, top-K, permissions, and cache/eviction. **Do not enable resolver fallback to fix retrieval failures**, because doing so can allow executing tools outside the request allowlist.

## 22. `ToolCallbackResolver` Fallback Is Disabled by Default

Spring AI 2.1 includes `ToolCallbackResolver` to look up callbacks by name. Spring Boot typically configures `StaticToolCallbackResolver` from `ToolCallback` beans and `ToolCallbackProvider` beans (excluding MCP providers to avoid eager remote discovery).

However, since Spring AI **2.0.1**, falling back to execute tools absent from the request **defaults to false**:

```yaml
spring:
  ai:
    tools:
      resolution:
        fallback:
          enabled: false
```

When false, the model may execute only tools belonging to the request's callback set. Setting `true` can allow the manager to resolve a tool by name from the resolver **even though it was never attached to the request**. This is dangerous if the resolver contains tools that delete data, grant permissions, or transfer funds.

**This is not the right way to "put a bean into the model request."** Resolver fallback concerns **execution when the model calls a name missing from the request**—it does not generate tool definitions for the model to see. The proper fix remains attaching `.tools(...)`/`.defaultTools(...)` per policy.

## 23. Model Choosing Not to Call a Tool Differs From Model Not Knowing the Tool

Suppose you confirmed `ToolCallingChatOptions.getToolCallbacks()` includes `get_order_status`, yet the model replies "I don't have that information." Then diagnose **tool selection**, not bean registration.

Possible causes:

- The prompt does not genuinely require external data.
- Name/description is vague or overlaps another tool.
- Model/provider/endpoint does not support tool calling or expects a different format.
- Provider-side tool choice is configured to disable tools.
- Input schema is overly complex, invalid, or contains required fields for which the model has no input.
- Prompt/history leads the model to conclude no tool call is needed.
- A custom advisor altered options or tool lists between iterations.
- Under progressive disclosure, the model has not yet found the tool via `toolSearchTool`.

Compare these four signals:

| Signal | Where to Investigate |
|---|---|
| Tool list sent to model is **empty** | Wiring, client instance, options, and advisors |
| Tool list is **present**, yet `ChatResponse.hasToolCalls()==false` | Tool selection, model capabilities, prompt, schema |
| `hasToolCalls()==true`, callback count = 0 | Tool advisor/manager/confirmation/permission/limit |
| Callback count > 0, answer ignores result | History, result conversion, `returnDirect`, final model response |

Do not jump to concluding every "model did not call a tool" issue means Spring failed to create a bean.

## 24. `ToolCallingAdvisor` Disabled: Tool Is in Request Yet Never Runs

`ChatClient` in Spring AI 2.1 normally auto-registers `ToolCallingAdvisor`. If disabled, the model can still receive tool definitions and return raw tool calls, while the application must orchestrate execution itself.

Ways it can be disabled:

```yaml
spring:
  ai:
    chat:
      client:
        tool-calling:
          enabled: false
```

Or on a single request:

```java
ChatResponse raw = chatClient.prompt()
        .user("Check status of ORD-2048")
        .tools(orderTools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatResponse();

if (raw.hasToolCalls()) {
    // Callbacks have not run without a user-controlled loop.
}
```

This behavior is **intentional** for manual orchestration and evaluation. When facing "bean exists, tool call appears, no result observed," check advisor auto-registration and whether manual code invokes `ToolCallingManager.executeToolCalls(...)`.

Never run both the auto loop and a manual manager call on the same response, as that can cause double execution.

## 25. Tool Metadata: Name and Schema Determine Matching

`@Tool` defaults `name` to the method name. Tool names sent to a provider must be **unique within the tool set**. If two objects both define a `search` method or two callbacks share the same `name`, merging catalogs may be rejected or cause confusion.

Example using explicit business-domain naming:

```java
@Tool(name = "order_lookup",
      description = "Read-only lookup of a single order status in the current tenant.")
public OrderView lookup(String orderId, ToolContext context) {
    // ...
}
```

Discrepancies to check:

- Java method is `currentWeather`, yet `@Tool(name="getCurrentWeather")` changes the tool name.
- Model returns different casing or a legacy alias name.
- Input schema expects `city`, yet the model sends `location`.
- A method was renamed in deployment while conversation history still uses the old name.
- A programmatic `ToolCallback` was built with a name different from its bean name.
- The catalog combines two callbacks with colliding names from different providers.

**A bean name does not necessarily equal the tool name.** Inspect `callback.getToolDefinition().name()` directly instead of guessing from `@Bean("...")`.

## 26. Tools Created Conditionally or With Special Scope

Sometimes development works while test/prod fails:

| Condition | Symptom | Fix |
|---|---|---|
| `@Profile("dev")` | Production does not create the bean | Configure profiles; do not blindly enable dev tools in prod |
| `@ConditionalOnProperty` | Bean missing when property is unset | Check values, namespaces, and conditions |
| Package outside `@SpringBootApplication` scan | Bean not discovered | Move class into scanned package or add explicit scan |
| `@WebMvcTest` slice doesn't import config | Test context lacks tool bean | Use `@SpringBootTest` or import the needed bean |
| Request-scoped tool injected into singleton | Incompatible creation timing/lifetime | Use proper scope/proxy; pass request context separately |
| Lazy bean resolved after client built | Client built before tool object was attached | Build client with bean/provider or register per request |
| Client retrieved from a different context | Mismatched configuration | Inject the exact instance/context |

Do not use global fallback or scan the entire classpath as a default fix. A bean intentionally disabled by profile or security should not be bypassed just to make a tool appear.

## 27. Bean Exists, Yet `MethodToolCallback` Is Built Incorrectly

When using `MethodToolCallback` instead of `@Tool`, provide the right method and target object:

```java
Method method = ReflectionUtils.findMethod(
        WeatherTools.class, "currentWeather", String.class);

MethodToolCallback callback = MethodToolCallback.builder()
        .toolDefinition(ToolDefinitions.builder(method)
                .description("Look up weather by city")
                .build())
        .toolMethod(method)
        .toolObject(weatherTools)
        .build();
```

If an instance method lacks `toolObject(...)`, the callback cannot be invoked properly. Picking the wrong overload breaks schema or argument mapping. For dynamic tools, log the name, description, and JSON schema from the callback after building it.

`MethodToolCallback` still needs to be attached via `.tools(callback)` or `.defaultTools(callback)`. Having a valid target object bean does not replace that step.

## 28. In GraalVM Native Image, Being a Bean Has an Extra Meaning

Spring AI 2.1 documentation notes that when building a GraalVM native image, classes containing `@Tool` methods should be Spring beans (e.g., `@Component`); otherwise, you must declare reflection hints such as `@RegisterReflection(memberCategories = MemberCategory.INVOKE_DECLARED_METHODS)`.

This **does not reverse the request registration rule**. Being a Spring bean enables reflection metadata in native images, yet developers still must supply the tool object/callback to `ChatClient`/`ChatModel` options.

If the application works on the JVM yet a native binary fails to build callbacks, inspect AOT/reflection configuration and the native build before blaming the provider.

## 29. A Tool Result in Logs Does Not Prove the Tool Ran on This Request

With Session Memory or conversation history, a `ToolResponseMessage` from an earlier turn may exist in the prompt. That does not mean the callback ran again just now.

Likewise, the model might say "Last time I used get_order_status" based on context. Distinguish:

- **Historical tool call/result**: messages replayed for context.
- **Current model tool request**: an `AssistantMessage.ToolCall` in the new response.
- **Current callback dispatch**: actual manager/callback invocation during this request.
- **Business commit**: completed domain operation.

Never rely on text in history to conclude a tool is attached to the **new** request. Inspect the options on the new model invocation and callback spies for the current turn.

## 30. How to Inspect Tool Definitions in the Model's `Prompt`

A reliable test uses a fake `ChatModel` to capture the `Prompt` actually sent by `ChatClient`. The aim is to verify **request tools**, not whether the model decides to pick them.

```java
ChatModel model = mock(ChatModel.class);
when(model.call(any(Prompt.class))).thenReturn(
        new ChatResponse(List.of(
                new Generation(new AssistantMessage("No tool needed.")))));

ChatClient client = ChatClient.builder(model).build();

client.prompt()
        .user("Look up the current weather")
        .tools(weatherTools)
        .call()
        .content();

ArgumentCaptor<Prompt> captor = ArgumentCaptor.forClass(Prompt.class);
verify(model).call(captor.capture());

ChatOptions options = captor.getValue().getOptions();
assertThat(options).isInstanceOf(ToolCallingChatOptions.class);

List<ToolCallback> attached =
        ((ToolCallingChatOptions) options).getToolCallbacks();

assertThat(attached)
        .extracting(t -> t.getToolDefinition().name())
        .contains("currentWeather");
```

This is a unit/integration sketch using JUnit 5 + Mockito + AssertJ; imports are omitted. Because the mock model returns a final reply, the advisor runs no callbacks, focusing the check on the **tool set passed to the model**. Provider-specific options classes usually implement `ToolCallingChatOptions`; pick the right fake/provider adapter for your test.

Add a negative test too: call the same client **without** `.tools(weatherTools)` and without defaults, and assert the request's tool list excludes `currentWeather`. Avoid assuming a mock returning a nice answer proves tools were registered.


## 31. Testing `ChatClient`'s Additive Tool Behavior

To prevent regressions, use **two** tool callbacks with distinct names and verify both are present:

```java
ToolCallback weather = /* callback named currentWeather */;
ToolCallback faq = /* callback named getPublicFaq */;

ChatClient client = ChatClient.builder(fakeModel)
        .defaultTools(faq)
        .build();

client.prompt()
        .user("Give me the weather")
        .tools(weather)
        .call()
        .content();

ArgumentCaptor<Prompt> promptCaptor =
        ArgumentCaptor.forClass(Prompt.class);

verify(fakeModel).call(promptCaptor.capture());

ToolCallingChatOptions effective =
        (ToolCallingChatOptions) promptCaptor.getValue().getOptions();

assertThat(effective.getToolCallbacks())
        .extracting(c -> c.getToolDefinition().name())
        .contains("getPublicFaq", "currentWeather");
```

`weather` and `faq` are fixtures built with `FunctionToolCallback` or `ToolCallbacks.from`. The fake model returns an answer without tool calls. This test proves `ChatClient` merges defaults and request tools without needing a live model.

For `ChatModel` options, write the opposite test: request `toolCallbacks(weather)` **replaces** model defaults per the low-level contract.

## 32. Test Both "Tool Absent" and "Tool Not Executed"

Two tests produce callback count = 0 for different reasons:

**Test A — missing request registration:**

```java
ChatClient client = ChatClient.builder(fakeModel).build();

client.prompt()
        .user("Check latest weather")
        .call()
        .content();

assertThat(capturedToolNames()).doesNotContain("currentWeather");
verify(weatherService, never()).getWeather(any());
```

**Test B — registered, but execution loop disabled:**

```java
ChatResponse raw = client.prompt()
        .user("Check latest weather")
        .tools(weatherTools)
        .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false))
        .call()
        .chatResponse();

assertThat(capturedToolNames()).contains("currentWeather");
// If fake model deliberately returns a ToolCall:
assertThat(raw.hasToolCalls()).isTrue();
verify(weatherService, never()).getWeather(any());
```

`capturedToolNames()` is a test helper reading options from the captured `Prompt`, not a built-in Spring AI API. Test B requires scripting the fake model to return an `AssistantMessage.ToolCall`; if the fake returns plain text, `hasToolCalls()` is false even though the tool is registered.

Key distinction: **tool visibility** is separate from **tool execution**. Never look only at a callback spy and conclude the tool was absent from the request.

## 33. Tool Call Exists, Yet Manager Cannot Find the Callback

Suppose the raw response contains:

```json
{
  "id": "call_700",
  "type": "function",
  "name": "lookupWeather",
  "arguments": "{\\"city\\":\\"Ha Noi\\"}"
}
```

While `ToolDefinition.name()` is `currentWeather`. This is a **name mismatch**. Even though the `WeatherTools` bean exists, the manager can resolve tools only by matching name in the callback set (or via resolver fallback if intentionally enabled).

Check:

1. Tool names in the `Prompt` sent to the model.
2. `AssistantMessage.ToolCall.name()` returned by the model.
3. Actual tool names in the request's `ToolCallback[]`.
4. Catalog version, aliases, and tool descriptions.
5. Any custom tool renaming or index layer.
6. When calling the manager manually, whether the `Prompt` passed in has the exact tool options from the model call that emitted that tool call.

Do not fix this by randomly changing `name` on callbacks when paused replies or history still use the old contract; handle versions/aliases safely and never run a destructive tool on a mismatched name.

## 34. Read Logs at the Right Observation Points

A safe log structure:

```text
STARTUP:
  toolBeanPresent=true
  toolCallbackNames=[currentWeather, getPublicFaq]

REQUEST:
  traceRef=abc...
  chatClientRef=weather-assistant
  attachedToolCount=1
  attachedToolNames=[currentWeather]

MODEL:
  toolCallCount=0
  finishReason=STOP

EXECUTION:
  callbackAttemptCount=0
  businessEffectCount=0
```

From this data: the bean exists, the request has the tool, and the model **did not request** the tool. You cannot conclude "registration failed."

Another log:

```text
REQUEST:
  attachedToolCount=0
  attachedToolNames=[]
MODEL:
  toolCallCount=0
```

Conclusion: fix wiring/client/options first; prompt engineering will not fix the root cause.

Do not log raw tool arguments/results or prompts containing PII and secrets. `spring.ai.tool` observations normally appear **when a tool executes**; an absent span does not mean the tool was not sent to the model. Tracing can be sampled; the reliable place to verify the contract is a test capturing `Prompt`.

## 35. Diagnostic Checklist From Quick to Deep

| Step | Check | If It Fails |
|---|---|---|
| 1 | Is the bean in the right `ApplicationContext`? | Component scan/condition/profile/context |
| 2 | Does the object have a valid `@Tool` method or callback bean? | Add annotation / fix factory |
| 3 | Does `ToolCallbacks.from(bean)` produce expected names/schemas? | Fix metadata, method/signature |
| 4 | Does the handler call the configured `ChatClient` instance? | Constructor / `@Qualifier` / builder |
| 5 | Does the actual request pass `.tools(...)` or client have `.defaultTools(...)`? | Register properly on the request |
| 6 | Do runtime options replace model defaults? | Merge callbacks explicitly for `ChatModel` |
| 7 | Is Tool Search advisor active? | Check `toolSearchTool`/index/session |
| 8 | Does the real `Prompt` sent to the provider include tool definitions? | Capture `Prompt`/options at the model boundary |
| 9 | Did the model emit a `ToolCall`? | Check description, support, prompt/choice |
| 10 | Does `ToolCallingAdvisor` run automatically? | Check opt-out, property, custom advisor |
| 11 | Does manager resolve the exact name and allow execution? | Resolver, name collision, policy |
| 12 | Did callback return a result, error, or paused reply? | Exception processor, confirmation, limits |
| 13 | For write tools, are permissions and idempotency enforced? | Never simply "turn it on so it runs" |

Stepping through sequentially reduces the risk of confusing wiring, model selection, and execution issues. A "tool missing from model options" issue belongs to steps 4–8, not the business callback layer.

## 36. Three Real-World Diagnostic Examples

### 36.1. `OrderTools` Has `@Component`, Yet Controller Forgets `.tools()`

**Symptom:** `ApplicationContext.getBeansOfType(OrderTools.class)` returns a bean; the model gives only a generic answer, with no `get_order_status` tool definition.

**Cause:** The controller builds a client without `.defaultTools(orderTools)` and the request does not call `.tools(orderTools)`.

**Fix:** Inject `OrderTools` into the read-only workflow and register it per request; write a `Prompt`-capturing test ensuring `get_order_status` is present. Avoid registering `cancel_order` as a default if the same bean holds write methods; split tool providers or filter callbacks by permission.

### 36.2. `Function` Bean From a Spring AI 1.x Example

**Symptom:** `@Bean Function<WeatherRequest, WeatherResponse>` exists, yet the provider sees no tools. The developer searches for old `toolNames("weatherFunction")` code.

**Cause:** The bean-function name resolver API is no longer the registration mechanism in Spring AI 2.1.

**Fix:** Create a `FunctionToolCallback` bean with name, description, and input type, then pass `.tools(callback)`. Test both `callback.getToolDefinition()` and `Prompt.options`.

### 36.3. MCP Provider Connected, Yet Tools Not Discovered

**Symptom:** The MCP client bean is active, yet the first model request contains no MCP tools.

**Possible causes:** The provider was not attached to `ChatClient`, or the app enabled `ToolSearchToolCallingAdvisor` so the first turn only exposes `toolSearchTool`.

**Fix:** For standard usage, attach the provider via `.tools(mcpProvider)`/`.defaultTools(mcpProvider)`. For Tool Search, inspect index/session ID and the search round before expecting business tools. In all cases, never enable global execution fallback to pretend tools were exposed.

## 37. Anti-Patterns to Avoid

| Anti-Pattern | Why It Is Wrong | Alternative |
|---|---|---|
| "With `@Component`, every model sees the method" | Bean lifecycle ≠ tool registration | Explicit `.tools`/`.defaultTools` |
| "Put tool names into the system prompt" | No provider tool schema sent | Attach `ToolCallback` |
| "Set `fallback=true` to fix missing tools" | Can run destructive tools outside allowlist | Fix registration; keep fallback false |
| "Register all tools as defaults" | Exposes write tools and breaks least privilege | Per-request catalog by actor/workflow |
| "Test only checks bean existence" | Says nothing about request options | Capture `Prompt` and callback names |
| "Callback count=0 means tool is absent" | Model may not select it or advisor is off | Observe model tool calls and request tools separately |
| "`ToolCallbackProvider` bean auto-wires into `ChatClient`" | Providers must be attached explicitly | Inject provider into builder/request |
| "Call `ChatModel` and expect an auto loop" | 2.x does not auto-execute | `ChatClient` or manual manager |
| "Model defaults and request tools always merge" | True for `ChatClient`, false for `ChatModel` | Merge explicitly when using `ChatModel` |
| "MCP auto-config automatically sends tools to models" | MCP server/client have distinct roles | Verify provider→request wiring |
| "Trace lacks tool span so tool wasn't in request" | Tool spans occur on execution and sampling may drop them | Inspect options/definitions |
| "Use one bean for read and write tools everywhere" | Model may pick an inappropriate action | Separate providers/allowlists, auth & confirmation |

## 38. Pre-Confirmation Checklist for Fixes

- `@Tool` methods or `ToolCallback` definitions have accurate names, descriptions, and schemas.
- Bean is created by Spring in the **right** context/profile serving the request.
- Callback factory `ToolCallbacks.from(...)` or provider returns a non-empty list.
- Request handler uses the right configured `ChatClient` and `ChatClient.Builder`.
- `.tools(...)` or `.defaultTools(...)` is attached at the appropriately authorized layer.
- With multiple `ChatClient` beans, `@Qualifier` and routing tests are present.
- If calling `ChatModel` directly, request options contain callbacks and a manual loop owns execution.
- Differences between `ChatClient` additive tools and `ChatModel` overriding defaults are verified.
- Tool Search progressive disclosure is not mistaken for missing tools; index/session/search are configured properly.
- Global fallback is not used to bypass allowlists; property stays false unless reviewed by security.
- Model/provider supports tool calling and is not set to `none` tool choice by configuration.
- Tool/callback names are consistent with no duplicates or invalid schemas.
- Automatic `ToolCallingAdvisor` is not disabled unintentionally; if disabled, a manual manager is present.
- Fake `ChatModel` tests capturing `Prompt` prove definitions are sent.
- Callback spy tests prove execution happens only on tool calls permitted by policy.
- Write tools still enforce tenant, actor, state, confirmation, limits, and idempotency in the service.
- Telemetry logs only sanitized tool names/counts and correlation IDs, never secrets.
- After the fix, run regressions for both "tool present in request" and "dangerous tools excluded outside workflow."

## 39. References

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `@Tool`, `@ToolParam`, three callback types, `.tools`/`.defaultTools` registration, fallback, and MCP.
- [Spring AI 2.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): builder, `ToolCallingAdvisor` auto-registration, opt-out, and customizers across multiple models.
- [Spring AI 2.1 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html): tool callbacks in request options, override semantics, and manual loops.
- [Spring AI 2.1 — Tool Search Tool](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html): progressive tool disclosure, `toolSearchTool`, session index, and on-demand definition exposure.
- [Spring AI 2.1 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): changes from Spring AI 1.x/2.0, removal of `toolNames`/`SpringBeanToolCallbackResolver`, and updated tool invocation.
- [ToolCallingChatOptions Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/ToolCallingChatOptions.html): `getToolCallbacks()`, `getToolContext()`, and merge/validation helpers.
- [ToolCallbackProvider Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/ToolCallbackProvider.html): `getToolCallbacks()` contract and `from(...)` factory.

**Conclusion:** "Spring bean created" only proves the object exists in `ApplicationContext`; it **does not prove the tool was sent in the model request**. To fix accurately, follow the verification chain **bean → ToolCallback → request tool set → model tool call → manager/callback**, distinguishing `ChatClient` from `ChatModel` as well as Tool Search from MCP. Register tools explicitly where authorized, verify requests with fake models/captured `Prompt`, and enforce authorization/idempotency at the execution boundary—never enable broad fallback just to hide wiring mistakes.
