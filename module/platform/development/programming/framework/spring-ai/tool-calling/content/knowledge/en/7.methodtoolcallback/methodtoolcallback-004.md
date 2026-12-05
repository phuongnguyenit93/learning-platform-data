# Converting JSON Arguments to Java Parameters

`MethodToolCallback` is a `ToolCallback` implementation used to turn a Java method into a tool. When the model selects a tool, it sends a JSON string containing arguments. The callback parses that string, converts each value into the corresponding Java type, invokes the method via reflection, and converts the result into a string to return to the tool calling loop.

The core mechanism is **matching JSON property names to Java parameter names**. A JSON object does not rely on field order; the callback looks up values by parameter name and places them at the right positions when invoking the method. Therefore, the schema, parameter names retained in bytecode, and method signature must stay consistent.

## 1. Overall Conversion Flow

Suppose the application exposes an inventory lookup tool:

~~~java
public StockView lookupInventory(
        String sku,
        WarehouseCode warehouse,
        Integer minimumQuantity) {
    // Call inventory service
}
~~~

The model might return arguments:

~~~json
{
  "sku": "SKU-100",
  "warehouse": "HANOI",
  "minimumQuantity": 5
}
~~~

This is the callback's JSON input string, not a Java call yet. The conversion flow proceeds as follows:

~~~mermaid
flowchart TD
    A["Model returns tool call"] --> B["JSON arguments"]
    B --> C["MethodToolCallback.call(...)"]
    C --> D["Parse JSON into Map"]
    D --> E["Read each Method parameter"]
    E --> F{"Is parameter ToolContext?"}
    F -->|Yes| G["Inject ToolContext from application"]
    F -->|No| H["Get value by parameter name"]
    H --> I["Convert to target Java type"]
    G --> J["Build Object[] in parameter order"]
    I --> J
    J --> K["Reflection invoke method"]
    K --> L["ToolCallResultConverter"]
    L --> M["Tool result string"]
~~~

Main steps:

1. `ToolCallingManager` looks up the callback by tool name and invokes `ToolCallback.call(toolInput, toolContext)`.
2. `MethodToolCallback` parses the JSON string into a map of property names and values.
3. The callback inspects the parameters of the registered method.
4. For each parameter, the callback retrieves the value by parameter name and converts it to the corresponding Java type. If the parameter is `ToolContext`, the callback receives the context passed in by the application.
5. The callback builds an argument array in the declaration order of the method and invokes the method via reflection.
6. The method result is converted into a string to send back to the model.

Property order in JSON does not dictate Java parameter order. Data binding relies on property names.

## 2. Creating MethodToolCallback from a Method

`MethodToolCallback` is suitable when you want to create tools programmatically, such as registering tools dynamically based on configuration or user permissions.

Example business class:

~~~java
public enum WarehouseCode {
    HANOI,
    HO_CHI_MINH,
    DA_NANG
}

public record StockView(
    String sku,
    WarehouseCode warehouse,
    int availableQuantity
) {}

@Component
public class InventoryTools {

    private final InventoryService inventoryService;

    public InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    public StockView lookupInventory(
            String sku,
            WarehouseCode warehouse,
            Integer minimumQuantity) {

        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }

        if (minimumQuantity != null && minimumQuantity < 0) {
            throw new IllegalArgumentException("Minimum quantity must be non-negative");
        }

        return inventoryService.lookup(sku, warehouse, minimumQuantity);
    }
}
~~~

Build the callback with the builder:

~~~java
@Configuration
public class InventoryToolConfiguration {

    @Bean
    ToolCallback lookupInventoryTool(InventoryTools inventoryTools)
            throws NoSuchMethodException {

        Method method = InventoryTools.class.getMethod(
            "lookupInventory",
            String.class,
            WarehouseCode.class,
            Integer.class
        );

        ToolDefinition definition = ToolDefinitions.builder(method)
            .description("Look up inventory by SKU, warehouse, and minimum quantity.")
            .build();

        return MethodToolCallback.builder()
            .toolDefinition(definition)
            .toolMethod(method)
            .toolObject(inventoryTools)
            .build();
    }
}
~~~

Three components govern how the callback operates:

- `toolDefinition` describes the tool name, model-facing instructions, and input schema.
- `toolMethod` is the reflected `Method` object that the callback will invoke.
- `toolObject` is the instance containing the method. For instance methods, this field is required; for static methods, it may be omitted.

In the example, `inventoryTools` is injected from the Spring container to preserve the dependencies and configuration used by the bean. Do not create a detached instance via `new InventoryTools(...)` if the class needs Spring-managed services, transactions, or proxies.

`ToolDefinitions.builder(method)` can build a definition from the method and allows customizing the description. If creating an input schema manually, the property names in the schema must still match the parameter names the callback uses to retrieve values.

After creating the callback, you can pass it to `ChatClient` per request:

~~~java
String answer = chatClient.prompt()
    .user("Check SKU-100 at the Hanoi warehouse.")
    .tools(lookupInventoryTool)
    .call()
    .content();
~~~

In this flow, `ChatClient` sends the tool definition to the model and the tool calling loop invokes the callback when requested by the model. The `callback.call(json)` snippets in later sections are useful for directly testing the JSON conversion step; applications normally let `ChatClient` and `ToolCallingAdvisor` orchestrate the turn.

## 3. Parsing JSON into an Argument Map

`ToolCallback.call` receives `toolInput` as a JSON string. For example:

~~~java
String toolInput = """
    {
      "sku": "SKU-100",
      "warehouse": "HANOI",
      "minimumQuantity": 5
    }
    """;
~~~

After parsing, the data has a structure equivalent to a map:

~~~java
Map<String, Object> arguments = Map.of(
    "sku", "SKU-100",
    "warehouse", "HANOI",
    "minimumQuantity", 5
);
~~~

This is a conceptual representation. Values in the map can be strings, numbers, booleans, nested maps, lists, or `null` depending on the input JSON.

The input JSON must be a syntactically valid object. Truncated JSON, missing braces, an array at the root level, or non-JSON text can cause the parsing step to fail.

## 4. Matching JSON Properties to Java Parameters

Suppose the method has the signature:

~~~java
public StockView lookupInventory(
        String sku,
        WarehouseCode warehouse,
        Integer minimumQuantity) {
    // ...
}
~~~

The callback retrieves data by parameter name:

| Java Parameter | JSON Key | Sample Value | Target Type |
|---|---|---|---|
| `sku` | `sku` | `"SKU-100"` | `String` |
| `warehouse` | `warehouse` | `"HANOI"` | `WarehouseCode` |
| `minimumQuantity` | `minimumQuantity` | `5` | `Integer` |

After conversion, the callback constructs an argument array in the exact order of the method:

~~~java
Object[] methodArguments = {
    "SKU-100",
    WarehouseCode.HANOI,
    Integer.valueOf(5)
};
~~~

Two rules must hold:

- The JSON key name must match the Java parameter name.
- Each element's position in the array must match the method's parameter order.

The JSON object does not need to order keys in the same order as the Java signature. The following example still maps correctly:

~~~json
{
  "minimumQuantity": 5,
  "warehouse": "HANOI",
  "sku": "SKU-100"
}
~~~

### 4.1. Retaining Parameter Names at Compile Time

Java reflection can only read meaningful parameter names if the class is compiled with parameter name metadata. Without the `-parameters` flag, `Parameter.getName()` may return generic names such as `arg0`, `arg1` instead of `sku` or `warehouse`.

In that case, the schema may expose obscure names, and the callback will fail to find the keys `sku` and `warehouse` in the map under the expected parameter names.

With Maven, you can enable retaining parameter names:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
~~~

With Gradle:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add("-parameters")
}
~~~

Some Spring Boot configurations enable this option by default. Even so, inspect the actual compiler configuration of the module and verify the generated schema. Never assume parameter names are definitely retained just because the source code has clear variable names.

`@ToolParam` is used to describe parameters and declare whether they are required; it does not provide an attribute to rename a Java parameter. Choose meaningful parameter names that are consistent with the JSON keys.

## 5. Converting Values to Java Types

After retrieving the raw value from the map, the callback converts it to the type declared in the method. The target type is determined from the parameter's metadata, including generic types when present.

### 5.1. Strings, Numbers, and Booleans

Example signature:

~~~java
public SearchResult search(
        String keyword,
        Integer page,
        BigDecimal minimumPrice,
        Boolean includeOutOfStock) {
    // ...
}
~~~

JSON arguments:

~~~json
{
  "keyword": "laptop",
  "page": 2,
  "minimumPrice": 15000000.00,
  "includeOutOfStock": false
}
~~~

JSON values are converted to the corresponding Java types:

- JSON string to `String`.
- Integer to a matching integer type such as `Integer`.
- Decimal number to a numeric type such as `BigDecimal`.
- True/false value to `Boolean`.

Do not send numbers as strings when the schema declares a numeric type. For example, `"2"` differs from `2`. Mismatched types can cause conversion errors before the method is invoked.

### 5.2. Enums

Suppose the method accepts:

~~~java
public StockView lookup(String sku, WarehouseCode warehouse) {
    // ...
}
~~~

JSON:

~~~json
{
  "sku": "SKU-100",
  "warehouse": "HANOI"
}
~~~

The value `"HANOI"` is converted to `WarehouseCode.HANOI`. The enum name must match the enum constant declared by the application and the active conversion rules.

If the model sends `"HaNoi"` or `"Hanoi Warehouse"` while the enum only defines `HANOI`, conversion can fail. Clearly describe allowed choices in the input schema and validate data in the backend.

### 5.3. Nested Objects and Records

Nested JSON objects can be converted into the corresponding records or POJOs.

Example Java types:

~~~java
public record QuantityRange(
    Integer minimum,
    Integer maximum
) {}

public record InventoryFilter(
    QuantityRange quantity,
    Boolean includeZeroStock
) {}

public StockView search(String sku, InventoryFilter filter) {
    // ...
}
~~~

JSON arguments:

~~~json
{
  "sku": "SKU-100",
  "filter": {
    "quantity": {
      "minimum": 5,
      "maximum": 30
    },
    "includeZeroStock": false
  }
}
~~~

The callback converts the `filter` object into `InventoryFilter`; the inner `quantity` object becomes `QuantityRange`. Nested properties are mapped by their corresponding names and types.

For records, keep component names clear and use data structures serializable/deserializable by Jackson. For POJOs, check property names, constructors, and appropriate Jackson configuration.

### 5.4. Lists and Generic Types

Example method:

~~~java
public List<StockView> lookupMany(List<String> skus) {
    // ...
}
~~~

JSON:

~~~json
{
  "skus": ["SKU-100", "SKU-200", "SKU-300"]
}
~~~

The callback needs to retain the generic type information `List<String>` to convert each element into a string. If only the raw `List` type were known, element type information would be incomplete.

Spring AI uses generic parameter type information during conversion to handle structures such as lists of objects or nested maps. Even when conversion succeeds, the application must still bound the number of elements, validate each code, and control result size.

## 6. ToolContext Is Injected Separately

`ToolContext` is not an argument generated by the model. It is contextual data supplied by the application for internal method use, such as tenant ID, user ID, request metadata, or authenticated session details.

Example method:

~~~java
public StockView lookupInventory(
        String sku,
        WarehouseCode warehouse,
        ToolContext toolContext) {

    String tenantId = (String) toolContext.getContext().get("tenantId");

    if (tenantId == null || tenantId.isBlank()) {
        throw new AccessDeniedException("Missing valid tenant");
    }

    return inventoryService.lookup(tenantId, sku, warehouse);
}
~~~

When calling the callback directly, the application supplies the context:

~~~java
String result = lookupInventoryTool.call(
    """
    {
      "sku": "SKU-100",
      "warehouse": "HANOI"
    }
    """,
    new ToolContext(Map.of("tenantId", authenticatedTenantId))
);
~~~

While building arguments, `MethodToolCallback` recognizes parameters of type `ToolContext` and injects the passed-in context. It does not look for a `toolContext` key in the JSON arguments.

Therefore:

- `ToolContext` does not appear in the model's input schema.
- Tenant ID and user ID must come from the security context or a trusted server-side source.
- The backend must still enforce authorization checks before accessing data.
- Do not place secrets, tokens, or privileges into JSON arguments for the model to populate.

If a method has a `ToolContext` parameter but the callback is invoked without the required context, execution can fail. Ensure the call path always passes valid context when the method expects it.

## 7. Invoking the Method via Reflection and Converting the Result

Once all arguments are assembled, the callback uses `Method.invoke(...)` to invoke the method on the registered instance. For instance methods, the target is `toolObject`; for static methods, no instance is required.

`MethodToolCallback` needs to convert the result object into a string to send back to the model. By default, `DefaultToolCallResultConverter` uses Jackson to serialize the result.

Example result:

~~~json
{
  "sku": "SKU-100",
  "warehouse": "HANOI",
  "availableQuantity": 18
}
~~~

If the application needs a different result format, Spring AI lets you configure a custom `ToolCallResultConverter` via the builder or corresponding metadata.

Keep results compact and semantically meaningful. Do not return full entities containing sensitive information or unnecessary data relationships. Return only the fields the model needs to fulfill the request.

## 8. Common Errors During Conversion

| Error | Cause | Resolution |
|---|---|---|
| JSON parsing failed | Malformed arguments string or not a JSON object | Check raw tool input, schema, and model/provider |
| Value not found by name | JSON key differs from Java parameter name or parameter names missing in bytecode | Enable `-parameters`, verify schema and method signature |
| Wrong data type | String sent instead of number, malformed object structure, or invalid enum | Fix description/schema and validate types |
| Required parameter missing | Model omitted key or schema incorrectly marked required | Mark required accurately and check for null before use |
| Primitive receives null | Primitive parameter like `int`, `boolean` cannot hold null when key is omitted | Use wrapper types for optional parameters; keep primitives for required values |
| Method cannot be invoked | Wrong target object, incompatible method, or inaccessible via reflection | Check `toolMethod`, `toolObject`, and visibility |
| Method throws exception | Business rules or downstream system rejected the request | Handle exception and return a sanitized error |

### 8.1. Missing Parameters and Primitives

If a key is absent from the JSON, the looked-up value may be `null`. Wrapper types like `Integer` and `Boolean` can represent null; primitive types like `int` and `boolean` cannot.

Therefore, if a parameter can be omitted, use a wrapper type and set `required = false`:

By default, Spring AI treats method parameters as required. You can mark a parameter optional with `@ToolParam(required = false)` or `@Nullable`. This declaration affects the input schema seen by the model; it does not replace handling missing values inside the method.

~~~java
public SearchResult search(
        String keyword,
        @ToolParam(
            description = "Result page, defaults to page 1",
            required = false
        )
        Integer page) {

    int safePage = page == null ? 1 : Math.max(page, 1);
    return searchService.search(keyword, safePage);
}
~~~

Do not rely solely on the schema to guarantee the model sends every field. The backend must handle missing fields and out-of-range values.

### 8.2. Exception Handling

When a business method throws an exception, the error from the reflection call may be wrapped by Spring AI in a `ToolExecutionException`. `ToolExecutionExceptionProcessor` decides whether to send an error message back to the model so it can explain or try another step, or to throw the error to the caller.

Do not let error messages containing SQL, stack traces, hostnames, tokens, or sensitive data enter the conversation. Map errors to safe codes and messages. For authorization errors, never allow the model to retry by substituting a different tenant or user ID on its own.

If you need control over error handling, configure a `ToolExecutionExceptionProcessor` aligned with your application policy. Validation errors, business errors, and infrastructure errors may require different response strategies.

## 9. Testing JSON-to-Java Conversion

Testing should verify both mapping and execution, not merely that JSON is syntactically valid.

| Case | What to Verify |
|---|---|
| Valid string | JSON key maps accurately to `String` |
| Integer | JSON number converts to the expected numeric type |
| Valid enum | Value converts to the exact enum constant |
| Invalid enum | Callback reports an error and does not invoke the service |
| Nested object | Record/POJO and child fields convert accurately |
| Generic list | Each element has the right type |
| Reordered JSON keys | Still maps accurately by name |
| Missing key | Wrapper receives null and backend handles per contract |
| ToolContext | Context is injected separately, not read from JSON |
| Method throws error | Error is routed through the exception processor mechanism |
| Result conversion | Method result serializes to the expected string |

Example unit test directly on the callback:

~~~java
@Test
void mapsJsonArgumentsToMethodParameters() throws Exception {
    InventoryTools target = mock(InventoryTools.class);

    StockView expected = new StockView(
        "SKU-100",
        WarehouseCode.HANOI,
        18
    );

    when(target.lookupInventory(
            "SKU-100",
            WarehouseCode.HANOI,
            5
        ))
        .thenReturn(expected);

    Method method = InventoryTools.class.getMethod(
        "lookupInventory",
        String.class,
        WarehouseCode.class,
        Integer.class
    );

    ToolCallback callback = MethodToolCallback.builder()
        .toolDefinition(ToolDefinitions.builder(method)
            .description("Look up inventory")
            .build())
        .toolMethod(method)
        .toolObject(target)
        .build();

    callback.call("""
        {
          "minimumQuantity": 5,
          "warehouse": "HANOI",
          "sku": "SKU-100"
        }
        """);

    verify(target).lookupInventory(
        "SKU-100",
        WarehouseCode.HANOI,
        5
    );
}
~~~

The example above verifies that JSON key order does not affect mapping results. When writing real tests, use your project's actual method, target object, and schema; if the method needs `ToolContext`, pass the context in the `callback.call(json, toolContext)` invocation.

In addition to callback unit tests, add integration tests with `ChatClient` and a mocked model to verify the tool definition is sent, the right callback is selected, arguments are converted, and the tool result is fed back into the conversation.

## 10. Limitations and Considerations When Designing Methods

`MethodToolCallback` is meant for synchronous methods whose parameters and results can be represented by schema/JSON. Several types are not supported as parameters or return types of tool methods, including:

- `Optional`: use `@Nullable` or `@ToolParam(required = false)` instead.
- Asynchronous types such as `CompletableFuture` or `Future`.
- Reactive types such as `Mono`, `Flux`, or `Flow`.
- Functional types such as `Function`, `Supplier`, or `Consumer`.

These types lack suitable input/output representations for the JSON contract of method tools in this mechanism. If asynchronous or reactive processing is needed, design an appropriate synchronous adapter or use a specialized tool callback mechanism.

Keep tool methods thin: accept arguments, validate, retrieve required context, and call the business service. Do not embed full business logic inside reflection callbacks. This keeps the service independently testable and reusable from REST APIs, jobs, or other flows.

## References

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): ToolCallback, MethodToolCallback, input schema, ToolContext, result conversion, type limitations, and exception handling.
- [Spring AI — MethodToolCallback API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/method/MethodToolCallback.html): builder and call methods.
- [Java Reflection — Parameter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/reflect/Parameter.html): name and type metadata of reflected parameters.
- [Java Compiler — -parameters](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html): option to store parameter names in class files.

JSON arguments serve as the tool's input data contract. When property names, schema, Java types, and context are aligned, `MethodToolCallback` can turn data into controlled method invocations; the application must still validate inputs and handle errors before allowing business operations to affect the system.
