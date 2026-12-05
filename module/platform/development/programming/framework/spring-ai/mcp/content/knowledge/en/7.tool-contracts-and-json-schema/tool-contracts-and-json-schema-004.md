# Representing Enums, Arrays, Nested Objects, and Optional Values

## Learning Objectives

In the **Tool Contracts and JSON Schema Design** chapter of the **SPRING_AI_MCP** module, this lesson focuses on representing **MCP tool input** data types clearly—especially when an invocation involves finite choices, multiple items, multi-level objects, and skippable parameters.

After this lesson, you will be able to:

- Read and design `inputSchema` for an MCP tool using an `object`-based JSON Schema structure.
- Represent finite sets of choices with **`enum`**, collections with **`array`/`items`**, and multi-level data with **`object`/`properties`**.
- Accurately distinguish **required fields**, **optional fields**, **`null` values**, **empty strings**, and **default values**.
- Map these structures to Java types, `@Tool`/`@ToolParam` annotations, and Spring AI callback providers.
- Identify where JSON Schema helps clients/models construct valid arguments and where the server must still enforce data validation, access control, and business rules.
- Build a test suite to catch schema bugs, nested-data issues, version incompatibilities, and tool-calling behavior via MCP Client/`ChatClient`.

Spring AI supports building **MCP Servers and MCP Clients**, publishing **tools, resources, and prompts** under a unified contract. When wiring an MCP Client into `ChatClient`, the model relies on tool names, descriptions, and schemas to propose tool calls. However, **JSON Schema is an input data contract**, not proof of authorization or a guarantee that every constraint will be enforced by the SDK. Exact Spring AI APIs and supported JSON Schema keywords must be checked against your target release.

## 1. Where Does `inputSchema` Live in MCP?

An MCP Client discovers tools using the `tools/list` method. Each tool typically publishes a **name**, **description**, and **`inputSchema`**. Arguments sent in `tools/call` must conform to the corresponding tool's input contract.

For example, a shipping quote tool named `estimate_shipping` has four groups of information:

1. `serviceLevel`: service tier, restricted to **`STANDARD`** or **`EXPRESS`**.
2. `packages`: list of packages, each with a SKU and quantity.
3. `destination`: destination address object with required fields and one optional field.
4. `promoCode`: promotional code that may be omitted.

Data flow:

```mermaid
flowchart LR
    U["User"] --> H["Host / ChatClient"]
    H --> M["AI Model"]
    M -->|"Proposes estimate_shipping<br/>and JSON arguments"| H
    H --> C["MCP Client"]
    C -->|"tools/call"| S["Spring AI MCP Server"]
    S --> V["Schema / business rules /<br/>permission checks"]
    V --> Q["ShippingQuoteService"]
    Q --> V
    V --> S
    S -->|"tool result"| C
    C --> H
```

Illustrative MCP call after the client has initialized the session:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "method": "tools/call",
  "params": {
    "name": "estimate_shipping",
    "arguments": {
      "serviceLevel": "EXPRESS",
      "packages": [
        { "sku": "BOOK-01", "quantity": 2, "fragile": false },
        { "sku": "CUP-02", "quantity": 1, "fragile": true }
      ],
      "destination": {
        "countryCode": "VN",
        "city": "Hanoi",
        "addressLine1": "12 Pho Hue",
        "apartment": "Floor 2"
      }
    }
  }
}
```

The call **omits** `promoCode`, so that field must be defined as optional. An MCP Server can receive requests over **STDIO** or **Streamable HTTP**; describing `arguments` remains an MCP-layer contract, independent of transport.

### Input Contracts and Output Results Are Separate Concerns

`inputSchema` describes the **`arguments`** of a tool invocation. MCP tool results can be returned as `content` items and, in supporting versions/features, structured data via `structuredContent`. If you want to guarantee an **output** structure, design and test an output contract separately; never treat `inputSchema` as an implicit check on responses.

## 2. Target JSON Schema for the Shipping Quote Tool

Below is a **complete illustrative schema** for the `inputSchema` of `estimate_shipping`:

```json
{
  "type": "object",
  "properties": {
    "serviceLevel": {
      "type": "string",
      "enum": ["STANDARD", "EXPRESS"],
      "description": "Shipping service tier"
    },
    "packages": {
      "type": "array",
      "minItems": 1,
      "maxItems": 10,
      "description": "Packages to quote",
      "items": {
        "type": "object",
        "properties": {
          "sku": {
            "type": "string",
            "pattern": "^[A-Z0-9-]{3,32}$"
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 1000
          },
          "fragile": {
            "type": "boolean",
            "description": "Whether the item is fragile; defaults to false per business rules"
          }
        },
        "required": ["sku", "quantity"],
        "additionalProperties": false
      }
    },
    "destination": {
      "type": "object",
      "properties": {
        "countryCode": {
          "type": "string",
          "enum": ["VN", "SG"]
        },
        "city": {
          "type": "string",
          "minLength": 1,
          "maxLength": 100
        },
        "addressLine1": {
          "type": "string",
          "minLength": 1,
          "maxLength": 200
        },
        "apartment": {
          "type": "string",
          "maxLength": 100
        }
      },
      "required": ["countryCode", "city", "addressLine1"],
      "additionalProperties": false
    },
    "promoCode": {
      "type": "string",
      "pattern": "^[A-Z0-9]{3,20}$",
      "description": "Promotional code, if any"
    }
  },
  "required": ["serviceLevel", "packages", "destination"],
  "additionalProperties": false
}
```

This is a **target contract** for learning how to read and design schemas. Do not assume Spring AI automatically infers **every** keyword such as `minItems`, `maxItems`, `pattern`, or `additionalProperties` from the Java types in the later example. Inspect the schema actually published via `tools/list`, then choose schema definition/validation mechanisms supported by your SDK version if strict constraints are needed.

Breakdown table:

| Property | JSON Schema | Meaning for Clients |
| --- | --- | --- |
| `serviceLevel` | `type: string`, `enum` of two strings | Choose only one of the two service levels. |
| `packages` | `type: array`, `items` is `object`, `minItems: 1` | Pass a list with at least one package; each element has its own structure. |
| `packages[].quantity` | `type: integer`, `minimum: 1` | Quantity is a positive integer. |
| `packages[].fragile` | `boolean`, not in item's `required` | Can be omitted; default rule applied by business logic. |
| `destination` | `type: object` with nested `properties` | Address is an object, not a free-form string. |
| `destination.apartment` | `string`, not in destination's `required` | Optional field **at the nested object level**. |
| `promoCode` | `string`, not in root `required` | Entire field may be omitted. |
| `additionalProperties: false` | Applied separately at root, item, and destination | Rejects unknown fields at each configured level. |

A keyword applies only to **its enclosing object schema**. For instance, root-level `required` does not govern whether `sku` is required inside each `packages` element; that requirement belongs on the **item schema**.

## 3. Representing `enum`

### 3.1. Using `enum` to Lock Down Valid Choices

When the domain has a finite, stable set of options, modeling them with `enum` prevents models and clients from inventing values.

```json
{
  "type": "string",
  "enum": ["STANDARD", "EXPRESS"],
  "description": "Shipping service tier"
}
```

Four illustrative values:

| `serviceLevel` Value | Schema-Valid? | Explanation |
| --- | --- | --- |
| `"STANDARD"` | Yes | Matches one of the listed values. |
| `"EXPRESS"` | Yes | Matches one of the listed values. |
| `"express"` | No | JSON Schema compares exact values and does not auto-uppercase. |
| `"SAME_DAY"` | No | Not in the current enum. |

Use **stable machine-readable values** like `STANDARD` and `EXPRESS` rather than natural-language sentences as technical values, especially for multilingual apps. Keep `description` human-friendly to explain what each value means.

### 3.2. `enum` in Java

```java
public enum ServiceLevel {
    STANDARD,
    EXPRESS
}
```

A Java parameter of type `ServiceLevel` is usually an appropriate signal for schema generators to emit a finite set of choices. Still, the **final JSON type, value names, and invalid-enum handling** must be verified via `tools/list` and live invocation tests, particularly if the project customizes Jackson serialization.

Avoid silently mapping every unknown string to `STANDARD`: that hides errors and may select a different service tier than the user intended.

### 3.3. Numeric and Mixed Enums

JSON Schema can express an `enum` of numeric values:

```json
{
  "type": "integer",
  "enum": [1, 2, 3]
}
```

However, for tool contracts populated by AI models, **clearly named strings** are easier to read, validate, and less prone to unit mix-ups than opaque numeric codes. When adding or modifying enum values, test existing clients and server handlers: a `switch` statement expecting a closed enum may fail on new values.

## 4. Representing Arrays and Array Elements

A list field uses `type: "array"`. The `items` keyword defines **each element's schema**, not the schema of the array itself.

### 4.1. Simple String Arrays

Example of a tool filtering products by multiple tags:

```json
{
  "type": "array",
  "items": {
    "type": "string",
    "minLength": 1
  },
  "minItems": 1,
  "maxItems": 5,
  "uniqueItems": true
}
```

Result: `["java", "spring-ai"]` is valid; `[]` fails because it has fewer than one element; `["java", "java"]` fails because of `uniqueItems: true`. If business logic does not require unique elements, do not enable `uniqueItems` mechanically.

### 4.2. Arrays of Objects

For `packages`, each element has `sku`, `quantity`, and optional `fragile`:

```json
{
  "type": "array",
  "minItems": 1,
  "items": {
    "type": "object",
    "properties": {
      "sku": { "type": "string" },
      "quantity": { "type": "integer", "minimum": 1 },
      "fragile": { "type": "boolean" }
    },
    "required": ["sku", "quantity"],
    "additionalProperties": false
  }
}
```

Valid data:

```json
[
  { "sku": "BOOK-01", "quantity": 2 },
  { "sku": "CUP-02", "quantity": 1, "fragile": true }
]
```

Invalid data:

```json
[
  { "sku": "BOOK-01", "quantity": "2" },
  { "sku": "CUP-02" }
]
```

In the first element, `quantity` is a string instead of an integer. In the second element, `quantity` is missing. A Java parser might attempt coercion under certain settings, yet **implicit coercion should never be treated as the contract**: the tool should validate or reject payloads failing the published schema.

### 4.3. Bounding List Size

`minItems` and `maxItems` advertise reasonable bounds, while the backend must also **bound total processing cost**. Ten items each with quantity 1,000 can generate very different load than one item with quantity 1.

Also define:

- Maximum items per call and maximum quantity per item.
- Duplicate SKU handling: merge quantities, reject duplicates, or keep separate lines?
- Handling `null` elements when the schema does not allow `null`.
- Total payload size, execution timeout, and tool-call rate limits per session.
- Empty array behavior: is `[]` allowed, or is at least one element required?

## 5. Representing Nested Objects

`type: "object"` combined with `properties` models a cohesive group of fields. When child fields are themselves objects or arrays, schemas can be **multi-level nested**.

### 5.1. Structural Diagram

```text
estimate_shipping.arguments (object)
├── serviceLevel (enum string)                  [required]
├── packages (array)                            [required]
│   └── item (object)
│       ├── sku (string)                        [required per item]
│       ├── quantity (integer)                  [required per item]
│       └── fragile (boolean)                   [optional per item]
├── destination (object)                        [required]
│   ├── countryCode (enum string)               [required]
│   ├── city (string)                           [required]
│   ├── addressLine1 (string)                   [required]
│   └── apartment (string)                      [optional]
└── promoCode (string)                          [optional]
```

This illustrates why `required` must be placed at the proper level. `destination` appears in root `required`, whereas `countryCode`, `city`, and `addressLine1` appear in **`destination`'s `required`**.

### 5.2. A Valid Nested Object

```json
{
  "countryCode": "VN",
  "city": "Da Nang",
  "addressLine1": "32 Nguyen Van Linh"
}
```

Omitting `apartment` is still valid. Conversely:

```json
{
  "countryCode": "VN",
  "addressLine1": "32 Nguyen Van Linh",
  "postalBox": "P-18"
}
```

This payload **misses `city`** and adds `postalBox`, which is undeclared while `additionalProperties: false` is set.

### 5.3. Why Not Pass the Entire Address as a Single String?

A string like `"32 Nguyen Van Linh, Da Nang, Vietnam"` is easy for humans to read, but hard to validate for country, city, length, and business rules. An object with explicit fields helps:

- Guide the model to fill structured data accurately.
- Let the server report errors by field path, e.g., `destination.city`.
- Separate street address from country code or apartment/floor details.
- Evolve cleanly by adding optional fields when needed.
- Avoid parsing free-form prose to infer permissions or delivery zones.

Still, deeper nesting is not automatically better. Overly deep schemas or too many choices cause models to emit bad arguments, break older clients, and increase parsing cost. Split tools when a task actually spans unrelated business operations.

## 6. Optional Values: Missing Fields, Null, Empty Strings, and Defaults

This is the single most error-prone area when mapping JSON Schema to Java.

### 6.1. Fields Omitted from `required`

At the root level:

```json
{
  "type": "object",
  "properties": {
    "serviceLevel": { "type": "string" },
    "promoCode": { "type": "string" }
  },
  "required": ["serviceLevel"],
  "additionalProperties": false
}
```

With this schema, `{"serviceLevel":"EXPRESS"}` is **valid** because `promoCode` may be omitted. However, `{"serviceLevel":"EXPRESS","promoCode":null}` is **invalid** because when `promoCode` is present, it must be a `string`.

**Optional** answers "can the field be absent?" **Nullable** answers "if the field is present, is `null` allowed?" These are two independent questions.

### 6.2. When You Truly Want to Allow `null`

In modern JSON Schema, you can allow either a string or null:

```json
{
  "type": ["string", "null"],
  "maxLength": 100
}
```

If omitted from `required`, this field may be **absent**, **present as a string**, or **present as `null`**. Use nullable types only when distinguishing these cases matters and you are sure your client/SDK supports that schema form. Some schema generators/consumers or AI providers support a restricted keyword subset; test compatibility instead of assuming every runtime handles array-form `type` cleanly.

### 6.3. Empty String Is Not Missing Field

With `{"type":"string"}`, `""` is still type-valid. To forbid empty strings, add `minLength: 1`, and keep whitespace in mind: `"   "` has length greater than 1. Business logic should normalize or check `isBlank()` accordingly.

| Payload Sent | Is `promoCode` Present? | Valid If Type Is Only `string`? | Intended Semantics |
| --- | --- | --- | --- |
| Key `promoCode` omitted | No | Yes, if not in `required` | Do not apply a promo code. |
| `"promoCode": "SAVE10"` | Yes | Yes | Attempt to apply the provided code. |
| `"promoCode": null` | Yes | No | Accept only if schema explicitly allows `null`. |
| `"promoCode": ""` | Yes | Type-valid unless `minLength` set | Reject or normalize explicitly per business rules. |
| `"promoCode": 10` | Yes | No | Type mismatch; never silently coerce to string. |

### 6.4. The `default` Keyword Does Not Mean the Server Auto-Populates It

Example:

```json
{
  "type": "boolean",
  "default": false
}
```

The `default` keyword is **metadata expressing intended fallback behavior**, not a mandate that JSON Schema validators inject missing fields into requests. Thus, if `packages[].fragile` is absent, the Java service must explicitly treat it as `false` if that is the published rule.

Consistent practice:

1. Document the default rule in the contract description.
2. Enforce the default in the server/service.
3. Test both calls **omitting the field** and calls **supplying explicit values**.
4. Avoid changing default values of deployed tools without checking backward compatibility for older clients.

### 6.5. Java `Optional<T>` Is Not Always Necessary

In Java, you can use nullable types like `String promoCode` for optional parameters and check `promoCode == null`. You can also use `Optional<String>` in business layers, though **how `Optional<T>` maps to JSON Schema and specific deserializers depends on the framework**.

Do not assume that merely changing `String` to `Optional<String>` yields the schema you want. Always verify `tools/list` output and test invoking the tool with omitted fields, `null`, and valid values.

## 7. Mapping to Spring AI `@Tool` and Java

Below is illustrative Java code for an MCP tool. `QuoteService` and `QuoteResult` are application-defined domain types; they are not part of the MCP SDK.

```java
import java.util.List;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

@Service
public class ShippingTools {

    public enum ServiceLevel {
        STANDARD, EXPRESS
    }

    public record PackageLine(
            String sku,
            Integer quantity,
            Boolean fragile
    ) {}

    public record Destination(
            String countryCode,
            String city,
            String addressLine1,
            String apartment
    ) {}

    public record QuoteResult(
            String currency,
            long estimatedAmount,
            String serviceLevel
    ) {}

    private final QuoteService quoteService;

    public ShippingTools(QuoteService quoteService) {
        this.quoteService = quoteService;
    }

    @Tool(
        name = "estimate_shipping",
        description = "Calculate a shipping quote for a destination address and list of packages"
    )
    public QuoteResult estimateShipping(
            @ToolParam(description = "STANDARD or EXPRESS")
            ServiceLevel serviceLevel,

            @ToolParam(description = "List of packages to quote")
            List<PackageLine> packages,

            @ToolParam(description = "Destination address")
            Destination destination,

            @ToolParam(
                description = "Optional promotional code",
                required = false
            )
            String promoCode) {

        validate(serviceLevel, packages, destination, promoCode);
        return quoteService.preview(
                serviceLevel, packages, destination, promoCode);
    }

    private void validate(
            ServiceLevel serviceLevel,
            List<PackageLine> packages,
            Destination destination,
            String promoCode) {

        if (serviceLevel == null) {
            throw new IllegalArgumentException("Missing serviceLevel");
        }

        if (packages == null || packages.isEmpty() || packages.size() > 10) {
            throw new IllegalArgumentException("Between 1 and 10 packages are required");
        }

        for (PackageLine line : packages) {
            if (line == null || line.sku() == null
                    || !line.sku().matches("[A-Z0-9-]{3,32}")
                    || line.quantity() == null
                    || line.quantity() < 1 || line.quantity() > 1000) {
                throw new IllegalArgumentException("Invalid package line");
            }
            // Boolean.TRUE.equals(line.fragile()) => missing/null is treated as false.
        }

        if (destination == null
                || !List.of("VN", "SG").contains(destination.countryCode())
                || destination.city() == null
                || destination.city().isBlank()
                || destination.addressLine1() == null
                || destination.addressLine1().isBlank()) {
            throw new IllegalArgumentException("Invalid destination address");
        }

        if (destination.apartment() != null
                && destination.apartment().length() > 100) {
            throw new IllegalArgumentException("Apartment is too long");
        }

        if (promoCode != null
                && !promoCode.matches("[A-Z0-9]{3,20}")) {
            throw new IllegalArgumentException("Invalid promo code");
        }
    }
}
```

This pattern provides two layers of defense:

- **Metadata/schema:** `ServiceLevel` implies an enum; `List<PackageLine>` models an array of objects; `Destination` is a nested object; `@ToolParam(required = false)` marks `promoCode` optional on the **method parameter**.
- **Server-side business validation:** verifies package count, quantities, SKU format, supported country, required destination fields, and valid promo code before calculating a quote.

Several things **cannot be concluded from the Java code alone**:

1. Whether fields inside Java `record` types `Destination` and `PackageLine` are marked `required` by the generator exactly like the target schema.
2. Whether `minItems`, `maxItems`, `minimum`, `pattern`, and `additionalProperties: false` are auto-generated or enforced at the transport layer by the SDK.
3. How the SDK/Jackson instantiates records when `fragile` or `apartment` is omitted.
4. Whether an unknown enum value is rejected prior to method invocation or handled via custom deserialization.

**Always inspect the live schema** in `tools/list`, then add explicit schema definition or validation mechanisms supported by your Spring AI/MCP SDK version when a strict contract is required. `@ToolParam(required = false)` on an outer parameter **does not prove** that optional fields inside a nested record are also published as optional. If tight control over nested fields is required, use DTO/annotation mechanisms matching your project's schema generator or supply an explicit schema via version-supported callback APIs.

### Registering the Tool for Spring AI MCP Server

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ShippingToolConfiguration {

    @Bean
    ToolCallbackProvider shippingTools(ShippingTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

With a matching Spring AI MCP Server starter, tool callbacks can be published via MCP. On the host side, an MCP Client receives callbacks and exposes approved tools to `ChatClient`. Registering callbacks alone does not guarantee the model will always choose the tool; to test reliably, invoke `tools/list` and `tools/call` directly with an MCP Client or Inspector.

## 8. Verifying the Schema Actually Published via `tools/list`

What Java code **intends to express** and what the MCP Client **actually receives** can diverge. Therefore, after starting the MCP Server:

1. Have the MCP Client connect over STDIO or HTTP and complete `initialize`.
2. Call `tools/list` and locate `estimate_shipping`.
3. Inspect `inputSchema` from the response rather than just reading annotations in the IDE.
4. Check every type, enum, `required` list, `items` definition, and nested schema.
5. Test `tools/call` with valid and invalid payloads at every nesting level.
6. Verify that undeclared properties cannot trigger unintended behavior in the service.

A post-initialization `tools/list` request can look like:

```json
{
  "jsonrpc": "2.0",
  "id": 22,
  "method": "tools/list",
  "params": {}
}
```

The result contains an array of tools with `name`, `description`, and `inputSchema`; evaluate `estimate_shipping`'s schema against these checks:

| Question | Expectation per Target Contract |
| --- | --- |
| Is the root `object`? | Yes, arguments are a JSON object. |
| Does `serviceLevel` have an enum? | Yes, two stable choices. |
| Does `packages` have `items` describing an object? | Yes, with at least `sku` and `quantity` required. |
| Does `destination` have nested `properties`? | Yes, country/city/address. |
| Is `promoCode` in root `required`? | No. |
| Is `apartment` in destination's `required`? | No. |
| Is `fragile` in `PackageLine`'s `required`? | No. |
| Are business bounds published? | As completely as supported; anything missing from schema must still be checked in the service and added to schema if needed. |

Never glance at `"type": "object"` and assume you are done. A schema with nested objects that marks every field as required **fails to express** optional-value requirements.

### Using `$defs` and `$ref`

JSON Schema allows reusing definitions via `$defs` and `$ref` in supporting versions/dialects. Condensed example:

```json
{
  "type": "object",
  "properties": {
    "destination": { "$ref": "#/$defs/address" }
  },
  "required": ["destination"],
  "$defs": {
    "address": {
      "type": "object",
      "properties": {
        "city": { "type": "string" }
      },
      "required": ["city"]
    }
  }
}
```

This reduces duplication in large schemas, yet not all MCP Clients, AI tools, or SDKs handle every reference style identically. For simple schemas or clients supporting a restricted subset, you may need to **inline schemas** after verifying compatibility. Do not infer that a specific MCP environment supports a keyword simply because JSON Schema in general defines it.

## 9. Validation: JSON Schema Does Not Replace Business Checks

Even after a request passes schema validation, the server must still enforce rules that **cannot be fully captured by data types**.

### Example: Schema-Valid Arguments Without Permission

A request with `countryCode="VN"`, two packages, and a structurally valid address must still be rejected if the user is not authorized to view pricing for a specific customer contract. **Identity must come from a trusted server authentication mechanism**, never from a `userId` field filled in by the model.

### Example: Self-Contradictory Parameters

`packages` could list the same SKU twice. The schema allows an array of two distinct objects, yet business logic must decide whether to **sum quantities**, **preserve separate lines**, or **reject duplicates**. `uniqueItems` compares JSON elements structurally; it does not treat "two objects with the same `sku` but different `quantity`" as a business duplicate.

### Example: Currency Units and Quantities

`"quantity": 2` is a valid integer, but does not prove inventory is available. A positive `weight` number does not clarify **grams vs. kilograms** unless names and descriptions state it explicitly. Avoid ambiguous schemas that force the model to guess business rules.

### A Safe Processing Flow

```mermaid
flowchart TD
    A["MCP tools/call"] --> B{"Is tool name allowed?"}
    B -->|No| E1["Reject"]
    B -->|Yes| C{"Are schema and types valid?"}
    C -->|No| E2["Controlled validation error"]
    C -->|Yes| D{"Are principal and business permissions valid?"}
    D -->|No| E3["Deny access"]
    D -->|Yes| F["Apply defaults and check cross-field rules"]
    F --> G["Calculate quote"]
    G --> H["Return permitted information only"]
```

Errors should tell the client where the request failed without leaking tokens, other users' data, stack traces, or internal system details. For data-mutating tools, add confirmation requirements and duplicate-execution protection per business rules; a valid schema never proves execution is safe.

## 10. Testing Key Scenarios

A solid contract test suite should cover **arguments at schema boundaries**, **Java deserialization**, and **server execution rules**. Java unit tests are useful, yet at least one integration test must traverse **MCP Client → MCP Server → tool callback** to prove the published schema behaves as intended.

| Case | Test Input | Expected Outcome |
| --- | --- | --- |
| Valid enum | `serviceLevel="EXPRESS"` | Accepted. |
| Case mismatch in enum | `serviceLevel="express"` | Rejected or controlled parse error; never silently mapped. |
| Unknown enum | `serviceLevel="OVERNIGHT"` | Rejected as outside allowed values. |
| Valid list | `packages` containing 1–10 validly typed items | Accepted if business rules allow. |
| Empty list | `packages=[]` | Rejected per `minItems: 1` or business validation. |
| Oversized list | 11 packages | Rejected without silent partial processing. |
| Item missing field | `{"sku":"BOOK-01"}` | Rejected for missing `quantity`. |
| Item wrong type | `{"sku":"BOOK-01","quantity":"2"}` | Rejected or safe mapping error per contract; no silent coercion. |
| `null` item | `packages=[null]` | Rejected when `items` allows objects only. |
| Item with extra field | `{"sku":"BOOK-01","quantity":2,"admin":true}` | Extra field ignored; rejected if `additionalProperties:false` is enforced. |
| Nested object missing field | `destination` omitting `city` | Rejected. |
| Nested object with optional field | `destination` includes valid `apartment` string | Accepted. |
| Nested object omitting optional field | `apartment` omitted | Accepted without missing-field errors. |
| Root optional omitted | `promoCode` omitted | Accepted; no promo applied. |
| `promoCode` is `null` | `"promoCode":null` sent | Rejected if schema allows strings only; allowed only if declared nullable. |
| Empty `promoCode` | `promoCode=""` | Rejected if business rules forbid empty strings. |
| Optional boolean | `fragile` omitted | Business logic explicitly applies default `false`. |
| Description-only change | Description edited | Test whether the model still picks the tool and fills fields accurately. |
| Data authorization | Schema-valid request targeting another tenant | Denied in service; no out-of-scope data returned. |
| Unexpected response field | Service returns quote with debug/secret fields | Blocked or stripped per output contract. |

### Contract-Level Pseudotest

```text
Given: MCP Server exposes tool estimate_shipping
And:   MCP Client has completed initialize

When:  Client calls tools/list
Then:  inputSchema has serviceLevel enum ["STANDARD","EXPRESS"]
And:   packages is an array of objects with required sku and quantity
And:   destination is an object with required countryCode/city/addressLine1
And:   promoCode is not in root required

When:  Client calls estimate_shipping with a valid request,
       without promoCode and without destination.apartment
Then:  Tool executes and returns a valid quote

When:  Client calls with serviceLevel="OVERNIGHT"
Then:  Request is rejected in a controlled manner

When:  Client calls with packages[0].quantity="2"
Then:  Type-invalid request is handled according to validation policy

When:  Client calls for an unauthorized order
Then:  Tool is denied by business authorization even though JSON Schema is valid
```

In hands-on labs, inspect `tools/list` to confirm published fields **actually** match the target rather than merely comparing against a handwritten schema file.

## 11. Version Compatibility When Changing Enums, Arrays, and Optionals

MCP uses a shared contract, yet **it does not automatically make breaking schema changes backward-compatible**. Older clients may cache tool names/schemas, or models/prompts may rely on legacy argument patterns.

| Change to Published Tool | Risk | Mitigation |
| --- | --- | --- |
| Add optional `promoCode` without changing default behavior | Usually low | Still test legacy clients omitting the new field. |
| Make `promoCode` required | High | Legacy clients omit it; keep legacy contract or version tool. |
| Add optional `apartment` to `destination` | Usually low | Preserve handling when absent; test DTO/schema generator. |
| Change `destination` from string to object | High | Legacy requests fail type checks; publish a new tool or explicit adapter. |
| Change `packages` from single object to array | High | All clients sending a single object break. |
| Add `SAME_DAY` to enum | Conditional | Server supports it, yet strict clients or prompts may not; test each group. |
| Rename `EXPRESS` to `FAST` | High | Legacy clients still send the removed value. |
| Change `quantity` calculation or currency unit while keeping type | High semantically | Clients parse responses successfully but miscompute amounts. |
| Switch from allowing extra fields to `additionalProperties:false` | Conditional | Legacy clients may currently send extension metadata. |
| Change `fragile` default from false to true | High business impact | Legacy calls omitting the field receive different behavior. |

For major changes, consider publishing `estimate_shipping_v2` and maintaining an `estimate_shipping` adapter while older clients remain supported. Even for minor changes, test legacy client versions directly against the upgraded server.

Do not run only in-process Java tests and declare compatibility: an MCP Client in another language or a `ChatClient` wired through another SDK may behave differently with updated enums or nested records.

## 12. Hands-On Exercise

You run a Spring AI MCP Server for a delivery scheduling system. Design a `create_delivery_slot` tool accepting:

- `mode`: enum `HOME` or `PICKUP`, required.
- `items`: list of `{"sku": "...", "quantity": ...}` objects, 1 to 20 items, required.
- `address`: object with required `countryCode` and `city`, plus optional `unit`.
- `instructions`: optional string, maximum 200 characters.
- `contact`: object containing required `name` and optional `phone`.

**Tasks:**

1. Write an `object` `inputSchema` with `properties`, level-appropriate `required`, `enum`, `array`/`items`, and length/count constraints.
2. Provide three valid payloads, with at least one omitting `instructions` and `address.unit`.
3. Provide three invalid payloads: unsupported enum, empty list, and missing required field inside a nested object.
4. Propose matching Java `record`/enum types and a `@Tool` method; describe how you will inspect the schema actually published by Spring AI.
5. Analyze the difference between omitted `instructions`, `instructions: null`, and `instructions: ""`.
6. Explain why a tool that **actually books a delivery slot** also requires authorization checks, business confirmation, and duplicate-booking prevention on timeout retries.

**Acceptance criteria:** the schema accurately models all four core concepts (enum, array, nested object, optional); `required` sits at the right levels; Java types and JSON Schema align as verified; and the service never relies on model-generated fields to establish identity or permissions.

## Key Takeaways

For Spring AI MCP tools, **`enum` locks down valid choices**, **`array` and `items` define lists**, **`object` with `properties` models nested structures**, and **`required` specifies which fields cannot be omitted at each level**. **Optional**, **nullable**, **empty**, and **default** carry distinct meanings. Java `@Tool`/`@ToolParam` publish contracts to MCP Clients and `ChatClient`, yet you must verify the live `inputSchema` via `tools/list`, test `tools/call`, and continue enforcing validation and authorization on the server.
