# Primitives, Strings, Enums, and Structured Fields

An input schema is the contract describing the data a model is permitted to send when requesting that the application execute a tool. In Spring AI, this schema is typically inferred from the signature of a method annotated with `@Tool` or from the input type of a `ToolCallback`.

Java types directly influence the shape of the JSON Schema: strings become `string`, whole numbers become `integer`, floating-point or decimal numbers become `number`, true/false values become `boolean`, enums become strings with an allowed value set, and records or POJOs become objects with nested properties.

Good schema design helps the model produce clear arguments and makes data checks easier for the application. However, the schema only describes the shape of the data. The backend must still validate values, verify permissions, and enforce business rules before execution.

## 1. Where Is the Input Schema Used in Tool Calling?

When an application provides a tool to the model, it sends a tool definition containing the name, description, and input schema. The model reads that definition to decide whether to invoke the tool and what arguments to generate.

For example, a `lookupInventory` tool needs a SKU and a warehouse:

~~~java
@Component
class InventoryTools {

    private final InventoryService inventoryService;

    InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(
        name = "lookupInventory",
        description = "Look up stock quantity for a SKU at a warehouse."
    )
    public StockView lookupInventory(
            @ToolParam(description = "SKU code to look up") String sku,
            @ToolParam(description = "Warehouse to look up") String warehouse) {
        return inventoryService.lookup(sku, warehouse);
    }
}
~~~

From the method signature, Spring AI can generate an input schema telling the model that:

- `sku` is a string.
- `warehouse` is a string.
- Both fields are arguments to the tool.

When the model wants to run a lookup, it can produce a call conceptually shaped like:

~~~json
{
  "sku": "A-100",
  "warehouse": "HANOI"
}
~~~

The application receives the tool call, resolves the matching callback, converts the arguments into Java types, and executes the method. The tool result is then placed back into the conversation so the model can continue responding.

Keep three responsibilities distinct:

1. **Schema description:** tells the model what data to supply and in what format.
2. **Data conversion:** maps JSON arguments into the Java types expected by the method.
3. **Validation and execution:** the application checks data, permissions, and business state before calling the service.

The schema assists with the first step and part of the conversion step. It does not replace validation in the third step.

## 2. Mapping Java Types to JSON Schema

Common data types are represented in JSON Schema as follows:

| Java Type | Common JSON Schema Type | JSON Example |
|---|---|---|
| `String`, `char`, `Character` | `string` | `"A-100"` |
| `int`, `Integer`, `long`, `Long` | `integer` | `20` |
| `float`, `Float`, `double`, `Double`, `BigDecimal` | `number` | `12.5` |
| `boolean`, `Boolean` | `boolean` | `true` |
| `enum` | `string` with an `enum` list | `"HANOI"` |
| `record` or POJO | `object` with properties | `{"sku":"A-100"}` |
| `List<T>` or array | `array` with element schema | `["A-100","B-200"]` |

This is a conceptual mapping. The actual schema may contain extra descriptions, constraints, required fields, and structures depending on your Spring AI, Jackson, and provider versions.

### 2.1. Integer Types

Use `int` or `Integer` for quantities, counts, page numbers, or discrete counters. Use `long` or `Long` when values may exceed the range of `int`.

Example:

~~~java
@Tool(
    name = "findLowStock",
    description = "Find products whose stock quantity is below a threshold."
)
public List<StockView> findLowStock(
        @ToolParam(description = "Stock quantity threshold, a non-negative integer")
        int threshold) {

    if (threshold < 0) {
        throw new IllegalArgumentException("Threshold must be non-negative");
    }

    return inventoryService.findBelow(threshold);
}
~~~

The input schema has a `threshold` property of type `integer`. The model should send a JSON number such as `5` rather than the string `"5"`.

Key considerations:

- Product quantities are usually integers; avoid `double` when there is no fractional part.
- Validate negative values, out-of-bounds values, and business rules on the backend.
- If incoming values could exceed the Java type's range, pick an appropriate type and validate before conversion.
- Do not rely on schema descriptions to guarantee the model will not send out-of-range numbers.

### 2.2. Floating-Point and Decimal Types

Use `BigDecimal` for monetary amounts or quantities requiring decimal precision. `float` and `double` fit certain measurements, statistics, or scientific calculations, though binary representation can introduce rounding errors.

Example:

~~~java
@Tool(
    name = "findProductsByPrice",
    description = "Find products within a price range."
)
public List<ProductView> findProductsByPrice(
        @ToolParam(description = "Minimum price, in VND")
        BigDecimal minimumPrice,
        @ToolParam(description = "Maximum price, in VND")
        BigDecimal maximumPrice) {

    if (minimumPrice.signum() < 0
            || maximumPrice.compareTo(minimumPrice) < 0) {
        throw new IllegalArgumentException("Invalid price range");
    }

    return productService.findByPriceRange(minimumPrice, maximumPrice);
}
~~~

The schema represents both arguments as `number`. The application should establish consistent currency units and rounding rules. Never leave the model guessing the unit when you can specify it in `description` or use a dedicated currency field.

### 2.3. Boolean Types

Use `boolean` or `Boolean` for binary choices, such as whether to include out-of-stock items.

~~~java
@Tool(
    name = "searchInventory",
    description = "Search inventory by SKU and optionally include out-of-stock items."
)
public List<StockView> searchInventory(
        @ToolParam(description = "SKU code to search") String sku,
        @ToolParam(description = "Whether to include out-of-stock products")
        boolean includeZeroStock) {

    return inventoryService.search(sku, includeZeroStock);
}
~~~

The JSON argument must be `true` or `false`, not the string `"true"` or `"false"`.

Do not use booleans when the domain has more than two states. For instance, order status should be an enum such as `PENDING`, `CONFIRMED`, `CANCELLED`. Two booleans like `isApproved` and `isRejected` can also create contradictory states when both are true.

## 3. Strings and Input Rules

`String` is the most common type in input schemas: SKUs, customer codes, order IDs, search keywords, warehouse names, or notes.

Example:

~~~java
@Tool(
    name = "findCustomer",
    description = "Look up a customer by customer code."
)
public CustomerView findCustomer(
        @ToolParam(description = "Customer code, e.g. CUS-10025")
        String customerCode) {

    if (customerCode == null || customerCode.isBlank()) {
        throw new IllegalArgumentException("Customer code must not be blank");
    }

    return customerService.findByCode(customerCode.trim());
}
~~~

The schema may simply represent `customerCode` as `string`. Rules such as non-emptiness, maximum length, code format, or allowed character sets must be both described and validated.

Guidelines for designing string fields:

- Name fields after business semantics, such as `customerCode` instead of `value`.
- Describe formats with concrete examples such as `CUS-10025` or `SKU-AB12`.
- Distinguish identifiers from display names. Codes are generally more stable and reliable for lookups.
- Bound length and reject invalid characters on the backend.
- Normalize whitespace or casing according to system rules.
- Never use a single free-form string to receive structured data such as multiple codes, multiple statuses, or multiple attributes.

If a tool accepts free-form text, treat it as untrusted data. Never execute SQL, shell commands, expressions, or URLs just because they appear inside a string sent by the model.

## 4. Enums: Restricting Values with a Choice Set

An enum works well when a field accepts only a finite set of values defined in source code. For example, warehouses can be represented by an enum:

~~~java
public enum WarehouseCode {
    HANOI,
    HO_CHI_MINH,
    DA_NANG
}
~~~

Use the enum in the tool signature:

~~~java
@Tool(
    name = "lookupInventory",
    description = "Look up inventory by SKU and warehouse code."
)
public StockView lookupInventory(
        @ToolParam(description = "SKU code to look up") String sku,
        @ToolParam(description = "Warehouse code: HANOI, HO_CHI_MINH, or DA_NANG")
        WarehouseCode warehouse) {

    return inventoryService.lookup(sku, warehouse);
}
~~~

The corresponding schema conceptually looks like:

~~~json
{
  "type": "string",
  "enum": [
    "HANOI",
    "HO_CHI_MINH",
    "DA_NANG"
  ],
  "description": "Warehouse code to look up"
}
~~~

With an explicit list of allowed values, the model can pick a valid enum value instead of inventing an arbitrary warehouse name. When converted to Java, the value must match the enum deserialization rules configured in the application.

### 4.1. Choosing Stable Enum Values

Enum values are part of the contract between the application and the model. Therefore:

- Use short, stable codes independent of UI display language.
- Do not arbitrarily rename enum constants after publishing the schema.
- Clearly describe the meaning of each option in the tool description or field description.
- Handle cases where the model sends an unlisted value or mismatched casing.
- If user-facing labels differ from internal codes, map between them in the application layer.

For instance, the UI might display "Hồ Chí Minh", while the API code is `HO_CHI_MINH`. Avoid using accented UI labels as enum values when the system already uses stable codes.

### 4.2. When Should You Avoid Enums?

Do not use enums for data that changes frequently or has high cardinality, such as customer lists, product SKUs, or warehouse codes added dynamically by administrators. Those values should be validated by a service or repository.

If valid choices vary by tenant or user permissions, a static schema might not accurately reflect currently permitted options. You can filter tool lists or construct schemas per allowed context, yet the backend must still verify authorization at execution time.

## 5. Structured Fields: Nested Objects and Records

When a tool requires multiple related attributes, group them into a structured data type instead of creating a long parameter list.

For example, an inventory filter might combine a quantity range and an out-of-stock toggle:

~~~java
public record QuantityRange(
    Integer minimum,
    Integer maximum
) {}

public record InventoryFilter(
    QuantityRange quantity,
    Boolean includeZeroStock
) {}
~~~

Then declare the tool receiving the filter:

~~~java
@Tool(
    name = "searchInventory",
    description = "Search products by SKU, warehouse, and inventory filter."
)
public List<StockView> searchInventory(
        @ToolParam(description = "SKU code or SKU prefix")
        String sku,
        @ToolParam(description = "Warehouse code to search")
        WarehouseCode warehouse,
        @ToolParam(
            description = "Inventory filter criteria, optional",
            required = false
        )
        InventoryFilter filter,
        ToolContext toolContext) {

    String tenantId = (String) toolContext.getContext().get("tenantId");
    if (tenantId == null || tenantId.isBlank()) {
        throw new AccessDeniedException("Missing authenticated tenant");
    }

    validateFilter(filter);
    return inventoryService.search(tenantId, sku, warehouse, filter);
}

void validateFilter(InventoryFilter filter) {
    if (filter == null || filter.quantity() == null) {
        return;
    }

    Integer min = filter.quantity().minimum();
    Integer max = filter.quantity().maximum();

    if (min != null && min < 0) {
        throw new IllegalArgumentException("Minimum quantity must be non-negative");
    }
    if (max != null && max < 0) {
        throw new IllegalArgumentException("Maximum quantity must be non-negative");
    }
    if (min != null && max != null && min > max) {
        throw new IllegalArgumentException("Invalid quantity range");
    }
}
~~~

In this example:

- `sku` is a string.
- `warehouse` is an enum.
- `filter` is an object.
- `filter.quantity` is a nested object.
- `minimum` and `maximum` are integers.
- `includeZeroStock` is a boolean.
- `ToolContext` carries the server-supplied tenant ID and is not a field for the model to fill in.

A conceptual schema for this tool:

~~~json
{
  "type": "object",
  "properties": {
    "sku": {
      "type": "string",
      "description": "SKU code or SKU prefix"
    },
    "warehouse": {
      "type": "string",
      "enum": ["HANOI", "HO_CHI_MINH", "DA_NANG"]
    },
    "filter": {
      "type": "object",
      "properties": {
        "quantity": {
          "type": "object",
          "properties": {
            "minimum": { "type": "integer" },
            "maximum": { "type": "integer" }
          }
        },
        "includeZeroStock": {
          "type": "boolean"
        }
      }
    }
  },
  "required": ["sku", "warehouse"]
}
~~~

This illustrates the schema shape. The exact required list, nullable representation, and nested property descriptions depend on the schema generator and framework version. Inspect the actual tool definition sent to the provider rather than assuming the schema matches the illustration verbatim.

### 5.1. Objects Are Better Than Free-Form JSON Strings

Avoid accepting a raw string like `"{\"minimum\":5,\"maximum\":20}"` and parsing it manually inside the tool when you can declare a `QuantityRange` record directly. Structured types help because:

- The model clearly sees the name and type of every field.
- The application receives a structured Java object.
- Individual fields and cross-field relationships can be validated cleanly.
- Unit tests can easily cover valid and invalid cases.
- Errors from malformed nested JSON or misspelled property names are reduced.

Use a raw JSON string only when the tool genuinely must accept a dynamic JSON document without a fixed structure and the application has its own dedicated parser and validation rules.

### 5.2. Lists and Arrays

When a field accepts multiple values of the same type, use `List<T>` or an array. For instance, a tool can accept a list of SKUs:

~~~java
@Tool(
    name = "lookupManyInventory",
    description = "Look up inventory for a list of SKU codes."
)
public List<StockView> lookupManyInventory(
        @ToolParam(description = "List of SKU codes to look up")
        List<String> skus) {

    if (skus == null || skus.isEmpty() || skus.size() > 50) {
        throw new IllegalArgumentException("SKU list must contain 1 to 50 items");
    }

    return inventoryService.lookupMany(skus);
}
~~~

The schema for `skus` has type `array` with elements of type `string`. The application must bound the element count, validate each code, deduplicate if business logic requires it, and control response size.

If the elements are records, the array schema embeds the object schema for each element. Use deep nesting only when the domain truly demands it; overly complex schemas make it harder for models to form arguments and harder to maintain.

## 6. Required, Optional, and Nullable

These three concepts are related but not identical:

- **Required:** the property must appear in the JSON.
- **Optional:** the property may be omitted from the JSON.
- **Nullable:** the property is present, and its value may be `null` if the schema permits.

For example, the following two JSON payloads differ:

~~~json
{
  "sku": "A-100",
  "warehouse": "HANOI"
}
~~~

~~~json
{
  "sku": "A-100",
  "warehouse": "HANOI",
  "filter": null
}
~~~

In the first JSON, `filter` is omitted. In the second JSON, `filter` is present with a value of `null`. Do not assume `required = false` means the schema permits `null`.

### 6.1. Using @ToolParam to Describe Optional Parameters

For method parameters, you can explicitly declare a parameter as optional:

~~~java
@Tool(
    name = "searchProducts",
    description = "Search products by keyword with an optional result limit."
)
public List<ProductView> searchProducts(
        @ToolParam(description = "Search keyword")
        String keyword,
        @ToolParam(
            description = "Maximum number of results, defaulted by the application",
            required = false
        )
        Integer limit) {

    int safeLimit = limit == null ? 10 : Math.min(Math.max(limit, 1), 50);
    return productService.search(keyword, safeLimit);
}
~~~

In this example, `limit` may be absent from the arguments. The application selects a default and clamps the value to a valid range. Never depend on the model to enforce maximum limits.

For required parameters, keep `required = true` or rely on the annotation's default in your active version. For optional parameters, handle both omission and `null` if the provider/schema allows it.

### 6.2. Primitives vs. Wrappers

Java primitives such as `int` and `boolean` cannot hold `null`. Wrapper types such as `Integer` and `Boolean` can represent a missing value after conversion.

However, using a wrapper does not automatically make a field optional. Whether a property is required depends on the schema and `@ToolParam` configuration. Therefore:

- Use primitives when a value is required and always has a valid value.
- Use wrappers when you need to represent an unprovided value.
- Declare required/optional status explicitly.
- Check for `null` on the backend before use.
- Do not infer that the schema allows nullable just because a Java field uses a wrapper.

## 7. Describing Fields So the Model Picks the Right Values

Names and data types communicate shape, while descriptions help the model grasp business meaning. Every parameter should have a concise, specific description.

For example, the two fields below are both strings, yet their meanings differ sharply:

- `customerCode`: customer identifier code, e.g. `CUS-10025`.
- `customerName`: customer display name, which may not be unique.

A good description should answer:

1. What data does this field represent?
2. What format or unit is accepted?
3. Is there an example of a valid value?
4. Are there any important business conditions?

Avoid vague descriptions such as "value to find", "input info", or "parameter". Descriptions should also never contain secrets, real personal data, or internal instructions unnecessary for tool selection.

For enums, explain the choices in plain language. For numbers, state units and bounds. For objects, explain the purpose of the property group and relationships between fields.

## 8. Validating Data After Receiving Tool Arguments

Even when arguments parse into a Java object and conform to the schema, the data can still be wrong or unauthorized.

For example, `minimum = 10` and `maximum = 5` are both valid integers, yet the search range is invalid. Warehouse code `HANOI` may be a valid enum value, yet the current user may lack permission to view that warehouse.

The application must validate across multiple layers:

| Layer | What Is Checked | Example |
|---|---|---|
| Type and structure | Is it parseable and the right type? | `limit` must be an integer |
| Value | Is it within the allowed range? | `limit` from 1 to 50 |
| Cross-field consistency | Are fields mutually consistent? | `minimum <= maximum` |
| Existence | Does the resource actually exist? | SKU exists in catalog |
| Authorization | Is the user permitted to act? | Tenant can view the warehouse |
| Business state | Does current state permit the action? | Order is not cancelled |

You can use Bean Validation annotations such as `@NotBlank`, `@Min`, `@Max`, and custom validators in the business layer. Do not assume all validation annotations are automatically translated into JSON Schema constraints; inspect the generated schema. Even when a schema expresses a bound, the backend must still validate before calling services or writing data.

Trusted values such as tenant ID, user ID, and roles should come from the security context or server-created `ToolContext`. Never declare them as input fields for the model to supply.

## 9. Inspecting the Real Schema and Testing

Auto-generated schemas can vary across Spring AI versions, Jackson versions, data types, and providers. Inspect the actual definition rather than relying solely on the Java signature.

A useful test suite covers:

| Case | What to Verify |
|---|---|
| Valid string | String parses properly, code preserved accurately |
| Blank or oversized string | Backend rejects per rules |
| Valid integer | Value maps to integer type |
| Out-of-range number | Validation rejects before data access |
| Boolean | Only valid boolean values accepted |
| Valid enum | Value maps to the right enum constant |
| Unlisted enum | Service is not called |
| Nested object | Nested properties convert accurately |
| Omitted optional field | Application applies the right default |
| Null | Handled per defined nullable contract |
| Empty/oversized array | Element count and request limits enforced |
| Unauthorized access | Callback rejects before accessing resources |

Example of testing filter validation:

~~~java
@Test
void rejectsInvalidQuantityRange() {
    InventoryFilter filter = new InventoryFilter(
        new QuantityRange(20, 5),
        false
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> inventoryTools.validateFilter(filter)
    );
}
~~~

Beyond unit tests for validation, write integration tests using a mock model or deterministic tool call arguments to verify:

1. The tool definition is sent along with the prompt.
2. The input schema has the expected field names, types, and descriptions.
3. Tool arguments convert into the right Java types.
4. `ToolContext` does not appear in the model's input schema.
5. The callback invokes the service only after validation and authorization succeed.
6. The tool result is returned to the conversation with the necessary data.

If you log schemas for diagnostics, log only definitions without sensitive data, and never log API keys or user tool arguments in production.

## 10. Principles for Designing Usable and Safe Schemas

- Use primitive and wrapper types that match data semantics.
- Use `String` for codes or text; describe formats clearly.
- Use enums for small, stable, finite sets of choices.
- Use records/POJOs for related attribute groups; avoid free-form JSON strings when the structure is known.
- Use `List` or arrays when multiple items of the same type are needed, and cap collection sizes.
- Name fields using domain language and avoid vague names.
- Declare required/optional status intentionally; distinguish omitted fields from `null`.
- Never place authentication info or permissions in the schema.
- Validate types, values, cross-field rules, existence, and permissions on the backend.
- Inspect the generated schema after upgrading Spring AI or Jackson.
- Keep input schemas small and clear so the model can generate accurate arguments.

## References

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): declaring `@Tool`, `@ToolParam`, input schemas, `ToolCallback`, and tool execution.
- [Spring AI — Tool Context](https://docs.spring.io/spring-ai/reference/api/tools.html#_tool_context): passing server-side context data to tools without asking the model to supply it.
- [JSON Schema — Types](https://json-schema.org/understanding-json-schema/reference/type): `string`, `number`, `integer`, `boolean`, `object`, and `array` types.
- [JSON Schema — Enumerated values](https://json-schema.org/understanding-json-schema/reference/enum): restricting a property's values using `enum`.

The schema is the input contract between the model and the application. Design it clearly so the model can form requests easily, while keeping validation and execution decisions on the server side.
