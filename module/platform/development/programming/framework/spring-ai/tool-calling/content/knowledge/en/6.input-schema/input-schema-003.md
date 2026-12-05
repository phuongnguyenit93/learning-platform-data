# Modeling Arguments with Records or DTOs

When a tool only needs a few simple parameters, a `@Tool` method can accept `String`, numbers, or enums directly. However, a business operation often requires multiple related fields: keyword, category, price range, stock availability, or a time range. Passing all of them as separate parameters quickly makes the method signature long and hard to extend.

Spring AI can use a structured data type such as a Java `record` or DTO as a tool method argument. That type becomes the input contract: the model generates a JSON object matching the schema, the framework converts the object into the Java type, and the tool method forwards the validated request to the business service.

In the `SPRING_AI_TOOL_CALLING` module, this modeling approach keeps a clear boundary between arguments the model is allowed to propose and internal data that the application must supply via `ToolContext`. The application remains responsible for validation, authorization, business rules, and execution.

After this lesson, you will be able to:

- Choose a `record` or DTO as the argument type for a `@Tool` method.
- Design properties, data types, enums, required fields, and optional fields aligned with JSON Schema.
- Use nested objects when fields form a clear business concept.
- Validate data after the framework converts JSON into a Java object.
- Separate model-generated data from tenant, principal, and trusted information passed by the application.

## 1. Why Use a Structured Input Type?

Suppose a user wants to search for products with multiple filters. A signature with separate parameters might look like this:

```java
@Tool(description = "Search products using multiple criteria")
public List<ProductSummary> searchProducts(
        String keyword,
        ProductCategory category,
        BigDecimal minPrice,
        BigDecimal maxPrice,
        Boolean inStockOnly) {
    // ...
}
```

As the number of criteria grows, the method becomes harder to read, test, and change. The model must also populate multiple top-level fields without a single Java type representing the entire search request.

You can group them into a record:

```java
public record ProductSearchRequest(
    String keyword,
    ProductCategory category,
    BigDecimal minPrice,
    BigDecimal maxPrice,
    Boolean inStockOnly
) {}
```

The tool method then receives a single object:

```java
@Tool(description = "Search products by keyword and filters")
public List<ProductSummary> searchProducts(ProductSearchRequest request) {
    return catalogService.search(request);
}
```

At this point, the tool call argument is a JSON object whose properties correspond to the record's components. A structured input type helps:

- Group fields that belong to the same business request.
- Reuse the contract across tools, services, and tests when appropriate.
- Clearly express data types and relationships between fields.
- Add optional filters without bloating the method signature.
- Create a central place to normalize and validate input.

Not every tool needs a DTO. For an operation that only takes an identifier or a keyword, a simple parameter remains easier to understand. Use a record/DTO when multiple fields form a meaningful request that should be managed as one unit.

## 2. Records Are a Concise Choice for Input Contracts

Java `record`s fit input data well because they represent a group of values and provide constructors, accessors, and `equals`, `hashCode`, and `toString` methods. Record components are declared right in the type header, making the structure immediately visible to readers.

A fuller example:

```java
import java.math.BigDecimal;

import com.fasterxml.jackson.annotation.JsonPropertyDescription;

public record ProductSearchRequest(
    @JsonPropertyDescription("Search keyword or product name")
    String keyword,

    @JsonPropertyDescription("Product category filter; optional")
    ProductCategory category,

    @JsonPropertyDescription("Minimum price, non-negative; optional")
    BigDecimal minPrice,

    @JsonPropertyDescription("Maximum price, non-negative; optional")
    BigDecimal maxPrice,

    @JsonPropertyDescription("Only return in-stock products; omit to skip stock filtering")
    Boolean inStockOnly
) {
    public ProductSearchRequest {
        if (keyword == null || keyword.isBlank()) {
            throw new IllegalArgumentException("keyword must not be blank");
        }

        keyword = keyword.strip();

        if (keyword.length() > 80) {
            throw new IllegalArgumentException("keyword must not exceed 80 characters");
        }

        if (minPrice != null && minPrice.signum() < 0) {
            throw new IllegalArgumentException("minPrice must not be negative");
        }

        if (maxPrice != null && maxPrice.signum() < 0) {
            throw new IllegalArgumentException("maxPrice must not be negative");
        }

        if (minPrice != null && maxPrice != null
                && minPrice.compareTo(maxPrice) > 0) {
            throw new IllegalArgumentException("minPrice must not be greater than maxPrice");
        }
    }
}
```

`@JsonPropertyDescription` is Jackson metadata for describing a property. Spring AI builds the schema through the JSON Schema generation mechanism configured in the application; whether a metadata annotation is accurately reflected in the schema depends on the generator and version in use. Therefore, inspect the actual schema the application sends to the model rather than relying solely on the presence of annotations in source code.

A record can use a compact constructor to normalize or reject data as soon as the object is constructed. This is useful for invariants that must always hold, such as a non-blank keyword or a minimum value not exceeding a maximum value. When multi-step checks or business state lookups are needed, delegate those to a validator or service instead of making the constructor depend on a database.

## 3. Declaring Enums and Data Types for Properties

Pick Java types that accurately reflect each property's meaning. For example, a product category with a finite set of values should be represented as an enum:

```java
public enum ProductCategory {
    KEYBOARD,
    MOUSE,
    MONITOR,
    ACCESSORY
}
```

Enums constrain the set of values the model can propose. Even so, a syntactically valid enum value is not necessarily valid for a specific operation. The service must still check business rules, such as whether that category is permitted in the current tenant.

For currency, prefer `BigDecimal` over `double` to avoid binary floating-point precision issues in comparisons and calculations. For dates and times, use explicit temporal types such as `LocalDate` or `OffsetDateTime`, and describe the format and timezone required by business rules. Do not use `String` for every field when a suitable Java type exists.

| Data | Usually Suitable Type | What to Specify |
|---|---|---|
| Keywords, identifiers | `String` | Length, format, allowed characters |
| Quantities, counts | `Integer` or `Long` | Minimum/maximum bounds |
| Prices, monetary amounts | `BigDecimal` | Currency unit, decimal scale, value range |
| Finite states | `enum` | Supported values and meanings |
| Calendar date without time | `LocalDate` | Date format and time range limits |
| Instant with timezone | `OffsetDateTime` or `Instant` | Offset/timezone convention |
| Optional flag | `Boolean` | Meaning when true, false, and omitted |

## 4. Designing Required and Optional Fields

A good schema distinguishes required data from optional filters. In `ProductSearchRequest`, `keyword` is necessary to perform a search; `category`, `minPrice`, `maxPrice`, and `inStockOnly` may be omitted.

An illustrative JSON Schema for that contract might look like:

```json
{
  "type": "object",
  "properties": {
    "keyword": {
      "type": "string",
      "description": "Search keyword or product name"
    },
    "category": {
      "type": "string",
      "enum": ["KEYBOARD", "MOUSE", "MONITOR", "ACCESSORY"]
    },
    "minPrice": { "type": "number" },
    "maxPrice": { "type": "number" },
    "inStockOnly": { "type": "boolean" }
  },
  "required": ["keyword"],
  "additionalProperties": false
}
```

This schema illustrates the contract's intent, not a guarantee that every Spring AI version or provider will produce the exact same keywords. Schema generator configuration, supported annotations, and provider tool-calling modes can alter the actual schema. Inspect the real JSON Schema in debug logs or callback tests before deploying to production.

Some important considerations:

- Required fields must appear in the schema and be re-validated at execution time.
- Optional fields should have a clear behavior when omitted.
- `Boolean` distinguishes `true`, `false`, and `null` (not provided). Primitive `boolean` only has `true` or `false`, so it cannot represent an unselected state.
- `null`, an omitted property, and a default value are not always equivalent. Choose a clear convention for each field.
- Do not mark every property as required just because a record's constructor lists all components.

For providers or schema modes that require every field to be present, you may need to adjust the contract so the model sends an explicit value, such as an enum value `ANY` instead of omitting an optional field. Use this approach only when `ANY` has clear business meaning and is validated on the application side.

## 5. Passing a Record into a `@Tool` Method

Declare a record parameter in the tool method. `@ToolParam` describes the entire input object at the parameter level; individual property descriptions can be supplied using metadata supported by the schema generator.

```java
import java.util.List;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class ProductCatalogTools {

    private final ProductCatalogService catalogService;

    public ProductCatalogTools(ProductCatalogService catalogService) {
        this.catalogService = catalogService;
    }

    @Tool(
        name = "search_products",
        description = "Search products by keyword and optional filters. "
            + "Reads the catalog only and returns at most 5 results."
    )
    public List<ProductSummary> searchProducts(
            @ToolParam(description = "Product search criteria object")
            ProductSearchRequest request) {

        return catalogService.search(request, 5);
    }
}
```

When the model invokes the tool, the arguments look like an object similar to:

```json
{
  "keyword": "wireless mechanical keyboard",
  "category": "KEYBOARD",
  "minPrice": 500000,
  "maxPrice": 2500000,
  "inStockOnly": true
}
```

Spring AI uses its argument converter to turn the JSON into `ProductSearchRequest`, and the callback then invokes the method. If the JSON is malformed or cannot be converted to the Java type, an error can occur before the method body runs. Therefore, test both the conversion step and the logic inside the method.

Do not manually parse JSON strings with string splitting or regex inside a tool method. Let the framework's JSON conversion mechanism instantiate the declared type; if you need custom mapping control, configure the appropriate converter/mapper and test that contract.

## 6. When to Use a DTO Class Instead of a Record?

Records suit concise, immutable data contracts. A DTO class may be more suitable when compatibility with libraries requiring a no-arg constructor and setters is needed, when inheritance is required, or when flexible object construction is desired.

Example of a JavaBean DTO:

```java
import java.math.BigDecimal;

public class ProductSearchDto {

    private String keyword;
    private ProductCategory category;
    private BigDecimal minPrice;
    private BigDecimal maxPrice;
    private Boolean inStockOnly;

    public ProductSearchDto() {
    }

    public String getKeyword() {
        return keyword;
    }

    public void setKeyword(String keyword) {
        this.keyword = keyword;
    }

    public ProductCategory getCategory() {
        return category;
    }

    public void setCategory(ProductCategory category) {
        this.category = category;
    }

    public BigDecimal getMinPrice() {
        return minPrice;
    }

    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }

    public BigDecimal getMaxPrice() {
        return maxPrice;
    }

    public void setMaxPrice(BigDecimal maxPrice) {
        this.maxPrice = maxPrice;
    }

    public Boolean getInStockOnly() {
        return inStockOnly;
    }

    public void setInStockOnly(Boolean inStockOnly) {
        this.inStockOnly = inStockOnly;
    }
}
```

The `@Tool` method can accept `ProductSearchDto` instead of `ProductSearchRequest`. The DTO class must provide accessors and instantiation mechanisms usable by the configured JSON mapper. After deserialization, the application must still invoke a validator or perform manual checks before calling the service.

| Criterion | `record` | DTO Class |
|---|---|---|
| Declaration | Concise, properties in header | Longer, usually fields and accessors |
| Immutability | Final components, no setters | Can be immutable or mutable by design |
| Constructor | Explicit canonical constructor | Can have no-arg and overloaded constructors |
| Input normalization | Compact constructor | Constructor, setters, or validator |
| Library compatibility | Requires mapper support for records | Generally compatible with JavaBean mappers |
| Best fit | Contracts requiring conciseness and immutability | Contracts needing setters, inheritance, or JavaBean compatibility |

Use the simplest type supported by your application's JSON mapper and schema generator. Do not pick a DTO class out of habit when records are well supported in your stack.

## 7. Modeling Nested Objects

When a group of properties forms a distinct concept, you can represent it as a nested record. For instance, a price range has two endpoints that always need to be validated together:

```java
import java.math.BigDecimal;

public record PriceRange(
    BigDecimal min,
    BigDecimal max
) {
    public PriceRange {
        if (min != null && min.signum() < 0) {
            throw new IllegalArgumentException("min must not be negative");
        }
        if (max != null && max.signum() < 0) {
            throw new IllegalArgumentException("max must not be negative");
        }
        if (min != null && max != null && min.compareTo(max) > 0) {
            throw new IllegalArgumentException("min must not be greater than max");
        }
    }
}

public record ProductSearchRequest(
    String keyword,
    ProductCategory category,
    PriceRange priceRange,
    Boolean inStockOnly
) {}
```

The corresponding JSON object might look like:

```json
{
  "keyword": "monitor",
  "category": "MONITOR",
  "priceRange": {
    "min": 2000000,
    "max": 8000000
  },
  "inStockOnly": true
}
```

Nested objects help group fields that share validation rules, though every level adds schema complexity. Create nested objects only when they carry domain meaning or are reused. If there are only two simple fields and a provider/model handles nested objects unreliably, keeping those fields at the top level may be better.

Do not introduce deeply nested structures, multi-level nested arrays, or maps with arbitrary keys unless the task genuinely demands them. Overly broad structures make it harder for the model to generate valid JSON and harder for the application to bound inputs.

## 8. Inspecting the Generated Schema

Java types are the source of input definitions, but the final contract seen by the model is the JSON Schema produced after processing by Spring AI and provider adapters. Verify the actual schema rather than assuming it always mirrors the Java structure verbatim.

When inspecting a schema, check:

1. Are the tool name and description accurate?
2. Is the root an object as expected?
3. Do property names match the record components or getters?
4. Are the data types right: string, number, boolean, array, object, or enum?
5. Which fields are in `required`? Are optional fields actually allowed to be omitted?
6. Are property descriptions preserved?
7. Are nested objects and enums accepted by the provider?
8. Does the schema accidentally expose any internal properties?

Schemas can be logged at debug level or inspected via the tool definition object in unit tests, depending on the Spring AI API and version. Avoid logging full prompts/arguments in production environments if they contain sensitive data.

A contract test can assert key properties without brittle checks on whitespace or JSON key ordering:

```java
@Test
void productSearchSchemaExposesOnlyExpectedProperties() {
    ToolCallback callback = ToolCallbacks.from(new ProductCatalogTools(catalogService))[0];

    String schema = callback.getToolDefinition().inputSchema();

    assertThat(schema).contains("keyword");
    assertThat(schema).contains("category");
    assertThat(schema).contains("minPrice");
    assertThat(schema).contains("maxPrice");
    assertThat(schema).contains("inStockOnly");
    assertThat(schema).doesNotContain("tenantId");
}
```

This is a conceptual test example; accessor signatures and how `inputSchema()` is retrieved should match your Spring AI version. If the API returns a different type, adjust the access call while keeping the goal of verifying the published schema.

## 9. Model Arguments vs. Trusted Application Data

Do not put all data needed by the service into the input record. There are two categories of data with different trust sources:

| Category | Examples | Source |
|---|---|---|
| Business arguments the model may propose | Keyword, category, price range, order ID | Tool call generated by the model |
| Trusted context | Tenant ID, principal, permissions, correlation ID | Application retrieved from session or authentication system |

For a multi-tenant search tool, you can accept `ProductSearchRequest` from the model and `ToolContext` from the application:

```java
@Tool(
    name = "search_products",
    description = "Search products in the current tenant's catalog."
)
public List<ProductSummary> searchProducts(
        @ToolParam(description = "Product search criteria")
        ProductSearchRequest request,
        ToolContext toolContext) {

    String tenantId = (String) toolContext.getContext().get("tenantId");
    if (tenantId == null || tenantId.isBlank()) {
        throw new IllegalStateException("Missing tenant context");
    }

    return catalogService.search(tenantId, request, 5);
}
```

The application retrieves `tenantId` from the authenticated principal and passes it via `.toolContext(...)`. The model produces only `request`. Never add `tenantId`, role, or userId to the DTO for the model to fill in. Even when context comes from the application, the service must still enforce resource access permissions by user and tenant.

Never put access tokens, passwords, or secrets into the DTO or context. Pass only the minimal data required to perform the operation.

## 10. Validating Data After Deserialization

JSON Schema helps the model generate arguments in the expected structure, yet incoming data must still be treated as untrusted. Various issues can arise:

- Properties are missing or `null`.
- Strings are blank, too long, or in the wrong format.
- Numbers are negative, out of bounds, or form an invalid range.
- An enum is valid in type but disallowed in the current business context.
- Lists are too large or nested objects exceed limits.
- Arguments reference resources the user is not authorized to access.

Simple invariants can be enforced in a record's compact constructor. For DTO classes, use an explicit validator or Jakarta Bean Validation if configured in the application. Do not assume that merely annotating a DTO with `@Valid`, `@NotNull`, or `@Size` automatically triggers validation across every tool invocation path; wire the validator into the execution flow and test it.

A validator can enforce cross-field conditions:

```java
public void validate(ProductSearchRequest request) {
    if (request == null) {
        throw new IllegalArgumentException("Missing search criteria");
    }

    if (request.minPrice() != null && request.maxPrice() != null
            && request.minPrice().compareTo(request.maxPrice()) > 0) {
        throw new IllegalArgumentException("Invalid price range");
    }
}
```

Conditions that depend on persisted data state, tenant, or user permissions must be checked inside the business service where full trusted context is available.

## 11. Designing Stable Schemas When Contracts Evolve

A DTO is a contract between the model and the application. When changing it, think about compatibility:

- Adding an optional property usually has less impact than adding a required property.
- Renaming a property can break older models or stored tool calls.
- Changing a `String` to an enum or number can break deserialization of older JSON payloads.
- Removing an enum value can invalidate requests generated from conversation history.
- Changing a property's meaning without renaming it can still cause incorrect behavior.

When making breaking changes, consider introducing a new tool version with a new name or contract during a transition period. Keep descriptions and schemas aligned with actual service behavior. Do not keep an obsolete field around after it loses business meaning just to avoid edits.

## 12. Common Mistakes When Using Records or DTOs

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| JSON cannot be converted into record | Mapper or library version does not support the structure used | Check Jackson configuration and test deserialization with the application's actual mapper |
| Schema lacks expected properties | Generator cannot read metadata or getters/record components | Inspect the real schema, configure supported modules/annotations |
| Optional field is always required | Generator or provider requiredness rules | Inspect `required` in the schema and adjust the contract/schema configuration |
| Model sends `null` instead of omitting property | Provider/model represents optional fields that way | Establish a null/missing convention and handle it explicitly |
| Enum is not accepted | Generated value is outside the enum set or provider restricts schema | Describe valid values, inspect the schema, and reject invalid values |
| Nested object is hard to generate | Schema is too deep or overly complex | Flatten fields that do not need grouping or reduce nesting depth |
| DTO exposes internal fields | Reused an entity or overly broad shared DTO | Create a dedicated input DTO containing only the properties needed for the tool |
| Validation does not run | DTO has annotations only, without a validator wired into the callback | Invoke the validator explicitly in the adapter/service and add tests |

## 13. Testing the Input Contract

Test across three independent layers.

**Data type tests:** instantiate the record/DTO from sample JSON, verify properties map properly, enums convert cleanly, and missing/`null` values behave as expected.

**Validation tests:** test blank keywords, oversized strings, negative prices, min greater than max, invalid enums, and incomplete nested objects. Verify the service is never called when input is rejected.

**Tool schema tests:** build `ToolCallback` from the `@Tool` method, check that the schema contains the right properties, types, descriptions, enums, and required list. Confirm trusted fields like `tenantId` do not appear in the schema sent to the model.

**Integration tests:** simulate tool calls with both valid and invalid JSON; confirm the callback deserializes the DTO accurately, forwards application context, and returns appropriate results or errors. You do not need to call a live provider for every test case; use mocked model responses to control scenarios precisely.

## 14. Key Takeaways

- A record or DTO serves as the structured input contract for tool calls. The model generates a JSON object; Spring AI converts it into the Java type for the method to execute.
- Use records for concise, immutable contracts; use DTO classes when setters, constructors, or JavaBean compatibility are needed.
- Choose meaningful property types: enums for finite value sets, `BigDecimal` for money, temporal types for dates/times, and wrappers for fields that may be absent.
- Distinguish required, optional, null, and default values. Inspect the actual JSON Schema sent to the provider.
- Nested objects are helpful when fields belong to one concept; keep nesting shallow so schemas are easy to generate and test.
- Schemas do not replace validation, authorization, or business rules. Arguments from the model are always untrusted data.
- Tenant, principal, and permissions must come from the application via trusted context; never ask the model to generate them.

When designing a DTO for a tool, start from the business operation and include only the fields necessary to request that operation. Next, determine types, descriptions, required/optional status, validation rules, and trusted context; finally, inspect the generated schema and deserialization behavior before letting the callback invoke the service.
