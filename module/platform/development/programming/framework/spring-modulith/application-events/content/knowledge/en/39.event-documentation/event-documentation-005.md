# Describing Payloads

## What is a payload in an event contract?

The payload is the business data portion of an event. It describes what happened and supplies the information consumers need in order to react. For example, `OrderConfirmed` might contain `orderId`, the finalized total amount, confirmation timestamp, and shareable delivery information.

A well-documented payload enables producers and consumers to share the same understanding without reading each other's source code. Documentation must answer: what does each field represent, which data types and formats are accepted, can the field be absent or null, by what rule is the value calculated, what is its unit, and how should consumers handle it.

Payload documentation is part of the event contract. It belongs alongside the event type, schema version, compatibility rules, metadata, and security policy. A pretty JSON example without field meanings, units, or requiredness rules is still not complete contract documentation.

~~~mermaid
flowchart TD
    E[Event contract] --> H[Envelope metadata]
    E --> P[Business payload]
    P --> F[Field definitions]
    P --> X[Examples]
    P --> V[Validation rules]
    P --> C[Compatibility rules]
    P --> S[Security and privacy]
~~~

## Distinguishing envelope, metadata, and payload

An event message can generally be divided into three logical parts:

| Part | Role | Example |
|---|---|---|
| Envelope | Wraps the event and routing/versioning information | `eventId`, `eventType`, `schemaVersion` |
| Metadata | Information for tracing, emission source, and context | `producerId`, `correlationId`, `causationId` |
| Payload | Business data published by the event | `orderId`, `totalAmount`, `currency` |

Depending on the transport and standard, metadata may live in the envelope, message headers, or CloudEvents context attributes. What matters is that documentation indicates which layer each field belongs to and what the canonical source of that field is.

Illustrative envelope example:

~~~json
{
  "eventId": "8e5e9c66-44df-4c2b-9a6b-2f4b8f2f4a10",
  "eventType": "OrderConfirmed",
  "schemaVersion": 2,
  "producer": "orders",
  "occurredAt": "2026-11-25T10:15:30Z",
  "correlationId": "checkout-781",
  "payload": {
    "orderId": "ORD-2026-0042",
    "totalAmount": "125000.00",
    "currency": "VND",
    "confirmedAt": "2026-11-25T10:15:29Z"
  }
}
~~~

This example only illustrates an application-designed structure, not a default Spring Modulith envelope. When using CloudEvents or another standard envelope, follow the structure and attribute names of that standard rather than inventing a similar-looking structure with different semantics.

Do not duplicate the same field in both metadata and payload without an explicit rule. If `eventId` appears in both places, specify which source is canonical and verify that both values always match.

## Describing each field as a contract

Every field should be described clearly enough for another team to implement a consumer without guessing. A field definition table typically includes:

| Attribute | Content to record |
|---|---|
| Name | Exact name in the payload |
| Type | Data type on the wire |
| Required | Whether the field is required or may be absent |
| Nullable | Whether the field accepts `null` |
| Meaning | Specific business meaning |
| Format | Format of strings, timestamps, IDs, or numbers |
| Unit | Unit of measure and currency, if any |
| Constraints | Value domain, length, precision, pattern |
| Default | Rule when the field is absent, if applicable |
| Example | Valid sample value |
| Source | Module or business rule owning the value |
| Privacy | Data classification and access permissions |

Example payload description table for `OrderConfirmed`:

| Field | Type | Required | Nullable | Description |
|---|---|---:|---:|---|
| orderId | string | Yes | No | Unique ID of the order within the Orders system |
| totalAmount | string decimal | Yes | No | Finalized total amount of the order, represented as a decimal with the published scale |
| currency | string | Yes | No | Uppercase ISO 4217 currency code |
| confirmedAt | string date-time | Yes | No | Timestamp when the order transitioned to `CONFIRMED` |
| deliveryNote | string | No | No | Delivery note provided by the customer, up to 500 characters |

Describing a field merely as "order total amount" is too vague without clarifying whether it includes taxes, shipping fees, discounts, or refunds. Document the calculation rule and snapshot timing explicitly.

## Required, optional, nullable, and default

These states must be documented separately:

- **Required:** the field must be present in the payload.
- **Optional:** the field may be omitted.
- **Nullable:** the field may be present with a `null` value.
- **Default:** the fallback value or behavior when the field is not provided.

Optional does not automatically mean nullable. A field may be omitted, yet when present it must contain a valid value. A required field can be nullable if the contract mandates the key is always present while occasionally holding `null`.

Example of an optional and non-nullable field:

~~~json
{
  "orderId": "ORD-42"
}
~~~

Example of an optional and nullable field:

~~~json
{
  "orderId": "ORD-42",
  "deliveryNote": null
}
~~~

Example of a field with a value:

~~~json
{
  "orderId": "ORD-42",
  "deliveryNote": "Deliver at the back door"
}
~~~

If `absent` and `null` have different business meanings, that distinction must be preserved during deserialization. A Java field of type `String` can receive `null` for both cases if the deserializer configuration does not preserve presence information. When the distinction matters, use a presence-aware structure or representation suited to the serializer.

Defaults must state where they are applied. JSON Schema can annotate a default, yet validators do not necessarily inject the value automatically. The consumer or domain model must apply fallbacks according to the contract.

Do not let each consumer infer different business defaults. If a default affects business state or decisions, the data-owning module must publish the canonical rule.

## Specifying wire types and formats

Documentation should describe the data type actually transmitted on the wire, not just internal Java types.

| Data | Format to publish |
|---|---|
| Identifier | String with clear format/namespace, e.g., UUID or domain code |
| Money | Decimal string or `amount` + `currency` structure |
| Timestamp | RFC 3339/ISO 8601 with timezone, typically normalized to UTC |
| Business date | ISO 8601 date, without a time component if no instant is meant |
| Boolean | `true` or `false`; avoid free-form strings like yes/no |
| Enum | Stable list of wire values and unknown-value handling rules |
| Collection | Element type, whether order is meaningful, and cardinality limits |
| Nested object | Separate schema, required fields, and compatibility rules |

Do not use Java type names like `BigDecimal`, `Instant`, or `UUID` as the sole description if consumers may be written in other languages. Record the corresponding wire type and format.

For example, `BigDecimal` may serialize as a JSON number or string depending on configuration. If monetary precision matters, publish the exact wire representation and scale rules. Never assume consumers know which serializer settings are active.

## Describing money and measurements

Numeric values need units. A field named `amount` is ambiguous without knowing whether the unit is VND, thousands of VND, cents, or an internal unit.

For money:

- Specify currency using ISO 4217.
- State whether the amount is pre-tax or post-tax.
- State whether shipping fees, discounts, or adjustments are included.
- Specify scale and rounding rules.
- Choose a stable decimal representation.
- Never use binary floating point for monetary values requiring exact precision.

Example:

~~~json
{
  "amount": "125000.00",
  "currency": "VND"
}
~~~

For physical or measured quantities, specify the unit and measurement system. For example, `weightKg` is kilograms, `distanceMeters` is meters, and `durationMillis` is milliseconds. If units might change, use an object containing `value` and `unit` or include the unit in the field name.

Never change the unit of an already-published field while keeping the same name and schema version. If a change is required, add a new field or version the contract with a clear migration plan.

## Timestamps and timezones

A timestamp must answer which point in time it represents:

- When the business event occurred.
- When the state was committed.
- When the producer created the event.
- When the message was published.
- When the consumer processed it.

Avoid using a generic `createdAt` field for multiple meanings. Names such as `occurredAt`, `confirmedAt`, `publishedAt`, and `processedAt` help prevent confusion.

Publish timestamps in ISO 8601/RFC 3339 with an offset or UTC, for example:

~~~json
{
  "confirmedAt": "2026-11-25T10:15:29Z"
}
~~~

Date-only values such as expected delivery date should not be interpreted as midnight UTC if the business only cares about the calendar date. Distinguish date, local date-time, and instant.

Documentation should also state timestamp precision if consumers depend on milliseconds or microseconds. Never assume every database, serializer, and language preserves the same precision.

## Enums and unknown values

For enums, list the wire values and the meaning of each value. Example:

| Value | Meaning |
|---|---|
| STANDARD | Standard delivery |
| EXPRESS | Express delivery |
| PICKUP | Customer self-pickup |

Do not publish Java enum names and let consumers depend directly on class names or declaration order. Wire values must be stable and independent of ordinals.

Consumers need a policy for handling unrecognized enum values:
- Ignore the field if it is purely informational and does not affect processing.
- Map to `UNKNOWN` if the contract allows it.
- Reject or quarantine if an unknown value alters a critical business decision.

Never silently coerce an unknown enum into a default value that could cause wrong behavior. Documentation must state whether the producer may add new values and how consumers should prepare.

## Collections, nested objects, and element ordering

For arrays/lists, describe:
- Type of each element.
- Minimum/maximum number of elements.
- Whether duplicate elements are allowed.
- Whether element order carries business meaning or is merely transmission order.
- Whether the collection can be empty or `null`.

Example:

~~~json
{
  "items": [
    {
      "productId": "SKU-100",
      "quantity": 2,
      "unitPrice": "45000.00"
    },
    {
      "productId": "SKU-200",
      "quantity": 1,
      "unitPrice": "35000.00"
    }
  ]
}
~~~

If the order of `items` has no business meaning, consumers should not rely on element positions. If order is meaningful, state the rule explicitly, such as insertion order in the order or priority order.

Nested objects should have their own field definition tables. Avoid describing a large object with one vague sentence, because consumers cannot tell which child fields are required, nullable, or constrained.

## Full and minimal payload examples

Documentation should include at least one full valid payload and one minimal payload showing when optional fields are absent.

Full example:

~~~json
{
  "orderId": "ORD-2026-0042",
  "totalAmount": "125000.00",
  "currency": "VND",
  "confirmedAt": "2026-11-25T10:15:29Z",
  "deliveryNote": "Deliver at the reception desk",
  "items": [
    {
      "productId": "SKU-100",
      "quantity": 2,
      "unitPrice": "45000.00"
    },
    {
      "productId": "SKU-200",
      "quantity": 1,
      "unitPrice": "35000.00"
    }
  ]
}
~~~

Minimal example:

~~~json
{
  "orderId": "ORD-2026-0042",
  "totalAmount": "125000.00",
  "currency": "VND",
  "confirmedAt": "2026-11-25T10:15:29Z",
  "items": []
}
~~~

Examples must stay consistent with the field table and schema. Do not include undocumented fields in sample payloads. If sample payloads use synthetic data, choose identifiers and details that do not represent real customers.

## Invalid payload examples

A negative example helps consumers understand validation rules and shows how producers must avoid violating the contract.

~~~json
{
  "orderId": "",
  "totalAmount": "-125000.00",
  "currency": "vnd",
  "confirmedAt": "25-11-2026 10:15",
  "deliveryNote": "..."
}
~~~

Potential violations include:
- `orderId` is empty, not a valid identifier.
- `totalAmount` is negative if this event only publishes confirmed orders and the business forbids negative totals.
- `currency` does not follow the uppercase code convention.
- `confirmedAt` does not match the published timestamp format.
- `deliveryNote` may exceed the length limit.

Not every event forbids negative amounts; credit notes or adjustments may allow them. Validation rules must reflect the semantics of the specific event rather than copying one generic rule across all payloads.

Documentation should clarify which errors prevent the producer from emitting the event, which errors consumers can quarantine, and which can be safely ignored.

## Source of truth and field provenance

Every field needs a clear owning source or derivation rule. Example:

| Field | Authoritative source | Rule |
|---|---|---|
| orderId | Orders | ID issued by Orders |
| totalAmount | Orders | Snapshot of total amount at confirmation time |
| currency | Orders | Currency of the finalized order |
| confirmedAt | Orders | Timestamp of transition to `CONFIRMED` |
| deliveryNote | Orders/Checkout | Value confirmed on the order |

Consumers should not recompute `totalAmount` from the `items` list if the contract defines it as a finalized snapshot. Calculation rules may change due to taxes, discounts, or pricing policies.

If a field is aggregated from multiple sources, document the precedence rules and snapshot timestamp. Never publish an aggregated value without stating the point in time at which it is consistent.

## Data classification and privacy

Payloads may contain personal, financial, or internal data. Documentation must state classification and permitted usage:

- Public/internal/confidential/restricted per organizational policy.
- Which consumers are authorized to receive the field.
- Whether the field may be logged or included in traces.
- Retention duration and deletion requirements.
- Whether masking, tokenization, or encryption is required.
- Whether the field belongs in a general event or should be sent only in a specialized event.

Never put card numbers, credentials, access tokens, or unnecessary secrets into events. Do not use payloads to transfer large blobs or data with an independent lifecycle that consumers do not need.

If an event is broadcast to multiple consumers, access permissions must be evaluated against the least-privileged consumer. A single sensitive field can make the entire event unsuitable for broad sharing.

## Payloads and schema versions

Every payload must be tied to a schema version or a deterministic version-resolution rule. Documentation must state:
- Whether the version lives in the envelope, schema registry, or metadata.
- How consumers handle old and new versions.
- Whether newly added fields are optional or required.
- How long deprecated fields continue to be emitted.
- When a change requires a new event type or version.
- How older events in retry queues, DLQs, or archives are handled.

Do not use the producer application version as the schema version if the two concepts have separate lifecycles. One producer version can emit multiple schema versions; one schema version can be used by multiple producer releases.

When adding an optional field, define absent, null, and default semantics. When changing meaning or data types, assess compatibility and plan the migration.

## Payloads with CloudEvents

If the application uses CloudEvents, distinguish standard context attributes from the data payload. Attributes such as `id`, `source`, `type`, `subject`, `time`, and `datacontenttype` describe event context; `data` holds business data.

CloudEvents JSON example:

~~~json
{
  "specversion": "1.0",
  "id": "evt-8e5e9c66",
  "source": "/orders",
  "type": "com.example.orders.order-confirmed",
  "subject": "ORD-2026-0042",
  "time": "2026-11-25T10:15:30Z",
  "datacontenttype": "application/json",
  "data": {
    "orderId": "ORD-2026-0042",
    "totalAmount": "125000.00",
    "currency": "VND"
  }
}
~~~

Do not duplicate context attributes inside `data` without an explicit contract reason. If consumers need `orderId` for business processing, it belongs in `data`; `subject` may also reference the order while serving a context role.

If CloudEvents extension attributes are used, document their names, types, and meanings according to extension rules. Do not collide with standard attribute names or use extensions to override standard field semantics.

## Integrating payloads with Spring Modulith

Spring Modulith organizes application events across modules. Event classes are typically Java records or classes published as part of a contract. When an event is externalized, a serializer converts the object into a payload sent through an adapter and broker.

An event can be defined as:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    BigDecimal totalAmount,
    String currency,
    Instant confirmedAt,
    String deliveryNote
) {}
~~~

Documentation should explain which snapshot this event represents, which fields are required, what format `currency` uses, whether `deliveryNote` may be absent, and at what point consumers can rely on `totalAmount`.

Never treat a Java class definition as complete wire-contract documentation. Jackson naming strategies, custom serializers, Java Time modules, enum serializers, and inclusion settings can make the serialized JSON differ from Java field names or types.

Verify the actual serialized payload. If `@Externalized` or an integration adapter is used, document the target, serializer, headers, and transmitted schema version. The Event Publication Registry tracks publications; it does not document payloads or guarantee schema compatibility by itself.

## Generating documentation from schemas while still explaining semantics

Type tables, required fields, and basic examples can be generated from JSON Schema, Avro, or Protobuf descriptors. However, schemas generally do not fully express business meaning, authoritative sources, units, snapshot timing, or privacy classifications.

Good payload documentation combines:
- A machine-readable schema for validation and model generation.
- A field table explaining semantics.
- Realistic sanitized examples.
- Compatibility and versioning rules.
- Consumer guidance for absent/null/unknown values.
- Access permissions and retention.

Do not maintain two independent schema copies by hand if documentation can be generated from a single canonical source. If both schemas and Markdown are edited manually, they can drift apart. Establish the schema as the structural source of truth and verify documentation through contract tests or pipeline generation.

## Testing payload documentation

Documentation should be verified with real data and real serializers:

| Check | What to verify |
|---|---|
| Schema validation | Sample payloads pass schema validation |
| Required field | Missing required fields are rejected |
| Optional field | Payloads omitting optional fields remain valid |
| Nullable field | `null` is accepted only where allowed |
| Type/format | Invalid types, timestamps, or enums are caught |
| Range/length | Numeric, string, and collection limits are enforced |
| Serialization | Event class produces payloads with exact field names and wire types |
| Deserialization | Consumers read both old and new sample payloads |
| Compatibility | Producer/consumer versions match the support matrix |
| Privacy | Payloads/logs contain no forbidden data or secrets |

Keep sample payloads as versioned contract fixtures. If documentation says a field is optional, tests must include a payload where that field is genuinely absent; creating a Java object with `null` and serializing it may not produce an absent field because the serializer might write `null`.

If the schema registry enforces a compatibility mode, test registering new schemas against that exact policy. Documentation claiming "compatible" without testing against actual serializers and consumers can create false expectations.

## Payload documentation checklist

Before publishing an event contract, confirm:

1. Event type, schema version, and envelope are defined.
2. Every payload field has a name, wire type, and meaning.
3. Required, optional, nullable, and default semantics are distinguished.
4. Timestamps, currencies, units, and precision are clearly specified.
5. Enums, collections, and nested objects have explicit rules.
6. Authoritative source and snapshot timing are described.
7. Full valid, minimal valid, and invalid payload examples are provided.
8. Sensitive fields have privacy classifications and consumer scopes.
9. Compatibility rules, deprecated fields, and replay behavior are stated.
10. Schemas and examples are validated with actual serializers.
11. Consumers have guidance for handling unknown fields and unknown enum values.
12. Documentation is updated alongside schema changes in the same review workflow.

Payload documentation turns an event structure into an understandable and verifiable contract. When fields are explained with wire types, semantics, units, presence rules, data sources, and examples—while schemas, privacy, and compatibility are maintained together—producers and consumers can integrate with minimal guesswork.

## References

- Spring Modulith Reference — Application Events: https://docs.spring.io/spring-modulith/reference/events.html
- CloudEvents Specification 1.0: https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/spec.md
- JSON Schema — Understanding JSON Schema: https://json-schema.org/understanding-json-schema/
- Apache Avro Specification: https://avro.apache.org/docs/current/specification/
- Protocol Buffers — Language Guide: https://protobuf.dev/programming-guides/proto3/
- RFC 3339 — Date and Time on the Internet: https://www.rfc-editor.org/rfc/rfc3339
