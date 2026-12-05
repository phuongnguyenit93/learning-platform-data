# Representing Required, Optional, and Nullable

When a model invokes a tool, input data is typically represented as a JSON object conforming to the schema provided by the application. Three concepts—`required`, `optional`, and `nullable`—govern how that data is interpreted: whether a field must appear, and if it appears, whether it is allowed to hold the value `null`.

These three concepts are not synonymous. `required` governs property presence; `nullable` governs the set of values a property may accept; `optional` means the property may be omitted. Confusing them can lead an application to drop necessary data, apply wrong defaults, or mistake a request to delete a value for a request to leave it unchanged.

In Spring AI, `@ToolParam(required = false)` declares an optional parameter in the tool definition. Allowing JSON `null` is a separate requirement and must be expressed and verified against the actual schema the integration sends to the provider. The application must still handle missing values and validate data at runtime.

## Distinguishing the Three Concepts

- **Required:** the property must be present in the JSON object. Its value may still be `null` if the schema permits it.
- **Optional:** the property may be omitted from the JSON object. If it appears, its value must conform to that property's schema.
- **Nullable:** the property is allowed to receive JSON `null`. Nullable does not say whether the property may be omitted.

For example, consider an object with properties `query`, `limit`, and `cursor`:

| State | `query` | `limit` | `cursor` |
| --- | --- | --- | --- |
| Required, non-null | Must be present and must be a string | — | — |
| Optional, non-null | — | May be omitted; if present, must be an integer | — |
| Optional, nullable | — | — | May be omitted; if present, may be a string or `null` |

Remember that a property can be both `required` and `nullable`. For instance, a profile update API might require clients to always send `middleName`, while allowing `null` to indicate the user has no middle name. Conversely, a `nickname` field can be optional and non-null: omit the field if you do not want to update the nickname; if you send it, it must be a string.

## Four Common Combinations

Combining presence and `null` acceptance yields four common declarations:

| Declaration | May Be Omitted? | May Receive `null`? | Semantic Example |
| --- | --- | --- | --- |
| Required, non-null | No | No | Order ID must be present and must be a valid string. |
| Required, nullable | No | Yes | Note field must be sent; `null` means clear the note. |
| Optional, non-null | Yes | No | Result limit; omit to use default, or send an integer. |
| Optional, nullable | Yes | Yes | End-date filter may be omitted or sent as `null` to mean unbounded. |

A JSON object expresses these states by combining `properties` and the `required` array in JSON Schema. Allowing `null` as a value type must be declared separately.

## Representing in JSON Schema

In JSON Schema, `required` is an object-level list containing the names of required properties. It is not a boolean attribute inside each property. A property's type describes the values it is permitted to hold.

Example:

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "Search keyword"
    },
    "limit": {
      "type": "integer",
      "description": "Maximum number of results; omit to use default"
    },
    "cursor": {
      "type": ["string", "null"],
      "description": "Next page cursor; may be omitted or null if unavailable"
    }
  },
  "required": ["query"]
}
```

In this schema:

- `query` must appear because its name is in `required`; type `string` does not allow `null`.
- `limit` is not in `required`, so it may be omitted. If present, its value must be an integer; `null` is invalid under this schema.
- `cursor` may also be omitted. If present, its value may be a string or `null` because its type is declared as `string` or `null`.

To represent a required yet nullable field, add the field name to `required` and allow type `null`:

```json
{
  "type": "object",
  "properties": {
    "middleName": {
      "type": ["string", "null"],
      "description": "Middle name; null if the user has no middle name"
    }
  },
  "required": ["middleName"]
}
```

Some schemas or APIs represent union types with `anyOf` instead of a `type` array, for example:

```json
{
  "anyOf": [
    { "type": "string" },
    { "type": "null" }
  ]
}
```

These are conceptual representations in JSON Schema. A provider may support only a subset or require a different structure in a specific mode. Inspect the final outgoing schema and check the limits of the API you are using.

## Mapping to `@Tool` Parameters in Spring AI

For tool methods annotated with `@Tool`, `@ToolParam` describes each parameter and indicates whether it is required. `required` defaults to `true`; set `required = false` when the model may omit the parameter.

Example of a query with required and optional parameters:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class CatalogTools {

    @Tool(description = "Search products by keyword and limit the number of results")
    public String searchProducts(
            @ToolParam(description = "Keyword of product name or code to search")
            String query,
            @ToolParam(
                    description = "Maximum results from 1 to 20; omit to default to 10",
                    required = false)
            Integer limit) {

        int effectiveLimit = limit == null ? 10 : limit;
        if (query == null || query.isBlank()) {
            throw new IllegalArgumentException("query must not be blank");
        }
        if (effectiveLimit < 1 || effectiveLimit > 20) {
            throw new IllegalArgumentException("limit must be between 1 and 20");
        }

        return "Search " + query + " with limit " + effectiveLimit;
    }
}
```

In this example, `query` is required and `limit` is optional. `Integer` is used instead of `int` because the wrapper type can represent `null` in Java. When the optional parameter is omitted, the application code applies the default value of 10.

### `required = false` Does Not Mean Nullable

This is the easiest thing to confuse when declaring tools. `@ToolParam(required = false)` states that the model may omit sending the property. It should not be read as an independent guarantee that JSON `null` is valid across every schema and every provider.

For example, if the final schema declares:

```json
{
  "type": "object",
  "properties": {
    "limit": { "type": "integer" }
  },
  "required": []
}
```

then `{}` is valid, whereas `{"limit": null}` is invalid because `limit` has type `integer` only. If you want to accept both forms, the schema must allow `null` in the property's type, and the callback must know how to handle that case.

Do not assume that a Java nullable annotation, a wrapper type, or `Optional<T>` always translates into the same nullable JSON Schema across all Spring AI versions. Inspect the schema actually published by the tool callback and test inputs against your actual provider/integration.

## Nullability in Java and JSON Are Two Different Layers

Java has several ways to express the absence of a value, but they do not automatically correspond to JSON Schema states:

| Java | Can Hold `null` at Runtime? | Tool Design Notes |
| --- | --- | --- |
| `int`, `boolean` | No | Cannot represent null directly; unsuitable if missing must be distinguished from `0` or `false`. |
| `Integer`, `Boolean` | Yes | Can receive `null`, yet the schema must still allow null if you want the model to send JSON null. |
| `String`, DTO, collection | Yes | Can be null at runtime; a Java reference type alone does not prove the schema allows null. |
| `Optional<T>` | Wrapper itself avoids null in standard usage | Schema mapping and binding depend on the framework; do not substitute it for `required = false` without verifying support. |

In Java, `null` is a special reference value. In JSON, `null` is a literal present in the payload. A property missing from JSON is yet another state. When the framework binds JSON into Java parameters, "property absent" and "property has value null" can collapse into the same Java `null`. If business logic must distinguish those two cases, a single Java parameter may not preserve enough information.

## Distinguishing Omitted, Unchanged, and Cleared Values

The difference between absent and null is especially critical for update tools. Consider a profile update tool with a `displayName` field:

| Input | Possible Business Semantics |
| --- | --- |
| No `displayName` | Keep the current display name unchanged. |
| `"displayName": "Minh Anh"` | Set the display name to "Minh Anh". |
| `"displayName": null` | Clear the display name, if business rules allow. |
| `"displayName": ""` | Empty string sent; the application must define whether it is valid. |

If the callback turns both absent and null into `null`, the application cannot tell whether the caller wants to keep or clear the field. Three design patterns are commonly used:

1. **No distinction needed:** treat both absent and null as meaning use the default or apply no filter. Document this convention clearly in the description and handle it consistently.
2. **Use explicit operation flags:** add fields such as `clearDisplayName` or `updateDisplayName` to represent update/clear intent. Validate field combinations to avoid contradictory requests.
3. **Preserve JSON presence state:** use a custom callback that inspects raw JSON or a structure preserving both `containsKey` and value, when business rules require distinguishing absent from explicit null.

Example using an operation flag:

```json
{
  "type": "object",
  "properties": {
    "updateDisplayName": {
      "type": "boolean",
      "description": "Whether to update the display name"
    },
    "displayName": {
      "type": ["string", "null"],
      "description": "New name; null to clear the name when updateDisplayName is true"
    }
  },
  "required": ["updateDisplayName", "displayName"]
}
```

In this design, both fields always appear. The application checks `updateDisplayName`; if `false`, it skips the change; if `true`, it applies `displayName`, including `null` to clear. This creates a much clearer contract for operations with side effects.

## Defaults Belong to the Application

JSON Schema may contain `default` metadata in some cases, yet you should not assume the provider will automatically populate that value in a tool call. `@ToolParam(description = "... defaults to 10 ...", required = false)` likewise only informs the model of the convention; it does not assign 10 to the Java variable automatically.

Apply defaults inside the callback or service:

```java
int effectiveLimit = limit == null ? 10 : limit;
```

If a parameter may be absent, the description should explain the default behavior. At the same time, application code must validate bounds and prevent out-of-range values from reaching queries. For update operations, avoid applying defaults that could unintentionally overwrite existing data.

## Strict Mode and Provider Restrictions

Some provider APIs offer a strict mode for tool schemas or structured outputs. That mode may impose extra rules, such as requiring every property to be listed in `required` and using a union with `null` to express fields the application treats as optional. In such cases, what is conceptually optional in the business contract may be represented differently from standard JSON Schema.

Therefore, when strict mode is enabled:

- Read the schema requirements for your exact provider and model.
- Verify whether your Spring AI integration transforms the schema to satisfy that mode.
- Do not infer that every valid JSON Schema will be accepted by the provider.
- Inspect real tool calls to see whether the provider omits fields, sends null, or applies other specific rules.

If a schema is rejected, examine the provider's error message and the final transformed schema. Tweaking annotations without inspecting the outgoing payload can obscure the real cause.

## Validating and Normalizing Inputs in the Application

After receiving a tool call, the application should normalize inputs before invoking the service. A typical flow includes:

1. Verify required fields are present and hold valid values.
2. Distinguish absent, null, empty strings, and empty collections per business rules.
3. Apply defaults for optional fields when omitted.
4. Validate types, value ranges, collection limits, and formats.
5. Enforce resource permissions using principal and tenant from trusted context.
6. Only after all steps above succeed, invoke the service to perform the operation.

Never use `required`, nullable, or JSON Schema as an authorization mechanism. The schema only describes input shape; the service must still check whether the user is permitted to read or modify the resource.

## Testing Required, Optional, and Nullable

Test against a state matrix rather than sending only one happy-path JSON payload. For each field, identify the cases to verify:

| Case | Sample JSON | What to Verify |
| --- | --- | --- |
| Missing required field | `{}` | Rejected at the appropriate validation/schema step. |
| Valid required field | `{"query":"keyboard"}` | Converted and processed properly. |
| Missing optional field | `{"query":"keyboard"}` | Application applies the defined default. |
| Optional with valid value | `{"query":"keyboard","limit":5}` | Value converts to the expected type. |
| Optional sent as null when schema is non-nullable | `{"query":"keyboard","limit":null}` | Rejected or handled per confirmed integration behavior; never silently treated as 0. |
| Optional nullable sent as null | `{"query":"keyboard","cursor":null}` | Callback receives and handles null per convention. |
| Required nullable sent as null | `{"middleName":null}` | Property still counts as present and null is accepted. |
| Empty string | `{"query":""}` | Checked against domain rules, not confused with absent or null. |

Tests should cover:

- Published schema checks: property names, `required` list, data types, and null unions.
- Conversion checks: how absent and explicit null bind in the current Spring AI version.
- Default value checks: whether omitted optional parameters are normalized accurately.
- Error checks: wrong types, bad formats, out-of-bounds values, or conflicting fields.
- Business checks: whether absent preserves data, null clears data, and empty strings are rejected as specified.
- Security checks: schema-valid inputs pointing to unauthorized resources must still be rejected.

Use unit tests for normalization and business rules, callback tests for input conversion, and integration tests with the provider to verify the actual schema is accepted. Do not rely solely on live model calls, because a model might choose not to call a tool if the prompt does not trigger it.

## Common Mistakes and Troubleshooting

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Model omits a needed field | Field is missing from `required` or description is unclear | Refine the contract and declare requiredness properly. |
| Provider rejects JSON null | Property only declares `string`, `integer`, or a non-null type | Update schema to syntax supported by the provider or instruct the model to omit the field. |
| Java parameter gets null even when caller omitted the field | Binding maps absent to null | Apply defaults in the callback and do not infer clear intent from null alone. |
| Cannot distinguish absent from explicit null | Both bind to Java null | Use a callback that preserves raw JSON or add an explicit operation flag/field. |
| Optional parameter unexpectedly becomes 0 or false | Primitive type cannot represent null | Use wrapper types `Integer`, `Boolean` when missing values must be detected. |
| Valid schema rejected by provider | Provider-specific schema limits or strict mode | Inspect final outgoing schema and endpoint/model documentation. |
| Application applies wrong default | Documented default in description but omitted in code | Normalize values inside the callback/service and add tests. |

## Principles to Remember

- `required` determines whether a property must appear in the JSON object.
- `optional` means a property may be omitted; if present, its value must still match the schema.
- `nullable` allows a property to hold JSON `null`; it does not make the property optional.
- A field can be required and nullable, or optional and non-null.
- `@ToolParam(required = false)` declares a parameter as optional; it does not automatically prove JSON null is accepted.
- Java wrapper types can hold null at runtime, but the schema must permit null independently.
- Absent, null, empty strings, and defaults must have unambiguous business semantics.
- If you must distinguish absent from explicit null, preserve JSON presence state or design the contract with operation flags.
- Inspect the final schema, runtime payloads, and access permissions before executing the tool.

Designing `required`, `optional`, and `nullable` accurately helps the model send contract-compliant payloads while allowing the application to interpret caller intent reliably. This forms the foundation for stable search, filter, and update tools in real-world scenarios.
