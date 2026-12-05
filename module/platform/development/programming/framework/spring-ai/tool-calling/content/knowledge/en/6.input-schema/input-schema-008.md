# Customizing Schemas with Spring AI, Jackson, or Swagger Annotations

When Spring AI exposes a method as a tool, the framework generates a JSON Schema from the method's parameters. This schema is sent alongside the tool definition so the model knows field names, data types, semantics, and which fields are required. Even a syntactically valid Java signature can produce a confusing schema if parameter names are vague, descriptions omit formats, or requiredness is marked incorrectly.

Spring AI supports three annotation groups to enrich schemas: Spring AI's own annotations, Jackson annotations, and Swagger annotations. You can use them directly on method parameters or on properties of nested data types. This lesson focuses on the two pieces of metadata explicitly supported during schema generation: descriptions and required/optional status.

## After This Lesson, You Will Be Able To

- Explain how Spring AI generates JSON Schema from method or function parameters.
- Use `@ToolParam` to describe parameters and specify requiredness.
- Use Jackson's `@JsonClassDescription`, `@JsonPropertyDescription`, and `@JsonProperty`.
- Use Swagger's `@Schema` to supply descriptions and optional status.
- Understand precedence order when multiple annotations declare required/optional status.
- Customize schemas for nested DTOs or records.
- Inspect the generated schema and validate data on the application side before executing business logic.

## Input Schema Is the Contract Between Model and Application

A tool has three primary descriptive elements:

- **Tool name:** the identifier the model uses when requesting a tool invocation.
- **Tool description:** explains what the tool does and when it should be used.
- **Input schema:** describes the JSON structure the model must produce to call the tool.

For example, suppose a user asks: "Find black laptops, max price 25 million, return only 5 products." The application might provide a `searchProducts` tool with parameters `keyword`, `color`, `maxPrice`, and `limit`. The schema tells the model that `keyword` is a string, `maxPrice` is a number, `limit` is an integer, and certain parameters may be omitted.

The flow can be visualized as follows:

~~~mermaid
flowchart TD
    A[Java method and annotations] --> B[Spring AI JsonSchemaGenerator]
    B --> C[ToolDefinition: name, description, inputSchema]
    C --> D[Attach tool definition to request]
    D --> E[Model generates tool name and JSON arguments]
    E --> F[Application maps and validates inputs]
    F --> G[ToolCallback invokes business service]
    G --> H[Result returns through tool calling flow]
~~~

The schema is neither executable code nor a security layer. It guides the model to produce inputs in a structure the application expects. The application must still validate data, authenticate users, and enforce authorization before calling services.

Spring AI uses `JsonSchemaGenerator` to generate schemas for method-based tools and function-based tools. With `@Tool` declarations, you normally do not need to write JSON Schema manually. The framework infers the schema from the method signature, then reads supported annotations to add descriptions and requiredness.

## Customizing with Spring AI's @ToolParam

`@ToolParam` is the most direct and explicit option when authoring tools in Spring AI. The annotation has two key attributes:

- `description`: explains the parameter, format, unit, value range, or interpretation rules.
- `required`: determines whether the parameter is required or optional. Defaults to `true`.

Example:

~~~java
@Component
public class ProductTools {

    private final ProductSearchService productSearchService;

    public ProductTools(ProductSearchService productSearchService) {
        this.productSearchService = productSearchService;
    }

    @Tool(description = "Search products by keyword and filters. Use when the user wants to look up a list of products.")
    public List<ProductSummary> searchProducts(
            @ToolParam(description = "Keyword for product name or SKU to search") String keyword,
            @ToolParam(description = "Product color, e.g. black, white, or silver", required = false)
            String color,
            @ToolParam(description = "Maximum price, in VND", required = false)
            BigDecimal maxPrice,
            @ToolParam(description = "Number of results to return, from 1 to 20", required = false)
            Integer limit) {

        return productSearchService.search(keyword, color, maxPrice, limit);
    }
}
~~~

In this example:

- `keyword` is required by default; the annotation clarifies the field's meaning.
- `color`, `maxPrice`, and `limit` are optional.
- The `maxPrice` description states the VND unit so the model does not confuse dong, thousands of dong, or USD.
- The `limit` description states the intended range. The application must still enforce that limit at execution time.

The generated schema has a shape similar to:

~~~json
{
  "type": "object",
  "properties": {
    "keyword": {
      "type": "string",
      "description": "Keyword for product name or SKU to search"
    },
    "color": {
      "type": "string",
      "description": "Product color, e.g. black, white, or silver"
    },
    "maxPrice": {
      "type": "number",
      "description": "Maximum price, in VND"
    },
    "limit": {
      "type": "integer",
      "description": "Number of results to return, from 1 to 20"
    }
  },
  "required": ["keyword"]
}
~~~

This is a structural illustration, not a dump captured from a specific run. Exact property names and JSON types depend on the Java signature, schema generation configuration, and Spring AI version.

### When Should You Use @ToolParam?

Use `@ToolParam` when you want annotations close to the tool method and want to express tool-calling intent clearly. It is especially helpful when a parameter needs a description tailored for the model, distinct from how that field is documented in a standard API or data doc.

A good description should answer:

- What value does the model need to pass?
- What format does the value use?
- What is the unit?
- What are the valid values?
- If the value is unknown, can it be omitted?

For example, "Start date" is too vague. "Start date in ISO-8601 format `yyyy-MM-dd`, in the account's timezone" helps the model produce much cleaner inputs.

## Customizing with Jackson Annotations

Spring AI supports Jackson description annotations during schema generation:

- `@JsonClassDescription`: describes a data type, typically used on DTOs or nested objects.
- `@JsonPropertyDescription`: describes a property or parameter.
- `@JsonProperty(required = false)`: marks a property as optional in the generated schema.

Example DTO used as search criteria:

~~~java
import com.fasterxml.jackson.annotation.JsonClassDescription;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonPropertyDescription;

@JsonClassDescription("Filter used to search products in the catalog")
public record ProductFilter(

        @JsonPropertyDescription("Keyword for product name, SKU code, or partial description")
        String keyword,

        @JsonPropertyDescription("Brand to filter by, e.g. Acme or Contoso")
        @JsonProperty(required = false)
        String brand,

        @JsonPropertyDescription("Product category code")
        @JsonProperty(required = false)
        String categoryId
) {
}
~~~

This data type can be used as a tool parameter:

~~~java
@Tool(description = "Search products using the provided filter")
public List<ProductSummary> searchProducts(ProductFilter filter) {
    return productSearchService.search(filter);
}
~~~

Spring AI can apply description extraction recursively to nested types. Class-level and property-level descriptions help the model understand composite objects without cramming every instruction into the method's description.

`@JsonProperty(required = false)` affects the input schema generated by Spring AI. Do not infer that every Jackson setting or every Jackson annotation automatically translates into a JSON Schema constraint. Use only annotations documented by Spring AI for schema generation.

### Comparing Jackson Annotations

| Annotation | Typical Placement | Purpose in Schema |
|---|---|---|
| `@JsonClassDescription` | Class or record | Describes the meaning of an object |
| `@JsonPropertyDescription` | Field, getter, or parameter | Describes a property |
| `@JsonProperty(required = false)` | Property or applicable parameter | Marks a property as optional |

Jackson is widely used in Spring Boot, so these annotations are usually already in your application's dependencies. If a minimal project lacks `jackson-annotations`, add the corresponding dependency under your project's dependency management.

## Customizing with Swagger @Schema Annotation

If your project already uses Swagger/OpenAPI, you can leverage `@Schema` from `io.swagger.v3.oas.annotations.media` to describe parameters and specify requiredness.

Example:

~~~java
import io.swagger.v3.oas.annotations.media.Schema;

@Tool(description = "Search orders by status and date range")
public List<OrderSummary> searchOrders(
        @Schema(
                description = "Order status: PENDING, PROCESSING, SHIPPED, or DELIVERED",
                required = true
        )
        OrderStatus status,

        @Schema(
                description = "Start date in ISO-8601 format, yyyy-MM-dd",
                required = false
        )
        LocalDate startDate,

        @Schema(
                description = "End date in ISO-8601 format, yyyy-MM-dd",
                required = false
        )
        LocalDate endDate) {

    return orderQueryService.search(status, startDate, endDate);
}
~~~

Here, `status` is required while the two date bounds may be omitted. The descriptions also clarify valid status values and expected date formats.

To compile code using `@Schema`, the project needs a `swagger-annotations` artifact compatible with your active dependency set. If the application already uses springdoc or an OpenAPI starter, this annotation may already be pulled in transitively; inspect the dependency tree instead of adding a conflicting duplicate version.

### Not All OpenAPI Attributes Become Tool Schema Constraints

`@Schema` is an annotation with many attributes designed for OpenAPI documentation. However, Spring AI only reads metadata supported by its JSON Schema generator. Spring AI's documentation explicitly describes extracting descriptions and required/optional status from `@Schema`; do not assume that attributes like `example`, `implementation`, `accessMode`, `deprecated`, or full OpenAPI validation metadata will automatically appear in the schema sent to the model.

If the model needs to know a value range, put that range in the description or use a finite type such as an enum where appropriate. If you need JSON Schema constructs beyond what annotation metadata supports, consider building a custom `ToolDefinition` with an explicit `inputSchema`.

## Precedence Order for Determining Required and Optional

By default, input parameters are treated as required. Spring AI supports marking parameters optional via the following annotations, from highest to lowest precedence:

1. `@ToolParam(required = false)` — Spring AI annotation.
2. `@JsonProperty(required = false)` — Jackson annotation.
3. `@Schema(required = false)` — Swagger annotation.
4. `@Nullable` — Spring Framework nullability annotation.

When multiple annotations conflict, the higher-precedence declaration determines required/optional status in the schema generator. For example, `@ToolParam(required = true)` explicitly indicates the parameter remains required even if a nullability annotation appears elsewhere.

Example:

~~~java
@Tool(description = "Look up customer details")
public CustomerSummary getCustomer(
        @ToolParam(description = "Customer ID", required = true)
        String customerId,

        @JsonProperty(required = false)
        @JsonPropertyDescription("Email address if known to the caller")
        String email,

        @Schema(description = "Additional segment code", required = false)
        String segment) {

    return customerService.find(customerId, email, segment);
}
~~~

Avoid stacking multiple annotations declaring the same metadata unnecessarily. If a single parameter carries `@ToolParam`, `@JsonProperty`, and `@Schema`, maintainers will struggle to tell which annotation actually governs the schema. Pick one primary source of metadata and combine annotations only when there is a clear reason.

### Required Does Not Guarantee Valid Data

If a parameter is marked required, the model must supply a value for that field when calling the tool. If marked optional, the model may omit that field. This status does not prove whether a value is valid under business rules.

For example:

- `limit` may be optional, yet when provided it must be between 1 and 20.
- `startDate` and `endDate` may be optional, yet if both are present, start date must be on or before end date.
- `email` may be optional, yet if provided it must match a format accepted by the application.
- `status` may be required, yet it must still belong to the status values permitted by business logic.

A model can produce a JSON-type-valid string that has the wrong format, falls outside bounds, or references unauthorized data. The callback or business service must check these conditions before executing queries or mutating state.

## Optional, Null, and Omitted Fields

Three states are frequently confused:

- **Required:** the model must send the field.
- **Optional:** the model may omit the field.
- **Nullable:** the field may hold `null` according to the data contract.

Marking a field optional does not necessarily mean the model must send `null` when it does not know the value. Typically, it can omit the property from the JSON altogether. Application code must handle missing values.

For optional parameters, prefer boxed types such as `Integer`, `Long`, or `Boolean` over primitives `int`, `long`, `boolean` when you need to distinguish a missing value from a default. For example, `Integer limit` can be `null` when omitted; `int limit` cannot represent a missing state.

Example of handling an optional parameter:

~~~java
private int normalizeLimit(Integer requestedLimit) {
    if (requestedLimit == null) {
        return 10;
    }

    if (requestedLimit < 1 || requestedLimit > 20) {
        throw new IllegalArgumentException("limit must be between 1 and 20");
    }

    return requestedLimit;
}
~~~

Application defaults are business rules decided by developers. Never mark a field optional and implicitly let the model choose an unsafe default.

## Combining Annotations on Parameters and Nested DTOs

When a tool has many filters, rather than creating a method with a long list of flat parameters, you can group them into a record or POJO. Spring AI supports schema generation for common data types and reads description annotations recursively on nested types.

Example:

~~~java
@JsonClassDescription("Product filtering criteria")
public record ProductSearchCriteria(

        @ToolParam(description = "Keyword for product name or SKU")
        String keyword,

        @JsonPropertyDescription("Brand ID to filter by")
        @JsonProperty(required = false)
        String brandId,

        @Schema(
                description = "Maximum price in VND",
                required = false
        )
        BigDecimal maxPrice,

        @Schema(
                description = "Maximum number of results, from 1 to 20",
                required = false
        )
        Integer limit
) {
}
~~~

The tool method receives the object:

~~~java
@Tool(description = "Search products by filter criteria")
public List<ProductSummary> search(
        @ToolParam(description = "Product search filter criteria")
        ProductSearchCriteria criteria) {

    return productSearchService.search(criteria);
}
~~~

The model needs to produce a JSON object with matching fields. The class-level description explains the overall purpose of the filter; each property description explains how to supply that value. Requiredness of each property is determined by the annotations on that property.

Do not group fields into an object solely to shrink the parameter count if doing so makes the schema harder to understand. Nested structures should reflect meaningful business groupings. Property names should remain stable and accurately describe what the service needs.

## Which Annotation Should You Choose?

| Scenario | Preferred Annotation | Reason |
|---|---|---|
| Metadata needed only for tool calling | `@ToolParam` | Clear, Spring AI-native, and highest precedence |
| DTO already uses Jackson | `@JsonClassDescription`, `@JsonPropertyDescription`, `@JsonProperty` | Reuses descriptions across types and properties |
| Project standardized on OpenAPI | `@Schema` | Shares API and tool descriptions within Spring AI's supported scope |
| Schema needs more than descriptions/requiredness | `ToolDefinition.inputSchema` | Direct control over JSON Schema |

A practical rule of thumb is to pick annotations based on metadata ownership. If the schema serves only tools, use `@ToolParam`. If a data type is shared across layers and already documented with Jackson, place metadata on the DTO. If the project manages APIs with OpenAPI, use `@Schema` for fields whose descriptions should be shared.

There is no need to repeat the exact same description across three annotations. When multiple systems inspect a DTO, clarify which metadata serves as general data documentation and which serves as model-specific instructions.

## When Annotations Aren't Enough: Declaring inputSchema Explicitly

Annotations work well for most method-based tools. When you need specific JSON Schema constructs that existing annotations cannot express, you can build a `ToolDefinition` and supply `inputSchema` directly.

~~~java
ToolDefinition definition = ToolDefinition.builder()
        .name("searchProducts")
        .description("Search products using the provided criteria")
        .inputSchema("""
                {
                  "type": "object",
                  "properties": {
                    "keyword": {
                      "type": "string",
                      "description": "Keyword for product name or SKU"
                    },
                    "limit": {
                      "type": "integer",
                      "minimum": 1,
                      "maximum": 20
                    }
                  },
                  "required": ["keyword"],
                  "additionalProperties": false
                }
                """)
        .build();
~~~

This is an illustrative schema definition. When using a custom callback, ensure the schema and execution logic stay aligned: field names, data types, required status, and constraints must all be verified in the application. Declaring `minimum`, `maximum`, or `additionalProperties` in the schema does not replace server-side validation.

Use an explicit schema only when you truly need direct control over JSON structure. For typical tool methods, annotations keep the schema tied to the Java signature and reduce the risk of drift between method and JSON.

## Inspecting the Actual Schema

Do not just read annotations and assume the generated schema is right. Inspect `ToolDefinition.inputSchema()` on the callback actually registered by the application.

An inspection workflow:

1. Create callbacks from the tool object using Spring AI's active mechanism.
2. Retrieve `ToolDefinition` from the callback.
3. Read `inputSchema()` and parse the JSON.
4. Verify `properties`, `description`, data types, and the `required` array.
5. Compare the schema against the contract expected by the service.

Example inspection skeleton:

~~~java
ToolCallback[] callbacks = ToolCallbacks.from(productTools);

ToolDefinition definition = callbacks[0].getToolDefinition();
String schemaJson = definition.inputSchema();

// Parse schemaJson with Jackson JsonNode in tests.
// Verify properties.keyword, properties.limit, and required.
~~~

Callback names and array order should not be relied upon as fixed identifiers if the tool set can change. In real tests, look up the callback by `ToolDefinition.name()`, then inspect that tool's schema.

Whenever you change annotations, compare the schema before and after as a contract change. Switching a field from required to optional can alter model behavior and how the callback processes inputs.

## Validation Still Belongs to the Application

JSON Schema helps the model generate inputs in the expected shape. It does not guarantee that:

- a date string represents a valid calendar date;
- a customer ID belongs to the current user;
- a value lies within business limits;
- the user is authorized to access the data;
- the order state permits the operation;
- inputs are free of malicious payloads or within system resource limits.

For example, even when the `limit` description says "from 1 to 20", the service must still validate:

~~~java
public List<ProductSummary> search(
        String keyword,
        Integer limit) {

    if (keyword == null || keyword.isBlank()) {
        throw new IllegalArgumentException("keyword must not be blank");
    }

    int safeLimit = limit == null ? 10 : limit;

    if (safeLimit < 1 || safeLimit > 20) {
        throw new IllegalArgumentException("limit must be from 1 to 20");
    }

    return productRepository.search(keyword, safeLimit);
}
~~~

For sensitive data, never expose user ID, tenant ID, or access permissions as model-populated parameters. Obtain identity from the authenticated principal or application-supplied `ToolContext`, then enforce authorization inside the business service.

## Common Mistakes When Customizing Schemas

- **Overly vague descriptions:** the model cannot tell formats, units, or value ranges. Write specific descriptions with valid examples.
- **Marking every field required:** the model may fabricate data for fields the user never supplied. Mark fields required only when truly necessary.
- **Marking required fields optional:** the callback may receive null or missing data and fail. Double-check the service contract.
- **Expecting all OpenAPI `@Schema` attributes to appear in tool schemas:** Spring AI reads only supported metadata. Inspect the actual JSON Schema.
- **Declaring conflicting annotations:** maintainers cannot tell which value takes effect. Choose one primary annotation and verify precedence.
- **Confusing optional with null:** the model may omit a property instead of sending null. Handle missing fields explicitly.
- **Trusting the schema instead of validating:** schemas do not grant permissions or enforce business rules. Validate on the backend.
- **Skipping schema checks after editing DTOs:** changing fields or annotations can silently alter the tool contract without compile errors.

## Input Schema Design Checklist

- [ ] Tool name and description clearly state the action, scope, and usage conditions.
- [ ] Every parameter has a meaningful name and description specifying format, unit, or value range.
- [ ] Only genuinely necessary fields are marked required.
- [ ] Optional fields use Java types capable of representing absent values.
- [ ] Annotations are chosen based on metadata ownership: Spring AI, Jackson, or Swagger.
- [ ] No conflicting annotations or redundant duplicated descriptions exist.
- [ ] Nested DTOs carry both object-level and property-level descriptions.
- [ ] The actual generated schema is verified in tests.
- [ ] The backend validates inputs and enforces authorization before invoking services.
- [ ] No secrets or access-control data are exposed as model-generated parameters.

## Design Takeaways

Spring AI automatically generates JSON Schema from method or function signatures. `@ToolParam` is the most direct way to describe parameters and set required/optional status; Jackson provides annotations for class/property descriptions and requiredness; Swagger provides `@Schema` for descriptions and optional status within Spring AI's supported scope.

Parameters are required by default. When marking parameters optional, the precedence order is `@ToolParam(required = false)`, `@JsonProperty(required = false)`, `@Schema(required = false)`, and then `@Nullable`. Inspect the actual generated schema, handle missing values, and always validate inputs on the application side before executing business logic.

## References

- [Spring AI 1.0 Reference — Tool Calling and JSON Schema](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI Reference — Tool Calling and JSON Schema](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Jackson Annotations](https://github.com/FasterXML/jackson-annotations)
- [Swagger Core — @Schema](https://docs.swagger.io/swagger-core/v2.2.30/apidocs/io/swagger/v3/oas/annotations/media/Schema.html)
