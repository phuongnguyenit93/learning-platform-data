# Building ToolDefinition with a Custom JSON Schema

`ToolDefinition` is the contract Spring AI sends to the model so the model knows what a tool is named, what it is used for, and which parameters must be provided. When a tool has a special input structure, needs specific schema constraints, or cannot be accurately described by a Java method signature, the application can construct a `ToolDefinition` with a custom JSON Schema.

`ToolDefinition` only describes the tool. It does not execute business logic and does not validate runtime data. Execution belongs to `ToolCallback`. Therefore, when building a custom tool, you need to design both parts: a clear schema so the model generates appropriate arguments, and a callback strict enough to validate arguments before invoking the service.

## What Does ToolDefinition Describe?

In Spring AI, `ToolDefinition` has three components:

| Component | Meaning | Impact on Tool Calling |
| --- | --- | --- |
| `name` | Identifier name of the tool | The model uses this name in a tool call; the name must be unique within a request's tool set. |
| `description` | Description of the tool's purpose and usage | Helps the model decide when to call the tool and which tool to choose. |
| `inputSchema` | JSON Schema describing arguments | Guides the model to generate input JSON with the right structure, data types, and required fields. |

`ToolDefinition` is provided by `ToolCallback.getToolDefinition()`. When the model returns a tool call request, Spring AI uses the tool name to resolve the corresponding callback; the callback receives a JSON arguments string and returns a string result to feed back into the conversation loop.

The boundary of responsibilities can be summarized as follows:

- `ToolDefinition`: describes the tool to the model.
- `ToolCallback`: executes the tool in the application.
- Business service: enforces permissions, applies domain rules, and accesses data systems.

The model only proposes the call and arguments. The application is responsible for executing or rejecting that request.

## When Do You Need a Custom JSON Schema?

Spring AI can auto-generate a schema from a method signature, record, or input type of `FunctionToolCallback`. Auto-generation works well for most standard tools. A custom schema is useful when:

- You need nested structures, union types, enums, or specific format constraints.
- The input contract must remain compatible with an existing API or protocol.
- You need exact control over field names, required fields, and descriptions seen by the model.
- The tool definition is generated dynamically from configuration or external metadata.
- The callback is an adapter to a remote service, an MCP server, or a system without a corresponding Java method.
- A simple Java signature cannot fully express the contract required by the provider.

If the schema only has a few simple fields, prefer auto-generation from `inputType` and `@ToolParam`. When using a custom schema, the application must ensure the schema and the callback's parser always stay in sync.

## Building ToolDefinition with the Builder

Spring AI provides `ToolDefinition.builder()` to create the default implementation `DefaultToolDefinition`. Here is an example of an inventory lookup tool taking an SKU code and an optional warehouse code:

```java
import org.springframework.ai.tool.definition.ToolDefinition;

ToolDefinition definition = ToolDefinition.builder()
        .name("lookupInventory")
        .description("Look up the inventory quantity of a product at the specified warehouse. Use when checking order fulfillment availability.")
        .inputSchema("""
                {
                  "type": "object",
                  "properties": {
                    "sku": {
                      "type": "string",
                      "description": "Exact product SKU code, for example SKU-100"
                    },
                    "warehouseCode": {
                      "type": "string",
                      "description": "Warehouse code to look up; omit to use the application's default warehouse"
                    }
                  },
                  "required": ["sku"],
                  "additionalProperties": false
                }
                """)
        .build();
```

`name` and `description` are the information the model uses to identify the tool. `inputSchema` is a JSON Schema string. In the example, `sku` is a required field; `warehouseCode` may be omitted. `additionalProperties: false` states that the schema does not accept properties outside the declared list.

The builder checks and packages the values into a `ToolDefinition`; creating it with the builder does not mean the schema has been validated by the provider or that actual arguments will be valid. Validate the JSON Schema independently and test with the exact model/provider your application uses.

## Important Parts of a JSON Schema

An input schema usually starts with an object, declaring `properties` and a `required` list:

```json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "description": "Order ID, for example ORD-2026-001",
      "pattern": "^ORD-[A-Z0-9-]+$"
    },
    "includeItems": {
      "type": "boolean",
      "description": "Whether to include the list of items in the result"
    },
    "status": {
      "type": "string",
      "enum": ["PENDING", "CONFIRMED", "CANCELLED"]
    }
  },
  "required": ["orderId"]
}
```

Commonly used keywords:

| Keyword | Purpose | Example |
| --- | --- | --- |
| `type` | JSON type of the object or property | `object`, `string`, `integer`, `boolean`, `array` |
| `properties` | Declares valid properties of the object | `sku`, `warehouseCode` |
| `required` | List of field names that must appear | `["sku"]` |
| `description` | Explains the purpose or format of the field | `Exact SKU code` |
| `enum` | Restricts a field to a finite set of values | `PENDING`, `CONFIRMED`, `CANCELLED` |
| `pattern` | Constrains a string with a regular expression | `^ORD-[A-Z0-9-]+$` |
| `minimum`, `maximum` | Numeric bounds | Quantity from 1 to 50 |
| `items` | Schema for array elements | Each element is a string or object |
| `additionalProperties` | Controls fields outside `properties` | `false` to reject undeclared fields if supported by the provider |

### Required, Optional, and Nullable

In JSON Schema, `required` is an array at the object level, not a boolean attribute inside each property. A field that does not appear in the `required` array is optional. Optional is not synonymous with nullable: if a property has `type: "string"`, the value `null` is still invalid when the field is present.

To allow a field to accept a string or `null`, general JSON Schema can use:

```json
{
  "type": ["string", "null"]
}
```

Some providers or strict modes only support a subset of JSON Schema and may require a different representation, such as a union via `anyOf` or requiring every property to be listed in `required`. Consult the endpoint/model documentation and inspect the final schema sent by the integration. Do not assume every JSON Schema keyword is accepted by every provider.

### Schema Must Accurately Describe the Business Contract

The clearer the description, the easier it is for the model to generate correct arguments. Explicitly document ID formats, units, time zones, numeric ranges, enum values, and what omitting a field means. Do not put secrets or authentication credentials into the schema. The schema is data sent to the model provider.

## ToolCallback Executing Against a Custom ToolDefinition

To use a custom schema and control how arguments are parsed, you can implement `ToolCallback`. The following example demonstrates an inventory lookup tool using Jackson:

```java
import java.util.Iterator;
import java.util.Set;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;

public final class InventoryLookupTool implements ToolCallback {

    private static final Set<String> ALLOWED_FIELDS = Set.of("sku", "warehouseCode");

    private final ObjectMapper objectMapper;
    private final InventoryService inventoryService;
    private final ToolDefinition toolDefinition;

    public InventoryLookupTool(
            ObjectMapper objectMapper,
            InventoryService inventoryService) {
        this.objectMapper = objectMapper;
        this.inventoryService = inventoryService;
        this.toolDefinition = ToolDefinition.builder()
                .name("lookupInventory")
                .description("Look up inventory quantity by SKU and optional warehouse code")
                .inputSchema("""
                        {
                          "type": "object",
                          "properties": {
                            "sku": {
                              "type": "string",
                              "description": "Exact SKU code, for example SKU-100",
                              "pattern": "^SKU-[A-Z0-9-]{1,32}$"
                            },
                            "warehouseCode": {
                              "type": "string",
                              "description": "Warehouse code; omit to use the default warehouse"
                            }
                          },
                          "required": ["sku"],
                          "additionalProperties": false
                        }
                        """)
                .build();
    }

    @Override
    public ToolDefinition getToolDefinition() {
        return this.toolDefinition;
    }

    @Override
    public String call(String toolInput) {
        if (toolInput == null || toolInput.isBlank()) {
            throw new IllegalArgumentException("Arguments must not be blank");
        }

        final JsonNode arguments;
        try {
            arguments = this.objectMapper.readTree(toolInput);
        }
        catch (JsonProcessingException ex) {
            throw new IllegalArgumentException("Arguments for lookupInventory are not valid JSON", ex);
        }

        if (arguments == null || !arguments.isObject()) {
            throw new IllegalArgumentException("Arguments must be a JSON object");
        }

        Iterator<String> fieldNames = arguments.fieldNames();
        while (fieldNames.hasNext()) {
            String fieldName = fieldNames.next();
            if (!ALLOWED_FIELDS.contains(fieldName)) {
                throw new IllegalArgumentException("Unsupported property: " + fieldName);
            }
        }

        JsonNode skuNode = arguments.get("sku");
        if (skuNode == null || !skuNode.isTextual() || skuNode.asText().isBlank()) {
            throw new IllegalArgumentException("sku is a required string and must not be blank");
        }

        String sku = skuNode.asText();
        if (!sku.matches("SKU-[A-Z0-9-]{1,32}")) {
            throw new IllegalArgumentException("sku does not match the expected format");
        }

        String warehouseCode = null;
        JsonNode warehouseNode = arguments.get("warehouseCode");
        if (warehouseNode != null) {
            if (!warehouseNode.isTextual() || warehouseNode.asText().isBlank()) {
                throw new IllegalArgumentException("warehouseCode must be a non-blank string when provided");
            }
            warehouseCode = warehouseNode.asText();
        }

        InventorySummary summary = this.inventoryService.findStock(sku, warehouseCode);
        try {
            return this.objectMapper.writeValueAsString(summary);
        }
        catch (JsonProcessingException ex) {
            throw new IllegalStateException("Unable to serialize inventory result to JSON", ex);
        }
    }
}
```

`InventoryService` and `InventorySummary` are business types defined by the application. The example intentionally validates arguments inside the callback even though the schema already specifies `pattern`, required fields, and `additionalProperties`. The schema guides the model and provider; the callback must guard the execution boundary because requests can still be malformed, invoked directly, or come from an integration with different validation levels.

In the example, `call(String toolInput)` receives JSON arguments. `getToolDefinition()` returns the same definition built in the constructor. `getToolMetadata()` has a default implementation in Spring AI; you only need to configure custom metadata when you want to change behavior such as `returnDirect` or the result converter.

## Registering the Callback with ChatClient

You can register the callback as a Spring bean for reuse and dependency injection of required services:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.ai.tool.ToolCallback;

@Configuration(proxyBeanMethods = false)
class InventoryToolConfiguration {

    @Bean
    ToolCallback inventoryLookupTool(
            ObjectMapper objectMapper,
            InventoryService inventoryService) {
        return new InventoryLookupTool(objectMapper, inventoryService);
    }
}
```

Then pass the callback into a request:

```java
String answer = chatClient.prompt()
        .user("Check inventory for product SKU-100 at warehouse HN-01")
        .toolCallbacks(inventoryLookupTool)
        .call()
        .content();
```

When passed directly with `.toolCallbacks(...)`, the tool is attached to that specific request. This approach gives you clear control over which tools are exposed in each conversation flow. Avoid registering broadly privileged callbacks as default tools for every request unless necessary.

## ToolDefinition and ToolMetadata Have Different Roles

`ToolDefinition` holds the information the model sees: name, description, and input schema. `ToolMetadata` holds settings that control how Spring AI processes the callback, such as whether the result is returned straight to the client or sent back to the model for further synthesis.

| Component | What Does It Contain? | Example |
| --- | --- | --- |
| `ToolDefinition` | Public contract for the model | `lookupInventory`, inventory lookup description, schema with `sku` and `warehouseCode`. |
| `ToolMetadata` | Processing control metadata | `returnDirect`, result converter. |
| `ToolCallback` | Execution behavior | Parse JSON, validate arguments, call `InventoryService`, serialize result. |

Do not put authorization logic into `ToolDefinition`. Descriptions and schemas are not security boundaries. The callback and service must authenticate the caller and verify tenant and resource access permissions based on trusted application context.

## Designing an Understandable and Stable Schema

A good schema should follow these principles:

1. **Unique and meaningful tool names:** use a verb and noun, such as `lookupInventory`, `cancelOrder`, `searchCustomers`.
2. **Description clearly states purpose:** explain what the tool does, when to call it, and important limitations.
3. **Specific input field names:** prefer `customerId`, `fromDate`, `warehouseCode` over `value`, `type`, or `arg1`.
4. **Minimal but accurate required fields:** require only truly necessary fields; the model should not have to fabricate values for unavailable data.
5. **Type and domain constraints:** use `enum`, `pattern`, `minimum`, `maximum`, `items` when supported by the provider.
6. **Avoid redundant fields:** do not include `tenantId`, `userId`, API keys, or data obtainable from the authenticated context in the schema.
7. **Keep schema in sync with parser:** every advertised field must have handling rules in the callback; every field used by the callback must be documented.
8. **Check provider compatibility:** models/APIs support JSON Schema to varying degrees; overly complex schemas may be rejected.

If a schema changes across API versions, manage it like a versioned contract. When renaming a field, changing a data type, or altering a field's meaning, update the parser, tests, and tool description together.

## Validating Input and Protecting the Service

JSON Schema does not replace runtime validation. The callback must check:

- Whether the JSON is valid and the root is an object.
- Whether required fields are present and have the right types.
- Whether values match the expected format, limits, and allowed choices.
- Whether undeclared properties are present, if the contract forbids additional properties.
- Whether the resource exists and falls within the user/tenant's permitted scope.
- Whether the operation requires confirmation, idempotency, timeouts, or auditing.

Authentication information such as principal and tenant should be passed via the application's context mechanism rather than asking the model to generate it. If the callback needs `ToolContext`, override `call(String toolInput, ToolContext toolContext)` to receive the context and forward trusted information to the service. Do not log tokens or credentials and never include them in results returned to the model.

## Testing ToolDefinition and the Callback

Test the schema and execution behavior independently before running integration tests with a real model.

### Testing ToolDefinition

```java
ToolDefinition definition = inventoryLookupTool.getToolDefinition();

assertThat(definition.name()).isEqualTo("lookupInventory");
assertThat(definition.description()).isNotBlank();
assertThat(definition.inputSchema()).contains("\"required\": [\"sku\"]");
assertThat(definition.inputSchema()).contains("warehouseCode");
```

In addition to string assertions, parse the schema with a JSON library and use a JSON Schema validator compatible with the dialect/schema required by your provider to verify valid and invalid examples.

### Testing the Callback

```java
String result = inventoryLookupTool.call("""
        {"sku":"SKU-100","warehouseCode":"HN-01"}
        """);

assertThat(result).contains("SKU-100");
verify(inventoryService).findStock("SKU-100", "HN-01");
```

Important test cases:

| Test Case | Expected Result |
| --- | --- |
| Valid JSON with `sku` | Callback invokes service with the correct SKU. |
| `warehouseCode` omitted | Callback passes `null` so the service uses the default warehouse per contract. |
| Missing `sku` | Callback rejects before calling the service. |
| `sku` wrong type or invalid format | Callback rejects the input. |
| Non-object JSON or malformed JSON | Callback returns a controlled input error. |
| Extra property outside schema | Callback rejects the unsupported property. |
| Service timeout or data not found | Error is handled per application contract without leaking stack traces. |
| User lacks permission for warehouse | Service rejects even when JSON is valid. |

Integration tests with a real or mock model can confirm the provider accepts the schema and generates valid tool calls. However, unit tests on the callback remain essential because validation and authorization logic must be correct even without a model involved.

## Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Model does not call the tool | Unclear name/description or tool not attached to request | Improve description, verify `.toolCallbacks(...)` and model tool-calling capability. |
| Provider rejects schema | Using keywords or structures unsupported by the endpoint | Check the provider's JSON Schema dialect and limits; simplify the schema if needed. |
| Model sends wrong field names | Schema and parser out of sync or ambiguous field names | Use one canonical name in schema, examples, and parser; test with actual JSON. |
| Callback not found | `name` does not match tool call name or collides with another callback | Ensure unique names in the tool set and keep names stable. |
| Valid JSON still passes bad data to service | Relying solely on schema without runtime checks | Validate types, formats, limits, and domain rules in callback/service. |
| Result not understood by model | Output too large, unstructured, or full of unnecessary data | Return minimal DTO/JSON with clear fields and status. |

## Implementation Workflow

1. Define the input contract that the model needs to see.
2. Write the JSON Schema and validate it independently.
3. Create `ToolDefinition` with name, description, and schema.
4. Implement `ToolCallback` to parse, validate, and invoke the service.
5. Register the callback at the appropriate request scope using `.toolCallbacks(...)`.
6. Test the schema, valid/invalid inputs, service errors, and access permissions.
7. Run integration tests with the target model/provider to confirm the schema is accepted and the model calls the tool correctly.
8. Monitor errors, execution duration, and callback results in production.

By separating definition from execution, the application can evolve the JSON Schema without rewriting the entire service structure, as long as the callback continues to satisfy the new contract. `ToolDefinition` helps the model understand how to call the tool; `ToolCallback` and the service ensure the call is validated and executed properly in the application.

## References

- [Spring AI 1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 1.0.x API — ToolDefinition](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/definition/ToolDefinition.html)
- [Spring AI 1.0.x API — ToolCallback](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/tool/ToolCallback.html)
- [JSON Schema — Object](https://json-schema.org/understanding-json-schema/reference/object)
- [JSON Schema — Types](https://json-schema.org/understanding-json-schema/reference/type)
