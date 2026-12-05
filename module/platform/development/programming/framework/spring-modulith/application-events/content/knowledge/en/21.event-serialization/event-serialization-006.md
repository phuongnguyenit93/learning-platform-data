# Polymorphic event

*Serializing multiple event variants through a shared contract*

In a Spring Modulith system, multiple events can belong to the same business group while representing different occurrences. The orders module might emit `OrderPlaced`, `OrderCancelled`, or `OrderShipped`. At runtime, these events are distinct Java types; when persisting publications or sending events through a broker, they are typically serialized into JSON or another message format.

**Polymorphic event** is a way of representing multiple concrete event types through a shared contract type. Consumers read that contract, identify the actual variant using a type discriminator field, and decode it into the corresponding type. This keeps producer and consumer communicating via an explicit contract without depending on each other's internal class or package names.

## 1. Why is polymorphic serialization needed?

Suppose the `orders` module emits multiple events related to the order lifecycle. If all events are forced into a single large class with many optional fields, consumers have to infer the event kind from field combinations and check numerous null values. If each event is sent as JSON without type information, consumers will not know which class to decode the payload into either.

A polymorphic contract solves this by defining a base type `OrderEvent` and concrete variants. Each variant has its own data fields, while a discriminator indicates which variant the payload represents.

| Representation approach | Characteristics | Consequence |
|---|---|---|
| One large class with many optional fields | All event kinds share one structure | Prone to invalid field combinations and many conditional checks |
| Multiple classes without a discriminator | Each event has its own structure | Consumers struggle to identify the target type when receiving a shared payload |
| Base type and explicit discriminator | Each variant has its own structure; payload states the type clearly | Enables controlled decoding and clear contract validation |

Not every system needs a polymorphic hierarchy. If there is only a single event type or consumers already know the exact payload type per destination, a concrete type can be simpler. Use polymorphism when multiple variants genuinely belong to one contract and must be handled through a single entry point.

## 2. Designing the base event type

In modern Java, you can use a `sealed interface` to restrict valid variants. The following example defines the order event group:

```java
import java.time.Instant;
import java.util.UUID;

public sealed interface OrderEvent
        permits OrderPlaced, OrderCancelled {

    UUID eventId();

    UUID orderId();
}

public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    Instant placedAt
) implements OrderEvent {}

public record OrderCancelled(
    UUID eventId,
    UUID orderId,
    Instant cancelledAt,
    String reason
) implements OrderEvent {}
```

`OrderEvent` defines the common attributes needed for tracing and identification. `OrderPlaced` and `OrderCancelled` hold each event's specific data. `sealed` lets the compiler know the allowed implementations within the module scope and assists with exhaustiveness checks when handling variants.

The base type should represent a meaningful business group. Do not lump unrelated events together just because they happen to share a few fields. An overly broad hierarchy produces a confusing contract and forces consumers to handle variants outside their responsibility.

## 3. Using a stable discriminator with Jackson

When using Jackson, `@JsonTypeInfo` declares how type information is stored in the payload. `@JsonSubTypes` maps logical names to classes permitted for decoding:

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "eventType"
)
@JsonSubTypes({
    @JsonSubTypes.Type(
        value = OrderPlaced.class,
        name = "order-placed.v1"
    ),
    @JsonSubTypes.Type(
        value = OrderCancelled.class,
        name = "order-cancelled.v1"
    )
})
public sealed interface OrderEvent
        permits OrderPlaced, OrderCancelled {

    UUID eventId();

    UUID orderId();
}
```

In this example, `eventType` is the discriminator field name; `order-placed.v1` and `order-cancelled.v1` are logical type names agreed upon in the contract. These names are stable data identifiers, not Java class names. Internal classes or packages can be renamed without changing the payload as long as the discriminator mapping is preserved.

A serialized payload looks like:

```json
{
  "eventType": "order-placed.v1",
  "eventId": "a8f54a1a-61f6-4f4c-9ef5-2c3b9a3d5e71",
  "orderId": "51a1f98c-7ef8-4f12-90a1-8f7a5c4d3e21",
  "placedAt": "2026-11-25T10:15:30Z"
}
```

The consumer reads the `eventType` field, looks up the registered subtype, and instantiates the corresponding object. For `OrderPlaced`, JSON contains `placedAt`; for `OrderCancelled`, JSON contains `cancelledAt` and `reason`. Common fields appear in both types.

Prefer `JsonTypeInfo.Id.NAME` with an explicit list of permitted subtypes. Avoid using class names as discriminators or enabling broad default typing for messages arriving over the network. Class names couple payloads to internal code structure and can expand the set of instantiable types unexpectedly if configuration is not tightly restricted.

## 4. Serializing and deserializing via the base type

When writing or reading polymorphic payloads, the decoding site needs to know the base type. With a Jackson `ObjectMapper` configured with the required modules, you can test the lifecycle as follows:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = applicationObjectMapper;

OrderEvent original = new OrderPlaced(
    UUID.randomUUID(),
    UUID.randomUUID(),
    Instant.parse("2026-11-25T10:15:30Z")
);

String payload = mapper.writeValueAsString(original);
OrderEvent restored = mapper.readValue(payload, OrderEvent.class);
```

The `restored` result is an `OrderPlaced` with its fields restored from the payload. If the input carries an `eventType` not in the registered subtype list, Jackson normally rejects decoding with an invalid type id error. The application should handle that error per its invalid-message policy rather than silently treating the payload as another variant.

Use the same mapper conventions and Java time module on both producer and consumer. `Instant`, UUID, enums, and numeric types need consistent representations. In a Spring application, use the application-configured `ObjectMapper` instead of creating separate default mappers in individual adapters, to avoid serializer discrepancies across paths.

## 5. Distinguishing internal events, stored publications, and external messages

Application events within the same process are passed as Java objects; serialization is not necessarily required when an internal listener receives an event. Serialization becomes critical when events are stored durably, when the publication registry must recover data after a restart, or when events are externalized to a broker and other processes.

In Spring Modulith, the event publication registry tracks publications that need completion for listeners or externalization targets. If the publication persistence setup serializes payloads, the serializer must retain enough information to restore the exact event variant after the application restarts. For externalization, the message contract must inform consumers of the event type and schema they need to decode.

These paths may use different serializer configurations. Clarify:

- Which serializer is used for the publication store?
- Which serializer produces payloads sent to the broker?
- Which base type does the consumer read, and which subtypes are allowed?
- Where are the discriminator and schema version kept in the envelope or payload?
- When an old subtype is no longer supported, how are backlogged publications or retained broker messages handled?

Do not assume that the `ObjectMapper` configured for HTTP APIs is automatically used by the publication registry or broker adapter. Verify which mapper and serializer the actual integration is configured to use.

## 6. Handling polymorphic events in consumers

A consumer can receive the base type and branch by subtype:

```java
public void handle(OrderEvent event) {
    switch (event) {
        case OrderPlaced placed -> handlePlaced(placed);
        case OrderCancelled cancelled -> handleCancelled(cancelled);
    }
}
```

This uses pattern matching for `switch` in Java versions supporting the feature. If the project uses an older Java version, use `instanceof` or a corresponding visitor. With a `sealed` hierarchy, the compiler can help verify branch exhaustiveness when handling all known subtypes.

In Spring, a listener can accept the base type if the listener's contract is to handle all variants in that group. If each variant has its own business workflow, separate handlers by subtype or delegate dispatch to a dedicated component to avoid a large listener filled with unrelated branches.

Do not use the discriminator to skip business validation. Even if the payload decodes into a valid subtype, the consumer must still verify authorization, aggregate state, data limits, and state transition preconditions before producing side effects.

## 7. Evolving subtypes and schemas

A polymorphic contract must survive multiple producer and consumer deployments. A consumer may be running an older version while the producer has already emitted a new subtype. Therefore, hierarchy changes require a compatibility plan.

**Adding a new subtype.** Adding `OrderReturned` does not alter existing payloads, but old consumers unaware of the new discriminator may fail to decode it. Deploy consumers capable of receiving the new subtype before the producer starts emitting it, or route the new subtype to a destination where compatible consumers are ready.

**Adding optional fields.** New fields can be added if old consumers ignore unknown fields and new consumers handle old payloads where the field is absent. Clearly define default values and nullability.

**Incompatible changes.** If changing semantics or data types, release a new type/version such as `order-placed.v2` and preserve the ability to read the old version during a transition window. Never reuse an old discriminator for a structure with a different meaning.

**Removing a subtype.** Before removing a subtype from the decoding list, ensure no incomplete publications, messages still within retention, or replay data contain that discriminator. If any remain, keep a compatibility reader or migrate data through a controlled process.

A mapping table helps publishing and receiving teams align on the contract:

| Discriminator | Illustrative Java type | Contract status |
|---|---|---|
| `order-placed.v1` | `OrderPlaced` | Current version |
| `order-cancelled.v1` | `OrderCancelled` | Current version |
| `order-placed.v2` | `OrderPlacedV2` | New version when incompatible changes occur |

## 8. Unknown subtypes and invalid data

Unknown subtypes can occur when a producer is upgraded ahead of consumers, a message is corrupted, or the discriminator violates the contract. Distinguish at least three situations:

- **Unknown discriminator:** the consumer does not yet support that event kind. Record event ID, discriminator, producer, and schema metadata; route the message to a compatibility-wait flow or dead-letter queue per policy.
- **Malformed payload structure:** required fields missing, wrong data types, or corrupted JSON. This is usually a contract or data error and should not be retried continuously like a transient network failure.
- **Valid subtype with invalid business data:** deserialization succeeds, yet the event violates business rules. Route to the appropriate business error-handling or reconciliation flow.

Do not automatically fall back an unknown subtype to a default subtype, as that can alter event semantics and trigger wrong side effects. Nor should you delete messages before capturing enough information for investigation and replay.

## 9. Testing polymorphic serialization

Tests must prove every subtype serializes and restores accurately, and invalid payloads are rejected cleanly. Recommended test cases:

1. **Round-trip each subtype:** serialize `OrderPlaced` and `OrderCancelled`, deserialize back to `OrderEvent`, and verify exact class and every field value.
2. **Stable discriminator:** confirm JSON contains logical names like `order-placed.v1`, independent of Java class or package names.
3. **Disallowed subtype:** supply an unknown discriminator and verify decoding fails according to policy.
4. **Old payloads:** read fixtures of old schemas to ensure new consumers stay compatible during the support window.
5. **Optional fields:** verify behavior when new fields are absent or null per contract.
6. **Publication persistence:** if events are persisted in the registry, verify publications can be recovered after recreating the context or restarting the application using the same serializer configuration.
7. **Externalization:** verify the broker message retains the discriminator, event ID, and necessary metadata after serialization.
8. **Idempotency:** delivering the same event multiple times does not produce duplicate side effects in the consumer.

A round-trip test example can use the application-configured `ObjectMapper`:

```java
@Test
void restoresConcreteSubtypeFromBaseType() throws Exception {
    OrderEvent original = new OrderCancelled(
        UUID.randomUUID(),
        UUID.randomUUID(),
        Instant.parse("2026-11-25T10:15:30Z"),
        "Customer request"
    );

    String json = objectMapper.writeValueAsString(original);
    OrderEvent restored = objectMapper.readValue(json, OrderEvent.class);

    assertEquals(original, restored);
}
```

Beyond round-trips, keep representative JSON fixtures for each contract version. Fixtures help catch unintended changes to discriminator names, data types, timestamps, or nested structures when upgrading serialization libraries.

## 10. Observability and security

Once serialized, the discriminator becomes useful metadata for monitoring. You can count events by `eventType`, deserialization failure rates by subtype, age of incomplete publications, and dead-letter rates. Combine event ID, correlation ID, and trace ID to trace a single event across producer, registry, broker, and consumer.

Do not write entire payloads to logs if payloads contain personal data or secrets. Logging the discriminator, event ID, schema version, destination, and error code is usually sufficient for incident triage. Enforce payload size limits and validate input before deserialization to reduce risks from oversized messages or malicious data.

The list of permitted subtypes is part of the security boundary. Register only the event types consumers genuinely support. Avoid enabling global polymorphic typing for untrusted data; using explicit discriminators and allowlists restricts which object types can be instantiated.

## 11. Key takeaways

- Polymorphic events represent multiple event variants through a shared base contract type.
- Explicit discriminators help consumers identify subtypes; use stable logical names rather than Java class names.
- With Jackson, `@JsonTypeInfo` and `@JsonSubTypes` can declare type metadata alongside permitted subtypes.
- Internal events do not necessarily require serialization; publication stores and externalization need compatible serializers whenever events cross storage or process boundaries.
- Adding, changing, or removing subtypes requires a schema compatibility plan and handling for historical messages.
- Test round-trips, unknown subtypes, publication persistence, and consumer idempotency to protect the contract.

When the event hierarchy accurately reflects a business group, discriminators are managed as part of the contract, and serializers restore only permitted subtypes, Spring Modulith can store and transmit application event variants cleanly across independent modules and systems.
