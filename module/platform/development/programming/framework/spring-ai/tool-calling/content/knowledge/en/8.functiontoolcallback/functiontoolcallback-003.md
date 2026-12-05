# Creating FunctionToolCallback from a Lambda or Method Reference

Spring AI lets you turn a Java function into a tool without creating a method annotated with `@Tool`. With `FunctionToolCallback`, you can directly supply an object belonging to a functional interface such as `Function`, `Supplier`, `Consumer`, or `BiFunction`. That object can be written using a lambda or a method reference.

This approach is useful when the logic already lives in an existing service, when you want to construct tools at configuration time, or when you need to wire a pure function into a callback. Spring AI packages the function together with the tool name, description, and input schema into a `ToolCallback`. When the model requests a tool call, the application decodes the JSON according to the input type, invokes the registered function, and converts the result into content returned to the model.

## After this lesson, you can

- Distinguish `FunctionToolCallback` from `@Tool` and `MethodToolCallback`.
- Create callbacks from lambdas and method references.
- Choose `Function`, `Supplier`, `Consumer`, or `BiFunction` based on the function signature.
- Declare the name, description, input type, and schema for a callback.
- Register callbacks directly with `ChatClient` or expose them as Spring beans.
- Use `ToolContext` to receive context provided by the application.
- Recognize data type limitations and test callbacks independently of the model.

## Where does FunctionToolCallback fit in the architecture?

Spring AI provides `ToolCallback` as the common contract for a tool. A callback carries two parts:

- **ToolDefinition:** the name, description, and JSON Schema that the model sees to decide whether to call the tool and how to construct arguments.
- **Execution logic:** the Java function invoked when the application processes a tool call request.

`FunctionToolCallback` is a `ToolCallback` implementation specialized for wrapping functional interfaces. It lets you reuse existing Java services or functions without writing a separate class just to annotate a method.

~~~mermaid
flowchart TD
    A[Lambda or method reference] --> B[FunctionToolCallback.builder]
    C[Tool name, description, inputType] --> B
    B --> D[FunctionToolCallback]
    D --> E[ToolDefinition and JSON Schema]
    E --> F[ChatClient sends tool definition to model]
    F --> G[Model requests tool call with JSON input]
    G --> H[ToolCallback decodes input and calls function]
    H --> I[Result is converted to String]
    I --> J[Application sends tool result back to model]
~~~

The model only creates the tool call request and arguments. The application still executes the function, checks permissions, and handles the result. Using a lambda or method reference does not change this boundary of responsibility.

## Creating a callback from Function

`Function<I, O>` accepts an input object of type `I` and returns a result of type `O`. This is the common choice when a tool needs to take one DTO and return another DTO.

Suppose the application already has a weather lookup service:

~~~java
public record WeatherRequest(
        @ToolParam(description = "City or location name to look up")
        String location,
        @ToolParam(description = "Temperature unit: CELSIUS or FAHRENHEIT")
        TemperatureUnit unit) {
}

public record WeatherResponse(
        String location,
        double temperature,
        TemperatureUnit unit,
        String condition) {
}

public enum TemperatureUnit {
    CELSIUS,
    FAHRENHEIT
}

public class WeatherService {

    private final WeatherProvider weatherProvider;

    public WeatherService(WeatherProvider weatherProvider) {
        this.weatherProvider = weatherProvider;
    }

    public WeatherResponse getWeather(WeatherRequest request) {
        // Fetch weather data from the provider and return the normalized result.
        return weatherProvider.fetch(request);
    }
}
~~~

Input and output types exposed to a function tool should be public types that can be serialized to JSON. In a real project, each public top-level record/class is placed in its own corresponding Java file.

### Using a lambda

You can write the logic directly with a lambda:

~~~java
Function<WeatherRequest, WeatherResponse> weatherFunction =
        request -> weatherService.getWeather(request);

ToolCallback weatherTool = FunctionToolCallback
        .builder("currentWeather", weatherFunction)
        .description("Look up the current weather at a location and return temperature and weather condition")
        .inputType(WeatherRequest.class)
        .build();
~~~

Where:

- `currentWeather` is the unique tool name within the tool set sent for a request.
- `weatherFunction` is the execution logic.
- `description(...)` helps the model understand when and why to call the tool.
- `inputType(WeatherRequest.class)` tells Spring AI the input type for generating the JSON Schema.
- `build()` creates the callback object that can be registered with `ChatClient`.

Declaring a variable typed as `Function<WeatherRequest, WeatherResponse>` before passing it to the builder also helps the compiler resolve the right overload. This is helpful because `FunctionToolCallback.builder` has multiple overloads accepting different functional interfaces.

### Using a method reference

If the service already has a method compatible with the `Function<I, O>` signature, you can pass a method reference directly:

~~~java
Function<WeatherRequest, WeatherResponse> weatherFunction =
        weatherService::getWeather;

ToolCallback weatherTool = FunctionToolCallback
        .builder("currentWeather", weatherFunction)
        .description("Look up the current weather at a location")
        .inputType(WeatherRequest.class)
        .build();
~~~

`weatherService::getWeather` is a bound method reference: it holds a reference to the `weatherService` instance and invokes `getWeather` when the function is executed. There is no need to rewrite a lambda just to forward the same parameter.

You can also use a static method reference:

~~~java
Function<WeatherRequest, WeatherResponse> weatherFunction =
        WeatherFunctions::getWeather;
~~~

In this case, `getWeather` is a static method whose signature accepts `WeatherRequest` and returns `WeatherResponse`. Lambdas, bound method references, and static method references are all converted into a `Function` object before being passed into `FunctionToolCallback`.

## Creating callbacks from other functional interfaces

Spring AI supports four function forms for function-based tools. Choose the form that fits the number of inputs and whether a return result is needed.

| Functional interface | Input | Result | Use case |
|---|---|---|---|
| `Function<I, O>` | One object `I` | `O` | Lookup, calculation, or data transformation |
| `BiFunction<I, ToolContext, O>` | Object `I` and context | `O` | Tool needing context data provided by the application |
| `Consumer<I>` | One object `I` | `Void` | Performing an action such as creating a request or recording an event |
| `Supplier<O>` | No input | `O` | Getting status or info requiring no parameters |

### Supplier: tool that takes no parameters

`Supplier<O>` is suitable when a tool does not need model-generated data, such as reading the current system status:

~~~java
Supplier<SystemHealth> healthSupplier = healthService::currentHealth;

ToolCallback healthTool = FunctionToolCallback
        .builder("getSystemHealth", healthSupplier)
        .description("Get the current overall system status")
        .inputType(Void.class)
        .build();
~~~

With `Supplier`, the input is `Void` because the model does not need to produce a JSON object with data fields. The `SystemHealth` result must be a serializable type to be sent back to the model.

Do not use `Supplier` for an operation that needs parameters just to skip defining a schema. If the model must pick a resource, identifier, or filter, model the input with a request DTO.

### Consumer: tool that performs an action without needing a result

`Consumer<I>` takes an object and returns no business value:

~~~java
public record CreateTicketRequest(
        String subject,
        String description,
        String priority) {
}

Consumer<CreateTicketRequest> createTicket =
        ticketService::createTicket;

ToolCallback createTicketTool = FunctionToolCallback
        .builder("createSupportTicket", createTicket)
        .description("Create a new support ticket with subject, description, and priority")
        .inputType(CreateTicketRequest.class)
        .build();
~~~

`Consumer` fits operations with side effects. Because there is no business return value, the callback does not return a result object to the model. If the model needs to know the newly created ticket ID or processing status, use `Function<CreateTicketRequest, TicketCreated>` to return an explicit result DTO.

For data write operations, the application must verify permissions, validate data, and handle idempotency. A tool call may be requested again due to a retry or as the model continues the conversation; an idempotency key or duplicate-record prevention mechanism is needed when business rules require it.

### BiFunction: receiving ToolContext

`BiFunction<I, ToolContext, O>` receives `ToolContext` in addition to the JSON arguments. The context is supplied by the application when executing the tool, not as a JSON field declared by the model.

~~~java
public record AccountLookupRequest(String accountId) {
}

public record AccountSummary(
        String accountId,
        String displayName,
        String status) {
}

BiFunction<AccountLookupRequest, ToolContext, AccountSummary> accountLookup =
        (request, toolContext) -> {
            String tenantId = (String) toolContext.getContext().get("tenantId");

            return accountService.getSummaryForTenant(
                    request.accountId(),
                    tenantId
            );
        };

ToolCallback accountTool = FunctionToolCallback
        .builder("getAccountSummary", accountLookup)
        .description("Look up summary information for an account within the current tenant")
        .inputType(AccountLookupRequest.class)
        .build();
~~~

`ToolContext` is useful for tenant ID, authenticated user ID, locale, or correlation ID. The application must construct the context from a trusted source. Do not take identity or access rights from arguments generated by the model. The business service still must verify whether the current user is permitted to view the account.

## inputType and JSON Schema

The builder needs to know the input data type to generate the schema. For `Function`, `Consumer`, and `BiFunction`, the input type is typically a DTO or record. For `Supplier`, the input is `Void`.

~~~java
FunctionToolCallback.builder("currentWeather", weatherService::getWeather)
        .description("Look up weather by location")
        .inputType(WeatherRequest.class)
        .build();
~~~

Spring AI uses `inputType` to create the JSON Schema. The model sees property names, data types, and supported metadata from annotations on the type, such as `@ToolParam`, Jackson, or Swagger annotations. Therefore, a request DTO should:

- Be a public type.
- Have a clear, deserializable data structure.
- Use meaningful field names.
- Describe the format, unit, and value domain of each field.
- Only mark fields optional when the application genuinely allows omitting them.

If a schema different from the one generated from the input type is needed, the builder accepts `inputSchema(...)` to supply an explicit JSON Schema. When using this approach, the schema must match the data type and function logic; the application still needs server-side validation.

For generic types, the builder supports passing a `ParameterizedTypeReference` to `inputType(...)` to preserve type information when Java type erasure removes generic parameters. However, `FunctionToolCallback` still has limits on input and output data types; not all generic types are supported.

## Registering FunctionToolCallback with ChatClient

After creating the callback, you can pass it directly to a `ChatClient` request. In Spring AI 1.0, use `toolCallbacks(...)` for an already constructed callback:

~~~java
String answer = ChatClient.create(chatModel)
        .prompt()
        .user("What is the weather in Da Nang right now?")
        .toolCallbacks(weatherTool)
        .call()
        .content();
~~~

The tool only applies to this request. When the model requests to call `currentWeather`, Spring AI locates the matching callback, converts the input JSON into `WeatherRequest`, invokes the function, and sends the result back into the conversation flow.

If you want to reuse the callback across multiple requests, you can declare it as a Spring bean:

~~~java
@Configuration(proxyBeanMethods = false)
public class WeatherToolConfiguration {

    @Bean
    ToolCallback currentWeatherTool(WeatherService weatherService) {
        return FunctionToolCallback
                .builder("currentWeather", weatherService::getWeather)
                .description("Look up the current weather at a location")
                .inputType(WeatherRequest.class)
                .build();
    }
}
~~~

Then inject the callback into the component building the conversation:

~~~java
@Service
public class WeatherAssistant {

    private final ChatClient chatClient;
    private final ToolCallback currentWeatherTool;

    public WeatherAssistant(
            ChatModel chatModel,
            ToolCallback currentWeatherTool) {
        this.chatClient = ChatClient.create(chatModel);
        this.currentWeatherTool = currentWeatherTool;
    }

    public String ask(String question) {
        return chatClient.prompt()
                .user(question)
                .toolCallbacks(currentWeatherTool)
                .call()
                .content();
    }
}
~~~

Bean registration lets Spring manage the callback lifecycle and dependencies injected into the function. When using multiple callbacks, you can inject a list or pass the appropriate set of callbacks per request. Only provide the tools needed for the current task.

## Customizing description, schema, and result

A callback needs a unique name within the set of tools provided to the model. The name should describe the action, follow a stable format, and avoid arbitrary changes because the model references this name in tool call requests.

The tool description should clearly state:

- What action the tool performs.
- When the tool should be used.
- What the input data represents.
- Important constraints such as units, scope, or conditions.

The builder supports these key configurations:

- `description(...)`: describes the tool's purpose.
- `inputType(...)`: input data type used to generate the schema.
- `inputSchema(...)`: explicit JSON Schema if needed.
- `toolMetadata(...)`: metadata controlling result handling, such as `returnDirect`.
- `toolCallResultConverter(...)`: custom converter to turn the result into a string sent back to the model.

By default, Spring AI uses a converter to serialize the function result into a string. If returning a DTO, keep the result structure small, meaningful, and free of unnecessary sensitive data. A structured result helps the model interpret it more accurately and makes application testing easier.

Example of configuring direct result return to the caller:

~~~java
ToolMetadata metadata = ToolMetadata.builder()
        .returnDirect(true)
        .build();

ToolCallback weatherTool = FunctionToolCallback
        .builder("currentWeather", weatherService::getWeather)
        .description("Look up the current weather at a location")
        .inputType(WeatherRequest.class)
        .toolMetadata(metadata)
        .build();
~~~

By default, the tool result is sent back to the model so it can generate the final answer. With `returnDirect(true)`, the result is returned directly to the caller via Spring AI's orchestration mechanism. Only enable this when the application flow genuinely wants to end the reasoning loop at the tool result.

## Data type limitations of FunctionToolCallback

In Spring AI 1.0, function tool inputs and outputs must be `Void` or a serializable POJO. The function and input/output types must be public. The following types are currently not supported directly as function tool inputs or outputs:

- Direct primitive types such as `int`, `long`, `boolean`; wrap them in a DTO or use an appropriate wrapper type.
- `Optional`.
- Collection types such as `List`, `Map`, arrays, or `Set`.
- Asynchronous types such as `CompletableFuture` and `Future`.
- Reactive types such as `Mono`, `Flux`, and `Flow`.

For example, do not declare:

~~~java
Function<String, List<Product>> searchProducts;
~~~

Instead, wrap the input and output in public DTOs:

~~~java
public record ProductSearchRequest(String keyword, Integer limit) {
}

public record ProductSearchResponse(List<Product> products) {
}

Function<ProductSearchRequest, ProductSearchResponse> searchProducts =
        request -> productService.search(request);
~~~

This wrapping gives the function a clear data contract and enables generating an appropriate schema. If a use case requires collections or primitives directly as parameters/return values, a method-based tool via `@Tool` or `MethodToolCallback` may be more appropriate.

## When to use a lambda, method reference, or @Tool?

| Declaration style | Best suited when | Advantage |
|---|---|---|
| Lambda | Writing short logic at configuration time or combining small steps | Easy to customize and encapsulate logic |
| Bound method reference | Service already has a method with the matching signature | Reuses method with minimal forwarding code |
| Static method reference | Utility logic requiring no instance | No need to hold a service object |
| `@Tool` | Directly annotating a method you own | Readable, ties schema to the method |
| `MethodToolCallback` | Building a callback from `java.lang.reflect.Method` | Explicit control over method and target object |
| `FunctionToolCallback` | Using a functional interface, lambda, or method reference | Turns existing function logic into a tool |

Use a lambda when the logic is genuinely short and specific to the tool configuration. If the logic already lives in a service, a method reference usually avoids duplication. If the method has multiple dependencies, let Spring manage the service and pass a bound method reference to that service. If the method needs rich parameter schemas, primitives, or collections, consider a method-based tool.

## Testing FunctionToolCallback

You do not need to call a real model to test the function. You can test the function as a plain Java function, then verify that the callback has the expected name, description, and schema.

Example unit test for service logic:

~~~java
@Test
void shouldReturnWeatherForRequestedLocation() {
    WeatherRequest request =
            new WeatherRequest("Da Nang", TemperatureUnit.CELSIUS);

    WeatherResponse response = weatherService.getWeather(request);

    assertThat(response.location()).isEqualTo("Da Nang");
    assertThat(response.unit()).isEqualTo(TemperatureUnit.CELSIUS);
}
~~~

You can verify callback metadata:

~~~java
@Test
void shouldExposeToolDefinition() {
    ToolCallback callback = FunctionToolCallback
            .builder("currentWeather", weatherService::getWeather)
            .description("Look up the current weather at a location")
            .inputType(WeatherRequest.class)
            .build();

    ToolDefinition definition = callback.getToolDefinition();

    assertThat(definition.name()).isEqualTo("currentWeather");
    assertThat(definition.description())
            .contains("Look up the current weather");
    assertThat(definition.inputSchema()).contains("location");
}
~~~

A thorough test suite should cover:

- Valid input and expected function output.
- Missing required fields, wrong types, or out-of-range values.
- Callback built with the correct name and description.
- Schema generated from the right `inputType`.
- Function throwing errors and the orchestration layer handling errors according to policy.
- `ToolContext` supplying the correct tenant or identity from the application.
- Tool being unable to access data outside the user's permission scope.
- Callback not producing duplicate side effects when a request is retried.

Integration tests with a real model can verify that the model selects the tool and generates proper arguments. However, function unit tests and callback tests must remain independent so business logic failures can be separated from model tool selection or JSON generation errors.

## Common mistakes

- **Forgetting `inputType(...)`:** the builder needs the input type to generate the schema. Explicitly declare the DTO type or `Void.class` for tools with no input.
- **Using primitives or collections directly:** function tools in Spring AI 1.0 require `Void` or a serializable POJO. Wrap data in a DTO.
- **Untyped lambdas:** the builder has multiple overloads. Assign the lambda to a variable typed as `Function`, `Consumer`, `Supplier`, or `BiFunction` before passing it.
- **Overly brief tool description:** the model might choose the wrong tool or fail to choose it. Write descriptions covering the action, scope, and usage conditions.
- **Method reference with mismatched signature:** parameter and return types of the method must be compatible with the chosen functional interface.
- **Returning overly large objects:** the model receives a lot of unnecessary data. Create a small, structured result DTO.
- **Putting permissions into the input DTO:** the model can fabricate or modify `userId` or `tenantId`. Obtain identity from application-authenticated context.
- **Using Consumer for operations needing result confirmation:** `Consumer` has no business return value. Use `Function` if you need to return an identifier or status.
- **Registering too many default tools:** tools may appear in unrelated requests. Select callbacks per task and enforce authorization on the backend.

## Checklist before registering a tool

- [ ] Tool name is unique within the request's tool set.
- [ ] Description clearly states the action and when to use it.
- [ ] Functional interface matches the lambda or method reference signature.
- [ ] `inputType` is declared and is a supported type.
- [ ] Input/output are `Void` or public serializable POJOs.
- [ ] Schema accurately reflects required fields, optional fields, and formats.
- [ ] Function calls the business service without bypassing authorization logic.
- [ ] Sensitive data is retrieved from a trusted principal or `ToolContext`.
- [ ] Return result is small, structured, and does not leak secrets.
- [ ] Unit tests exist for the function and tests exist for `ToolDefinition`/schema.

## Design takeaways

`FunctionToolCallback` turns a functional interface into a tool with a definition and execution logic. For `Function`, `Consumer`, `Supplier`, and `BiFunction`, the builder takes the name, function, description, and input type to generate the JSON Schema. Lambdas fit inline wiring at configuration time; method references fit reusing existing service methods.

Prefer public serializable DTOs, describe tool purpose clearly, validate data and permissions on the application side, and register callbacks within the proper request scope. When you do that, existing functions can become Spring AI tools without altering their business responsibilities.

## References

- [Spring AI 1.0 Reference — Functions as Tools](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html#_functions_as_tools)
- [Spring AI 1.0.1 API — FunctionToolCallback](https://docs.spring.io/spring-ai/docs/1.0.1/api/org/springframework/ai/tool/function/FunctionToolCallback.html)
- [Spring AI 1.0.1 API — FunctionToolCallback.Builder](https://docs.spring.io/spring-ai/docs/1.0.1/api/org/springframework/ai/tool/function/FunctionToolCallback.Builder.html)
