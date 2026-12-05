# When to Create a Callback from a Method Instead of Declarative Annotations

Spring AI can turn a Java method into a tool for a model in two main ways: declaring it with `@Tool`, or creating a `MethodToolCallback` programmatically. Both approaches produce a `ToolCallback` that Spring AI uses in the same tool calling flow. The difference lies in how you describe and register the tool.

With `@Tool`, you annotate the method and provide its description right where the logic is written. This is the simpler option when you own the class containing the method and the tool has a stable configuration. With `MethodToolCallback`, you obtain a `Method` object, build a `ToolDefinition` yourself, bind the method with its target execution object, and customize metadata or the result converter. This approach is useful when the list of tools or the tool contract is decided at runtime.

In the Spring AI Tool Calling module, `MethodToolCallback` is a `ToolCallback` implementation for invoking a Java method. It allows the application to control the name, description, schema, metadata, and how the result received by the model is converted, while the execution logic remains in the business method.

After this lesson, you will be able to:

- Distinguish declaring a tool with `@Tool` from creating a `MethodToolCallback`.
- Create a callback from a method instance using reflection and `MethodToolCallback.Builder`.
- Build a custom `ToolDefinition` when you need a non-default name, description, or schema.
- Configure `ToolMetadata` and `ToolCallResultConverter` when the use case requires it.
- Choose appropriately among `@Tool`, `MethodToolCallback`, `FunctionToolCallback`, and a custom `ToolCallback` implementation.

## 1. Two Ways to Turn a Method into a Tool

Suppose the application already has a weather lookup method:

```java
public class WeatherOperations {

    private final WeatherService weatherService;

    public WeatherOperations(WeatherService weatherService) {
        this.weatherService = weatherService;
    }

    public WeatherReport getWeather(String city) {
        return weatherService.getCurrentWeather(city);
    }
}
```

If you own the source code and want to expose this method as a fixed tool, the shortest declarative approach is to use `@Tool`:

```java
@Component
public class WeatherTools {

    private final WeatherService weatherService;

    public WeatherTools(WeatherService weatherService) {
        this.weatherService = weatherService;
    }

    @Tool(
        name = "get_current_weather",
        description = "Look up the current weather of a city by name"
    )
    public WeatherReport getCurrentWeather(
            @ToolParam(description = "Name of the city to look up") String city) {
        return weatherService.getCurrentWeather(city);
    }
}
```

Then pass the object into the request:

```java
String answer = chatClient.prompt()
        .user("What is the current weather in Da Nang?")
        .tools(weatherTools)
        .call()
        .content();
```

Spring AI reads the annotations to create the definition and callback. You do not need to look up the `Method` or build the `ToolDefinition` manually.

If you want to decide the name, description, and registration programmatically, create a `MethodToolCallback` from an existing method. The method does not have to carry `@Tool`:

```java
Method method = ReflectionUtils.findMethod(
        WeatherOperations.class, "getWeather", String.class);

if (method == null) {
    throw new IllegalStateException("Method getWeather(String) not found");
}

ToolDefinition definition = ToolDefinitions.builder(method)
        .name("get_current_weather")
        .description("Look up current weather by city name")
        .build();

ToolCallback callback = MethodToolCallback.builder()
        .toolDefinition(definition)
        .toolMethod(method)
        .toolObject(weatherOperations)
        .build();
```

`toolObject` is the instance containing the method to invoke. This parameter is required for instance methods; `static` methods can omit the object. In the example, `weatherOperations` should be a Spring-managed bean so that dependencies such as `WeatherService` are properly injected.

## 2. What Does MethodToolCallback Do?

`MethodToolCallback` combines four parts:

| Part | Role |
| --- | --- |
| `ToolDefinition` | The contract the model sees: tool name, description, and input JSON Schema. |
| `toolMethod` | The Java method that will be invoked on a tool call. |
| `toolObject` | The instance serving as the receiver when invoking an instance method. |
| `ToolMetadata` and `ToolCallResultConverter` | Options controlling how the result is handled and how the result is converted into a string. |

At the interface level, `ToolCallback` provides `getToolDefinition()`, `getToolMetadata()`, and two `call(...)` overloads: one accepting JSON input, and one accepting JSON input along with `ToolContext`. `MethodToolCallback` implements that interface by converting JSON arguments into method parameters, invoking the method, and then converting the result into a string to send back to the model.

```mermaid
sequenceDiagram
    participant M as Model
    participant L as ToolCallingManager
    participant C as MethodToolCallback
    participant D as ToolDefinition
    participant O as toolObject
    participant R as Result

    M-->>L: Tool call: name + JSON arguments
    L->>C: Find callback by name
    C->>D: Read schema and metadata
    C->>O: Invoke toolMethod with arguments
    O-->>C: Return value
    C->>R: Convert result to String
    C-->>L: Tool result
    L-->>M: Result in conversation history
```

`MethodToolCallback` does not decide on its own whether the model calls the tool. It provides the contract and the execution code. The model decides to request a call based on the definition; `ToolCallingManager` locates the matching callback and invokes it within the loop orchestrated by `ChatClient`/`ToolCallingAdvisor` or a low-level caller.

## 3. When Should You Create a MethodToolCallback?

Choose explicit callback creation when you have one or more of the following needs:

**The tool list is determined at runtime.** For example, a SaaS platform only enables tools corresponding to purchased modules, the current tenant, or the user's role. The application can build the callback list from verified configuration and pass it to the appropriate request.

**You do not want or cannot modify the class containing the method.** The method resides in an internal library, a shared module, or an existing adapter class. You can create the callback externally without adding annotations to that class.

**The tool contract needs to be customized by context.** The same method may be exposed with a different name, description, or schema depending on the API version, product, or workflow. Each callback still needs a unique name within the tool set sent for a single request.

**Custom metadata or converter configuration is needed.** `MethodToolCallback.Builder` lets you set `ToolMetadata` and `ToolCallResultConverter`. This is the extension point when results need to be returned directly to the caller or formatted specifically before being sent back to the model.

**You want to build an explicit tool registry.** The application can instantiate callbacks in Spring configuration, store them as beans, validate names/schemas at startup, and select only the appropriate callbacks for each request.

If the method belongs to a class you own, the tool always has the same configuration, and no special metadata is needed, `@Tool` is usually easier to read, requires less code, and is easier to maintain.

## 4. Creating Callbacks in Spring Configuration

A practical way to organize this is to keep business methods in a bean, then create `ToolCallback` beans in a configuration class. Spring AI can accept these callbacks via `.tools(...)`:

```java
@Component
public class WeatherOperations {

    private final WeatherService weatherService;

    public WeatherOperations(WeatherService weatherService) {
        this.weatherService = weatherService;
    }

    public WeatherReport getWeather(String city) {
        return weatherService.getCurrentWeather(city);
    }
}
```

```java
@Configuration(proxyBeanMethods = false)
public class ToolConfiguration {

    @Bean
    ToolCallback currentWeather(WeatherOperations operations) {
        Method method = ReflectionUtils.findMethod(
                WeatherOperations.class, "getWeather", String.class);

        if (method == null) {
            throw new IllegalStateException("WeatherOperations.getWeather(String) not found");
        }

        ToolDefinition definition = ToolDefinitions.builder(method)
                .name("get_current_weather")
                .description("Look up current weather by city name")
                .build();

        return MethodToolCallback.builder()
                .toolDefinition(definition)
                .toolMethod(method)
                .toolObject(operations)
                .build();
    }
}
```

Inject the callback into the service calling the AI:

```java
@Service
public class WeatherAssistant {

    private final ChatClient chatClient;
    private final ToolCallback currentWeather;

    public WeatherAssistant(ChatClient chatClient, ToolCallback currentWeather) {
        this.chatClient = chatClient;
        this.currentWeather = currentWeather;
    }

    public String ask(String question) {
        return chatClient.prompt()
                .user(question)
                .tools(currentWeather)
                .call()
                .content();
    }
}
```

Callback beans can be reused across many requests. However, just because a callback exists in the Spring context does not mean every user should be allowed to call it. Select callbacks based on the permissions and purpose of the request, especially for tools that write data or cause external side effects.

## 5. Customizing ToolDefinition and JSON Schema

`ToolDefinitions.builder(method)` creates a definition based on the method. This is useful when you want to keep the schema inferred from parameters while changing the name or description. If you need full control over declaring the schema, you can create a `ToolDefinition` directly:

```java
ToolDefinition definition = ToolDefinition.builder()
        .name("get_current_weather")
        .description("Look up current weather by city name")
        .inputSchema("""
                {
                  "type": "object",
                  "properties": {
                    "city": {
                      "type": "string",
                      "description": "Name of the city to look up"
                    }
                  },
                  "required": ["city"],
                  "additionalProperties": false
                }
                """)
        .build();
```

Then pass `definition` into the `MethodToolCallback` builder along with `toolMethod` and `toolObject` as in the previous example. When writing a schema manually, field names, data types, and JSON structure must match how Spring AI converts arguments to method parameters. A mismatched schema can prevent the callback from converting the input.

You can inspect the definition before registering it:

```java
ToolDefinition actualDefinition = callback.getToolDefinition();

log.info("Tool name: {}", actualDefinition.name());
log.info("Tool description: {}", actualDefinition.description());
log.debug("Tool schema: {}", actualDefinition.inputSchema());
```

This is a way to verify the actual name and schema being exposed. You should check it once during initialization or in tests, rather than logging the schema on every request.

## 6. Metadata and Result Conversion

`ToolMetadata` holds options controlling how the tool is handled. A common property is `returnDirect`: when enabled, the tool result is returned straight to the caller instead of being sent back to the model to generate a final answer.

```java
ToolMetadata metadata = ToolMetadata.builder()
        .returnDirect(true)
        .build();

ToolCallback callback = MethodToolCallback.builder()
        .toolDefinition(definition)
        .toolMethod(method)
        .toolObject(operations)
        .toolMetadata(metadata)
        .build();
```

Only enable `returnDirect` when the result is already formatted appropriately for the application or display UI. If you need the model to explain, summarize, or combine the result with other data, let the result go back to the model.

`ToolCallResultConverter` is responsible for converting the method's return value into a string sent to the model. Spring AI uses a default converter if you do not provide a custom one. Create a custom converter when you need to standardize the format or strip fields that should not be sent to the model. Keep results concise, structured, and containing only the necessary data.

For example, a service might return an entity containing internal notes, audit data, and technical fields. The converter or service layer should map it to a safe DTO such as:

```java
public record WeatherSummary(
        String city,
        String condition,
        Integer temperatureCelsius) {
}
```

Do not use a converter to hide authorization errors. Access control and data filtering must be performed before the result leaves the business service.

## 7. Comparing Tool Definition Approaches

| Definition Approach | Use When | Considerations |
| --- | --- | --- |
| `@Tool` | You own the method, the tool is stable, and you want inline declaration in code | Minimal configuration; hard to change the contract at runtime if relying solely on annotations. |
| `MethodToolCallback` | You want to build a callback from a Java `Method` and control definition/metadata in code | Requires reflection, the right method and object; more configuration code. |
| `FunctionToolCallback` | Logic fits `Function`, `Supplier`, `Consumer`, `BiFunction`, a lambda, or a method reference | Input is typically a single request type; no need to find `Method` via reflection. |
| Custom `ToolCallback` implementation | You need full control over resolution and execution, such as proxying to a remote tool system | Must manage definition, metadata, context, and result conversion yourself. |

`@Tool` and `MethodToolCallback` are both method-based ways to create callbacks. If you only want to use a method reference or lambda as a function, `FunctionToolCallback` is often a better fit. If the tool does not execute a Java method in the current process—for instance, calling an MCP server or a remote tool service—consider using a dedicated callback or the corresponding integration.

## 8. Reflection, Bean Lifecycle, and Native Image

`MethodToolCallback` uses Java reflection to find and invoke the method. Therefore, keep a few points in mind:

- Look up the method with the exact name and parameter type list. If multiple methods are overloaded with the same name, specify the full signature to avoid picking the wrong one.
- Check the result of `ReflectionUtils.findMethod(...)`; do not proceed to build the callback if the method does not exist.
- For instance methods, use the right object containing the method. In a Spring application, inject the bean to preserve dependency injection, proxies, and lifecycle configuration.
- Do not instantiate a new object with `new` if the method depends on Spring-managed services.
- Avoid creating a new callback on every request if the definition and method do not change. Initialize them in configuration or cache them by a controlled configuration key.
- With GraalVM native image/AOT, reflection must be registered so the native image retains the method. Check the reflection registration guide for your Spring AI version and test the native build if your application deploys that way.

A private or package-private method may work in cases where Spring AI supports reflection, but access permissions and native image configuration must be verified in the target environment. For typical applications, public methods on Spring beans are easier to maintain.

## 9. Dynamic Registration with Access Control

Creating callbacks in code is convenient when the tool list changes per request. For example, a platform might register `lookup_invoice` only for users in the accounting group. However, hiding a callback from the tool list only limits the model's ability to request calling it; it does not replace authorization checks in the service.

A controlled registration workflow should perform the following steps:

1. Authenticate the user and resolve the tenant from the server-side security context.
2. Read the list of capabilities granted to the user from a trusted source.
3. Select callbacks from a registry pre-defined by the application.
4. Pass the exact set of callbacks into the `ChatClient` request.
5. Inside the business method, re-verify permissions on each resource and action.
6. Log audits for mutating operations and enforce timeouts, call limits, and result size limits.

Do not construct method names, class names, or Java code snippets directly from content sent by the model. The tool name in a tool call may only be used to look up in an application-approved callback registry.

Example of selecting callbacks by permission:

```java
List<ToolCallback> availableTools = new ArrayList<>();
availableTools.add(orderLookupTool);

if (authorizationService.canViewInvoices(currentActor)) {
    availableTools.add(invoiceLookupTool);
}

return chatClient.prompt()
        .user(question)
        .tools(availableTools)
        .call()
        .content();
```

`currentActor` must come from the authenticated security context. `authorizationService` and the tool methods still need fine-grained authorization checks, because permissions can change or a specific resource may be outside the actor's scope.

## 10. Error Handling and Testing MethodToolCallback

Errors can happen when the method is not found, the schema does not match the parameters, the callback lacks a target object, the method throws an exception, or the converter cannot serialize the result. Configuration errors should be caught as early as possible, typically during bean initialization or in tests.

Key tests include:

- Successfully creating the callback with a valid method and object.
- Checking that `getToolDefinition()` returns the expected name, description, and schema.
- Invoking the callback with valid JSON and verifying the method receives the right parameters.
- Invoking with JSON missing fields, having wrong types, or out-of-range values and verifying errors are handled according to policy.
- Checking that `ToolContext` is passed to the method if the method uses context.
- Checking `returnDirect` and custom converters if configured.
- Verifying the callback does not allow access to another tenant's or actor's data.
- Checking that the method is called exactly once per tool call and side effects are not duplicated on retries.

You do not need to call a real model in every unit test. You can test the callback directly and use mocked chat model responses to test the integration loop. Testing against a real provider should focus on ensuring the schema is accepted and the model selects tools sensibly.

## 11. How to Choose in a Real Project

Start with the question: “Does this method need to be turned into a different tool depending on runtime?”

- If the answer is no, the method belongs to code you own, and the tool description is stable, use `@Tool`.
- If the answer is yes, or you need explicit control over `ToolDefinition`, `ToolMetadata`, or the converter, use `MethodToolCallback`.
- If the logic is a function/lambda/method reference with a clear input type, use `FunctionToolCallback`.
- If you need to proxy or control the entire execution protocol, implement `ToolCallback` or use an appropriate connector.

Regardless of the approach, the model only receives the name, description, and schema. The application remains responsible for selecting allowed callbacks, validating arguments, checking permissions, invoking services, handling errors, and returning safe results.

## References

- [Spring AI Reference — Defining Tools](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI API — MethodToolCallback](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/method/MethodToolCallback.html)
- [Spring AI API — MethodToolCallback.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/method/MethodToolCallback.Builder.html)
- [Spring AI API — ToolDefinitions](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/support/ToolDefinitions.html)

The examples use the Spring AI 2.1.x API. If your project uses the 1.x or 2.0.x branch, cross-check the documentation for your exact version since builder names and some API conversion details may differ.
