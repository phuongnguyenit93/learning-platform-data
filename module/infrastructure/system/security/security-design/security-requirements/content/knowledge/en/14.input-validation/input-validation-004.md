# Type validation

## 1. Why is type checking a security requirement?

An API requires `quantity` to be an integer yet receives the string `"2"`. One component auto-converts the string into a number, another keeps the string as-is to sign the request, and a downstream service interprets the value by its own rules. If the system does not explicitly define input types and conversion rules, the same message can carry multiple interpretations.

Type validation verifies that incoming data matches the types and type structure specified by the receiving point's contract. It includes scalar value types, element types in collections, nested object structures, and exact representability in the target type.

In security requirements design, the goal is not merely avoiding a `ClassCastException`. The goal is ensuring untrusted data is interpreted consistently before participating in authorization decisions, billing calculations, resource selection, or state changes.

A verifiable requirement should state clearly:

- Which types are accepted on the protocol and which types are used inside the application.
- Whether fields are required or optional; what missing fields and `null` values mean.
- Whether type conversions are permitted, and which conversions count as valid.
- How numbers exceeding representability, containing fractions, or using unsupported forms are handled.
- How deeply nested data is checked, and under which resource limits.
- Before which business operation errors are returned, and what evidence proves it.

Type validation is one layer of input control. It must work alongside format checks, value domains, business rules, and authorization; it does not replace those layers.

## 2. Distinguishing questions often lumped together as "validate"

Suppose an order creation API receives:

```json
{
  "productId": "SKU-0042",
  "quantity": 2,
  "giftWrap": false,
  "labels": ["fragile", "gift"]
}
```

Different validation layers answer different questions:

| Validation layer | Question | Rejected examples |
|---|---|---|
| Syntax | Can the message be parsed per protocol? | JSON missing a brace or delimiter |
| Type and type structure | Does the value match the type required by contract? | `quantity` is `"2"`, `giftWrap` is `1`, `labels` contains an object |
| Representability | Can the value convert to the target type without data loss? | Integer exceeds `int` bounds |
| Format | Does the string follow the business data type's grammar? | `productId` contains characters outside defined format |
| Value domain | Is the value within permitted bounds? | `quantity` is `-1` or exceeds maximum quantity |
| Business rules | Is the value valid in the current state? | Product discontinued or insufficient stock |
| Authorization | Is the subject allowed to act on that resource? | User modifying an order belonging to another account |

The number `-1` can have a valid integer type while violating the business domain. The string `"order-123"` can have a valid type and format while pointing to a resource the caller is not authorized to access. A single "input valid" label should not obscure these independent conditions.

For dates and times, JSON protocols typically carry data as strings; turning such a string into a temporal type requires additional contracts for format, timezone, and calendar validity. Checking `instanceof String` alone does not prove it is a valid date or time.

## 3. Trust boundaries and where enforcement must happen

Types declared in JavaScript, TypeScript, Java, or API docs do not themselves prove external data follows those declarations. A caller can bypass the UI and send arbitrary requests directly.

Browser-side checks improve user experience, yet the server receiving point must still enforce the contract. This rule applies equally to data from message brokers, file imports, webhooks, and inter-service calls. "Coming from an internal service" is merely an attribute of the data flow, not proof that types are always correct.

A suitable processing flow can be described as:

```mermaid
flowchart LR
    U[Untrusted data] --> P[Enforce limits and parse protocol]
    P --> T[Check types and structure]
    T --> V[Check format and value domain]
    V --> A[Check permissions and business conditions]
    A --> E[Execute operation]
    P -->|Error| R[Controlled rejection]
    T -->|Error| R
    V -->|Error| R
    A -->|Error| R
```

The diagram illustrates control responsibilities; actual ordering may need adjustment. For instance, caller authentication and request quotas may happen before reading the entire body. The core condition is that data failing required checks must not produce business effects.

Not every validation layer needs to be crammed into the same function. However, identify which layer owns each condition and prove no call path bypasses it.

## 4. Specifying protocol types before choosing Java types

A clear contract table avoids letting the binding library make decisions on behalf of the design team:

| Field | JSON type | Illustrative target type | Missing and `null` rules | Conversion policy |
|---|---|---|---|---|
| `productId` | String | `String` or value object | Required; `null` rejected | Do not convert number to string |
| `quantity` | Number with integer value | `int` | Required; `null` rejected | Exact conversion; no truncation or rounding |
| `giftWrap` | Boolean | `boolean` | Optional; missing means `false`; `null` rejected | Reject `0`, `1`, `"true"`, `"false"` |
| `labels` | Array of strings | `List<String>` | Optional; missing means empty list; `null` rejected | Do not wrap a single string into a one-element array |

This table is an illustrative endpoint choice, not a mandatory rule for every API. Another API might allow `null`, carry numbers as strings, or permit certain conversions for compatibility. What matters is that behavior is specified, bounded, and tested rather than relying on undocumented defaults.

### 4.1. Missing field is not the same as `null`

These two requests do not necessarily mean the same thing:

```json
{}
```

```json
{"giftWrap": null}
```

In the illustrative contract, the first request receives the default `false` for `giftWrap`; the second request is rejected. A partial-update API may further distinguish "keep existing value" from "clear value." If binding turns both into `null`, that distinction is lost.

When using primitives like `int` or `boolean` in a DTO, verify how the binder handles missing fields and `null`. A Java object having `0` or `false` does not prove the caller sent the field. Presence tracking or an appropriate input model may be needed before constructing business objects.

### 4.2. Unknown fields and duplicate field names

The contract must decide whether to accept undeclared fields. If accepted for compatibility, do not automatically bind them into sensitive properties or use them in another layer without control.

Duplicate field names within the same object must be handled by an explicit policy at the parser layer. A parser taking the first value and another taking the last value can interpret the same request differently. Once data has been put into a `Map`, traces of duplicate fields may already be gone; validators running afterward cannot reconstruct the original message.

For APIs requiring unambiguous interpretation, rejecting duplicate fields right during parsing is a verifiable choice. This is a supporting requirement for contract consistency, not something a Java cast solves on its own.

## 5. Conversion policy: avoid convenient ambiguity

Many frameworks support automatic conversions. Certain behaviors are useful for forms or query parameters, yet can cause surprises if applied implicitly to JSON.

| Input | Required type | Behavior in the illustrative strict contract |
|---|---|---|
| `"2"` | Number with integer value | Reject because JSON type is string |
| `2.5` | Number with integer value | Reject because cannot convert losslessly to integer |
| `2.0` | Number with integer value | Accept if contract is based on integer value |
| `2e0` | Number with integer value | Accept under the same integer-value policy |
| `true` | Number | Reject, do not turn into `1` |
| `"false"` | Boolean | Reject, do not auto-parse string |
| `"fragile"` | Array of strings | Reject, do not auto-wrap into array |
| `["fragile", 7]` | Array of strings | Reject entire input, do not drop only the bad element |

A detail to specify separately is **numeric value** versus **numeric notation**. If the endpoint requires an integer value, `2.0` and `2e0` may be accepted since both represent an integer. If business logic requires digit-only notation without decimal point or exponent, a representation rule and a parser preserving that detail are needed. Once only the numeric value is retained, enough information may no longer remain to check the original notation.

Do not advertise "strictly typed" while leaving binder settings that accept the variants in the table above. Criteria must align with verified configuration and deployment versions.

### 5.1. Do not replace errors with plausible-looking values

The following habits easily create corrupt data:

- Number parse fails, so default to `0`.
- Unrecognized boolean, so default to `false`.
- Wrongly typed element, so skip it and process the rest.
- Oversized value, so narrow to a smaller type or clamp to max limit.
- Invalid string, so map to a default enum that holds execution privileges.

If the business truly needs a default value, specify the conditions under which it applies. A default for an omitted optional field does not mean a default for a field that was sent with the wrong type.

## 6. Numerics: the right "number" type can still lose data

### 6.1. Check fractional parts and overflow independently

A JSON number can exceed the representable range of Java `int` or `long`. Calling a lossy conversion before checking cannot recover the original value.

A requirement should state:

> Numbers must be converted to the target type using an exact conversion; values with disallowed fractional parts or outside the representable range must be rejected before use in business logic.

In Java, while data is still represented as `BigDecimal`, methods such as `intValueExact()` or `longValueExact()` match exact conversion requirements. Methods without the `Exact` suffix can lose information; do not rely on them to prove input falls within the target type's range.

After this step, business domain checks are still needed. A number that fits in an `int` is not necessarily a valid order quantity.

### 6.2. Do not lose precision before the validator

If the parser already turned a decimal number into a `double` with rounding error, a validator running afterward cannot recover the original exact representation. If the browser rounded a large integer before sending the request, the server sees only the value sent, unaware of the user's original intent.

For long identifiers, account numbers, or codes with leading zeros, strings are usually more suitable than numbers: they are identifiers, not quantities for arithmetic. For money, specify unit and decimal representation or integer minor units rather than choosing a type merely because it binds easily.

A requirement like "ID must be `long`" is incomplete if the sender uses a numeric type that cannot accurately represent all `long` values. The contract must remain consistent on both sides and across intermediaries.

### 6.3. Resource limits on numbers themselves

Choosing `BigDecimal` or `BigInteger` does not mean accepting an arbitrarily long digit string. Parsers and validators still need limits on body size, number token length, structure depth, and processing time suited to platform capacity.

Target-type representability limits and resource limits are two distinct conditions. Do not wait for huge allocations or computations before concluding a number does not fit in an `int`.

## 7. Collections, nested objects, and polymorphic types

### 7.1. Validate every element

Knowing a value is a `List<?>` proves only that it is a list in the parsed model. It does not prove every element is a string, that elements are non-null, or that lengths are valid.

With JSON:

```json
{"labels": ["fragile", null, {"name": "gift"}]}
```

An `array<string>` contract does not permit `null` or objects unless exceptions are declared. Report errors at meaningful paths like `labels[1]`, while ensuring valid elements are not processed before stopping mid-way.

Java generics aid compile-time checking, yet an unchecked cast such as `(List<String>) raw` does not verify individual element types at runtime. Boundary validators must inspect the actual structure or use an equivalently configured and verified binding mechanism.

### 7.2. Define limits for nested structures

The contract should state relevant bounds: element count, property count, nesting depth, string length, and total request size. Units must be clear; wire bytes, Java UTF-16 code units, and user-perceived characters are not the same metric.

Do not assume the parser already has suitable limits. The design team must identify whether limits are enforced at the gateway, parser, or validator, and what happens if one layer is bypassed in another ingestion path.

### 7.3. Do not let input select arbitrary implementation classes

Some protocols use a discriminator such as `"kind": "card"` to select a schema branch. This approach needs an explicit set of allowed values and type mappings.

Do not let a user-supplied field specify an arbitrary Java class name and ask a library to instantiate that class. An appropriate requirement allows only declared business variants and rejects unknown discriminators. Each variant must still undergo corresponding field, type, and authorization checks.

Type validation does not make every object deserialization mechanism safe. Format selection, deserialization settings, and allowed type lists are design decisions requiring separate control.

## 8. Java example: constructing typed objects after boundary validation

The following example uses Java 17 without framework dependencies. It takes a parsed data tree and creates a typed input object. The contract of the **upstream parser** is:

- JSON objects are represented by `Map<?, ?>`, arrays by `List<?>`.
- JSON numbers are preserved as `BigDecimal`, without going through `double`.
- Size, depth, and token-length limits were already enforced during parsing.
- Duplicate field names were rejected before creating the `Map`.

These assumptions must be configured and verified when integrating a real parser; the class below does not parse JSON itself.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class OrderInputTypes {

    private static final Set<String> FIELDS = Set.of(
        "productId", "quantity", "giftWrap", "labels"
    );

    private OrderInputTypes() {
    }

    public record Input(
        String productId,
        int quantity,
        boolean giftWrap,
        List<String> labels
    ) {
    }

    public static Input read(Object parsed) {
        if (!(parsed instanceof Map<?, ?> object)) {
            throw error("$", "object");
        }

        for (Object key : object.keySet()) {
            if (!(key instanceof String name) || !FIELDS.contains(name)) {
                // Do not include arbitrary caller field names in the message.
                throw error("$", "declared fields only");
            }
        }

        String productId = string(object.get("productId"), "productId");
        int quantity = exactInt(object.get("quantity"), "quantity");

        boolean giftWrap = object.containsKey("giftWrap")
            ? bool(object.get("giftWrap"), "giftWrap")
            : false;

        List<String> labels = object.containsKey("labels")
            ? stringList(object.get("labels"), "labels")
            : List.of();

        return new Input(productId, quantity, giftWrap, labels);
    }

    private static String string(Object value, String path) {
        if (!(value instanceof String result)) {
            throw error(path, "string");
        }
        return result;
    }

    private static boolean bool(Object value, String path) {
        if (!(value instanceof Boolean result)) {
            throw error(path, "boolean");
        }
        return result;
    }

    private static int exactInt(Object value, String path) {
        if (!(value instanceof BigDecimal number)) {
            throw error(path, "number with an exact int value");
        }
        try {
            return number.intValueExact();
        } catch (ArithmeticException exception) {
            throw error(path, "number with an exact int value");
        }
    }

    private static List<String> stringList(Object value, String path) {
        if (!(value instanceof List<?> values)) {
            throw error(path, "array of strings");
        }
        if (values.size() > 8) {
            throw error(path, "array with at most 8 items");
        }

        List<String> result = new ArrayList<>(values.size());
        for (int index = 0; index < values.size(); index++) {
            result.add(string(values.get(index), path + "[" + index + "]"));
        }
        return List.copyOf(result);
    }

    private static IllegalArgumentException error(String path, String expected) {
        return new IllegalArgumentException(
            "INVALID_INPUT at " + path + "; expected " + expected
        );
    }
}
```

The limit of 8 labels is an illustrative endpoint decision. In practice, add string length limits and business rules in the owning layer rather than treating this example as a complete production control suite.

Key points to understand accurately:

- `read` rejects roots that are arrays, strings, numbers, or `null`.
- `productId` and `quantity` are required. Missing or `null` fails the check, even though the example shares the same error code.
- Missing `giftWrap` defaults; `giftWrap: null` does not default.
- `quantity: "2"` is rejected; `quantity: 2.5` is not truncated to `2`.
- `quantity: 2.0` converts losslessly to `2`, matching the chosen integer-value contract.
- Every element of `labels` is checked; there is no unchecked cast to `List<String>`.
- The method does not call the database, send messages, or process a partial order before confirming structure.

A negative `quantity` can still pass this type-checking layer. The domain-checking layer must reject it before business execution. Similarly, an empty string has a valid string type yet may not be a valid `productId`.

The record in the example is appropriate for illustrative non-secret data. Do not make printing full DTOs a default debugging habit, since other endpoints may carry credentials or sensitive data; log design must follow an independent policy.

## 9. Translating content into sign-off-ready security requirements

| Code | Illustrative requirement | Verification method |
|---|---|---|
| TYPE-01 | Every receiving point has a type, presence, and `null` schema for all processed fields | Reconcile contract against in-scope request, message, and import flows |
| TYPE-02 | Types are enforced on the trusted processing side; do not rely on client checks | Send wrongly typed data directly, bypassing the UI |
| TYPE-03 | Permit listed conversions only; never auto-round, truncate fractions, or default on error | Test input matrix and binding configuration |
| TYPE-04 | Numeric conversions to target types must be exact and check representability limits | Test fractions, type bounds, and out-of-bounds values |
| TYPE-05 | All elements and nested object branches are checked per schema, with resource bounds | Test mixed arrays, nested `null`, deep structures, and over-limit sizes |
| TYPE-06 | Layers interpreting the same data agree on duplicate fields, numeric types, and discriminators | Integration tests across gateway, parser, and relevant services |
| TYPE-07 | Type errors produce no business side effects; returned errors omit raw payloads and unneeded internals | Monitor side effects and error output in failure scenarios |
| TYPE-08 | Schema or conversion configuration changes undergo compatibility checks and evidence updates | Review changes and re-execute relevant scenarios |

Requirements should map to concrete owners. The API team owns the contract; the application team owns enforcement points; the platform team may own shared gateway and parser limits; the QA team owns cross-layer behavioral evidence.

If the same data has multiple ingestion paths, inventory all of them. An HTTP endpoint rejecting strings in place of numbers does not prove a message consumer or import job behaves the same way.

## 10. Acceptance matrix for the illustrative endpoint

The matrix below is a test design for projects adopting this pattern, not a claim that tests have been executed in this lesson.

| Data or condition | Expected outcome of the type-checking layer |
|---|---|
| Root is `[]` or `null` | Reject, because root must be an object |
| `quantity` missing or `null` | Reject, do not substitute `0` |
| `quantity: "2"` | Reject string instead of number |
| `quantity: 2.5` | Reject because converting to integer loses information |
| `quantity: 2.0` and `quantity: 2e0` | Accept per integer-value contract |
| `quantity` equals max `int` value | Valid type domain; business layer checks quantity limits |
| `quantity` exceeds max `int` value | Reject, do not wrap, truncate, or clamp |
| `quantity: -1` | Valid type; must be rejected by endpoint's domain-checking layer |
| `giftWrap` missing | Apply declared default `false` |
| `giftWrap: null`, `"false"`, or `0` | Reject per type and `null` policy |
| `labels: "gift"` | Reject, do not auto-wrap into array |
| `labels: ["gift", 1]` or `["gift", null]` | Reject, do not drop only the bad element |
| `labels` has more than 8 elements | Reject per illustrative limit |
| An undeclared field | Reject per example field policy |
| Two `quantity` fields in the same object | Parser rejects per contract before constructing `Map` |

Beyond isolated examples, test around boundaries: just below, exactly at, and just above representability or resource limits. For nested structures, testing errors at the first, middle, and last elements helps catch partial-checking behavior.

Evidence that "the request returned an error" is insufficient for TYPE-07. Observe that no business record was created, no business event was emitted, and no billing action occurred. Recording a safe rejection event for operations may still be permitted if that is designed behavior.

For batch processing flows, the contract must choose clearly between whole-batch atomicity and per-item results. Never assume skipping bad elements is safe. If partial success is allowed, response structure and side-effect bounds must be specified separately.

## 11. Error responses and observability

A structured response may look like:

```json
{
  "code": "INVALID_INPUT",
  "errors": [
    {
      "path": "quantity",
      "reason": "EXPECTED_EXACT_INTEGER"
    }
  ],
  "requestId": "req-example-004"
}
```

The response indicates the violated field and rule without repeating the input value. Field paths also need controlled construction; if a protocol permits arbitrary key names, do not emit arbitrary keys directly into logs or error messages without bounds.

HTTP APIs must standardize how syntax, type, range, and size errors map to status codes in the contract. No single `400` or `422` choice fits every API; what must pass sign-off is consistent, documented behavior. Authorization errors have their own response policy and should not be collapsed into type errors merely for implementation convenience.

Logs can record error codes, normalized routes, input source types, and request IDs per data policy. Do not log entire bodies just because parsing failed: failed requests can still contain passwords, tokens, or personal data.

Error count returned and total response size need bounds. A request deliberately producing thousands of errors should not force the server to allocate and return an unbounded list of messages. The system can stop at the first error or collect up to a defined maximum.

## 12. Misconceptions to avoid during design reviews

| Misconception | Issue | Requirement to clarify |
|---|---|---|
| "The DTO declares `int`, so input is guaranteed right" | Binder may coerce or apply defaults | Protocol type, conversion policy, and presence |
| "The client uses TypeScript so it won't send wrong types" | Callers can bypass the client | Enforce at server-side boundary |
| "No parse errors means valid data" | Valid JSON can still violate schema or domain | Separate syntax, type, domain, and business rules |
| "Casting `double` to `int` checks integers" | Can lose fractional parts or precision before checking | Exact conversion from an appropriate representation |
| "Casting to `List<String>` is enough" | Casts do not check individual elements | Validate entire element structure |
| "Type-checked means no injection" | Properly typed strings can still be dangerous at sinks | Parameterized queries, output encoding, and context controls |
| "Valid ID means authorized access" | Type and format do not prove permissions | Authorize against the specific resource |
| "Internal services always send valid data" | Version skew or compromised components can still send invalid data | Validate against contract at each necessary boundary |

Type validation is not a reason to skip SQL parameterization, path checks, or HTML output encoding. Each control has its own objective and must be traced to the corresponding risk.

## 13. Exercise: turning risk into requirements

A refund API accepts `transactionId`, `amount`, and `notifyCustomer`. The client currently sends `transactionId` as a number, the gateway signs requests based on the body, and the application auto-converts `notifyCustomer: "false"` into a boolean. Another consumer reads the same message from a broker using a separate parsing library.

Determine:

1. Which fields are identifiers, which are quantities, and which representations preserve their meaning.
2. What all parties must agree on regarding numeric types, precision, missing values, and `null`.
3. Which conversions are allowed, and which must be rejected.
4. What must be verified when the same data traverses both HTTP and the message broker.
5. Which conditions beyond type must be checked before executing a refund.
6. What evidence shows that a wrongly typed request does not produce a refund or corresponding business event.

The output should be a field contract table, a set of requirements with owners, and an acceptance matrix. Answering "change the DTO to the right type" does not address how parsers interpret data, precision lost on the sender side, or discrepancies across ingestion paths.

Type validation delivers security value when it establishes an unambiguous data interpretation at the boundary, preserves necessary information, and rejects deviations before business impact. Type declarations in code are one piece of implementation; contracts and enforcement evidence demonstrate the requirement has been met.
