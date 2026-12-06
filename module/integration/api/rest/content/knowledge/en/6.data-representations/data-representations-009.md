# Enums, Unknown Values, and Extensibility

In the **Data Representations** chapter of the `INTEGRATION_API_REST` module, enums are part of the data contract between independently released systems. A small string like `"paid"` can determine how UIs render, how services process orders, and whether an older client can still read a newer response.

This lesson focuses on designing value sets in REST APIs: choosing stable wire codes, distinguishing unknown values from invalid data, describing extensibility in OpenAPI, and implementing handling in Java/Jackson. These decisions must align with HTTP methods, input validation, authorization, and resource business behavior; declaring an enum type in source code alone does not produce a clear API contract.

## 1. Scenario: a new status breaks old clients

An orders API originally returns three statuses: `pending`, `paid`, `shipped`:

```http
GET /orders/ord_2048 HTTP/1.1
```

```json
{
  "id": "ord_2048",
  "status": "paid"
}
```

A client compiles against an enum with only these three values. Later the server adds `delayed` and begins returning the new code for some orders. The old client may fail immediately during deserialization, or parse the string yet lack an appropriate handling branch.

Two separate goals must be ensured:

- **Readable data:** clients can still parse payloads containing new values if the contract allows extension.
- **Correct behavior:** clients have an appropriate fallback behavior and never coerce an unknown value into a known status.

Adding an enum value can be compatible with clients designed for open sets. Under a closed-enum contract, it can be a breaking change.

## 2. Wire enums differ from programming-language enums

An enum in Java models a constant set known at compile time. In JSON, APIs transmit a value such as a string or number; the value set's meaning comes from the contract and each side's handling code.

| Concept | Example | Who defines its meaning? |
| --- | --- | --- |
| Wire code | `"paid"` | API contract |
| Internal constant | `PAYMENT_CONFIRMED` | Service source code |
| Display label | `Paid` | UI and localization |
| Constant position | `ordinal() == 1` | Java enum declaration order |

Separate public codes from implementation names. Renaming a Java constant during refactoring should not automatically alter published JSON. For string codes, specify casing, allowed characters, and length bounds. In this lesson, status codes follow `[a-z][a-z0-9_]{0,63}`.

Never use `ordinal()` as a public code. Inserting a constant in the middle of an enum shifts the positions of subsequent constants. `Enum.valueOf()` also only looks up declared constant names and throws when a name does not exist; it provides no mechanism to retain new codes. [Java SE 17: Enum](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Enum.html).

For string codes, maintain explicit mappings between internal and public values. Short strings are usually easier to read and diagnose than numbers; that is a design choice, not a REST requirement.

## 3. Closed sets vs. open sets

### 3.1. Closed set: anything outside the list is invalid

A closed set specifies the exact accepted values. For example, delivery mode on order creation supports only `standard` and `express`:

```json
{
  "deliveryMode": "express"
}
```

Sending `"teleport"` does not mean the server should guess a similar mode. The server cannot fulfill that request and must return a structured error.

Closed sets fit when a value selects behavior the receiver must understand: a processing mode, algorithm, business command, or unsupported filter parameter. Syntactic validity does not equate to business validity or granted authorization.

### 3.2. Open set: the current list is not the entire future

An open set allows the producer to add codes that older consumers do not yet know. For instance, `status` in an order response may gain a new status while clients still read the remaining properties.

An open contract must address all of these points:

1. Which codes are currently defined and what do they currently mean?
2. Which format and bounds must new codes follow?
3. What must clients do when receiving an unknown code?
4. Must the raw code be preserved for storage, forwarding, or diagnostics?
5. Which actions must stop when a code's meaning is unknown?

An arbitrary string alone does not make a good open contract. Evolution policy and fallback behavior must be documented explicitly.

### 3.3. One concept can use different contracts by direction

`status` in responses may be open, while `status` in query filters accepts only values the server currently supports:

```http
GET /orders?status=paid HTTP/1.1
```

If a client sends an unsupported filter, the server should not silently drop the condition and return all orders. The two schemas used for reading and input can differ even when talking about the same order status.

Do not generalize this into "all responses are open, all requests are closed." A response field selecting a security protocol may require clients to reject unfamiliar values; a metadata field in a request may be designed to store raw codes without server interpretation. Decide based on the receiver's responsibility.

## 4. "Unknown" differs from null, missing property, and wrong type

| Value or situation | Meaning | Handling per this lesson's contract |
| --- | --- | --- |
| `"delayed"` for client knowing only 3 old codes | Unknown code to client | Keep raw code, use fallback behavior |
| Server-defined code `"unknown"` | A concrete business status | Follow the documented meaning of that code |
| `null` | Present with no value | Accept only if schema permits |
| Missing `status` property | Property absent | Check required/optional rules |
| `""` or `"   "` | Empty or whitespace-only | Reject per code format |
| `42`, `true`, `{}` | Wrong JSON type | Reject rather than guessing |
| `"Paid"` | Differs from published casing | Do not automatically treat as `"paid"` |

An `UNRECOGNIZED` value in an SDK is normally a **client-side classification**. It is not necessarily a valid `"unrecognized"` code accepted by the server. If the server truly has an "undetermined" business status, document it separately from a client encountering a new status.

Also distinguish an **unknown property** from an **unknown enum value**:

```json
{
  "id": "ord_2048",
  "status": "delayed",
  "deliveryWindow": "afternoon"
}
```

Configuring a parser to ignore unfamiliar JSON properties handles `deliveryWindow`, yet does not make `status`'s enum accept `delayed`. Those are two separate decoding decisions.

Do not automatically lowercase or trim unfamiliar strings unless the contract specifies normalization. Doing so can hide producer bugs and lose the original code needed for diagnostics.

## 5. Compatibility must be evaluated for both sending and receiving

Suppose the old set is `S = {pending, paid, shipped}` and the new set is `S' = S ∪ {delayed}`. When adding elements, older receivers risk failing to understand newer senders' data.

| Change | Affected direction | Possible consequence |
| --- | --- | --- |
| Server starts returning `delayed` | New server → old client | Old client may fail or misinterpret |
| Server accepts an additional input code | Old client → new server | Old requests remain valid if old meanings hold |
| New client sends new input code | New client → old server | Old server may reject |
| Server stops accepting an old input code | Old client → new server | Previously valid requests now fail |
| Renaming or changing meaning of a published code | Both directions depending on use | Breaks contract even though JSON type is unchanged |

When a server stops emitting an output code, assess business impact as well. A consumer might rely on that status or event to trigger a workflow step. Compatibility analysis goes beyond comparing string lists.

If the initial contract was a closed enum, you cannot simply edit the docs to call it open and assume old clients are protected. You may need a new contract version, pre-designed negotiation, or consumer upgrades before the producer emits the new code.

## 6. Choosing a strategy for unknown values

| Strategy | What is gained? | What is lost or must be noted? | When suitable |
| --- | --- | --- | --- |
| Fail immediately | Detects receiver lacks capability to handle | Cannot read payload even if rest is useful | Commands or decisions requiring exact understanding |
| Convert to `null` | Simple in some models | Confused with missing data, risks null bugs | Only when information loss is accepted and null is handled cleanly |
| Map to `UNRECOGNIZED` constant | Explicit fallback branch | Usually loses raw code | Clients needing only a generic display label |
| Preserve raw code plus known enum | Reads new codes, supports forwarding & diagnostics | Needs clear model and branching | SDKs or integration services consuming open sets |
| Map to a known legacy value | Keeps some legacy flows running | Easily introduces wrong semantics without rules | Only with published compatibility mappings |

For open sets, a useful model is:

```text
StatusCode
  raw: received code string
  known: value in client's known set, if recognized
```

You cannot both collapse every new code into a single constant and expect to recover the original string unless extra data is stored.

## 7. Java/Jackson: preserving raw codes alongside known values

The example below uses **Java 17 and Jackson 2.x** with `com.fasterxml.jackson.*` packages. This is standalone illustrative code for reading responses; when integrating into Spring, use the Jackson version managed by your application's dependencies.

`@JsonCreator(mode = DELEGATING)` allows a factory to receive the full JSON value to construct the object; `@JsonValue` selects the value used when serializing it. The example uses `JsonNode` in the factory to explicitly enforce that the input token is a string rather than relying on mapper scalar coercion. [Jackson JsonCreator source](https://raw.githubusercontent.com/FasterXML/jackson-annotations/2.18/src/main/java/com/fasterxml/jackson/annotation/JsonCreator.java), [Jackson JsonValue source](https://raw.githubusercontent.com/FasterXML/jackson-annotations/2.18/src/main/java/com/fasterxml/jackson/annotation/JsonValue.java).

```java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonValue;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.Objects;
import java.util.Optional;
import java.util.regex.Pattern;

public final class EnumEvolutionDemo {
    public enum KnownStatus {
        PENDING, PAID, SHIPPED
    }

    public record StatusCode(String raw) {
        private static final Pattern FORMAT =
                Pattern.compile("[a-z][a-z0-9_]{0,63}");

        public StatusCode {
            Objects.requireNonNull(raw, "status must not be null");
            if (!FORMAT.matcher(raw).matches()) {
                throw new IllegalArgumentException("Invalid status code format");
            }
        }

        @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
        public static StatusCode fromJson(JsonNode value) {
            if (value == null || !value.isTextual()) {
                throw new IllegalArgumentException("status must be a JSON string");
            }
            return new StatusCode(value.textValue());
        }

        @JsonValue
        public String toJson() {
            return raw;
        }

        public Optional<KnownStatus> known() {
            return switch (raw) {
                case "pending" -> Optional.of(KnownStatus.PENDING);
                case "paid" -> Optional.of(KnownStatus.PAID);
                case "shipped" -> Optional.of(KnownStatus.SHIPPED);
                default -> Optional.empty();
            };
        }
    }

    public record OrderView(String id, StatusCode status) {}

    public static String statusLabel(StatusCode status) {
        return status.known()
                .map(known -> switch (known) {
                    case PENDING -> "Pending";
                    case PAID -> "Paid";
                    case SHIPPED -> "Shipped";
                })
                .orElse("Status display not yet supported");
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        String json = "{\"id\":\"ord_2048\",\"status\":\"delayed\"}";

        OrderView order = mapper.readValue(json, OrderView.class);
        System.out.println(order.status().raw());
        System.out.println(order.status().known().isEmpty());
        System.out.println(statusLabel(order.status()));
        System.out.println(mapper.writeValueAsString(order));
    }
}
```

Expected output to observe:

```text
delayed
true
Status display not yet supported
{"id":"ord_2048","status":"delayed"}
```

The client does not know the meaning of `delayed`, yet preserves the code. When upgrading the client to recognize this status, add the constant, recognition mapping, and display label; stored records already retain the original code.

Three limitations must be handled when bringing this example into an application:

- **Non-null requirement:** `StatusCode`'s constructor does not guarantee `OrderView.status` is never null. Jackson can handle JSON `null` or missing properties without calling `StatusCode`'s factory. Validate required DTO fields via active validation or DTO constructors; validate responses from external services at the ingestion boundary.
- **Code validity:** new values are accepted only if they conform to the committed format. An open set does not mean accepting arbitrary JSON types or unbounded strings.
- **Resource mutation authority:** a client being able to read and re-serialize `status` does not mean the server should let clients send it to change order status. Read DTOs and write DTOs have separate responsibilities.

For intermediary services forwarding multiple unknown properties, preserving an open enum protects only a single field. Re-serializing a DTO can still drop unmodeled properties. Design preservation for all data sections the service is responsible for forwarding.

## 8. Java/Jackson: fallback constant when raw codes are unnecessary

If an application only needs to distinguish "known" from "unknown," a fallback constant can be used. The following example continues with Jackson 2.x and maps JSON codes explicitly to Java constants:

```java
import com.fasterxml.jackson.annotation.JsonEnumDefaultValue;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;

public final class FallbackEnumDemo {
    public enum DisplayStatus {
        @JsonProperty("pending") PENDING,
        @JsonProperty("paid") PAID,
        @JsonProperty("shipped") SHIPPED,
        @JsonEnumDefaultValue UNRECOGNIZED
    }

    public static void main(String[] args) throws Exception {
        ObjectReader reader = new ObjectMapper()
                .readerFor(DisplayStatus.class)
                .with(DeserializationFeature
                        .READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE)
                .with(DeserializationFeature.FAIL_ON_NUMBERS_FOR_ENUMS);

        DisplayStatus status = reader.readValue("\"delayed\"");
        System.out.println(status); // UNRECOGNIZED
    }
}
```

In Jackson 2.x, `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` must be enabled together with a constant annotated `@JsonEnumDefaultValue`. Adding the annotation alone does not activate the fallback; enabling the feature without a default constant also fails on unknown values. `READ_UNKNOWN_ENUM_VALUES_AS_NULL` is another option that loses the distinction from null. [Jackson Deserialization Features documentation](https://github.com/FasterXML/jackson-databind/wiki/Deserialization-Features).

The example configures an `ObjectReader` scoped to reading responses to limit blast radius. Never enable this globally for the entire application just to fix one integration client, as the same mapper may also deserialize server requests.

The `UNRECOGNIZED` constant does not retain the string `delayed`. Serializing the fallback enum will not recover the original code. Therefore, this approach suits read-only display data, not read → store → write cycles or forwarding to other services.

Separately test wrong types, empty strings, null, and the coercion policies of your mapper version. A fallback setting does not replace full contract validation.

## 9. OpenAPI: declare open or closed promises accurately

In JSON Schema, `enum` is a constraint accepting only the listed values. Therefore, a schema with `enum: [pending, paid, shipped]` does not simultaneously allow `"delayed"` just because its description says "more may be added later." [JSON Schema: Enumerated values](https://json-schema.org/understanding-json-schema/reference/enum).

An OpenAPI 3.1 `components` snippet can separate read and input contracts as follows:

```yaml
components:
  schemas:
    OrderStatusRead:
      type: string
      minLength: 1
      maxLength: 64
      pattern: '^[a-z][a-z0-9_]*$'
      description: >-
        Open set of codes. Currently defined codes are pending, paid,
        shipped, and delayed. New codes conforming to the format may be added.
        Consumers must retain unknown codes and apply fallback display;
        do not infer new codes as any known status.
      examples:
        - pending
        - paid
        - shipped
        - delayed

    OrderRead:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          $ref: '#/components/schemas/OrderStatusRead'

    OrderStatusFilter:
      type: string
      enum: [pending, paid, shipped, delayed]
      description: Status filters supported by this server version.

    DeliveryModeInput:
      type: string
      enum: [standard, express]
      description: Delivery modes supported when creating an order.

    CreateOrderInput:
      type: object
      required: [deliveryMode]
      properties:
        deliveryMode:
          $ref: '#/components/schemas/DeliveryModeInput'
```

This is an excerpt to embed in an OpenAPI document, not a complete API specification. When integrating, reference `OrderRead` in read responses, `OrderStatusFilter` in query parameters, and `CreateOrderInput` in order creation request bodies.

In the read schema, `examples` illustrates values without closing the set. `type: string` disallows null; `required` on the object requires the property to appear. Declaring `required` without specifying type or nullability does not express both conditions.

Tooling may support extensions such as `x-extensible-enum` or generator-specific extensions. The `x-` prefix allows extending OpenAPI, yet does not guarantee all validators or SDKs interpret the same semantics. Keeping standard `enum` alongside an extension can still cause standard validators to reject codes outside the list. [OpenAPI 3.1: Specification Extensions](https://spec.openapis.org/oas/v3.1.0.html#specification-extensions).

Another trap is modeling an open set with `oneOf` combining an enum branch and a general string branch. The value `paid` matches both branches and fails `oneOf`'s exactly-one-match requirement. For this example, a string schema documenting known codes is simpler. `anyOf` permits matching multiple branches, though whether code generators emit the desired type must still be verified on your specific tooling. See composition rules in [OpenAPI 3.1: Schema Object](https://spec.openapis.org/oas/v3.1.0.html#schema-object).

Adding `default: unknown` to a Schema Object is also not a standard directive telling deserializers to replace unfamiliar codes with `unknown`. Fallback behavior must be implemented and tested in consumers.

## 10. Invalid requests need clear errors

Suppose the API supports only two delivery modes and receives:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "deliveryMode": "teleport"
}
```

An error policy can be published as follows:

- Malformed JSON or unreadable type: return `400 Bad Request`.
- Readable JSON of the right type, yet code outside supported business set: return `422 Unprocessable Content`.

`422` fits payloads whose type and syntax are understood yet instructions cannot be processed semantically. This is the chosen policy for the example API; other APIs may standardize on `400` for validation errors if clearly documented. [RFC 9110, Section 15.5.21](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.21).

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "UNSUPPORTED_DELIVERY_MODE",
  "message": "Delivery mode is not supported.",
  "errors": [
    {
      "field": "deliveryMode",
      "allowedValues": ["standard", "express"]
    }
  ]
}
```

To implement this `422` policy, accept the code as a string, check type at the JSON boundary, and validate the value set at the appropriate layer. Binding directly to a closed enum may cause Jackson to reject unfamiliar values during request reading; in that case, map the exception per the application's actual policy. Never promise `422` in docs while letting the framework emit an unstructured `400`.

For `GET /orders?status=...`, an unsupported filter value also needs an explicit parameter error per contract, such as `400`, instead of dropping the filter condition.

Never apply a response-reading client fallback to write requests. Silently turning `teleport` into `standard` creates an order different from the caller's intent.

## 11. Reading a status is not enough to authorize action

Upon receiving an unfamiliar code in a response, appropriate behavior depends on the impact of the action:

| Client need | Behavior on unknown code |
| --- | --- |
| Display order list | Keep record, show fallback label |
| Display code for technical support | Show raw code; escape when rendering into HTML or UI |
| Allow updating delivery address | Follow server-published capabilities and rules; server re-validates |
| Confirm delivery or issue refund | Do not infer preconditions from an uncomprehended code |
| Forward resource | Preserve raw code within scope of responsibility |

If the API exposes capabilities like `canCancel` or available action links, clients can use them to avoid hard-coding all status rules. However, that data reflects conditions at read time and depends on the current user. The server must still authenticate, authorize, and validate state transitions on every write request.

This is especially important when data is cached or held on screen for a long time: even a known value like `paid` may already be stale. Enums describe observed state, not proof of permission or a guarantee of current state.

## 12. Controlled rollout of new codes

Suppose `delayed` needs to be introduced into a system currently using the original three statuses:

1. **Verify the current promise.** Check whether the published contract is open or closed, and which consumers use closed SDKs or validators.
2. **Prepare receivers.** Update necessary consumers, verify fallbacks, display labels, and raw-code preservation. Mobile clients or external apps may have longer release cycles than backends.
3. **Prepare storage and processors.** Check whether database constraints, background workers, gateways, exports, and event handlers reject the new code.
4. **Update contract documentation.** Document the new code's meaning, transition conditions, and effect on operations. Never repurpose old codes just to avoid adding a new value.
5. **Enable producer emission.** Roll out only when consumers that must understand it are ready or agreed compatibility mechanisms are in place.
6. **Observe live behavior.** Monitor decoding errors, validation failures, and fallback branch rates to spot overlooked consumers.

Plan rollback beforehand. Once `delayed` is written to data, rolling back to a binary that understands only the three old codes can crash the server when reading its own database. Disabling emission of new codes does not erase existing rows.

Expanding read capability before emitting new values reduces the need for simultaneous upgrades across all parties. If compatibility cannot be guaranteed, establish a concrete versioning or data-migration plan.

## 13. Contract tests for extensibility

Test the parser, validation, and post-parse behavior together. The cases below are suggested for consuming an open `status` under this lesson's contract:

| Data or scenario | Expectation |
| --- | --- |
| `"paid"` | Recognized as a known status, rendered accurately |
| `"delayed"` when client knows only 3 old codes | Parses cleanly, preserves raw code, uses fallback label |
| `"awaiting_customs"` not yet listed in current docs | Still readable if open contract allows well-formed codes |
| `""`, whitespace-only string, overlong code | Rejected per format constraints |
| `42`, `true`, object, or array | Rejected for wrong type |
| Null or missing required `status` | Caught at DTO validation or ingestion boundary |
| Page containing both known and unknown statuses | Preserves all items without breaking pagination |
| Read then serialize unknown code with raw-retaining model | Code is not replaced by fallback constant name |
| Receive unknown code then attempt impactful action | Does not infer permission from the unknown status |

For closed inputs, add cases for unsupported codes, wrong casing, unfamiliar query filters, and HTTP error responses matching the contract. Do not assert only a Java exception, because callers observe status codes and response bodies.

A valuable integration test runs an **old client against a new response**. Regenerating a new SDK and running tests means the client already knows the new code, leaving live user-client compatibility untested.

Test fixtures should be governed by the contract. Do not generate all test data directly from the current enum's constant list, or tests will fail to catch codes unknown to consumers.

## 14. Common design mistakes

| Practice | Problem | Adjustment |
| --- | --- | --- |
| Exposing Java enum `ordinal()` | Depends on declaration order | Use explicit, stable public codes |
| Sharing one enum across DB, request, response, and SDK | Forces changes across all layers | Separate models by responsibility and map explicitly |
| Response schema declares closed enum while docs promise open | Machines and humans read conflicting rules | Align schema constraints with evolution policy |
| Treating unknown codes as `paid` to avoid errors | Fabricates business meaning | Use a dedicated unknown branch or fail when comprehension is mandatory |
| Turning unfamiliar codes into null and continuing | Loses why data is missing | Keep raw or use explicit fallback type |
| Sending SDK `UNRECOGNIZED` back to server | Loses original code; may not be valid input | Use raw-retaining models when forwarding |
| Ignoring unknown properties and assuming enums are safe | Two separate decoding issues | Test unknown properties and unknown enum values independently |
| Adding a code to a closed output enum arbitrarily | Old clients may break | Assess compatibility and coordinate rollout |
| Recording every unknown code as a metric label | Label cardinality can grow unboundedly | Aggregate bounded metrics; use bounded, sanitized logs when needed |
| Turning off new feature and rolling back to old-enum code | New data still exists in storage | Prepare read capability or data migration before rollback |

## 15. When is a catalog resource better than an enum?

Not every list of choices belongs hardcoded in schemas or source code. If values are added frequently by admins, carry localized names, have effective date ranges, or vary per tenant, a catalog resource may fit better:

```http
GET /shipping-methods HTTP/1.1
```

```json
{
  "items": [
    {
      "id": "ship_standard",
      "code": "standard",
      "displayName": "Standard Delivery",
      "active": true
    },
    {
      "id": "ship_express",
      "code": "express",
      "displayName": "Express Delivery",
      "active": true
    }
  ]
}
```

Requests can reference `shippingMethodId`; the server checks whether the method is still active and applies to the caller. Catalogs let clients fetch dynamic options, though rules are still needed for retired codes/IDs, stale cached data, and previously stored resources.

Conversely, values selecting core behavior that software must implement separately usually need tight contracts. Turning them into a catalog endpoint does not make clients automatically understand a new algorithm or operation.

## 16. Practice on the orders API

For an API with `GET /orders/{id}`, `GET /orders?status=...`, and `POST /orders`, apply this lesson's decisions:

1. Document `status` in responses as an open set with a stable code format; document `deliveryMode` in create requests as a closed set.
2. Build a reader type preserving the raw code alongside known statuses, or choose a fallback constant if losing raw codes is explicitly accepted.
3. Feed an old client a response containing `delayed`; verify it still reads the ID, keeps the item in lists, and triggers no action based on the unknown status.
4. Send `deliveryMode=teleport` and an unsupported query filter; verify the API returns errors per policy instead of auto-correcting or dropping conditions.
5. Verify OpenAPI schemas, mapper configuration, SDKs, and UI behavior all honor the same extensibility promise.

The outcome should be a consistent contract from JSON to behavior: public codes retain stable meanings; new data is read per published policy; invalid inputs are caught; and decisions requiring comprehension of a status are enforced in the right place.
