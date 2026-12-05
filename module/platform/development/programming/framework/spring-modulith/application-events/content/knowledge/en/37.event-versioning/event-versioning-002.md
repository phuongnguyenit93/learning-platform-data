# Version in the Event Name

Application events are the communication contract between modules in Spring Modulith. When an event is consumed by multiple listeners or external systems, its structure and meaning become part of the interface that consumers depend on. Over time, business requirements change: an event needs additional data, a new interpretation, or an old concept split into new ones. Putting the version in the event name is an explicit way to announce that a contract has a new version.

For example, `OrderConfirmedV1` might only contain the order ID and confirmation timestamp. Later, consumers need to know the sales channel and confirmation rules change; the publisher can publish `OrderConfirmedV2` with the new contract. Old consumers continue processing V1 during the transition period, while upgraded consumers can subscribe to V2.

## 1. Why Put the Version in the Event Name?

An event name is not just a Java class name. For externalized events, the name or type identifier is also part of the contract that consumers use to recognize and interpret messages. Putting the version in the name distinguishes incompatible contracts without forcing old consumers to guess the new structure.

A version in the event name is useful when:

- The business meaning of an event changes, even if the old business name still seems applicable.
- A required field is added and old consumers cannot process the event without it.
- Data types or payload structures change in a compatibility-breaking way.
- An event is split into new types with different responsibilities or processing rules.
- Multiple publisher and consumer versions need to run side by side during rollout.

Examples of versioned names:

| Event Name | Contract |
| --- | --- |
| `OrderConfirmedV1` | Order confirmed with basic fields |
| `OrderConfirmedV2` | Order confirmed with a new contract, such as adding sales channel or confirmation details |
| `PaymentCapturedV1` | Payment captured according to contract version 1 |
| `PaymentCapturedV2` | Payment contract changed incompatibly |

The version in the name is a public signal about the contract. It helps readers, routers, and consumers immediately identify which event is being processed.

## 2. Distinguishing Event Version, Schema Version, and Aggregate Version

These three version concepts serve different purposes and should not be used interchangeably:

| Version Type | Question Answered | Example |
| --- | --- | --- |
| Event contract version | Which event contract is the consumer receiving? | `OrderConfirmedV2` |
| Schema version | Which schema structure is the payload serialized with? | `schemaVersion: 2` or a registry schema ID |
| Aggregate version/sequence | Which change number is this for a given aggregate? | `aggregateVersion: 17` |

The event contract version expresses the interface version and semantics of the event type. The schema version describes the data structure encoded on the wire. The aggregate version is used to detect duplicate, stale, or out-of-order events.

For example, `OrderConfirmedV2` can be emitted at `aggregateVersion=17`. The number 2 does not mean this is the second change to the order; it is purely the contract version. Keeping the two concepts separate prevents consumers from confusing them when checking ordering.

## 3. Establishing a Consistent Naming Convention

Choose a clear convention and keep it consistent across modules. In Java, the version can be placed at the end of the type name:

~~~java
public record OrderConfirmedV1(
        UUID eventId,
        UUID orderId,
        Instant confirmedAt) {
}

public record OrderConfirmedV2(
        UUID eventId,
        UUID orderId,
        Instant confirmedAt,
        String salesChannel) {
}
~~~

In the wire contract, you can use a type identifier formatted with domain and version, such as `orders.order-confirmed.v1` and `orders.order-confirmed.v2`. The Java class name and wire type do not have to be identical; what matters is that the mapping is published consistently and consumers can recognize it.

The convention should align on the following points:

- Use names describing an event that has occurred, typically in past tense such as `OrderConfirmed` or `PaymentCaptured`.
- Use a uniform version notation, such as suffix `V1`, `V2` on Java types and `.v1`, `.v2` on wire types.
- Start at V1 and increment the version when introducing a new incompatible contract.
- Do not use version numbers to represent deployments, sprints, or implementation patches.
- Do not reuse an old version name for a new meaning.
- Document fields, units, timezones, nullability, and semantics for each version.

You do not necessarily need a separate Kafka topic for each version. Event type and broker destination are two independent decisions. Multiple versions can flow through the same topic if consumers can distinguish the type; or they can be routed to separate topics if topology and operations require it.

## 4. When Is a New Version Needed?

Not every payload change requires renaming the event. Distinguish between compatible and breaking changes:

| Change | Typical Approach |
| --- | --- |
| Adding an optional field with a clear default that old consumers can ignore | Can keep the current version if the schema policy permits |
| Adding a required field that old consumers cannot supply or interpret | Create a new version |
| Changing a field type, e.g., `amount` from integer to a money object | Usually create a new version |
| Changing field units or meaning, e.g., seconds to milliseconds | Create a new version or a new field with explicit semantics |
| Removing a field currently used by consumers | Create a new version after establishing a migration plan |
| Changing business meaning while keeping the same JSON structure | Create a new event type/version because contract semantics changed |
| Adding metadata that does not affect consumers with a compatible schema | Can keep the current version |

Do not rely solely on whether JSON parses successfully. Consumers might read the payload yet misinterpret the meaning of the data. A change in semantics is also a contract change.

## 5. Example of Two Event Versions in Spring Modulith

Suppose V1 only contains basic order information:

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmedV1(
        UUID eventId,
        UUID orderId,
        Instant confirmedAt) {
}
~~~

V2 adds the sales channel and aggregate version:

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmedV2(
        UUID eventId,
        UUID orderId,
        Instant confirmedAt,
        String salesChannel,
        long aggregateVersion) {
}
~~~

Both events can share the same logical target `orders`. The externalization adapter and integration configuration determine which destination the target maps to and how the type is represented in the message. `@Externalized` marks an event for externalization; the annotation does not itself define a schema compatibility policy or automatically create a separate topic per version.

The publisher emits V2 once the new use case is ready:

~~~java
@Transactional
public void confirm(UUID orderId) {
    Order order = orders.findRequired(orderId);
    order.confirm();

    events.publishEvent(new OrderConfirmedV2(
            UUID.randomUUID(),
            order.id(),
            clock.instant(),
            order.salesChannel(),
            order.version()));
}
~~~

During the transition period, old consumers can continue receiving V1 while new consumers subscribe to V2. Do not modify the V1 class to carry a V2 payload while keeping the V1 name; doing so defeats the purpose of versioning and can cause old consumers to misbehave.

## 6. Consumers Handling Multiple Versions

A consumer can register separate handlers for each version:

~~~java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderProjectionListener {

    private final OrderProjection projection;

    OrderProjectionListener(OrderProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(OrderConfirmedV1 event) {
        projection.apply(
                event.eventId(),
                event.orderId(),
                event.confirmedAt(),
                "UNKNOWN");
    }

    @ApplicationModuleListener
    void on(OrderConfirmedV2 event) {
        projection.apply(
                event.eventId(),
                event.orderId(),
                event.confirmedAt(),
                event.salesChannel());
    }
}
~~~

The example uses `"UNKNOWN"` to illustrate adapting V1 into the current internal model. In real business logic, you must determine whether a default value makes sense; if it cannot be safely inferred, the consumer should retain an incomplete state or reject processing according to a clear procedure.

If multiple handlers update the same projection, they must share the same idempotency and ordering rules. When a publisher dual-publishes V1 and V2 for the same business event, both messages should carry the same business event ID or causation ID so consumers can recognize them as two representations of the same fact and avoid applying side effects twice.

## 7. Migrating Publishers and Consumers Safely

You should not upgrade the publisher and all consumers at the exact same moment if components are deployed independently. A migration process may include:

1. **Prepare consumers:** deploy consumers that understand both V1 and V2, without requiring the publisher to emit V2 yet.
2. **Deploy the new publisher:** emit V2 according to the agreed policy; if needed, keep emitting V1 during the compatibility window.
3. **Track adoption:** measure V1/V2 message counts, which consumers still use V1, and parse/validation errors by version.
4. **Switch consumers:** update each consumer to V2 and verify business outcomes.
5. **Stop V1:** stop emitting V1 only when all required consumers have switched and no workflow still depends on V1.
6. **Retire the contract:** keep documentation and the ability to read V1 throughout the required retention/replay window; only then remove old handlers and schemas.

The specific sequence may vary depending on whether producers or consumers deploy first, but the principle is that consumers must understand the new version before the publisher emits only the new version.

### Dual-Publish Strategy

During a transition period, the publisher may emit both V1 and V2 for the same business change. This helps when consumers cannot switch simultaneously, but it produces two messages representing the same event.

If using dual-publish:

- Write both publications within the same business transaction or appropriate outbox boundary.
- Use the same business event ID/causation ID to link the two representations.
- Specify which consumers process V1 and which consumers process V2.
- Ensure consumers do not receive both and apply side effects twice.
- Monitor V1/V2 counts and set a deadline to stop V1.

Do not dual-publish indefinitely. It increases traffic, testing complexity, and the risk of the two versions diverging in data.

## 8. Version in the Name and Schema Registry

With JSON, consumers typically receive a type identifier and payload and map them to the corresponding DTO. With Avro, Protobuf, or formats backed by a schema registry, a schema ID/version determines how to decode the payload.

Version in the event name and a schema registry can coexist:

- The event name identifies the event kind and public contract, such as `orders.order-confirmed.v2`.
- The schema ID identifies the exact schema used to encode a message.
- The aggregate version determines the order of changes to the order.

Do not treat a schema registry as a replacement for event naming. A schema registry can enforce structure, but it does not automatically capture whether business semantics have changed. Conversely, merely appending `V2` to a class name is insufficient if the serializer does not transmit type/version metadata to consumers.

For externalization in Spring Modulith, inspect the integration adapter in use to see how type information, headers, and serialization are mapped. Never assume every broker adapter automatically produces the same wire format.

## 9. Event Versions and the Event Publication Registry

The Spring Modulith Event Publication Registry tracks publications to listeners. When events are persisted durably for recovery across restarts, the ability to deserialize legacy events is part of the versioning strategy.

When changing an event class name or structure:

- Check whether any V1 publications are still incomplete.
- Keep the classes and serializers required to read V1 publications until processing finishes.
- Never delete pending publications merely to complete a migration.
- If stored payloads must be transformed, perform a controlled migration with a rollback plan.
- Preserve the ability to read legacy events as long as retry/replay windows and backups remain active.

The registry is not a long-term event store; completed publications can be purged according to retention policies. If you need to replay business history across years, store integration events or audit events in a dedicated store with its own schema/version lifecycle.

## 10. Replay and Legacy Data Compatibility

Replay can deliver V1 events stored months earlier to a new consumer. The consumer must decide how to handle them:

1. Keep the V1 handler and map V1 into the current internal model.
2. Use an upcaster to transform V1 payloads into the new internal structure before processing.
3. Rebuild projections from the authoritative data source if direct replay is no longer appropriate.

An upcaster should be a deterministic transformation tested against sample payloads of each version. Do not overwrite original historical events unnecessarily; preserving the original source aids auditing and investigation.

Replay also requires idempotency. Reprocessing an event with the same ID must not create duplicate business side effects. If V1 and V2 are two representations of the same business event, a shared identifier is needed so the consumer recognizes the relationship.

## 11. Contract Testing Across Versions

Testing versioning is not just verifying that the new class serializes. Compatibility and consumer behavior must also be tested:

- V1 still deserializes and is handled by the V1 handler during migration.
- V2 serializes to a payload matching the published schema and type identifier.
- New consumers handle both V1 and V2 properly or reject unsupported versions observably.
- Added fields, missing fields, nulls, enums, and data types behave explicitly.
- Persisted V1 payloads can be replayed with the current codebase.
- Dual-publish does not produce duplicate side effects.
- Events for the same aggregate maintain ordering by aggregate version, independently of contract version.
- Old consumers are not sent V2 before they are upgraded.

You can store sanitized sample payloads for each version and use them as contract tests. When changing a schema, run tests against both old and new payloads to catch compatibility issues before deployment.

## 12. Observing the Version Transition

During migration, dashboards and logs should show which versions are being emitted and processed:

| Signal | Question to Answer |
| --- | --- |
| Message count by event type/version | Is the publisher still emitting V1 or has it switched to V2? |
| Consumer success/failure by version | Which consumers do not yet support the new version? |
| Parse/schema errors by version | Which version has failing payloads? |
| Pending publications by event type | Are there legacy publications waiting to be processed? |
| Replay count by version | Are any consumers replaying historical data? |

Event type/version is a bounded-cardinality dimension, making it suitable as a metric tag. Do not put event ID, order ID, or correlation ID into metric labels due to high cardinality; use structured logs and traces for individual messages.

Retire an old version only when metrics confirm no consumers still need it and retention/replay deadlines have elapsed. Seeing zero V1 messages over a short window is not sufficient proof that no consumers or pending V1 records remain.

## 13. Mistakes to Avoid

- Using `V2` to represent a new deployment even though the contract did not change.
- Changing payload semantics while keeping the name V1.
- Confusing event contract version with aggregate version or schema ID.
- Assuming adding a field is always compatible with every consumer.
- Assuming `@Externalized` automatically creates topics or manages schema versions.
- Stopping V1 before legacy consumers and the replay window have been handled.
- Dual-publishing without idempotency or a linking identifier.
- Removing V1 classes/serializers while the registry still holds old publications needing deserialization.
- Treating a schema registry as a substitute for managing event business semantics.

## Conclusion

Putting the version in the event name is a clear way to announce a new contract when event structure or meaning changes incompatibly. Separate event contract version from schema version and aggregate version, establish a stable naming convention, make consumers understand the new version before the publisher switches over, and preserve the ability to read legacy data throughout the retry/replay window. With Spring Modulith, consider application listeners, externalization, and the Event Publication Registry together so migrations do not lose publications or trigger duplicate side effects.
