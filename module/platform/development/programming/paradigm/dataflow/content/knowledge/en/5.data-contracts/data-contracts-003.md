# Schemas, Required Fields, and Default Values in Dataflow

In **dataflow** programming, tasks and operators are wired into a dependency graph. Each data port is a communication boundary: the upstream task emits a result and the downstream task consumes it according to a **data contract**. If the two sides interpret structure, requiredness, or default values differently, data can pass through multiple steps while still being semantically wrong.

This lesson belongs to the **Data and Contracts** chapter of the **DATAFLOW_PROGRAMMING** module. These principles apply when designing pipelines, joining streams, scheduling by dependencies, distributed processing, and implementing with `CompletableFuture` or Reactive Streams. The central topics are **schemas, required fields, and default values**: the three concepts that determine whether a message is valid, whether it can proceed, and what the system must do when information is missing.

## 1. What Does a Data Contract Control in a Graph?

Consider an order event processing pipeline:

```mermaid
flowchart LR
    S["Order Producer"] -->|"OrderCreatedV1"| V["Validate contract"]
    V -->|"ValidatedOrder"| N["Normalize defaults"]
    N -->|"NormalizedOrder"| P["Price"]
    N -->|"NormalizedOrder"| R["Risk"]
    P -->|"PriceResult"| J["Join by orderId"]
    R -->|"RiskResult"| J
    J -->|"Decision"| W["Persist"]
    V -.->|"ValidationError"| E["Error channel / quarantine"]
```

`Order Producer` and `Validate contract` must agree on which fields `OrderCreatedV1` contains, their types, and which fields are required. `Normalize defaults` may only fill in defaults that have an agreed business meaning. If an event is rejected, the pipeline needs an explicit error-reporting policy instead of letting invalid events continue to billing.

A contract typically includes:

| Component | Question to answer | Example |
| --- | --- | --- |
| Structure | Which fields does the object have, and are any nested? | `order.orderId`, `order.quantity` |
| Data type | Does the field take a string, integer, array, or object? | `quantity: integer` |
| Requiredness | Can the field be absent? | `currency` is required |
| Nullability | Is the field allowed to hold `null`? | `note` may be `null` |
| Value constraints | Value domain or cross-field relationships? | `quantity >= 1` |
| Default value | When a field does not appear, what is used and at which step? | `channel = "unknown"` |
| Business meaning | What are the units, timezone, identity, and conventions? | `unitPriceMinor` is an integer in minor currency units |
| Version | Which schema do producer and consumer use? | `OrderCreatedV1` |
| Error handling | If the contract is violated, block, repair under control, or route to error stream? | `ValidationError` with `eventId` |

A **schema** typically describes structure, types, and part of the constraints. A **data contract** is broader than a schema: it also covers semantics, compatibility policies, error handling, and producer/consumer operational responsibilities.

A schema can validate `amount: number` without telling you whether that amount is VND, USD, or cents. Two sides agreeing on types while disagreeing on **units** can still produce wrong monetary amounts.

## 2. What Is a Schema and Where Is It Checked?

A schema is a structured description of valid data. Depending on the system, it may be expressed in JSON Schema, Avro, Protobuf, Java/TypeScript types, or a custom contract definition.

A schema can specify:

- Field names and nested structure.
- Value types: string, number/integer, boolean, object, array, enum.
- Required fields, whether `null` is accepted, and value bounds.
- Cross-field constraints, if the schema language supports them.
- Descriptions, examples, and default-value annotations.
- How message versions are identified or distinguished.

There are at least three places where validation commonly happens:

1. **Producer before emitting:** blocks invalid messages early, reducing downstream cost.
2. **Consumer at the ingress boundary:** protects itself from legacy sources, buggy producers, corrupted data, and incompatible changes.
3. **At key transformation points:** checks transformation outputs when changing formats, converting units, or joining multiple streams.

A program that is type-checked at compile time can still receive invalid JSON at runtime. Conversely, JSON that is valid against a schema can still be wrong in business terms: for instance, `currency = "VND"` when the price was converted from USD without updating metadata.

### Responsibility Diagram

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Transport/Broker
    participant C as Consumer
    participant D as Downstream
    P->>P: Create event and validate schema
    P->>B: Emit event with schema version
    B->>C: Deliver event
    C->>C: Decode, validate, normalize
    alt Valid
        C->>D: Emit normalized data
    else Invalid
        C->>C: Record error, route error / quarantine
    end
```

The fact that a producer checks the contract does not mean the consumer can skip validation. In distributed pipelines, events can outlive the deployment that produced them and be re-consumed after software versions have changed.

## 3. Four States to Distinguish: Missing, Null, Empty, and Valid Value

Suppose a message contains a `channel` field (order source). The following payloads have different meanings:

```json
{}                         // Field channel is absent
{"channel": null}          // Field channel is present with value null
{"channel": ""}            // Field channel is present, empty string
{"channel": "mobile"}      // Field channel is present with a value
```

*The four lines above are independent illustrative examples, not a single valid JSON document because of the `//` comments.*

| State | How to detect | Possible assigned meaning |
| --- | --- | --- |
| **Missing / absent** | Field does not exist in the object | Producer did not send the information; a default may apply |
| **Present null** | Field exists and has JSON value `null` | Producer explicitly indicates "none / unknown / clear value", per contract |
| **Present empty** | `""`, `[]`, or `{}` | Data is present but empty; may be valid or invalid |
| **Present value** | Has a value of the right type | Use the actual value if constraints are satisfied |

Some deserialization layers erase this distinction. For example, if both `{}` and `{"channel":null}` map into a Java record with `String channel`, the result may be `channel == null` in both cases. To handle them differently, you must check **field presence before deserialization**, or use types/metadata that preserve presence information.

### Required and Nullable Are Two Orthogonal Dimensions

- **Required:** the field **must be present** in the message.
- **Nullable:** the field **is allowed to hold `null`**.
- **Default:** a rule supplying a fallback value when a field is missing (or in some APIs when `null` is encountered); conditions of application must be stated explicitly.

| Required? | Nullable? | Field missing | Field = `null` |
| --- | --- | --- | --- |
| Yes | No | Invalid | Invalid |
| Yes | Yes | Invalid | Structurally valid |
| No | No | Structurally valid | Invalid |
| No | Yes | Structurally valid | Structurally valid |

That a schema permits a state **does not mean** every value in that state makes business sense. For instance, `note` may be nullable, whereas `currency` is required and non-nullable so the system never has to guess the monetary unit.

## 4. A Complete Contract Example in JSON Schema

Let us define version 1 of an order-created event with these requirements:

- `eventId`, `schemaVersion`, `occurredAt`, and `order` are required.
- The order requires `orderId`, `quantity`, `unitPriceMinor`, `currency`, and `fulfillment`.
- `quantity` is an integer greater than or equal to 1; `unitPriceMinor` is a non-negative integer.
- `currency` accepts only `VND` or `USD`, with no default.
- `channel` is optional, non-nullable, with a **proposed default** of `unknown`.
- `note` is optional and nullable.
- If `fulfillment = "DELIVERY"`, then `shippingAddress` is required.
- The example rejects unknown fields to catch field-name typos and unexpected structural changes.

JSON Schema Draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.org/schemas/order-created-v1.json",
  "title": "OrderCreatedV1",
  "type": "object",
  "additionalProperties": false,
  "required": ["eventId", "schemaVersion", "occurredAt", "order"],
  "properties": {
    "eventId": {
      "type": "string",
      "minLength": 1
    },
    "schemaVersion": {
      "const": 1
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    },
    "order": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "orderId",
        "quantity",
        "unitPriceMinor",
        "currency",
        "fulfillment"
      ],
      "properties": {
        "orderId": {
          "type": "string",
          "minLength": 1
        },
        "quantity": {
          "type": "integer",
          "minimum": 1
        },
        "unitPriceMinor": {
          "type": "integer",
          "minimum": 0
        },
        "currency": {
          "type": "string",
          "enum": ["VND", "USD"]
        },
        "fulfillment": {
          "type": "string",
          "enum": ["PICKUP", "DELIVERY"]
        },
        "shippingAddress": {
          "type": "string",
          "minLength": 1
        },
        "channel": {
          "type": "string",
          "enum": ["web", "mobile", "unknown"],
          "default": "unknown"
        },
        "note": {
          "type": ["string", "null"]
        }
      },
      "allOf": [
        {
          "if": {
            "properties": {
              "fulfillment": { "const": "DELIVERY" }
            },
            "required": ["fulfillment"]
          },
          "then": {
            "required": ["shippingAddress"]
          }
        }
      ]
    }
  }
}
```

The `order` object has its own `required` list because `required` applies only to the **direct** properties of the object being validated. Declaring `order` as required at the outer level does **not** automatically make `order.currency` required. Similarly, `type: ["string", "null"]` allows `note` to be present with `null`, without making it a required field.

### Valid Payload

```json
{
  "eventId": "evt-1001",
  "schemaVersion": 1,
  "occurredAt": "2026-12-06T09:30:00Z",
  "order": {
    "orderId": "A42",
    "quantity": 3,
    "unitPriceMinor": 1500,
    "currency": "VND",
    "fulfillment": "DELIVERY",
    "shippingAddress": "12 Nguyen Hue, District 1"
  }
}
```

This payload is **valid under the constraints above** even though `channel` is missing, because `channel` is not in `required`. However, standard JSON Schema validation **does not automatically insert** `"channel": "unknown"` into the object. If downstream must always see a string, the application needs an explicit **normalize** step.

In JSON Schema, the `default` keyword is an **annotation** per the specification; validators are not required to write the value into the data. Some libraries support an option to populate defaults automatically, but that is **library-specific behavior** and must be enabled, verified, and documented in the contract.

Additionally, `format: "date-time"` may be treated purely as an annotation depending on the validator/configuration. If strict syntax and timezone validation for timestamps is mandatory, use a validator configured to enforce `format` or add a dedicated time-parsing check.

### Some Invalid Payloads

| Payload change | Reason it is invalid |
| --- | --- |
| Omit `order.currency` | Missing a field in `order`'s `required` list |
| Send `"currency": null` | Type does not match `string` |
| Send `"quantity": 0` | Violates `minimum: 1` |
| Send `"quantity": "3"` | Wrong type: string instead of integer |
| Send `"channel": null` | `channel` is not nullable |
| Send `"channel": ""` | Not in the enum |
| Set `fulfillment: "DELIVERY"` and omit `shippingAddress` | Violates the `if/then` relationship |
| Send `order.qty` instead of `order.quantity` | Missing `quantity` and introduces an unknown field |

A value that is **present** yet invalid should normally be treated as a data error; never silently replace it with a default and treat the data as valid.

## 5. Default Values Must Be Designed Semantically

A reasonable default answers the question: "**If an old producer does not send this field, what value remains true and causes no wrong consequences?**"

For example, `channel = "unknown"` may be acceptable if the purpose is only order-source statistics. But `currency = "VND"` can cause wrong monetary amounts when producers serve multiple markets; `riskApproved = true` can turn missing data into an approval decision.

### Relatively Safe vs. Risky Defaults

| Field | Default consideration | Remarks |
| --- | --- | --- |
| `channel` | `"unknown"` | Accurately reflects an unknown source |
| `note` | Missing or `null` | Do not fabricate content |
| `traceFlags` | Empty set if defined by the contract | Suitable when "no flags" is a valid state |
| `quantity` | **Do not default** | Missing quantity is an invalid order |
| `currency` | **Do not default** in a multi-currency system | Wrong unit corrupts monetary value |
| `unitPriceMinor` | **Do not default to 0** | Can turn bad data into free orders |
| `approved` | **Do not default to `true`** | Can bypass the approval step |
| `occurredAt` | Do not substitute current time for event time | Distorts time-based analysis and ordering |
| `eventId`, `orderId` | Do not invent IDs when missing | Can break joins, deduplication, or idempotency |

Two kinds of defaults can be distinguished:

- **Representational default:** a value for a non-essential supplementary field, such as `channel="unknown"`.
- **Business default:** an intentional rule such as `retryLimit=3` for a task; must be versioned and evaluated whenever changed.

Using defaults to "rescue" broken data requires great care. If a producer sends `"channel": "moblie"` due to a typo, substituting `"unknown"` hides an integration bug. That case should be rejected or routed to an observable repair workflow.

### Missing Field Differs from Intentional Null

A generally useful rule is:

```text
If field is absent:
    If contract allows absence and has a default -> apply default
    If contract allows absence and has no default -> preserve absent state
    If required -> report error
If field is present:
    If null is allowed -> preserve null
    If value is valid -> keep as-is
    If null/wrong type/out of domain -> report error
```

However, **JSON Merge Patch** and certain update protocols use `null` to mean deleting a field. When handling updates, consult the contract for **that message type** instead of applying a single rule to all events.

## 6. At Which Pipeline Step Should Defaults Be Applied?

There are three common locations:

1. **Writer/producer:** fills the field before emitting. Consumers receive explicit payloads, though legacy producers may still omit the field.
2. **Reader/consumer:** when reading events from an older version, translates missing fields into values per the current contract.
3. **Adapter/normalizer:** a dedicated node validates, applies defaults, and emits a normalized internal type so downstream does not duplicate rules.

In pipelines with multiple consumers, a **versioned adapter/normalizer** keeps rules consistent:

```mermaid
flowchart LR
    A["Event V1"] --> V["Validate V1"]
    V --> N["Normalize V1"]
    N -->|"NormalizedOrder"| P["Pricing"]
    N -->|"NormalizedOrder"| R["Risk"]
    V -.->|"Invalid event"| D["Quarantine"]
```

After the `Normalize` node, we can establish an invariant:

> Every `NormalizedOrder` always has `orderId`, `quantity >= 1`, `unitPriceMinor >= 0`, valid `currency`, and `channel` in `web`, `mobile`, or `unknown`.

This is a **stronger contract** than the ingress contract: source events may omit `channel`, while the normalized record must always carry a value for it.

Retain enough metadata to trace applied defaults: for example, `sourceSchemaVersion`, `normalizationVersion`, and a metric counting events missing `channel`. If a default affects audits or business outcomes, record the provenance of the value rather than losing the fact that it was originally missing.

## 7. Java 17 Example: Distinguishing Missing Fields from Null Before Running a Task

We illustrate using `Map<String,Object>` without external JSON libraries to show why checking field **presence** matters. In real applications, run a JSON Schema validator at the ingress boundary before mapping to domain types, and use a parser that verifies numeric types precisely.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class SchemaContractExample {
    record Order(
        String id,
        int quantity,
        long unitPriceMinor,
        String currency,
        String channel
    ) {}

    record Quote(String orderId, long totalMinor, String currency) {}

    static String requiredString(Object value, String field) {
        if (!(value instanceof String s) || s.isBlank()) {
            throw new IllegalArgumentException(
                field + " must be a non-blank string"
            );
        }
        return s;
    }

    static Order normalize(Map<String, Object> input) {
        String id = requiredString(input.get("orderId"), "orderId");

        Object rawQuantity = input.get("quantity");
        if (!(rawQuantity instanceof Integer quantity) || quantity < 1) {
            throw new IllegalArgumentException(
                "quantity must be an integer >= 1"
            );
        }

        Object rawPrice = input.get("unitPriceMinor");
        if (!(rawPrice instanceof Long price) || price < 0) {
            throw new IllegalArgumentException(
                "unitPriceMinor must be a long >= 0"
            );
        }

        String currency = requiredString(
            input.get("currency"), "currency"
        );
        if (!Set.of("VND", "USD").contains(currency)) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        // Apply default ONLY when the field is genuinely ABSENT in input.
        String channel = input.containsKey("channel")
            ? requiredString(input.get("channel"), "channel")
            : "unknown";

        if (!Set.of("web", "mobile", "unknown").contains(channel)) {
            throw new IllegalArgumentException("Unsupported channel");
        }

        return new Order(id, quantity, price, currency, channel);
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Map<String, Object> event = new HashMap<>();
            event.put("orderId", "A42");
            event.put("quantity", 3);
            event.put("unitPriceMinor", 1500L);
            event.put("currency", "VND");
            // channel is missing -> normalized to "unknown".

            CompletableFuture<Order> validated =
                CompletableFuture.supplyAsync(
                    () -> normalize(event), pool
                );

            CompletableFuture<Quote> quote = validated.thenApply(
                order -> new Quote(
                    order.id(),
                    Math.multiplyExact(
                        order.unitPriceMinor(), order.quantity()
                    ),
                    order.currency()
                )
            );

            System.out.println(validated.join());
            System.out.println(quote.join());

            // Field present with null must be rejected.
            event.put("channel", null);
            try {
                normalize(event);
            } catch (IllegalArgumentException ex) {
                System.out.println("Invalid: " + ex.getMessage());
            }
        } finally {
            pool.shutdown();
        }
    }
}
```

Sample output:

```text
Order[id=A42, quantity=3, unitPriceMinor=1500, currency=VND, channel=unknown]
Quote[orderId=A42, totalMinor=4500, currency=VND]
Invalid: channel must be a non-blank string
```

In this example, numeric types are checked against Java types **explicitly** inserted into the `Map` (`Integer` for `quantity`, `Long` for `unitPriceMinor`). With real JSON, libraries may decode numbers into different types; use a schema validator and numeric converter that checks range, integrality, and overflow rather than blindly calling `Number.longValue()`.

### Takeaways from the Code

- `containsKey("channel")` separates **missing** from **present null**; calling `get` alone cannot do this.
- `requiredString` rejects `null`, empty strings, and whitespace-only strings.
- There are no defaults for `quantity`, `currency`, or `unitPriceMinor`.
- `CompletableFuture` expresses the dependency: billing runs only when normalization succeeds.
- `Math.multiplyExact` catches integer overflow when computing `totalMinor`.
- `event` in the example is mutated **after** `validated.join()` completes. In concurrent systems, do not mutate a `Map` while another task is using it; use immutable data or take a snapshot before handoff.

**Example limitations:** this code demonstrates normalizing a subset of fields and does not replace full JSON Schema validation (event structure, `fulfillment`, `shippingAddress`, `schemaVersion`, `occurredAt`) or deeper domain validation.

## 8. With Reactive Streams: Schema Is a Per-Element Contract

In `Flow.Publisher<OrderEvent>`, the schema may live in the `OrderEvent` type or inside each event's JSON/Avro/Protobuf payload. Backpressure only regulates **element counts**; it does not prove that elements carry valid data.

A stream-processing node can be structured as:

```text
onNext(rawEvent)
  -> validate schema
      -> valid: normalize -> publish(NormalizedOrder)
      -> invalid: publish(ValidationError) to side channel
  -> request(1) when ready to receive more per load policy
```

For continuous streams, what happens to an event that fails schema validation must be specified:

| Handling approach | Outcome | When to use? |
| --- | --- | --- |
| Emit terminal `onError` | Terminates the current subscription | Configuration error, protocol corruption, or unsafe to continue |
| Route event to error channel | Stream of valid events continues | Isolated bad events and quarantine mechanism exists |
| Drop with metric/log | Discards event, continues | Only when business requirements permit data loss |
| Bounded retry | Reattempts processing the event | Transient errors; schema errors usually do not heal on retry |
| Pause source / backpressure | Slows intake to handle overload | Consumer or validation system is lagging |

In Reactive Streams, `onError` and `onComplete` are **subscription terminal signals**. If every invalid event triggers `onError`, the entire stream can stop after a single bad event. When processing must continue, data errors usually need to be represented as an explicit **result/side output**.

### Example: Representing Validation Outcomes Without Hiding Errors

```java
sealed interface ValidationResult
    permits Valid, Invalid {}

record Valid(NormalizedOrder value)
    implements ValidationResult {}

record Invalid(String eventId, String reason)
    implements ValidationResult {}

record NormalizedOrder(
    String orderId,
    int quantity,
    String currency,
    String channel
) {}
```

An actor receiving events can emit `Valid` to the main port and `Invalid` to a quarantine port. These two result types let the scheduler or downstream know which events proceed while preserving observability of the error stream.

**Key point:** routing to an error channel does not automatically mean the event has been acked/committed with the message broker. If the event is redelivered after a crash, deduplication and processed-state tracking must be defined.

## 9. Schema Evolution: Adding Required Fields and Defaults Across Versions

Pipelines often have producers and consumers deployed asynchronously. A V1 producer may still emit legacy events after a V2 consumer is deployed, or V1 events may sit in a broker and be re-read days later.

### 9.1. Three Compatibility Concepts

- **Backward compatibility:** a new consumer can read data written by an old producer.
- **Forward compatibility:** an old consumer can read data written by a new producer.
- **Full compatibility:** both directions are guaranteed under defined rules.

This describes the general concept; specific schema registries/frameworks may define exact verification modes and version scopes differently.

### 9.2. From V1 to V2

Suppose V1 has only the required fields `orderId` and `quantity`:

```json
{
  "orderId": "A42",
  "quantity": 3
}
```

V2 needs to add order-source information. There are at least two approaches:

**Option A — add an optional field with an explicit default:**

```json
{
  "orderId": "A42",
  "quantity": 3,
  "channel": "mobile"
}
```

A V2 consumer can read V1 and apply `channel="unknown"` when the field is absent. However, **a V1 consumer may reject the new field** if it uses `additionalProperties: false` or strict deserialization. Thus, "adding an optional field" does not automatically guarantee two-way compatibility.

**Option B — add a required field without a default:**

```json
{
  "orderId": "A42",
  "quantity": 3,
  "channel": "mobile"
}
```

If the V2 consumer requires `channel` and rejects V1 events lacking it, replaying old data will fail. This breaks **backward compatibility**, unless an adapter or fallback logic is provided.

### 9.3. Change Review Matrix

| Change from V1 to V2 | Risk | How to handle |
| --- | --- | --- |
| Add optional field | Old consumer may reject unknown field | Test both directions, configure unknown-field handling or adapter |
| Add required field | New consumer cannot read old events | Provide a safe default in reader, or migrate data |
| Rename field | Old consumer fails to recognize name | Dual-read/dual-write, or alias if format supports it |
| Change `integer` to `string` | Type error and possible semantic shift | New version and explicit conversion |
| Tighten `minimum` / narrow enum | Legacy data may be rejected | Audit historical data before deployment |
| Relax enum / add values | Old consumer may not handle new values | Intentional unknown fallback or new version |
| Change default | Same old payload yields different result | Version normalization rules and test behavior |
| Change currency/time unit | Business bug even with identical type | Rename/retype, adapter, and unit checks |

When a field changes from optional to required, audit **existing stored data**, not just newly emitted events. Updating a producer today does not retroactively populate historical messages.

## 10. "Default" Does Not Have the Same Semantics Across Schema Technologies

This is a frequent source of confusion when multiple serializers coexist in one system:

| Technology | What to remember |
| --- | --- |
| **JSON Schema** | `default` is primarily an annotation; standard validators are not required to mutate instances |
| **Apache Avro** | A field's default in the **reader schema** is used when reading data written by a **writer schema** lacking that field per schema resolution rules |
| **Protocol Buffers proto3** | Implicit scalar fields without presence tracking have type-based default read values; use `optional` or presence-tracked types to distinguish unset from default value |
| **Java record / DTO** | Required/default semantics are defined by constructors, validators, and mappers; a Java record by itself does not guarantee a JSON field was present |

Do not assume one library's handling of defaults applies to another library.

### 10.1. Avro: Defaults Serve Schema Resolution

Example of a **reader schema** with a new field:

```json
{
  "type": "record",
  "name": "Order",
  "fields": [
    { "name": "orderId", "type": "string" },
    { "name": "channel", "type": "string", "default": "unknown" }
  ]
}
```

If data was written with an older writer schema containing only `orderId`, the reader applies default `channel="unknown"` per resolution rules. **This does not mean** a producer using the new writer schema may freely omit `channel` when writing records. Rules about field presence on write and rules for reading historical data are separate concerns.

### 10.2. Protobuf: Type Defaults and Presence

Example:

```proto
syntax = "proto3";

message OrderEvent {
  string order_id = 1;
  int32 quantity = 2;
  optional string channel = 3;
}
```

In proto3, ordinary scalar fields have type-based default read values (such as 0 or empty string). For an `optional` field like `channel`, the generated API can report **presence** (whether the field was set), allowing you to distinguish "not sent" from "empty string sent". Protobuf does not allow declaring an arbitrary scalar default like `"unknown"` in proto3 syntax; the application must apply that business rule itself.

### 10.3. JSON Schema and Avro Are Not Interchangeable Just Because Both Have `default`

- In JSON Schema, `default` does not require the validator to populate data.
- In Avro, `default` plays a specific role when reading data across versions.
- In Protobuf, **presence** and **implicit scalar defaults** are distinct mechanisms.

If a system translates events between JSON and Avro or Protobuf, write tests for **missing**, **explicit null** (where the format supports it), **value equal to default**, and **legacy V1 events**. Adapters must explicitly document which values were inferred and which were present in the source payload.

## 11. When Joining Multiple Streams: A Valid Schema Is Still Not Enough

A `Join` node receives `PriceResultV1` and `RiskResultV1`:

```yaml
# Illustrative contract convention; not universal syntax for all engines
node: JoinDecision
inputs:
  price:
    schema: PriceResultV1
    required: true
    correlationKey: orderId
  risk:
    schema: RiskResultV1
    required: true
    correlationKey: orderId
join:
  rule: all-required
  timeout: 5s
outputs:
  decision:
    schema: DecisionV1
onInvalidInput: quarantine
onTimeout: fail-order
```

Here `required: true` has **two distinct levels of meaning** that must be separated:

1. **Required field in the schema:** e.g., every `PriceResultV1` must contain `orderId`.
2. **Required port of the node:** `Join` needs both `price` and `risk` for the same order before emitting a decision.

No schema automatically ensures two tokens share the same `orderId`. If `price(A42)` and `risk(B51)` arrive, both may be type-valid yet **must not be joined**. Defaulting `orderId` or `riskApproved` just to force the join to fire is wrong because it destroys business correctness.

### How Does Schema Validation Affect Backpressure?

Suppose a consumer must look up metadata to resolve a schema version. If the registry responds slowly, the validation node can consume slower than the source:

```text
Producer 1000 events/s
    |
    v
[bounded queue]
    |
    v
Schema decode + validate 600 events/s
    |
    v
Normalize + downstream
```

If rates stay constant without throttling, the backlog grows at about `400 events/s`. Schema validation is not backpressure; you need a **bounded queue**, demand, concurrency limits, and appropriate metadata caching. When a schema is unknown or incompatible, decode errors must be classified separately from business-invalid events.

In distributed systems, "event received" differs from "event validated", "event persisted to sink", and "event acked". Replay policies must align with the exact boundary the system intends to guarantee.

## 12. Contract Testing Strategy

Testing only **valid** samples is necessary but insufficient. Build a test data matrix per field:

| Case | Example | What to verify |
| --- | --- | --- |
| Required field missing | Omit `currency` | Reject with error path |
| Required field is null | `currency=null` | Reject if non-nullable |
| Optional field missing | Omit `channel` | Validation passes; normalized to `unknown` |
| Optional field is null | `channel=null` | Reject if non-nullable |
| Empty value | `channel=""` | Reject if not permitted by enum |
| Wrong type | `quantity="3"` | Do not coerce unless contract specifies |
| Out-of-domain value | `quantity=-1` | Reject |
| Cross-field violation | `DELIVERY` without `shippingAddress` | Reject |
| Historical V1 event | Lacks new V2 fields | V2 consumer reads cleanly if backward compatibility is promised |
| Unknown field | `quanitity` typo | Reject per `additionalProperties=false` |
| Mismatched correlation key | `price(A42)` with `risk(B51)` | Join does not combine them |
| Replay same eventId | Event redelivered after crash | Sink enforces idempotency per policy |

### Consumer-Driven Contract Tests

When multiple teams own producers and consumers, consumers can publish their key assumptions: field names, supported enums, default behavior, event types, and readable versions. CI pipelines can run tests verifying that producer schema changes do not break consumers before rollout.

With a schema registry or contract repository, store:

- **Schema ID and version** for each event type.
- **Source/commit** generating schemas and normalization rules.
- **Producer/consumer compatibility matrix** across tested versions.
- **Sample payloads** for missing, null, valid values, and error events.
- **Rollout and rollback policies**: new consumers are typically deployed before producers emit the new format, when both versions must be supported.

### Operational Observability

Track rejection rate by `schemaVersion`, frequently failing fields, frequency of applied defaults, share of events from legacy producers, parse/decode failure counts, validation latency, queue depth, and quarantine event counts. Include `eventId` or trace ID to trace back to the producer; avoid logging sensitive payloads unnecessarily.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `required` implies non-nullable | A present field with `null` may still be allowed by the schema | Write presence and nullability rules separately |
| Assuming JSON Schema `default` injects fields | Consumer receives missing data despite passing validation | Normalize explicitly and verify |
| Defaulting every missing field | Hides bugs and fabricates business data | Apply defaults only when clearly safe |
| Treating `null` identically to missing in all protocols | Distorts delete/unknown semantics | Preserve field-presence information |
| Changing defaults without bumping version | Same legacy event yields different output | Version normalization logic |
| Adding an "optional" field and claiming full compatibility | Old consumers may block unknown fields | Test both compatibility directions |
| Relying solely on static type checks | Fails to stop malformed JSON at runtime | Validate at runtime boundaries |
| Silently coercing `"3"` to integer 3 | Hides producer bugs and loses traceability | Reject or use a documented adapter |
| Ignoring join keys because all tokens pass schema | Merges mismatched orders | Enforce correlation key matching |
| Retrying a schema-invalid event forever | Stalls the pipeline | Quarantine invalid events, retry by error class |
| Treating demand as durable processing | Events lost or duplicated on crash | Separate demand, processing, commit, and ack |

## 14. Practice Exercises

### Exercise 1 — Required and Nullable

Schema:

```json
{
  "type": "object",
  "required": ["id", "reason"],
  "properties": {
    "id": {"type": "string"},
    "reason": {"type": ["string", "null"]},
    "priority": {"type": "integer", "default": 1}
  }
}
```

Are the following three payloads structurally valid?

- `{"id":"A1","reason":null}`
- `{"id":"A1"}`
- `{"id":"A1","reason":"ok","priority":null}`

**Suggested Answer:** Payload 1 is valid because `reason` is required but allows `null`. Payload 2 is invalid because `reason` is missing. Payload 3 is invalid because `priority` only accepts integer; having a default does not make `null` valid.

### Exercise 2 — Right or Wrong Default?

A new producer adds `approved` for an approval workflow. Old consumers do not have this field. Should `approved=true` be set as a default to avoid errors?

**Suggested Answer:** No. A missing approval decision is not equivalent to approval. Require the field, or use a `PENDING/UNKNOWN` state with an explicit review route.

### Exercise 3 — When Defaults Are Not Applied

A JSON Schema for `channel` has `"default":"unknown"`. After the validator returns `valid=true`, the program reads `channel` and still gets `null` because the field was missing. Is the validator broken?

**Suggested Answer:** Not necessarily. Under the JSON Schema specification, `default` is an annotation; validators are not required to mutate the instance. A normalize step (or a configured and tested validator-specific feature) is needed.

### Exercise 4 — Adding a Field Breaks Old Consumers

Consumer V1 uses `additionalProperties:false`. Producer V2 adds `channel` without changing existing fields. Is Consumer V1 guaranteed to continue processing?

**Suggested Answer:** No. Consumer V1 can reject `channel` as an unknown field. Forward compatibility must be tested or handled via versioning/adapters.

### Exercise 5 — Choosing the Error Boundary in Reactive Streams

A stream has 10,000 events, and only one event has `quantity=-2`. If the rest of the stream must continue, should `subscriber.onError(...)` be called for that single invalid event?

**Suggested Answer:** Usually no. `onError` is a terminal subscription signal. Represent validation errors as a result or side output, quarantine the event, and continue per contract; terminate the subscription only on genuinely unrecoverable errors.

### Exercise 6 — Event Redelivery

A worker writes event `evt-1001` to the database but crashes before sending ack. The broker redelivers it. Do a valid schema and proper defaults prevent duplicate writes?

**Suggested Answer:** No. Schemas validate data; preventing duplicate writes requires an idempotency key or appropriate transaction/commit mechanism aligned with the sink and replay policy.

## 15. Contract Design Checklist for a Data Port

Before connecting two nodes with an edge, verify:

1. **Identity:** does the event have a clear name, type, `schemaVersion`, and correlation key?
2. **Structure:** are nested fields, data types, units, and enums defined?
3. **Required/nullable:** does the schema distinguish a missing field from a present field with `null`?
4. **Defaults:** which fields get defaults, only when missing or also when `null`, at producer or consumer?
5. **Business constraints:** are there cross-field conditions or dependencies on external state?
6. **Version compatibility:** can current and legacy consumers read the required data?
7. **Errors:** where do schema-invalid events go, who monitors and repairs them, and can they be retried?
8. **Operations:** does validation slow the pipeline, and how are schema caching and backpressure handled?
9. **Stream joining:** does the schema carry keys/metadata sufficient to join matching tokens even when arriving out of order?
10. **Testing:** are cases covered for missing, null, empty, wrong type, old schema versions, and replay?

## Conclusion

**Schemas** define the structure and constraints of data flowing across graph ports; **required fields** specify which information must be present; **default values** define how missing information is filled in under an agreed rule. These three elements are safe only when **missing, null, empty, and invalid** are clearly distinguished and when producers, adapters, and consumers agree on when defaults are applied.

In `DATAFLOW_PROGRAMMING`, data contracts must be validated at pipeline boundaries, versioned as schemas evolve, and observed across asynchronous or distributed streams. `CompletableFuture` and Reactive Streams can orchestrate execution and backpressure, but **do not automatically enforce schemas, nullability, defaults, or data compatibility**. Those guarantees must be designed, tested, and implemented explicitly.
