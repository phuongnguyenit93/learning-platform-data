# Serialization errors

In the SPRING_MODULITH_APPLICATION_EVENTS module, application events can cross multiple storage and messaging boundaries. When an event is stored in the Event Publication Registry or converted into a message for another system, the application must transform the object into a form that can be persisted or transmitted. This process is serialization. In the reverse direction, the system reads the data and reconstructs the object via deserialization.

Serialization errors typically occur when a payload contains a data type the serializer does not support, an object has an unsuitable structure, configurations between publisher and consumer disagree, or the schema has changed. To handle them properly, first identify which boundary experienced the failure.

## 1. Where serialization fits in the application events flow

An event can pass through multiple stages, each with its own serializer or message converter:

~~~mermaid
flowchart LR
    A[Publish application event] --> B[Event Publication Registry]
    B --> C[Externalization listener]
    C --> D[Message converter / serializer]
    D --> E[Broker or target system]
    E --> F[Consumer deserializer]
~~~

- **Publication registry:** when configured for persistent publication storage, the event must be represented as data to be stored alongside publication metadata. The storage layer's serializer is responsible for this boundary.
- **Externalization:** the event is converted into a message per the integration contract. The integration adapter's message converter or serializer determines the outgoing payload and headers.
- **Consumer:** the receiving system decodes the payload according to the schema and data types it understands.

The three stages may use different configurations or technologies. An event that persists successfully in the registry is not guaranteed to serialize through a broker's message converter; a successfully sent message is not guaranteed to deserialize on the consumer side. Therefore, do not lump all errors under one generic label and tweak serializers arbitrarily.

## 2. Identifying which boundary failed

| Symptom | Likely boundary failing | What to check first |
| --- | --- | --- |
| Publishing fails immediately in the transaction or during publication registration | Recording or serializing the publication | Event type, storage serializer, object graph, and persistence registry config |
| Publication is recorded, but the externalization listener fails | Converting the event into a message | Message converter, serializer, headers, target, and payload |
| Broker receives the message, but the consumer reports parse or binding errors | Deserialization on the consumer side | Actual format, schema version, field names, data types, and consumer config |
| Fails only after deploying a new version | Schema compatibility across versions | Field changes, data type changes, class names, and upgrade policy |

Read the stack trace to find the first class raising the error and when it happened. Record the event type, event ID, listener or target, active serializer/converter, and correlation ID. This information separates publication persistence errors from message sending errors or message reading errors.

## 3. Common causes

**Unsupported data types.** The serializer does not know how to convert a custom type, third-party library type, or specialized object into JSON or another format. Date/time types such as `Instant`, `LocalDate`, and `OffsetDateTime` require corresponding support modules when using Jackson.

**JPA entities and proxy objects.** Sending entities directly can pull in lazy proxies, uninitialized collections, bidirectional relationships, or massive object graphs. When the serializer accesses properties, Hibernate may require an already-closed session or enter an infinite reference loop.

**Circular references in object graphs.** For example, `Order` references `Customer`, while `Customer` holds a list of `Order` instances. The serializer may loop indefinitely or reject the cycle depending on configuration.

**Polymorphism without explicit types.** A field declared as an interface or abstract class has multiple implementations. When deserializing, the serializer does not know which implementation to instantiate if the contract omits a type discriminator or explicit mapping rules.

**Payload drift over time.** The publisher adds, removes, or changes field types while consumers still use an old schema. Renaming a class or package can also break storage formats that depend directly on class names.

**Configuration mismatch across environments.** The publishing application uses one ObjectMapper or message converter, while the test environment or consumer uses a different configuration. A data type may work on a developer machine yet fail in production.

**Oversized payloads or unnecessary data.** Sending entire aggregates, binary data, or sensitive data increases serialization cost, registry storage, and message size; brokers may also reject messages exceeding limits.

## 4. Designing event payloads for easy serialization

Prefer small, clear, and stable data contracts for event payloads. For integration events, use DTOs or Java records rather than JPA entities or internal domain objects.

Example of a simple event structure:

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmedIntegrationEvent(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        int schemaVersion) {
}
~~~

This payload contains only identifiers, a timestamp, and a contract version. Consumers do not need to instantiate entities or understand the publisher's JPA relationships. `eventId` also helps consumers detect redelivered messages.

Principles to apply:

- Include in the payload only the data consumers need for processing.
- Use common data types with stable representations such as strings, numbers, booleans, UUIDs, and standardized date/time formats.
- Define clear formats for currency, timestamps, decimals, and enums.
- Avoid sending entities, Hibernate proxies, streams, connections, file handles, or objects tied to runtime state.
- Avoid circular references; model relationships by ID instead of embedding entire object graphs.
- Include explicit event types and schema versions when contracts are shared across multiple systems.

Do not use Java native serialization as a long-term integration contract between independent services. Exchange formats like JSON or schema-managed Avro/Protobuf typically make compatibility and payload inspection much clearer.

## 5. Configuring Jackson for common data types

If the application uses Jackson to serialize JSON, ensure the ObjectMapper has modules supporting all data types used by payloads. The example below illustrates configuration for Java Time:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
~~~

In Spring Boot, prefer using the ObjectMapper configured and managed by the application context. Appropriate starters normally register Jackson modules on the classpath automatically; if the application constructs ObjectMapper manually, auto-configuration may be bypassed. Avoid creating a new mapper per listener because mappers can differ in modules, naming strategies, visibility, and unknown-field policies.

The record example above can be converted to JSON and read back:

~~~java
String json = mapper.writeValueAsString(event);

OrderConfirmedIntegrationEvent restored = mapper.readValue(
        json, OrderConfirmedIntegrationEvent.class);
~~~

This tests serialization/deserialization of a payload type with a specific mapper. In a real application, test using the exact ObjectMapper or message converter configured at runtime rather than testing a standalone mapper unused by the application.

Do not enable default typing or arbitrary class loading just to bypass polymorphism errors. Allowing payloads to specify which class to instantiate widens the attack surface. If polymorphism is needed, use a bounded type discriminator mapped to allowed types.

## 6. Separating serialization errors from externalization errors

An event marked for externalization via `@Externalized` still requires a compatible adapter and message converter. The annotation expresses intent and logical target; it does not dictate every encoding detail for all brokers.

Example of an integration event:

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmedIntegrationEvent(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        int schemaVersion) {
}
~~~

If a publication is registered yet the externalization listener reports a serialization error, inspect the serializer or converter used by the adapter to build messages, including content type and header settings. Never assume the serializer used to store publications in the registry is the same as the broker's serializer.

If the broker received the message yet the consumer cannot read it, take a sample message stripped of sensitive data and compare the actual payload against the consumer's expected schema. Check encoding, content type, field names, data types, and version. Sending successfully only confirms the publish step; it does not prove the consumer can decode the payload.

## 7. Testing serialization

Serialization tests should operate at the contract level. A basic test can serialize an event, deserialize it back, and compare key fields:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

class OrderEventSerializationTests {

    private final ObjectMapper mapper = configuredObjectMapper();

    @Test
    void roundTripsOrderConfirmedEvent() throws Exception {
        var event = new OrderConfirmedIntegrationEvent(
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.parse("2026-01-15T10:30:00Z"),
                1);

        String json = mapper.writeValueAsString(event);
        var restored = mapper.readValue(
                json, OrderConfirmedIntegrationEvent.class);

        assertThat(restored).isEqualTo(event);
    }

    private ObjectMapper configuredObjectMapper() {
        // In an application, prefer injecting the configured ObjectMapper.
        return new ObjectMapper()
                .registerModule(new JavaTimeModule())
                .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    }
}
~~~

This snippet illustrates a round-trip test for a record; imports for `SerializationFeature` and `JavaTimeModule` must be declared in the test just as in the configuration example. In real projects, inject Spring's mapper instead of building a separate mapper in the test to validate the actual runtime configuration.

In addition to round-trips, verify:

1. JSON or binary payloads match the published format, fields, and content type.
2. Consumers can read payloads generated by the previous publisher version.
3. Extra or optional fields are handled according to schema policy.
4. Enums, timestamps, decimals, nulls, and boundary values have consistent representations.
5. Payload sizes fit within operational limits of the broker and storage system.
6. The integration adapter's actual message converter works in integration tests.

With the Event Publication Registry, test both writing and reading back publications when using persistent storage. The goal is to verify the registry serializer can persist events and restore them after an application restart.

## 8. Schema compatibility across multi-version deployments

Messages can stay in a broker or registry longer than a single deployment. Publishers and consumers can therefore run different versions concurrently.

Prefer compatible changes:

- Add new fields in a way that old consumers can ignore them or with explicitly defined defaults.
- Preserve types and meanings of existing fields.
- Never reuse old field names for new meanings.
- When breaking changes are required, release a new schema or event version and plan consumer migration.
- Test stored payloads from old versions against new code before upgrading production.

Do not rely on Java class names as the sole schema identifier for external contracts. Use explicit event types and schema versions so package renames or internal refactors do not alter message meaning.

If old publication data can no longer deserialize after changing a class or schema, plan a controlled migration or transformation. Never delete unprocessed publications just to eliminate data-reading errors; first determine whether the event still needs processing or can be handled manually through a business procedure.

## 9. Diagnosis and remediation workflow

When encountering a serialization error, follow this sequence:

1. **Identify the failing stage.** Did the failure occur during publish/registry write, externalization listener, broker acceptance, or consumer deserialization?
2. **Identify the event kind.** Record event type, payload class, event ID, listener/target, and application version.
3. **Read the root cause.** Find the initial exception in the stack trace: unsupported type, uninitialized proxy, circular reference, missing module, binding error, or incompatible schema.
4. **Reproduce with a minimal payload.** Create a small event with the relevant fields to test the actual serializer or converter.
5. **Fix the contract or config at the right boundary.** Use DTOs, register required modules, remove unnecessary object graphs, or roll out a compatible schema.
6. **Test old and new data.** Ensure stored payloads or in-flight messages remain readable under the migration plan.
7. **Recover publications.** Once the root cause is fixed, use supported retry/resubmit mechanisms and monitor publications until listeners complete.

Distinguish permanent configuration errors from transient errors. Broker timeouts may suit retries with backoff; an unserializable payload type will keep failing until code or configuration is fixed. Infinite retries on a deterministic failure only add load and accumulate backlogged publications.

During investigation, log event ID, event type, target, correlation ID, and exception class. Avoid writing entire payloads, tokens, or personal data to logs. If saving sample messages is needed, strip or redact sensitive values before sharing.

## 10. Mistakes to avoid

- Sending JPA entities directly and letting the serializer traverse all relationships.
- Creating new ObjectMapper instances in multiple places with inconsistent configurations.
- Assuming the registry serializer and broker message converter are always identical.
- Enabling arbitrary class deserialization to work around polymorphism errors.
- Changing field names or types without considering remaining historical messages.
- Continuously retrying a deterministic serialization error without fixing the root cause.
- Deleting incomplete publications without determining whether business events could be lost.
- Logging entire payloads for diagnosis even when payloads contain sensitive data.

## Conclusion

Serialization errors must be diagnosed at the exact boundary where they occur: persisting publications, converting events into messages, or reading messages in consumers. Designing small and stable payloads, using DTOs instead of entities, configuring serializers consistently, testing round-trips, and managing versioned schemas reduce errors as an application grows. With Spring Modulith, monitor the Event Publication Registry and externalization separately so you can fix true root causes, retry in a controlled manner, and restore reliable event delivery.
