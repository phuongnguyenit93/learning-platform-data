# Required, Optional, and Nullable Parameters

When the model invokes a tool in Spring AI, it sends arguments conforming to the input schema provided by the application. The schema must clearly state which parameters are required, which may be omitted, and what a `null` value means. If these three concepts are conflated, the application may misinterpret requests, apply unintended defaults, or perform an update with incorrect data.

In Spring AI, `@Tool` declares a method that the model can request to execute; `@ToolParam` describes each parameter, where the `required` attribute determines whether the parameter must appear in the input. `required` defaults to `true`. When `required = false` is set, the model may omit that property in a tool call. The application must still decide what an omitted value means and validate data at execution time.

## 1. Distinguishing the Three Concepts

These three common concepts have distinct meanings:

| Concept | Meaning in Input | Example |
| --- | --- | --- |
| Required | The property must be present and must satisfy business data rules | `customerId` must be present to look up a customer's orders |
| Optional | The property may be absent; the application defines how to handle omission | `limit` may be omitted to use the default limit |
| Nullable | The property may be present with JSON value `null`; the application defines what this value means | `deliveryNote: null` may express a request to clear the note |

In JSON, omitting a property and passing a property with the value `null` are two distinct representations:

```json
{
  "customerId": "C-100"
}
```

```json
{
  "customerId": "C-100",
  "deliveryNote": null
}
```

In the first example, `deliveryNote` is not sent. In the second example, the property is sent and its value is `null`. For an update API, the application might define omission to mean keeping the existing note, while `null` means clearing the note. For a search API, both cases might be treated identically as not filtering by note. The meaning must be defined by business semantics; it cannot be inferred solely from the Java type.

An optional parameter is not automatically nullable. Conversely, a nullable parameter is not necessarily allowed to be omitted. You can design a parameter that is required yet permits `null`, or an optional parameter that only accepts non-null values when present.

## 2. JSON Schema Describes Presence and Value Types

In JSON Schema, the `required` list specifies which properties must be present in the object. Each property's data type specifies which values are accepted. These two parts are independent.

Conceptual schema example for an order search tool:

```json
{
  "type": "object",
  "properties": {
    "customerId": {
      "type": "string",
      "description": "Customer ID to look up"
    },
    "status": {
      "type": "string",
      "description": "Order status to filter by; may be omitted"
    },
    "limit": {
      "type": "integer",
      "description": "Maximum number of results"
    }
  },
  "required": ["customerId"]
}
```

In this schema, `customerId` is required; `status` and `limit` may be omitted. Because `status` has type `string`, the schema does not state that JSON `null` is valid. If you want to accept both a string and `null`, a JSON Schema style representation can describe a union as follows:

```json
{
  "type": "object",
  "properties": {
    "deliveryNote": {
      "anyOf": [
        { "type": "string" },
        { "type": "null" }
      ]
    }
  },
  "required": []
}
```

This is an example illustrating schema differences, not a guarantee that every model provider or every structured output mode accepts this exact structure. Providers may use different schema dialects or constraints; some strict modes impose special rules on optional properties. Inspect the actual schema sent to the provider and the capabilities supported by the model in use.

In Spring AI, you can mark a parameter as non-required with `@ToolParam(required = false)`. This attribute controls the presence requirement of the parameter in the generated schema. It does not define a business default value and does not guarantee the model will send JSON `null` when information is unavailable. If business logic needs to distinguish omission from `null`, design and test the input representation explicitly.

## 3. Declaring Required and Optional Parameters with `@ToolParam`

The example below provides an order search tool. `customerId` is required; `status` and `limit` are optional. When the caller omits `status`, the application does not filter by status. When `limit` is omitted, the application uses a default limit of 20 results.

```java
import java.util.List;
import java.util.Locale;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
class OrderSearchTools {

    private final OrderQueryService orderQueryService;

    OrderSearchTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Search orders for a customer with optional status filter")
    List<OrderSummary> searchOrders(
            @ToolParam(description = "Customer ID to look up")
            String customerId,

            @ToolParam(
                    description = "Status to filter by, e.g., PENDING or SHIPPED; omit for all statuses",
                    required = false)
            String status,

            @ToolParam(
                    description = "Maximum number of results; omit to use the default of 20",
                    required = false)
            Integer limit,

            ToolContext toolContext) {

        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }

        Object principalValue = toolContext.getContext().get("principalId");
        if (!(principalValue instanceof String principalId) || principalId.isBlank()) {
            throw new IllegalStateException("Authenticated principal is missing in ToolContext");
        }

        int effectiveLimit = limit == null ? 20 : limit;
        if (effectiveLimit < 1 || effectiveLimit > 100) {
            throw new IllegalArgumentException("limit must be between 1 and 100");
        }

        String normalizedStatus = normalizeStatus(status);
        return orderQueryService.searchForPrincipal(
                principalId, customerId, normalizedStatus, effectiveLimit);
    }

    private String normalizeStatus(String status) {
        if (status == null || status.isBlank()) {
            return null;
        }
        return status.trim().toUpperCase(Locale.ROOT);
    }
}
```

In the example:

- `customerId` does not declare `required = false`, so it defaults to required. Runtime checks for `null` and blank strings are still necessary because data from the model must not be treated as trusted.
- `status` may be omitted. The tool defines both `null` and blank strings to mean no status filtering. After normalization, the service must verify whether the status belongs to the valid set of values.
- `limit` uses `Integer` instead of `int` to represent the absence of a value. When `limit == null`, the application applies the default of 20. If the model passes `0`, the application rejects it instead of silently replacing it with the default.
- `ToolContext` carries `principalId` supplied by the application after authentication. This value is not a parameter the model is allowed to choose on its own; the service must verify that the principal has permission to look up that customer.

Do not state critical default values solely in the parameter description and expect the model to always fill them in properly. Defaults must be enforced in code or the business layer. Descriptions only help the model understand how to use the tool; they do not replace application logic.

## 4. Java Types and Handling Missing Values

The Java type directly affects how the application receives data after the framework converts arguments.

| Java Type | When Value Is Absent | Notes |
| --- | --- | --- |
| `String` | May receive `null` depending on input conversion | Distinguish empty string, whitespace-only string, and `null` |
| `Integer`, `Long`, `Boolean` | Can represent `null` | Better suited than primitive types when a parameter is optional |
| `int`, `long`, `boolean` | Cannot represent `null` | Primitive default values can mask an omitted parameter |
| `List<T>` | May receive `null` or an empty list depending on input | Define clearly how omission differs from an empty list |
| `enum` | May receive a valid enum constant or trigger a conversion error | Describe choices clearly and handle invalid values |
| Date/time types | Depends on format and converter | Choose an explicit format, typically ISO-8601, and validate ranges |

For an optional count parameter, use a wrapper type:

```java
@ToolParam(description = "Maximum number of records; omit to use 20", required = false)
Integer limit
```

If you use `int limit`, the value `0` may appear when data is missing or initialized to a default. In that case, the code cannot tell whether the model requested 0 or omitted the value. The `Integer` wrapper makes it possible to represent a missing value clearly, though you still need to check how your Spring AI version's binder handles omitted properties and `null`.

For booleans, `Boolean includeArchived` can distinguish `null` from `false`; `boolean includeArchived` cannot. For example, if omitting means using the default configuration while `false` means disabling it, a wrapper lets the application express both cases.

Do not assume every generic type or `Optional<T>` is supported uniformly in tool schemas. How the framework generates schemas and converts values depends on the version, converter, and provider. Inspect the actual tool input schema, then write tests for both present values and omitted properties.

## 5. When Should `null` Be Allowed?

Only allow `null` when it carries a specific business meaning. Some examples:

| Business Operation | Property Omitted | `null` Sent |
| --- | --- | --- |
| Search orders by note | Do not filter by note | May also mean no filter; if both mean the same thing, separate null support is unnecessary |
| Update delivery note | Keep current note | Clear current note |
| Update appointment date | Keep current date | Clear appointment date if business rules permit |
| Choose result limit | Use default limit | Usually unnecessary; reject or normalize under an explicit rule |

For example, in an update operation, the input contract might specify:

```json
{
  "orderId": "ORD-100",
  "deliveryNote": "Deliver to reception desk"
}
```

Means replacing the note with new text.

```json
{
  "orderId": "ORD-100"
}
```

Means keeping the existing note.

```json
{
  "orderId": "ORD-100",
  "deliveryNote": null
}
```

Means clearing the note. This is an illustrative business contract; only use this representation when the provider schema, conversion layer, and tool runtime all preserve the distinction between an omitted property and a property with value `null`.

If the framework or provider converts both cases into Java `null`, a tool method accepting a single parameter will lack sufficient information to tell them apart. In that situation, designing an operation with explicit state is safer. For example, use `noteAction` with values `KEEP`, `SET`, and `CLEAR`, and only require `deliveryNote` when the action is `SET`:

```java
@Tool(description = "Update an order's delivery note")
UpdateResult updateDeliveryNote(
        @ToolParam(description = "Order ID") String orderId,
        @ToolParam(description = "Choose KEEP to retain, SET to replace, CLEAR to remove")
        String noteAction,
        @ToolParam(description = "New note; provide only when noteAction is SET", required = false)
        String deliveryNote) {

    if (noteAction == null || noteAction.isBlank()) {
        throw new IllegalArgumentException("noteAction is required");
    }

    return switch (noteAction) {
        case "KEEP" -> orderService.keepDeliveryNote(orderId);
        case "SET" -> {
            if (deliveryNote == null || deliveryNote.isBlank()) {
                throw new IllegalArgumentException("deliveryNote must have content when SET is chosen");
            }
            yield orderService.setDeliveryNote(orderId, deliveryNote.trim());
        }
        case "CLEAR" -> orderService.clearDeliveryNote(orderId);
        default -> throw new IllegalArgumentException("Invalid noteAction");
    };
}
```

This snippet illustrates how to express intent unambiguously; types like `UpdateResult` and service methods belong to the application. Before executing an update tool, the application must also check identity, permissions on the order, current state, and confirmation requirements if business rules mandate them.

## 6. Defaults, Validation, and Execution Safety

A schema is a contract for the model to generate arguments. It helps reduce formatting errors but does not replace application-side checks. A tool may be invoked with invalid, missing, out-of-bounds, or stale values incompatible with current data state.

When designing a parameter, determine:

1. Is it required to be present?
2. If omitted, what default value does the application use or which filter does it skip?
3. If present with `null`, is it accepted and what does it mean?
4. If it is an empty string, whitespace string, zero, or empty list, how should it be handled?
5. Does the value have length limits, numeric bounds, an enum set, or a date/time format?
6. Does the parameter affect access permissions or write side effects?

Some practical rules:

- **Validate required parameters at runtime.** Do not rely solely on `required = true`. Check for `null`, emptiness, format, and business conditions.
- **Apply defaults on the application side.** For example `limit == null ? 20 : limit`; do not delegate safe limit selection to the model.
- **Bound inputs.** Set thresholds for item counts, string lengths, date spans, and result counts to prevent oversized queries.
- **Normalize cleanly.** Trim strings and normalize codes or enums under deterministic rules. Do not silently alter values in ways that change user intent.
- **Authenticate permissions independently of the schema.** If a tool needs `principalId`, tenant, or role, obtain it from application-supplied authenticated context such as `ToolContext`; never let the model pass a privileged identity on its own.
- **Avoid unintended partial execution.** For update tools, validate all inputs and preconditions before writing. Use transactions or appropriate idempotency mechanisms when retries occur.
- **Return actionable errors.** Distinguish invalid input, unauthorized access, not found, and system errors. Do not include stack traces or secrets in content returned to the model.

If using Bean Validation or a custom validator, invoke validation at the tool execution boundary or within the business service. Do not assume annotations like `@NotNull`, `@Size`, or `@Min` are automatically translated into the tool's JSON Schema. Verify the schema generator's behavior in your version.

## 7. Testing Schemas and Edge Cases

Both the schema exposed to the model and runtime behavior should be tested. A test calling the Java method directly can verify validation and defaults, but it does not prove the generated schema marks required properties accurately. Conversely, a schema test does not prove the service rejects invalid inputs.

| Case | Input Data | Outcome to Verify |
| --- | --- | --- |
| All required parameters present | Valid `customerId` present | Tool proceeds with execution |
| Missing required parameter | `customerId` absent | Provider/framework rejects via schema or tool validation rejects at runtime |
| Optional parameter omitted | `limit` absent | Application applies defined default |
| Valid optional value | `limit = 10` | Tool uses exact value 10 |
| Out-of-bounds value | `limit = 1000` | Tool rejects instead of running an oversized query |
| Blank string parameter | `status = " "` | Handled per published contract, e.g., treated as no filter or rejected |
| Passing `null` | `deliveryNote = null` | Accepted and executes the `null` semantics if schema/runtime supports it |
| Omitted property | `deliveryNote` not sent | Retains existing value if the contract specifies so |
| Invalid enum value | `status = "UNKNOWN"` | Rejected with a clear input error |
| Unauthorized | Principal is not permitted to view the order | Tool returns no data and performs no writes |

Unit test example for defaults and bounds:

```java
@Test
void usesDefaultLimitWhenLimitIsOmitted() {
    ToolContext context = new ToolContext(Map.of("principalId", "test-user"));
    tools.searchOrders("C-100", null, null, context);

    verify(orderQueryService).searchForPrincipal("test-user", "C-100", null, 20);
}

@Test
void rejectsLimitOutsideAllowedRange() {
    ToolContext context = new ToolContext(Map.of("principalId", "test-user"));
    assertThatThrownBy(() -> tools.searchOrders("C-100", null, 1000, context))
            .isInstanceOf(IllegalArgumentException.class);

    verifyNoInteractions(orderQueryService);
}
```

These test examples assume `tools` and `orderQueryService` are initialized with appropriate fixtures or mocks. You can add schema tests by inspecting the registered tool callback/schema and verifying that `customerId` appears in the `required` list while `status` and `limit` do not. The exact API for accessing the schema depends on how callbacks are created and the Spring AI version.

For nullable cases, write tests at the input conversion layer to confirm the framework preserves the difference between an absent property and a property with `null`. If you cannot verify that across your provider, use an explicit action parameter such as `KEEP`, `SET`, `CLEAR`.

## 8. Writing Parameter Descriptions So the Model Chooses Correctly

The `@ToolParam` description is a key signal helping the model know when to supply a parameter. A good description clearly states purpose, unit, format, allowed values, and what omission means.

Unclear description:

```java
@ToolParam(description = "Status", required = false)
String status
```

Clearer description:

```java
@ToolParam(
        description = "Order status to filter by. Accepts only PENDING, SHIPPED, or DELIVERED. Omit the parameter to search across all statuses.",
        required = false)
String status
```

For date/time parameters, state the time zone and format, such as "Start timestamp in ISO-8601 with offset". For money, state the currency unit and numeric representation. For lists, specify the maximum element count and what an empty list means. Avoid vague descriptions like "optional value" without explaining what the application does when the value is absent.

Clearer descriptions increase the model's chance of producing valid input, but descriptions are not security barriers. Every value must still be validated and authorized by the application.

## 9. Workflow for Designing Tool Parameters

When creating a new tool, follow this sequence:

1. Write the business contract in plain language: what the tool does, who may use it, which inputs are needed, and what effects it produces.
2. List all parameters and classify each as required, optional, or nullable.
3. Separately define the meanings of omission, `null`, empty string, zero, and empty list.
4. Choose Java types able to represent the needed states; prefer wrappers for optional numeric or boolean parameters.
5. Declare `@ToolParam` with accurate `required` flags and descriptions.
6. Implement defaults, normalization, and validation in the application or service.
7. Inspect the actual schema sent to the provider and verify nullable/optional support in the active mode.
8. Test valid inputs, missing fields, null, empty strings, out-of-bounds values, and unauthorized cases.

In Spring AI, `@ToolParam(required = false)` is how you declare that a parameter may be omitted from a tool call. The rest of the contract—default values, the meaning of `null`, data bounds, and execution permissions—must be explicitly designed in the application. When the schema, Java types, and business rules align, the model can propose tools more accurately and the application can handle requests predictably.
