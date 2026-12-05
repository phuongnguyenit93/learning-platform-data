# Injecting Wrong-Type Arguments, Missing Fields, and Non-Existent Tools

> **Chapter:** Integration Testing and Failure Scenarios  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI implements the Model Context Protocol (MCP) so AI applications can use tools, resources, and prompts under a unified contract. When `ChatClient` selects a tool, model-generated arguments may omit fields, use the wrong types, or reference a tool name that is no longer registered. Other MCP Clients can also send requests directly without going through a model. To build reliable systems, you must **inject faults deliberately** and prove the server rejects properly, causes zero side effects, leaks no information, and leaves other MCP sessions intact.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `tools/call.params` errors at the JSON-RPC layer, `inputSchema` validation errors, and business errors after a tool is selected.
2. Build test datasets for **wrong-type**, **missing required field**, `null`, extra-field, and out-of-range arguments.
3. Inject calls with a **non-existent tool name**, distinguishing them from an unsupported JSON-RPC `method`.
4. Read `tools/list` to verify the published schema and run contract tests via a real MCP Client.
5. Use Spring AI `@McpTool` and `@McpToolParam` combined with business validation without expecting models to always produce valid inputs.
6. Distinguish JSON-RPC `error` from `CallToolResult.isError`, avoiding hardcoding that all errors share the same code.
7. Write JUnit 5 parameterized tests, fake repositories/counters, and assertions proving **zero I/O or side effects** when requests are rejected.
8. Test over STDIO and Streamable HTTP; clarify differences between MCP 2025 and MCP 2026.
9. Integrate `ChatClient` using a fake/stub model to generate reproducible faults instead of relying on stochastic live LLM output.
10. Set acceptance criteria for error classification, security, compatibility, stability, and observability before release.

## 1. Why Faults Must Be Injected at the Tool-Calling Boundary

A happy path may look like this:

~~~text
User asks for shipping fee
    ↓
ChatClient + model picks quote_shipping
    ↓
MCP Client sends tools/call
    ↓
MCP Server selects handler, validates args
    ↓
Business service computes fee
    ↓
Successful CallToolResult
    ↓
ChatClient answers using the result
~~~

Testing only valid arguments does not reveal what the system does when a model:

- Sends `"weightGrams": "1000"` instead of a JSON number.
- Omits `postalCode` completely.
- Sends `"express": null` when the schema only allows Boolean.
- Calls `quote_shippings` instead of `quote_shipping`.
- Calls a tool name that used to exist before the server updated its catalog.

A lenient server might coerce types silently, substitute broken defaults, throw `NullPointerException`, or execute an action before spotting the error. A lenient client might receive an error message and misinterpret it as a successful result.

~~~mermaid
flowchart TD
    A["Faulty tools/call request"] --> B{"Valid JSON-RPC envelope?"}
    B -- "No" --> C["Protocol / request error"]
    B -- "Yes" --> D{"Tool name registered and authorized?"}
    D -- "No" --> E["Unknown tool / permission denied"]
    D -- "Yes" --> F{"Arguments pass schema & validation?"}
    F -- "No" --> G["Validation failure"]
    F -- "Yes" --> H["Execute handler"]
    H --> I{"Business logic succeeds?"}
    I -- "No" --> J["Tool execution error"]
    I -- "Yes" --> K["Contract result"]
    C --> L["Zero side effects"]
    E --> L
    G --> L
~~~

**The top quality invariant:** for invalid inputs at validation or non-existent tool names, no business action may execute, even if the outward error message looks reasonable.

## 2. Creating a Sample Tool with a Clear Contract

This lesson uses the `quote_shipping` tool to estimate shipping fees—creating no orders, sending no emails, and persisting no data.

### 2.1. Target InputSchema

~~~json
{
  "type": "object",
  "properties": {
    "postalCode": {
      "type": "string",
      "pattern": "^[0-9]{5}$",
      "minLength": 5,
      "maxLength": 5,
      "description": "Five-digit postal code"
    },
    "weightGrams": {
      "type": "integer",
      "minimum": 1,
      "maximum": 30000,
      "description": "Weight in grams"
    },
    "express": {
      "type": "boolean",
      "description": "Use express shipping"
    }
  },
  "required": ["postalCode", "weightGrams"],
  "additionalProperties": false
}
~~~

**Application contract:**

- `postalCode` is a **five-digit string**, not an integer. `01234` has a leading zero, so storing it as a number loses information.
- `weightGrams` is an **integer from 1 to 30,000**.
- `express` is an **optional Boolean**, defaulting to `false` when omitted.
- No fields outside `postalCode`, `weightGrams`, `express` are accepted.
- Do not coerce `"1000"` into 1000 or `"false"` into Boolean.
- `null` differs from an omitted field; since the schema does not declare `null`, `null` is invalid.

These constraints are chosen by the **example application**, not a universal rule for all MCP tools.

### 2.2. Valid Calls

~~~json
{
  "jsonrpc": "2.0",
  "id": 101,
  "method": "tools/call",
  "params": {
    "name": "quote_shipping",
    "arguments": {
      "postalCode": "01234",
      "weightGrams": 1000,
      "express": false
    }
  }
}
~~~

Another valid call because `express` is optional:

~~~json
{
  "jsonrpc": "2.0",
  "id": 102,
  "method": "tools/call",
  "params": {
    "name": "quote_shipping",
    "arguments": {
      "postalCode": "01234",
      "weightGrams": 1000
    }
  }
}
~~~

If the service policy defaults `express = false`, both calls must return the same fee calculation. This serves as a **positive control** verifying the test suite does not accidentally fail every request.

### 2.3. Publishing the Schema via `tools/list`

On an MCP Server using the 2025-06-18 line, the client can call:

~~~json
{
  "jsonrpc": "2.0",
  "id": 100,
  "method": "tools/list",
  "params": {}
}
~~~

Illustrative response excerpt:

~~~json
{
  "jsonrpc": "2.0",
  "id": 100,
  "result": {
    "tools": [
      {
        "name": "quote_shipping",
        "description": "Estimate shipping fee",
        "inputSchema": {
          "type": "object",
          "properties": {
            "postalCode": {"type": "string", "pattern": "^[0-9]{5}$"},
            "weightGrams": {"type": "integer", "minimum": 1, "maximum": 30000},
            "express": {"type": "boolean"}
          },
          "required": ["postalCode", "weightGrams"],
          "additionalProperties": false
        }
      }
    ]
  }
}
~~~

In integration tests, **never assume the annotation-generated schema matches the sample verbatim**. Actually call `tools/list`, locate the tool by `name`, and inspect `required`, data types, constraints, and extension fields generated by the SDK.

An MCP tool catalog may support pagination; tests must traverse all pages whenever the server returns `nextCursor`. A test checking only the first page of a multi-page catalog might falsely conclude a tool is missing.

## 3. Distinguishing Wrong Types, Missing Fields, and Null

JSON has distinct types: string, number, Boolean, object, array, and null.

### 3.1. Wrong Type

~~~json
{
  "postalCode": "01234",
  "weightGrams": "1000",
  "express": false
}
~~~

`"1000"` is a **JSON string**, not an integer. A tool with Java parameter `Integer weightGrams` may be coerced by a JSON binder depending on config; therefore, seeing the Java method receive `1000` is not proof that the schema was enforced properly.

Another variant:

~~~json
{
  "postalCode": 1234,
  "weightGrams": 1000,
  "express": "false"
}
~~~

Here both `postalCode` and `express` have the wrong types.

### 3.2. Missing Required Field

~~~json
{
  "weightGrams": 1000,
  "express": false
}
~~~

`postalCode` is absent; per `required`, the request is invalid. Never silently fill in a default postal code and compute a fee.

An independent case:

~~~json
{
  "postalCode": "01234"
}
~~~

`weightGrams` is absent; the server must not turn it into `0` or `1` via Java primitive defaults.

### 3.3. Explicit Null

~~~json
{
  "postalCode": "01234",
  "weightGrams": null,
  "express": null
}
~~~

`required` checks only for field **presence**; a `null` value must still satisfy `type`. The schema above does not allow `null`, so both `weightGrams` and `express` receiving `null` fail validation.

**Optional does not mean nullable.** `express` may be omitted, yet it is not permitted to be `null`. If an app intends to allow both, design the schema explicitly and test matching semantics.

### 3.4. Valid Type, Invalid Value

~~~json
{
  "postalCode": "12AB4",
  "weightGrams": -5,
  "express": true
}
~~~

`postalCode` is a string and `weightGrams` is a number, yet they violate `pattern` and `minimum`.

Test both **schema validation** and **domain validation**. For example, a fee exceeding internal financial limits is a business error even when JSON types are valid.

## 4. Fault Matrix for Arguments

For the `quote_shipping` tool:

| Code | `arguments` Payload | Fault Condition | Expectation |
| --- | --- | --- | --- |
| T1 | `{"postalCode":"01234","weightGrams":1000}` | Valid | Succeeds, `express=false` |
| T2 | `{"postalCode":"01234","weightGrams":1000,"express":true}` | Valid | Succeeds, returns express fee |
| W1 | `{"postalCode":"01234","weightGrams":"1000"}` | String instead of integer | Rejected, no fee calculated |
| W2 | `{"postalCode":1234,"weightGrams":1000}` | Number instead of string | Rejected |
| W3 | `{"postalCode":"01234","weightGrams":1000,"express":"false"}` | String instead of Boolean | Rejected |
| W4 | `{"postalCode":"01234","weightGrams":true}` | Boolean instead of integer | Rejected |
| W5 | `{"postalCode":"01234","weightGrams":[1000]}` | Array instead of integer | Rejected |
| W6 | `{"postalCode":{"value":"01234"},"weightGrams":1000}` | Object instead of string | Rejected |
| W7 | `{"postalCode":"01234","weightGrams":1.5}` | Non-integer number | Rejected |
| W8 | `{"postalCode":"01234","weightGrams":0}` | Below minimum | Rejected |
| W9 | `{"postalCode":"01234","weightGrams":30001}` | Above maximum | Rejected |
| W10 | `{"postalCode":"12AB4","weightGrams":1000}` | Fails pattern | Rejected |
| W11 | `{"postalCode":"","weightGrams":1000}` | Empty string | Rejected |
| W12 | `{"postalCode":"01234","weightGrams":1000,"role":"admin"}` | Extra field outside schema | Rejected if contract is strict |
| M1 | `{"weightGrams":1000}` | Missing postalCode | Rejected |
| M2 | `{"postalCode":"01234"}` | Missing weightGrams | Rejected |
| M3 | `{}` | Missing both | Rejected |
| M4 | `{"postalCode":"01234","weightGrams":null}` | Null instead of integer | Rejected |
| M5 | `{"postalCode":null,"weightGrams":1000}` | Null instead of string | Rejected |
| M6 | `{"postalCode":"01234","weightGrams":1000,"express":null}` | Null on optional field | Rejected per sample schema |

### 4.1. Do Not Mask Two Faults in One Test

If a payload breaks three fields at once, rejection proves only that **at least one** rule fired. To verify each constraint individually, maintain single-fault cases like W1–W12 and M1–M6.

Afterwards you can add **combined faults** such as:

~~~json
{
  "postalCode": null,
  "weightGrams": "999999999999999999999999",
  "express": ["true"],
  "role": "ADMIN"
}
~~~

Never replace single-cause tests with one compound payload.

### 4.2. JSON Numbers and Java Numeric Conversion

JSON Schema distinguishes `integer` and `number` by **numeric value**. Some JSON Schema validators treat `1000.0` as mathematically integral, whereas Jackson's `JsonNode.isIntegralNumber()` is true only for integral numeric nodes.

If an application wants to reject `1000.0` notation even though its value equals 1000, that is an **extra application-boundary rule** that must be documented and tested explicitly—never claim standard JSON Schema always rejects that notation.

Conversely, `1.5` definitely fails `type: integer`. Tests should use unambiguous values when verifying JSON Schema compliance.

### 4.3. Watch Out for Overflow and Precision

Payloads like:

~~~json
{
  "postalCode": "01234",
  "weightGrams": 999999999999999999999999
}
~~~

must be rejected safely rather than wrapping into negative or truncated values when cast to Java `int`. Check `minimum` and `maximum` **before** narrowing conversions, and use decoders/validators with bounded numeric precision.

### 4.4. Duplicate JSON Keys

A payload with two `weightGrams` keys:

~~~json
{
  "postalCode": "01234",
  "weightGrams": 1000,
  "weightGrams": "1000"
}
~~~

may be handled differently across JSON parsers (first-wins vs. last-wins). Where strict security is required, consider enabling duplicate-key detection at the boundary parser. Tests should guarantee a gateway and tool service never see two different values.

This is a **parsing/normalization issue**, not purely schema validation; never pass a Java `Map` that has already lost duplicate keys and assume you tested it.

## 5. Injecting Non-Existent Tool Names

MCP has the `tools/call` **method**, and inside the request sits the **tool name** `params.name`. Never confuse the two.

### 5.1. Unknown Tool Name

~~~json
{
  "jsonrpc": "2.0",
  "id": 201,
  "method": "tools/call",
  "params": {
    "name": "quote_shippings",
    "arguments": {
      "postalCode": "01234",
      "weightGrams": 1000
    }
  }
}
~~~

`tools/call` is a valid RPC method, yet `quote_shippings` is not registered.

MCP Tools specs illustrate a **JSON-RPC protocol error** with `code: -32602` for an unknown tool. Illustrative example:

~~~json
{
  "jsonrpc": "2.0",
  "id": 201,
  "error": {
    "code": -32602,
    "message": "Unknown tool: quote_shippings"
  }
}
~~~

**Never hardcode exact message strings across all SDKs.** Verify against your locked server version; an implementation may format messages differently or use an equivalent contract error classification. At minimum, ensure an unknown name **executes no tool whatsoever** and never returns a fake success.

### 5.2. Unknown JSON-RPC Method vs. Unknown Tool

The request below has an unsupported **method**:

~~~json
{
  "jsonrpc": "2.0",
  "id": 202,
  "method": "tools/calls",
  "params": {
    "name": "quote_shipping",
    "arguments": {
      "postalCode": "01234",
      "weightGrams": 1000
    }
  }
}
~~~

This differs from an invalid `params.name`. JSON-RPC typically returns `-32601 Method not found` for an unregistered method.

Never write an "unknown tool" test by changing `method` to `tools/calls`; that only exercises the JSON-RPC router, **not the tool registry**.

### 5.3. Tool Name Variants to Test

| Code | `params.name` | Expectation |
| --- | --- | --- |
| U1 | `quote_shipping` | Found |
| U2 | `quote_shippings` | Unknown tool |
| U3 | `Quote_Shipping` | Must not fold case if contract is case-sensitive |
| U4 | `quote_shipping ` | Must not silently trim if contract disallows it |
| U5 | `""` | Invalid/unknown name, handler not called |
| U6 | `null` | Invalid request params |
| U7 | Missing `name` | Invalid request params |
| U8 | `123` | Wrong type for `name` |
| U9 | `"refund_payment"` unregistered in test server | Unknown tool, no downstream call |
| U10 | Old tool name after rename/redeploy | Unknown tool; client must refresh discovery |
| U11 | Registered tool name yet caller lacks permission | Authorization denial; **never logged as unknown tool** in audit |
| U12 | Extremely long name or control characters | Safe rejection, bounded size/logs |

Depending on anti-enumeration policy, the caller response may hide whether a forbidden tool exists. Still, server-side audit logs must distinguish **unknown target** from **known-but-forbidden** for investigations.

### 5.4. Tool Catalogs Can Change

If a client caches `tools/list` and the server deletes or renames a tool, calling the old name can fail. That is a contract/versioning failure, never a license to auto-fallback to another side-effecting tool.

When the server supports `notifications/tools/list_changed` or the active revision's cache/discovery mechanism, the client can refresh the list. However, **refreshing the catalog does not grant permission** to invoke tools whose access rules changed; the server must enforce authorization on every invocation.

## 6. Request Envelope Errors vs. Arguments Errors

Beyond tool names and business fields, faults can hit the JSON-RPC envelope itself:

| Code | Fault | Meaning |
| --- | --- | --- |
| P1 | Malformed JSON text | JSON cannot be parsed |
| P2 | `jsonrpc` other than `"2.0"` | Wrong JSON-RPC envelope version |
| P3 | Missing `method` | Invalid JSON-RPC request |
| P4 | `method` is `tools/calls` | Method not found |
| P5 | `params` is array instead of object | Invalid `tools/call` shape |
| P6 | Missing `params.name` | Invalid `CallToolRequest` structure |
| P7 | `params.arguments` is string instead of object | Invalid arguments structure |
| P8 | `params.arguments` omitted when tool requires fields | Rejected at request/schema validation per version |
| P9 | Wrong type for JSON-RPC `id` | Invalid request/ID semantics |
| P10 | Message exceeds size limit | Rejected before processing, no OOM |

**Layer separation:** unparseable JSON typically yields JSON-RPC Parse error `-32700`; invalid request structures yield `-32600 Invalid Request` or `-32602 Invalid params` depending on where the error lies; unknown JSON-RPC methods yield `-32601`. HTTP transport or authentication failures may be blocked before JSON-RPC, so responses need not carry a JSON-RPC body.

Never hardcode assertions that **every** P-group failure returns HTTP `400`. STDIO has no HTTP status; Streamable HTTP introduces handshake, header, and transport rules.

### 6.1. Optional `CallToolRequest` Fields vs. Required Tool Fields

Some tools accept no arguments or `arguments: {}`. Omitting `arguments` may be treated as an empty object by some SDK versions.

However, **`quote_shipping`** requires `postalCode` and `weightGrams`, so the request must still be rejected if they are absent. Anchor assertions on the **registered contract**, rather than claiming every MCP call must always send a populated arguments object.

### 6.2. Do Not Assert Concrete Response Shapes Without Knowing the Version

In MCP 2025-06-18, a successful Tool Call result typically carries `result.content` and optional `result.isError`. In MCP 2026-07-28, a complete result on the **wire** may carry `resultType: "complete"` and require protocol `_meta` fields.

The illustrative JSON snippets above use **legacy request** style for readability. When testing a modern server, use an MCP Client SDK producing proper per-request `_meta`, capabilities, and protocol version; otherwise, a metadata failure may fire **before** the argument fault you intended to inject.

**Never leave `_meta` missing in a "wrong argument type" test**: you will not know which check actually failed.

## 7. Protocol Errors vs. Tool Execution Errors

The MCP specification separates two key error paths:

1. **JSON-RPC error**: for request/protocol issues such as unknown tools and malformed requests.
2. **Tool execution error**: a `tools/call` handled as a tool invocation that failed, reported via `result.isError: true` so the client/model can understand and recover.

### 7.1. Tool Execution Error Example

~~~json
{
  "jsonrpc": "2.0",
  "id": 301,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "INVALID_WEIGHT: weightGrams must be between 1 and 30000"
      }
    ],
    "isError": true
  }
}
~~~

This illustrates a **handler-level domain/validation error**, not proof that every JSON Schema violation must return this exact shape.

### 7.2. Why a Wrong-Type Error Can Take Two Paths

A request with `weightGrams: "1000"` can be blocked:

- **Before the handler** by the `CallToolRequest`/`inputSchema` validator, producing a protocol error.
- **During binding/handler** when the SDK coerces types or the service detects invalid input; depending on framework, this may become `CallToolResult.isError`.
- **Before MCP altogether** if HTTP auth, Content-Type, or transport is invalid, producing an HTTP/transport error.

Therefore maintain **two kinds of assertions**:

- **General invariants:** no success, no business action executed, safe error, server session stays healthy.
- **Version/build-pinned contract:** JSON-RPC error vs. `isError`, error codes, and minimum content per actual policy.

Once you lock the Spring AI/MCP Java SDK version, contract tests should **pin down** the exact chosen error representation; do not leave assertions loose forever if the product commits to a specific error contract.

### 7.3. Spring AI `@McpTool` Exception Behavior

In published Spring AI MCP Server Annotations docs (current lines), a `RuntimeException` thrown by an `@McpTool` method may be converted into a tool-error result visible to the model; declared checked exceptions may propagate outward, and protocol `McpError` exceptions are handled distinctly.

This means:

- Never throw raw exceptions containing secrets, SQL, internal IPs, or stack traces to the model.
- Never use `NullPointerException` as a "validation strategy".
- Actively map validation/domain failures to controlled messages.
- Never assume a checked exception maps to a fixed JSON-RPC code.
- Failures caught **before method invocation** may bypass method-level exception handlers.

Exact mechanics depend on Spring AI and MCP SDK versions; **measure with integration tests** instead of inferring from plain Java unit tests.

### 7.4. Clients Must Distinguish Error Layers

Pseudocode:

~~~text
call tools/call
if HTTP 401 or 403:
    authentication/authorization failure
else if JSON-RPC error:
    protocol/request failure
else if result.isError == true:
    tool execution failure
else:
    validate content/structuredContent
    return success
~~~

Never treat `isError=true` as a successful business value. Never inject raw JSON-RPC error text directly into prompts as verified data. An unknown tool usually requires fixing configuration/discovery, **not** infinite retries.

## 8. Spring AI: Declaring a Tool with Required Parameters

Example using the Spring AI MCP Server Annotations layer:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.stereotype.Component;

// Import @McpTool and @McpToolParam matching your Spring AI
// MCP Server Annotations package/version.

@Component
public class ShippingTools {

    private final AtomicInteger businessInvocations =
            new AtomicInteger();

    @McpTool(
        name = "quote_shipping",
        description = "Estimate shipping fee")
    public String quoteShipping(
            @McpToolParam(
                description = "Five-digit postal code",
                required = true)
            String postalCode,

            @McpToolParam(
                description = "Weight in grams",
                required = true)
            Integer weightGrams,

            @McpToolParam(
                description = "Use express shipping",
                required = false)
            Boolean express) {

        // Additional semantic validation: never assume binder is always strict.
        if (postalCode == null
                || !postalCode.matches("[0-9]{5}")) {
            throw new IllegalArgumentException(
                    "INVALID_POSTAL_CODE");
        }
        if (weightGrams == null
                || weightGrams < 1
                || weightGrams > 30000) {
            throw new IllegalArgumentException(
                    "INVALID_WEIGHT");
        }

        businessInvocations.incrementAndGet();

        boolean fast = Boolean.TRUE.equals(express);
        int baseFee = 15000;
        int weightFee = (weightGrams + 999) / 1000 * 3000;
        int expressFee = fast ? 10000 : 0;

        return "VND " + (baseFee + weightFee + expressFee);
    }

    public int invocationCountForTest() {
        return businessInvocations.get();
    }
}
~~~

**This is an integration skeleton**, not a standalone Java project. `@McpTool` and `@McpToolParam` come from the matching Spring AI/MCP SDK annotation module; imports, auto-registration, and type conversion depend on dependency versions. For production to match the Section 2 schema:

1. Enable/verify the scanner matching your server type.
2. Inspect the actual `tools/list[].inputSchema`.
3. Configure a JSON Schema validator at the raw arguments boundary if strict types and `additionalProperties=false` are needed.
4. Check domain rules before any I/O or side effect.
5. Check caller/tenant permissions independently of arguments.
6. Test real tool invocations over SDK/transport, not just calling `quoteShipping(...)` in Java.

### 8.1. Why Use `Integer` and `Boolean` Instead of `int`/`boolean`?

In many Java frameworks, a missing field defaults primitives to `0`/`false`. When `weightGrams` is required, `Integer` lets the method detect null if invoked directly.

However, **nullable Java parameters do not guarantee strict binding**. If a binder coerces `"1000"` into `1000`, the method still sees `Integer 1000`, so schema-level negative tests are still mandatory. For optional `Boolean express`, the method distinguishes omitted (null) from explicit true/false per business logic.

### 8.2. Increment Counters After Validation

`businessInvocations` increments **after** input checks; invalid arguments must leave the count unchanged.

In production test suites, observe a **fake domain service or repository spy** rather than relying solely on a handler counter. If a counter sits after an external API call, tests could pass even though side effects already fired.

## 9. Validation at the Raw JSON Layer: An SDK-Independent Example

To catch wrong types **before Java binders coerce values**, inspect `JsonNode` or use a real JSON Schema validator at the boundary. The snippet below illustrates **strict application policy** on raw JSON and does not claim to be a complete JSON Schema Draft 2020-12 implementation.

~~~java
import java.util.Iterator;
import java.util.Set;

import com.fasterxml.jackson.databind.JsonNode;

record QuoteInput(
        String postalCode,
        int weightGrams,
        boolean express) {}

public final class QuoteArgumentsValidator {

    private static final Set<String> ALLOWED =
            Set.of("postalCode", "weightGrams", "express");

    public QuoteInput validate(JsonNode args) {

        if (args == null || !args.isObject()) {
            throw new IllegalArgumentException(
                    "ARGUMENTS_MUST_BE_OBJECT");
        }

        Iterator<String> names = args.fieldNames();
        while (names.hasNext()) {
            if (!ALLOWED.contains(names.next())) {
                throw new IllegalArgumentException(
                        "UNKNOWN_ARGUMENT");
            }
        }

        JsonNode postal = args.get("postalCode");
        if (postal == null
                || !postal.isTextual()
                || !postal.textValue().matches("[0-9]{5}")) {
            throw new IllegalArgumentException(
                    "INVALID_POSTAL_CODE");
        }

        JsonNode weight = args.get("weightGrams");
        if (weight == null
                || !weight.isIntegralNumber()
                || !weight.canConvertToInt()
                || weight.intValue() < 1
                || weight.intValue() > 30000) {
            throw new IllegalArgumentException(
                    "INVALID_WEIGHT");
        }

        JsonNode express = args.get("express");
        if (express != null && !express.isBoolean()) {
            throw new IllegalArgumentException(
                    "INVALID_EXPRESS");
        }

        return new QuoteInput(
                postal.textValue(),
                weight.intValue(),
                express != null && express.booleanValue());
    }
}
~~~

### 9.1. Responsibilities of Raw JSON Validation

- Rejects `"1000"` as textual rather than integer.
- Rejects `"false"` as textual rather than Boolean.
- Rejects missing fields via `args.get(...) == null`.
- Rejects explicit JSON null because `NullNode` fails `isTextual`/`isIntegralNumber`/`isBoolean`.
- Rejects extra `role` or `tenantId`.
- Rejects overflow before converting to Java `int`.
- Rejects objects/arrays in scalar slots.
- Separates parsing from business side effects.

### 9.2. Clear Limitations

A hand-written validator like this risks **drifting from `inputSchema`** if the published schema changes while code does not. In production, prefer:

- A single authoritative JSON Schema source with a compliant validation library.
- Checking the actual generated schema from `tools/list`.
- Contract tests comparing schema against server behavior.
- Adding business validation after schema validation.
- Checking duplicate JSON keys in the parser when needed.
- Never assuming `isIntegralNumber()` matches every `type: integer` semantic in JSON Schema.

The snippet intentionally enforces a **stricter** numeric contract at the Jackson boundary; if clients are allowed to send `1000.0` per JSON Schema, update both the policy and tests to align.

## 10. JUnit 5 Unit Tests

Unit tests verify the pure validator before booting MCP transport.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.*;

class QuoteArgumentsValidatorTest {

    private final ObjectMapper mapper = new ObjectMapper();
    private final QuoteArgumentsValidator validator =
            new QuoteArgumentsValidator();

    private JsonNode json(String source) throws Exception {
        return mapper.readTree(source);
    }

    @Test
    void acceptsRequiredFieldsAndDefaultsExpressToFalse()
            throws Exception {

        QuoteInput result = validator.validate(json(
            "{\"postalCode\":\"01234\",\"weightGrams\":1000}"
        ));

        assertEquals("01234", result.postalCode());
        assertEquals(1000, result.weightGrams());
        assertFalse(result.express());
    }

    @Test
    void acceptsExplicitBoolean() throws Exception {
        QuoteInput result = validator.validate(json(
            "{\"postalCode\":\"01234\","
            + "\"weightGrams\":1000,\"express\":true}"
        ));
        assertTrue(result.express());
    }

    @ParameterizedTest
    @ValueSource(strings = {
        "{\"postalCode\":\"01234\",\"weightGrams\":\"1000\"}",
        "{\"postalCode\":1234,\"weightGrams\":1000}",
        "{\"postalCode\":\"01234\",\"weightGrams\":true}",
        "{\"postalCode\":\"01234\",\"weightGrams\":1.5}",
        "{\"postalCode\":\"01234\",\"weightGrams\":30001}",
        "{\"postalCode\":\"01234\",\"weightGrams\":0}",
        "{\"postalCode\":\"01234\",\"weightGrams\":1000,\"express\":\"false\"}",
        "{\"postalCode\":\"01234\",\"weightGrams\":1000,\"express\":null}",
        "{\"postalCode\":\"01234\",\"weightGrams\":1000,\"role\":\"ADMIN\"}",
        "{\"weightGrams\":1000}",
        "{\"postalCode\":\"01234\"}",
        "{}",
        "{\"postalCode\":null,\"weightGrams\":1000}",
        "{\"postalCode\":\"01234\",\"weightGrams\":null}"
    })
    void rejectsMalformedArguments(String input)
            throws Exception {

        assertThrows(
                IllegalArgumentException.class,
                () -> validator.validate(json(input)));
    }

    @Test
    void rejectsNonObjectArguments() throws Exception {
        assertThrows(IllegalArgumentException.class,
                () -> validator.validate(json("[]")));
        assertThrows(IllegalArgumentException.class,
                () -> validator.validate(json("\"hello\"")));
    }
}
~~~

These tests require JUnit Jupiter and `junit-jupiter-params` compatible with your build. They are not MCP integration tests because they **do not invoke a real `tools/call`**.

### 10.1. What Unit Tests Cannot Prove Alone

Calling directly:

~~~java
new ShippingTools().quoteShipping("01234", 1000, false);
~~~

does not tell you:

- Whether `@McpTool` was registered by the scanner.
- Whether `@McpToolParam(required=true)` actually emitted `required` in `inputSchema`.
- Whether the deserializer coerces numeric strings into integers.
- Whether the registry returns the right JSON-RPC error for a wrong tool name.
- How the transport serializes errors when the handler throws.
- Whether the Client interprets `isError` properly.

**Contract and integration tests are required to prove the MCP pipeline.**

## 11. Contract Test: From `tools/list` to `tools/call`

A disciplined test sequence proceeds in order:

~~~text
1. Start MCP Server with target transport/version.
2. MCP Client completes handshake if required by protocol.
3. Call tools/list, handling pagination.
4. Locate quote_shipping by name.
5. Assert inputSchema and required fields match contract.
6. Send a valid call; confirm success.
7. Send each bad-argument case individually.
8. Send unknown tool name.
9. Assert proper error layer, zero side effects, connection still healthy.
10. Send another valid call to confirm server recovery.
~~~

### 11.1. Verifying `inputSchema` on the Wire

Contract assertion pseudocode:

~~~text
tool = listAllTools(mcpClient).find(name == "quote_shipping")

assert tool exists exactly once
assert tool.inputSchema.type == "object"
assert required contains "postalCode"
assert required contains "weightGrams"
assert required does not contain "express"
assert properties.postalCode.type == "string"
assert properties.weightGrams.type == "integer"
assert properties.express.type == "boolean"
assert additionalProperties == false (if committed by application)
~~~

If the generated schema omits `additionalProperties=false`, never pretend strict policy is active. Adjust your schema generator, use custom schema registration, or enforce a raw argument validator at the boundary and retest.

### 11.2. Injecting Faults with a Low-Level MCP Client

Spring AI or MCP Java SDK client helpers typically accept a request object carrying `name` and `arguments`. Pseudocode:

~~~text
badCall = {
  name: "quote_shipping",
  arguments: {
    postalCode: "01234",
    weightGrams: "1000"
  }
}

resultOrError = mcpClient.callTool(badCall)

assertRejectedByVersionedContract(resultOrError)
assert no business side effect
~~~

**This is pseudocode, not Java SDK signatures.** Depending on version, clients may use `CallToolRequest` constructors/builders and `McpSyncClient`/`McpAsyncClient`; modern releases add envelope metadata. Never invent imports or methods and pass them off as runnable integration tests.

### 11.3. When High-Level Clients Refuse to Send Invalid Payloads

Some typed wrappers validate inputs or serialize `arguments` before sending. Trying to pass a string for an integer may fail right on the client side. That proves **client validation**, not server validation.

To test the server, use:

- A low-level MCP SDK API able to build `CallToolRequest` with raw Maps/JSON.
- A transport test client sending valid JSON-RPC frames carrying deliberately bad arguments.
- An in-test proxy/interceptor mutating **only the arguments payload** while preserving required headers/sessions/`_meta`.

Distinguish clearly:

~~~text
CLIENT_REJECTED_BEFORE_SEND
SERVER_REJECTED_BEFORE_HANDLER
HANDLER_REJECTED_BEFORE_SERVICE
SERVICE_REJECTED_BY_DOMAIN_RULE
~~~

Never report "server is safe" when in reality only the client blocked creating the bad request.

## 12. Verifying Side Effects and Invariants

A request with bad arguments might fail only after the business service already started. Therefore add assertions outside the response.

### 12.1. Using a Fake Service with Counters

Example fake service:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class FakeQuoteService {

    private final AtomicInteger invocations =
            new AtomicInteger();

    public String calculate(QuoteInput input) {
        invocations.incrementAndGet();
        return "VND 18000";
    }

    public int count() {
        return invocations.get();
    }
}
~~~

When testing an invalid call:

~~~text
before = fakeQuoteService.count()
send bad MCP tools/call
assert response rejected
assert fakeQuoteService.count() == before
~~~

For write tools, replace counters with fake repositories, transaction recorders, or row counts in a test database:

~~~text
assert payment API calls == 0
assert rows inserted == 0
assert email sent == 0
assert filesystem writes == 0
~~~

### 12.2. Place Checkpoints Before I/O

If a handler does:

~~~text
call external API
validate postalCode
return error
~~~

it still returns an error at the end, yet already executed an action before validation. Tests must catch that.

Proper order:

~~~text
verify caller
validate raw request/schema
validate business fields
authorize tool + object
execute business service
sanitize result
respond
~~~

Some architectures check authentication before deserializing bodies because HTTP security filters run early; that is appropriate. The goal is **zero business I/O** before the request is validated and the caller authorized.

### 12.3. Counters Do Not Prove Every Side Effect

A counter inside a Java handler will not catch:

- I/O inside a deserializer or validation hook.
- Network fetches triggered by the parser itself.
- Unintended sensitive log writes.
- A queue job published before the counter incremented.
- Another concurrent callback touching the same resource.

For critical tools, verify with a **recorder/spy right at the side-effect boundary**, and run concurrent tests.

## 13. Distinguishing "Missing", "Null", and "Optional" Cases

These three payloads:

~~~json
{}
~~~

~~~json
{"express": null}
~~~

~~~json
{"express": false}
~~~

do not mean the same thing. For our sample tool, both the first and second payloads also lack required fields. When isolating `express`, always supply valid `postalCode` and `weightGrams`.

Three directly comparable cases:

~~~json
{"postalCode":"01234","weightGrams":1000}
~~~

~~~json
{"postalCode":"01234","weightGrams":1000,"express":null}
~~~

~~~json
{"postalCode":"01234","weightGrams":1000,"express":false}
~~~

Expectation under **this lesson's schema**:

- Missing `express` → valid, defaults to false.
- `express: null` → invalid.
- `express: false` → valid.

If a library/coercion silently turns explicit null into false, a proper contract test must **flag that deviation** instead of merely asserting the fee total.

## 14. STDIO: Fault Injection Without Breaking the JSON-RPC Stream

An MCP Server using STDIO receives JSON-RPC on `stdin` and replies on `stdout`. A classic bug is handler errors printing stack traces to **stdout**, breaking parsing on the next frame.

STDIO tests should:

1. Spawn the process under test config with minimal privileges.
2. Complete handshake per compatible MCP version.
3. Read `tools/list`, then execute a valid call.
4. Send wrong-type, missing, and unknown-tool cases.
5. Assert stdout still contains only valid MCP messages with zero interleaved log text.
6. Assert stderr receives redacted diagnostics with zero access tokens/PII.
7. Send another valid call **on the same session**, proving the server stays alive.
8. Verify clean process termination/cleanup on test completion.
9. Never turn JSON-RPC protocol errors into arbitrary shell stdout text.
10. Disable client auto-retries when counting exact bad-request behavior.

### 14.1. An Error Frame Must Never Break the Parser

Over STDIO, if `@McpTool` throws `RuntimeException` and the framework translates it to `CallToolResult.isError`, that remains a **valid JSON-RPC result**. If a library prints:

~~~text
java.lang.IllegalArgumentException: INVALID_WEIGHT
    at example.ShippingTools.quoteShipping(...)
~~~

to stdout as raw out-of-protocol text, the client can lose framing sync. Prevent this by routing logs to `stderr` and avoiding `System.out.println` inside handlers/tools.

### 14.2. STDIO Has No HTTP 400/500

Do not assert HTTP status codes on STDIO. Assert RPC/error outcomes, process/connection health, business side effects, and transport-appropriate logs.

## 15. Streamable HTTP: Separating Transport, Auth, and Tool Errors

On HTTP transport:

- Target the real endpoint behind context paths/reverse proxies.
- Use headers/Accept/Content-Type matching your version and implementation.
- Legacy uses configured handshakes/transport sessions.
- Modern 2026-07-28 requires `_meta` and uses different wire result formats than legacy.
- Enforce bearer/cookie/TLS auth per architecture.
- Requests failing before the JSON-RPC parser may return HTTP errors without a `CallToolResult`.

A negative test must hold **every factor constant except the single fault variable being injected**.

### 15.1. Legacy-Style HTTP Request Example

Assume endpoint `https://mcp.example.test/mcp` with server initialized and session active if needed. Illustrative JSON-RPC request:

~~~bash
curl -i -X POST "https://mcp.example.test/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "Authorization: Bearer <TEST_TOKEN>" \
  --data '{"jsonrpc":"2.0","id":301,"method":"tools/call","params":{"name":"quote_shipping","arguments":{"postalCode":"01234","weightGrams":"1000"}}}'
~~~

`<TEST_TOKEN>` is strictly a placeholder. Never store real tokens in shell history/logs. If the server requires `MCP-Protocol-Version`, `Mcp-Session-Id`, `Origin`, or modern metadata, **add them per transport SDK**; this snippet is not guaranteed to run verbatim across every MCP version.

The most valuable test sends calls through a compatible MCP Client SDK after handshake, then flips solely `weightGrams` from number to string.

### 15.2. Why HTTP 400 Alone Is Not Enough

An HTTP `400` response could come from:

- Bad tokens/headers.
- Unsupported `Accept` header.
- Uninitialized MCP session.
- Missing `_meta` in modern protocol.
- Malformed JSON-RPC body.
- Bad tool arguments.

If the goal is testing `weightGrams: "1000"`, **keep all other conditions valid** and run a passing control request in the same environment. Asserting only HTTP 400 does not prove the tool validator ran.

### 15.3. Auth Errors vs. Tool Validation

If a token is invalid, Spring Security may return `401` before processing any tool. That tests the authentication boundary, **not** wrong-type arguments.

Keep two separate groups:

- **Transport/security tests:** 401/403, invalid headers, sessions, Origin.
- **Tool negative tests:** valid requests/credentials/protocol, faulty only in `arguments` or `name`.

## 16. MCP 2025 vs. 2026: Avoiding False Failures

MCP 2025-06-18 and MCP 2026-07-28 do not share identical envelopes/metadata.

| Aspect | Legacy 2025-06-18 | Modern 2026-07-28 |
| --- | --- | --- |
| `tools/list` | Lists tools with `inputSchema` | Includes `resultType`/cache hints on wire per contract |
| `tools/call` | `params.name` and `params.arguments` | Keeps core fields plus additional metadata |
| `_meta` | Per matching spec | Per-request `_meta` fields required |
| Tool complete result | `result.content` / `isError` | Wire complete result carries `resultType: "complete"` |
| Unknown tool | Protocol error | Protocol error |
| Handler validation | Can become `isError` | Can become `isError` |
| Input-required flow | Not default in legacy | Supports `input_required` branch when enabled |
| Client API | Legacy SDK types/lifecycle | Modern SDK has different APIs/envelopes |

**Never add `resultType` onto a JSON-RPC error object** by extrapolating from success results. On protocol errors, responses carry `error` instead of `result`.

When testing:

1. Lock the Spring AI BOM and MCP Java SDK.
2. Configure protocol/transport explicitly.
3. Record versions in the report.
4. Use a real SDK client to supply mandatory metadata.
5. Inject exactly **one fault variant** per test.
6. Update fixtures when upgrading protocols and verify intentional differences.
7. Never assume SDK APIs expose raw `resultType`; some SDKs unwrap envelopes before returning objects to the app.

### 16.1. Tool Not Found vs. Absent Capability

If the MCP Server did not advertise the `tools` capability or the client has not finished discovery/handshake, `tools/call` may be rejected **before registry lookup**.

Unknown-tool tests must verify:

- The Server genuinely supports tools.
- `quote_shipping` appears in `tools/list` under the matching version/identity.
- The caller has permission to invoke known tools.
- Only `params.name` on the faulty request changes to an unregistered name.

Otherwise, the test fails to isolate "tool does not exist" behavior.

## 17. Integrating with Spring AI ChatClient and Fake Models

MCP Tools can be wired into Spring AI `ChatClient` via `ToolCallbackProvider`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolCallbackProvider;

public ChatClient buildClient(
        ChatModel model,
        ToolCallbackProvider mcpTools) {

    return ChatClient.builder(model)
            .defaultToolCallbacks(mcpTools)
            .build();
}
~~~

This is a **provider registration example**, not a full negative test. Prompting a live LLM to "call the tool with the wrong type" can fail unpredictably—the model may self-correct arguments, skip the tool, or reply differently.

### 17.1. Separating Two Testing Goals

| Test Kind | What to Prove | Technique |
| --- | --- | --- |
| MCP contract test | Server rejects wrong-type/missing/unknown tool | Send deterministic requests via MCP Client |
| ChatClient integration test | App handles tool errors as safe replies | Fake/stub `ChatModel` returning fixed tool call |
| Prompt robustness test | Model usually picks valid arguments | Live LLM evaluated statistically separately |
| Security boundary test | Zero data writes on invalid input | Fake service/DB/HTTP recorder |

**Never use a live LLM as your primary test for server validation.** A capable model may avoid emitting invalid inputs, leaving server validation bugs untested.

### 17.2. Deterministic Fake Model Scenario

A stub/test-double `ChatModel` can emit the intent:

~~~text
Assistant tool-call:
  name = quote_shipping
  arguments = {
      "postalCode": "01234",
      "weightGrams": "1000"
  }
~~~

Then:

1. `ChatClient` dispatches the tool callback.
2. The MCP Client sends the request to the server.
3. The Server rejects the input per contract.
4. The Client receives the error at the right layer.
5. The app never leaks raw exceptions/PII into subsequent prompts.
6. The stub model receives only filtered error notices, or the app halts per policy.
7. No new tool call auto-fires unless permitted.
8. The business service is never invoked.

Class/method names for building synthetic `AssistantMessage.ToolCall` instances vary across Spring AI versions; this lesson **never invents fake `ChatModel` implementations**. Pick real testing APIs from your locked dependency or implement a test double against the actual interface.

### 17.3. Client Missing Tool vs. Server Reporting Unknown Tool

A `ToolCallbackProvider` might omit `quote_shippings` from `ChatClient`, causing the request to fail **on the host side** before the MCP Server sees anything. That does not test the server's registry.

For unknown tools, keep **two distinct tests**:

- Host/`ChatClient` refuses to call a tool absent from its callback set.
- MCP Server rejects a direct `tools/call` with an unregistered name.

Avoid claiming both pass from a single provider test.

## 18. Integration/Failure Test Matrix

Split tests by layer for unambiguous evidence.

### 18.1. Input Type and Field Validation

| Code | Fault Injection | Key Assertion |
| --- | --- | --- |
| I1 | `weightGrams="1000"` | Never coerced into business success |
| I2 | `postalCode=1234` | Never loses leading zero or substitutes default |
| I3 | `express="false"` | Never coerces string to Boolean |
| I4 | `weightGrams=true` | Never coerces Boolean to integer |
| I5 | `weightGrams=[1000]` | Never coerces array to scalar |
| I6 | `postalCode={}` | Never coerces object to string |
| I7 | `weightGrams=1.5` | Rejects fractional value for integer |
| I8 | `weightGrams=0` | Enforces minimum |
| I9 | `weightGrams=30001` | Enforces maximum |
| I10 | `postalCode="12AB4"` | Enforces pattern |
| I11 | Missing `postalCode` | Rejected before service |
| I12 | Missing `weightGrams` | Rejected before service |
| I13 | Missing both | Never uses arbitrary defaults |
| I14 | Required field is `null` | Rejected by type |
| I15 | Optional `express` omitted | Succeeds with false |
| I16 | Optional `express=null` | Rejected if non-nullable |
| I17 | Extra `role="ADMIN"` | Grants no privileges; strict reject |
| I18 | Huge numeric overflow | Never wraps/truncates |
| I19 | Duplicate JSON keys | Consistent parser policy |
| I20 | Arguments as array/string | Rejects request shape |

### 18.2. Unknown Tool and JSON-RPC Protocol

| Code | Fault Injection | Key Assertion |
| --- | --- | --- |
| N1 | `quote_shippings` | Unknown tool, never invoked |
| N2 | `Quote_Shipping` | Never case-folded unless contract allows |
| N3 | Name with trailing whitespace | Never remapped to known tool |
| N4 | Empty name | Invalid/unknown, never invoked |
| N5 | Missing `params.name` | Protocol-level rejection |
| N6 | `params.name=123` | Invalid request params |
| N7 | `method="tools/calls"` | Method not found, distinct from unknown tool |
| N8 | Malformed JSON | Parse failure, no crash |
| N9 | Missing `jsonrpc` or `method` | Invalid envelope |
| N10 | Legacy tool name after upgrade | Rejected and catalog refreshed per policy |
| N11 | Existing tool yet caller lacks permission | Not executed; audit classifies accurately |
| N12 | Extremely long unknown tool name | Bounded input/logs, no OOM |

### 18.3. Transport, Recovery, and Security

| Code | Fault Injection | Key Assertion |
| --- | --- | --- |
| F1 | Invalid call followed by valid call on same session | Server stays healthy |
| F2 | Burst of consecutive invalid calls | Zero memory/thread leaks |
| F3 | 20 concurrent invalid requests | Request IDs do not mix |
| F4 | STDIO handler throws RuntimeException | stdout still carries MCP messages only |
| F5 | HTTP wrong token | 401 distinguished from validation error |
| F6 | HTTP missing MCP metadata/handshake | Not confused with wrong-type args |
| F7 | Typed client wrapper blocks before send | Reported as CLIENT_REJECTED, never labeled server PASS |
| F8 | Modern SDK `resultType`/`_meta` | Matches version envelope |
| F9 | Error contains raw exception/PII | Client/model never sees secrets |
| F10 | Retry policy hits invalid params | Never retries futile requests |
| F11 | Tenant A caller passes Tenant B in arguments | Zero privilege escalation |
| F12 | Write tool rejected before side effects | DB/queue/email calls == 0 |
| F13 | Server changes schema at runtime / SDK upgrade | Contract regression caught |
| F14 | Fake LLM emits wrong field then gets error | ChatClient falls back safely |
| F15 | Tool list pagination/caching | Client resolves exact name/schema |
| F16 | Unknown tool after catalog change | Controlled refresh without calling dangerous fallback tools |

### 18.4. Priority Assertions

A minimum negative test requires:

~~~text
response is rejected
AND no business side effect
AND error is safe and bounded
AND server remains healthy
AND request ID/transport state is not corrupted
~~~

Once the team locks an **error contract**, add strict assertions:

~~~text
error channel == JSON_RPC_ERROR (or defined TOOL_ERROR)
error code == expected by this protocol version
error message class == VALIDATION_ERROR / UNKNOWN_TOOL
no sensitive data
~~~

Never ignore the error channel simply because `assertRejected` allows both. Loose assertions suit exploratory/cross-version tests; release contract tests must be stricter.

## 19. Execution Strategy and Test Organization

### 19.1. Splitting Suites by Speed and Goal

| Suite | When to Run | Goal |
| --- | --- | --- |
| Unit validator tests | Every commit | Types, required, ranges, nulls, extra fields |
| Annotation/schema tests | Every commit/CI | `tools/list` matches contract |
| MCP wire contract tests | CI | JSON-RPC/SDK error semantics |
| Transport tests STDIO/HTTP | CI or dedicated pipeline | Framing/session integrity |
| ChatClient fake-model tests | CI | Error propagation/fallback |
| Security + side-effect tests | CI/staging | No bypass/no unintended writes |
| LLM evaluation | Periodically pre-release | Model chooses good tools/args, never replaces validators |
| Dependency compatibility tests | On Spring AI/MCP SDK upgrade | Catch schema/error regressions |

### 19.2. Independent, Reproducible Test Data

Never use real orders, real tokens, real financial services, or production external APIs. Use:

- Fake domain services with call counters.
- Test databases/transaction rollbacks.
- Stub HTTP servers counting requests.
- Mock Identity Providers or JWT test issuers.
- In-process MCP Servers or test STDIO processes.
- Static fixtures for known good/known bad cases.
- A deterministic `ChatModel` stub when testing `ChatClient`.
- Unique correlation IDs/test invocation IDs to correlate logs.

**Never use unseeded random data** for tests needing exact bug reproduction. Property-based fuzzing can complement suites as long as failing seeds are logged.

### 19.3. Enforcing Resource Limits

Huge inputs or floods of bad requests can DoS the system. Enforce bounds on:

- HTTP request body / STDIO message sizes.
- JSON object depth.
- Field counts and string lengths.
- Parsing/validation timeouts.
- Concurrent requests and rate limits.
- Log sizes and masking.
- Error-message lengths.
- Retry policy: never retry `invalid params` or unknown tool.

Run fuzzing inside sandbox/test infrastructure to avoid unintended load on live environments.

## 20. Common Design Pitfalls

| Anti-pattern | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Relying solely on models to emit valid args | Models make mistakes or face prompt injection | Server-side schema + domain validation |
| Letting Jackson silently coerce `"1000"` to 1000 | Masks contract bugs | Validate raw JSON + strict coercion policy |
| Primitive `int` defaulting missing required field to 0 | Hides bugs / invalid values | Nullable input + required validation |
| Testing bad JSON without positive controls | Endpoint might simply always fail | Run positive control in same setup |
| Mixing wrong token with bad arguments | Fails to isolate validation | Keep auth/protocol valid |
| Testing unknown tool via `method="tools/calls"` | Tests only JSON-RPC method router | Use `method="tools/call"` with unknown name |
| Asserting only error text | Service may already have executed | Assert side effects == 0 |
| Relying only on pre-validating high-level clients | Fails to test server | Use low-level MCP request/fault injector |
| Hardcoding JSON-RPC `-32602` for all errors | Ignores error channel/SDK differences | Lock version and test contract |
| Returning raw `NullPointerException` to model | Leaks internals + hard to recover | Map errors safely, clearly, and bounded |
| Auto-retrying unknown tool | Wrong name never fixes itself | Refresh discovery per policy or stop |
| Retrying entire `ChatClient.prompt().call()` | Risks duplicating write tools | Separate tool actions/idempotency |
| Trusting `params.arguments.role` | Model can elevate privileges | Verified principal + ACL |
| Changing tool schema without checking `tools/list` | Contract drifts from code | Schema snapshots/structural assertions |
| Logging full JSON-RPC bodies | Leaks tokens/PII | Masking and minimal auditing |
| Writing debug logs to STDIO stdout | Breaks MCP framing | Route logging to stderr |

## 21. Hands-On Exercise: Safe Handling of Bad Arguments in an MCP Server

**Context:** Build a Spring Boot MCP Server with `quote_shipping` and a write tool `create_shipping_label`, integrating the MCP Client into Spring AI `ChatClient`.

**Requirements:**

1. Lock Spring AI BOM/MCP Java SDK, pick STDIO or Streamable HTTP, and record the protocol version.
2. Register `quote_shipping` using `@McpTool`/`@McpToolParam` or the SDK-appropriate registration API.
3. Publish `inputSchema` with 5-digit string `postalCode`, integer `weightGrams` 1..30000, optional Boolean `express`, and `additionalProperties=false`.
4. Inspect actual `tools/list` output instead of relying on written expectations.
5. Add raw JSON validation to stop silent coercion; add domain validation for business bounds.
6. Add fake services and recorders counting fee calculations and label creations.
7. Test at least two positive controls: all fields present and `express` omitted.
8. Inject wrong-type cases W1–W12 and missing/null cases M1–M6, asserting rejection before business I/O.
9. Inject unknown tool `quote_shippings` and unknown JSON-RPC method `tools/calls`, verifying they produce distinct error paths.
10. Verify JSON-RPC error vs. `isError` on your actual build without guessing channels.
11. For STDIO, verify stdout framing and healthy processing of a subsequent request after an error; for HTTP, keep headers/session/auth valid during fault injection.
12. Build a fake/stub `ChatModel` emitting tool-call `weightGrams="1000"` and confirm the host/client reacts safely.
13. Invoke `create_shipping_label` with invalid inputs and verify DB/queue/email recorders stay unchanged.
14. Verify callers cannot inject `role="ADMIN"` or another `tenantId` to bypass permissions.
15. Fire 20 concurrent bad requests and verify request/response IDs match with zero cross-user context leaks.
16. Verify error messages contain no stack traces, private hostnames, tokens, or customer data.
17. Run a post-fix regression control: valid `quote_shipping` calls still succeed.
18. Run matrices I1–I20, N1–N12, and F1–F16 in CI, adding app-specific schema and policy cases.

**Completion criteria:** every wrong-type, missing-field, null, or out-of-schema payload is handled per contract without silent coercion; unregistered tool names are rejected by the server; errors are classified at the right layer; zero side effects occur on blocked inputs; MCP sessions remain healthy; `ChatClient` never interprets errors as confirmed shipping quotes.

## 22. Self-Check Questions

**1.** How does `weightGrams: "1000"` differ from `weightGrams: 1000`?  
**Answer:** The first is a JSON string, the second a number. Under this lesson's `integer` contract, the string must be rejected rather than silently coerced.

**2.** If `postalCode` is omitted and the Java method receives a null String, is the input valid?  
**Answer:** No. `postalCode` is in `required`; null/missing values must be blocked by schema and validation.

**3.** Does `express` being optional mean `express: null` is allowed?  
**Answer:** No. Optional means it can be omitted; `null` is valid only if the schema explicitly permits null.

**4.** Why check `tools/list` before injecting faults?  
**Answer:** To verify the tool is registered and inspect the actually published `inputSchema`, avoiding tests against an imagined contract.

**5.** What is the difference between `method: "tools/calls"` and `params.name: "quote_shippings"`?  
**Answer:** The first uses an invalid JSON-RPC method; the second uses a valid method with a non-existent tool name.

**6.** Which error channel typically reports an unknown tool?  
**Answer:** Under MCP Tools specs, unknown tool is a protocol error; examples use JSON-RPC error `-32602`. Verify exact messages against your SDK.

**7.** Does every input schema violation return `CallToolResult.isError: true`?  
**Answer:** No. It may be rejected at the protocol/schema layer or inside the handler; tests must match the server version's contract.

**8.** If HTTP returns 400 on bad arguments, has server validation been proved?  
**Answer:** Not yet. It could be Content-Type, session, authorization, or metadata. You need a positive control holding everything else valid.

**9.** If a high-level MCP Client rejects bad payloads locally, is that enough to prove the MCP Server is safe?  
**Answer:** No. Send protocol-valid raw/low-level requests with bad arguments to test the server directly.

**10.** Why verify side effects with a recorder?  
**Answer:** A server might hit a database, HTTP API, or queue before throwing an error. Seeing an error response does not prove no action occurred.

**11.** Should a live model be used to test wrong-type errors?  
**Answer:** Use a fake/stub model for deterministic tool calls in integration tests; live models suit separate evaluations and cannot guarantee reproducible errors.

**12.** Why not retry unknown tool or invalid params errors?  
**Answer:** Repeating the exact call still fails. Fix the schema, name, or discovery rather than looping; for write tools, retries also risk duplicate side effects.

**13.** Should an optional Boolean in Java use `boolean` or `Boolean`?  
**Answer:** Using `Boolean` reveals null/missing states and makes defaults explicit, though schema validation is still needed to reject explicit null if required.

**14.** Why does STDIO need a valid request tested after an error request?  
**Answer:** To confirm the error did not corrupt stdout framing, the parser, or the active MCP session.

**15.** Can `role: "ADMIN"` inside arguments grant permissions?  
**Answer:** No. Arguments are client/model-controlled data, never a verified principal or authority.

## Reference Documentation

- MCP Specification — Tools (2025-06-18): https://modelcontextprotocol.io/specification/2025-06-18/server/tools
- MCP Specification — Tools (2026-07-28): https://modelcontextprotocol.io/specification/2026-07-28/server/tools
- Spring AI Reference — MCP Server Annotations: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html
- Spring AI Reference — MCP Client Boot Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- MCP Java SDK — Official Documentation: https://java.sdk.modelcontextprotocol.io/
- JSON Schema — Understanding JSON Schema: https://json-schema.org/understanding-json-schema/
- JUnit 5 — User Guide: https://junit.org/junit5/docs/current/user-guide/

**Version note:** Core JSON-RPC snippets in this lesson follow legacy MCP style to keep focus on arguments. When implementing modern Spring AI/MCP Java SDK 2026-07-28, supply proper request `_meta`, version negotiation, and wire result discriminators; some APIs/annotation packages shift across BOMs. Lock versions, inspect actual `tools/list`, and test with a real MCP Client before finalizing error codes or exception mappings.

## Takeaways

**Injecting wrong-type arguments, missing fields, and non-existent tools** proves an MCP Server maintains firm contract boundaries when models or clients send bad requests. Suites should pair **positive controls**, `tools/list.inputSchema` verification, low-level bad `tools/call` injection, separation of **unknown JSON-RPC methods** from **unknown tool names**, verification of JSON-RPC `error` vs. `CallToolResult.isError` per SDK, and above all proof of **zero side effects** on rejected calls. Keep handshakes, authentication, and transport metadata valid to isolate the fault cleanly; verify the server stays healthy, leaks nothing, and `ChatClient` never hallucinates confirmed results out of errors. Unit tests prove validator logic, contract tests prove wire/schema alignment, and integration/multi-tenant tests prove the system remains safe when real-world faults occur.
