# Differences in Accepted Tool Names, Schemas, and Data Types

> **Scope:** Spring AI **2.1.0**, focusing on how models recognize tools via `name`, read `inputSchema`, and generate JSON arguments. Examples use `@Tool`, `ToolCallback`, `@ToolParam`, and `ToolContext`; provider-specific rules may change across APIs, model versions, and tool calling modes.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why the same `ToolCallback` works with model A yet gets rejected or produces wrong arguments with model B.
2. Name tools consistently and avoid name collisions when combining local tools and MCP.
3. Design a JSON Schema that is clear and simple enough for multiple providers to understand; distinguish **required fields**, **omitted fields**, and **`null` values**.
4. Choose appropriate data types for arguments: strings, numbers, booleans, enums, arrays, objects, dates/times, and currency.
5. Verify both provider compatibility and business rules / access permissions before execution.

## 2. Three Contract Layers in Tool Calling

A user asks, “Does Warehouse A still have 5 units of SKU-01?”. The application uses Spring AI to expose an inventory-checking tool. The model sees the tool **definition** and can request a call by name and JSON, while the **Java application** executes the inventory query.

```text
Java @Tool / ToolCallback
      │ builds ToolDefinition { name, description, inputSchema }
      ▼
Spring AI ChatClient ── converts definition to provider API ──► Model
      ▲                                                          │
      │                                       requests tool_name + JSON
      │                                                          ▼
ToolCallingAdvisor / ToolCallingManager ── resolves name, converts types, invokes Java method
      │
      └── tool result ──► model ──► final answer
```

Three layers must be distinguished:

| Layer | What does it decide? | Compatibility risk |
| --- | --- | --- |
| **Spring AI** | Generates `ToolDefinition` from Java, adapts callbacks into tools, orchestrates results | Duplicate names, generated schema differs from expectation, JSON-to-Java mapping errors |
| **Provider API** | Tool list format, naming rules, supported JSON Schema subset, strict mode | HTTP 400 on invalid name/schema, unsupported features |
| **Specific model** | Whether to call a tool; selecting the tool and generating argument values | Wrong tool choice, missing fields, wrong types even when the API accepted the request |

A “Tool calling: Yes” entry in the Spring AI support table only proves the integration has a tool calling path. It **does not guarantee** that every model from that provider understands every schema, every Java type, or returns accurate arguments.

## 3. Differences in Tool Names

### 3.1. Name Is a Routing Key, Not a Display Label

In Spring AI:

- `@Tool(name = "...")` uses an explicit name; if omitted, it defaults to the Java method name.
- `ToolDefinition.name()` is sent to the model. `ToolCallingManager` relies on the name returned by the model to locate the callback.
- `description` explains **when** and **why** to use the tool; a concise name should still be paired with an accurate description.

Choose a **conservative set of rules for cross-provider portability**:

| Criterion | Convention the application should adopt |
| --- | --- |
| Characters | ASCII letters `a-z`, digits `0-9`, underscore `_` |
| Leading character | Start with a letter |
| Length | No more than 64 characters |
| Naming style | `snake_case`, with verb and object: `lookup_stock_v1` |
| Semantics | Stable name per contract; clearly describe inputs, output, and use cases |
| Uniqueness | No two tools with the same name in a single request's tool set |

This is a **recommended cross-provider convention**, not a mandatory regex enforced by every provider. For instance, some APIs accept hyphens or dots, but using them can reduce portability.

| Name | Assessment | Why |
| --- | --- | --- |
| `lookup_stock_v1` | Recommended | Simple, consistent, contract-versioned |
| `lookupStock` | Usable | Valid on many APIs, though harder to standardize alongside `snake_case` names |
| `Kiểm tra kho` | Avoid | Spaces and Vietnamese diacritics are incompatible with many APIs |
| `stock/check()` | Avoid | Slashes `/` and parentheses may be rejected |
| `lookup_stock_v1` appearing twice | Design error | Name no longer uniquely identifies the callback to invoke |

Per Spring AI 2.1.0 documentation, `ChatClient` checks for duplicate names when merging tools from `.defaultTools(...)` and `.tools(...)` and can throw `IllegalStateException`. If you build a loop directly on `ChatModel` with a manual callback list, do not assume the same check runs automatically; verify unique names before sending the request. With MCP, name prefixing across MCP servers does not automatically resolve every collision with local Java tools.

**Renaming impacts compatibility:** the name returned by the model must match a callback name in the current request. If you replace `lookup_stock_v1` with `lookup_stock_v2`, you must update tests, allowlists, metrics, and any provider settings that select tools by name; do not arbitrarily “relabel” at runtime.

## 4. Schema Is the Contract the Model Reads

Spring AI's `ToolDefinition` consists of `name()`, `description()`, and `inputSchema()`. `inputSchema` is a JSON Schema string describing arguments, usually with a root **object** containing `properties`, `type`, `description`, and `required`. For `@Tool` methods, Spring AI uses `JsonSchemaGenerator` to infer the schema from parameters; `FunctionToolCallback` can also generate a schema from `inputType`.

Example inventory lookup tool:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.tool.ToolContext;

record StockResult(String sku, long available, boolean enough) {}

interface StockService {
    StockResult check(String tenantId, String sku, int units, String warehouseCode);
}

final class StockTools {

    private final StockService stockService;

    StockTools(StockService stockService) {
        this.stockService = stockService;
    }

    @Tool(
        name = "lookup_stock_v1",
        description = "Check available stock quantity for an SKU. " +
                      "Use only when the user asks about stock availability; " +
                      "do not place orders, reserve stock, or modify inventory."
    )
    public StockResult lookupStock(
        @ToolParam(description = "SKU code, e.g. PEN-031")
        String sku,

        @ToolParam(description = "Number of units to check; integer from 1 to 1000")
        Integer units,

        @ToolParam(
            description = "Warehouse code; omit to use the default warehouse",
            required = false
        )
        String warehouseCode,

        ToolContext toolContext
    ) {
        if (sku == null || !sku.matches("[A-Z0-9-]{3,32}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (units == null || units < 1 || units > 1000) {
            throw new IllegalArgumentException("Invalid quantity");
        }

        Object rawTenant = toolContext.getContext().get("tenantId");
        if (!(rawTenant instanceof String tenantId) || tenantId.isBlank()) {
            throw new SecurityException("Missing authenticated tenant");
        }

        return stockService.check(tenantId, sku, units, warehouseCode);
    }
}
```

The Java method must still verify tenant/access permissions on records inside `StockService`. `ToolContext` receives data from the application, **not arguments generated by the model**; never accept `tenantId` from a parameter that could be steered by a prompt.

How to pass tools and context at the caller layer:

```java
String answer = ChatClient.create(chatModel)
    .prompt()
    .user("Does the warehouse have 5 units of PEN-031 in stock?")
    .tools(new StockTools(stockService))
    .toolContext(Map.of("tenantId", authenticatedTenantId))
    .call()
    .content();
```

`ChatClient` in Spring AI 2.1.0 orchestrates the loop via `ToolCallingAdvisor`; calling `ChatModel.call(...)` directly only returns the tool call request, and the application must handle the loop itself when using the low-level API.

### 4.1. Read the Actual Schema Instead of Guessing from the Signature

For the example above, the intended meaning of the inputs can be represented by a **simplified illustrative** schema:

```json
{
  "type": "object",
  "properties": {
    "sku": {
      "type": "string",
      "description": "SKU code, e.g. PEN-031"
    },
    "units": {
      "type": "integer",
      "description": "Number of units to check; from 1 to 1000"
    },
    "warehouseCode": {
      "type": "string",
      "description": "Warehouse code; omit to use the default warehouse"
    }
  },
  "required": ["sku", "units"]
}
```

*This is a conceptual model, not a guarantee of the exact JSON string produced by a specific `JsonSchemaGenerator` version.* You can inspect the actual output with:

```java
ToolCallback[] callbacks = ToolCallbacks.from(new StockTools(stockService));
for (ToolCallback callback : callbacks) {
    ToolDefinition definition = callback.getToolDefinition();
    System.out.println(definition.name());
    System.out.println(definition.inputSchema());
}
```

Include the appropriate imports for `ToolCallback`, `ToolCallbacks`, and `ToolDefinition` in real code. If the generated schema does not satisfy the target API, adjust types/annotations or construct an explicit `ToolDefinition`, then re-test against that provider.

### 4.2. `required`, Omitted, and `null` Mean Three Different Things

Suppose `warehouseCode` is optional:

- **Omitted:** `{"sku":"PEN-031","units":5}` — no `warehouseCode` key.
- **Sending `null`:** `{"sku":"PEN-031","units":5,"warehouseCode":null}` — key present with JSON null value.
- **Sending an empty string:** `{"sku":"PEN-031","units":5,"warehouseCode":""}` — key present as a string; not necessarily equivalent to the two cases above.

In Spring AI, `@ToolParam(required = false)` (or `@Nullable` per the docs) marks an optional parameter. However, a provider may require a different schema representation. For example, **OpenAI function calling in strict mode** requires every field in `properties` to be listed in `required` and `additionalProperties: false` on each object. To express “no value,” strict schemas commonly use a type union like `["string", "null"]`, as follows:

```json
{
  "type": "object",
  "properties": {
    "sku": {"type": "string"},
    "units": {"type": "integer"},
    "warehouseCode": {"type": ["string", "null"]}
  },
  "required": ["sku", "units", "warehouseCode"],
  "additionalProperties": false
}
```

These two schemas are **not equivalent**: the strict schema always includes the `warehouseCode` key, while allowing a `null` value. Do not assume that merely adding `@ToolParam(required = false)` will automatically produce a strict schema meeting OpenAI's requirements. Strict mode and how it is configured depend on the API/provider; inspect the **final payload sent to the provider** rather than inferring from Java annotations.

### 4.3. Descriptions Aid Selection; Schemas Aid Argument Generation

`@Tool(description = "...")` should clearly answer: what the tool does, when to call it, and its scope limits. `@ToolParam(description = "...")` states the format and meaning of each field. These descriptions improve the odds of the model choosing correctly, but they are **not data validators or authorization policies**.

For example, the description “`units` from 1 to 1000” does not guarantee the model will always return a number in that range. Your code must enforce range checks even when strict schema is enabled.

## 5. Differences in Accepted Data Types

Java has a richer type system than JSON. Models typically generate **JSON**, which Spring AI/Jackson then converts into Java parameters. Therefore, you must verify **both JSON Schema expressibility and runtime type conversion**.

| Type at tool boundary | Preferred JSON representation | Pitfalls and handling |
| --- | --- | --- |
| `String`, SKU/ID codes | `"PEN-031"` | Keep IDs as strings, especially if leading zeros exist; validate pattern/length |
| `int`/`Integer`, `long`/`Long` | `5` | JSON integer; do not assume `"5"`, `5.5`, or out-of-range Java values are accepted |
| `double`/`Double` | `12.5` | JSON number; note NaN and Infinity are not valid standard JSON |
| `boolean`/`Boolean` | `true` / `false` | Do not rely on coercion from `"yes"` or `"true"` |
| `enum` | `"AVAILABLE"` | Constrain with `enum` in schema; handle unknown names and casing |
| `List<String>` / `List<DTO>` | `["A","B"]` / `[{"code":"A"}]` | Declare `items`; avoid oversized lists or mixed element types |
| Java `record` / DTO | `{"sku":"PEN-031","units":5}` | Nested fields increase complexity; inspect the actual generated schema |
| `Map<String, Object>` | `{"key":"value"}` | Dynamic keys are hard to constrain and conflict with strict providers; prefer explicit DTOs |
| `Optional<T>` / `@Nullable T` | Missing key or `null` per contract | Evaluate schema generation and Jackson mapping; avoid conflating both cases |
| `LocalDate`, `Instant`, `UUID` | Standard ISO-8601 / UUID string | Specify format explicitly in description; parse, validate timezone and validity yourself |
| `BigDecimal` / currency | Decimal string or integer in minor units | Avoid floating-point rounding; define units and validate strictly |
| `byte[]` / file / image | Do not use directly as arbitrary “image input” | Tool JSON arguments differ from multimodal channels; design resource IDs or dedicated APIs |
| Polymorphic types / `oneOf` / recursive structures | Split into separate tools or flat DTOs if possible | Some providers only support a subset of JSON Schema |

**Counter-example to distinguish:**

```json
{"sku": "PEN-031", "units": 5}
```

is a reasonable argument payload, whereas:

```json
{"sku": 31, "units": "five"}
```

has the wrong expected data types. The conversion layer might sometimes coerce `"5"` into a number depending on Jackson configuration; do not treat that coercion behavior as a compatibility guarantee. Enable strict input validation, return structured errors, and prevent malformed data from reaching business systems.

### Resilient Design for Complex Data

Instead of:

```java
void updateOrder(Map<String, Object> arbitraryPayload);
```

define a DTO/record with concrete fields and bounds:

```java
record OrderLookupRequest(String orderId, String locale) {}
```

For two operations with completely different argument shapes—such as “look up order” and “update address”—create **two separate tools** with their own names, descriptions, permissions, and schemas. Do not build one giant tool with many fields that only make sense under ambiguous conditional branches.

## 6. Why Do Providers Behave Differently?

The table below summarizes **points to check**, without claiming that every model version shares the exact same limits:

| Provider / integration path | Name and schema nuances to watch | What to test with the real model |
| --- | --- | --- |
| **OpenAI Chat Completions / Responses** | Functions have name/parameters; strict mode restricts the JSON Schema subset, requiring full `required` and `additionalProperties: false` | Whether the API rejects the schema; whether valid JSON, enums, and nullables are returned; default strict differences per endpoint |
| **Anthropic Claude** | User tools have `name`, `description`, `input_schema`; API offers strict mode with its own rules and limits | Naming, nested schemas, optional data; distinguishing `tool_use` from final response |
| **Google GenAI / Gemini** | `FunctionDeclaration` and parameter schema per Google API/SDK; specific naming and schema shape limits | Whether complex JSON Schemas are accepted; how tool selection modes `AUTO`, `ANY`, `VALIDATED` affect outcomes |
| **Ollama** | Spring AI provides tool calling integration, but argument adherence depends on the local model and server version | Whether the model actually calls tools; whether JSON has missing fields, wrong types, or repeated calls |
| **Other OpenAI-compatible endpoints** | Using a compatible protocol does not guarantee support for full OpenAI behavior | Test against the live API; never infer full strict/tool calling support from “compatible” |

Spring AI 2.1.0's chat model comparison docs help pick an integration that has a tool calling path; you must still test the exact **model name, version, endpoint, and options** deployed in production.

A common strategy is designing a **minimal common contract**: simple ASCII names; root object schema, shallow nesting, clear primitive types, small enums, short inputs. Only use `$ref`, `oneOf`/`anyOf`, dynamic objects, or complex constraints after verifying them against the target provider.

## 7. Handling Failures in Practice

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| API returns HTTP 400 before calling tool | Invalid name, unsupported schema, malformed strict schema | Log provider error code; capture **redacted definition** sent upstream; simplify schema step by step |
| Model does not call tool | Unclear description, unsupported model, tools missing from request, unsuitable tool choice | Check tools passed to `ChatClient`, model capabilities, prompt, and tool choice config |
| Request calls a non-existent name | Name changed, tool list assembly bug, model hallucinated a name | Compare callback names with model-returned name; reject names outside the allowlist |
| JSON missing fields or wrong types | Model failed schema adherence, wrong `required`, overly complex schema | Inspect `inputSchema` and deserialization; return a handleable error instead of guessing types |
| `null` throws errors in Java | Mismatch between missing key/nullable, Java primitives reject `null` | Use wrapper types when nullable is needed; define defaults in code |
| Tool runs but business result is wrong | Missing tenant/permission check, unvalidated value ranges | Check authorization in service, quantity bounds, valid IDs, and per-resource access |
| Works on provider A but fails on B | Different naming rules, schema subset, different model/endpoint | Run the same test suite on each provider and document specific capabilities |

Never re-execute a tool with side effects just because the model returned invalid JSON in a subsequent step. For state-mutating commands, design idempotency keys, authorization checks, and retry limits in the application.

## 8. Contract Compatibility Testing

Test in three rings, from cheapest to most realistic.

**Ring 1 — Java-level definition check:** retrieve `ToolCallback.getToolDefinition()` and verify unique names, non-empty descriptions, and parseable `inputSchema`; compare fields, `required`, and data types against the predefined contract. This catches regressions when changing annotations, DTOs, or upgrading Spring AI.

**Ring 2 — Type conversion and logic check:** invoke callbacks with JSON inputs representing valid cases, missing fields, `null`, wrong types, out-of-range numbers, unknown enums, extra keys, and very long strings. Verify no path bypasses `ToolContext` permission checks. Use mock services so real systems are not mutated.

**Ring 3 — Specific model/provider test:** send realistic business prompts to each target configuration; confirm the provider accepts the schema, the model picks the right tool name, parameters are valid, the tool is called the expected number of times, the final answer relies on tool output, and a fallback exists when the model does not call a tool.

Example mini-matrix:

| Test case | Expected behavior |
| --- | --- |
| “Are there 5 PEN-031 in stock?” | Selects `lookup_stock_v1`, `sku` as string, `units` as integer 5 |
| “Is PEN-031 in stock?” | Asks for quantity or applies a default rule **explicitly defined by the application** |
| “Check -7 units” | Blocked by `units` validation; does not query inventory |
| Request SKU belonging to another tenant | Service rejects even if the model produced a well-formed JSON shape |
| Strict provider rejects optional schema | Use compatible schema/DTO or a supported API mode; re-verify with tests |
| Model returns an unregistered name | Executes no service whatsoever |

Track separate metrics: **schema accepted rate**, **tool selection accuracy**, **argument validity**, **authorization denial**, and **business success rate**. Do not measure only “whether the model returned an answer.”

## 9. Checklist When Porting Tools to Another Model

1. Verify that the provider and **specific model** support tool calling on the target endpoint.
2. Export every `ToolDefinition` after configuration; verify names, descriptions, schemas, and uniqueness.
3. Use short, stable names without special characters; plan for contract versioning.
4. Keep input DTOs explicit; distinguish missing values, `null`, and empty strings.
5. Avoid dynamic types and complex schemas unless needed; test strict mode before enabling it.
6. Enforce type conversion checks, domain bounds, authorization, tenant isolation, and idempotency in Java/service code.
7. Run the identical scenario suite across models/providers; record results by version.
8. When switching models or upgrading Spring AI, re-run compatibility tests; never extrapolate from an older model.

### Spring AI 2.1 Specifics to Remember

- `@Tool`/`ToolCallback` defines the contract in the application; the provider/model determines schema acceptance and argument quality.
- In the **Spring AI 2.x** architecture, `ToolCallingAdvisor` inside `ChatClient` runs the tool calling loop. The internal `ChatModel` loop from **Spring AI 1.x** has been replaced; do not copy 1.x examples verbatim and assume the loop still runs.
- `Function` bean registration and tool name resolution in Spring AI 1.x differ from 2.x; 2.x favors explicit `ToolCallback`/`@Tool`. Check the upgrade guide before migrating legacy code.

## 10. References and Verification Scope

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `@Tool`, `ToolCallback`, `ToolDefinition`, JSON Schema, `ToolContext`, duplicate names, and execution loops.
- [Spring AI — Chat Model Comparison](https://docs.spring.io/spring-ai/reference/integrations/models/comparison.html): tool calling capability by integration.
- [Spring AI — Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html), [Google GenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/google-genai-chat.html): integration specifics and tool choice options.
- [OpenAI — Function Calling](https://developers.openai.com/api/docs/guides/function-calling), [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs): strict mode and JSON Schema restrictions.
- [Anthropic — Define Tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools), [Strict Tool Use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use): `input_schema` contract and strict validation.
- [Google GenAI SDK — FunctionDeclaration](https://googleapis.github.io/js-genai/release_docs/interfaces/types.FunctionDeclaration.html): naming and parameter structure rules in the SDK.

**Version note:** Content targets Spring AI **2.1.0** (stable at the time of writing, 11/2026). Provider capabilities may change independently of Spring AI; compatibility notes serve as design guidance and must be confirmed with tests for your deployment environment.
