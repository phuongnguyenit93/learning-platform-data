# Building ToolDefinition and Metadata for a Method

Spring AI can generate tools from methods annotated with `@Tool`. When explicit control over the tool definition is needed, the application can construct a `ToolDefinition` itself, bind that definition to a Java method via `MethodToolCallback`, and add execution behavior through `ToolMetadata`.

These three components have distinct responsibilities. `ToolDefinition` describes what the model sees: name, description, and input JSON Schema. `ToolMetadata` carries metadata controlling how the tool result is handled, such as `returnDirect`. `MethodToolCallback` connects the definition to the Java object and method that are actually invoked on a tool call.

In Spring AI, the model still only selects tools and generates arguments. The application registers callbacks, validates context, and lets the Java method invoke the business service. This lesson progresses from a simple method to a manually constructed callback, then explains how to register, test, and maintain security boundaries.

After this lesson, you will be able to:

- Distinguish `ToolDefinition`, `ToolMetadata`, and `MethodToolCallback`.
- Create an input JSON Schema matching a Java method's signature.
- Use reflection to select the right `Method` and bind it to an execution target object.
- Register callbacks manually with `ChatClient`.
- Choose `returnDirect` metadata based on how the application wants results handled.
- Test the callback's definition, argument conversion, and execution behavior.

## 1. Three Components in a Method Tool Callback

A method-based callback can be understood across three layers:

| Component | Question It Answers | Main Content |
|---|---|---|
| `ToolDefinition` | Which tool is the model allowed to request and what data must it send? | Name, description, input JSON Schema |
| `ToolMetadata` | What metadata does the application want the framework to follow when handling tool results? | E.g., whether to return the result directly to the caller or send it back to the model |
| `MethodToolCallback` | When requested, which method on which object will Java invoke? | Target object, `Method`, definition, and metadata |

Overall flow:

```mermaid
flowchart TD
    A[ToolDefinition: name, description, inputSchema] --> C[MethodToolCallback]
    B[ToolMetadata: returnDirect, ...] --> C
    D[Java object + Method] --> C
    C --> E[ToolCallback registered with ChatClient]
    E --> F[Model emits ToolCall]
    F --> G[Callback converts arguments and invokes Method]
    G --> H[Business service]
    H --> I[Tool result]
    I --> J{ToolMetadata}
    J -->|returnDirect false| K[Send result back to model]
    J -->|returnDirect true| L[Return result via direct flow]
```

The key point to remember is that the tool definition and execution code are connected at the callback. Names and schemas do not perform actions by themselves; a Java method does not appear to the model automatically unless the application registers the callback.

## 2. `ToolDefinition` Describes the Contract the Model Sees

`ToolDefinition` contains three essential parts:

- `name`: a tool name unique within the set of tools provided for a turn.
- `description`: describes the purpose, usage conditions, and limitations of the tool.
- `inputSchema`: JSON Schema describing the argument structure the model must generate.

For example, a tool that fetches weather by city might expose the following input contract:

```json
{
  "type": "object",
  "properties": {
    "city": {
      "type": "string",
      "description": "Name of the city to look up weather for"
    }
  },
  "required": ["city"],
  "additionalProperties": false
}
```

The schema above describes an object with a string field `city`. When the model requests the tool, the arguments might look like:

```json
{
  "city": "Hanoi"
}
```

The schema is a data contract. It helps the model produce the right structure, but it does not verify that the city exists, guarantee the service is running, or grant access permissions.

## 3. `ToolMetadata` Controls Result Handling

`ToolMetadata` carries additional information about how the framework handles the callback. A common property is `returnDirect`.

- `returnDirect(false)`: the tool result is fed back into the conversation cycle so the model can interpret, summarize, or continue calling tools.
- `returnDirect(true)`: the tool result is returned directly through an execution flow supporting `returnDirect`, without asking the model to generate another explanatory response after that tool.

Example creating metadata:

```java
ToolMetadata metadata = ToolMetadata.builder()
    .returnDirect(false)
    .build();
```

Choose `returnDirect(false)` when the tool returns raw data that the model needs to explain in natural language, such as a weather summary or product comparison. Choose `true` when the tool result is already suitable content to return directly per the application's contract, such as a confirmation string or a pre-formatted payload.

Do not enable `returnDirect` just to save one model round-trip if the result is not yet suitable for the user interface. Direct results must have a stable format, contain no internal details, and be handled properly by the caller. When multiple tool calls occur in a single response, check the `returnDirect` coordination rules of your Spring AI version; do not assume one direct-returning callback will cause all results in the turn to merge in a particular way.

## 4. Preparing the Java Method to Invoke

We use a hypothetical weather service and an adapter class with a `getWeather` method. The method takes a `city` parameter and returns a small DTO.

```java
public record WeatherReport(
    String city,
    String condition,
    int temperatureCelsius
) {}
```

```java
public class WeatherTools {

    private final WeatherService weatherService;

    public WeatherTools(WeatherService weatherService) {
        this.weatherService = weatherService;
    }

    public WeatherReport getWeather(String city) {
        if (city == null || city.isBlank()) {
            throw new IllegalArgumentException("city must not be blank");
        }

        return weatherService.getCurrentWeather(city.strip());
    }
}
```

In this example, the method does not need `@Tool` because we will explicitly create `ToolDefinition` and `MethodToolCallback`. If you want annotations to let the framework infer definitions automatically, you can annotate the method with `@Tool` and use `ToolCallbacks.from(...)` as learned in the declarative method lesson.

Keep the adapter method small. The service is responsible for calling data sources, applying business rules, and handling downstream errors. A tool method should never contain arbitrary SQL queries or accept a generic command capable of executing any action.

## 5. Creating `ToolDefinition` with the Builder

Spring AI provides a builder to create `ToolDefinition`. We declare the name, description, and input schema in Java code:

```java
import org.springframework.ai.tool.definition.ToolDefinition;

ToolDefinition definition = ToolDefinition.builder()
    .name("get_weather")
    .description("Look up current weather by city name. "
        + "Only reads weather information, does not modify data.")
    .inputSchema("""
        {
          "type": "object",
          "properties": {
            "city": {
              "type": "string",
              "description": "Name of the city to look up weather for"
            }
          },
          "required": ["city"],
          "additionalProperties": false
        }
        """)
    .build();
```

The schema is passed as a JSON string. Java text blocks make multiline JSON easy to read. When creating a definition this way, the application is responsible for ensuring the JSON is valid and matches the method bound in the next step.

The name `get_weather` must be stable and not collide with other tools in the same tool set. The description should be clear enough for the model to distinguish it from other tools, such as `get_weather_forecast` or `search_weather_alerts`.

## 6. Finding the `Method` via Reflection

`MethodToolCallback` needs to know the specific Java method to invoke. You can obtain the `Method` from the class using reflection:

```java
import java.lang.reflect.Method;

Method method = WeatherTools.class.getMethod("getWeather", String.class);
```

`getMethod` searches for a public method by name and parameter types. If the class has overloads with the same name, you must specify the exact parameter types. If no matching method is found, reflection throws `NoSuchMethodException`.

Do not select a method by name alone when overloads exist. For instance, `getWeather(String)` and `getWeather(String, Unit)` are two different signatures; the schema and callback must bind to the exact signature the application intends to execute.

The target object (`toolObject`) must be an instance compatible with the class declaring the method. When the callback invokes an instance method, Spring AI uses this object as the receiver. The object can be Spring-managed and have its service injected via constructor as shown in the example.

## 7. Building `MethodToolCallback`

Once you have `ToolDefinition`, `ToolMetadata`, `Method`, and the target object, assemble them into a callback:

```java
import java.lang.reflect.Method;

import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.metadata.ToolMetadata;
import org.springframework.ai.tool.method.MethodToolCallback;

Method method = WeatherTools.class.getMethod("getWeather", String.class);

ToolDefinition definition = ToolDefinition.builder()
    .name("get_weather")
    .description("Look up current weather by city name.")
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

ToolMetadata metadata = ToolMetadata.builder()
    .returnDirect(false)
    .build();

ToolCallback callback = MethodToolCallback.builder()
    .toolDefinition(definition)
    .toolMetadata(metadata)
    .toolObject(weatherTools)
    .toolMethod(method)
    .build();
```

`MethodToolCallback` implements the `ToolCallback` abstraction. It holds the tool definition and information about the method to execute. Upon receiving tool input, the callback converts JSON arguments into the corresponding Java parameters and invokes the method on `weatherTools`.

The builder cleanly separates what is described to the model from execution. Make sure:

- `definition.name()` matches the tool the application intends to expose.
- `inputSchema` accurately describes the names and types of the method parameters.
- `toolMethod` is an existing method with a compatible signature.
- `toolObject` is an object of the right class with all dependencies initialized.
- `toolMetadata` reflects how the application wants the result handled.

The examples use the Spring AI 1.x API which has `MethodToolCallback.builder()` and `ToolDefinition`/`ToolMetadata` types. When using another version, verify the builder API of the exact dependency declared in your project; do not mix packages or builder signatures across versions.

## 8. Registering the Callback with `ChatClient`

After building the callback, the application passes it into the call via `.toolCallbacks(...)`:

```java
String answer = chatClient.prompt()
    .user("What is the current weather in Hanoi?")
    .toolCallbacks(callback)
    .call()
    .content();
```

You can create the callback in a configuration bean for reuse:

```java
@Configuration
public class WeatherToolConfiguration {

    @Bean
    ToolCallback weatherToolCallback(WeatherTools weatherTools)
            throws NoSuchMethodException {

        Method method = WeatherTools.class.getMethod("getWeather", String.class);

        ToolDefinition definition = ToolDefinition.builder()
            .name("get_weather")
            .description("Look up current weather by city name.")
            .inputSchema("""
                {
                  "type": "object",
                  "properties": {
                    "city": { "type": "string" }
                  },
                  "required": ["city"],
                  "additionalProperties": false
                }
                """)
            .build();

        return MethodToolCallback.builder()
            .toolDefinition(definition)
            .toolObject(weatherTools)
            .toolMethod(method)
            .toolMetadata(ToolMetadata.builder().returnDirect(false).build())
            .build();
    }
}
```

Then inject the callback bean into your assistant or conversation service. If registering a callback as a fixed bean, ensure the target object is safe when used concurrently by multiple requests. Avoid storing per-user data in mutable fields on `WeatherTools` or a singleton callback.

Per-call registration helps scope the tool set by context. If the application has administrative tools and regular user tools, never provide administrative callbacks to a conversation lacking administrative privileges.

## 9. Ensuring the Schema Matches the Method Signature

A common mistake when creating callbacks manually is letting the schema and method drift out of sync. For example, the schema declares `city` while the method expects `location`, or the schema declares a number while the method expects an enum. In that case, the model may generate valid output per the schema, but the framework fails to convert it into the expected Java type.

Verify against the following table:

| Schema | Java Signature | Must Match |
|---|---|---|
| `city: string` | `String city` | Field name, type, and string handling |
| `days: integer` | `int days` or `Integer days` | Value range and null handling if using wrapper |
| `category: string enum` | `ProductCategory category` | Supported set of enum values |
| `criteria: object` | `SearchCriteria criteria` | Nested properties and corresponding Java types |

For a method taking multiple parameters, the schema object must have one property for each parameter the model can provide. Special parameters such as `ToolContext` are handled by the framework's context mechanism and must not be exposed as business arguments for the model to populate.

Whenever you change the Java signature, update the schema at the same time. Whenever you change the schema, confirm that the method and converter still handle every valid value the model might produce.

## 10. Using `ToolContext` for Application-Controlled Data

Sometimes a method needs the authenticated tenant or user. Do not add these values to the JSON Schema for the model to generate. Pass them through the call's `ToolContext` and read them inside the tool method.

For example, a method needing a city name proposed by the model and a tenant supplied by the application:

```java
public WeatherReport getWeather(String city, ToolContext toolContext) {
    String tenantId = (String) toolContext.getContext().get("tenantId");
    if (tenantId == null || tenantId.isBlank()) {
        throw new IllegalStateException("Missing tenant context");
    }

    return weatherService.getWeatherForTenant(city, tenantId);
}
```

The tool schema only describes `city`. The application passes the tenant from the authenticated principal when calling `ChatClient`:

```java
chatClient.prompt()
    .user("What is the weather in Hanoi?")
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .toolCallbacks(weatherCallback)
    .call()
    .content();
```

The service must still enforce authorization at the resource and tenant level. `ToolContext` is a channel for passing trusted application-created data, not an automatic authorization mechanism. Do not put access tokens, passwords, or secrets into context unless the method genuinely needs them.

## 11. `returnDirect` and Result-Returning Decisions

`returnDirect` alters the path of the callback result. Choose based on the result format and the experience the application aims to deliver:

| Scenario | Suggested Metadata | Reason |
|---|---|---|
| Returning weather data for the model to summarize | `returnDirect(false)` | The model needs to interpret the result for the user |
| Returning a confirmation code formatted per API contract | `returnDirect(true)` may be used | The caller can use the result directly |
| Returning an internal DTO with many technical fields | `returnDirect(false)` or convert the result first | Should not expose raw internal DTOs |
| Write operation needing status explanation | Usually `returnDirect(false)` | The model can explain the outcome after the service confirms |

`returnDirect(true)` does not make the method safer, does not replace authentication, and does not mean the result is already sanitized for display. The application still needs to determine the result type, filter data, and format the response per the API contract.

For a turn with multiple tool calls, check how `ToolCallingManager` handles each callback's metadata in your version. If tools have differing result-return policies, explicitly design and test the combined case; do not let execution order or direct output depend on unverified assumptions.

## 12. Testing `MethodToolCallback`

Testing should be divided into four parts.

**Definition testing:** confirm the name, description, and schema match the intent, have the right data types, and contain no internal fields. Verify the JSON schema parses cleanly before sending it to the provider.

**Reflection and method binding testing:** confirm `Method` is the expected method, `toolObject` is the right type, and the builder creates the callback successfully. For overloads, check that the exact signature is selected.

**Callback execution testing:** invoke the callback with valid JSON, confirm the Java method is called and the service receives the expected arguments. Test malformed JSON, missing fields, wrong types, and out-of-range data; the service must not run when input is invalid.

**Orchestration testing:** register the callback with `ChatClient` using a mock model or stubbed responses, confirm the tool call is resolved properly, the tool result goes back to the model when `returnDirect(false)`, and the direct flow behaves as expected when `returnDirect(true)`.

Example testing the callback directly with sample JSON:

```java
@Test
void methodToolCallbackInvokesWeatherMethod() {
    String result = weatherCallback.call("""
        { "city": "Hanoi" }
        """);

    assertThat(result).contains("Hanoi");
    verify(weatherService).getCurrentWeather("Hanoi");
}
```

This is an illustrative example; the exact string result format depends on the result converter of your Spring AI version. If the result is serialized to JSON, parse the JSON and assert on fields rather than relying on whitespace or property ordering.

## 13. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| Method not found | Name or parameter types in `getMethod` do not match | Verify public signature and exact parameter types |
| Callback calls wrong overload | Selected by name only or wrong parameter types | Select `Method` using the full signature |
| JSON fails to map to parameters | Schema mismatches method signature or type unsupported by converter | Check schema, Java types, and JSON converter |
| Model does not select tool | Ambiguous name/description or callback not registered in the turn | Write a clear description and pass callback into `.toolCallbacks(...)` |
| Provider rejects schema | Schema uses structures/keywords unsupported by the provider | Use minimal compatible schema and test per provider |
| Internal data appears in arguments | Tenant or principal placed in schema | Pass trusted data via `ToolContext` |
| Result not interpreted by model | `returnDirect` is enabled or direct-return flow configured | Check `ToolMetadata` and response contract |
| Singleton callback mixes request data | Request state stored in mutable fields | Keep callback stateless, pass context per invocation |

## 14. When to Use `@Tool` vs. Building Callbacks Manually

Both callback creation styles serve different goals:

| Criterion | `@Tool` and `ToolCallbacks.from(...)` | `MethodToolCallback.builder()` |
|---|---|---|
| Tool definition | Framework infers from annotations and method signature | Application supplies explicit `ToolDefinition` |
| Schema | Generated from parameters and supporting metadata | Application writes or provides schema |
| Metadata | Can be declared via annotations/supporting metadata | Can attach `ToolMetadata` during build |
| Reflection | Framework locates annotated methods | Application picks the specific `Method` |
| Best suited for | Conventional tools, concise declaration | Needing explicit definition/schema control or dynamic callback creation |

Prefer annotations when contracts are simple and schemas can be inferred accurately. Build callbacks manually when you need configuration-driven definitions, dynamic tool registration, or explicit schema control. Either way, the application must still validate inputs and protect the executing method.

## 15. Key Takeaways

- `ToolDefinition` describes the name, purpose, and input JSON Schema that the model sees.
- `ToolMetadata` carries metadata controlling how the framework handles results, such as `returnDirect`.
- `MethodToolCallback` binds `ToolDefinition` and `ToolMetadata` to a `Method` on a Java object.
- The schema must match the names, types, and structure of the method parameters; test both valid and invalid JSON.
- `ToolContext` carries trusted application-created data, not arguments for the model to generate.
- A callback only executes when the application registers it for the turn; the method and service retain responsibility for validation, authorization, and business rules.

When building a `MethodToolCallback`, define the contract the model needs to see first, write a schema matching the Java signature, select the right `Method` and target object, and configure metadata according to how the application wants results routed. Finally, test the callback standalone and test the full orchestration through `ChatClient`.
