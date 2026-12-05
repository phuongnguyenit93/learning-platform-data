# Using ParameterizedTypeReference for Generic Types

Structured output is commonly converted into DTOs so the application can process it with Java types. For simple types like `ProductDto`, you can pass `ProductDto.class` to `ChatClient.entity(...)`. However, when the result is `List<ProductDto>`, `Map<String, ProductDto>`, or a generic wrapper like `PageResult<ProductDto>`, `Class<T>` cannot fully express the inner element types.

Spring Core's `ParameterizedTypeReference<T>` preserves generic type information at runtime. Spring AI can accept this type reference via `.entity(...)` to convert model-generated content into Java structures including nested generic types. This avoids having the application receive an untyped `List` and manually cast every element.

## 1. Why Is Class Insufficient for Generic Types?

Java uses type erasure: most generic information such as `List<ProductDto>` is stripped from the runtime type after compilation. As a result, the following two expressions share the same `Class` object:

```java
import java.util.ArrayList;
import java.util.List;

List<ProductDto> products = new ArrayList<>();
Class<?> rawListType = List.class;
```

`List.class` only indicates that the target is a list. It does not state that each element must be `ProductDto`. If JSON data is mapped into a raw type, the converter lacks sufficient target type information to safely convert each element.

For a non-generic DTO, `Class<T>` remains appropriate:

```java
ProductDto product = chatClient.prompt()
        .user("Create sample product information as requested: ...")
        .call()
        .entity(ProductDto.class);
```

When the target type has generic type parameters, supply the full type via `ParameterizedTypeReference`.

## 2. How Does ParameterizedTypeReference Preserve Types?

`ParameterizedTypeReference<T>` creates a type token by declaring an anonymous subclass. The concrete generic type is stored in the subclass metadata so libraries can inspect it at runtime.

Example:

```java
import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<List<ProductDto>> productListType =
        new ParameterizedTypeReference<List<ProductDto>>() {};
```

The `{}` creates an anonymous subclass. Spring Core reads the generic type declared on that subclass and retains `List<ProductDto>` instead of just `List`.

You can use diamond syntax with Java versions that support type inference for anonymous subclasses:

```java
ParameterizedTypeReference<List<ProductDto>> productListType =
        new ParameterizedTypeReference<>() {};
```

A type reference is a description of the target type, not result data, and does not validate model-generated content on its own.

## 3. Converting Results to List<DTO>

A common scenario is asking the model to return a list of products. Declare the DTO:

```java
import java.math.BigDecimal;

record ProductDto(String sku, String name, BigDecimal price) {}
```

Create a type reference for the list and use it with `ChatClient`:

```java
import java.util.List;

import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<List<ProductDto>> productListType =
        new ParameterizedTypeReference<>() {};

List<ProductDto> products = chatClient.prompt()
        .system("Return a list of products matching the requested structure. Price must be non-negative.")
        .user("Create three sample products in the computer accessories category.")
        .call()
        .entity(productListType);
```

`entity(productListType)` requests conversion into `List<ProductDto>`. Because the converter has element type metadata, it can map each object in the list to `ProductDto`.

The result must still be validated. The model may return an empty list, missing fields, wrong values, or data inconsistent with business rules. Validate every element before saving or displaying it.

## 4. Converting Nested Generic Types

`ParameterizedTypeReference` can also describe nested types. For example, if an application wants to group products by category:

```java
import java.util.List;
import java.util.Map;

ParameterizedTypeReference<Map<String, List<ProductDto>>> groupedProductsType =
        new ParameterizedTypeReference<>() {};

Map<String, List<ProductDto>> groupedProducts = chatClient.prompt()
        .user("Group sample products by category and return structured data.")
        .call()
        .entity(groupedProductsType);
```

The target type clearly specifies:

- The map key is `String`, such as category name.
- The map value is `List<ProductDto>`.
- Each element in the list is a product DTO.

Providing the full type tells the converter the expected structure at every level. However, conversion support still depends on the output converter, data types, and provider/model being used.

## 5. Using a Generic Wrapper

Many business APIs wrap data inside an object holding metadata such as total records, current page, or processing status. You can declare a generic record:

```java
import java.util.List;

record PageResult<T>(List<T> items, int total, int page) {}
```

When you need `PageResult<ProductDto>`, pass the full wrapper type:

```java
ParameterizedTypeReference<PageResult<ProductDto>> pageType =
        new ParameterizedTypeReference<>() {};

PageResult<ProductDto> page = chatClient.prompt()
        .system("Return items, total, and page following the exact requested structure.")
        .user("Generate sample data for the first page containing three products.")
        .call()
        .entity(pageType);
```

The converter sees both the `PageResult` type and the `ProductDto` element type. After receiving the result, the application must verify that `items` is non-null, `total` is non-negative, `page` is within valid bounds, and list elements satisfy product rules.

## 6. Comparing Class and ParameterizedTypeReference

| Target Type | Appropriate Argument | Example |
| --- | --- | --- |
| Concrete DTO | `Class<T>` | `ProductDto.class` |
| List of DTOs | `ParameterizedTypeReference<T>` | `new ParameterizedTypeReference<List<ProductDto>>() {}` |
| Map with generic value | `ParameterizedTypeReference<T>` | `new ParameterizedTypeReference<Map<String, List<ProductDto>>>() {}` |
| Generic wrapper | `ParameterizedTypeReference<T>` | `new ParameterizedTypeReference<PageResult<ProductDto>>() {}` |

Avoid passing raw `List.class` and casting as follows:

```java
// Avoid: element type is not described.
List rawProducts = chatClient.prompt()
        .user("Generate a product list.")
        .call()
        .entity(List.class);

// This cast does not verify that elements are actually ProductDto.
```

Casting a list does not transform the elements inside it into DTOs. Errors may only surface later when the application reads an element or casts it elsewhere.

## 7. Reusing Type References

If the same target type is used in multiple places, you can declare the type reference as a constant:

```java
final class OutputTypes {

    private OutputTypes() {}

    static final ParameterizedTypeReference<List<ProductDto>> PRODUCT_LIST =
            new ParameterizedTypeReference<>() {};

    static final ParameterizedTypeReference<PageResult<ProductDto>> PRODUCT_PAGE =
            new ParameterizedTypeReference<>() {};
}
```

Services can reuse it:

```java
List<ProductDto> products = chatClient.prompt()
        .user("Generate a sample product list.")
        .call()
        .entity(OutputTypes.PRODUCT_LIST);
```

A type reference only describes a type and is well suited for reuse as an immutable constant. Do not instantiate a new type reference for every request when the target type does not change; likewise, never store model results in a shared variable.

## 8. Passing Type References into Generic Methods

A shared service can accept a type reference from its caller:

```java
import org.springframework.core.ParameterizedTypeReference;

<T> T generate(String instruction, ParameterizedTypeReference<T> targetType) {
    return chatClient.prompt()
            .user(instruction)
            .call()
            .entity(targetType);
}
```

Call the method with a concrete type:

```java
List<ProductDto> products = generate(
        "Generate a sample product list.",
        new ParameterizedTypeReference<List<ProductDto>>() {}
);
```

The key point is that the caller constructs the type token at the site where the concrete generic type is still known. Do not instantiate `new ParameterizedTypeReference<T>() {}` inside a generic method expecting it to recover `T` automatically; due to type erasure, `T` may no longer retain concrete runtime information. Accept the caller-created type reference as a parameter instead.

## 9. Structured Output Does Not Guarantee Accurate Data

`ParameterizedTypeReference` tells the converter the desired Java type. It does not guarantee the model always produces valid JSON or business-accurate values. Distinguish three steps:

1. **Format guidance:** Spring AI/output converters can append format instructions so the model produces the right structure; native schema enforcement depends on the provider and model.
2. **Conversion:** the converter parses the content and maps it to the Java type described by `Class` or `ParameterizedTypeReference`.
3. **Business validation:** the application checks the data after conversion, including required fields, value domains, permissions, references, and consistency.

For example, `ProductDto` may be constructed successfully while `price` is negative or `sku` does not exist in the system. Parsing into a DTO only confirms technical conversion succeeded; the service must still verify data before writing to a database.

## 10. Handling Errors and Edge Cases

| Scenario | Possible Cause | Mitigation |
| --- | --- | --- |
| Unable to parse output | Model returned unstructured text or invalid JSON | Check prompt/format converter; handle conversion errors and retry with bounds if appropriate |
| Missing DTO fields | Model skipped properties or data was insufficient | Validate after conversion; request completion or mark result invalid |
| Type mismatch | Number returned as an incompatible string, or object has wrong structure | Adjust schema/DTO and validate types |
| List contains wrong elements | Generic type was not fully passed or content is inconsistent | Use `ParameterizedTypeReference<List<...>>` and validate each element |
| Null `items` or empty list | Model found no data or returned incomplete structure | Distinguish "no results" from "invalid output" per API contract |
| Truncated response | Token limit reached or mid-stream error | Inspect finish reason/completion status before converting and using |
| Provider lacks required format support | Capability differences across models/providers | Check provider capabilities; choose an appropriate converter or model |

Do not catch every exception and return an empty list. An empty list can be a valid result, whereas parse or provider failures are different situations. Preserve the distinction in result types or business errors so the caller makes the right decision.

## 11. Testing Generic Types

Unit tests should verify that the service passes the right type reference and handles converted results properly. You can mock the `ChatClient`/`ChatModel` boundary or test converters in isolation against fixed JSON fixtures.

Cases to test:

1. `List<ProductDto>` converts into a list with the expected element type.
2. `Map<String, List<ProductDto>>` preserves key, value, and nested element types.
3. `PageResult<ProductDto>` preserves the generic type of `items`.
4. Outputs with missing fields, wrong types, or out-of-range values are caught.
5. Empty output, empty lists, and parse failures are distinguished.
6. Truncated responses or provider errors are not treated as valid data.

Integration tests against a real model should cap costs and evaluate across multiple runs. Because models are non-deterministic, prioritize verifying schema, types, value domains, and business rules rather than requiring the entire output to match a single sample string verbatim.

## 12. Self-Check

1. Why can `List.class` not describe `List<ProductDto>`?
2. How does `ParameterizedTypeReference` preserve generic information at runtime?
3. When should you use `Class<T>` versus `ParameterizedTypeReference<T>`?
4. How do you describe `Map<String, List<ProductDto>>` or `PageResult<ProductDto>`?
5. Why should a generic method accept a type reference from its caller instead of creating a type token for `T` internally?
6. Does converting to a DTO guarantee the data is business-valid?

When Spring AI output has a generic type, pass the full target type using `ParameterizedTypeReference` so the converter knows the nested structure to construct. After conversion, still validate every field and apply business rules before using the data.
