# Distinguishing Name-Based Resolution from Advertising Definitions to the Model

In Spring AI, finding a callback by name and sending a tool definition to the model are two separate tasks. `ToolCallbackResolver` helps the application locate an executable implementation given a tool name. `ToolDefinition` describes a tool using a name, description, and JSON Schema so the model knows which tools are available, when to call them, and what structure to use for arguments.

These two tasks are related, not interchangeable. An application can resolve a callback without having included its definition in the request to the model. Conversely, the model can receive a tool definition whose corresponding callback has not been registered or cannot be resolved at execution time. Understanding this boundary helps design a controllable tool calling flow, especially when the tool catalog varies by user, tenant, or task.

This lesson presents the general concepts, then contrasts the Spring AI 1.0.x API with the resolution fallback mechanism in Spring AI 2.0.

## After This Lesson, You Can

- Explain the contents of `ToolDefinition` and its role in requests sent to the model.
- Distinguish `ToolCallbackResolver.resolve(toolName)` from supplying tool definitions to the model.
- Describe the flow from selecting tools, advertising definitions, receiving a tool call, to executing a callback.
- Understand how `toolNames(...)` in Spring AI 1.0.x resolved function beans by name.
- Understand Spring AI 2.0's resolution fallback mechanism and why it is disabled by default.
- Choose between explicit callback registration, dynamic resolution, and custom registries.
- Control permissions, tool scope, and test both stages.

## Two Concepts: ToolDefinition and ToolCallbackResolver

### ToolDefinition: The Definition Sent to the Model

`ToolDefinition` is the contract describing a tool as seen by the model. It consists of three parts:

| Component | Meaning | What the Model Uses It For |
|---|---|---|
| `name` | Unique identifier within the request's tool set | Selecting the tool and naming it in the tool call |
| `description` | Description of the action and purpose | Deciding when to call the tool |
| `inputSchema` | JSON Schema of input parameters | Generating properly structured JSON arguments |

Example of defining a weather lookup tool:

~~~java
ToolDefinition definition = ToolDefinition.builder()
        .name("currentWeather")
        .description("Look up the current weather by city name")
        .inputSchema("""
                {
                  "type": "object",
                  "properties": {
                    "location": {
                      "type": "string",
                      "description": "City name to look up"
                    }
                  },
                  "required": ["location"]
                }
                """)
        .build();
~~~

This definition is information sent to the model in a chat request. It does not itself contain executable Java code. Based on the definition, the model can return a tool call named `currentWeather` with JSON arguments such as:

~~~json
{
  "location": "Da Nang"
}
~~~

The model does not inspect Spring beans, invoke Java methods directly, or access `ApplicationContext`. The model only sees the definitions included in the request by the application.

### ToolCallbackResolver: Finding the Implementation on the Application Side

`ToolCallbackResolver` is a server-side abstraction used to locate a `ToolCallback` from a tool name:

~~~java
public interface ToolCallbackResolver {

    @Nullable
    ToolCallback resolve(String toolName);
}
~~~

The result of `resolve("currentWeather")` is an executable callback, or `null` if the resolver finds no matching tool. A callback provides both `ToolDefinition` and execution logic:

~~~java
public interface ToolCallback {

    ToolDefinition getToolDefinition();

    ToolMetadata getToolMetadata();

    String call(String toolInput);

    String call(String toolInput, ToolContext toolContext);
}
~~~

The resolver is not content sent to the model. It is an internal mechanism that helps the application locate an implementation. Depending on configuration, a resolver may look up callback beans, an internal registry, or a custom tool source.

### Key Differences to Remember

| Question | ToolDefinition | ToolCallbackResolver |
|---|---|---|
| Where does it live? | Inside the chat request sent to the model | Inside the Spring application |
| What does it contain? | Name, description, schema | Rules for locating an executable callback |
| Primary input | Built from a tool/callback or custom definition | Tool name |
| Result | Information for the model to decide and construct arguments | A `ToolCallback` or not found |
| Does it execute business logic? | No | Not directly; the resolved callback executes |
| Does it enforce permissions? | No | Does not grant permissions; the app/service must verify |

The tool name appears on both sides but serves different roles. `ToolDefinition.name()` is the name the model uses when requesting a tool call; `resolve(name)` uses that same name as a lookup key to find the callback in the application.

## Complete Flow: From Definition to Execution

A typical tool calling flow has two stages: exposing capabilities to the model and handling tool call requests returned by the model.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Resolver as ToolCallbackResolver
    participant Model as Model
    participant Manager as ToolCallingManager
    participant Callback as ToolCallback
    participant Service as Business Service

    App->>Resolver: resolve("currentWeather")
    Resolver-->>App: ToolCallback
    App->>Model: Chat request + ToolDefinition
    Note over Model: Model sees name, description, inputSchema
    Model-->>App: Tool call: name + JSON arguments
    App->>Manager: Process tool call
    Manager->>Resolver: Look up callback by name (if needed)
    Resolver-->>Manager: ToolCallback
    Manager->>Callback: call(toolInput, toolContext)
    Callback->>Service: Invoke business logic
    Service-->>Callback: Result
    Callback-->>Manager: Tool result
    Manager-->>Model: Tool result (if not returnDirect)
    Model-->>App: Final answer
~~~

Not every implementation calls the resolver exactly twice as shown in the conceptual diagram. A callback may be resolved and placed into the request list ahead of time, then used directly at execution time. The core point is that definitions must be supplied to the model, and execution requests must map to a valid callback on the application side.

### Stage 1: Selecting and Providing Definitions

The application determines which tools fit the task, then provides the corresponding callbacks or definitions to the model. With a callback, Spring AI reads `ToolDefinition` from `getToolDefinition()`. When using dynamic names, the resolution mechanism can look up the callback to obtain its definition.

The model needs at least a name, description, and schema to understand how to use a tool. Sending only a string tool name without a definition/schema does not give the model enough information to know what the tool does or how to construct parameters.

### Stage 2: Handling Tool Calls

When the model returns a tool call, the application receives the tool name and JSON arguments. `ToolCallingManager` orchestrates execution. It locates the matching callback from the request's callback set or through the configured resolver mechanism, invokes the callback with input data and context, and handles the result.

The application is responsible for validating inputs and enforcing authorization. The fact that the model saw a definition does not prove the user is authorized to access the data or perform the action.

## Name-Based Resolution in Spring AI 1.0.x

In Spring AI 1.0.x, `ChatClient` supported `toolNames(...)` and `defaultToolNames(...)`. An application could supply tool names instead of passing `ToolCallback` instances directly. Spring AI used `ToolCallbackResolver` to find the corresponding callbacks.

The default configuration provided `DelegatingToolCallbackResolver`, delegating lookups to specific resolvers. Two common resolvers were:

| Resolver | Lookup Source | Resolved Name |
|---|---|---|
| `SpringBeanToolCallbackResolver` | Spring beans of type `Function`, `Supplier`, `Consumer`, `BiFunction` | Bean name |
| `StaticToolCallbackResolver` | Beans of type `ToolCallback` | `ToolDefinition.name()` |

### Example of a Function Bean Resolved by Name

Declare a function bean:

~~~java
@Configuration(proxyBeanMethods = false)
public class WeatherToolConfiguration {

    @Bean
    @Description("Look up the current weather by city name")
    Function<WeatherRequest, WeatherResponse> currentWeather(
            WeatherService weatherService) {
        return weatherService::getWeather;
    }
}
~~~

The default bean name is `currentWeather`. In Spring AI 1.0.x, you could pass that name to the request:

~~~java
String answer = chatClient.prompt()
        .user("What is the weather in Da Nang right now?")
        .toolNames("currentWeather")
        .call()
        .content();
~~~

On the application side, `SpringBeanToolCallbackResolver` found the function bean by name and built a matching callback. That callback supplied the definition to the model and executed the function when the tool call was processed. Thus, the name `currentWeather` served both as the backend lookup key and as the tool name in the definition received by the model.

### Example of a ToolCallback Bean Resolved by Definition Name

You can declare an explicit callback bean:

~~~java
@Configuration(proxyBeanMethods = false)
public class WeatherCallbackConfiguration {

    @Bean
    ToolCallback currentWeatherCallback(WeatherService weatherService) {
        return FunctionToolCallback
                .builder("currentWeather", weatherService::getWeather)
                .description("Look up the current weather by city name")
                .inputType(WeatherRequest.class)
                .build();
    }
}
~~~

The Spring bean name is `currentWeatherCallback`, while the tool name in the definition is `currentWeather`. With `StaticToolCallbackResolver`, the lookup key is `ToolDefinition.name()`, which is `currentWeather`.

This example shows that the bean name and tool name can differ. When designing a registry, make sure which type of name your resolver uses.

### toolNames Does Not Merely Send Names to the Model

Phrasing this as "sending tool names to the model" is misleading. In Spring AI 1.0.x, `toolNames(...)` was how the application instructed the framework to resolve those names into callbacks. From the resolved callbacks, Spring AI extracted `ToolDefinition` objects to include in the request. The model received tool definitions—not a promise that the server had a bean with a similar name.

If a name fails to resolve, the application cannot supply a valid callback to handle the call. If the definition is omitted from the request, the model lacks formal schema and purpose information for the tool.

## Providing Callbacks Directly: No Name Resolution Needed

If the application already holds the callback, it can pass it directly to `ChatClient`:

~~~java
ToolCallback weatherTool = FunctionToolCallback
        .builder("currentWeather", weatherService::getWeather)
        .description("Look up the current weather by city name")
        .inputType(WeatherRequest.class)
        .build();

String answer = chatClient.prompt()
        .user("What is the weather in Da Nang right now?")
        .toolCallbacks(weatherTool)
        .call()
        .content();
~~~

In this approach, the callback already contains both the definition and the execution logic. The application does not need to resolve a name in a registry for that request. Spring AI extracts the definition from the callback and sends it to the model; when the model requests a tool call, the callback is already attached to the request.

Providing callbacks directly works well when:

- The tool set is small and known where the request is constructed.
- You want clarity about which callbacks are granted for a given task.
- You want to avoid relying on string names and a global resolver.
- You need to select callbacks per user or tenant before sending the request.

In Spring AI 2.x, the standard API on `ChatClient` is `.tools(...)`, accepting objects with `@Tool` methods, `ToolCallback` instances, or appropriate providers. This explicit registration style replaces the 1.x pattern of function beans resolved via `toolNames(...)`.

## Spring AI 2.0: Resolution Fallback Is Not Definition Advertising

Spring AI 2.0 changed how function beans are resolved. `SpringBeanToolCallbackResolver` and the `toolNames(...)` API for resolving `Function`, `Supplier`, `Consumer`, and `BiFunction` beans by name were removed. Function-style tools must be registered explicitly as `ToolCallback` instances, typically via `FunctionToolCallback`.

However, `ToolCallbackResolver` still plays a role in callback resolution. Spring AI 2.0 offers a resolution fallback option:

~~~properties
spring.ai.tools.resolution.fallback.enabled=true
~~~

By default, this property is `false`. When enabled, if the model requests a tool not in the callback list attached to the request, `ToolCallingManager` can use `ToolCallbackResolver` to find the callback by name and execute it.

This is an execution-time fallback mechanism. It does not mean Spring AI automatically advertises every tool known to the resolver to the model. The two concerns remain separate:

- **Advertising definitions:** placing `ToolDefinition` into the request so the model knows the tool and its schema.
- **Resolution fallback:** if the model returns a tool name absent from the request's callback list, the backend can look up the callback by name to execute it.

If a tool has not been advertised, the model lacks the formal schema to build valid arguments. If the model still emits that name because of the prompt or another source of context, fallback can allow the backend to execute the callback. That is why fallback requires extra caution.

### Risks When Enabling Fallback

Spring AI documentation warns that when fallback is enabled, any tool accessible through the resolver becomes eligible for execution if the model requests the matching name, regardless of which tools the request attached. This can widen execution privileges beyond the tool set the application intended to grant for the request.

Never enable fallback simply to "make tools find themselves." Consider it only when:

- The resolver contains strictly policy-bounded tools.
- The application verifies permissions inside the callback or service on every execution.
- Resolvable tool names are explicitly controlled.
- High-impact tools require confirmation and loop safeguards.
- Logging and tests cover both resolved and unresolved name cases.

In most applications, attaching callbacks explicitly per request is easier to control. If you need a dynamic registry, design the resolver as a controlled execution boundary rather than treating it as a safe public catalog by default.

## Side-by-Side Example of the Paths

Suppose an application has an account lookup tool `getAccountSummary`.

**Approach A: Advertise definition and attach callback explicitly**

~~~java
ToolCallback accountTool = FunctionToolCallback
        .builder("getAccountSummary", accountService::getSummary)
        .description("Look up account information that the current user is permitted to view")
        .inputType(AccountLookupRequest.class)
        .build();

chatClient.prompt()
        .user("Show me the status of account AC-102")
        .toolCallbacks(accountTool)
        .call()
        .content();
~~~

The callback carries both the definition and the logic. The definition is sent to the model; the callback is attached to the request for execution. No name resolver is needed on this path.

**Approach B: Name-based resolution in Spring AI 1.0.x**

~~~java
@Bean
@Description("Look up account information that the current user is permitted to view")
Function<AccountLookupRequest, AccountSummary> getAccountSummary(
        AccountService accountService) {
    return accountService::getSummary;
}

// Where ChatClient is called:
chatClient.prompt()
        .user("Show me the status of account AC-102")
        .toolNames("getAccountSummary")
        .call()
        .content();
~~~

The application passes the bean name to the request API. Spring AI uses the resolver to find the function bean, construct a callback, and extract its definition to send to the model. The callback invokes the function when a tool call arrives.

**Approach C: Resolution fallback in Spring AI 2.0**

In 2.0, the application registers callbacks explicitly in a registry. If fallback is enabled, the model could request a tool not attached directly to the request, and the resolver can locate the callback for execution. Still, fallback is no substitute for providing the definition the model needs. If the model must use a tool reliably, supply its definition through the request.

## Does Advertising a Definition Mean Granting Execution Permission?

No. Placing a `ToolDefinition` in a request only informs the model of the tool's name, purpose, and schema. It does not authenticate the user or authorize data access. Even if a callback is attached to the request, the callback or business service can still reject the operation after checking permissions or requiring confirmation. If no matching callback exists and resolution fallback is unavailable, the tool call cannot execute successfully.

A definition alone cannot perform business logic. Do not advertise a tool for which the application has no handler, because the model might request an unimplemented action and break the conversation flow. Conversely, do not let the resolver widen executable tools beyond the policy used to decide which definitions were sent.

In multi-tenant or role-based systems, build the callback/definition list after resolving the user context. For example, a support agent may be allowed to view order status but not invoke a refund tool. Omitting the refund definition from the request limits what the model sees; the refund service must still enforce permissions in case the callback is reachable through another path. If using fallback, enforce authorization directly inside the callback/service because a tool name may resolve even when the callback is absent from the request list.

## Testing the Two Responsibilities Separately

A test confirming the resolver succeeds does not prove the model received the definition. Likewise, a test verifying the definition is in the request does not prove the callback executes properly. Verify each separately:

| Test | Question to Answer | Evidence |
|---|---|---|
| Tool definition | What name, description, and schema are given to the model? | Inspect `ToolDefinition` attached to the request |
| Name resolution | Which callback does the resolver return for this name? | Verify `resolve(name)` and the returned callback |
| Callback execution | How is JSON input processed? | Invoke callback with a fixture and assert output |
| Request scope | Which tools are actually supplied to the request? | Inspect merged default/runtime tool list for your version |
| Authorization | Is the user permitted to perform the operation? | Test permissions in callback/service with different users and tenants |
| Resolution fallback | Are tools outside the callback list resolved? | Test fallback disabled and enabled, verifying allowed scope |

Example checking callback definition and resolver:

~~~java
@Test
void shouldExposeDefinitionAndResolveCallback() {
    ToolCallback callback = toolCallbackResolver.resolve("currentWeather");

    assertThat(callback).isNotNull();
    assertThat(callback.getToolDefinition().name())
            .isEqualTo("currentWeather");
    assertThat(callback.getToolDefinition().description())
            .contains("weather");
    assertThat(callback.getToolDefinition().inputSchema())
            .contains("location");
}
~~~

This is an illustrative example; the test context must configure the corresponding resolver and callback bean. To verify definitions actually sent to the model, use a mock `ChatModel` or mock API client and inspect the tool definitions in the request. To verify execution, invoke the callback directly with JSON fixtures or run tests through `ToolCallingManager`.

## Common Mistakes

- **Treating a tool name as a definition:** a name provides neither description nor schema. The model needs the full definition to know when and how to call the tool.
- **Treating the resolver as the tool broadcaster:** the resolver looks up callbacks on the backend; it is not prompt content automatically sent to the model.
- **Treating `ToolDefinition` as an implementation:** a definition only describes; the application needs a corresponding executable callback.
- **Assuming a resolved callback implies user authorization:** the resolver only locates an implementation. Permissions must be checked in the application/service.
- **Enabling fallback as a substitute for supplying tools:** 2.0 fallback is an execution safeguard/fallback mechanism, not a way to advertise schemas.
- **Letting fallback see all callback beans:** the model might invoke tools outside the request's intended scope. Scope the resolver and enforce permissions.
- **Using 1.x `toolNames` in Spring AI 2.0:** this API and `SpringBeanToolCallbackResolver` were removed. Convert function beans into explicit `ToolCallback` instances.
- **Testing only resolution or only schemas:** each test verifies a different responsibility. Test definition, resolution, and callback execution.

## Checklist Before Implementing Dynamic Resolution

- [ ] Identified the exact Spring AI version and used its matching API.
- [ ] Every advertised tool has a clear name, description, and input schema.
- [ ] The definition set is selected per task, user, and tenant.
- [ ] Every tool definition has a corresponding executable callback.
- [ ] The resolver looks up only callbacks permitted by the application.
- [ ] Distinguished bean names from `ToolDefinition.name()`.
- [ ] Avoided confusing name-based resolution with advertising definitions to the model.
- [ ] If using 2.0 resolution fallback, assessed risks and constrained the resolver.
- [ ] Business services still enforce permissions at execution time.
- [ ] Tests exist for definition, resolution, execution, request scope, and authorization.

## Design Takeaways

`ToolDefinition` answers the question: "Which tools does the model know about, and with what data should it call them?" `ToolCallbackResolver` answers the question: "Which implementation does the application look up when it receives this tool name?" The model needs definitions to select tools and construct arguments; the backend needs callbacks to execute them.

In Spring AI 1.0.x, `toolNames(...)` instructed the framework to resolve names into callbacks and include those callbacks' definitions in the request. In Spring AI 2.0, the name-resolved function bean pattern was removed; resolution fallback is off by default and serves purely as an execution-time callback lookup. Advertise the right definitions, attach the appropriate callbacks to requests, and keep authorization checks inside your business services.

## References

- [Spring AI 1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI Current Reference — Tool Calling and Tool Resolution](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI Upgrade Notes — Tool Calling 1.x to 2.0](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
