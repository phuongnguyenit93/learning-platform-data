# Testing Schema, Required Fields, and Data Type Conversion

In Spring AI Tool Calling, a language model does not call a Java method with compiler-checked data types. The model receives the tool name and the **JSON Schema of its parameters**, then generates a JSON string as input. The application's `ToolCallback` receives that string, converts the values into Java types, and executes the business logic.

The gap between the schema the model sees and the actual data the callback receives is where bugs often arise: the model omits a required field, passes a string instead of a number, uses an invalid enum value, sends `null` for a primitive, or produces malformed nested structures. If you only test the Java method by calling it directly, these bugs go undetected.

This lesson presents a **three-layer** testing strategy for Spring AI Tool Calling: verifying the advertised JSON Schema; verifying JSON-to-Java argument conversion; and verifying business-boundary validation before any side effect occurs. The primary examples target Spring AI **2.1.0**, Java 21, JUnit 5, AssertJ, and **Jackson 3** (`tools.jackson.*`) on Spring Boot 4. For Spring AI 1.x/2.0.x or projects still using Jackson 2 (`com.fasterxml.jackson.*`), adjust imports/APIs and check actual exception behavior accordingly.

## Learning Objectives

After this lesson, you will be able to:

- Retrieve `ToolDefinition.inputSchema()` from a real callback and inspect it as a JSON document.
- Test the `required` list, optional parameters, and `@ToolParam` descriptions.
- Distinguish between an absent field, a `null` field, an empty string, and a default value.
- Test type conversion for `String`, `Integer`, `BigDecimal`, enums, records, and nested lists.
- Verify differences between `MethodToolCallback` and `FunctionToolCallback` when generating input schemas.
- Build negative tests independent of model providers and resilient to volatile exception messages.
- Add backend validation to block invalid data before executing business logic.
- Verify that `ToolContext` is never exposed in the schema or replaced with model-generated data.
- Verify that tool results are serialized properly and exceptions are handled safely.
- Build a regression test suite for changes to DTOs, annotations, Jackson, or Spring AI versions.

## Three Contract Layers to Test

~~~mermaid
flowchart TD
    A[Java method / Function input DTO] --> B[JsonSchemaGenerator]
    B --> C[ToolDefinition.inputSchema]
    C --> M[Model generates JSON arguments]
    M --> V[Check JSON shape / schema]
    V --> D[Convert JSON to Java types]
    D --> E[Business validation and authorization]
    E --> F[Callback executes service]
    F --> R[Tool result serialized to String]
    R --> G[Model interprets result]

    C -. Test 1 .-> T1[Schema contract tests]
    D -. Test 2 .-> T2[Conversion tests]
    E -. Test 3 .-> T3[Validation and security tests]
    R -. Test 4 .-> T4[Output serialization tests]
~~~

These three layers **do not replace one another**:

| Layer | Guarantees | Does not automatically guarantee |
|---|---|---|
| JSON Schema | The model is guided on properties, types, required fields, descriptions | The model always complies; the backend automatically rejects all violations |
| Type conversion | Valid JSON maps to Java arguments via the adapter | Every coercion is business-valid or sufficiently strict |
| Business validation | Data and permissions are valid before side effects | The model picks the right tool or provides complete information |

`required` in JSON Schema indicates that **the property must appear** per the contract. It is **different** from guaranteeing a non-`null` value, a non-empty string, or access authorization. These must be tested separately.

## Test Fixture Tool: Small Data Surface, Rich Types

Use a read-only **quote preview** tool that writes no data so it can be invoked repeatedly in unit tests.

~~~java
import java.math.BigDecimal;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

enum CurrencyCode {
    VND, USD
}

record QuotePreview(
        String orderId,
        int quantity,
        CurrencyCode currency,
        BigDecimal total
) {}

final class QuoteTools {

    final AtomicInteger invocations = new AtomicInteger();

    @Tool(
        name = "previewQuote",
        description = "Preview a quote for an order without creating a transaction"
    )
    public QuotePreview previewQuote(
            @ToolParam(description = "Order ID") String orderId,
            @ToolParam(description = "Positive integer quantity") Integer quantity,
            @ToolParam(description = "Currency code") CurrencyCode currency,
            @ToolParam(
                description = "Optional coupon code",
                required = false
            )
            String coupon,
            ToolContext toolContext) {

        // Validation does not depend on whether the model obeys the schema.
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (quantity == null || quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (currency == null) {
            throw new IllegalArgumentException("currency is required");
        }

        String tenantId =
                (String) toolContext.getContext().get("tenantId");
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Trusted tenant is required");
        }

        invocations.incrementAndGet();

        return new QuotePreview(
                orderId,
                quantity,
                currency,
                new BigDecimal("150000")
                        .multiply(BigDecimal.valueOf(quantity))
        );
    }
}
~~~

`QuoteTools` is an illustrative fixture. In a real application, the service must still verify that the user is authorized to read the order in the current tenant. `coupon` is marked optional; the other parameters are required by default. `ToolContext` is supplied by the backend, not populated by the model.

**Why use `Integer` instead of `int`?** If the model omits the field, the `Integer` wrapper can hold `null` so the application can validate it before computing. The primitive `int` cannot represent `null` and may cause reflection to fail before the tool body runs. This is an important failure mode when testing missing parameters.

## Build a Real Callback Instead of Only Calling the Java Method

`ToolCallbacks.from(...)` creates `ToolCallback` instances from an object containing `@Tool` methods. This is the same abstraction used when the application registers local tools for the model.

~~~java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.support.ToolCallbacks;

QuoteTools tools = new QuoteTools();

ToolCallback[] callbacks = ToolCallbacks.from(tools);

assertThat(callbacks).hasSize(1);

ToolCallback callback = callbacks[0];

assertThat(callback.getToolDefinition().name())
        .isEqualTo("previewQuote");
~~~

Testing `callback.call(...)` exercises the path that converts JSON into arguments and converts the return value back to a string. Calling `tools.previewQuote(...)` directly **skips** JSON schema generation, parsing, and conversion, so it cannot replace callback tests.

`ToolDefinition` has three fields to inspect:

- `name()`: the name the model uses to invoke the tool.
- `description()`: guides the model on tool selection.
- `inputSchema()`: JSON Schema of the arguments.

You do not need to call a real model to inspect these fields; the model is only the consumer of this contract.

## Testing the Generated JSON Schema

### Parse JSON Schema as a tree rather than comparing raw strings

~~~java
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

JsonNode schema = mapper.readTree(
        callback.getToolDefinition().inputSchema()
);

assertThat(schema.path("type").asString()).isEqualTo("object");
assertThat(schema.path("properties").has("orderId")).isTrue();
assertThat(schema.path("properties").has("quantity")).isTrue();
assertThat(schema.path("properties").has("currency")).isTrue();
assertThat(schema.path("properties").has("coupon")).isTrue();
assertThat(schema.path("properties").has("toolContext")).isFalse();
~~~

Inspecting the JSON structure rather than snapshotting the entire string avoids false failures when the JSON Schema generator changes property ordering, line wrapping, or non-contract metadata.

Note that schemas for enums or complex records may use `$defs`/`$ref` depending on the version and configuration. Do not always assume `properties.currency.enum` sits directly on the property. Check the semantic meaning of the schema or use a schema validator that supports `$ref`.

### Testing required vs. optional

The `required` array is a JSON array containing the names of required properties. You can convert it into a list for assertions:

~~~java
List<String> required =
        StreamSupport.stream(
                schema.path("required").spliterator(),
                false
        )
        .map(JsonNode::asString)
        .toList();

assertThat(required)
        .contains("orderId", "quantity", "currency")
        .doesNotContain("coupon", "toolContext");
~~~

Do not assert array ordering unless order is part of the API contract. Here, the optional `coupon` does not appear in `required`, and `toolContext` appears in neither `properties` nor `required`.

Check descriptions as well:

~~~java
assertThat(
        schema.path("properties")
              .path("quantity")
              .path("description")
              .asString()
).contains("quantity");
~~~

Descriptions help the model select parameters accurately, but they are not validators for real data. For example, a description saying "positive integer quantity" does **not** automatically add `minimum: 1`; constraints must be expressed via appropriate schema/validation or enforced in the service.

## Spring AI's Required Rules

Spring AI 2.1.0 generates JSON Schema using `JsonSchemaGenerator`. By default, a method parameter is considered required; this can be overridden by the annotations below in documented priority order:

| Annotation | Effect on schema | What to test |
|---|---|---|
| `@ToolParam(required = false)` | Marks optional | Parameter name absent from `required` |
| `@JsonProperty(required = false)` | Optional per Jackson | Test interaction with higher-priority annotations |
| `@Schema(required = false)` | Optional per Swagger/OpenAPI | Applies only when recognized by the generator |
| `@Nullable` | Allows optional parameter | Parameter name absent from `required` if not overridden |
| No annotation | Required by default | Parameter name present in `required` |

Pay attention across versions: some 1.0/2.0 docs mention Spring Framework's `@Nullable`, whereas newer docs support JSpecify. Use the exact annotation and import expected by your module version rather than relying on a similarly named annotation from another library.

### When annotations conflict

For example:

~~~java
@Tool(description = "Check selling price")
public String check(
        @ToolParam(required = true)
        @Nullable
        String productId) {
    // ...
}
~~~

`@ToolParam` takes higher priority than `@Nullable` according to the documentation. Tests should read the generated schema and confirm `productId` remains in `required`. If changing annotations still passes a test built on old assumptions, that signals the model contract changed unintentionally.

With `@JsonProperty`/`@Schema`, verify the exact version: `required` or `requiredMode` attributes can change across Jackson/Swagger releases. Never use an annotation that "looks optional" without testing the actual generated schema.

### Required is distinct from non-null and non-empty

Consider these three calls:

~~~json
{}
~~~

~~~json
{"orderId": null}
~~~

~~~json
{"orderId": ""}
~~~

All three are different:

- **Absent field:** no property named `orderId`.
- **Explicit `null`:** the property is present, but its JSON value is null.
- **Empty string:** the value is a `String` of length 0.

Schema `required: ["orderId"]` only demands **presence**. Forbidding `null` requires a non-nullable schema type and/or validation; forbidding empty strings requires `minLength` or business checks. Never treat an assertion on `required` as covering all three cases.

## Matrix of Cases to Test

| Input JSON | Expected contract outcome | Verification path |
|---|---|---|
| All required fields, valid types | Accepted and mapped to exact Java types | `callback.call(...)` |
| Missing optional `coupon` | Accepted, Java receives `null`/defined default | Callback and fixture |
| Missing required `orderId` | Rejected before side effects | Schema validator or input guard |
| `orderId: null` | Rejected if null is disallowed | Input guard and service |
| `orderId: ""` | Empty string rejected | Business validation |
| `quantity: 2` | Mapped to `Integer(2)` | Callback |
| `quantity: "2"` | Rejected if contract requires strict integer | JSON type validator |
| `quantity: 2.7` | Decimal rejected for integer quantity | JSON type validator |
| `quantity: -1` | Rejected for violating business rule | Service validation |
| `currency: "VND"` | Mapped to enum `CurrencyCode.VND` | Callback |
| `currency: "GBP"` | Out-of-set enum rejected | Parser/validator |
| Malformed JSON syntax | Input error returned, service not called | Parser or guard |
| Extra unknown property | Accepted/rejected per defined policy | Schema validator or guard |
| Missing valid `ToolContext` | Rejected / tenant not queried | Backend security |

**Do not assume Spring AI automatically rejects every schema-invalid input.** The schema generator helps the model construct calls; the callback's deserialization path may coerce certain values or wrap exceptions differently across versions.

## Testing JSON Conversion via MethodToolCallback

### Valid case

Use the real callback and pass `ToolContext`:

~~~java
ToolCallback callback = ToolCallbacks.from(tools)[0];

String output = callback.call("""
    {
      "orderId": "DH-1024",
      "quantity": 2,
      "currency": "VND"
    }
    """, new ToolContext(Map.of("tenantId", "acme")));

QuotePreview quote = mapper.readValue(output, QuotePreview.class);

assertThat(quote.orderId()).isEqualTo("DH-1024");
assertThat(quote.quantity()).isEqualTo(2);
assertThat(quote.currency()).isEqualTo(CurrencyCode.VND);
assertThat(quote.total())
        .isEqualByComparingTo(new BigDecimal("300000"));
assertThat(tools.invocations.get()).isEqualTo(1);
~~~

This example verifies:

1. The JSON string is parsed.
2. `quantity` is converted to `Integer`.
3. `currency` is converted to the enum.
4. Omitting `coupon` does not block the call.
5. `ToolContext` reaches the method.
6. The result DTO is serialized to a string and can be parsed back.
7. The tool is invoked exactly once.

If your system uses a custom Jackson version or configuration, run this test on the application's actual classpath. Never assume every Java type or Jackson module is supported by the default callback out of the box.

### Testing optional values present and absent

~~~java
final class CouponTools {

@Tool(description = "Validate optional coupon code")
public String formatCoupon(
        @ToolParam(required = false) String coupon) {
    return coupon == null ? "<none>" : coupon;
}

}
~~~

Test both inputs:

~~~java
ToolCallback couponTool = ToolCallbacks.from(new CouponTools())[0];

assertThat(couponTool.call("{}")).isEqualTo("<none>");
assertThat(couponTool.call("""
    {"coupon":"KM-2026"}
    """)).isEqualTo("KM-2026");
~~~

`CouponTools` here is the class containing `formatCoupon` shown above; tests should keep this fixture minimal and free of external service dependencies.

If your application needs to distinguish an **absent field** from an **explicitly null field**, do not use a plain `String` parameter expecting Java to tell them apart automatically. Inspect the raw JSON before deserialization, or design a DTO/three-state representation explicitly.

## Testing Data Types with FunctionToolCallback

For function-based tools, the JSON Schema is generated from the **input type** given to `inputType(...)`, rather than a method parameter list.

~~~java
import java.math.BigDecimal;
import java.util.function.Function;

import org.springframework.ai.tool.function.FunctionToolCallback;

record QuoteRequest(
        String orderId,
        Integer quantity,
        CurrencyCode currency,
        @ToolParam(required = false) String coupon
) {}

Function<QuoteRequest, QuotePreview> function = request ->
        new QuotePreview(
                request.orderId(),
                request.quantity(),
                request.currency(),
                BigDecimal.valueOf(request.quantity())
                          .multiply(new BigDecimal("150000"))
        );

FunctionToolCallback<QuoteRequest, QuotePreview> functionTool =
        FunctionToolCallback
                .builder("quoteWithFunction", function)
                .description("Preview quote calculation from a JSON input DTO")
                .inputType(QuoteRequest.class)
                .build();
~~~

Schema test:

~~~java
JsonNode functionSchema = mapper.readTree(
        functionTool.getToolDefinition().inputSchema()
);

assertThat(functionSchema.path("properties").has("orderId")).isTrue();
assertThat(functionSchema.path("properties").has("quantity")).isTrue();
assertThat(functionSchema.path("properties").has("currency")).isTrue();
~~~

Conversion test:

~~~java
String output = functionTool.call("""
    {
      "orderId": "DH-2048",
      "quantity": 3,
      "currency": "USD"
    }
    """);

QuotePreview actual = mapper.readValue(output, QuotePreview.class);

assertThat(actual.orderId()).isEqualTo("DH-2048");
assertThat(actual.quantity()).isEqualTo(3);
assertThat(actual.currency()).isEqualTo(CurrencyCode.USD);
~~~

Note: in `FunctionToolCallback`, the record is the **root object** of the JSON input. In `MethodToolCallback` where a method accepts a `QuoteRequest request` DTO, the input schema may wrap the DTO under a `request` property. This is a critical difference when migrating a method tool to a function tool: always test the actual schema and payload rather than assuming both callback styles share the same input structure.

Reactive/async types such as `Mono`, `Flux`, `Future`, and `CompletableFuture` are not directly supported input/output types for method tools; use serializable DTOs instead of expecting the converter to await a publisher automatically.

## Testing Records, Lists, and Nested Structures

Many tools take complex inputs, such as quoting multiple line items:

~~~java
record LineItem(
        String sku,
        Integer quantity,
        BigDecimal unitPrice
) {}

record BatchQuoteRequest(
        String customerId,
        List<LineItem> items,
        @ToolParam(required = false) String note
) {}
~~~

With `FunctionToolCallback<BatchQuoteRequest, BatchQuoteResult>`, the JSON looks like:

~~~json
{
  "customerId": "C-42",
  "items": [
    {"sku": "SP-A", "quantity": 2, "unitPrice": 125000.50},
    {"sku": "SP-B", "quantity": 1, "unitPrice": 99000}
  ]
}
~~~

The test suite should verify:

- `items` actually has JSON type `array` and elements define the required properties.
- `sku` is a string, `quantity` is an integer, and `unitPrice` is a number according to the generated schema.
- `BigDecimal` values convert with expected precision; never route monetary values through `double`.
- Omitting `items`, passing an empty array, `null` elements, and an element missing `sku` are handled according to policy.
- A negative, zero, or out-of-range `quantity` is rejected by the service even if the JSON parser accepts it.

JSON Schema may use `$defs` or `$ref` for nested records. Do not assert against a brittle path that only works with one generator version. If full validation is required, use a JSON Schema validator supporting your chosen draft and `$ref`, and test valid/invalid payloads through that validator.

**Successful conversion does not mean valid data.** `quantity = -5` may deserialize cleanly into `Integer(-5)` while still violating business rules.

## Testing Enums and Unexpected Coercions

### Out-of-set enum values

A model might return:

~~~json
{
  "orderId": "DH-1024",
  "quantity": 2,
  "currency": "GBP"
}
~~~

Yet the enum only defines `VND` and `USD`. The test suite should not hardcode a single exception message across all Spring AI versions: parsing behavior and exception wrapping have evolved over time.

A negative test at the conversion layer can do:

~~~java
assertThatThrownBy(() ->
        callback.call("""
            {
              "orderId": "DH-1024",
              "quantity": 2,
              "currency": "GBP"
            }
            """, new ToolContext(Map.of("tenantId", "acme")))
).isInstanceOf(RuntimeException.class);

assertThat(tools.invocations.get()).isZero();
~~~

This assertion confirms the callback cannot turn an invalid enum into a successful business execution. Once the project pins a specific Spring AI BOM, you can add tighter assertions for `ToolExecutionException` or the verified exception type.

### Numeric strings and decimals

Depending on the converter/Jackson configuration, JSON `"2"` might be rejected or coerced into `Integer(2)`. Likewise, `2.7` might be rejected or undergo unexpected conversion. Therefore, if business logic requires a strict integer, **do not leave the policy up to default Jackson coercion**.

Test "strict policy" at the input validator layer:

~~~java
JsonNode args = mapper.readTree("""
    {"quantity": "2"}
    """);

assertThat(args.path("quantity").isIntegralNumber()).isFalse();
~~~

This assertion only checks the raw JSON value type. It does not prove the default `MethodToolCallback` will reject it; **rejecting before side effects** must be enforced by the application's validator/wrapper.

## Placing Validation Before Calling the Service

One defensive approach is a `ToolCallback` wrapper that inspects raw JSON **before delegating** to the real callback. This wrapper enforces minimal business requirements: JSON object shape, required fields, data types, and enums.

~~~java
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolDefinition;
import org.springframework.ai.tool.ToolMetadata;

public final class StrictQuoteToolCallback implements ToolCallback {

    private final ToolCallback delegate;
    private final ObjectMapper mapper;

    public StrictQuoteToolCallback(
            ToolCallback delegate,
            ObjectMapper mapper) {
        this.delegate = delegate;
        this.mapper = mapper;
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return delegate.getToolDefinition();
    }

    @Override
    public ToolMetadata getToolMetadata() {
        return delegate.getToolMetadata();
    }

    @Override
    public String call(String input) {
        return call(input, null);
    }

    @Override
    public String call(String input, ToolContext context) {
        JsonNode data;

        try {
            data = mapper.readTree(input);
        }
        catch (JacksonException ex) {
            throw new IllegalArgumentException(
                    "Tool arguments must be valid JSON", ex
            );
        }

        if (data == null || !data.isObject()) {
            throw new IllegalArgumentException(
                    "Tool arguments must be a JSON object"
            );
        }

        if (!data.path("orderId").isString()
                || data.path("orderId").asString().isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }

        if (!data.path("quantity").isIntegralNumber()
                || !data.path("quantity").canConvertToInt()
                || data.path("quantity").intValue() <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be a positive integer"
            );
        }

        if (!data.path("currency").isString()
                || !Set.of("VND", "USD")
                       .contains(data.path("currency").asString())) {
            throw new IllegalArgumentException(
                    "Unsupported currency"
            );
        }

        if (data.has("coupon")
                && !data.get("coupon").isNull()
                && !data.get("coupon").isString()) {
            throw new IllegalArgumentException(
                    "coupon must be a string or null"
            );
        }

        return delegate.call(input, context);
    }
}
~~~

This example is a **manual validator for a single tool**, not a full JSON Schema Draft implementation. It only checks the listed fields; if you need to reject unknown properties, enforce string lengths, list sizes, or nested schemas, add those rules or use a JSON Schema validator.

The wrapper must forward `getToolDefinition()`, `getToolMetadata()`, and `ToolContext` so it does not drop `returnDirect`, confirmations, or original tool metadata. In Spring AI, the handling order and exception types returned to the model/caller should be configured at the exception processor layer.

### Testing the wrapper produces no side effects on invalid input

~~~java
QuoteTools tools = new QuoteTools();
ToolCallback delegate = ToolCallbacks.from(tools)[0];

ToolCallback validated =
        new StrictQuoteToolCallback(delegate, new ObjectMapper());

assertThatThrownBy(() -> validated.call("""
    {
      "orderId": "DH-1024",
      "quantity": "2",
      "currency": "VND"
    }
    """, new ToolContext(Map.of("tenantId", "acme"))))
        .isInstanceOf(IllegalArgumentException.class);

assertThat(tools.invocations.get()).isZero();
~~~

If you want to validate all `required`/`type` constraints from a JSON Schema, replace the manual checks with a suitable validator and add schema-matching tests across versions. Keep business validation and authorization checks in the service even when a schema validator runs before the callback.

## Missing Required Fields: Primitive Regression

Spring AI has an easy-to-miss edge case: an optional primitive like `boolean` or `int` cannot receive `null` when the model omits the parameter. A public Spring AI issue (#6723, August 2026) documented on **Spring AI 2.0.0** that omitting an optional primitive could trigger an `IllegalArgumentException` directly from Java reflection, bypassing `ToolExecutionExceptionProcessor` unlike some other conversion errors.

Example to avoid:

~~~java
@Tool(description = "Optional lookup")
public String search(
        String keyword,
        @ToolParam(required = false) boolean includeArchived) {
    return "...";
}
~~~

Use a boxed wrapper type instead:

~~~java
@Tool(description = "Optional lookup")
public String search(
        String keyword,
        @ToolParam(required = false) Boolean includeArchived) {

    boolean include = Boolean.TRUE.equals(includeArchived);
    return searchService.search(keyword, include);
}
~~~

The regression suite should include at least:

- Omitting `includeArchived`.
- Sending `includeArchived: null` if the contract allows it.
- Sending `includeArchived: true` and `false`.
- Sending the string `"true"` and verifying the desired strict/coercion policy.
- Verifying no side effects occur when data is invalid.

That issue describes behavior in a specific release and is **not sufficient evidence that every 2.x release retains the exact same bug**. Pin your target Spring AI BOM and re-run regression tests before upgrading.

## Schema Required Does Not Replace Bean Validation

Annotations such as `@NotBlank`, `@Min`, or `@Valid` can be useful to express business constraints, but do not assume that merely placing them on any tool method makes Spring AI trigger Spring MVC/Bean Validation automatically like a REST controller.

A `@Tool` method may be invoked via reflection through a callback outside a controller's validation pipeline. Depending on the adapter, the method might not execute validation interceptors. When validation is mandatory:

1. Invoke `Validator` inside the service/wrapper, or use a Spring-proxied service with properly configured validation.
2. Write tests calling **`ToolCallback.call(...)`**, not just controller tests.
3. Ensure all entry paths (REST, message consumers, schedulers, AI tools) go through the same service validation.
4. Map validation errors to safe errors without exposing stack traces or internal details.

Examples of business constraints to test: accessible order IDs, quantity within bounds, maximum total amount, list size limits, non-blank strings, dates not in the past, and valid idempotency keys.

## Testing Dates, Times, and Currency

Several conversions depend heavily on parser configuration:

| Java type | Recommended input JSON | Notes |
|---|---|---|
| `String` | `"DH-1024"` | Check blank, length, and pattern in the service |
| `Integer` | `2` | Reject strings/decimals if contract is strict |
| `Long` | `9007199254740993` | Test bounds and precision at model/provider level |
| `BigDecimal` | `125000.50` | Do not convert to `double` for monetary calculations |
| Enum | `"VND"` | Enum values must match configured names/mappings |
| `LocalDate` | `"2026-11-27"` | ISO-8601 format; depends on mapper/modules |
| `Instant` | `"2026-11-27T13:00:00Z"` | Use UTC and proper Jackson Java Time configuration |
| `List<LineItem>` | `[{"sku":"A","quantity":2}]` | Test empty/null elements and nested structures |

If the callback uses an internal Jackson parser configuration, a standalone `ObjectMapper` created in a unit test may behave differently from the mapper Spring AI actually uses. Always run tests through the **real callback** for critical types like `Instant` and enums. Never assume the Spring Boot application's `ObjectMapper` configuration is automatically reused by every Spring AI/MCP tool adapter.

### Jackson 2 vs. Jackson 3 Notes by Version

Spring Boot 4 prefers **Jackson 3**: import `tools.jackson.databind.ObjectMapper`, `tools.jackson.databind.JsonNode`, and `tools.jackson.core.JacksonException`; the examples in this lesson use `JsonNode.asString()`/`isString()`. Jackson 3 still retains `asText()` and `isTextual()`, though they are deprecated. For Spring Boot 3 projects or builds pinned to Jackson 2, the corresponding packages are `com.fasterxml.jackson.databind.*` and `com.fasterxml.jackson.core.JsonProcessingException`, where `asText()`/`isTextual()` are the standard methods.

Do not mix Jackson 2 `JsonNode` with Jackson 3 `ObjectMapper` in the same snippet. On Spring AI 2.1.0, use the exact library family running in your application and verify compatibility when upgrading.

For currency, test `BigDecimal` with `isEqualByComparingTo` or agreed-upon scale rules—never compare via `double`. For dates and times, normalize to UTC and verify timezones at API boundaries.

## Testing Tool Results and Sensitive Data

Valid input is not enough: the method's return value must be converted by `ToolCallResultConverter` into a string that the model/application can consume.

Spring AI provides `DefaultToolCallResultConverter` backed by Jackson to serialize tool results. For DTOs, inspect the JSON structurally:

~~~java
String output = callback.call("""
    {"orderId":"DH-1024","quantity":2,"currency":"VND"}
    """, new ToolContext(Map.of("tenantId", "acme")));

JsonNode result = mapper.readTree(output);

assertThat(result.path("orderId").asString())
        .isEqualTo("DH-1024");
assertThat(result.path("total").decimalValue())
        .isEqualByComparingTo(new BigDecimal("300000"));
assertThat(result.has("internalToken")).isFalse();
~~~

`internalToken` is just one example of a forbidden field; a real system must test that API tokens, secrets, password hashes, stack traces, or unauthorized customer fields never reach the model.

If you use a custom `ToolCallResultConverter`, test both content type and serialized string structure, including `null`/`void` results. Never confuse the tool's **input** schema with the **output** JSON produced after callback execution.

## Errors and ToolExecutionExceptionProcessor

When a callback or service fails, Spring AI handles `ToolExecutionException` via `ToolExecutionExceptionProcessor`. The 2.1.0 documentation explains that the processor can convert errors into text sent to the model or throw the exception to the caller; the relevant property is:

~~~yaml
spring:
  ai:
    tools:
      throw-exception-on-error: true
~~~

Exact policy depends on the application. For write tools, invalid input errors should generally be blocked before side effects and return stable error codes to the caller. For errors that can be explained to the model, return only sanitized messages—never expose exception stacks or sensitive data.

Test separately:

- Deserialization/typing exceptions before the method is invoked.
- Validation exceptions thrown inside the method/service.
- Network/database exceptions after the method has started.
- Behavior with `throw-exception-on-error` enabled vs. disabled.
- Never retrying or blindly re-calling a write tool after an ambiguous error/timeout.

Do not assume every exception is wrapped in the exact same type across all versions. Negative tests should assert **key behaviors**: the callback produces no side effects, errors are classified safely, and the chat loop does not bypass security rules.

## Integration Test Suite Without a Real Model

A sensible test workflow includes:

1. Instantiate real `QuoteTools`, optionally backed by a mocked service.
2. Obtain callbacks via `ToolCallbacks.from(...)`.
3. Parse JSON Schema and test required/optional/types/descriptions.
4. Call the callback against a matrix of valid and invalid JSON inputs.
5. Verify the argument types received by the service, invocation counts, and output conversion.
6. Pass different `ToolContext` values for two tenants and confirm data never mixes.
7. For `ChatClient`, use a stub/fake model returning a tool call to verify the callback runs and its result goes back to the model.
8. With a real provider, add only small smoke/integration tests checking whether the provider complies with the expected schema.

A real model is not needed to verify the schema generator and JSON-to-Java conversion; reserve real models for the final stage to measure **how reliably the model generates valid inputs** for your designed schema and descriptions.

### Recommended tests to automate

| Test | Pass criteria |
|---|---|
| `requiredFieldsAreCorrect` | `required` contains the exact three fields; `coupon` is optional |
| `toolContextNeverAppearsInSchema` | No `tenantId`, `userId`, or `toolContext` in schema |
| `validJsonMapsToExpectedJavaTypes` | `quantity` is `Integer`, enum matches, return DTO matches |
| `missingOptionalFieldIsAccepted` | Call succeeds when `coupon` is omitted |
| `missingRequiredFieldIsRejectedByGuard` | Service is not called when `orderId` is missing |
| `nullAndBlankAreDistinct` | Clear policy handles null vs. blank |
| `stringNumberIsRejectedInStrictMode` | Does not coerce `"2"` to `2` in strict mode |
| `unknownEnumIsRejected` | `"GBP"` does not resolve to a valid enum |
| `malformedJsonDoesNotExecuteTool` | Parsing errors never execute business method |
| `nestedListItemsAreValidated` | Lists enforce item structure and limits |
| `resultSerializationExcludesSecrets` | Output contains no sensitive fields |
| `twoTenantsStayIsolated` | `ToolContext` is forwarded and service enforces authorization |
| `primitiveOptionalMissingRegression` | Missing optional primitive behavior does not regress on upgrade |
| `errorProcessorDoesNotLeakDetails` | Errors are sanitized according to policy |

For tools with side effects, every critical negative test must verify the write service invocation count is **0**. For concurrency tests, use a stable idempotency key and verify two duplicate requests do not create two transactions.

## Golden Schema Snapshots and Version Upgrades

When changing Java records, annotations, Jackson versions, or the Spring AI BOM, the generated JSON Schema can change. Snapshots can catch unintended drift, but use them selectively:

- Normalize JSON to ignore insignificant property ordering.
- Compare names, types, enums, and required fields according to the semantic contract.
- Check `additionalProperties`, `$defs`, and `$ref` when providers depend on strict schemas.
- Avoid snapshotting full descriptions if wording changes often; lock only critical descriptions.
- Test actual callback execution on valid/invalid inputs to prevent "valid schema, broken conversion".
- Run regressions on the target Spring AI BOM before deploying.

Notable differences when moving from Spring AI 1.x to 2.x: the tool calling loop moved to `ToolCallingAdvisor`, and registering tools on `ChatClient` uses `.tools(...)`/`.defaultTools(...)` in the 2.x API. However, the core of the schema test suite centers on `ToolDefinition.inputSchema()` and `ToolCallback.call(...)`, independent of whether the model invokes tools via an advisor or `ChatModel`.

If a schema is supplied manually via `ToolDefinition.builder().inputSchema(...)`, testing is even more critical: showing a hand-written schema to the model **does not guarantee** the underlying Java function actually accepts the input types described by that schema.

## Common Pitfalls

- **Only unit testing the Java method:** skips JSON parsing, schema, and callback converters.
- **Equating `required` with non-null/non-empty:** the `required` array only mandates property presence.
- **Expecting `@ToolParam(required = true)` to act as a backend validator:** it primarily drives the schema shown to the model.
- **Using `int`/`boolean` for optional fields:** cannot represent "omitted"; prone to reflection errors.
- **Not testing invalid enums:** models can produce out-of-range values; exception behavior varies by version.
- **Assuming numeric strings are always rejected:** Jackson may coerce them; use a strict validator when needed.
- **Comparing raw schema strings verbatim:** breaks easily due to field ordering differences even when the contract is unchanged.
- **Assuming all nested DTOs share the same schema path:** the generator may emit `$defs`/`$ref`.
- **Failing to test `ToolContext`:** easy to accidentally expose tenant/user in model-generated inputs.
- **Assuming the app's Jackson `ObjectMapper` is used by every adapter:** test through the real callback.
- **Checking only the exception type while ignoring side effects:** the tool may still have partially executed before failing.
- **Sending raw internal exception text straight to the model:** can leak URLs, tokens, or system internals.
- **Skipping tests during BOM upgrades:** schemas, type coercion, and exception wrapping can change.

## Pre-Completion Checklist

- [ ] Tests obtain a real callback and parse `ToolDefinition.inputSchema()` as JSON.
- [ ] Tests verify name, description, property types, and required/optional fields.
- [ ] Tests verify annotation precedence for the version in use.
- [ ] Tests cover missing, explicit null, blank, and wrong-type inputs.
- [ ] Tests cover integer/decimal, enum, `BigDecimal`, date/time, and key nested DTOs.
- [ ] Tests cover both `MethodToolCallback` and `FunctionToolCallback` if the app uses both.
- [ ] Tests verify business validation blocks side effects on invalid input.
- [ ] Tests verify `ToolContext` never appears in the schema and tenant permissions are enforced.
- [ ] Tests verify output serialization produces valid text and leaks no secrets.
- [ ] Tests verify exception processor behavior and parsing failures.
- [ ] Regression tests exist for optional primitives if the module uses them.
- [ ] Schema tests run whenever updating the Spring AI BOM, Jackson, or DTOs.
- [ ] Real models are avoided for most tests; provider tests are reserved for evaluating argument-generation quality.

## Key Takeaways

Tool Calling tests must go through the **real callback**, not just direct Java method calls. Read `ToolDefinition.inputSchema()` to confirm the model sees the right names, types, and required/optional lists; then invoke `ToolCallback.call(...)` with both valid and invalid JSON to verify conversion into Java types.

`required` is part of the JSON Schema, not a guarantee that input data has passed backend validation. Missing fields, `null`, empty strings, invalid enums, and numeric coercion must be handled explicitly in validators/services. For write operations, allow side effects only after validation and authorization succeed; tests must verify zero side effects occur on invalid input.

## References

- [Spring AI 2.1.0 — Tool Calling, JSON Schema, ToolCallback, and Exception Handling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html)
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI API — JsonSchemaGenerator](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/util/json/schema/JsonSchemaGenerator.html)
- [Spring AI API — MethodToolCallback](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/method/MethodToolCallback.html)
- [Spring AI issue #6723 — Missing optional primitive argument](https://github.com/spring-projects/spring-ai/issues/6723)
- [Spring Boot 4 — JSON and Jackson 3](https://docs.spring.io/spring-boot/reference/features/json.html)
- [Jackson 3 — JsonNode API](https://javadoc.io/static/tools.jackson.core/jackson-databind/3.0.0/tools.jackson.databind/tools/jackson/databind/JsonNode.html)
- [Jackson — Deserialization Features](https://github.com/FasterXML/jackson-databind/wiki/Deserialization-Features)
