# Lists, Nested Objects, and Generics by Support Level

A tool's input is not always just a few independent strings or numbers. A business request may include a list of statuses, a date range, nested filters, or a structured set of attributes. In Java, such data is commonly represented using `List<T>`, `Set<T>`, `Map<K,V>`, arrays, records, and DTOs.

When Spring AI exposes a tool to a model, these Java types must be represented in a structured schema so the model knows which fields are arrays, what type the array elements have, what properties nested objects contain, and how generic types resolve. Schema generation capability depends on the declared types, the conversion mechanism, and the Spring AI version alongside the model provider. Therefore, design clear data types and inspect the actual outgoing schema.

This lesson covers lists, nested objects, and generics; how to choose Java structures that keep schemas understandable; limitations caused by type erasure and dynamic types; and how to validate data at execution time.

## From Java Types to JSON Schema Structures

The model does not receive a Java object directly. The application sends a tool definition with an input schema, typically based on JSON Schema. Common mappings include:

| Common Java Type | Corresponding JSON Shape | What Schema Usually Describes |
|---|---|---|
| `String` | String | `type: string` |
| `Integer`, `Long`, `BigDecimal` | Number | `type: integer` or `type: number` depending on type and generator |
| `Boolean` | Boolean | `type: boolean` |
| `List<T>`, `Collection<T>`, array | Array | `type: array` and `items` describing each element's type |
| `Set<T>` | Array with set semantics on the Java side | `type: array`; uniqueness constraints may need separate representation or checks |
| `Map<String, T>` | Object with dynamic keys | `type: object` and rules for `additionalProperties` |
| DTO or record | Object | `type: object`, `properties`, `required`, and possibly `additionalProperties` |
| DTO containing DTOs or collections | Nested objects, nested arrays | Sub-schemas nested within property definitions or `items` |

The table above describes data shapes conceptually. Exact field names, `required`, `nullable`, `additionalProperties`, formats, and specific constraints depend on the schema generator and its configuration. Do not assume that every Java validation annotation automatically becomes a schema constraint.

For example, if a tool accepts a list of status codes, the model needs to see that `statuses` is an array of strings rather than a single comma-separated string. If each element is a filter with `name` and `values`, the schema must describe the array element as an object with those two properties.

## Declaring Lists and Arrays

### Lists of Simple Values

For lists of values, declare the element type explicitly:

```java
@Tool(
    name = "findOrdersByStatus",
    description = "Find orders matching one or more business statuses. "
            + "Use when the user wants to filter an order list; does not modify order status."
)
public List<OrderSummary> findOrdersByStatus(
        @ToolParam(description = "List of statuses to search, e.g. CONFIRMED or SHIPPED")
        List<OrderStatus> statuses) {

    if (statuses == null || statuses.isEmpty()) {
        throw new IllegalArgumentException("At least one status is required");
    }
    return orderQueryService.findByStatuses(statuses);
}
```

`List<OrderStatus>` expresses intent more clearly than `List<String>` when the status set is finite and backed by an enum. When using an enum, verify that the generated schema lists the exact values accepted by the provider. Java enum names and serialization rules can affect JSON values.

If you use `List<String>`, the parameter description should state the expected format and valid value set. The application still needs to validate each element; a string schema does not automatically restrict strings to valid business values.

### Arrays and Collections

Java arrays such as `String[]` also map to a JSON array shape. `List<T>` is usually more convenient for business logic because it provides a rich collection API and conveys the element type via generics. `Collection<T>` can fit when the method does not need `List`-specific behavior.

`Set<T>` conveys uniqueness semantics in Java. However, do not assume the generated schema always includes `uniqueItems: true` or that the model will never emit duplicate items. Deduplicate or reject duplicates inside the application if uniqueness matters.

For any collection, determine:

- Must the collection contain at least one element?
- Is there a maximum element count?
- Are null or duplicate elements permitted?
- Is element order significant?
- If the list is empty, does business logic treat it as "no filter", "no results", or invalid input?

Quantity limits and uniqueness must be checked at runtime. Never let a request generate an unbounded list that spikes query cost or memory usage.

## Nested Objects with DTOs and Records

When a group of fields always travels together, group them into a DTO or record instead of creating a long list of flat parameters. Java types express relationships between fields and help the schema describe nested objects.

Example of a product filter with categories, a price range, and attributes:

```java
public record PriceRange(
        BigDecimal min,
        BigDecimal max) {
}

public record AttributeFilter(
        String name,
        List<String> values) {
}

public record ProductSearchCriteria(
        List<String> categories,
        PriceRange priceRange,
        List<AttributeFilter> attributes) {
}
```

The tool method accepts a single criteria object:

```java
@Tool(
    name = "searchProducts",
    description = "Search active products by categories, price range, "
            + "and attributes. Use when the user wants to filter or compare products."
)
public List<ProductSummary> searchProducts(
        @ToolParam(description = "Product search criteria object")
        ProductSearchCriteria criteria) {

    validateSearchCriteria(criteria);
    return productService.search(criteria);
}
```

Here, `ProductSearchCriteria` is an object; `categories` is an array of strings; `priceRange` is a nested object; `attributes` is an array of `AttributeFilter` objects; and each `values` is an array of strings. A strongly typed structure helps the model understand data relationships much better than an arbitrary JSON field.

An illustrative schema for `ProductSearchCriteria` might look like the following. This is a conceptual example for reading the structure; inspect the actual schema generated by Spring AI in your project:

```json
{
  "type": "object",
  "properties": {
    "categories": {
      "type": "array",
      "items": { "type": "string" }
    },
    "priceRange": {
      "type": "object",
      "properties": {
        "min": { "type": "number" },
        "max": { "type": "number" }
      }
    },
    "attributes": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "name": { "type": "string" },
          "values": {
            "type": "array",
            "items": { "type": "string" }
          }
        }
      }
    }
  }
}
```

The schema above does not yet show requiredness, nullability, element bounds, or business constraints. Those details depend on your schema generation configuration and application validation.

### When Should You Use a DTO or Record?

Prefer a DTO or record when:

- Multiple fields form a named business concept, such as `DateRange`, `AddressFilter`, or `ProductSearchCriteria`.
- A nested object needs to be reused across multiple tools.
- You want to bound valid properties via an explicit structure.
- You want clean validation, unit testing, and documentation for the input contract.

Records fit concise, immutable input data. DTO classes fit when custom constructors, setters, inheritance, or special binding behavior are needed. Whichever you choose, ensure Jackson or your active converter can instantiate it from JSON arguments under your project configuration.

Do not nest objects too deeply. Deeply nested hierarchies lengthen the schema, make argument generation harder for the model, and make inspection harder for developers. If part of the data can be queried separately, consider splitting it into another tool or using a flatter DTO.

## Lists of Objects and Multi-Level Nested Objects

An array can hold objects instead of primitive types. For example, a report request might contain multiple filter conditions:

```java
public record OrderFilter(
        String field,
        String operator,
        String value) {
}

public record OrderReportRequest(
        List<OrderFilter> filters,
        List<String> groupBy,
        Integer limit) {
}
```

In JSON, `filters` looks like:

```json
{
  "filters": [
    { "field": "status", "operator": "EQ", "value": "SHIPPED" },
    { "field": "region", "operator": "IN", "value": "NORTH" }
  ],
  "groupBy": ["region", "status"],
  "limit": 100
}
```

This example illustrates an array of objects and an array of strings. However, a free-form `field`, `operator`, `value` structure can easily turn into a generic query language. If you use this pattern, the application must map `field` and `operator` through an allowlist, validate value types per field, and cap the number of conditions. Never pass model-generated content directly into SQL, query expressions, or column names.

When the set of fields and operators is finite, use enums or dedicated DTOs so the schema describes valid options clearly. For a fixed report, explicitly named parameters are usually safer and easier to understand than an overly generic dynamic filter.

## Maps and Dynamic Keys

`Map<String, T>` fits when the number of properties varies and all values share the same type. For example, `Map<String, List<String>>` can represent grouped labels:

```java
@Tool(
    name = "searchByLabels",
    description = "Search documents by label groups; each key is a group name "
            + "and each value is a list of labels to match."
)
public List<DocumentSummary> searchByLabels(
        @ToolParam(description = "Map of group names to label lists")
        Map<String, List<String>> labelsByGroup) {

    validateLabels(labelsByGroup);
    return documentService.search(labelsByGroup);
}
```

The corresponding JSON might look like:

```json
{
  "labelsByGroup": {
    "department": ["engineering", "platform"],
    "visibility": ["internal"]
  }
}
```

With maps, key names are data-driven, so schemas usually cannot enumerate individual properties upfront. `additionalProperties` can describe the value type for dynamic keys if the schema generator emits that constraint. However, a map does not restrict key names to a business vocabulary on its own.

Choose a map only when keys are genuinely dynamic data. When fields have fixed names such as `minPrice`, `maxPrice`, and `currency`, an explicit DTO helps the model understand the contract better and makes application-side validation easier.

Avoid `Map<String, Object>` for tool inputs whenever possible. `Object` permits arbitrary value shapes, weakens schema specificity, and increases validation/conversion work at runtime. If you must use it, define an explicit set of permitted structures and validate recursively before processing.

## Generic Types and Java Type Erasure

Generics declare element or value types, such as `List<OrderFilter>` and `Map<String, List<String>>`. Generic type information in Java method signatures can usually be read through reflection metadata, even though Java uses type erasure for many runtime operations. This means `List<OrderFilter>` still preserves parameter type info in its generic signature, whereas a raw `List` or an unresolved type variable does not reveal the concrete element type.

Compare:

```java
// Explicit element type
List<OrderFilter> filters;

// Raw type: element type is unspecified
List filters;

// Unbound type variable at a generic signature
<T> List<T> convertFilters(...);
```

During schema generation, concrete types tell the generator whether `items` is a string, number, enum, or object. With raw types, broad wildcards, or unresolved type variables, the schema may lose specificity or become overly generic. The generic resolution behavior of Spring AI/Jackson and your specific version determines how much type information is preserved.

### Generic Wrappers

A generic DTO like `PageRequest<T>` can be reused across many data types in application code. However, a tool's schema needs a concrete type so the model knows the structure of `T`.

```java
public record PageRequest<T>(
        T filter,
        Integer page,
        Integer size) {
}

public record ProductFilter(String category, BigDecimal maxPrice) {
}
```

If the tool signature declares a parameterized type like `PageRequest<ProductFilter>`, the generic signature can supply `ProductFilter` during introspection. But if the signature uses raw `PageRequest`, `PageRequest<?>`, or an unresolved type variable, the schema might fail to describe `filter` as intended.

In contracts sent to the model, prefer a concrete type or a dedicated DTO such as `ProductPageRequest` whenever generic schema resolution is unstable. Code reuse in Java should not make the tool contract ambiguous.

### Types Requiring Careful Consideration

| Declared Type | Risk to Schema or Conversion | Mitigation |
|---|---|---|
| Raw `List` or `Map` | No concrete element/value type. | Declare concrete generics like `List<OrderFilter>`. |
| `List<?>` | Element description is too broad. | Use a DTO or concrete element type. |
| `List<T>` in a generic method | `T` may be unresolved when the framework introspects the method. | Use concrete types for tool methods or callbacks. |
| `Map<String, Object>` | Values can take many different JSON shapes. | Use a DTO, a supported sealed model, or allowlist-based structural checks. |
| `Optional<T>` | Schema representation and converter behavior may vary by version. | Use `required`/nullable per the supported API and inspect the real schema. |
| Polymorphic types with multiple subtypes | Schema may not express all subtypes in a way the provider supports. | Use an enum discriminator or separate DTOs, then verify the schema with the provider. |

In particular, never assume a valid Java type is automatically accepted by every model provider. A syntactically valid JSON Schema may still use constructs that a provider restricts or interprets differently.

## Distinguishing Required, Optional, and Nullable in Nested Structures

For objects and collections, distinguish property presence from the value inside:

- **Required:** the property must appear in the object.
- **Optional:** the property may be absent.
- **Nullable:** the property may appear with value `null` if the schema and converter support that representation.
- **Empty collection:** the property appears as `[]`; this is neither `null` nor identical to a missing property.

For example, the four cases below do not necessarily mean the same thing:

```json
{}
```

```json
{ "categories": null }
```

```json
{ "categories": [] }
```

```json
{ "categories": ["books", "office"] }
```

The application must define clearly which cases are accepted. For a filter list, `[]` might mean apply no filter; for a required status list, `[]` might be invalid input. Do not let different services interpret these differently.

In nested DTOs, this rule applies at every level. A `priceRange` object might be missing, `null`, or present with incomplete `min` and `max` fields. If business logic requires both bounds, validate both values and their ordering inside the application.

## Validation Must Follow the Data Structure

The schema describes the data shape to the model; application validation protects the system. Validate nested structures recursively rather than checking only the top-level object.

For `ProductSearchCriteria`, verify:

- `criteria` is non-null.
- `categories` stays within element count limits, each category name is valid, and duplicates are rejected if business rules forbid them.
- `priceRange.min` and `priceRange.max` are non-negative; if both are present, `min` does not exceed `max`.
- `attributes` stays within count limits; each element's `name` is in an allowlist and `values` has a reasonable count and length.
- Unsupported fields or structures are rejected if the converter permits extra properties.

You can use Jakarta Bean Validation (`@Valid`, `@NotNull`, `@Size`, `@DecimalMin`, and custom constraints) to structure validation. However, do not assume validation annotations automatically convert into JSON Schema constraints or execute automatically on every tool invocation path. Invoke the validator explicitly at the execution boundary or verify your version's built-in integration.

A simple example:

```java
public record PriceRange(
        @DecimalMin("0.0") BigDecimal min,
        @DecimalMin("0.0") BigDecimal max) {
}

public record ProductSearchCriteria(
        @Size(max = 20) List<String> categories,
        @Valid PriceRange priceRange,
        @Size(max = 30) List<@Valid AttributeFilter> attributes) {
}
```

These annotations express only part of the constraints. For example, `@DecimalMin` alone does not guarantee `min <= max`; you need a class-level constraint or an explicit business check. Also verify that the validator is actually invoked when the tool method runs.

## Keeping Schemas Small and Understandable

A large schema with many object levels, long lists, dynamic maps, and numerous optional branches increases the difficulty of generating valid arguments. Keep the contract focused on a single business goal.

Ways to simplify:

1. Limit nesting depth and the number of properties per object.
2. Use enums for finite choice sets instead of free-form strings.
3. Use dedicated DTOs per use case instead of a catch-all DTO with dozens of optional fields.
4. Limit `Map<String, Object>` and collections without concrete generics.
5. Enforce limits on element counts, string lengths, and payload size.
6. Split search, detail lookup, and update operations into focused tools when their rules differ.

Never include internal fields like `tenantId`, `userId`, permissions, tokens, or credentials in the schema for the model to fill in. Those values must come from trusted application-provided context and be checked at execution time.

## Inspecting the Actual Generated Schema

Never inspect a Java class alone and conclude the schema is right. After registering the tool, inspect the `ToolDefinition` or input schema generated by your project's Spring AI version. How you inspect or observe it can vary by API; you can use controlled debug logging, unit tests against tool definitions, or inspect requests sent to the model provider in a test environment.

For every complex parameter, check the following:

- Do arrays have `items` with the right element type?
- Do arrays of objects define schemas for each element's properties?
- Do nested DTOs include all expected `properties` and data types?
- Are generic types resolved to concrete types rather than turning into overly broad objects?
- Do `required`, nullable, and default values match the intended contract?
- Do enums contain the exact values accepted by the application?
- Do maps permit arbitrary keys outside the business domain?
- Does the schema comply with the limits of your target model provider?

If the schema is wrong or too permissive, fix the Java types, annotations, or schema generator configuration and re-verify. Do not rely on prompt tweaks to paper over a schema that misrepresents the execution contract.

## Testing Complex Structures

A comprehensive test suite should cover both JSON conversion and business rules:

| Case | Sample Input | Expected Verification |
|---|---|---|
| Valid list | `categories: ["books", "office"]` | Deserializes into proper element types and queries with the filter. |
| Empty list | `categories: []` | Application applies the defined rule for empty collections. |
| Wrong element type | `categories: ["books", 10]` | Conversion or validation rejects the input. |
| Valid nested object | `priceRange: {"min": 100, "max": 500}` | Nested DTO constructs cleanly and range rules apply. |
| Incomplete nested object | `priceRange: {"min": 100}` | Application handles according to nested object's requiredness rules. |
| Array of objects | `attributes: [{"name":"color","values":["blue"]}]` | Each element converts into a properly typed `AttributeFilter`. |
| Concrete generic | `List<OrderFilter>` | Schema and converter preserve `OrderFilter` type. |
| Ambiguous generic | Raw `List` or `Map<String,Object>` | Overly broad schema is caught and strict runtime checks are applied. |
| Oversized payload | Thousands of elements or huge strings | Application rejects or caps before querying. |
| Null or missing field | `priceRange: null` or omitted property | Both cases follow the defined contract. |

Write unit tests for validation and mapping, integration tests for the tool callback/converter, and schema compatibility checks against the model provider. Whenever upgrading Spring AI or switching providers, re-run the schema suite because complex type support may change.

## Hands-On Exercise

Build a product search tool with nested filters:

1. Create `ProductSearchCriteria` containing a list of categories, a `PriceRange`, and a list of `AttributeFilter`.
2. Use `List<String>`, `List<AttributeFilter>`, and nested records to model the structure.
3. Add a variant using `Map<String, List<String>>`; compare its schema and control guarantees against the DTO approach.
4. Try raw `List`, `List<?>`, and a generic wrapper with an unresolved type variable; observe the differences in the generated schemas.
5. Define the semantics of an empty list, null object, missing field, and null-valued field.
6. Add validation for element counts, price ranges, attribute names, and string lengths.
7. Inspect the actual schema and run tests for valid inputs, wrong types, missing fields, and out-of-bounds payloads.

You are done when you can explain the schema of each array and nested object, point out which generic types resolve cleanly, and prove that the application rejects bad inputs before invoking the business service.

## Checklist

- [ ] Every collection declares a concrete element type.
- [ ] Every nested object uses a DTO or record with meaningful properties.
- [ ] Maps are used only when keys are genuinely dynamic; `Object`-valued maps are avoided when a clearer structure exists.
- [ ] Raw types, broad wildcards, and unresolved type variables are avoided in tool contracts whenever possible.
- [ ] Required, optional, nullable, and empty collections are clearly distinguished.
- [ ] `items`, `properties`, `required`, enums, and `additionalProperties` are verified in the actual schema.
- [ ] Validation applies recursively to nested objects, collections, and elements.
- [ ] Element counts, nesting depth, string lengths, and payload size are bounded.
- [ ] Identity, tenant, and permission info come from trusted sources rather than being filled in by the model.
- [ ] Schema and behavior are tested against the target Spring AI version and model provider.

Lists, nested objects, and generics allow the model to send inputs closely aligned with your application's business structures. Integration quality depends on Java types clearly expressing the contract, schemas generating accurately, and the application validating all incoming data before execution.
