# Evaluating Resolution Fallback Behavior Across Versions

In Spring AI, **ToolCallbackResolver** looks up a callback by the tool name returned by the model. This mechanism supports dynamic tool registration, but resolution behavior changed significantly between Spring AI 1.x and 2.x. In particular, starting from **2.0.1**, fallback to the resolver for a tool not attached to the request is disabled by default.

When upgrading, three concerns must be separated:

1. **Tool definition and registration:** whether a tool is created from **@Tool**, **FunctionToolCallback**, **MethodToolCallback**, or a custom **ToolCallback**.
2. **Name resolution:** **ToolCallbackResolver** maps a name sent by the model into an executable callback.
3. **Resolution fallback:** when the tool name is not in the callback set attached to the request, whether **ToolCallingManager** is permitted to look up that callback via the resolver.

These three mechanisms are related but not synonymous. A **ToolCallback** bean can be known to the resolver while still not permitted to execute in a request if fallback is off.

## 1. What Does ToolCallbackResolver Do?

**ToolCallbackResolver** is an interface responsible for locating the **ToolCallback** matching a tool name:

~~~java
public interface ToolCallbackResolver {

    ToolCallback resolve(String toolName);
}
~~~

The **resolve(...)** method receives a tool name and returns a callback if found; if no matching callback exists, it may return **null**. The resolver only handles looking up the callback. **ToolCallingManager** is the component that orchestrates and invokes the callback for execution.

General flow:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Model as Model
    participant Manager as ToolCallingManager
    participant Resolver as ToolCallbackResolver
    participant Callback as ToolCallback

    App->>Model: Prompt + supplied tool definitions
    Model-->>Manager: Tool call with name and arguments
    Manager->>Manager: Search request callbacks
    alt Callback is in request
        Manager->>Callback: call(arguments, context)
        Callback-->>Manager: Tool result
    else Callback not in request and fallback enabled
        Manager->>Resolver: resolve(toolName)
        alt Resolver finds callback
            Resolver-->>Manager: ToolCallback
            Manager->>Callback: call(arguments, context)
            Callback-->>Manager: Tool result
        else Resolver does not find callback
            Resolver-->>Manager: null
            Manager-->>App: No matching callback
        end
    else Callback not in request and fallback disabled
        Manager-->>App: Tool not resolved/executed
    end
    Manager-->>Model: Send result for model to continue
~~~

The standard path is for the application to explicitly attach callbacks to the request via **.tools(...)**, or set a default group via **.defaultTools(...)**. Fallback is only a secondary path when the model returns a name absent from the request's callback list.

## 2. How Resolution Worked in Spring AI 1.0.x and 1.1.x

In 1.x versions, Spring AI used **DelegatingToolCallbackResolver** by default to delegate lookups across multiple resolvers:

- **SpringBeanToolCallbackResolver** looked up Spring beans of type **Function**, **Supplier**, **Consumer**, or **BiFunction**.
- **StaticToolCallbackResolver** searched a preconfigured list of **ToolCallback** instances. With Spring Boot auto-configuration, this list was populated from beans of type **ToolCallback** in the application context.

For function beans, the bean name served as the tool name. You could supply that name to the model via **toolNames(...)** or declare defaults via **defaultToolNames(...)**:

~~~java
import java.util.function.Function;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Description;

@Configuration(proxyBeanMethods = false)
class WeatherTools {

    @Bean
    @Description("Look up the current weather by city name.")
    Function<WeatherRequest, WeatherResponse> currentWeather(
            WeatherService weatherService) {
        return weatherService::getWeather;
    }
}
~~~

In Spring AI 1.x, a request could select the function bean by name:

~~~java
String answer = chatClient.prompt()
    .user("What is the weather in Da Nang right now?")
    .toolNames("currentWeather")
    .call()
    .content();
~~~

The client side passed tool names; the server side used **ToolCallbackResolver** to locate the matching callback. The tool names chosen for the request determined which tools were included in that chat request.

The **WeatherRequest**, **WeatherResponse**, and **WeatherService** types in this example represent existing business components of the application.

Default tools could be declared with **defaultToolNames(...)**:

~~~java
ChatClient client = ChatClient.builder(chatModel)
    .defaultToolNames("currentWeather")
    .build();
~~~

Default tools were shared across requests created from that builder. Be careful with default groups because a tool can end up appearing in requests that do not need it.

### Key 1.x Characteristics to Remember

| Component | Behavior in 1.x |
| --- | --- |
| **ToolCallbackResolver** | Resolves a tool name to a callback |
| **DelegatingToolCallbackResolver** | Delegates lookup across multiple resolvers |
| **SpringBeanToolCallbackResolver** | Looks up function-style beans by name |
| **StaticToolCallbackResolver** | Looks up callbacks from a static list, including **ToolCallback** beans |
| **toolNames(...)** | Selects function beans by name for a request |
| **defaultToolNames(...)** | Selects function beans by name as request defaults |

In 1.x, registering function beans by name was convenient but less type-safe than passing callbacks directly. If a bean was renamed or a name was mistyped in **toolNames(...)**, errors surfaced only at runtime.

## 3. Major Changes in Spring AI 2.0

Spring AI 2.0 removed **SpringBeanToolCallbackResolver** and the **toolNames(...)** API. The pattern of registering bare function beans and asking the model to invoke them by bean name is no longer supported.

Legacy example:

~~~java
@Bean
@Description("Look up weather by city name.")
Function<WeatherRequest, WeatherResponse> currentWeather(
        WeatherService weatherService) {
    return weatherService::getWeather;
}

// Spring AI 1.x
chatClient.prompt()
    .user("What is the weather in Da Nang?")
    .toolNames("currentWeather")
    .call()
    .content();
~~~

In Spring AI 2.x, register an explicit **ToolCallback** instead:

~~~java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class WeatherToolConfiguration {

    @Bean
    ToolCallback currentWeather(WeatherService weatherService) {
        return FunctionToolCallback.builder(
                "currentWeather",
                weatherService::getWeather
            )
            .description("Look up the current weather by city name.")
            .inputType(WeatherRequest.class)
            .build();
    }
}
~~~

Then pass the callback into the request:

Assuming the bean is injected into the assistant service as **currentWeather**:

~~~java
String answer = chatClient.prompt()
    .user("What is the weather in Da Nang?")
    .tools(currentWeather)
    .call()
    .content();
~~~

You can use methods annotated with **@Tool** instead of **FunctionToolCallback** if you prefer annotation-style declaration. The key shift in 2.0 is that tools must be represented by a **ToolCallback** or an object with **@Tool** methods, rather than a bare function bean looked up solely by name.

### Default Resolver in 2.0

**ToolCallbackResolver** still exists. The default resolver uses **StaticToolCallbackResolver** populated with **ToolCallback** beans from the application context. Therefore, the 2.0 change does not mean Spring AI dropped name resolution; what was removed is looking up raw **Function**/**Supplier**/**Consumer**/**BiFunction** beans via **SpringBeanToolCallbackResolver** and the **toolNames(...)** API.

## 4. Change in Spring AI 2.0.1: Fallback Disabled by Default

A change independent of removing **SpringBeanToolCallbackResolver** arrived in **2.0.1**: **DefaultToolCallingManager** no longer automatically looks up and executes global callbacks when the model requests a tool absent from the request's callback list.

Before this change, the manager could fall back to the application-level **ToolCallbackResolver**. Because the default resolver is built from **ToolCallback** beans, a callback bean could execute even when the current request did not attach it.

Since 2.0.1:

- Only tools attached to the request via **.tools(...)**, **.defaultTools(...)**, or **ToolCallingChatOptions.toolCallbacks(...)** execute by default.
- A tool known only to the resolver and not attached to the request will not execute via the default fallback path.
- You can explicitly restore the previous behavior via a property or builder option.

Configuration property:

~~~properties
spring.ai.tools.resolution.fallback.enabled=false
~~~

This is the default value from 2.0.1 onward and in Spring AI 2.1. If fallback really must be allowed:

~~~properties
spring.ai.tools.resolution.fallback.enabled=true
~~~

When creating **ToolCallingManager** manually, you can enable the same behavior on the builder:

~~~java
ToolCallingManager toolCallingManager = ToolCallingManager.builder()
    .toolCallbackResolver(toolCallbackResolver)
    .resolutionFallbackEnabled(true)
    .build();
~~~

If **.resolutionFallbackEnabled(true)** is omitted, the builder defaults to **false**.

## 5. Version-by-Version Behavior Matrix

| Version | Default Resolver | Registering Function Beans by Name | Handling Tools Not Attached to Request |
| --- | --- | --- | --- |
| 1.0.x | **DelegatingToolCallbackResolver**: Spring bean resolver + static resolver | Yes; using **toolNames(...)** and **defaultToolNames(...)** | Client selects tool names explicitly; does not use 2.x fallback property |
| 1.1.x | Same as 1.0.x | Yes; **toolNames(...)** remains supported | Same 1.x explicit tool-name selection model |
| 2.0.0 | **StaticToolCallbackResolver** for **ToolCallback** beans | No; **SpringBeanToolCallbackResolver** and **toolNames(...)** were removed | Legacy fallback behavior still active prior to the 2.0.1 change |
| 2.0.1+ | Resolver for registered **ToolCallback** instances | No | Disabled by default; can be re-enabled via property/builder |
| 2.1.0 | **StaticToolCallbackResolver** with **ToolCallback** beans and **ToolCallbackProvider** beans (excluding MCP providers) | No | Disabled by default |

The two 2.0 milestones should be read separately:

1. **2.0.0:** changed how tools are defined and registered; removed the bare function bean resolver and **toolNames(...)**.
2. **2.0.1:** changed fallback permissions; callbacks known to the resolver but not attached to the request no longer execute automatically.

Do not conflate these two changes. An application might have migrated properly to **ToolCallback** beans on 2.0.0 while still relying on global fallback; upon upgrading to 2.0.1, execution behavior will change unless callbacks are attached to requests.

## 6. Distinguishing Resolver-Known Callbacks from Permitted Callbacks

Consider an application with three tools:

- **lookupOrder**: look up an order.
- **refundOrder**: issue a refund.
- **deleteCustomer**: delete a customer record.

Assume all three are **ToolCallback** beans and known to the default resolver. A request attaches only **lookupOrder**.

| Condition | Fallback Disabled | Fallback Enabled |
| --- | --- | --- |
| Model calls **lookupOrder** | Callback is in request, so it executes | Callback is in request, so it executes |
| Model calls **refundOrder** | Not resolved via resolver for execution | Can be resolved and executed via resolver |
| Model calls **deleteCustomer** | Not resolved via resolver for execution | Can be resolved and executed via resolver |
| Model calls a nonexistent name | No callback found | Resolver also finds no callback |

Enabling fallback means any tool reachable through the resolver can potentially execute whenever the model sends the matching name, including destructive tools. It does not check user roles, resource permissions, or whether the tool fits the current request.

One important detail: fallback does not add the missing tool's definition to the prompt. It only provides a callback lookup path after the manager receives a tool name in the response. Therefore, do not treat fallback as a tool discovery mechanism or a replacement for sending tool definitions to the model.

## 7. Why Is Fallback Disabled by Default?

When a request attaches only a subset of tools, the application is usually constraining what capabilities the model is allowed to invoke in that turn. If the manager can fall back to every global **ToolCallback** bean, that boundary widens.

For example:

- A read-only lookup request needs only read access, while the global resolver also contains update and delete tools.
- The model emits a tool name not in the request, either by mistake or due to earlier conversation content.
- The manager finds the callback in the resolver and executes it even though the application never intended to grant that tool to the current request.

That is why fallback has been disabled by default since 2.0.1. Re-enable it only when the application tightly controls the set of tools the resolver can return and enforces authentication and authorization at execution time.

Even with fallback disabled, attaching a tool to a request does not replace authorization. A callback present in the request must still verify that the user has permission to read or mutate the target resource. A tool name and the fact that the model requested it are not proof of authorization.

## 8. Default Resolver in Spring AI 2.1

In Spring AI 2.1, the default resolver is configured from:

- Beans of type **ToolCallback** in the application context.
- Callbacks supplied by **ToolCallbackProvider** beans.

MCP providers are an exception: Spring AI does not automatically enumerate them in the default resolver because calling **getToolCallbacks()** could trigger network round-trips to every MCP server at startup. If an application uses MCP tools, inject the provider and attach it explicitly to **ChatClient** via **.tools(...)** or **.defaultTools(...)**.

You can declare a custom resolver when a different strategy is needed, such as looking up from a database registry, classpath, or remote service:

~~~java
import java.util.List;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.resolution.StaticToolCallbackResolver;
import org.springframework.ai.tool.resolution.ToolCallbackResolver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ToolResolverConfiguration {

    @Bean
    ToolCallbackResolver toolCallbackResolver(
            List<ToolCallback> toolCallbacks) {
        return new StaticToolCallbackResolver(toolCallbacks);
    }
}
~~~

The snippet above illustrates creating a resolver from a static callback list. If a dynamic source is needed, implement **ToolCallbackResolver** to look up by name and return the matching callback or **null**:

~~~java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.resolution.ToolCallbackResolver;
import org.springframework.stereotype.Component;

@Component
public class RegistryToolCallbackResolver implements ToolCallbackResolver {

    private final ToolRegistry toolRegistry;

    public RegistryToolCallbackResolver(ToolRegistry toolRegistry) {
        this.toolRegistry = toolRegistry;
    }

    @Override
    public ToolCallback resolve(String toolName) {
        return toolRegistry.findCallback(toolName).orElse(null);
    }
}
~~~

**ToolRegistry** in the example is an application-defined business interface. The resolver should not execute business operations inside **resolve(...)**; it should only locate the callback. The returned callback handles arguments and invokes the service.

When supplying a custom resolver, explicitly define how it replaces the auto-configured resolver according to your Spring version's configuration rules. Do not define multiple resolver beans in the same role without clear selection rules.

## 9. Differences in the ChatModel Execution Loop Between 1.x and 2.x

Beyond the resolver, Spring AI 2.0 also changed where the tool calling loop is orchestrated:

- In 1.x, **ChatModel** implementations ran an internal tool execution loop via **ToolCallingManager**.
- Starting in 2.0, **ChatClient** uses **ToolCallingAdvisor** to orchestrate the tool calling loop.
- If calling **ChatModel** directly in 2.x, the response may contain tool calls, and the application must orchestrate the loop itself, typically via **ToolCallingManager**.

This change is distinct from resolution fallback. An application can use **ChatClient** and **ToolCallingAdvisor** while configuring fallback; conversely, it can orchestrate **ChatModel** directly with fallback disabled.

For most applications, using **ChatClient** and attaching callbacks explicitly is the easiest path to control:

~~~java
String answer = ChatClient.create(chatModel)
    .prompt()
    .user(question)
    .tools(orderReadTools)
    .call()
    .content();
~~~

If creating **ToolCallingManager** manually, configure both **ToolCallbackResolver** and **resolutionFallbackEnabled(...)** according to your application's policy. Do not assume that passing a resolver to the manager automatically enables fallback.

## 10. Migration Strategy from 1.x to 2.x

When upgrading, proceed in this order:

1. **Locate legacy APIs:** find **toolNames(...)**, **defaultToolNames(...)**, **SpringBeanToolCallbackResolver**, and beans returning **Function**, **Supplier**, **Consumer**, or **BiFunction** used as tools.
2. **Create explicit callbacks:** convert function beans into **FunctionToolCallback** beans, or move the logic into **@Tool** methods.
3. **Attach callbacks to requests:** use **.tools(...)** or **.defaultTools(...)** matching the intended usage scope.
4. **Assess fallback:** check whether the application relies on executing global tools even when requests do not attach those callbacks.
5. **Keep fallback off unless clearly required:** do not enable **spring.ai.tools.resolution.fallback.enabled** merely as a workaround for forgetting to attach callbacks.
6. **Enforce permissions inside callbacks:** verify identity and per-resource permissions in the business service.
7. **Re-test all invocation paths:** including tools in the request, tools only in the resolver, nonexistent tools, and permission-denied tools.

Recommended configuration for applications that want per-request tool scoping:

~~~properties
# Default since Spring AI 2.0.1+: only execute tools attached to the request
spring.ai.tools.resolution.fallback.enabled=false
~~~

If fallback behavior is required for a specific architectural reason, document the rationale, constrain the callbacks the resolver can return, and add security tests for every tool category.

## 11. Testing the Resolver and Fallback

Test the resolver and the manager's fallback decision separately.

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Resolver finds tool | Call **resolve("lookupOrder")** with a registered name | Returns the matching callback |
| Resolver does not find tool | Call with a nonexistent name | Returns **null** |
| Tool in request | Fallback disabled, callback attached to request | Callback still executes |
| Tool not in request | Fallback disabled, resolver knows the tool | Global callback does not execute |
| Tool not in request | Fallback enabled, resolver knows the tool | Manager can resolve and execute the callback |
| Tool does not exist | Fallback enabled, resolver returns **null** | No callback to execute; error is handled via tool calling flow |
| Unauthorized sensitive tool | Callback is found, but user lacks permission | Service denies business execution |
| Callback from provider | Provider is registered in context | Default resolver receives callbacks per version rules |
| MCP provider | MCP provider is configured | Inject and attach provider explicitly to request/client |

For integration tests, use a callback with a counter or mock service to confirm whether it was actually invoked. Checking only the model's final answer is insufficient, because the model can respond in various ways and might not invoke a tool on a given run.

When testing fallback, verify that the request genuinely does not include the callback under test. If you accidentally attach the callback via **.defaultTools(...)**, the test will not prove fallback behavior.

## 12. Diagnosing Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **toolNames(...)** fails to compile in 2.x | API was removed | Create an explicit **ToolCallback** and pass via **.tools(...)** |
| Function bean not found in 2.x | **SpringBeanToolCallbackResolver** was removed | Use a **FunctionToolCallback** bean |
| ToolCallback bean exists but never runs | Callback not attached to request and fallback is off | Pass callback/provider via **.tools(...)** or **.defaultTools(...)** |
| Resolver returns **null** | Name sent by model mismatches or callback not registered | Check tool name, registry, and callback providers |
| Tool missing from request | Callback or provider not attached to ChatClient | Check **.tools(...)** and **.defaultTools(...)** |
| Default tool not called when adding runtime tools in 1.x | With 1.x name-based APIs, runtime tool names can override default tool names | Check version-specific override rules; do not blindly apply 2.x rules |
| Sensitive tool runs even though request omitted it | Fallback is enabled and resolver holds that callback | Disable fallback or restrict registry and execution permissions |
| MCP tool absent from 2.1 default resolver | MCP providers are not eagerly listed into the resolver | Inject MCP provider and pass explicitly via **.tools(...)** or **.defaultTools(...)** |

When reading examples online, always check the exact release branch of the documentation. A 1.1 example using **toolNames(...)** may be completely valid on 1.1.8 yet fail to compile on 2.x.

## 13. Selection Principles

- Prefer attaching callbacks explicitly to requests via **.tools(...)** when the tool set changes by task or user permissions.
- Use **.defaultTools(...)** only for tools genuinely appropriate for every request on that client.
- Use a custom **ToolCallbackResolver** when runtime name lookup from a dynamic registry is needed; do not build a resolver just to avoid explicit callback registration.
- Keep resolution fallback disabled as the default from 2.0.1 onward.
- If fallback is enabled, tightly bound the callbacks the resolver can return and verify permissions inside callbacks/services.
- Never treat the resolver finding a callback as proof that the user is authorized to invoke it.
- Test against the exact Spring AI version pinned in your dependency management.

## Hands-On Exercise

An application running Spring AI 1.1.8 has a **Function<CustomerQuery, CustomerProfile>** bean named **customerProfile**, and requests call **.toolNames("customerProfile")**. The application needs to upgrade to Spring AI 2.1.

Perform the following steps:

1. Convert the function bean into a **FunctionToolCallback** bean named **customerProfile**, with a description and **inputType(CustomerQuery.class)**.
2. Replace **.toolNames("customerProfile")** with **.tools(customerProfileCallback)**.
3. Create a privileged **deleteCustomer** tool without attaching it to lookup requests.
4. Confirm that with fallback disabled by default, the model cannot execute **deleteCustomer** merely because the callback exists in the application context.
5. Try enabling fallback in an isolated test configuration and observe that the callback can be resolved if the model emits the matching name.
6. Add service-level authorization checks so that even if the callback is resolved, an unauthorized user still cannot delete a customer.

Once finished, explain why **ToolCallbackResolver** still exists in 2.1 even though fallback is disabled by default, and why fallback should not be enabled merely to preserve the behavior of a 1.x application.

## Key Takeaways

In Spring AI 1.x, **DelegatingToolCallbackResolver** could resolve both function-style beans and **ToolCallback** beans; **toolNames(...)** allowed selecting tools by name. Spring AI 2.0 removed **SpringBeanToolCallbackResolver** and **toolNames(...)**, requiring explicit callback registration. Since 2.0.1, fallback to the resolver for tools not attached to the request is disabled by default; 2.1 preserves this default. Prefer **.tools(...)** and **.defaultTools(...)** to make the allowed tool set per request explicit. Only enable fallback when there is a clear architectural need, the resolver is tightly scoped, and callbacks still enforce authorization at runtime.

## References

- [Spring AI 1.0.9 — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 1.1.8 — Tool Calling](https://docs.spring.io/spring-ai/reference/1.1/api/tools.html)
- [Spring AI 2.0.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI Upgrade Notes — Tool Resolution Fallback](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
