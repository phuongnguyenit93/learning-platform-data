# Generating Schemas from Java Parameters and Input Types

When a tool is included in a model request, Spring AI attaches an **input schema** so the model knows which fields to provide, what their data types are, and which fields are required. For tools declared with `@Tool`, Spring AI can generate JSON Schema directly from the Java parameter list. Developers add descriptions and requiredness via `@ToolParam`, or use compatible annotations from Jackson and Swagger.

The input schema is the input contract of a tool call. It helps the model generate structured arguments, but it does not replace data validation in the application. The application must still validate formats, business ranges, and access permissions before executing the service.

## 1. From Java Signatures to JSON Schema

Suppose an inventory management system provides a tool to check stock quantities. The Java method declares the parameters that the tool accepts:

```java
@Tool(
    name = "findInventory",
    description = "Look up available-to-sell quantity of an item at a specific warehouse."
)
public InventorySummary findInventory(
        @ToolParam(description = "Exact SKU code of the product") String sku,
        @ToolParam(description = "Warehouse code, e.g. HCM-01") String warehouseCode,
        @ToolParam(description = "Only return results with at least this available quantity", required = false)
        Integer minAvailable) {
    return inventoryService.findAvailability(sku, warehouseCode, minAvailable);
}
```

Spring AI inspects the method signature and generates a schema conceptually shaped like:

```json
{
  "type": "object",
  "properties": {
    "sku": {
      "type": "string",
      "description": "Exact SKU code of the product"
    },
    "warehouseCode": {
      "type": "string",
      "description": "Warehouse code, e.g. HCM-01"
    },
    "minAvailable": {
      "type": "integer",
      "format": "int32",
      "description": "Only return results with at least this available quantity"
    }
  },
  "required": ["sku", "warehouseCode"]
}
```

The actual generated schema may include extra metadata or representations depending on the Spring AI version, schema generator, and provider. The core idea is that each input parameter becomes an object property; the Java type provides the base schema type; and annotations supply descriptions and requiredness.

The flow can be visualized as follows:

```mermaid
flowchart TD
    A["Java Method Signature"] --> B["Read parameter names and types"]
    B --> C["Read @ToolParam / Jackson / Swagger"]
    C --> D["JsonSchemaGenerator"]
    D --> E["ToolDefinition.inputSchema"]
    E --> F["ChatClient sends tool definition to model"]
    F --> G["Model generates JSON arguments"]
    G --> H["Spring AI converts arguments to Java parameters"]
    H --> I["Application validates and executes service"]
```

`ToolDefinition` is the contract sent to the model, containing the tool name, description, and `inputSchema`. `JsonSchemaGenerator` is used by Spring AI to generate schemas from method parameters or from a function tool's input type.

## 2. Mapping Common Java Types

JSON Schema has only a small set of primitive types. The schema generator maps Java types to their closest equivalents so the model generates suitable JSON.

| Java Type | Common JSON Schema Representation | JSON Example |
| --- | --- | --- |
| `String`, `char`, `Character`, `UUID` | `string` | `"SKU-42"` |
| `boolean`, `Boolean` | `boolean` | `true` |
| `byte`, `short`, `int`, `long` and wrappers | `integer` | `42` |
| `float`, `double`, `BigDecimal` | `number` | `12.5` |
| `enum` | `string` with allowed value set | `"AVAILABLE"` |
| `T[]`, `List<T>`, `Set<T>` | `array`, `items` describing type `T` | `["A", "B"]` |
| `record` or POJO | `object` with properties | `{"sku":"SKU-42"}` |
| `Map<String, T>` | `object` with dynamic values | `{"region":"HCM"}` |
| Date/time types | Usually `string`, possibly with `format` | `"2026-11-27"` |

This reflects common schema interpretation, not a guarantee that every provider accepts the exact same set of keywords. Always inspect the generated schema in your active version, especially for complex types, generics, polymorphism, and temporal types.

### Numeric Types and Value Ranges

Both `int` and `long` represent integers, while `BigDecimal` represents numbers with fractional parts. Pick a Java type that fits the business domain. If stock quantity cannot be negative, declaring `integer` in the schema still does not express that rule unless a corresponding constraint is supported or the schema is customized.

For example, describing the value range in the annotation helps guide the model:

```java
@Tool(
    description = "Find products whose stock quantity meets the required threshold."
)
public List<InventoryItem> findByMinimumStock(
        @ToolParam(description = "Non-negative integer quantity, 0 or greater") Integer minimumStock) {
    if (minimumStock == null || minimumStock < 0) {
        throw new IllegalArgumentException("minimumStock must be greater than or equal to 0");
    }
    return inventoryService.findByMinimumStock(minimumStock);
}
```

The text description guides the model, while the `minimumStock < 0` check enforces the rule at runtime. Do not treat description text as a validator.

### Enums Help Constrain Choices

When a parameter accepts only a known set of choices, an enum communicates intent more clearly than a free-form string:

```java
public enum StockStatus {
    AVAILABLE,
    LOW_STOCK,
    OUT_OF_STOCK
}

@Tool(description = "Filter products by stock status.")
public List<InventoryItem> findByStatus(
        @ToolParam(description = "Status to filter by") StockStatus status) {
    return inventoryService.findByStatus(status);
}
```

The schema can represent the enum as a string with a list of valid values:

```json
{
  "type": "string",
  "enum": ["AVAILABLE", "LOW_STOCK", "OUT_OF_STOCK"],
  "description": "Status to filter by"
}
```

Choose clear, stable enum names. If Java constant names differ from the API values used by your business domain, verify the serialization rules and generated schema to ensure the model sends the right values.

## 3. Using DTOs or Records for Nested Data

When a tool has multiple related parameters, grouping them into a data type keeps the method signature manageable. For example, search criteria might include SKU, warehouse, statuses, and a date range:

```java
import java.time.LocalDate;
import java.util.List;
import org.springframework.ai.tool.annotation.ToolParam;

public record DateRange(
        @ToolParam(description = "Start date, ISO-8601 format yyyy-MM-dd") LocalDate from,
        @ToolParam(description = "End date, ISO-8601 format yyyy-MM-dd") LocalDate to) {
}

public record InventoryQuery(
        @ToolParam(description = "SKU code to search") String sku,
        @ToolParam(description = "Warehouse code") String warehouseCode,
        @ToolParam(description = "Selected stock statuses") List<StockStatus> statuses,
        @ToolParam(description = "Stock receipt date range", required = false) DateRange receivedBetween) {
}
```

The tool method accepts the DTO as a single parameter:

```java
@Tool(description = "Search inventory by item code, warehouse, status, and receipt date range.")
public List<InventoryItem> searchInventory(
        @ToolParam(description = "Inventory search filter") InventoryQuery query) {
    return inventoryService.search(query);
}
```

Because the method takes one parameter named `query`, the top-level input schema will have a `query` property of type object; the properties of `InventoryQuery` are described inside that object. `DateRange` becomes another nested object. Description and requiredness annotations apply recursively to nested types.

A condensed example of the schema shape:

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "object",
      "description": "Inventory search filter",
      "properties": {
        "sku": { "type": "string", "description": "SKU code to search" },
        "warehouseCode": { "type": "string", "description": "Warehouse code" },
        "statuses": {
          "type": "array",
          "items": {
            "type": "string",
            "enum": ["AVAILABLE", "LOW_STOCK", "OUT_OF_STOCK"]
          }
        },
        "receivedBetween": {
          "type": "object",
          "properties": {
            "from": { "type": "string", "format": "date" },
            "to": { "type": "string", "format": "date" }
          },
          "required": ["from", "to"]
        }
      },
      "required": ["sku", "warehouseCode", "statuses"]
    }
  },
  "required": ["query"]
}
```

This is a structural illustration; inspect the actual schema produced by `JsonSchemaGenerator`, because property names, metadata, `$defs`, and nested type handling can vary by type and version.

For a function tool whose input type is a DTO, you can specify that type directly on `FunctionToolCallback` so Spring AI generates the schema from that class:

```java
ToolCallback callback = FunctionToolCallback.builder(
        "searchInventory", inventoryService::search)
    .description("Search inventory using structured filters.")
    .inputType(InventoryQuery.class)
    .build();
```

Key distinction to remember: a schema generated from a method's parameter list describes the method's top-level parameters; a schema generated from `inputType` directly describes the structure of the input DTO.

## 4. Collections and Composite Types

Collections typically become JSON arrays. The element type determines the schema inside `items`:

```java
@Tool(description = "Look up details for multiple SKU codes.")
public List<InventoryItem> findMany(
        @ToolParam(description = "List of SKU codes to look up") List<String> skus) {
    return inventoryService.findMany(skus);
}
```

The schema looks like:

```json
{
  "type": "object",
  "properties": {
    "skus": {
      "type": "array",
      "items": { "type": "string" },
      "description": "List of SKU codes to look up"
    }
  },
  "required": ["skus"]
}
```

When using `List<InventoryQuery>` or an array of DTOs, `items` describes the corresponding object. State the element count limit in the description and enforce that limit in the service. Not all providers support the same collection-bounding keywords.

`Map<String, T>` is suitable when keys are dynamic data with clear meaning. If the keys should have fixed names, a DTO with explicit properties generally helps the model produce more accurate arguments. Avoid using `Map<String, Object>` for general inputs because the schema can hardly express the structure, types, and constraints of individual fields.

## 5. Describing Parameters with Annotations

Spring AI prioritizes `@ToolParam` for describing tool parameters. Other annotations can also supply descriptions for classes or properties:

| Annotation | Purpose |
| --- | --- |
| `@ToolParam(description = "...")` | Directly describes a parameter in the tool context; highest priority |
| `@JsonClassDescription("...")` | Describes a DTO/class using Jackson |
| `@JsonPropertyDescription("...")` | Describes a property using Jackson |
| `@Schema(description = "...")` | Describes using Swagger/OpenAPI annotations |

Example of describing a DTO with Jackson:

```java
import com.fasterxml.jackson.annotation.JsonClassDescription;
import com.fasterxml.jackson.annotation.JsonPropertyDescription;

@JsonClassDescription("Filter criteria for a product in the inventory system.")
public record ProductFilter(
        @JsonPropertyDescription("Unique SKU code of the product") String sku,
        @JsonPropertyDescription("Warehouse code to look up") String warehouseCode) {
}
```

When multiple description annotations appear on the same property, `@ToolParam` takes highest precedence according to Spring AI's rules. Place descriptions at the right level: the `@Tool` description explains the tool's purpose; parameter descriptions explain the meaning and format of each value.

## 6. Required, Optional, and Null Values

Spring AI treats every input parameter as required by default. A Java parameter using a wrapper type like `Integer` or `String` is still required unless metadata marks it as optional. Being nullable in Java does not automatically mean the model is allowed to omit the field.

You can mark a parameter as optional using the following approaches, in order of precedence:

1. Spring AI's `@ToolParam(required = false)`.
2. Jackson's `@JsonProperty(required = false)`.
3. Swagger's `@Schema(required = false)`.
4. Spring Framework's or JSpecify's `@Nullable`.

Example:

```java
@Tool(description = "Find orders by customer ID with optional status filtering.")
public List<OrderSummary> searchOrders(
        @ToolParam(description = "Customer ID") String customerId,
        @ToolParam(description = "Order status", required = false) OrderStatus status,
        @ToolParam(description = "Maximum number of results", required = false) Integer limit) {
    return orderService.search(customerId, status, limit);
}
```

When `status` and `limit` are optional, the model may omit them from the JSON arguments. Your handler code must determine appropriate defaults when these fields are absent. Optional does not mean every provider accepts JSON `null`; it primarily indicates that the property does not have to appear in the object.

Do not mark a value as required if the model cannot know it from the conversation or provided context. If a value is mandatory, obtain it from a trusted source in the application or ask the user to supply it before invoking the tool.

`Optional<T>` is not supported as a parameter type or return type for method tools in `MethodToolCallback`. Use an appropriate Java type along with `@ToolParam(required = false)` or `@Nullable` to express optionality.

## 7. Special Parameter ToolContext Is Excluded from the Model Schema

`ToolContext` carries application-side data needed during execution, such as `tenantId`, `userId`, or request scope. It is passed directly to the tool and is not a JSON field for the model to generate.

```java
@Tool(description = "Look up an order belonging to the current tenant.")
public OrderSummary getOrder(
        @ToolParam(description = "Order ID") String orderId,
        ToolContext toolContext) {

    String tenantId = (String) toolContext.getContext().get("tenantId");
    return orderService.findVisibleOrder(tenantId, orderId);
}
```

In the schema sent to the model, `orderId` is the input property. `tenantId` comes from `.toolContext(...)` or a trusted context supplied by the framework/application. Do not declare `tenantId` as a regular parameter just for the model to fill in, because that would allow the model to propose an access scope.

`ToolContext` does not authorize access by itself. The service must still verify that the user is permitted to access orders within that tenant. Do not put credentials or secrets into the context if the tool does not need to use them.

## 8. Inspecting the Generated Schema

Do not just guess the schema from the Java signature. Whenever you need to verify property names, types, requiredness, and descriptions, invoke `JsonSchemaGenerator` in a unit test or diagnostic utility:

```java
import java.lang.reflect.Method;
import org.springframework.ai.util.json.schema.JsonSchemaGenerator;

Method method = InventoryTools.class.getDeclaredMethod(
        "findInventory", String.class, String.class, Integer.class);
String inputSchema = JsonSchemaGenerator.generateForMethodInput(method);
System.out.println(inputSchema);
```

`generateForMethodInput(Method)` generates a schema from a method's parameters. `generateForType(Type)` generates a schema directly from a Java type, which is useful when the input is a DTO or generic type. These methods live in the `org.springframework.ai.util.json.schema` package in Spring AI.

### Ensuring Meaningful Java Parameter Names

The schema needs property names so the model can send valid JSON. Java bytecode might not preserve source parameter names if the project is not compiled with the `-parameters` option. In that case, reflected names can turn into `arg0`, `arg1`, making the schema hard to understand and error-prone.

With Gradle, you can enable parameter name retention:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add("-parameters")
}
```

With the Maven Compiler Plugin:

```xml
<configuration>
    <parameters>true</parameters>
</configuration>
```

Check the output schema after updating the configuration. Variable names in the method signature should be clear, stable, and reflect business concepts; `@ToolParam` primarily describes parameters and marks requiredness, rather than replacing good property naming.

## 9. When Should You Define inputSchema Manually?

Schemas auto-generated from Java are usually sufficient for typical tools. When you need a special structure or want tight control over keywords such as `enum`, `minimum`, `maximum`, `minLength`, `maxLength`, `pattern`, or `additionalProperties`, you can build a `ToolDefinition` with an explicit JSON Schema:

```java
ToolDefinition definition = ToolDefinition.builder()
        .name("findInventory")
        .description("Look up inventory by SKU and warehouse.")
        .inputSchema("""
            {
              "type": "object",
              "properties": {
                "sku": {
                  "type": "string",
                  "minLength": 1,
                  "maxLength": 40
                },
                "warehouseCode": {
                  "type": "string",
                  "enum": ["HCM-01", "HN-01"]
                },
                "minimumStock": {
                  "type": "integer",
                  "minimum": 0
                }
              },
              "required": ["sku", "warehouseCode"],
              "additionalProperties": false
            }
            """)
        .build();
```

`ToolDefinition` describes the contract the model sees. If you construct `ToolDefinition` manually, pair it with a matching execution callback under the same name and ensure the schema matches the data the callback actually expects. Manual schemas can drift out of sync when methods or DTOs change; keep the schema alongside the tool definition and cover it with tests.

Not every model/provider supports all JSON Schema keywords or strict modes in the same way. Before relying on a specific constraint, check provider documentation and test sending the schema against the actual model.

## 10. Schema Does Not Replace Runtime Validation

JSON Schema helps the model understand formats and generate better arguments. It is not an application security boundary. The model can still generate invalid JSON, providers may enforce different subsets of schema rules, and a type-valid value can still violate business rules.

Before calling the service, the application should verify:

- Required values are present and non-empty.
- Strings match the expected format, length, and allowed character set.
- Numbers fall within valid bounds without overflow or precision errors.
- Start dates precede end dates.
- Collections stay within element count limits.
- SKU codes, customer codes, or order IDs actually exist.
- The current user has permission to access the requested resource.

You can use Bean Validation annotations such as `@NotBlank`, `@Min`, `@Max`, and `@Size` on DTOs, or invoke a validator explicitly in the tool/service layer. Do not assume validation annotations are automatically converted into JSON Schema or automatically executed when Spring AI binds arguments. Explicitly inspect the generated schema and trigger validation in your application.

Example of validating a DTO before calling a repository:

```java
public record InventoryQuery(
        @NotBlank String sku,
        @NotBlank String warehouseCode,
        @Min(0) Integer minimumStock) {
}

public List<InventoryItem> search(InventoryQuery query) {
    Set<ConstraintViolation<InventoryQuery>> violations =
            validator.validate(query);
    if (!violations.isEmpty()) {
        throw new IllegalArgumentException("Invalid search criteria");
    }
    return inventoryRepository.search(query);
}
```

This snippet illustrates explicit validation; the application must inject `jakarta.validation.Validator` and handle errors according to its policy. Do not expose internal exception details, queries, or authentication data in the result returned to the model.

## 11. Type Limitations and Compatibility

Some Java types have no suitable input representation for a model or are unsupported in method tools. For `MethodToolCallback`, current Spring AI documentation lists unsupported categories such as `Optional`, asynchronous types (`Future`, `CompletableFuture`), reactive types (`Mono`, `Flux`, `Flow`), and functional types (`Function`, `Supplier`, `Consumer`) as parameters or return values.

For date/time values, describe a concrete format such as ISO-8601, and parse into `LocalDate`, `OffsetDateTime`, or another appropriate type upon receiving input. Do not assume the model will always output the exact timezone or format just because the schema specifies `format`.

For nested DTOs or recursive types, inspect the final schema, especially `$ref` and `$defs` references. Some providers impose their own limits on complex schemas or JSON Schema keywords. If a provider rejects a schema, reduce nesting depth, simplify the DTO, or construct a compatible schema manually.

## 12. Input Schema Design Checklist

- [ ] Java parameter names are meaningful and stable.
- [ ] Each parameter uses a Java type aligned with the business data domain.
- [ ] The `@Tool` description explains when the tool should be used.
- [ ] `@ToolParam` describes the format, unit, value range, and meaning of each field.
- [ ] Required/optional status accurately reflects what can be provided from the conversation.
- [ ] Nested DTOs and collections are kept sufficiently simple.
- [ ] `ToolContext` holds trusted data that the model must not generate.
- [ ] The generated schema is read and verified in tests.
- [ ] Business validation and permission checks are enforced in the application.
- [ ] The schema is compatible with the target provider/model.
- [ ] DTO or method changes have tests to catch schema drift.

## References

- [Spring AI — Tool Calling and JSON Schema](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [JsonSchemaGenerator API — Spring AI 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/util/json/schema/JsonSchemaGenerator.html)

When designing a tool, start from the minimal data the service requires, represent it with clear Java types, describe each field, and mark required/optional accurately. Then inspect the generated schema, test it with your provider, and keep final validation inside the application.
