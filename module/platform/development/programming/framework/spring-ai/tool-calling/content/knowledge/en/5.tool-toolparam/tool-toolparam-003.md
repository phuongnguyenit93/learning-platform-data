# Describing Parameters with @ToolParam

`@ToolParam` helps describe the meaning and requiredness of each parameter in a Spring AI tool method. When the application exposes a method annotated with `@Tool`, Spring AI generates the tool definition along with an input JSON Schema to send to the model. The model relies on the parameter names, data types, and descriptions to decide whether to call the tool and to generate appropriate input data.

Good descriptions help the model understand what value a parameter expects, in what format, and under what conditions it can be omitted. However, `@ToolParam` only describes the input contract for tool calling. The application must still validate data, verify permissions, and apply business rules before executing the operation.

## Where Does `@ToolParam` Fit in a Tool Definition?

Spring AI uses `@Tool` to mark a method that the model can request to execute. `@ToolParam` is placed on each parameter of that method. The two annotations have distinct roles:

| Annotation | Scope | Role |
| --- | --- | --- |
| `@Tool` | Method | Marks the method as a tool and describes the overall purpose of the tool. |
| `@ToolParam` | Method parameter | Describes the meaning of an input and specifies whether that input is required. |

Minimal example:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class ProductTools {

    @Tool(description = "Look up a product by SKU code")
    public String findProduct(
            @ToolParam(description = "Exact SKU code of the product to look up")
            String sku) {
        return "Product info: " + sku;
    }
}
```

In this example, the description on `@Tool` answers "what does this tool do?", while the description on `@ToolParam` answers "what value must the `sku` parameter contain?". If the tool were only described as "look up a product" without explaining `sku`, the model might confuse the SKU code with a product name, category name, or search keyword.

## Attributes of `@ToolParam`

`@ToolParam` provides two primary pieces of information:

- `description`: describes the parameter's meaning so the model understands how to generate the input value.
- `required`: indicates whether the parameter is required in the input schema. The default is `true`.

Example with one required parameter and one optional parameter:

```java
@Tool(description = "Search for products in the catalog")
public String searchProducts(
        @ToolParam(description = "Product name or product code keyword to search for")
        String query,
        @ToolParam(
                description = "Maximum number of results to return, from 1 to 20; defaults to 10 if omitted",
                required = false)
        Integer limit) {

    int effectiveLimit = limit == null ? 10 : limit;
    if (effectiveLimit < 1 || effectiveLimit > 20) {
        throw new IllegalArgumentException("limit must be between 1 and 20");
    }

    return "Searching with keyword " + query + ", limit " + effectiveLimit;
}
```

`query` is required because `required` defaults to `true`. `limit` is optional because it is declared with `required = false`. In the example, `Integer` is used instead of `int` to represent an omitted parameter as `null`.

### Required Parameters

When a parameter must be present in a tool call request, keep `required = true` or omit this attribute since that is the default:

```java
@ToolParam(description = "Order ID to look up") String orderId
```

The description should clarify the format or value range if multiple identifier types exist. For example, "order ID issued by the sales system, formatted as ORD-..." is more helpful than "order ID".

### Optional Parameters

When the model can omit a parameter, declare `required = false`:

```java
@ToolParam(
    description = "Warehouse code to query; if omitted, the system uses the user's default warehouse",
    required = false)
String warehouseCode
```

Optionality in the schema does not automatically assign a Java default value. The method must decide how to handle an absent value. With reference types like `String`, `Integer`, or `LocalDate`, the application can receive `null`; with primitive types like `int` or `boolean`, `null` cannot be represented, so wrapper types should be used if you need to distinguish "not provided" from `0` or `false`.

`required = false` also does not mean the parameter can contain arbitrary values. If the user or model supplies a value, the application must still validate that value against business rules.

## Writing Clear Parameter Descriptions

The model only sees information included in the tool definition and conversation context. A good description must be specific enough to distinguish the parameter from similar concepts.

Clarify the following aspects whenever they are meaningful to the domain:

1. **Meaning:** does the parameter represent an identifier, name, keyword, quantity, or point in time?
2. **Format:** does the string have a prefix, what date format is expected, and what currency unit is used for amounts?
3. **Range:** are there bounds, a discrete set of choices, or specific rules for valid values?
4. **Context:** which user, warehouse, tenant, time zone, or resource type does the value apply to?
5. **Optionality:** if omitted, what default does the system use or what behavior applies?

Comparison examples:

| Weak Description | Clearer Description |
| --- | --- |
| `Code` | `Exact product SKU code, e.g., SKU-100; not the product name.` |
| `Start date` | `Start date for filtering data, in YYYY-MM-DD format and interpreted in the store's time zone.` |
| `Quantity` | `Number of products to retrieve, an integer from 1 to 50.` |
| `Status` | `Order status to filter by: PENDING, CONFIRMED, or CANCELLED.` |
| `Keyword` | `Phrase used to search in product names or descriptions; do not enter a SKU code in this parameter.` |

Descriptions should be brief, direct, and focused on a single parameter. Do not copy entire business workflows, security policies, or conversational instructions into every `description`. The tool description should explain the general purpose; parameter descriptions should explain specific inputs.

### Specifying Formats, Units, and Time Zones

Values such as dates, times, currencies, and measurements are easily misinterpreted without context. State formats and units explicitly:

```java
@Tool(description = "Find appointments within a date range")
public String findAppointments(
        @ToolParam(description = "Start date, ISO format YYYY-MM-DD")
        LocalDate fromDate,
        @ToolParam(description = "End date, ISO format YYYY-MM-DD; must be on or after the start date")
        LocalDate toDate,
        @ToolParam(description = "IANA time zone used to interpret dates, e.g., Asia/Ho_Chi_Minh")
        String timeZone) {

    if (toDate.isBefore(fromDate)) {
        throw new IllegalArgumentException("End date must be on or after start date");
    }
    return "Look up appointments";
}
```

The Java types and generated schema must be compatible with the conversion capabilities of the Spring AI version and provider in use. For temporal data, verify both the format the model sends and how the application converts it before calling the service.

### Describing Limits and Allowed Value Sets

If a parameter only accepts a fixed set of choices, clearly describe the allowed values and what each means. For example:

```java
@ToolParam(
    description = "Result sort order: PRICE_ASC (price ascending), PRICE_DESC (price descending), NAME_ASC (name A-Z)")
String sortBy
```

Using a Java `enum` can help represent a finite set of choices in the generated schema. Whether using an `enum` or a `String`, the application still needs to handle unconvertible data or disallowed values. Do not rely solely on natural-language descriptions to constrain data.

## How Is the Input Schema Formed?

Spring AI uses the method signature, Java types, and annotation metadata to generate the input schema for the tool. The schema describes the data structure the model must send when calling the tool. For the search example above, the schema can be visualized conceptually as follows:

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "Product name or product code keyword to search for"
    },
    "limit": {
      "type": "integer",
      "description": "Maximum number of results to return, from 1 to 20; defaults to 10 if omitted"
    }
  },
  "required": ["query"]
}
```

This is a conceptual illustration of the schema structure, not a guarantee that every provider receives the exact same schema string. Integrations may normalize or transform the schema according to the provider's API. The key points are that `query` is marked required, `limit` may be omitted, and each property's description travels with the tool definition.

The model uses the schema to generate a tool call. Spring AI then converts the input data to the method's parameter types and invokes the callback. The schema helps the model produce well-shaped data; it does not replace runtime validation. For example, describing `limit` as 1 to 20 does not guarantee every response stays within that range.

## Parameter Names and Java Compilation Metadata

Parameter names in the method signature also help clarify the schema. Use meaningful names like `orderId`, `fromDate`, and `warehouseCode` instead of `a`, `value`, or `param1`.

For the framework to reliably read parameter names via reflection, the Java project should retain parameter name metadata during compilation using the `-parameters` flag. With Maven Compiler Plugin, you can configure:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
```

With Gradle:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("-parameters")
}
```

After changing the compiler configuration, rebuild the class containing the tool method. Inspect the actual generated schema or test the callback to confirm property names are generated as expected.

## Designing Easy-to-Call Method Signatures

A good tool typically has a moderate number of parameters, clear data types, and a focused responsibility. If a method takes too many indistinguishable strings, the model can easily pass values in the wrong positions.

Example of a method with multiple parameters but vague descriptions:

```java
@Tool(description = "Search data")
public String search(String value, String type, String code, String option) {
    // Search logic
    return "...";
}
```

Its purpose and inputs can be clarified:

```java
@Tool(description = "Look up orders by order ID and optional status filter")
public String findOrders(
        @ToolParam(description = "Exact order ID, e.g., ORD-2026-001")
        String orderId,
        @ToolParam(description = "Status to filter by: PENDING, CONFIRMED, or CANCELLED; omit to include all statuses", required = false)
        String status) {
    // Validate inputs then call the business service
    return "...";
}
```

If the input is a structured group of related fields, consider a dedicated DTO type instead of creating a long list of discrete parameters. When using DTOs or nested types, inspect the actual schema generated by your Spring AI version, especially for optional fields, collections, enums, and date/time types.

## Combining `@ToolParam` with `ToolContext`

Not all data received by a tool method should be generated by the model. `ToolContext` is meant for application-supplied context, such as the authenticated principal, current tenant, or trace ID. This is trusted data from the application flow and not a parameter the user or model should fill in within the JSON tool call.

Conceptual example:

```java
@Tool(description = "Look up orders belonging to the current user")
public String findMyOrders(
        @ToolParam(description = "Order status to filter by; omit to include all statuses", required = false)
        String status,
        ToolContext toolContext) {

    String userId = (String) toolContext.getContext().get("userId");
    // Verify context and call the service using the application-authenticated userId
    return "Current user's orders";
}
```

`ToolContext` is a special parameter supplied by Spring AI to the callback and should not be described as a model-selected input. Meanwhile, `status` is data the model can propose, so it uses `@ToolParam`. The service still needs to validate the context and check access permissions; do not treat the mere presence of `userId` in the context as self-proving if the application has not verified its origin.

## Validating Data After Receiving a Tool Call

The model can produce syntactically valid JSON that is invalid in business terms. Therefore, the tool method or backing service must validate inputs before performing an action.

- Check for empty strings, whitespace, maximum length, and identifier format.
- Check that numbers fall within bounds, dates are valid, and the start date is not after the end date.
- Check enums or allowed value sets before translating into a query or business command.
- Check that the resource exists and falls within the scope accessible to the user or tenant.
- For write operations, check current state, permissions, confirmation, and idempotency as required by business rules.

Manual validation example:

```java
private void validateSku(String sku) {
    if (sku == null || sku.isBlank()) {
        throw new IllegalArgumentException("SKU must not be blank");
    }
    if (!sku.matches("SKU-[A-Z0-9-]{3,30}")) {
        throw new IllegalArgumentException("SKU format is invalid");
    }
}
```

You can use Bean Validation or the project's existing domain validation mechanisms. Whichever approach you choose, validation must occur on the application and service side. Never assume the model will always obey descriptions or schemas.

## Common Mistakes When Describing Parameters

| Symptom | Common Cause | How to Improve |
| --- | --- | --- |
| Model passes a product name into a SKU code parameter | Description fails to distinguish identifier from display name | Clearly state meaning, an example, and what does not belong in the parameter. |
| Model omits a needed parameter | Parameter is marked `required = false` or description fails to explain why it is needed | Set `required = true` and describe its specific purpose. |
| Optional parameter causes a null error | Code assumes the parameter always has a value | Use reference types, handle `null`, and define default values in the application. |
| Dates are misinterpreted | Format or time zone is not specified | State date/time format and time zone rules in the description. |
| Out-of-bounds values | Limits are only written in the description without runtime checks | Validate ranges in the callback or service. |
| Schema has unclear property names | Generic variable names or missing parameter name metadata | Use meaningful names and enable the `-parameters` compiler flag. |
| Model selects the wrong tool | Tool and parameter descriptions overlap or are overly generic | Differentiate each tool's purpose and each parameter's responsibility. |

When investigating issues, inspect all three layers: the description and schema sent to the model, the JSON returned by the model, and the conversion/validation step in the application. This helps pinpoint whether the bug lies in tool selection, argument generation, or execution logic.

## Testing Parameter Definitions and Callbacks

Tests should verify both metadata and execution behavior:

1. **Metadata checks:** verify parameter names, data types, descriptions, and required field lists in the generated schema.
2. **Required parameter checks:** test missing required parameters or passing blank values; confirm the request is appropriately rejected.
3. **Optional parameter checks:** test omitting the parameter, passing `null` if the conversion pipeline allows it, and passing valid values; confirm application defaults are applied properly.
4. **Boundary checks:** test negative numbers, out-of-range numbers, overly long strings, invalid dates, and unsupported enum values.
5. **Permission checks:** test resource IDs belonging to another user or tenant; confirm the service denies access.
6. **Integration checks:** use a mock model or controlled tool call responses to verify input JSON maps properly to method parameters.

Do not rely solely on a single real-model call to conclude annotations work properly. Testing schemas and callbacks directly yields stable results that do not depend on a model's stochastic phrasing. You can then run additional integration tests against a real model to evaluate description quality.

## Principles to Remember

- Use `@Tool` to describe the overall purpose of the tool method.
- Use `@ToolParam(description = ...)` to explain each input precisely.
- Keep `required = true` for mandatory data; use `required = false` for skippable data.
- For optional parameters, handle missing values in application code; the annotation does not automatically set default values.
- Choose meaningful variable names, state format/unit/range when necessary, and inspect the generated schema.
- Use `ToolContext` for application-supplied context rather than turning identity and permissions into model-chosen parameters.
- Always validate inputs and permissions on the application side before calling services or triggering side effects.

`@ToolParam` makes the input contract easier to understand for both the model and developers. With clear descriptions, an accurate schema, and thorough runtime checks, tools become easier to call reliably, easier to test, and safer when connected to business services.
