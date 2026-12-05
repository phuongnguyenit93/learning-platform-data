# EventSerializer

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, an application event can be stored along with its publication so Spring Modulith can track event delivery to listeners and recover when processing is incomplete. To persist and read back a publication, the application must convert the event object into a storable data format, then reconstruct the event when needed. **EventSerializer** is the extension point responsible for this conversion boundary in Spring Modulith's publication mechanism.

Serialization directly affects recoverability. An event written by today's application version might only be read back after a deployment, when classes, packages, or data structures have changed. Therefore, the serializer must produce a representation that is stable, readable again, and backed by a compatibility strategy over time.

## 1. What problem does EventSerializer solve?

In memory, an application event is a Java object. A database or publication store needs to store a representation such as JSON or a structured string. When the publication is recovered, the application must decode that representation back into a suitable object so the listener can continue processing.

Conceptual flow:

1. The publisher creates an application event.
2. The publication registry records the event and associated listeners.
3. EventSerializer converts the event object into storable data.
4. The publication and serialized data are persisted according to the configured transaction and storage mechanism.
5. When recovery is needed, the data is read and EventSerializer reconstructs the event object.
6. The listener receives the event and continues processing per the publication mechanism.

EventSerializer thus creates a boundary between the runtime Java object and the persistently stored event representation. It relieves the registry from knowing the conversion details of every event type.

Distinguish three layers that are often confused:

| Layer | Question to answer | Example |
|---|---|---|
| Event object | What business fact is the application emitting? | Record OrderConfirmed |
| Serialization for publication | How do we store the object and read it back on recovery? | EventSerializer converts the object into a stored payload |
| Serialization for transport | How do we package the message so a broker or external system understands it? | JSON message, headers, content type, key, and partition |

The publication registry's EventSerializer serves internal publication persistence and recovery. The externalization mechanism may use a transport adapter or message converter to build outgoing messages. Both flows might use JSON, yet they are not automatically the same serializer or contract. When modifying EventSerializer, understand precisely which data scope is affected.

## 2. Where EventSerializer sits in Spring Modulith

Spring Modulith organizes the publication registry to track application event delivery status. The registry must store enough information to know which event is delivered to which listener, whether the publication is completed or incomplete, and how it can be recovered.

EventSerializer is an SPI (Service Provider Interface) for the event data conversion step. An application can use the default implementation matching its configuration and Spring Modulith version, or provide a custom implementation when specific requirements arise.

In common configurations, Jackson-based serialization is a convenient choice because JSON is easy to inspect, supports many data types, and can be consumed by other tools. However, the actual storage format, how event types are recorded, and the SPI API depend on the Spring Modulith version and the storage module in use.

When implementing, consult the API documentation for the exact version in use to verify packages, method signatures, return types, and bean registration. Do not copy signatures from another version or declare a custom interface with the same name in your application.

## 3. Choosing a serialization format

### JSON

JSON is a popular choice for events because it is human-readable, easy to inspect, and not tightly coupled to the Java runtime. Systems written in other languages can read JSON if field contracts and data types are clearly documented.

JSON is suitable when:

- The event has a relatively stable data structure.
- Payloads need to be inspected during operations.
- Other consumers or tools need to read the data.
- Compatibility across multiple application versions is required.

JSON does not solve schema evolution on its own. If a publisher renames a field, changes units, or alters an attribute's meaning, the payload remains valid JSON, yet consumers may process it incorrectly.

### Binary formats

Binary or schema-based formats such as Avro or Protocol Buffers can fit when a system needs compact payloads, explicit schemas, compatibility enforcement, and high throughput. In return, the development team must manage schemas, a schema registry or schema distribution mechanism, code generation, and upgrade workflows.

Choose a format based on the actual needs of the system. Do not switch to a complex format just because it scored better in an isolated benchmark.

### Java native serialization

Do not use Java native serialization as a long-term storage contract for application events. It ties data to Java classes and JVM serialization internals, making class changes hard to control and reducing readability from other systems. Untrusted serialized data also introduces additional security risks if deserialized unsafely.

## 4. Designing events for stable serialization

A serializer only converts objects; it cannot make an event model stable by itself. Serialization quality starts with event design.

Prefer immutable DTOs or records with clear data fields. Avoid directly storing ORM entities, aggregates with lazy-loading relationships, proxies, session-holding objects, or overly large object graphs.

Example of a concise event:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    int schemaVersion,
    BigDecimal total,
    String currency
) {}
~~~

This event contains identifiers, a timestamp, a version, and a monetary amount. These fields have clear business meaning and do not depend on the persistence state of the Order entity.

Commonly suitable data types:

| Data | Representation to consider |
|---|---|
| Identifiers | UUID or string with clear conventions |
| Timestamps | Instant in UTC convention or timestamp with offset |
| Money | BigDecimal paired with currency |
| Quantities | Numeric type with a defined unit |
| Statuses | Stable string codes and rules for handling new values |
| Lists | Collections with clear element schemas |
| Optional values | Clear distinction between missing, null, and default values |

Do not serialize an object just because it can be converted to JSON. Determine what each field means, who owns it, and whether consumers will still understand that field across multiple deployments.

## 5. Configuring Jackson for events

When using Jackson as the serialization foundation, the ObjectMapper configuration must be consistent between writing and reading. Types such as Instant, LocalDate, or OffsetDateTime require appropriate modules and representation conventions. Use formatted date-time strings instead of numeric timestamps without clear conventions.

Example ObjectMapper configuration for event DTOs:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper eventObjectMapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
~~~

Example DTO conversion illustrating the round-trip principle:

~~~java
String payload = eventObjectMapper.writeValueAsString(event);

OrderConfirmed restored = eventObjectMapper.readValue(
    payload,
    OrderConfirmed.class
);
~~~

This illustrates direct Jackson usage. In a Spring Modulith application, the EventSerializer implementation must conform to the SPI of the exact version and use a mapper configuration compatible with the registry. Do not assume that creating an arbitrary ObjectMapper bean will automatically replace the serializer used by Spring Modulith.

Configuration decisions that should be standardized:

- Field naming conventions, such as camelCase or snake_case.
- Date/time representation, timezone, and precision.
- Enum representation.
- Rules for handling unknown fields or missing fields.
- Null and default value handling.
- Numeric types and currency precision.
- Polymorphism rules if events have subtypes.
- Payload charset and content type.

Avoid enabling broad polymorphic default typing for data coming from untrusted sources. If multiple event types must be supported, use a controlled type mapping mechanism and permit only registered types.

## 6. Event types and metadata

To read back a payload, the system needs to know the target event type. Event type metadata may be stored separately or carried inside the serialized representation, depending on the implementation. Do not assume a JSON payload alone is always enough to infer the Java class if the contract lacks explicit type information.

Java class and package names are usually not durable contract identifiers. When renaming a package or refactoring a class, old data may still contain the old type name. If the storage mechanism relies on Java type names, you need a compatibility plan or a mapping from old names to new types.

For public events, distinguish:

- **Event type:** a stable business name, such as orders.order-confirmed.
- **Schema version:** the payload structure version.
- **Java class:** the concrete implementation in the codebase.
- **Transport headers:** metadata for routing, tracing, or content negotiation.

Do not use a single field to carry all of these roles. An event type can stay stable while the Java class changes; the schema version can increment while event semantics remain intact.

## 7. Schema evolution and reading old data

A publication can outlive the lifecycle of a single build. When a new version of the application is deployed, events serialized by an earlier version may still need to be deserialized and redelivered.

For example, the initial version has the payload:

~~~json
{
  "eventId": "a5f5f6e0-1c4b-4e54-a22a-8b4b2bb32d11",
  "orderId": "9d3a3c10-7c4b-4d16-9bb2-2f4a9b5c91c0",
  "occurredAt": "2026-11-25T10:30:00Z",
  "schemaVersion": 1,
  "total": 125000,
  "currency": "VND"
}
~~~

Later, a new version needs to add a sales channel. If the new field is optional and has a sensible default value, old and new consumers can remain compatible depending on the reading rules.

Safe practices:

- Prefer adding optional fields rather than changing or removing fields in use.
- Define default values when reading payloads missing a field.
- Never change the unit or semantics of a field while keeping the same name.
- Never reuse an old enum value for a new meaning.
- Maintain the ability to read old payloads for as long as publications are allowed to be recovered.
- Keep fixtures of old schemas to test against after every upgrade.
- Use controlled upcasters or migrations when old structures must be transformed before listener processing.

If a change is incompatible, release a new schema or event type and plan a consumer migration. Do not drop support for an old schema while old publications can still be re-sent.

## 8. Safe deserialization and error handling

Deserialization is an operation that can fail. Common causes include:

- Truncated payloads, wrong encoding, or corrupted data.
- Required fields missing or having invalid types.
- Old classes or event types no longer recognized.
- Unsupported schema versions.
- Reader mapper configuration differing from writer configuration.
- Payloads containing values outside the event's valid domain.

Do not handle deserialization errors by silently returning an empty object or skipping the publication. Doing so can cause the system to mark the event as completed even though the listener never actually processed it properly.

An error-handling workflow should:

1. Record the publication ID, event type, schema version, and error cause.
2. Retain the original data in accordance with security and retention policies for investigation.
3. Distinguish transient configuration or infrastructure errors from unreadable payload errors.
4. Quarantine malformed or unsupported-schema publications to avoid infinite retries.
5. Resubmit only after the root cause has been resolved.
6. Log the recovery outcome and ensure the publication is marked completed only after the listener succeeds.

Do not log the entire payload if it contains personal data or secrets. Use hashes, event IDs, types, versions, and sanitized error details for tracing.

## 9. When to customize EventSerializer?

The default implementation is usually sufficient if events are simple DTOs, the storage format is appropriate, and the existing Jackson configuration meets requirements.

Consider a custom implementation when specific needs arise:

- An organization-mandated serialization format.
- Need for stable event type mapping instead of relying on class names.
- Need to handle schema versions or transform old payloads.
- Need to support specialized data types.
- Need to standardize metadata or content types.
- Requirement for payload encryption at the storage layer with explicit keys and key management processes.

A custom EventSerializer should satisfy these properties:

- **Deterministic:** the same event and configuration produce a consistent representation.
- **Round-trip:** serialized data can be deserialized into a semantically equivalent event.
- **Thread-safe:** can be used concurrently when the application runs multiple listeners or instances.
- **No business side effects:** does not call external services or mutate domain state during serialization.
- **Explicit errors:** does not mask invalid payloads with default values.
- **Compatible:** has a policy for reading data from previous versions.
- **Observable:** errors include event type and publication context sufficient for investigation without exposing sensitive payloads.

Do not customize a serializer just to make JSON formatting look prettier. If the change does not address a concrete storage, compatibility, or operational requirement, the default implementation is generally easier to maintain.

## 10. Illustrating the custom serializer boundary

The contract below is pseudocode to describe responsibilities, not an official Spring Modulith API signature:

~~~java
interface EventSerializer {
    SerializedEvent serialize(Object event);

    Object deserialize(SerializedEvent serializedEvent);
}
~~~

A real implementation must use the exact interface and data types provided by your Spring Modulith version. The pseudocode only clarifies the two conversion directions: from an event object to a representation and from a representation back to an event object.

An example of Jackson-based internal logic can be visualized as follows:

~~~java
final class JsonEventCodec {

    private final ObjectMapper objectMapper;

    JsonEventCodec(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    String encode(Object event) throws JsonProcessingException {
        return objectMapper.writeValueAsString(event);
    }

    <T> T decode(String payload, Class<T> eventType)
            throws JsonProcessingException {
        return objectMapper.readValue(payload, eventType);
    }
}
~~~

This is an illustrative codec, not a complete EventSerializer implementation. An actual adapter must also satisfy the metadata types, type resolution, exception contract, and registration mechanism required by the application version's SPI.

When writing a custom serializer, do not guess packages or API signatures. Rely on the dependencies and documentation of the exact Spring Modulith version in your project to integrate the adapter.

## 11. Serialization for publication vs. externalization

An application can both persist publications internally and externalize events to a broker. These two goals are related yet distinct:

- The publication registry needs to store data to recover event delivery to listeners.
- Externalization needs to produce messages conforming to the transport contract, destination, and metadata understood by external consumers.
- Brokers may require dedicated keys, headers, partitions, content types, or a schema registry.
- External consumers may use a schema that does not match internal Java classes.

Therefore, do not treat EventSerializer as the sole place that determines the wire format of every message. Clearly identify which serializer is used at each stage and test both flows whenever DTOs or schemas change.

For example, an internal event may carry extra data for in-app listeners. The integration payload should be mapped into a separate DTO, keeping only the fields published to consumers. This prevents internal changes from inadvertently breaking external contracts.

## 12. Testing EventSerializer

Testing a serializer must verify that data can go from an object to a representation and back without losing semantics.

### Round-trip tests

For every important event type:

1. Create an event with representative values, including Unicode, monetary amounts, timestamps, nulls, or collections if applicable.
2. Serialize the event.
3. Deserialize into the expected event type.
4. Compare important business fields and metadata.

Example Jackson codec test:

~~~java
@Test
void shouldRoundTripOrderConfirmed() throws Exception {
    var original = new OrderConfirmed(
        UUID.randomUUID(),
        UUID.randomUUID(),
        Instant.parse("2026-11-25T10:30:00Z"),
        1,
        new BigDecimal("125000.00"),
        "VND"
    );

    String payload = objectMapper.writeValueAsString(original);
    OrderConfirmed restored =
        objectMapper.readValue(payload, OrderConfirmed.class);

    assertThat(restored).isEqualTo(original);
}
~~~

### Backward compatibility tests

Store payload fixtures from old schema versions in test resources or a managed fixture suite. Verify that the current application version can read them and produce semantically valid events.

### Error tests

Test corrupted payloads, missing required fields, wrong data types, and unsupported schema versions. Confirm that errors are reported clearly and publications are not falsely marked as completed.

### Persistence integration tests

Test the full publication path with the active storage backend: write the event, commit, read back the publication, and deserialize. Also test rollback scenarios and cases where the application must recover incomplete publications.

### Externalization contract tests

If events are sent to a broker, verify that the actual message has the exact event type, schema, content type, headers, and payload expected by consumers. EventSerializer round-trip tests do not replace wire contract tests.

## 13. Performance and payload size

Serialization sits on the publication write path and can affect processing time. For high-frequency events, measure:

- Serialization and deserialization duration.
- Payload size after serialization.
- Memory allocation overhead.
- Error rate by event type.
- Latency when reading back a large backlog.
- Impact of schema migration or upcasting.

Reduce payload size by storing only required fields. Do not serialize large entities and then try to optimize with compression if designing a compact DTO solves the problem upfront.

Compression can be useful for large payloads, but consider CPU cost, observability, size limits, and decompression compatibility. If payloads contain sensitive data, encryption and compression must be designed alongside data protection, key management, and retention policies.

## 14. Serialization and recovery flow diagram

~~~mermaid
flowchart TD
    A[Publisher creates application event] --> B[Publication registry records event]
    B --> C[EventSerializer serializes]
    C --> D[Store publication and payload]
    D --> E{Needs publication recovery?}
    E -- No --> F[Listener processes in normal flow]
    E -- Yes --> G[Read publication from storage]
    G --> H[EventSerializer deserializes]
    H --> I{Valid payload and supported type?}
    I -- Yes --> J[Deliver event to listener]
    I -- No --> K[Retain error info and quarantine for investigation]
    J --> L{Listener succeeded?}
    L -- Yes --> M[Mark publication completed]
    L -- No --> N[Keep publication incomplete and retry per policy]
~~~

The diagram illustrates the serializer's responsibilities within the publication flow. Externalizing to a broker is a separate integration stage, which may have its own adapter and message converter.

## 15. Production readiness checklist for serializers

- [ ] Events are represented by DTOs or records with a stable structure.
- [ ] The serialization format was chosen based on storage and integration needs.
- [ ] EventSerializer uses the correct SPI and Spring Modulith version.
- [ ] Mapper configuration is consistent between serialization and deserialization.
- [ ] Timestamps, currency, enums, nulls, and collections follow clear conventions.
- [ ] Event type and schema version metadata are managed.
- [ ] Old payloads remain readable for as long as publications exist.
- [ ] A strategy exists for schema evolution or upcasting.
- [ ] Deserialization failures do not mark publications as completed.
- [ ] Uncontrolled polymorphic deserialization is not enabled.
- [ ] Payloads do not contain unnecessary sensitive data.
- [ ] Round-trip, backward compatibility, and error tests are in place.
- [ ] Separate persistence and externalization tests exist.
- [ ] Processing time and payload sizes have been measured under expected load.
- [ ] Metrics and logs are sufficient for investigation without leaking payloads.

## 16. Principles for using EventSerializer

EventSerializer is the conversion boundary between application event objects and persisted publication data. Start with the default implementation matching your Spring Modulith version, immutable DTOs, and a format that remains readable long term. Only customize when there are clear requirements for schemas, type mapping, formatting, old-data transformation, or payload protection.

In particular, preserve the ability to read publications across multiple deployments. An event serialized successfully today is only truly useful when the application can still deserialize and process it with accurate semantics later. Round-trip, backward compatibility, and deserialization error testing are essential parts of reliable event delivery.
