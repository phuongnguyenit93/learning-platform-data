# Distinguishing Bean Creation, Name-Based Resolution, and Request-Level Tool Provision

In Spring AI, declaring a tool, creating the object to execute the tool, and providing the tool for a conversation call are separate steps. A function may already have been created by Spring as a bean without being included in a request. A callback may already exist in the ApplicationContext, yet the model only sees it when the application provides the callback or matching tool name.

Understanding these three steps helps avoid the "bean exists but the model cannot call it" issue, while also controlling the set of tools each request is allowed to use. This lesson uses the Spring AI 1.0.x API, focusing on `@Bean`, `ToolCallbackResolver`, `toolNames(...)`, `tools(...)`, and `toolCallbacks(...)`.

## After this lesson, you will be able to

- Distinguish creating a Spring bean from registering a tool for the model.
- Create a function tool bean using `@Bean` and describe it with `@Description`.
- Explain the roles of `SpringBeanToolCallbackResolver`, `StaticToolCallbackResolver`, and `ToolCallbackResolver`.
- Distinguish the Spring bean name from the name in `ToolDefinition`.
- Choose between providing tools directly or resolving them by name per request.
- Configure default tools on `ChatClient` and understand how runtime tools replace default tools in Spring AI 1.0.
- Restrict tools based on user permissions and context.

## Three steps to distinguish

A tool typically goes through three steps:

1. **Creation:** the application creates an object or Spring bean containing the execution logic, such as a `Function`, a class with `@Tool` methods, or a `ToolCallback`.
2. **Resolution:** Spring AI finds the callback corresponding to a tool name. This can happen directly from the passed object/callback or through a `ToolCallbackResolver`.
3. **Provision:** the application attaches the object, callback, or tool name to a specific request or to the default configuration of `ChatClient`. Only then is the tool definition sent to the model.

~~~mermaid
flowchart TD
    A[Java Logic: @Tool, Function or ToolCallback] --> B[Create object / Spring bean]
    B --> C{How callback is determined}
    C -->|Pass object or callback| D[Callback created directly]
    C -->|Pass tool name| E[ToolCallbackResolver]
    E --> F[SpringBeanToolCallbackResolver]
    E --> G[StaticToolCallbackResolver]
    F --> H[ToolCallback]
    G --> H
    D --> I[Provide to ChatClient request]
    H --> I
    I --> J[ToolDefinition sent to model]
    J --> K[Model requests tool call]
    K --> L[Application executes callback]
~~~

The key point is that a bean can exist without being provided to the model. Similarly, the model receiving a tool definition does not mean the model executes the Java method itself. The application and Spring AI are responsible for resolving the callback, validating, and executing the call.

## Creating tools as Spring beans

Spring manages objects through the ApplicationContext. You can declare tools in several forms depending on how you want to reuse and resolve them.

### Bean containing `@Tool` methods

With annotation-based declaration, a class can be registered as a bean:

~~~java
@Component
public class OrderTools {

    private final OrderQueryService orderQueryService;

    public OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Look up the status of an order by order ID")
    public OrderStatus getOrderStatus(
            @ToolParam(description = "Order ID to look up") String orderId) {
        return orderQueryService.getStatus(orderId);
    }
}
~~~

Spring creates the `OrderTools` bean and injects `OrderQueryService`. However, having `@Component` alone does not mean the `getOrderStatus` method automatically appears in every request. The application still needs to provide that object via `ChatClient`:

~~~java
String answer = chatClient.prompt()
        .user("What is the status of order DH-1024?")
        .tools(orderTools)
        .call()
        .content();
~~~

Spring AI creates callbacks from the `@Tool`-annotated methods on the passed object. The tool is available only in this request. If you want to use it for all requests created from the same builder, you can configure `defaultTools(orderTools)`.

### Bean returning a Function or functional interface

For function-based tools, Spring AI 1.0 supports declaring beans of type `Function`, `Supplier`, `Consumer`, or `BiFunction`. For example:

~~~java
@Configuration(proxyBeanMethods = false)
public class WeatherToolConfiguration {

    public static final String CURRENT_WEATHER_TOOL = "currentWeather";

    @Bean(name = CURRENT_WEATHER_TOOL)
    @Description("Look up current weather by city or location name")
    Function<WeatherRequest, WeatherResponse> currentWeather(
            WeatherService weatherService) {
        return weatherService::getWeather;
    }
}
~~~

Here:

- `@Bean` tells Spring to create and manage the function bean.
- The bean name is `currentWeather`, specified by the constant `CURRENT_WEATHER_TOOL`.
- `@Description` provides a description so the model understands its purpose.
- `Function<WeatherRequest, WeatherResponse>` is the execution logic.
- `WeatherService` is injected as a parameter of the bean factory method, so the function uses a Spring-managed service.

If no explicit name is declared, the `@Bean` method name is typically used as the bean name. For a dynamically resolved function bean, the bean name is also the tool name. Because this name is used in requests, declare it as a constant to prevent typos and enable controlled renaming.

`@Description` in the example is the Spring Framework annotation:

~~~java
import org.springframework.context.annotation.Description;
~~~

Without a description, Spring AI may fall back to using the method name as the default description. In practice, you should provide a clear description of the action, input data, and use case so the model selects the tool more accurately.

### Bean returning a ToolCallback

You can pre-build a `ToolCallback` bean if you want explicit control over the tool's name, schema, or metadata:

~~~java
@Configuration(proxyBeanMethods = false)
public class WeatherCallbackConfiguration {

    @Bean
    ToolCallback currentWeatherCallback(WeatherService weatherService) {
        return FunctionToolCallback
                .builder(
                        WeatherToolConfiguration.CURRENT_WEATHER_TOOL,
                        weatherService::getWeather
                )
                .description("Look up current weather by city or location name")
                .inputType(WeatherRequest.class)
                .build();
    }
}
~~~

Unlike a bean returning `Function`, this bean returns a `ToolCallback` that already has a `ToolDefinition`. The name seen by the model is taken from `ToolDefinition.name()`. If you need to rename the tool, change the name in the builder; the Spring bean name holding the callback can differ from the tool name.

Spring AI 1.0 Spring Boot auto-configuration provides `StaticToolCallbackResolver` with the `ToolCallback` beans in the ApplicationContext. This resolver looks up callbacks by the tool name in `ToolDefinition`.

## Name-based resolution with ToolCallbackResolver

`ToolCallbackResolver` is the abstraction for finding a callback by name:

~~~java
public interface ToolCallbackResolver {

    @Nullable
    ToolCallback resolve(String toolName);
}
~~~

When the application provides a name instead of a direct callback, Spring AI needs to find the matching callback to execute. In Spring AI 1.0's default configuration, a `DelegatingToolCallbackResolver` delegates the request across the appropriate resolvers in order.

The two key resolvers are:

| Resolver | Search Source | How Name Is Determined |
|---|---|---|
| `SpringBeanToolCallbackResolver` | Spring beans of type `Function`, `Supplier`, `Consumer`, `BiFunction` | Spring bean name |
| `StaticToolCallbackResolver` | Beans of type `ToolCallback` in the ApplicationContext | `ToolDefinition.name()` of the callback |

### SpringBeanToolCallbackResolver

This resolver handles functional interface beans. For example, the `currentWeather` bean declared above can be resolved by name:

~~~java
chatClient.prompt()
        .user("What is the weather in Da Nang right now?")
        .toolNames(WeatherToolConfiguration.CURRENT_WEATHER_TOOL)
        .call()
        .content();
~~~

In the request, `toolNames(...)` contains the function bean name. The resolver locates the matching bean, creates the corresponding callback, and provides the tool definition to the model. When the model returns a request to call `currentWeather`, the corresponding callback is used to invoke the function.

This approach works well when you want to keep function beans in the Spring context and specify tools by name where requests are built. It also lets you vary the provided tool set by context without injecting every function bean into every component that initiates a conversation.

### StaticToolCallbackResolver

This resolver handles pre-built `ToolCallback` beans. For example, the `currentWeatherCallback` bean above returns a `FunctionToolCallback`, and its tool name is `currentWeather`.

It can be resolved by name:

~~~java
chatClient.prompt()
        .user("What is the weather in Da Nang right now?")
        .toolNames(WeatherToolConfiguration.CURRENT_WEATHER_TOOL)
        .call()
        .content();
~~~

You can also inject the callback and provide it directly:

~~~java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;

@Service
public class WeatherAssistant {

    private final ChatClient chatClient;
    private final ToolCallback currentWeatherCallback;

    public WeatherAssistant(
            ChatModel chatModel,
            @Qualifier("currentWeatherCallback")
            ToolCallback currentWeatherCallback) {
        this.chatClient = ChatClient.create(chatModel);
        this.currentWeatherCallback = currentWeatherCallback;
    }

    public String ask(String question) {
        return chatClient.prompt()
                .user(question)
                .toolCallbacks(currentWeatherCallback)
                .call()
                .content();
    }
}
~~~

In this case, `toolCallbacks(...)` receives the concrete callback, so no bean name lookup is needed. The name displayed to the model is still `ToolDefinition.name()` inside the callback.
If the application has multiple `ToolCallback` beans, use `@Qualifier` or inject a list and select the appropriate callback to avoid bean ambiguity errors.

### When do you need a custom resolver?

The default resolvers cover two common sources: function beans and `ToolCallback` beans. If your application needs to look up callbacks from a custom registry, database, remote service, or per-tenant tool catalog, you can implement your own `ToolCallbackResolver` or configure an appropriate resolver chain.

Example of a static resolver configuration:

~~~java
@Bean
ToolCallbackResolver toolCallbackResolver(List<ToolCallback> callbacks) {
    return new StaticToolCallbackResolver(callbacks);
}
~~~

This replaces the default resolver with a resolver that uses the supplied list of callbacks. If the application needs both function beans and callback beans, the resolver configuration must preserve or combine the corresponding strategies; do not accidentally drop a needed resolver when replacing the auto-configured bean.

Do not write a custom resolver just to avoid passing a callback directly. A custom resolver is useful when you have genuine dynamic resolution requirements, such as selecting tools per tenant, module, or centrally managed registry.

## Providing tools directly for a request

In Spring AI 1.0, `ChatClient` offers methods to provide tools based on object kind:

| API | Accepts | Use When |
|---|---|---|
| `.tools(...)` | Objects with `@Tool` methods | You want Spring AI to create callbacks from tool objects |
| `.toolCallbacks(...)` | Pre-built `ToolCallback` instances | You want to provide specific callbacks |
| `.toolNames(...)` | Tool names | You want a resolver to resolve callbacks at runtime |

Example with an object containing `@Tool`:

~~~java
chatClient.prompt()
        .user("Look up order DH-1024")
        .tools(orderTools)
        .call()
        .content();
~~~

Example with a pre-built callback:

~~~java
chatClient.prompt()
        .user("Look up the weather in Da Nang")
        .toolCallbacks(currentWeatherCallback)
        .call()
        .content();
~~~

Example with a function bean name:

~~~java
chatClient.prompt()
        .user("Look up the weather in Da Nang")
        .toolNames(WeatherToolConfiguration.CURRENT_WEATHER_TOOL)
        .call()
        .content();
~~~

Tools provided at the request level apply only to that single call. This is the right choice when each task, user, or role requires a different set of tools.

## Providing default tools on ChatClient

If a set of tools is shared across requests created from the same `ChatClient.Builder`, you can configure them at the builder level:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTools(orderTools)
        .defaultToolCallbacks(currentWeatherCallback)
        .defaultToolNames(WeatherToolConfiguration.CURRENT_WEATHER_TOOL)
        .build();
~~~

The default methods correspond to the three request-level ways of providing tools:

- `defaultTools(...)`: tool objects with `@Tool` methods.
- `defaultToolCallbacks(...)`: pre-built callbacks.
- `defaultToolNames(...)`: names resolved by a resolver.

Default tools are shared across all requests created from the same builder. This is convenient for tools that genuinely need broad availability, such as time lookup or public information tools. However, write operations, administrative tools, or high-impact tools should not automatically appear in every request.

### Override rule between default and runtime tools in Spring AI 1.0

In Spring AI 1.0, if a request provides tools at runtime, the runtime set replaces the entire default tool set; it is not automatically appended to the defaults. For example:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultToolNames("currentWeather")
        .build();

// This request provides only orderLookup.
// Do not assume currentWeather is still retained.
String answer = chatClient.prompt()
        .user("Look up order DH-1024")
        .toolNames("orderLookup")
        .call()
        .content();
~~~

If a request needs both default tools and additional tools, supply the full desired list at the request level:

~~~java
String answer = chatClient.prompt()
        .user("Look up the weather and order status")
        .toolNames(
                WeatherToolConfiguration.CURRENT_WEATHER_TOOL,
                OrderToolConfiguration.ORDER_LOOKUP_TOOL
        )
        .call()
        .content();
~~~

This keeps the exact tool set sent to the model explicit at the call site. Always check the override rules for your Spring AI version before upgrading, because tool registration APIs and behavior change across major versions.

## Bean name and tool name are not always the same

The two kinds of names have different meanings:

- **Bean name:** identifies the object in the Spring ApplicationContext. For function beans handled by `SpringBeanToolCallbackResolver`, the bean name is also the tool name.
- **Tool name:** the identifier in `ToolDefinition` seen by the model. For a `ToolCallback` bean, this name comes from `ToolDefinition.name()`.

Example:

~~~java
@Bean("weatherFunctionBean")
@Description("Look up current weather")
Function<WeatherRequest, WeatherResponse> currentWeather(
        WeatherService weatherService) {
    return weatherService::getWeather;
}
~~~

The function bean above has the bean name `weatherFunctionBean`, so when using dynamic resolution you must provide that exact name:

~~~java
chatClient.prompt()
        .user("What is the weather in Hanoi?")
        .toolNames("weatherFunctionBean")
        .call()
        .content();
~~~

Meanwhile, if a bean returns a `ToolCallback` whose `ToolDefinition.name()` is `currentWeather`, the tool name used for resolution is `currentWeather`, even if the Spring bean holding the callback is named `weatherCallbackBean`.

Standardize names with constants if a name is used in multiple places:

~~~java
public final class ToolNames {

    public static final String CURRENT_WEATHER = "currentWeather";
    public static final String ORDER_LOOKUP = "orderLookup";

    private ToolNames() {
    }
}
~~~

For function beans, use the constant as the `@Bean` name. For `FunctionToolCallback`, use the constant as the name passed to the builder. When calling `toolNames(...)`, use the same constant. This reduces typos caused by string names that would otherwise only surface at runtime resolution.

## Restricting the tool set by request and permissions

Just because a function bean exists in the ApplicationContext does not mean every user is allowed to invoke it. Nor is callback resolution an authorization step.

The application should determine the tool set based on the authenticated identity and current task:

1. Authenticate the user at the web or application service layer.
2. Determine which tools the role or tenant is permitted to use.
3. Provide the appropriate objects, callbacks, or tool names to the request.
4. When the callback executes, the business service continues to verify permissions on the specific resource.
5. Log the tool name, authenticated user/tenant, outcome, and correlation ID according to your logging policy.

Do not rely on the tool name requested by the model for authorization. A model can only request a tool from the set the application provided; the backend must still verify whether the user is allowed to view or modify the data.

For sensitive operations, prefer providing tools per request after the application establishes context. Avoid placing tools that delete data, issue refunds, modify permissions, or submit transactions into a shared default list. If using dynamic resolution, restrict which tool names can be supplied and ensure the resolver does not expose a broader catalog than application policy permits.

## Version compatibility notes

The `toolNames(...)`, `defaultToolNames(...)`, and `SpringBeanToolCallbackResolver` examples in this lesson belong to the Spring AI 1.0.x API. Spring AI 2.0 removed `SpringBeanToolCallbackResolver` and the `toolNames()` API used to resolve `Function`/`Supplier`/`Consumer` beans by name. When upgrading to 2.x, migrate to explicit `ToolCallback` registration or objects with `@Tool` methods according to that version's migration guide.

Therefore, before copying examples, check the Spring AI version in your project's BOM and consult the matching documentation. Do not mix 1.0 tool registration code with 2.x guides.

## Testing tool creation, resolution, and provision

Test the three steps separately to pinpoint where a failure occurs:

- **Testing bean creation:** whether the ApplicationContext has the bean with the right name and type; whether dependencies are injected; whether the description is present.
- **Testing resolution:** whether `ToolCallbackResolver.resolve(name)` returns the expected callback or `null`; whether tool names conflict or have typos.
- **Testing provision:** whether the request includes the right names or callbacks; whether the schema sent to the model is accurate; whether unrelated tools are accidentally included.

Example of verifying a function bean in the Spring context:

~~~java
@SpringBootTest
class WeatherToolRegistrationTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void shouldRegisterWeatherFunctionBean() {
        Function<WeatherRequest, WeatherResponse> function =
                applicationContext.getBean(
                        WeatherToolConfiguration.CURRENT_WEATHER_TOOL,
                        Function.class
                );

        assertThat(function).isNotNull();
    }
}
~~~

With a resolver, you can verify callback lookup by name:

~~~java
@Autowired
ToolCallbackResolver toolCallbackResolver;

@Test
void shouldResolveWeatherToolByName() {
    ToolCallback callback = toolCallbackResolver.resolve(
            WeatherToolConfiguration.CURRENT_WEATHER_TOOL
    );

    assertThat(callback).isNotNull();
    assertThat(callback.getToolDefinition().name())
            .isEqualTo(WeatherToolConfiguration.CURRENT_WEATHER_TOOL);
}
~~~

These tests illustrate what to verify; in a real project, ensure the `ToolCallbackResolver` bean and related dependencies are declared in the test context. If you want to verify model behavior, add a separate integration test. There is no need to call a real model just to verify that Spring created a bean or that the resolver found a callback.

## Common mistakes

- **Assuming `@Bean` automatically provides the tool to every request:** a bean is only an object in the ApplicationContext. The application still must provide the tool through the appropriate API.
- **Confusing `@Tool` components with function beans:** `SpringBeanToolCallbackResolver` handles function-family beans; objects with `@Tool` methods are typically passed via `.tools(object)` or `.defaultTools(object)`.
- **Using the method name instead of the bean name:** function beans are resolved by bean name. If `@Bean("...")` specifies an explicit name, you must use that exact name.
- **Confusing bean name with `ToolDefinition.name`:** `ToolCallback` beans are identified by the name in their definition when using the static resolver.
- **Inconsistent tool naming:** string typos only appear at runtime. Use constants for shared names.
- **Putting all tools in the default list:** sensitive tools may end up exposed in unintended requests. Select tools per request.
- **Assuming runtime tools append to defaults:** in Spring AI 1.0, runtime tools replace defaults. Provide the full list if you need to combine them.
- **Replacing the default resolver and dropping needed resolvers:** a custom resolver configuration must retain the resolution sources the application relies on.
- **Treating the resolver as an authorization layer:** successfully resolving a callback does not prove the user is authorized to access the resource.

## Pre-provision checklist

- [ ] Bean is created with the correct name and type.
- [ ] Function bean has a clear `@Description`, or callback has an appropriate `ToolDefinition` description.
- [ ] Tool name is unique within the request's tool set.
- [ ] Chosen between providing objects, callbacks, or names as needed.
- [ ] If using `toolNames`, the resolver can locate the callback.
- [ ] If using a `ToolCallback` bean, `ToolDefinition.name()` matches the resolved name.
- [ ] Request tool set fits the user, tenant, and task.
- [ ] Default/runtime override rules of the Spring AI version in use are understood.
- [ ] Business services still enforce authorization when the callback executes.
- [ ] Tests cover bean creation, resolution, and provision.

## Design takeaways

Bean creation is the step of registering an object in the Spring ApplicationContext. Name-based resolution is the step of finding the matching `ToolCallback` through `ToolCallbackResolver`. Tool provision is the step of attaching objects, callbacks, or names to a request so the model knows which capabilities are available.

In Spring AI 1.0.x, function beans are resolved by Spring bean name; `ToolCallback` beans are resolved by `ToolDefinition.name()`. You can provide tools directly with `.tools(...)` or `.toolCallbacks(...)`, or use `.toolNames(...)` for dynamic resolution. Scope tools per request whenever permissions or purposes differ, and always enforce authorization checks inside your business services.

## References

- [Spring AI 1.0.9 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 1.0.9 API — ChatClient.Builder](https://docs.spring.io/spring-ai/docs/1.0.9/api/org/springframework/ai/chat/client/ChatClient.Builder.html)
- [Spring AI Upgrade Notes — Tool registration changes in 2.0](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
