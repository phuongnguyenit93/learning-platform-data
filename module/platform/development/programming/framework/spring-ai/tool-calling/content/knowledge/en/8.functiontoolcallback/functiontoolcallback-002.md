# Defining Explicit Input and Output Types

When using `FunctionToolCallback`, Spring AI turns a Java function into a tool that the model can ask the application to execute. That function needs a clear data contract: the input type tells the model which fields it must send, while the output type specifies what data the application returns after execution. Using `Object`, a raw `Function`, or an unstable structure can lead to an ambiguous schema and hard-to-control results.

A solid design approach is to use a public DTO or Java `record` for input and output, explicitly declare `Function<I, O>` or a concretely typed method reference, and pass `inputType` into `FunctionToolCallback.builder(...)`. Spring AI uses the input type to generate the JSON Schema and convert JSON from the model into a Java object. The return type `O` is inferred from the function; the result is then converted into a string to be sent back to the model, by default using Jackson.

## 1. Where FunctionToolCallback fits in the tool calling flow

`FunctionToolCallback` is an implementation of `ToolCallback`. It encapsulates the tool name, description, input schema, and execution function. The model only sees the tool definition; the application holds the Java function and is responsible for executing it.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application / ChatClient
    participant M as Model
    participant C as FunctionToolCallback
    participant S as Business Service

    U->>A: Lookup request
    A->>M: Prompt + tool definition + input schema
    M-->>A: Tool call + JSON arguments
    A->>C: Call callback with JSON
    C->>C: Deserialize JSON to Input DTO
    C->>S: Function.apply(input)
    S-->>C: Output DTO
    C->>C: Convert result to String/JSON
    C-->>A: Tool result
    A->>M: Tool result in conversation
    M-->>A: Final answer
    A-->>U: Response
```

In this flow, there are two distinct contracts:

- **Input contract:** the JSON schema describing to the model how to invoke the tool. `inputType` helps Spring AI generate the schema and convert JSON into the corresponding Java type.
- **Output contract:** the Java return type describing the function's result. `ToolCallResultConverter` converts the result into a `String` to pass back to the model. The tool definition does not publish a separate output JSON Schema like the input schema.

The second point is crucial: declaring `WeatherResponse` as the return type keeps application code type-safe and produces a consistently structured result, but the model receives the result already serialized as tool response content, usually JSON text.

## 2. Creating an input type with a DTO or record

Avoid using a free-form JSON string or `Map<String, Object>` as the primary input contract when the structure is known ahead of time. Create a dedicated type with meaningful field names, concrete data types, and descriptions for the model.

Example of a weather lookup tool accepting a city and a temperature unit:

```java
package com.example.weather.tool;

import org.springframework.ai.tool.annotation.ToolParam;

public record WeatherRequest(
        @ToolParam(description = "City or location name to look up")
        String location,

        @ToolParam(description = "Temperature unit: CELSIUS or FAHRENHEIT")
        TemperatureUnit unit) {
}
```

An enum restricts valid values:

```java
package com.example.weather.tool;

public enum TemperatureUnit {
    CELSIUS,
    FAHRENHEIT
}
```

`WeatherRequest` is an explicit input type. The schema generated from this type will contain the `location` and `unit` properties; `@ToolParam` descriptions help the model understand each field. The application still must validate empty strings, enum values, and business rules before calling the service.

A traditional DTO class also works when you need constructors, setters, or compatibility with JavaBean conventions:

```java
public class WeatherRequest {

    private String location;
    private TemperatureUnit unit;

    public WeatherRequest() {
    }

    public String getLocation() {
        return location;
    }

    public void setLocation(String location) {
        this.location = location;
    }

    public TemperatureUnit getUnit() {
        return unit;
    }

    public void setUnit(TemperatureUnit unit) {
        this.unit = unit;
    }
}
```

A record is typically concise and immutable; a DTO class fits when compatibility with project conventions or deserialization requirements is needed. Regardless of which you choose, the type must be readable by Jackson and the conversion mechanism of your Spring AI version.

## 3. Creating a structured output type

The return type should represent exactly the data the model needs to answer the user. Do not directly return JPA entities or internal objects containing irrelevant fields. Create a DTO dedicated to the tool result:

```java
package com.example.weather.tool;

import java.time.Instant;

public record WeatherResponse(
        String location,
        double temperature,
        TemperatureUnit unit,
        String condition,
        Instant observedAt) {
}
```

The business service returns this type:

```java
package com.example.weather.service;

import com.example.weather.tool.WeatherRequest;
import com.example.weather.tool.WeatherResponse;
import org.springframework.stereotype.Service;

@Service
public class WeatherService {

    public WeatherResponse getWeather(WeatherRequest request) {
        // Validate input and call the weather data provider.
        // The example below only illustrates the result structure.
        double temperature = switch (request.unit()) {
            case CELSIUS -> 30.5;
            case FAHRENHEIT -> 86.9;
        };
        return new WeatherResponse(
                request.location(),
                temperature,
                request.unit(),
                "Partly cloudy",
                java.time.Instant.now());
    }
}
```

The output should include fields useful for the task: values, units, status, and timestamps if needed. Do not include access tokens, connection details, internal entities, or unnecessary personal data in the result. The cleaner and more clearly named the result fields are, the easier it is for the model to use them correctly.

For important data, avoid using `Map<String, Object>` as a generic result. A DTO with concrete fields allows the compiler to catch contract changes, makes tests verify structure easily, and reduces the risk of accidentally exposing new entity properties.

## 4. Declaring FunctionToolCallback with an explicit input type

Suppose `WeatherService` has a `getWeather(WeatherRequest)` method that returns `WeatherResponse`. You can create a callback using a method reference:

```java
import com.example.weather.service.WeatherService;
import com.example.weather.tool.WeatherRequest;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class WeatherToolConfiguration {

    @Bean
    ToolCallback currentWeather(WeatherService weatherService) {
        return FunctionToolCallback
                .builder("currentWeather", weatherService::getWeather)
                .description("Look up the current weather at a location in the requested temperature unit")
                .inputType(WeatherRequest.class)
                .build();
    }
}
```

Here:

- `"currentWeather"` is the unique name of the tool in the list provided to the model.
- `weatherService::getWeather` is the execution function. The method signature tells the compiler that the input is `WeatherRequest` and the output is `WeatherResponse`.
- `.description(...)` helps the model understand the purpose and when to invoke the tool.
- `.inputType(WeatherRequest.class)` explicitly specifies the input type used to generate the JSON Schema and deserialize JSON arguments.
- The output type `WeatherResponse` is inferred from the function's return type; the builder does not need a separate `.outputType(...)` call.

`inputType` is a required part of the builder in the `FunctionToolCallback` API. Do not omit it hoping Spring AI will accurately infer it from a `Function` variable that has lost its generic type. When using a lambda, declare the variable with concrete generic types or use a method reference with an explicit signature.

Example of declaring a fully typed function before creating the callback:

```java
Function<WeatherRequest, WeatherResponse> weatherFunction = weatherService::getWeather;

ToolCallback callback = FunctionToolCallback
        .builder("currentWeather", weatherFunction)
        .description("Look up the current weather at a location")
        .inputType(WeatherRequest.class)
        .build();
```

Avoid raw types like `Function weatherFunction` or `Function<Object, Object>`. Once generic information is lost, the compiler can no longer verify the input and output contracts, and serialization/deserialization may produce data that does not match the intended structure.

## 5. JSON Schema generated from inputType

`inputType` is not just a hint for the compiler. Spring AI uses this type to generate the JSON Schema in `ToolDefinition`, then sends the schema along with the tool name and description to the model.

For `WeatherRequest`, the conceptual schema might look like:

```json
{
  "type": "object",
  "properties": {
    "location": {
      "type": "string",
      "description": "City or location name to look up"
    },
    "unit": {
      "type": "string",
      "enum": ["CELSIUS", "FAHRENHEIT"],
      "description": "Temperature unit"
    }
  },
  "required": ["location", "unit"]
}
```

This is a structural illustration, not a substitute for the actual schema generated by the dependencies and annotations in use. Required fields, descriptions, enums, nested objects, and formats should be verified via runtime schema inspection or contract tests.

When fields need descriptions, you can use `@ToolParam`, Jackson annotations like `@JsonClassDescription` / `@JsonPropertyDescription`, or `@Schema` from Swagger depending on the data type and version. If a field is optional, declare its optional status explicitly according to the mechanism Spring AI supports; do not let the schema force the model to fabricate a value the user never provided.

### When is a hand-written inputSchema needed?

The builder also supports providing a JSON Schema directly via `.inputSchema(...)`. This approach works well when the schema needs special constraints or a structure that cannot be conveniently described with a DTO.

```java
ToolCallback callback = FunctionToolCallback
        .builder("lookupAsset", assetService::lookup)
        .description("Look up an asset by asset ID")
        .inputType(AssetLookupRequest.class)
        .inputSchema("""
                {
                  "type": "object",
                  "properties": {
                    "assetId": {
                      "type": "string",
                      "minLength": 1,
                      "description": "System-assigned asset ID"
                    }
                  },
                  "required": ["assetId"],
                  "additionalProperties": false
                }
                """)
        .build();
```

When supplying a schema manually, keep it synchronized with the `AssetLookupRequest` accepted by the function. A schema saying `assetId` is a string while the DTO expects a different structure will lead to conversion errors or inconsistent behavior. A valid schema also does not replace runtime validation.

## 6. How the output type is converted into a tool result

After the function finishes running, Spring AI needs to convert the return value into a `String` to send back to the model. `ToolCallResultConverter` handles this step. The default converter `DefaultToolCallResultConverter` uses Jackson to serialize the result; therefore, the output type must be serializable.

For example, `WeatherResponse` might become JSON text like this:

```json
{
  "location": "Da Nang",
  "temperature": 30.5,
  "unit": "CELSIUS",
  "condition": "Partly cloudy",
  "observedAt": "2026-11-27T04:00:00Z"
}
```

The model receives this result string as the tool response content and uses it to compose its answer. This is serialization of the execution result; it does not mean the framework automatically generates a separate output schema that the model must conform to when reading the result.

If the default format is not suitable, you can provide a custom `ToolCallResultConverter` through the builder:

```java
ToolCallResultConverter resultConverter = (result, returnType) -> {
    if (result == null) {
        return "null";
    }
    return objectMapper.valueToTree(result).toString();
};

ToolCallback callback = FunctionToolCallback
        .builder("currentWeather", weatherService::getWeather)
        .description("Look up the current weather at a location")
        .inputType(WeatherRequest.class)
        .toolCallResultConverter(resultConverter)
        .build();
```

In this example, `objectMapper` is an `ObjectMapper` bean injected from Spring. A custom converter should keep output consistent, structured, and free of sensitive information. The `returnType` parameter can be used if the converter needs to handle different result types differently.

Do not return `toString()` of a Java object as the contract for the model. That string is typically an implementation detail, can change across class versions, and is not guaranteed to be valid JSON. Use a structured DTO with an explicit converter instead.

## 7. Success outputs, business errors, and empty results

A good result type should distinguish between success, data not found, and handleable business errors. Avoid returning an object with many null fields without explaining their meaning.

Example result envelope:

```java
public record ToolResult<T>(
        boolean success,
        String code,
        String message,
        T data) {
}
```

The service can return:

```java
public record AssetSummary(String assetId, String displayName, String status) {
}

public ToolResult<AssetSummary> lookupAsset(AssetLookupRequest request) {
    return assetRepository.findSummary(request.assetId())
            .<ToolResult<AssetSummary>>map(asset ->
                    new ToolResult<>(true, "FOUND", "Asset found", asset))
            .orElseGet(() ->
                    new ToolResult<>(false, "NOT_FOUND", "Asset not found", null));
}
```

This is one design approach, not a strict rule. You can use exceptions for technical or non-recoverable errors, and result DTOs for expected business states. Either way, prevent the model from interpreting an error result as a successful transaction.

When a function throws an exception, Spring AI handles it through the configured `ToolExecutionExceptionProcessor` mechanism. Decide which errors can be sent back to the model as controlled messages and which errors should propagate to the application for logging or returning an HTTP error. Never serialize stack traces, SQL, tokens, or internal data into a tool result.

## 8. Choosing appropriate types and limits to check

`FunctionToolCallback` is designed for explicit, serializable data types. In the basic example, `Function<WeatherRequest, WeatherResponse>` clearly expresses one input and one output. Depending on needs, Spring AI also supports functional interfaces such as `Supplier`, `Consumer`, and `BiFunction`; check the signatures and how inputs/contexts are supplied according to your active API version.

Some principles:

- **Prefer public DTOs or records.** Input and output types must be accessible and serializable/deserializable. Avoid private or inner classes incompatible with the runtime's Jackson/reflection mechanisms.
- **Use domain types instead of `Object`.** Use `BigDecimal` for decimals requiring precision, enums for fixed sets of options, and nested DTOs for meaningful structures.
- **Avoid raw generics.** Declare `Function<InputDto, OutputDto>` and pass `inputType(InputDto.class)` to preserve type information.
- **Do not confuse input schema with output serialization.** `inputType` generates the input schema; output is converted to a string by the result converter.
- **Be careful with collections and special types.** The Spring AI 1.0.9 documentation lists primitives, `Optional`, collections, async, and reactive types as not directly supported for function tool input/output; the documentation recommends using method-based tools for primitives and collections. Support may change across releases, so check against your exact dependency version. A wrapper DTO is usually a more stable choice when a clear contract is needed.
- **Do not return internal entities.** Select only necessary fields, filter data according to permissions, and limit result size before serializing.

If you need `ToolContext` to pass an authenticated tenant or principal, you can use a function form that accepts context supported by the API, such as `BiFunction<InputDto, ToolContext, OutputDto>`. This context is created by the application and is not a field in the model's JSON schema. Do not accept `tenantId`, `principalId`, or roles from model-generated input to make authorization decisions.

## 9. Registering callbacks and using them in ChatClient

A callback can be declared as a Spring bean for reuse. How it is registered with `ChatClient` changes method names between versions: Spring AI 2.x documentation uses `.tools(...)`; 1.x versions have a `.toolCallbacks(...)` API for programmatic callbacks. Use the API that matches your project's dependencies.

Example using the `.tools(...)` API:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class WeatherAssistant {

    private final ChatClient chatClient;
    private final ToolCallback currentWeather;

    public WeatherAssistant(
            ChatClient.Builder chatClientBuilder,
            @Qualifier("currentWeather") ToolCallback currentWeather) {
        this.chatClient = chatClientBuilder.build();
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

When a callback is attached to a request, the model only receives that tool for that specific request. Tools with write access or sensitive effects should be granted per request and according to user permissions, avoiding placing them in a default list broader than necessary.

## 10. Testing the input and output contract

Testing `FunctionToolCallback` should cover three layers: data types, JSON conversion, and business behavior. A unit test calling the service directly does not prove the schema sent to the model is right; a schema test does not prove the result serializes as expected either.

| Scope | What to verify |
| --- | --- |
| Input DTO | Field names, types, enums, descriptions, required/optional status, and nested fields |
| `inputType` | Callback uses the right input class; valid JSON deserializes properly |
| Invalid input | Missing fields, wrong types, unknown enums, empty strings, and out-of-range values are handled clearly |
| Function | Function receives the right DTO and calls the right service with validated values |
| Output DTO | Only allowed fields are exposed; no internal entities or sensitive data leaked |
| Result converter | Result serializes into valid JSON; null and error handling follow the contract |
| Tool context | Principal/tenant is passed from the application and authorization is checked in the service |
| Provider | Actual schema is compatible with the active provider/model and tool calling mode |

Example unit test for the service and output DTO:

```java
@Test
void returnsTypedWeatherResponse() {
    WeatherRequest request = new WeatherRequest("Da Nang", TemperatureUnit.CELSIUS);

    WeatherResponse response = weatherService.getWeather(request);

    assertThat(response.location()).isEqualTo("Da Nang");
    assertThat(response.unit()).isEqualTo(TemperatureUnit.CELSIUS);
    assertThat(response.observedAt()).isNotNull();
}
```

Example verifying JSON serialization with Jackson:

```java
@Test
void serializesOutputDtoAsStructuredJson() throws Exception {
    WeatherResponse response = new WeatherResponse(
            "Da Nang", 30.5, TemperatureUnit.CELSIUS,
            "Partly cloudy", Instant.parse("2026-11-27T04:00:00Z"));

    String json = objectMapper.writeValueAsString(response);

    JsonNode node = objectMapper.readTree(json);
    assertThat(node.path("location").asText()).isEqualTo("Da Nang");
    assertThat(node.path("unit").asText()).isEqualTo("CELSIUS");
}
```

At the integration layer, you can retrieve `ToolDefinition` from the callback and verify that the schema contains the expected properties, enums, and descriptions. You can call `ToolCallback.call(...)` with a JSON fixture to test the full deserialize → function → serialize path without calling a real model. Then use contract tests with the actual provider/model to catch schema differences or function calling support quirks.

## 11. Workflow for implementing a FunctionToolCallback

When turning a function into a tool, follow this sequence:

1. Identify the exact data the model needs to send and create a public `InputDto`.
2. Identify the data to return, create a separate `OutputDto`, and include only fields permitted for exposure.
3. Write a function with concrete generic types or a method reference with signature `InputDto -> OutputDto`.
4. Build the `FunctionToolCallback` with a unique name, clear description, and `.inputType(InputDto.class)`.
5. Choose the default result converter or a custom converter if special formatting is required.
6. Register the callback with `ChatClient` using the API of your Spring AI version.
7. Enforce authorization, validation, and error handling on the application side; do not treat the schema as a security boundary.
8. Test the schema, deserialization, function execution, and result serialization independently.

`FunctionToolCallback<I, O>` binds a tool with explicit Java types. The input type defines the schema and JSON decoding; the output type defines the data returned by the function and is converted by the result converter into content for the model. When these two contracts are designed explicitly, tools are easier to test, easier to evolve, and safer to integrate with business services.

## References

- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 1.0 — Tool Calling and FunctionToolCallback](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [FunctionToolCallback.Builder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/function/FunctionToolCallback.Builder.html)
- [ToolCallResultConverter API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/execution/ToolCallResultConverter.html)
